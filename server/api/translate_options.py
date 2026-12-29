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
    return opts.to_dict()


@router.get('/current/translate-options')
async def get_translate_options(state: AppState = Depends(require_project)):
    return await state.run_sync(_snapshot, state)


class OptionsIn(BaseModel):
    # - 仅给 context_lines：保留当前 preset 和 flags，不触发「自定义」
    # - 给 preset（无 flags）：套用整档预设，保留当前 context_lines（除非同次指定）
    # - 给 flags：在当前基础上微调并置 preset=custom，保留当前 context_lines（除非同次指定）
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
        state.db.set_meta('translate_options', opts.to_json())
        return opts.to_dict()

    return await state.run_sync(_set)
