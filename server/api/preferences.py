"""首次设置与新项目默认值。旧用户选择保留时只记录决定。"""
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, ValidationInfo, field_validator

from services.translation_targets import TARGETS, resolve
from translate_options import PRESETS, TranslateOptions, options_from_preset, validate_flags
from ..originals import folder
from .updates import _SETTING_KEY as CHECK_UPDATES
from ..deps import get_state
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/preferences', tags=['preferences'])

_LANGUAGES = {'ui_locale': ['system', *TARGETS], 'default_target': ['ui', *TARGETS]}


def _match_locale(tag: str) -> str:
    """把桌面语言标签映射到翻译目标目录。中文显式文字系统优先于地区。"""
    base = tag.strip().lower().split('.')[0].split('@')[0]
    language, *parts = base.replace('_', '-').split('-')
    if language == 'zh':
        if 'hans' in parts or 'chs' in parts:
            return 'zh-Hans'
        if {'hant', 'cht', 'tw', 'hk', 'mo'}.intersection(parts):
            return 'zh-Hant'
        return 'zh-Hans'
    aliases = {'nb': 'no', 'nn': 'no', 'iw': 'he', 'in': 'id', 'tl': 'fil'}
    code = aliases.get(language, language)
    return code if code in TARGETS else 'en'


def _desktop_language() -> str:
    if sys.platform == 'win32':
        import ctypes
        import locale

        # 用户显示语言可能与日期、数字使用的区域格式不同。
        kernel = ctypes.windll.kernel32
        lang_id = kernel.GetUserDefaultUILanguage()
        name = ctypes.create_unicode_buffer(85)  # LOCALE_NAME_MAX_LENGTH
        if kernel.LCIDToLocaleName(lang_id, name, len(name), 0):
            return name.value
        return locale.windows_locale.get(lang_id, '')
    if sys.platform == 'darwin':
        languages = subprocess.check_output(
            ['/usr/bin/defaults', 'read', '-g', 'AppleLanguages'],
            stderr=subprocess.DEVNULL, encoding='utf-8', timeout=2)
        match = re.search(r'[a-zA-Z][a-zA-Z_-]*', languages)
        return match[0] if match else ''
    return (os.getenv('LANGUAGE', '').split(':')[0] or os.getenv('LC_ALL')
            or os.getenv('LC_MESSAGES') or os.getenv('LANG', ''))


def _system_locale() -> str:
    try:
        return _match_locale(_desktop_language())
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return 'en'


class Preferences(BaseModel):
    ui_locale: str = Field(default='system', json_schema_extra={'enum': _LANGUAGES['ui_locale']})
    default_target: str = Field(default='ui', json_schema_extra={'enum': _LANGUAGES['default_target']})
    preset: Literal['deep', 'light', 'bulk', 'custom'] = 'deep'
    flags: dict = Field(default_factory=lambda: TranslateOptions().flags())
    context_lines: int = Field(default=3, ge=0, le=200)
    keep_names: bool = False
    style: str = Field(default='', max_length=5000)
    backup: bool = True
    directory: str = ''
    history: int = Field(default=2, ge=0, le=100)
    auto_check: bool = True

    @field_validator('ui_locale', 'default_target')
    @classmethod
    def check_language(cls, value: str, info: ValidationInfo) -> str:
        if value not in _LANGUAGES[info.field_name]:
            raise ValueError('请选择支持的语言')
        return value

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
    import prompt_store
    system_locale = await state.run_sync(_system_locale)
    values = preferences(state)
    return {
        'values': values, 'presets': PRESETS,
        'system_locale': system_locale,
        'runtime_locale': prompt_store.ui_locale(),
        'resolved_locale': system_locale if values.ui_locale == 'system' else values.ui_locale,
        'existing': state.app_db.get_setting('setup_origin') == 'existing',
        'completed': bool(state.app_db.get_setting('setup_done')),
        'home': str(state.root), 'default_dir': str(folder(state, '')),
    }


class RuntimeLocale(BaseModel):
    locale: str = Field(json_schema_extra={'enum': list(TARGETS)})

    @field_validator('locale')
    @classmethod
    def check_locale(cls, value: str) -> str:
        return resolve(value).locale


@router.post('/runtime-locale')
async def sync_runtime_locale(req: RuntimeLocale, state: AppState = Depends(get_state)) -> dict[str, str]:
    """仅在跟随系统时切换后续任务的提示词语言，不写入偏好或项目。"""
    import prompt_store
    if preferences(state).ui_locale != 'system':
        raise ApiError(409, 'UI_LOCALE_FIXED', '软件语言已更改，请重新加载偏好设置')
    prompt_store.set_ui_locale(req.locale)
    return {'runtime_locale': req.locale}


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
    # 旧客户端不会提交语言字段。允许单独改变一项，也允许显式重置为跟随模式。
    omitted = _LANGUAGES.keys() - req.model_fields_set
    if omitted:
        current = preferences(state)
        req = req.model_copy(update={key: getattr(current, key) for key in omitted})
    import prompt_store
    if req.ui_locale != 'system':
        # 先检查内置模板完整性，避免持久化无法再次启动的手动选择。
        prompt_store.localized('dialogue.system', req.ui_locale)
    state.app_db.set_settings({
        'project_defaults': req.model_dump_json(),
        CHECK_UPDATES: '1' if req.auto_check else '0',
        'setup_done': 'saved',
    })
    locale = req.ui_locale if req.ui_locale != 'system' else await state.run_sync(_system_locale)
    # 桌面检测期间另一个窗口可能已经保存了具体语言。
    if req.ui_locale != 'system' or preferences(state).ui_locale == 'system':
        prompt_store.set_ui_locale(locale)
    return {'ok': True, 'runtime_locale': prompt_store.ui_locale()}
