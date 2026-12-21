"""翻译模式选项：深度/轻量/纯批量三档预设 + 细粒度开关 + 参考条数

存 project_meta['translate_options']（JSON 字符串），缺省 = deep 全开、
context_lines = 3。
- 选预设写全量 flags，保留当前 context_lines；
- 手动微调任一 flags 开关 → preset='custom'，保留当前 context_lines；
- 仅修改 context_lines → 保留当前 preset 与 flags（不触发「自定义」）。

设计约束：
- 可关段都是提示词尾部的 [[?token]] 可选段，装配处传空串即整段消失
  （prompt_store.render_text），不要挪到模板前部——会打断前缀缓存；
- term_extract 是例外（规则段是模板静态正文）：关闭时落库侧仍丢弃 terms，
  内置模板按请求移除术语提取要求，自定义模板保持原文。
"""
import json
from dataclasses import dataclass

PROFILE_MODES = ('full', 'advice_only', 'off')
FLAG_KEYS = ('term_extract', 'glossary', 'names', 'style_guide', 'character_profile', 'context')
DEFAULT_CONTEXT_LINES = 3
MAX_CONTEXT_LINES = 200

PRESETS = {
    # 深度：全效果（现状默认）——人物特征/术语/风格/上下文齐上
    'deep': {'term_extract': True, 'glossary': True, 'names': True,
             'style_guide': True, 'character_profile': 'full', 'context': True},
    # 轻量：低成本高收益项——留术语表（短静态、缓存友好、防人名漂移）
    # 与「翻译建议」（档案里对译法约束最强、又便宜的一段）
    'light': {'term_extract': False, 'glossary': True, 'names': True,
              'style_guide': False, 'character_profile': 'advice_only', 'context': False},
    # 纯批量：无附加效果，最快最省
    'bulk': {'term_extract': False, 'glossary': False, 'names': False,
             'style_guide': False, 'character_profile': 'off', 'context': False},
}

PRESET_LABELS = {'deep': '深度', 'light': '轻量', 'bulk': '纯批量', 'custom': '自定义'}


@dataclass
class TranslateOptions:
    preset: str = 'deep'
    term_extract: bool = True
    glossary: bool = True
    names: bool = True          # 人名表注入（与术语表解耦——关术语不丢人名）
    style_guide: bool = True
    character_profile: str = 'full'
    context: bool = True
    context_lines: int = DEFAULT_CONTEXT_LINES  # 独立整数字段，允许 0

    def flags(self) -> dict:
        return {
            'term_extract': self.term_extract,
            'glossary': self.glossary,
            'names': self.names,
            'style_guide': self.style_guide,
            'character_profile': self.character_profile,
            'context': self.context,
        }

    def to_dict(self) -> dict:
        return {
            'preset': self.preset,
            'flags': self.flags(),
            'context_lines': self.context_lines,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


def options_from_preset(name: str,
                        context_lines: int = DEFAULT_CONTEXT_LINES) -> TranslateOptions:
    flags = PRESETS.get(name, PRESETS['deep'])
    preset = name if name in PRESETS else 'deep'
    cl = context_lines if (type(context_lines) is int and 0 <= context_lines <= MAX_CONTEXT_LINES) else DEFAULT_CONTEXT_LINES
    return TranslateOptions(preset=preset, context_lines=cl, **flags)


def has_explicit_context_lines(raw) -> bool:
    """判断 project_meta['translate_options'] 是否已显式存有 context_lines（含 0）。"""
    if not raw:
        return False
    try:
        data = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        return False
    if not isinstance(data, dict) or 'context_lines' not in data:
        return False
    val = data['context_lines']
    return type(val) is int and 0 <= val <= MAX_CONTEXT_LINES


def parse_options(raw) -> TranslateOptions:
    """project_meta 值 → TranslateOptions；坏数据/缺省一律回退 deep + context_lines=3"""
    if not raw:
        return options_from_preset('deep')
    try:
        data = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        return options_from_preset('deep')
    if not isinstance(data, dict):
        return options_from_preset('deep')

    preset = data.get('preset') or 'deep'
    flags_src = data.get('flags') or PRESETS.get(preset, PRESETS['deep'])
    flags = dict(PRESETS['deep'])
    if isinstance(flags_src, dict):
        for k in FLAG_KEYS:
            if k in flags_src:
                flags[k] = flags_src[k]
    if flags['character_profile'] not in PROFILE_MODES:
        flags['character_profile'] = 'full'
    for k in ('term_extract', 'glossary', 'names', 'style_guide', 'context'):
        flags[k] = bool(flags[k])
    if preset not in PRESET_LABELS:
        preset = 'custom'
    raw_cl = data.get('context_lines', DEFAULT_CONTEXT_LINES)
    context_lines = (
        raw_cl if (type(raw_cl) is int and 0 <= raw_cl <= MAX_CONTEXT_LINES)
        else DEFAULT_CONTEXT_LINES
    )
    return TranslateOptions(preset=preset, context_lines=context_lines, **flags)


def validate_flags(flags: dict) -> dict:
    """API 入参校验：枚举外/类型错抛 ValueError"""
    out = {}
    for k in FLAG_KEYS:
        if k not in flags:
            continue
        v = flags[k]
        if k == 'character_profile':
            if v not in PROFILE_MODES:
                raise ValueError('character_profile 只能是 full/advice_only/off')
            out[k] = v
        else:
            if not isinstance(v, bool):
                raise ValueError(f'{k} 必须是布尔值')
            out[k] = v
    return out


def validate_context_lines(value) -> int:
    """校验参考条数（允许 0，非负整数且不超过上限）。"""
    if type(value) is not int:
        raise ValueError('context_lines 必须为非负整数')
    if value < 0 or value > MAX_CONTEXT_LINES:
        raise ValueError(f'context_lines 需在 0 到 {MAX_CONTEXT_LINES} 之间')
    return value
