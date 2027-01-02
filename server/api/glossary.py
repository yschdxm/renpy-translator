"""术语表 API：分页列表/新增/编辑/删除（编辑用 INSERT OR REPLACE 覆盖语义）"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator

from db.glossary_repo import GlossarySelectionChanged, glossary_selection_id

from ..deps import editing, require_project
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/current/glossary', tags=['glossary'])


@router.get('')
async def list_glossary(page: int = 0, size: int = 50, search: str = '',
                        source: str = '', sort_by: str = 'en_term',
                        sort_order: str = 'asc',
                        state: AppState = Depends(require_project)):
    project, db = state.current_project, state.db

    def read():
        rows, total = db.get_glossary_page(page, size, search, source, sort_by, sort_order)
        return dict(project=project, total=total, rows=[dict(r, id=glossary_selection_id(r)) for r in rows])

    return await state.db_call(read)


@router.get('/selection')
async def selection(search: str = '', source: str = '', state: AppState = Depends(require_project)) -> dict:
    """全选沿用列表过滤规则，只返回选择标识，不把整张表发给前端。"""
    project, db = state.current_project, state.db

    def read():
        rows, _ = db.get_glossary_page(0, -1, search, source)
        return dict(project=project, ids=[glossary_selection_id(row) for row in rows])

    return await state.db_call(read)


class BatchIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    project: str = Field(min_length=1)
    action: Literal['clear', 'delete']
    ids: list[str] = Field(min_length=1, max_length=100000)

    @field_validator('ids')
    @classmethod
    def distinct(cls, ids: list[str]) -> list[str]:
        if len(ids) != len(set(ids)):
            raise ValueError('不能重复选择同一条目')
        return ids


@router.post('/batch')
async def batch(req: BatchIn, state: AppState = Depends(editing('glossary.edit', '修改术语'))) -> dict:
    """只修改指定项目的显式选区，等待项目锁后再次核对数据库实例。"""
    db = state.db

    def apply():
        if db is not state.db or req.project != state.current_project:
            raise GlossarySelectionChanged
        return db.apply_glossary_selection(req.ids, req.action)

    try:
        return {'affected': await state.db_call(apply)}
    except GlossarySelectionChanged as exc:
        raise ApiError(409, 'SCOPE_CHANGED', '选中条目已变化，请刷新后重新选择') from exc


class AddTermIn(BaseModel):
    en_term: str
    cn_term: str
    term_type: str = 'other'
    create_only: bool = False


async def _save_draft(state: AppState, en: str, cn: str, term_type: str | None, expected_id: str | None) -> dict:
    try:
        await state.db_call(state.db.save_glossary_draft, en, cn, term_type, expected_id)
    except GlossarySelectionChanged as exc:
        raise ApiError(409, 'SCOPE_CHANGED', '术语已变化，请刷新后重新选择。') from exc
    return {'ok': True}


@router.post('')
async def add_term(req: AddTermIn,
                   state: AppState = Depends(editing('glossary.edit', '修改术语'))):
    en = req.en_term.strip()
    if not en:
        raise ApiError(400, 'EMPTY_TERM', '原文不能为空')
    if req.create_only:
        return await _save_draft(state, en, req.cn_term, req.term_type, None)
    await state.db_call(
        state.db.add_glossary_term, en, req.cn_term, req.term_type, 'manual')
    return {'ok': True}


class UpdateTermIn(BaseModel):
    cn_term: str
    term_type: str | None = None
    expected_id: str | None = None


@router.patch('/{en_term}')
async def update_term(en_term: str, req: UpdateTermIn,
                      state: AppState = Depends(editing('glossary.edit', '修改术语'))):
    if req.expected_id is not None:
        return await _save_draft(state, en_term, req.cn_term, req.term_type, req.expected_id)
    db = state.db

    def update():
        existing = db.get_glossary_term(en_term)
        if not existing:
            raise ApiError(404, 'NOT_FOUND', f'条目不存在: {en_term}')
        # 仅校正译文时保留提取来源、录入方式和语言作用域。
        origin = existing['term_type'] if req.term_type is None else req.term_type
        db.add_glossary_term(en_term, req.cn_term, origin, existing['source'], True, existing['source_lang'])

    await state.db_call(update)
    return {'ok': True}


@router.delete('/{en_term}')
async def delete_term(en_term: str,
                      state: AppState = Depends(editing('glossary.edit', '修改术语'))):
    existing = await state.db_call(state.db.get_glossary_term, en_term)
    if not existing:
        raise ApiError(404, 'NOT_FOUND', f'条目不存在: {en_term}')
    await state.db_call(state.db.delete_glossary_term, en_term)
    return {'ok': True}
