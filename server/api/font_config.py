"""当前项目的字体配置 API：检测到的字体、替换关系、预览字节。

项目的字体配置存在 project_meta：
- font_default：默认替换字体（软件内字体文件名，空表示用第一个）
- font_replacements：JSON 对象 {字体 id: 替换字体文件名或 null}，
  缺省表示用默认字体，null 表示不替换
导出时由 services.game_export 按这份配置生成字体替换表。
"""
import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel

from ..deps import editing, require_project
from ..errors import ApiError
from ..state import AppState
from .fonts import (FONT_MEDIA, PREVIEW_SAMPLE, FontError, list_font_entries,
                    render_font_preview)

router = APIRouter(prefix='/current/fonts', tags=['fonts'])


class FontConfigError(Exception):
    """字体配置的校验错误，由路由转成 ApiError。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _load_replacements(db) -> dict:
    try:
        value = json.loads(db.get_meta('font_replacements') or '{}')
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _source_locale(language: str) -> str | None:
    """将项目原文语言映射到已有样文，未确定或不支持时不猜测语言。"""
    from services.name_matching.resources import base_language, tag_script_subtag
    from services.translation_targets import TARGETS

    locale = base_language(language)
    if locale == 'zh':
        # 项目语言已将 zh-TW、zh-HK 等地区别名规范化为 zh-Hant。
        locale = 'zh-' + (tag_script_subtag(language) or 'Hans')
    elif locale == 'sr' and tag_script_subtag(language) == 'Latn':
        # 识别器区分两种文字，默认的 sr 样文使用西里尔字母。
        return 'sr-Latn'
    return locale if locale in TARGETS else None


def build_font_config(game_root: Path, db) -> dict:
    """检测结果 + 软件内字体 + 当前配置。

    检测结果里只保留仍然存在的字体 id；默认字体不在软件内时回退到第一个。
    """
    from services.game_fonts import detect_game_fonts, read_font_bytes

    game_root = Path(game_root)
    detected = []
    for f in detect_game_fonts(game_root):
        data = read_font_bytes(game_root, f)
        has_file = data is not None
        detected.append({
            'id': f.id, 'name': f.name, 'path': f.path, 'source': f.source,
            'archive': f.archive, 'has_file': has_file,
            'version': hashlib.sha256(data).hexdigest() if has_file else '',
            'preview': has_file and not f.name.lower().endswith('.ttc'),
        })
    software = list_font_entries()
    names = [e['name'] for e in software]

    default = db.get_meta('font_default') or ''
    if default not in names:
        default = names[0] if names else ''
    ids = {d['id'] for d in detected}
    replacements = {k: v for k, v in _load_replacements(db).items()
                    if k in ids}
    from services.translation_targets import target_info
    stamp = [db.get_meta('translation_project_id'), db.get_meta('workspace_generation'),
             db.get_meta('font_revision'), default, replacements, software, detected]
    revision = hashlib.sha256(json.dumps(stamp, sort_keys=True).encode()).hexdigest()
    return {'target': target_info(db), 'revision': revision,
            'source_locale': _source_locale(db.build_language_config().project_language),
            'detected': detected, 'software': software, 'default': default,
            'replacements': replacements}


def save_font_config(db, default, replacements, detected_ids, software_names):
    """校验后写入 project_meta。

    default 为空表示用软件内第一个字体；替换目标为 null 或空串表示不替换。
    未知字体 id、未知字体名、格式不对都会抛 FontConfigError。
    """
    default = (default or '').strip()
    if default and default not in software_names:
        raise FontConfigError('BAD_FONT', f'软件内没有字体: {default}')
    if not isinstance(replacements, dict):
        raise FontConfigError('BAD_REPLACEMENTS', '替换关系的格式不正确')
    cleaned = {}
    for font_id, target in replacements.items():
        if font_id not in detected_ids:
            raise FontConfigError('BAD_FONT_ID', f'未检测到的字体: {font_id}')
        if target is None or (isinstance(target, str) and not target.strip()):
            cleaned[font_id] = None
            continue
        if not isinstance(target, str) or target not in software_names:
            raise FontConfigError('BAD_FONT', f'软件内没有字体: {target}')
        cleaned[font_id] = target

    db.set_meta_many({'font_default': default, 'font_replacements': json.dumps(cleaned, ensure_ascii=False),
                      'font_revision': str(int(db.get_meta('font_revision') or 0) + 1)})
    return cleaned


def _game_root(state: AppState) -> Path:
    """项目的 Ren'Py 工程根（含 game/ 与 renpy/），建项/更新/导出都以它为准。"""
    return state.project_manager.project_dir(state.current_project) / 'game'


@router.get('')
async def get_font_config(state: AppState = Depends(require_project)):
    return await state.db_call(
        build_font_config, _game_root(state), state.db)


class FontConfigIn(BaseModel):
    expected_revision: str | None = None
    default: str | None = None
    replacements: dict = {}


@router.put('')
async def put_font_config(req: FontConfigIn,
                          state: AppState = Depends(editing('font.edit', '修改字体配置'))):
    game_root = _game_root(state)

    def _apply():
        from rt_home import home
        from services.resource_locks import exclusive
        if not req.expected_revision:
            raise ApiError(428, 'FONT_VERSION_REQUIRED', '缺少条目版本，请刷新后重试')
        with exclusive(Path(home()) / 'fonts'):
            cfg = build_font_config(game_root, state.db)
            if req.expected_revision != cfg['revision']:
                raise ApiError(409, 'FONT_CONFLICT', '保存版本已变化，已保留原草稿，请先对照差异再保存。')
            ids = {f['id'] for f in cfg['detected']}
            names = [f['name'] for f in cfg['software']]
            save_font_config(state.db, req.default, req.replacements, ids, names)
            return build_font_config(game_root, state.db)

    try:
        return await state.db_call(_apply)
    except FontConfigError as e:
        raise ApiError(400, e.code, e.message)


@router.get('/file')
async def font_file(id: str, state: AppState = Depends(require_project)):
    """检测到的某个字体的原始字节，供页面预览。"""
    from services.game_fonts import detect_game_fonts, read_font_bytes

    game_root = _game_root(state)

    def _read():
        # 只按检测结果里的 id 精确匹配，不接受任何路径形式的输入
        for f in detect_game_fonts(game_root):
            if f.id == id:
                return f, read_font_bytes(game_root, f)
        return None, None

    font, data = await state.run_sync(_read)
    if data is None:
        raise ApiError(404, 'FONT_NOT_FOUND', f'未找到该字体的文件: {id}')
    media = FONT_MEDIA.get(Path(font.name).suffix.lower(),
                           'application/octet-stream')
    return Response(content=data, media_type=media)


@router.get('/preview')
async def font_preview(id: str, text: str = PREVIEW_SAMPLE,
                       state: AppState = Depends(require_project)):
    """检测到的某个字体的引擎渲染预览图：浏览器解析不了的字体靠它出预览"""
    from services.game_fonts import detect_game_fonts, read_font_bytes

    game_root = _game_root(state)

    def _render():
        # 只按检测结果里的 id 精确匹配，不接受任何路径形式的输入
        for f in detect_game_fonts(game_root):
            if f.id == id:
                data = read_font_bytes(game_root, f)
                if data is None:
                    return None
                return render_font_preview(data, text)
        return None

    try:
        png = await state.run_sync(_render)
    except FontConfigError as e:
        raise ApiError(400, e.code, e.message)
    except FontError as e:
        raise ApiError(e.status, e.code, e.message)
    if png is None:
        raise ApiError(404, 'FONT_NOT_FOUND', f'未找到该字体的文件: {id}')
    return Response(content=png, media_type='image/png',
                    headers={'Cache-Control': 'no-store'})
