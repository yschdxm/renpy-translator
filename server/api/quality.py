"""活动层译文检查与按内容版本修订。模型仅在明确请求草稿时调用。"""
import asyncio
from contextlib import ExitStack
from typing import Literal

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, ConfigDict, Field

from db.content_repo import QualityInputError
from services.translation_quality import inspect_snapshot
from ..deps import require_project
from ..errors import ApiError
from ..state import AppState
from ..target_prompts import checked, name_templates
from ..tasks.texts import _service

router = APIRouter(prefix='/current/quality', tags=['quality'])
Kind = Literal['name', 'ui', 'dialogue']


class Revision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project: str = Field(min_length=1)
    revision: str = Field(pattern='^[0-9a-f]{64}$')
    action: Literal['save', 'ignore', 'restore', 'suggest', 'save_reference']
    model_revision: str = ''
    reference: Literal['', 'name', 'glossary'] = ''
    variable: str = ''
    translation: str = ''


@router.get('/{kind}')
async def list_quality(kind: Kind, state: AppState = Depends(require_project)) -> dict:
    """读取当前类别的异常条目，含已忽略的提示。"""
    db, project = state.db, state.current_project

    def guard():
        if db is not state.db or project != state.current_project:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')

    def snapshot():
        guard()
        return db.quality_snapshot(kind)

    data = await state.db_call(snapshot)
    result = await state.run_sync(inspect_snapshot, data)
    guard()
    return {'rows': result['rows'], 'checked': result['checked'], 'project': project,
            'model_revision': state.translator.config.model_revision if state.translator else ''}


class _DraftProject:
    """让提示词确认和翻译资料读取都在拿到数据库锁之后检查会话。"""

    def __init__(self, state: AppState, guard):
        self.state = state
        self.guard = guard
        self.db = state.db
        self.current_project = state.current_project

    async def db_call(self, fn, *args):
        def read():
            self.guard()
            return fn(*args)

        result = await self.state.db_call(read)
        self.guard()
        return result

    @property
    def pending_target_prompt(self):
        return self.state.pending_target_prompt

    @pending_target_prompt.setter
    def pending_target_prompt(self, ticket):
        self.state.pending_target_prompt = ticket


@router.post('/{kind}/{item_id}')
async def revise(kind: Kind, req: Revision, item_id: int = Path(gt=0, le=2**63 - 1),
                 state: AppState = Depends(require_project)) -> dict:
    """保存、忽略或恢复单条，也可显式请求付费草稿。旧版本不能覆盖现有内容。"""
    db = state.db
    service = state.translation_service if req.action == 'suggest' else None

    def guard():
        if state.db is not db or state.current_project != req.project:
            raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
        if req.action == 'suggest' and state.translation_service is not service:
            raise ApiError(409, 'SCOPE_CHANGED', '翻译服务已切换，请重新选择')

    def apply(action=req.action):
        guard()
        try:
            return db.revise_quality(kind, item_id, req.revision, action, req.translation,
                                     reference=req.reference, variable=req.variable)
        except QualityInputError as exc:
            raise ApiError(422, 'QUALITY_INVALID', str(exc)) from exc
        except ValueError as exc:
            raise ApiError(409, 'QUALITY_CONFLICT', str(exc)) from exc

    guard()
    with ExitStack() as claims:
        claims.enter_context(state.jobs.claim_one(req.project, 'names' if kind == 'name' else kind,
                                                  item_id, draft=req.action == 'suggest'))
        if req.action == 'save_reference' and req.reference == 'glossary':
            claims.enter_context(state.jobs.reserve('glossary.edit', '修改术语', req.project))
        if req.action == 'save_reference' and req.reference == 'name':
            # 先只读核对冲突并定位角色，取得角色占用后在写事务内再次核对双方版本。
            item = await state.db_call(apply, 'suggest')
            claims.enter_context(state.jobs.claim_one(req.project, 'names', item['reference_id']))
        if req.action != 'suggest':
            return {'row': await state.db_call(apply)}

        project = _DraftProject(state, guard)
        # 配置激活会原地更新共享翻译器，必须在第一次等待前保存当前配置。
        config = service.preview_config() if service else None
        if config and req.model_revision != config.model_revision:
            raise ApiError(409, 'SCOPE_CHANGED', '模型配置已变化，请刷新后重新选择')

        def prepare():
            item = apply()
            _service(state)
            return item

        item = await project.db_call(prepare)
        loop = asyncio.get_running_loop()

        def before_send():
            # 传输层在独立模型线程中同步调用。每次重试均回到服务端数据库队列复核。
            asyncio.run_coroutine_threadsafe(state.db_call(apply), loop).result()

        keys = name_templates('name') if kind == 'name' else [kind + '.system', kind + '.user']
        with await checked(project, *keys):
            draft = await service.translate_single(
                item_id, kind, item['original'], item['speaker'], preview=True,
                before_send=before_send, db_call=project.db_call, preview_config=config)
        await state.db_call(apply)
        if not isinstance(draft, str) or not draft.strip():
            raise ApiError(502, 'TRANSLATE_FAILED', '翻译失败（详见日志）')
        return {'draft': draft}
