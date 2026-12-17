"""首次设置与新项目默认值。旧用户选择保留时只记录决定。"""
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from translate_options import PRESETS, TranslateOptions, options_from_preset, validate_flags
from ..originals import folder
from .updates import _SETTING_KEY as CHECK_UPDATES
from ..deps import get_state
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/preferences', tags=['preferences'])


class Preferences(BaseModel):
    preset: Literal['deep', 'light', 'bulk', 'custom'] = 'deep'
    flags: dict = Field(default_factory=lambda: TranslateOptions().flags())
    context_lines: int = Field(default=3, ge=0, le=200)
    keep_names: bool = False
    style: str = Field(default='', max_length=5000)
    backup: bool = True
    directory: str = ''
    history: int = Field(default=2, ge=0, le=100)
    auto_check: bool = True

    @field_validator('flags')
    @classmethod
    def check_flags(cls, v):
        return {**TranslateOptions().flags(), **validate_flags(v)}

    def options(self):
        if self.preset == 'custom':
            return TranslateOptions(
                preset='custom', context_lines=self.context_lines, **self.flags)
        return options_from_preset(self.preset, context_lines=self.context_lines)


def preferences(state):
    raw = state.app_db.get_setting('project_defaults')
    # 尚未选择的旧用户（包括直接使用 API 的用户）沿用原本不备份的行为。
    prefs = Preferences.model_validate_json(raw) if raw else Preferences(
        backup=state.app_db.get_setting('setup_origin') != 'existing')
    prefs.auto_check = state.app_db.get_setting(CHECK_UPDATES, '1') != '0'
    return prefs


@router.get('')
async def read_preferences(state: AppState = Depends(get_state)):
    return {
        'values': preferences(state), 'presets': PRESETS,
        'existing': state.app_db.get_setting('setup_origin') == 'existing',
        'completed': bool(state.app_db.get_setting('setup_done')),
        'home': str(state.root), 'default_dir': str(folder(state, '')),
    }


@router.post('/keep')
async def keep_preferences(state: AppState = Depends(get_state)):
    state.app_db.set_setting('setup_done', 'kept')
    return {'ok': True}


@router.put('')
async def save_preferences(req: Preferences, state: AppState = Depends(get_state)):
    req.directory = req.directory.strip()
    if req.directory:
        path = Path(req.directory)
        if not path.is_absolute() or not path.is_dir():
            raise ApiError(400, 'BAD_PATH', '请选择已存在的绝对目录')
        if path.resolve().is_relative_to(state.root.resolve()):
            raise ApiError(400, 'BAD_PATH', '数据目录内请使用默认位置，其他位置请选择外部目录')
        req.directory = str(path.resolve())
    state.app_db.set_setting('project_defaults', req.model_dump_json())
    state.app_db.set_setting(CHECK_UPDATES, '1' if req.auto_check else '0')
    state.app_db.set_setting('setup_done', 'saved')
    return {'ok': True}
