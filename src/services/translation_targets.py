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

# ISO 639-2（兼收 B/T 两套代码）、Steam API 标识和常见译包名。
# 仅匹配列出的完整标识。无文字信息的 chi/zho 不能区分简繁。
_NAMES_BY_LOCALE = {
    'en': 'eng', 'es': 'spa espanol castellano', 'fr': 'fre fra francais',
    'pt': 'por portugues', 'it': 'ita', 'de': 'ger deu', 'nl': 'dut nld',
    'sv': 'swe', 'da': 'dan', 'no': 'nor', 'fi': 'fin', 'pl': 'pol',
    'cs': 'cze ces cestina', 'ro': 'rum ron romana', 'hu': 'hun',
    'tr': 'tur turkce', 'vi': 'vie tieng_viet tiengviet',
    'id': 'ind bahasa_indonesia', 'ms': 'may msa bahasa_melayu',
    'fil': 'tl tgl tagalog pilipino', 'ru': 'rus russkiy', 'uk': 'ukr',
    'bg': 'bul', 'sr': 'srp srpski', 'el': 'gre ell hellenic',
    'ar': 'ara', 'fa': 'per fas farsi', 'he': 'heb iw', 'ur': 'urd',
    'hi': 'hin हिंदी', 'bn': 'ben bangla', 'mr': 'mar', 'ta': 'tam', 'te': 'tel',
    'zh-Hans': (
        'schinese chs zhs zh_chs zh_cn zh_sg zh_hans_cn zh_hans_sg zhcn zhsg zhhans '
        'simplified_chinese chinese_simplified simplifiedchinese chinesesimplified '
        'chinese_simp chinese_s simplified_cn 简体 简中 简体中文 简体汉语 簡體中文 簡體'
    ),
    'zh-Hant': (
        'cht zht zh_cht zh_tw zh_hk zh_mo zh_hant_tw zh_hant_hk zh_hant_mo zhtw zhhk zhmo zhhant '
        'traditional_chinese chinese_traditional traditionalchinese chinesetraditional '
        'chinese_trad chinese_t 繁体 繁中 繁体中文 繁體中文 繁體'
    ),
    'ja': 'jpn jp nihongo', 'ko': 'kor koreana hangul', 'th': 'tha',
    'km': 'khm central_khmer', 'my': 'bur mya myanmar',
}

# 地域、文字和书面标准不能仅凭同一基础语言自动合并。显式登记，
# 避免把 en_mod、pt_fan 等自定义层识别为已知变体。
_VARIANTS = {
    'en': 'en_us en_gb en_uk en_au en_ca en_nz en_in en_za american_english british_english english_us english_uk',
    'es': ('es_es es_mx es_ar es_cl es_co es_pe es_us es_419 es_latam latam spanish_latam '
           'spanish_latin_america latin_american_spanish spanish_spain mexican_spanish'),
    'fr': 'fr_fr fr_ca fr_be fr_ch french_france canadian_french french_canadian french_canada',
    'pt': ('pt_pt pt_br ptbr ptpt brazilian brazilian_portuguese portuguese_brazil '
           'portuguese_brazilian portuguese_portugal european_portuguese portugues_brasil'),
    'it': 'it_it it_ch', 'de': 'de_de de_at de_ch', 'nl': 'nl_nl nl_be',
    'sv': 'sv_se sv_fi', 'da': 'da_dk',
    'no': 'no_no nb nn nob nno nb_no nn_no bokmal bokmål nynorsk norwegian_bokmal norwegian_nynorsk',
    'fi': 'fi_fi', 'pl': 'pl_pl', 'cs': 'cs_cz', 'ro': 'ro_ro ro_md',
    'hu': 'hu_hu', 'tr': 'tr_tr tr_cy', 'vi': 'vi_vn', 'id': 'id_id',
    'ms': 'ms_my ms_bn ms_sg', 'fil': 'fil_ph tl_ph',
    'ru': 'ru_ru ru_ua ru_kz', 'uk': 'uk_ua', 'bg': 'bg_bg',
    'sr': 'sr_rs sr_latn sr_cyrl sr_latn_rs sr_cyrl_rs serbian_latin serbian_cyrillic',
    'el': 'el_gr el_cy',
    'ar': ('ar_001 ar_ae ar_bh ar_dz ar_eg ar_iq ar_jo ar_kw ar_lb ar_ly ar_ma ar_om '
           'ar_ps ar_qa ar_sa ar_sd ar_sy ar_tn ar_ye'),
    'fa': 'fa_ir fa_af', 'he': 'he_il iw_il', 'ur': 'ur_pk ur_in',
    'hi': 'hi_in', 'bn': 'bn_bd bn_in', 'mr': 'mr_in', 'ta': 'ta_in ta_lk ta_my ta_sg',
    'te': 'te_in', 'ja': 'ja_jp', 'ko': 'ko_kr ko_kp', 'th': 'th_th', 'km': 'km_kh', 'my': 'my_mm',
}

# 老版本已把这三个短名写入简中项目。仅元数据推断保留该行为。
_LEGACY_CHINESE = {'zh', 'ch', 'cn'}


def _key(value: str) -> str:
    return value.lower().replace('-', '_')


ALIASES = {
    code: {_key(name) for name in (code, target.layer, target.name, target.native,
                                   target.native.replace(' ', '_'), *_NAMES_BY_LOCALE[code].split())}
    for code, target in TARGETS.items()
}


def _identifier_index() -> dict[str, tuple[str, str]]:
    index = {}
    for locale, aliases in ALIASES.items():
        for kind, names in (('alias', aliases), ('variant', _VARIANTS.get(locale, '').split())):
            for name in names:
                if name in index or name in _LEGACY_CHINESE:
                    raise ValueError(f'重复的翻译层标识：{name}')
                index[name] = (locale, kind)
    return index


_IDENTIFIERS = _identifier_index()


def classify_identifier(value: str, target: Target) -> str:
    """只读比较一个原始标识与项目实际写入层，不改写标识或授予写入权限。

    逐字相同为 exact，明确同语别名为 alias，需确认的地域或文字变体为
    variant，明确其他目标（含另一简繁体）为 foreign。空值、仅大小写
    不同、自定义或含义不明的标识返回 unknown，不抛出未知语言异常。
    """
    if not value:
        return 'unknown'
    if value == target.layer:
        return 'exact'
    if value.lower() == target.layer.lower():
        return 'unknown'
    match = _IDENTIFIERS.get(_key(value))
    if match is None:
        return 'unknown'
    locale, kind = match
    return kind if locale == target.locale else 'foreign'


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
    """只读推断旧库和目录的目标语言，未知返回 None。不能据此授权合并或删除。"""
    key = _key(layer)
    if key in _LEGACY_CHINESE:
        return DEFAULT
    match = _IDENTIFIERS.get(key)
    return match[0] if match else None


def from_db(db) -> Target:
    """读取项目目标。旧库保留原标识及历史目录，读取不改库。"""
    getter = getattr(db, 'get_meta', None)

    def field(key: str) -> str:
        value = getter(key) if callable(getter) else ''
        return value.strip() if isinstance(value, str) else ''

    locale = field('translation_target_locale')
    layer = field('tl_target_language')
    directory = field('tl_target_dir')
    inferred = infer_locale(layer)
    if not locale and layer and not inferred:
        raise ValueError('请先在项目语言面板核对旧项目的翻译目标')
    target = resolve(locale or inferred or DEFAULT)
    layer = checked_identifier(layer or target.layer)
    directory = checked_identifier(directory or target.directory)
    verified = field('confirmed_legacy_layer') == f'{target.locale}/{layer}/{directory}'
    inferred = infer_locale(layer)  # 补齐缺失层名后再核对实际写入层。
    if verified and not inferred:
        return replace(target, layer=layer, directory=directory)
    # 旧版手工确认过的自定义层可能已被新词表收录。只兼容原来的固定目录，
    # 仍要求确认记录与实际层、目录、识别出的目标语言完全一致。
    legacy_dir = (verified and locale == inferred and locale != 'zh-Hant' and directory == 'chinese'
                  and layer.lower() not in (target.layer, target.locale.lower()))
    if inferred != target.locale or (infer_locale(directory) != target.locale and not legacy_dir):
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
