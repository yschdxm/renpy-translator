"""翻译模式选项 API：深度/轻量/纯批量预设 + 细粒度开关 + 参考条数（存 project_meta）"""
from typing import Any, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..deps import editing, require_project
from ..errors import ApiError
from ..state import AppState

router = APIRouter(tags=['translate-options'])


def _snapshot(state: AppState) -> dict:
    from translate_options import parse_options
    opts = parse_options(state.db.get_meta('translate_options'))
    return dict(opts.to_dict(), revision=int(state.db.get_meta('translate_options_revision') or 0))


@router.get('/current/translate-options')
async def get_translate_options(state: AppState = Depends(require_project)):
    return await state.db_call(_snapshot, state)


class OptionsIn(BaseModel):
    # - 仅给 context_lines：保留当前 preset 和 flags，不触发「自定义」
    # - 给 preset（无 flags）：套用整档预设，保留当前 context_lines（除非同次指定）
    # - 给 flags：在当前基础上微调并置 preset=custom，保留当前 context_lines（除非同次指定）
    expected_revision: Optional[int] = None
    preset: Optional[str] = None
    flags: Optional[dict] = None
    context_lines: Optional[Any] = None


@router.put('/current/translate-options')
async def update_translate_options(req: OptionsIn,
                                   state: AppState = Depends(editing('options.edit', '修改翻译选项'))):
    def _set():
        from translate_options import (
            PRESETS, TranslateOptions, options_from_preset, parse_options,
            validate_context_lines, validate_flags,
        )
        current = parse_options(state.db.get_meta('translate_options'))
        next_cl = current.context_lines
        if req.context_lines is not None:
            try:
                next_cl = validate_context_lines(req.context_lines)
            except ValueError as e:
                raise ApiError(400, 'BAD_CONTEXT_LINES', str(e)) from e

        if req.flags is None and req.preset is None:
            if req.context_lines is None:
                raise ApiError(400, 'BAD_OPTIONS', '未提供可更新的翻译选项')
            opts = TranslateOptions(
                preset=current.preset,
                context_lines=next_cl,
                **current.flags(),
            )
        elif req.flags is None:
            if req.preset not in PRESETS:
                raise ApiError(400, 'BAD_PRESET',
                               f'无效的翻译预设：{req.preset}')
            opts = options_from_preset(req.preset, context_lines=next_cl)
        else:
            merged = current.flags()
            try:
                merged.update(validate_flags(req.flags))
            except ValueError as e:
                raise ApiError(400, 'BAD_FLAGS', str(e)) from e
            opts = TranslateOptions(
                preset='custom',
                context_lines=next_cl,
                **merged,
            )
        revision = int(state.db.get_meta('translate_options_revision') or 0)
        if req.expected_revision != revision:
            raise ApiError(409, 'OPTIONS_CHANGED', '翻译选项已变化，请刷新后重试')
        state.db.set_meta_many({'translate_options': opts.to_json(),
                                'translate_options_revision': str(revision + 1)})
        return dict(opts.to_dict(), revision=revision + 1)

    return await state.db_call(_set)


def _binding(state: AppState):
    with state._config_lock:
        models = state.config_manager.load_all_configs()
        active = state._current_model_config()
        binding = state.db.get_meta('model_config_id') or ''
        revision = int(state.db.get_meta('model_binding_revision') or 0)
        return {
            'binding': binding,
            'legacy': not binding and not revision and bool(state.db.get_meta('model_config_name')),
            'revision': revision,
            'effective': active.config_id if active else '',
            'models': [{'id': item.config_id, 'name': item.name, 'model': item.model}
                       for item in models],
        }


@router.get('/current/model-binding')
async def get_binding(state: AppState = Depends(require_project)):
    return await state.db_call(_binding, state)


class BindingIn(BaseModel):
    binding: str
    expected_revision: int


@router.put('/current/model-binding')
async def bind_model(req: BindingIn, state: AppState = Depends(editing('model.bind', '绑定模型'))):
    def save():
        with state._config_lock:
            if req.expected_revision != int(state.db.get_meta('model_binding_revision') or 0):
                raise ApiError(409, 'BINDING_CHANGED', '模型配置已变化，请刷新后重试')
            if req.binding and not state.config_manager.get_config_by_id(req.binding):
                raise ApiError(409, 'MODEL_REMOVED', '模型配置不存在')
            state.db.set_meta_many({'model_config_id': req.binding,
                                    'model_binding_revision': str(req.expected_revision + 1)})
            state.refresh_translator()
            return _binding(state)
    return await state.db_call(save)
