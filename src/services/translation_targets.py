"""项目译入语言。语言代码、区分大小写的脚本标识和物理目录分别处理。"""
from dataclasses import asdict, dataclass, replace
import keyword
from pathlib import PureWindowsPath
import re

from services.name_matching.resources import LANGUAGE_PACKS

DEFAULT = 'zh-Hans'
_NAMES = {
    'en': ('english', 'English'),
    'es': ('spanish', 'Español'),
    'fr': ('french', 'Français'),
    'pt': ('portuguese', 'Português'),
    'it': ('italian', 'Italiano'),
    'de': ('german', 'Deutsch'),
    'nl': ('dutch', 'Nederlands'),
    'sv': ('swedish', 'Svenska'),
    'da': ('danish', 'Dansk'),
    'no': ('norwegian', 'Norsk'),
    'fi': ('finnish', 'Suomi'),
    'pl': ('polish', 'Polski'),
    'cs': ('czech', 'Čeština'),
    'ro': ('romanian', 'Română'),
    'hu': ('hungarian', 'Magyar'),
    'tr': ('turkish', 'Türkçe'),
    'vi': ('vietnamese', 'Tiếng Việt'),
    'id': ('indonesian', 'Bahasa Indonesia'),
    'ms': ('malay', 'Bahasa Melayu'),
    'fil': ('filipino', 'Filipino'),
    'ru': ('russian', 'Русский'),
    'uk': ('ukrainian', 'Українська'),
    'bg': ('bulgarian', 'Български'),
    'sr': ('serbian', 'Српски'),
    'el': ('greek', 'Ελληνικά'),
    'ar': ('arabic', 'العربية'),
    'fa': ('persian', 'فارسی'),
    'he': ('hebrew', 'עברית'),
    'ur': ('urdu', 'اردو'),
    'hi': ('hindi', 'हिन्दी'),
    'bn': ('bengali', 'বাংলা'),
    'mr': ('marathi', 'मराठी'),
    'ta': ('tamil', 'தமிழ்'),
    'te': ('telugu', 'తెలుగు'),
    'zh-Hans': ('chinese', '简体中文'),
    'zh-Hant': ('tchinese', '繁體中文'),
    'ja': ('japanese', '日本語'),
    'ko': ('korean', '한국어'),
    'th': ('thai', 'ไทย'),
    'km': ('khmer', 'ខ្មែរ'),
    'my': ('burmese', 'မြန်မာ'),
}


@dataclass(frozen=True)
class Target:
    locale: str
    name: str
    native: str
    layer: str
    directory: str

    def public(self) -> dict:
        """返回供建项、项目详情及字体预览显示的信息。"""
        return dict(asdict(self), rtl=LANGUAGE_PACKS[self.locale.split('-')[0]].is_rtl)


TARGETS = {
    code: Target(code, {'zh-Hans': '简体中文', 'zh-Hant': '繁体中文'}.get(
        code, LANGUAGE_PACKS[code.split('-')[0]].name_zh), native, layer, layer)
    for code, (layer, native) in _NAMES.items()
}
ALIASES = {
    'zh-Hans': {'chinese', 'schinese', 'chs', 'zhs', 'cn', 'zh', 'ch', 'zh-cn',
                'zh-hans', 'simplified_chinese'},
    'zh-Hant': {'tchinese', 'cht', 'zht', 'zh-tw', 'zh-hant', 'traditional_chinese'},
}


def resolve(locale: str) -> Target:
    """精确匹配公开目标代码，未知值不能回落到简体中文。"""
    if locale not in TARGETS:
        raise ValueError('不支持的翻译目标语言')
    return TARGETS[locale]


def checked_identifier(value: str) -> str:
    """校验导入库中的脚本标识，防止路径、特殊设备名和脚本注入。"""
    if (not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,63}', value)
            or keyword.iskeyword(value) or value.lower() == 'none'
            or PureWindowsPath(value).is_reserved()):
        raise ValueError('请核对项目翻译层标识')
    return value


def infer_locale(layer: str) -> str | None:
    """只识别已知层名，未知标识不推断为其他目标。"""
    for code, target in TARGETS.items():
        if layer.lower() in ALIASES.get(code, {target.layer, code}):
            return code
    return None


def from_db(db) -> Target:
    """读取项目目标。旧库保留原标识及历史目录，读取不改库。"""
    getter = getattr(db, 'get_meta', None)

    def field(key: str) -> str:
        value = getter(key) if callable(getter) else ''
        return value.strip() if isinstance(value, str) else ''

    locale = field('translation_target_locale')
    layer = field('tl_target_language')
    directory = field('tl_target_dir')
    if not locale and layer and not infer_locale(layer):
        raise ValueError('请先在项目语言面板核对旧项目的翻译目标')
    target = resolve(locale or infer_locale(layer) or DEFAULT)
    layer = checked_identifier(layer or target.layer)
    directory = checked_identifier(directory or target.directory)
    verified = field('confirmed_legacy_layer') == f'{target.locale}/{layer}/{directory}'
    if verified and not infer_locale(layer):
        return replace(target, layer=layer, directory=directory)
    if infer_locale(layer) != target.locale or infer_locale(directory) != target.locale:
        raise ValueError('项目翻译目录或写入层与目标语言不一致')
    return replace(target, layer=layer, directory=directory)


def confirm_legacy(db, layer: str, locale: str) -> None:
    """仅补齐旧项目中无可辨识语言的历史层，不改脚本、目录或已有译文。"""
    target = resolve(locale)
    layer = checked_identifier(layer)
    if (db.get_meta('translation_target_locale') or infer_locale(layer)
            or db.get_meta('tl_target_language') != layer):
        raise ValueError('项目已有目标语言或写入层已变化')
    # 历史版本的工作目录固定为 chinese，即使脚本层标识不同。
    directory = checked_identifier(db.get_meta('tl_target_dir') or 'chinese')
    db.set_meta_many({'translation_target_locale': target.locale,
                      'tl_target_dir': directory,
                      'confirmed_legacy_layer': f'{locale}/{layer}/{directory}'})


def save_target(db, target: Target) -> None:
    """新建项目时原子保存目标，旧项目更新不调用此函数。"""
    db.set_meta_many({'translation_target_locale': target.locale,
                      'tl_target_language': target.layer,
                      'tl_target_dir': target.directory})


def ui_reference(db):
    """内置 UI 对照表只有简体译文。其他目标仍使用项目术语。"""
    return db.UI_GLOSSARY if from_db(db).locale == DEFAULT else {}


def target_info(db) -> dict:
    """只读展示无效旧项目，禁止将未核对的元数据用作目录。"""
    try:
        return from_db(db).public()
    except ValueError:
        layer = db.get_meta('tl_target_language') or ''
        can_confirm = bool(layer and not infer_locale(layer) and not db.get_meta('translation_target_locale'))
        return dict(name='待核对', locale='', needs_review=True, can_confirm=can_confirm)
