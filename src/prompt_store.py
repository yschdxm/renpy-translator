"""提示词模板注册表：自定义覆盖 + 渲染 + 恢复默认

模板语法只有两种标签加注释：
- [[token]] 纯注入；值空 → 空串；未注册 token 原样保留
- [[?token]] 可选段落：注入值，且标记本自然段可选——值空时整段
  （空行分隔的文本块，含标题等静态文字）连同相邻一个空行一起消失
- # 开头的行是注释（## 除外），发送给模型前自动剔除

生效文本解析顺序：项目覆盖（project_meta['prompt_overrides']）>
全局覆盖（home()/config/prompts.json）> 代码默认（prompt_defaults）。
覆盖映射整体换引用（不原地改），并发线程读侧取一次引用即得一致快照。

调用方约定：build_* 签名不变，内部 prompt_store.render(id, **kw)；
动态数据（术语表/台词/JSON 等）由调用方算好传入占位符，不写进模板。
"""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import json
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from prompt_defaults import DEFAULT_TEXTS
from services.translation_targets import DEFAULT, TARGETS, from_db, resolve


@dataclass(frozen=True)
class PromptDef:
    id: str
    category: str
    name: str
    description: str
    default_text: str
    placeholders: dict = field(default_factory=dict)      # token -> 说明
    value_titles: dict = field(default_factory=dict)      # token -> 随值注入的标题
    contract_anchors: tuple = ()                          # 解析器依赖锚点
    cache_note: str = ''                                  # prompt 缓存契约备注
    version: int = 1                                      # 模板版本（变更后使相关审查缓存失效）


# 分类顺序即设置页展示顺序
_CATEGORIES = ('对话', 'UI', '人名', '人物分析', '分析', '预筛', '图谱', '导出', '重试', '语言规则')


def _p(pid, category, name, description, placeholders=None,
       titles=None, anchors=(), cache_note='', version=1):
    if '[[target_language]]' in DEFAULT_TEXTS[pid]:
        placeholders = dict(placeholders or {}, target_language='项目目标语言')
        if '[[target_language_rules]]' in DEFAULT_TEXTS[pid]:
            placeholders['target_language_rules'] = '所选目标的语言规则'
        version += 1
    return PromptDef(
        id=pid, category=category, name=name, description=description,
        default_text=DEFAULT_TEXTS[pid], placeholders=placeholders or {},
        value_titles=titles or {}, contract_anchors=tuple(anchors),
        cache_note=cache_note, version=version)


REGISTRY: dict = {
    d.id: d for d in [
        _p('dialogue.system', '对话', '对话翻译 · 系统提示词',
           '单句/对话翻译的角色设定、规则与翻译风格。',
           {'style_guide': '作品风格指南（标题随内容注入，空则整段消失）',
            'characters_text': '人名对照表（按批匹配注入，空则不出现）',
            'glossary_text': '内置 UI 字符串参考和术语表（按批匹配，分节注入，空则不出现）',
            'character_profile': '角色特征（自动追加，空则不出现）'},
           titles={'style_guide': '【作品风格指南】'},
           anchors=('【请翻译以下文本】', '代码标记规则', '术语提取规则')),
        _p('dialogue.user', '对话', '对话翻译 · 用户提示词',
           '单句对话翻译的输入格式与输出协议。',
           {'context_before_block': '前文参考块（标题随内容注入，空则整段消失）',
            'text': '待翻译原文（标题【请翻译以下文本】随内容注入）',
            'character': '说话角色（空则整段消失）',
            'context_after_block': '后文参考块（标题随内容注入，空则整段消失）'},
           titles={'context_before_block': '【前文参考 - 用于理解剧情和翻译风格】',
                   'text': '【请翻译以下文本】',
                   'context_after_block': '【后文参考 - 用于理解剧情走向】'},
           anchors=('【请翻译以下文本】', '【术语】', '【输出格式】')),
        _p('dialogue.batch_user', '对话', '批翻译 · 用户提示词',
           '批量翻译的 JSON 输入格式与提交要求。',
           {'context_before_block': '前文参考块（标题随内容注入，空则整段消失）',
            'items_json': '待译条目 JSON 数组（标题随内容注入）', 'count': '本批条数'},
           titles={'context_before_block': '【前文参考 - 用于理解剧情和翻译风格】',
                   'items_json': '【请翻译以下 JSON 数组中每一项的 text 字段，共 [[count]] 条】'},
           anchors=('submit_translations', 'translations', 'terms'),
           cache_note='批翻译 tool schema（submit_translations 参数结构）不开放编辑，'
                      '修改字段说明时勿偏离 schema'),
        _p('ui.system', 'UI', 'UI 翻译 · 系统提示词',
           '界面文字翻译的角色设定与风格。',
           {'style_guide': '作品风格指南（标题随内容注入，空则整段消失）',
            'characters_text': '人名对照表（按批匹配注入，空则不出现）',
            'glossary_text': '内置 UI 字符串参考和术语表（按批匹配，分节注入，空则不出现）'},
           titles={'style_guide': '【作品风格指南】'},
           anchors=('代码标记规则', '术语提取规则')),
        _p('ui.user', 'UI', 'UI 翻译 · 用户提示词',
           '界面文字翻译的输入格式与输出协议。',
           {'text': '待翻译原文'}, anchors=('【术语】',)),
        _p('ui.context', 'UI', 'UI 翻译 · 上下文包装',
           '界面文字翻译的出处提示与前后文参考包装。',
           {'context_hint': '出处提示（标题随内容注入，空则整段消失）',
            'context_before_block': '前文参考块（标题随内容注入，空则整段消失）',
            'context_after_block': '后文参考块（标题随内容注入，空则整段消失）'},
           titles={'context_hint': '【出处提示】',
                   'context_before_block': '【前文参考（仅帮助理解，勿输出其译文）】',
                   'context_after_block': '【后文参考（仅帮助理解，勿输出其译文）】'}),
        _p('name.system', '人名', '人名翻译 · 系统提示词',
           '人名音译/意译规则。',
           {'glossary_text': '术语表+人名对照表（自动追加，空则不出现）'},
           anchors=('只返回译名',)),
        _p('name.user', '人名', '人名翻译 · 用户提示词',
           '单个人名的翻译请求。', {'name': '待翻译人名'}),
        _p('name_review.initial', '人名', '人名关联审查 · 初审提示词',
           '人名关联初审阶段的批量判定模板。',
           {'items_json': '待审条目 JSON 数组'},
           anchors=('key', 'status', 'confidence', 'links'),
           version=4),
        _p('name_review.refine', '人名', '人名关联审查 · 精审提示词',
           '人名关联第二轮/深度/单条精审模板（含上下文与文件出处）。',
           {'items_json': '待精审条目 JSON 数组'},
           anchors=('key', 'status', 'confidence', 'links'),
           version=4),
        _p('name_review.verify', '人名', '人名关联审查 · 独立核实提示词',
           '人名关联第三轮实质分歧独立核实模板。',
           {'items_json': '存在实质分歧的条目 JSON 数组'},
           anchors=('key', 'status', 'confidence', 'links'),
           version=4),
        _p('name_review.positions', '人名', '人名关联审查 · 逐处位置指令',
           '条目包含 positions 字段时前置注入的逐处回答协议。',
           anchors=('positions', 'answers', 'occurrence_id', 'decision', 'ask=true')),
        _p('name_advice.batch', '人名', '人名与疑似新名建议 · 批量提示词',
           '角色策略、同名/共享动态拼写与疑似新名批量审查模板。',
           {'items_json': '待分析条目 JSON 数组'},
           anchors=('key', 'action', 'confidence', 'reason', 'set_policy', 'add_alias')),
        _p('name.analyze_only', '人物分析', '角色分析 · 仅分析',
           '仅分析角色特征（不译名）。',
           {'en_name': '角色名', 'lines_text': '台词内容',
            'batch_idx1': '当前批次号（从 1 起）', 'total_batches': '总批次',
            'dict_block': '项目术语表（包含所有提取来源，空则省略）',
            'style_signals': '风格线索（自动统计，标题随内容注入，空则整段消失）'},
           titles={'style_signals': '【检测到的风格线索】（自动统计，供重点核对）：'},
           anchors=('性格特点', '说话风格', '翻译建议')),
        _p('name.translate_analyze', '人物分析', '角色分析 · 翻译+分析',
           '人名翻译与角色分析一次完成（主入口）。',
           {'en_name': '角色名', 'lines_text': '台词内容',
            'batch_idx1': '当前批次号（从 1 起）', 'total_batches': '总批次',
            'dict_block': '人名表与项目术语表（包含所有提取来源，空则省略）',
            'style_signals': '风格线索（自动统计，标题随内容注入，空则整段消失）'},
           titles={'dict_block': '人名表与术语表（供参考）：',
                   'style_signals': '【检测到的风格线索】（自动统计，供重点核对）：'},
           anchors=('【人名翻译】', '译名', '【人物分析】', '翻译建议')),
        _p('name.continue', '人物分析', '角色分析 · 续段补充',
           '多批台词时后续批次的补充分析。',
           {'en_name': '角色名', 'lines_text': '台词内容',
            'batch_idx1': '当前批次号（从 1 起）', 'total_batches': '总批次',
            'prev_summaries': '前几批分析摘要'}),
        _p('name.merge', '人物分析', '角色分析 · 多段合并',
           '把多批分析合并为完整人物报告。',
           {'name': '角色名', 'summaries_text': '各批分析摘要'},
           anchors=('性格特点', '翻译建议')),
        _p('analysis.system', '分析', '通用分析 · 系统提示词',
           '所有 analyze_text 调用共用的系统提示词（角色/关系/场景/自愈）。'),
        _p('style_guide', '分析', '作品风格指南 · 生成提示词',
           '从台词抽样分析并生成风格指南。',
           {'sample': '台词抽样'}, anchors=('【题材基调】', '【翻译基调建议】')),
        _p('screener.coarse_a', '预筛', '内嵌预筛 · 粗筛变体 A',
           '内嵌字符串翻译价值粗筛（投票变体 1/3）。',
           {'items_json': '候选 JSON 数组'},
           anchors=('keep', 'reason', 'id'),
           cache_note='三变体须保持互异（票间去相关依赖措辞差异）'),
        _p('screener.coarse_b', '预筛', '内嵌预筛 · 粗筛变体 B',
           '内嵌字符串翻译价值粗筛（投票变体 2/3）。',
           {'items_json': '候选 JSON 数组'},
           anchors=('keep', 'reason', 'id'),
           cache_note='三变体须保持互异（票间去相关依赖措辞差异）'),
        _p('screener.coarse_c', '预筛', '内嵌预筛 · 粗筛变体 C',
           '内嵌字符串翻译价值粗筛（投票变体 3/3）。',
           {'items_json': '候选 JSON 数组'},
           anchors=('keep', 'reason', 'id'),
           cache_note='三变体须保持互异（票间去相关依赖措辞差异）'),
        _p('screener.refine_system', '预筛', '内嵌预筛 · 精审系统提示词',
           'agentic 精审的判定标准与工具使用纪律。',
           anchors=('submit_verdicts', 'keep', 'evidence')),
        _p('screener.anchor_section', '预筛', '内嵌预筛 · 灰区复核锚定段',
           '灰区复核模式追加段（维持原判语义）。',
           anchors=('维持原判',)),
        _p('screener.verdict_partial_followup', '预筛', '内嵌预筛 · 判决补齐追问',
           'submit_verdicts 提交不全时的追问。',
           {'accepted_count': '已受理条数', 'total_count': '本批总数',
            'err_note': '提交错误说明（空则整段消失）',
            'missing_ids': '缺失 id 列表'},
           anchors=('submit_verdicts',)),
        _p('screener.verdict_text_followup', '预筛', '内嵌预筛 · 文本兜底追问',
           '模型返回文本而非工具调用时的追问。',
           {'missing_ids': '缺失 id 列表'}, anchors=('submit_verdicts',)),
        _p('screener.round_limit_force', '预筛', '内嵌预筛 · 轮数上限强制提交',
           '精审轮数耗尽时要求立即输出判决。',
           {'missing_ids': '缺失 id 列表（空则整段消失）'}),
        _p('relation.prompt', '图谱', '关系推断 · 提示词',
           '从角色清单推断人物关系与阵营。',
           {'game': '游戏名', 'chars_json': '角色清单 JSON'},
           anchors=('relations', 'factions', 'source', 'target', 'relation',
                    'category', 'polarity')),
        _p('relation.head', '图谱', '关系推断 · 花名册前缀提示词',
           '大批量时的缓存优化版（花名册常量前缀 + 本批名字）。',
           {'game': '游戏名', 'roster_json': '完整角色清单 JSON',
            'batch_names_json': '本批角色名 JSON'},
           anchors=('relations', 'factions', 'source', 'target', 'relation',
                    'category', 'polarity'),
           cache_note='缓存契约：[[roster_json]] 须留在前缀位置、'
                      '[[batch_names_json]] 须留在末尾，打乱会断 prompt 前缀缓存'),
        _p('scene.summary', '图谱', '场景摘要 · 提示词',
           '为剧情场景生成标题与梗概。',
           {'scenes_json': '场景清单 JSON'}, anchors=('title', 'summary', 'id')),
        _p('export.fix', '导出', '导出修复 · 提示词',
           '导出后编译错误的译文修复。',
           {'err_file': '出错文件', 'err_line': '出错行号', 'err_msg': '错误信息',
            'original': '条目原文', 'current': '当前译文', 'context': '周边代码'},
           anchors=('action', 'fix', 'blank', 'text')),
        _p('retry.must_fix', '重试', '标记校验重试 · 纠正指令',
           '单句/UI 重译时附加的纠正指令。',
           {'problems': '校验问题列表（；分隔）'}),
        _p('retry.batch_hint', '重试', '批翻译重试 · 纠正 hint',
           '批翻译重试时写入条目 hint 字段的纠正指令。',
           {'reason': '校验失败原因'}),
        *(_p('target.' + t.locale, '语言规则', t.name + ' · ' + t.native,
             '仅在翻译到该语言时注入。预览使用对话翻译样例。') for t in TARGETS.values()),
    ]
}

# ---- 覆盖层（不可变映射整体换引用；仅模块内单例替换） ----
_ui_locale = DEFAULT


def ui_locale() -> str:
    """任务启动时捕获的语言优先，避免运行中切换界面导致批次混用语言。"""
    from llm_client import get_request_context
    return get_request_context().get('template_locale', _ui_locale)


def storage_key(pid: str, locale: str) -> str:
    """简中兼容旧库原键。目标规则由目标语言唯一标识，跨界面语言共用。"""
    if resolve(locale).locale == DEFAULT or pid.startswith('target.'):
        return pid
    return f'{locale}:{pid}'


@lru_cache(maxsize=41)
def _language_pack(locale: str) -> dict[str, PromptDef]:
    path = Path(__file__).with_name('prompt_templates') / (resolve(locale).locale + '.json')
    try:
        data = json.loads(path.read_text(encoding='utf8'))
        result = {}
        for pid, original in REGISTRY.items():
            if pid.startswith('target.'):
                continue
            item = data[pid]
            if not item['default_text'].strip() or item['placeholders'].keys() != original.placeholders.keys():
                raise ValueError(pid)
            result[pid] = replace(original, **{**item, 'contract_anchors': tuple(item['contract_anchors'])})
        return result
    except (KeyError, TypeError, ValueError, OSError, AttributeError) as exc:
        raise ValueError(f'提示词语言包缺失或损坏 ({locale})') from exc


def localized(pid: str, locale: str) -> PromptDef:
    """读取内置模板，失败时拒绝拼接其他语言的模板。"""
    if locale == DEFAULT or pid.startswith('target.'):
        return REGISTRY[pid]
    return _language_pack(locale)[pid]


def set_ui_locale(locale: str) -> None:
    global _ui_locale
    if locale != DEFAULT:
        _language_pack(locale)
    _ui_locale = locale


@contextmanager
def using_language(locale: str):
    """离线预览和校验使用独立上下文，不更改软件偏好。"""
    from llm_client import bind_request_context
    with bind_request_context(extra={'template_locale': resolve(locale).locale}):
        yield


_global_overrides: dict = {}
_project_overrides: dict = {}
_project_locale = DEFAULT


def reset_state():
    """清空两层覆盖（测试与全部恢复默认用）"""
    global _global_overrides, _project_overrides, _project_locale
    set_ui_locale(DEFAULT)
    _project_locale = DEFAULT
    _global_overrides = {}
    _project_overrides = {}


def set_global_overrides(overrides: dict):
    global _global_overrides
    _global_overrides = dict(overrides or {})


def set_project_overrides(overrides: dict, *, locale=None):
    global _project_overrides, _project_locale
    if locale is not None:
        _project_locale = resolve(locale).locale
    _project_overrides = dict(overrides or {})


def clear_project_overrides():
    set_project_overrides({}, locale=DEFAULT)


def get_global_overrides() -> dict:
    return dict(_global_overrides)


def get_project_overrides() -> dict:
    return dict(_project_overrides)


_draft = ContextVar('prompt_draft', default=None)


@contextmanager
def preview_draft(pid, text):
    """草稿仅影响本次预览，绝不发布到并发任务。"""
    token = _draft.set((pid, text))
    try:
        yield
    finally:
        _draft.reset(token)


def current_locale():
    from llm_client import get_request_context
    return get_request_context().get('target_lang', _project_locale)


def request_snapshot(db=None) -> dict:
    """捕获任务的提示词覆盖。后台任务从自身项目读取，快照只保留在内存中。"""
    from llm_client import get_request_context
    ctx = get_request_context()
    if db is None and 'prompt_layers' in ctx:
        return {'prompt_layers': ctx['prompt_layers'], 'target_lang': current_locale(),
                'template_locale': ui_locale()}
    project = _project_overrides
    if db is not None:
        project = json.loads(db.get_meta('prompt_overrides') or '{}')
        if not isinstance(project, dict) or any(not isinstance(t, str) for t in project.values()):
            raise ValueError('项目提示词配置无效，请先修复后再运行')
    return {'prompt_layers': (dict(project), dict(_global_overrides)),
            'template_locale': ui_locale(),
            'target_lang': from_db(db).locale if db is not None else current_locale()}


def effective(pid: str):
    """生效模板与来源：project > global > default"""
    draft = _draft.get()
    from llm_client import get_request_context
    proj, glob = get_request_context().get('prompt_layers', (_project_overrides, _global_overrides))
    locale = ui_locale()
    key = storage_key(pid, locale)
    default = localized(pid, locale).default_text
    if draft and pid == draft[0]:
        builtin = key not in proj and key not in glob and draft[1] == default
        return draft[1], 'default' if builtin else 'draft'
    if key in proj:
        return proj[key], 'project'
    if key in glob:
        return glob[key], 'global'
    return default, 'default'


def prompt_signature(*pids: str) -> str:
    """计算一组提示词当前生效内容与版本的摘要（供审查缓存键使用）。"""
    h = hashlib.sha256(ui_locale().encode())
    if any('target_language' in REGISTRY[pid].placeholders for pid in pids):
        pids = (*pids, 'target.' + current_locale())
    for pid in pids:
        d = REGISTRY[pid]
        text, src = effective(pid)
        h.update(f'{pid}|v{d.version}|{src}|'.encode('utf-8'))
        h.update(text.encode('utf-8'))
        h.update(b'\0')
    return h.hexdigest()[:16]


# ---- 渲染 ----
#
# 语法只有两种标签加注释：
# - [[token]] 纯注入；值空 → 空串；未注册 token 原样保留
# - [[?token]] 可选段落（推荐）：同时是注入点，且标记「本自然段可选」——
#   值空时整个段落（空行分隔的文本块，含标题等静态文字）连同相邻一个
#   空行一起消失（优先吃上方的空行；在模板开头则吃下方的）
# - # 开头的行是注释（## 除外——## 是正文小标题），发送给模型前剔除
#
# 换行就是模板里的普通换行，标签不管排版。

_TOKEN_RE = re.compile(r'\[\[([a-z0-9_]+)\]\]')
_OPT_RE = re.compile(r'\[\[\?([a-z0-9_]+)\]\]')


def _is_comment(line: str) -> bool:
    s = line.lstrip()
    return s.startswith('#') and not s.startswith('##')


def render(pid: str, *, omit_terms=False, ui_context='', **values) -> str:
    """渲染生效模板：注释剔除 → 可选段落（[[?x]]）→ 简单占位符。

    内容块标题随标签注入（value_titles）：值非空时标题拼进值一起发，
    模板正文不写标题行——内容为空标题自然跟着不发。

    未注册/未提供的 token 原样保留（用户模板里的笔误会原样发给模型，
    保存时由 warnings_for 提示）。
    """
    text, source = effective(pid)
    locale = ui_locale()
    definition = localized(pid, locale)
    if omit_terms and source == 'default':
        text = re.sub(r'^# @terms\n.*?^# @end(?:\n|\Z)', '', text, flags=re.M | re.S)
        text = re.sub(r'\n{3,}', '\n\n', text)
    if ui_context and source == 'default' and pid == 'ui.user':
        text = text.replace('# @context', '[[ui_context]]\n')
        values['ui_context'] = ui_context
    if 'target_language' in REGISTRY[pid].placeholders:
        target = resolve(current_locale())
        values.update(target_language=target.name if locale == DEFAULT else target.native,
                      target_language_rules=render('target.' + target.locale))
    titles = definition.value_titles
    if titles:
        values = dict(values)
        for token, title in titles.items():
            v = values.get(token)
            if not v:
                continue
            resolved = _TOKEN_RE.sub(
                lambda m: str(values[m.group(1)])
                if m.group(1) in values else m.group(0), title)
            values[token] = f'{resolved}\n{v}'
    return render_text(text, values)


def append_fragment(base, pid, **values):
    """分段属于组装规则。旧覆盖已显式指定换行时尊重原样。"""
    fragment = render(pid, **values)
    if not fragment or not base or fragment.startswith(('\n', '\r')):
        return base + fragment
    return base + '\n\n' + fragment


def render_text(template: str, values: dict) -> str:
    # 0) 注释行剔除（# 开头、## 除外）
    lines = [l for l in template.split('\n') if not _is_comment(l)]

    # 1) 分段（空行分隔）并删除可选段落
    items = []   # ('para', [行]) | ('blank', [空行])
    buf = []
    for line in lines:
        if line == '':
            if buf:
                items.append(['para', buf])
                buf = []
            if items and items[-1][0] == 'blank':
                items[-1][1].append(line)
            else:
                items.append(['blank', [line]])
        else:
            buf.append(line)
    if buf:
        items.append(['para', buf])

    drop = set()
    for idx, (kind, pls) in enumerate(items):
        if kind != 'para':
            continue
        opts = [m.group(1) for pl in pls for m in _OPT_RE.finditer(pl)]
        if opts and not any(values.get(t) for t in opts):
            drop.add(idx)

    eaten = set()   # 随删段一起消失的相邻空行
    for idx in sorted(drop):
        if idx - 1 >= 0 and items[idx - 1][0] == 'blank' and (idx - 1) not in eaten:
            eaten.add(idx - 1)
        elif (idx + 1 < len(items) and items[idx + 1][0] == 'blank'
              and (idx + 1) not in eaten):
            eaten.add(idx + 1)

    out_lines = []
    for idx, (kind, pls) in enumerate(items):
        if idx in drop or idx in eaten:
            continue
        out_lines.extend(pls)
    text = '\n'.join(out_lines)

    # 2) 占位符（[[token]] 与 [[?token]] 都是注入点）
    def _tok(m):
        key = m.group(1)
        if key not in values:
            return m.group(0)
        v = values[key]
        return '' if v is None else str(v)
    # 两种标签一次替换，原文和译文中的同形文本不能二次展开。
    return re.sub(r'\[\[\??([a-z0-9_]+)\]\]', _tok, text)


# ---- 保存校验（警告不阻断） ----

def required_tokens(pid):
    body = '\n'.join(line for line in localized(pid, ui_locale()).default_text.splitlines() if not _is_comment(line))
    return list(dict.fromkeys(m.group(0) for m in _TOKEN_RE.finditer(body)))


def warnings_for(pid: str, text: str) -> list:
    """检查自定义模板，返回 [{kind, message}]。

    kind: missing_placeholder / missing_anchor / unknown_token /
    legacy_conditional
    """
    d = localized(pid, ui_locale())
    # 注释行不参与检查（发送前会剔除；注释里提一嘴占位符不算数）
    body = '\n'.join(l for l in text.split('\n') if not _is_comment(l))
    warns = []
    for token, desc in d.placeholders.items():
        in_body = f'[[{token}]]' in body or f'[[?{token}]]' in body
        in_title = any(
            f'[[{token}]]' in title and (f'[[{host}]]' in body or f'[[?{host}]]' in body)
            for host, title in d.value_titles.items()
        )
        if not in_body and not in_title:
            warns.append({'kind': 'missing_placeholder',
                          'message': f'缺少占位符 [[{token}]]（{desc}），'
                                     '该内容将不会注入'})
    literal = re.sub(r'\[\[[^\]\n]*\]\]', ' ', body)
    for anchor in d.contract_anchors:
        pattern = re.escape(anchor)
        if anchor.isascii():
            pattern = r'(?<![a-zA-Z0-9_])' + pattern + r'(?![a-zA-Z0-9_])'
        if not re.search(pattern, literal) and not any(
                anchor in title and (f'[[{host}]]' in body or f'[[?{host}]]' in body)
                for host, title in d.value_titles.items()):
            warns.append({'kind': 'missing_anchor',
                          'message': f'缺少「{anchor}」——输出解析依赖此锚点，'
                                     '缺失可能导致解析失败'})
    if '[[' in re.sub(r'\[\[\??[a-z0-9_]+\]\]', '', body) and not re.search(r'\[\[#|\[\[/', body):
        warns.append({'kind': 'syntax', 'message': '存在格式错误或未闭合的占位符'})
    for m in _TOKEN_RE.finditer(body):
        token = m.group(1)
        if token not in d.placeholders:
            warns.append({'kind': 'unknown_token',
                          'message': f'未知占位符 [[{token}]]，将原样发送给模型'})
    for m in re.finditer(r'\[\[\?([a-z0-9_]+)\]\]', body):
        token = m.group(1)
        if token not in d.placeholders:
            warns.append({'kind': 'unknown_token',
                          'message': f'未知可选段落 [[?{token}]]，将原样发送给模型'})
    if re.search(r'\[\[#|\[\[/', body):
        warns.append({'kind': 'legacy_conditional',
                      'message': '模板含旧版条件段 [[#x]]…[[/x]]，已停用——请改用 '
                                 '[[?x]] 可选段落标记（值空时整段消失），'
                                 '否则该标记会原样发送给模型'})
    return warns


# ---- 持久化（全局层） ----

def load_global(path):
    """从 home()/config/prompts.json 读全局覆盖；文件不存在视为无覆盖"""
    path = Path(path)
    if not path.exists():
        set_global_overrides({})
        return
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        set_global_overrides(data.get('overrides') or {})
    except (OSError, ValueError):
        set_global_overrides({})


def save_global(path):
    from prompt_history import save_file
    save_file(Path(path), get_global_overrides())
