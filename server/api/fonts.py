"""软件内字体 API：列出、添加、删除、预览。

软件不携带字体（版权原因）：字体由用户放进数据根 fonts/，或在
「软件内字体」页面添加（把用户选中的文件复制进数据根）。
"""
import json
import sqlite3
from pathlib import Path

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse, Response

from ..deps import editing, get_state
from ..errors import ApiError
from ..state import AppState

router = APIRouter(prefix='/fonts', tags=['fonts'])

FONT_MEDIA = {'.ttf': 'font/ttf', '.otf': 'font/otf',
              '.ttc': 'font/collection'}
MAX_FONT_BYTES = 200 * 1024 * 1024
# 预览用的固定示例文字（与前端 useFontFace.ts 的 PREVIEW_SAMPLE 保持一致）
PREVIEW_SAMPLE = '天地玄黄 宇宙洪荒'
PREVIEW_TEXT_MAX = 200
PREVIEW_SIZE = 40


class FontError(Exception):
    """字体操作的业务错误，由路由转成 ApiError。"""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _font_dirs() -> list:
    """(来源, 目录)：数据根在前，exe 旁在后。"""
    from rt_home import exe_dir, home
    return [('data', Path(home()) / 'fonts'),
            ('app', Path(exe_dir()) / 'fonts')]


def safe_font_name(name: str) -> str | None:
    """合法的字体文件名返回原样，否则返回 None（拒绝路径穿越、隐藏文件、非字体）。"""
    from services.game_fonts import FONT_SUFFIXES

    n = (name or '').strip()
    if not n or n != Path(n).name or n.startswith('.'):
        return None
    if any(ch in n for ch in '/\\:'):
        return None
    if not n.lower().endswith(FONT_SUFFIXES):
        return None
    return n


def list_font_entries() -> list:
    """软件内字体清单：数据根在前、exe 旁在后，同名只留前者。"""
    from services.game_fonts import FONT_SUFFIXES
    from services.platform_export import digest

    out, seen = [], set()
    for source, d in _font_dirs():
        if not d.is_dir():
            continue
        for f in sorted(d.iterdir()):
            if not f.is_file() or f.suffix.lower() not in FONT_SUFFIXES:
                continue
            if f.name in seen:
                continue
            seen.add(f.name)
            out.append({'name': f.name, 'size': f.stat().st_size,
                        'format': f.suffix.lower().lstrip('.'),
                        'source': source, 'version': digest(f)})
    return out


def find_font_file(name: str) -> Path | None:
    """按名字定位字体文件；名字不合法或不存在返回 None。"""
    n = safe_font_name(name)
    if n is None:
        return None
    for _source, d in _font_dirs():
        p = d / n
        if p.is_file():
            return p
    return None


def projects_using_font(name: str) -> list:
    """把该字体用作默认或替换字体的项目名。"""
    from rt_home import home

    root = Path(home()) / 'projects'
    used = []
    if not root.is_dir():
        return used
    for proj in sorted(root.iterdir()):
        db = proj / 'project.db'
        if not db.is_file():
            continue
        try:
            con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
            try:
                rows = dict(con.execute(
                    "SELECT key, value FROM project_meta "
                    "WHERE key IN ('font_default', 'font_replacements')"
                ).fetchall())
            finally:
                con.close()
        except sqlite3.Error:
            continue
        names = set()
        if rows.get('font_default'):
            names.add(rows['font_default'])
        try:
            repl = json.loads(rows.get('font_replacements') or '{}')
            if isinstance(repl, dict):
                names.update(v for v in repl.values() if v)
        except ValueError:
            pass
        if name in names:
            used.append(proj.name)
    return used


def remove_font(name: str, force: bool = False) -> str:
    from services.resource_locks import exclusive
    from rt_home import home
    with exclusive(Path(home()) / 'fonts'):
        return _remove_font(name, force)


def _remove_font(name: str, force: bool = False) -> str:
    """删除数据根里的字体，返回被删的文件名。

    被项目引用时需要 force；exe 旁的字体只读；名字不合法或不存在抛 FontError。
    """
    n = safe_font_name(name)
    if n is None:
        raise FontError(400, 'BAD_FONT', '字体名不合法')
    from rt_home import home

    target = Path(home()) / 'fonts' / n
    if not target.is_file():
        if find_font_file(n) is not None:
            raise FontError(403, 'FONT_READONLY', '该字体位于程序目录，不能删除')
        raise FontError(404, 'FONT_NOT_FOUND', f'字体不存在: {n}')
    used = projects_using_font(n)
    if used and not force:
        listed = '、'.join(used[:5]) + (' 等' if len(used) > 5 else '')
        raise FontError(409, 'FONT_IN_USE',
                        f'该字体被 {len(used)} 个项目用作替换字体：{listed}')
    target.unlink()
    return n


def _write_font(target: Path, data: bytes):
    from services.resource_locks import exclusive
    with exclusive(target.parent):
        if target.exists():
            raise ApiError(409, 'FONT_EXISTS', f'字体已存在: {target.name}')
        _create_font(target, data)


def _create_font(target: Path, data: bytes):
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def render_font_preview(data: bytes, text: str = PREVIEW_SAMPLE) -> bytes:
    """用 FreeType 把示例文字画成 PNG，返回 PNG 字节。

    浏览器内置的字体解析比游戏引擎严格（表未对齐、字符映射表不规范等都会被
    拒绝），这类字体在页面上加载失败。预览改由这里用游戏引擎同款的 FreeType
    渲染，字体文件本身不动；缺字时画出的就是游戏里的 .notdef 方框。
    """
    import io

    from PIL import Image, ImageDraw, ImageFont

    text = (text or PREVIEW_SAMPLE)[:PREVIEW_TEXT_MAX]
    try:
        # .ttc 取第一个字体；BytesIO 让 rpa 里的字体也能直接渲染
        font = ImageFont.truetype(io.BytesIO(data), PREVIEW_SIZE)
        left, top, right, bottom = font.getbbox(text)
    except OSError as e:
        raise FontError(422, 'FONT_UNRENDERABLE', f'无法渲染该字体: {e}')
    width = max(1, right - left) + 8
    height = int(PREVIEW_SIZE * 1.6)
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    y = (height - (bottom - top)) // 2 - top
    draw.text((4 - left, y), text, font=font, fill=(0, 0, 0, 255))
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()


@router.get('')
async def list_fonts(state: AppState = Depends(get_state)):
    from rt_home import home

    entries = await state.run_sync(list_font_entries)
    return {'fonts': entries, 'dir': str(Path(home()) / 'fonts')}


@router.post('')
async def add_font(file: UploadFile = File(...),
                   state: AppState = Depends(editing('fonts.shared', '修改字体文件', shared=True))):
    name = safe_font_name(file.filename or '')
    if name is None:
        raise ApiError(400, 'BAD_FONT',
                       '只支持 .ttf、.otf、.ttc 字体文件，文件名不能包含路径')
    from rt_home import home

    target = Path(home()) / 'fonts' / name
    if target.exists():
        raise ApiError(409, 'FONT_EXISTS', f'字体已存在: {name}')
    data = await file.read()
    if len(data) > MAX_FONT_BYTES:
        raise ApiError(413, 'FONT_TOO_LARGE', '字体文件超过 200 MB')
    await state.run_sync(_write_font, target, data)
    return {'name': name}


@router.delete('/{name}')
async def delete_font(name: str, force: bool = False,
                      state: AppState = Depends(editing('fonts.shared', '修改字体文件', shared=True))):
    try:
        deleted = await state.run_sync(remove_font, name, force)
    except FontError as e:
        raise ApiError(e.status, e.code, e.message)
    return {'deleted': deleted}


@router.get('/{name}/file')
async def font_file(name: str, state: AppState = Depends(get_state)):
    p = await state.run_sync(find_font_file, name)
    if p is None:
        raise ApiError(404, 'FONT_NOT_FOUND', f'字体不存在: {name}')
    return FileResponse(
        p, media_type=FONT_MEDIA.get(p.suffix.lower(),
                                     'application/octet-stream'))


@router.get('/{name}/preview')
async def font_preview(name: str, text: str = PREVIEW_SAMPLE,
                       state: AppState = Depends(get_state)):
    """引擎渲染的预览图：浏览器解析不了的字体靠它出预览"""
    p = await state.run_sync(find_font_file, name)
    if p is None:
        raise ApiError(404, 'FONT_NOT_FOUND', f'字体不存在: {name}')

    def _render():
        return render_font_preview(p.read_bytes(), text)

    try:
        png = await state.run_sync(_render)
    except FontError as e:
        raise ApiError(e.status, e.code, e.message)
    return Response(content=png, media_type='image/png',
                    headers={'Cache-Control': 'no-store'})
