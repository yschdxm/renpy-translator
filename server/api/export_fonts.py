"""Resolve and render the representative font from the game's export map."""
import hashlib
import io
from pathlib import Path
from urllib.parse import urlencode

from .fonts import MAX_FONT_BYTES, PREVIEW_SIZE

# Keep the target text in sync with useFontFace.ts. The language comes from
# project metadata, so changing the application's display language has no effect.
EXPORT_FONT_SAMPLES = {
    'zh-Hans': '天地玄黄 宇宙洪荒',
    'zh-Hant': '天地玄黃 宇宙洪荒',
    'ja': 'こんにちは 世界',
    'ko': '안녕하세요 세계',
    'en': 'Hello world',
    'es': '¡Hola, mañana!',
    'fr': 'Bonjour, déjà été',
    'pt': 'Olá, coração',
    'it': 'Ciao, perché sì',
    'de': 'Hallo, Grüße schön',
    'nl': 'Hallo, wereld',
    'sv': 'Hej, åäö värld',
    'da': 'Hej, æøå verden',
    'no': 'Hei, æøå verden',
    'fi': 'Hei, ääkköset',
    'pl': 'Zażółć gęślą',
    'cs': 'Příliš žluťoučký',
    'ro': 'Bună, țară școală',
    'hu': 'Helló, árvíztűrő',
    'tr': 'Merhaba, çağrı ışığı',
    'vi': 'Xin chào thế giới',
    'id': 'Halo dunia',
    'ms': 'Helo dunia',
    'fil': 'Kamusta mundo',
    'ru': 'Привет мир',
    'uk': 'Привіт світ',
    'bg': 'Здравей свят',
    'sr': 'Здраво свете',
    'el': 'Γεια σου κόσμε',
    'ar': 'مرحبا بالعالم',
    'fa': 'سلام دنیا',
    'he': 'שלום עולם',
    'ur': 'سلام دنیا',
    'hi': 'नमस्ते दुनिया',
    'mr': 'नमस्कार जग',
    'bn': 'হ্যালো বিশ্ব',
    'ta': 'வணக்கம் உலகம்',
    'te': 'నమస్కారం ప్రపంచం',
    'th': 'สวัสดีชาวโลก',
    'km': 'សួស្តីពិភពលោក',
    'my': 'မင်္ဂလာပါ ကမ္ဘာ',
}


def mapped_preview_font(game_root: Path, default: str, replacements: str) -> Path | None:
    """Prefer the default when it is mapped, then the first actual override."""
    from services.game_export import plan_font_replacements
    from services.game_fonts import list_software_fonts

    paths = list_software_fonts()
    if not paths:
        return None
    table, default, _, _ = plan_font_replacements(game_root, paths, default, replacements)
    mapped = {path for path, _, _ in table.values()}
    if f'fonts/{default}' in mapped:
        return next(p for p in paths if p.name == default)
    return next((p for p in paths if f'fonts/{p.name}' in mapped), None)


def read_preview_font(path: Path) -> bytes | None:
    """Read only a bounded file within the enumerated software font directory."""
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_relative_to(path.parent.resolve()):
            return None
        if resolved.stat().st_size > MAX_FONT_BYTES:
            return None
        with resolved.open('rb') as font:
            data = font.read(MAX_FONT_BYTES + 1)
        if 0 < len(data) <= MAX_FONT_BYTES:
            return data
    except (OSError, RuntimeError):
        pass
    return None


def font_revision(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _coverage(data: bytes, sample: str) -> tuple[str, list[str]]:
    """Probe isolated glyphs with FreeType, with shaping and fallback disabled."""
    from PIL import ImageFont

    font = ImageFont.truetype(io.BytesIO(data), PREVIEW_SIZE, layout_engine=ImageFont.Layout.BASIC)

    def glyph(character: str) -> tuple:
        bitmap = font.getmask(character)
        return bitmap.size, bytes(bitmap)

    # FreeType uses this face's .notdef glyph for missing code points. Two
    # unassigned noncharacters help detect fonts with unusual cmap coverage.
    notdef = glyph('\U0010ffff')
    if notdef != glyph(chr(0xFFFFE)):
        return 'unknown', []
    missing = [ch for ch in dict.fromkeys(sample) if not ch.isspace() and glyph(ch) == notdef]
    return ('missing' if missing else 'covered'), missing


def build_font_preview(project: str, game_root: Path, locale: str,
                       default: str, replacements: str, sid: str) -> dict | None:
    """Describe a mapped font for a known target; omit URLs for unusable files."""
    sample = EXPORT_FONT_SAMPLES.get(locale)
    path = mapped_preview_font(game_root, default, replacements) if sample else None
    if path is None:
        return None
    preview = dict(name=path.name, src=None, fallback_src=None, available=False,
                   coverage='unknown', missing_chars=[])
    data = read_preview_font(path)
    if data is None:
        return preview
    try:
        coverage, missing = _coverage(data, sample)
    except (OSError, ValueError, OverflowError):
        return preview
    query = urlencode(dict(project=project, name=path.name, locale=locale, revision=font_revision(data)))
    base = f'/api/sessions/{sid}/export/font'
    # The download identifies the actual font. The export UI uses its FreeType
    # image so that missing glyphs cannot be replaced by the browser's fonts.
    return preview | dict(
        src=f'{base}/file?{query}', fallback_src=f'{base}/preview?{query}',
        coverage=coverage, missing_chars=missing,
    )
