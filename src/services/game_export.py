"""游戏导出服务（从 export_panel 抽取的纯逻辑，无 UI 依赖）

用法:
    exporter = GameExporter(project_manager, db, logger)
    result = exporter.export(project_name, log=print, progress=lambda v, t: None)
"""
import json as _json
import os
import re
import shutil
from pathlib import Path

from database import ProjectDatabase
from logger import TranslationLogger
from project_manager import ProjectManager
import markup_check
from services.name_template import effective, RESERVED

# Ren'Py 对台词和菜单选项做 % 格式化（sayexports/menuexports 中的
# what % tag_quoting_dict），裸 % 会抛 ValueError，必须写成 %%。
# 合法 %(name)s 变量和已转义的 %% 需要保留。
_SAY_PROTECT_RE = re.compile(
    r'%%|%\(\w+\)[#0\- +]*(?:\d+)?(?:\.\d+)?[diouxXeEfFgGcrs]'
)

# UI 字符串是混合场景：菜单选项同样被 % 格式化（裸 % 要转义），
# 但 strftime/代码格式化串（%m月%d日、存档位 %s、%(n)d 等）的 % 必须保留，
# 否则日期/档位号显示会坏。规则：% 后跟 ASCII 字母或 ( 的保留，其余转义。
_STRING_PROTECT_RE = re.compile(
    r'%%|%\(\w+\)[#0\- +]*(?:\d+)?(?:\.\d+)?[diouxXeEfFgGcrs]|%[a-zA-Z]'
)

# ---- 语言切换方式（导出选项）----
# default：只让游戏默认以中文启动，不加切换按钮
# float：独立的语言切换浮标（不改游戏脚本）
# inline：把按钮注入游戏自己的设置界面（找不到位置时退回 default）
LANGUAGE_SWITCH_MODES = ('default', 'float', 'inline')

# 游戏自带语言切换按钮的识别：Language(None) / Language("...") 动作
_NATIVE_LANGUAGE_SWITCH_RE = re.compile(
    r'(?<![\w.])Language\(\s*(?:None|["\'])')

# 独立的语言切换浮标：不修改游戏任何屏幕脚本。浮标只在主菜单和设置界面
# 显示，游戏进行中隐藏；可以拖动，位置会被记住。
# 注册方式按引擎能力二选一（实测 Sileo 8.2.3）：
# - config.always_shown_screens（8.x）：每次交互开始时显示，不受游戏
#   suppress_overlay 影响——有的游戏把浮层整体关掉，普通浮层会被隐藏；
# - config.overlay_screens（7.x 及更早）：普通浮层，游戏关掉浮层时不显示。
# 两种接口都没有的引擎上这段代码不起作用，游戏仍默认以中文启动。
# 按钮放进不可拖动的 drag，把手是另一个可拖动的 drag，两者联动：
# 可拖动的 drag 里的子按钮点不动（鼠标按下被拖拽抢走），所以分开。
_LANGUAGE_FLOAT_SOURCE = '''# 语言切换浮标（导出工具自动生成）
#
# 不修改游戏自己的屏幕脚本：浮标只在主菜单和设置界面显示，游戏进行中隐藏，
# 可以拖动，位置会被记住。引擎不支持时这段代码不起作用，游戏仍默认以中文启动。

init 999 python:
    if hasattr(config, "always_shown_screens"):
        config.always_shown_screens.append("rt_language_switch")
    elif hasattr(config, "overlay_screens"):
        config.overlay_screens.append("rt_language_switch")

    # 浮标位置：拖动后记住，下次启动沿用
    if getattr(persistent, "_rt_lang_x", None) is None:
        persistent._rt_lang_x = int(config.screen_height * 0.015)
        persistent._rt_lang_y = int(config.screen_height * 0.012)
    _rt_lang_handle_w = int(config.screen_height * 0.026)
    _rt_lang_size = int(config.screen_height * 0.02)
    _rt_lang_bar_h = int(config.screen_height * 0.03)

    def _rt_lang_menu_shown():
        # 没有 renpy.get_screen 的老引擎判断不了当前界面，一律显示
        if not hasattr(renpy, "get_screen"):
            return True
        try:
            return bool(renpy.get_screen("main_menu") or renpy.get_screen("preferences"))
        except Exception:
            return True

    def _rt_lang_joined(drag):
        # 拖动把手时，按钮条跟着走：每项是 (名字, 相对把手的横向偏移, 纵向偏移)
        return [("rt_lang_handle", 0, 0), ("rt_lang_body", _rt_lang_handle_w, 0)]

    def _rt_lang_dragged(joined, drop):
        persistent._rt_lang_x = int(joined[0].x)
        persistent._rt_lang_y = int(joined[0].y)


screen rt_language_switch():
    zorder 200
    if _rt_lang_menu_shown():
        draggroup:
            drag:
                draggable True
                drag_raise True
                drag_name "rt_lang_handle"
                drag_joined _rt_lang_joined
                dragged _rt_lang_dragged
                xpos persistent._rt_lang_x
                ypos persistent._rt_lang_y
                # 把手占满整条的高度，按钮条多高它就多高，拖起来好抓
                fixed:
                    xsize _rt_lang_handle_w
                    ysize _rt_lang_bar_h
                    text "≡" size _rt_lang_size color "#ffffffb0" xalign 0.5 yalign 0.5
            drag:
                draggable False
                drag_name "rt_lang_body"
                xpos persistent._rt_lang_x + _rt_lang_handle_w
                ypos persistent._rt_lang_y
                frame:
                    background "#00000070"
                    padding (int(config.screen_height * 0.006), int(config.screen_height * 0.003))
                    hbox:
                        spacing int(config.screen_height * 0.006)
                        textbutton "EN" action Language(None):
                            text_size _rt_lang_size
                            text_color "#ffffffd8"
                            text_hover_color "#ffffff"
                            background None
                            hover_background "#ffffff26"
                            padding (int(config.screen_height * 0.005), 0)
                        textbutton "中文" action Language("chinese"):
                            text_size _rt_lang_size
                            text_color "#ffffffd8"
                            text_hover_color "#ffffff"
                            background None
                            hover_background "#ffffff26"
                            padding (int(config.screen_height * 0.005), 0)
'''

# 旧版内嵌包装 bug 的遗留：f"..." 被在引号处插入 _() 变成 f_("...")。
# 这在语法上是"调用函数 f_"，编译校验拦不住，运行时才 NameError。
# 扫描端已修（前缀字面量不再成为候选），但旧工作副本里已写入的坏包装
# 会随复制带进导出包——导出前按模式机械还原（f_("abc") -> f"abc"）。
_LEGACY_WRAP_FIND_RE = re.compile(r'\b[frbuFRBU]{1,2}_\(')
_LEGACY_WRAP_FIX_RE = re.compile(
    r'\b([frbuFRBU]{1,2})_\(('
    r'"(?:[^"\\\n]|\\.)*"' r'|'
    r"'(?:[^'\\\n]|\\.)*'"
    r')\)'
)

# tl 文件 say 行的说话人（who）形态：普通名字 janitor、点分属性 mc.name、
# 下标 the_group[0]、字符串字面量 "Janitor"（动态角色名）。
# 旧实现只认 \w+，mc.name 这类动态说话人整行填充被静默跳过
# （LR2 系游戏上万条），游戏内显示英文。
# who 后可挂数个图像属性词（e happy / @ vhappy / arms-sides，Ren'Py
# 6.12.1+ say 属性）——属性单独捕获为组 2（含前导空格，无属性为空串），
# 组 3 是文本；回写时 speaker+attrs 拼接，属性并进组 1 会破坏引号
# 说话人去引号逻辑，用非捕获组则回写丢属性（改变游戏演出）。
# 属性段不写 -? 前缀：[\w-] 已含连字符，重叠会造成 2^n 回溯（ReDoS）
# 组 3 文本到第一个未转义引号截止（对齐 tl_parser 627ee82）：贪婪
# `"(.*)"` 会把行尾 say 参数（`"..." (color="#487269")`）里的引号吞进
# 原文，查库必失败；组 4 是字符串闭合后的行尾剩余（括号参数/注释），
# 原样回写保留——尾参是代码不是译文，不走 escape_translation。
_SAY_CONTENT_RE = re.compile(
    r'^\s+([\w.\[\]]+|"(?:[^"\\]|\\.)*")'
    r'((?:\s+(?:[\w-]+|@\s*[\w-]+))*)\s+"((?:[^"\\]|\\.)*)"'
    r'(.*)')
# 无说话人的旁白行：整行恰好一个字符串字面量（宽松写法会误吞
# "Janitor" "text" 这类带引号说话人的行，把 who 也并进 text）。
# 闭引号后为行尾剩余（say 参数/行尾注释），组 2 原样捕获原样回写——
# 负向断言保证剩余不以引号开头，`"Janitor" "text"`（闭引号后还有一段
# 字符串）仍不匹配，防误吞语义保留（该形态由 _SAY_CONTENT_RE 的
# 引号说话人分支处理）；尾参不做结构解析，嵌套括号
# （` (at_transform=dissolve(0.5))`）与多段参数天然兼容
_SAY_NARRATION_RE = re.compile(
    r'^\s+"((?:[^"\\]|\\.)*)"'
    r'((?![ \t]*")[^\n]*)$')

# 注释行原文锚点：who/attrs tokens + 可选引号说话人（含其后属性）+ 文本。
# 注释恒为原文（SDK 生成），不受内容行形态污染——填充失败时用锚点
# 二次查库可零噪音判定「库有译文但条目解析异常」
_COMMENT_ORIG_RE = re.compile(
    r'^(?:(?:[\w.\[\]-]+|@\s*[\w.\[\]-]+)\s+)*'
    r'(?:"(?:[^"\\]|\\.)*"(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+)?'
    r'"((?:[^"\\]|\\.)*)"')


def comment_anchor(text: str):
    """注释内容（已去 # 前缀）→ 原文锚点；解析不出返回 None"""
    m = _COMMENT_ORIG_RE.match(text)
    return m.group(1).replace('\\"', '"') if m else None


def escape_translation(text: str, percent: str = 'say') -> str:
    """转义译文中的特殊字符，保证写入 .rpy 后是合法且可运行的字符串

    - 真实换行符 → \\n 转义序列（Ren'Py 字符串不支持跨行，换行会破坏解析）
    - 裸 % → %%（Ren'Py 对台词/菜单选项做 % 格式化，裸 % 会 ValueError）
      percent='say'：台词，仅保留 %% 与 %(name)s 变量
      percent='string'：UI 字符串，额外保留 strftime/%s 等代码格式符
      percent='none'：不转义 %——.format 模板专用（{1:+.0%} 的 % 是格式
      规格不是文本，双写会把 .format 炸掉）
    - 双引号 → \\"
    译文里已有的 \\n（反斜杠+n 两字符）、%%、%(name)s 变量不受影响。
    """
    text = text.replace('\r', '').replace('\n', '\\n')

    if percent == 'none':
        return text.replace('"', '\\"')

    # % 转义：先保护合法占位，再把剩余裸 % 变 %%，最后还原
    protect_re = _SAY_PROTECT_RE if percent == 'say' else _STRING_PROTECT_RE
    protected = []

    def _protect(m):
        protected.append(m.group(0))
        return f'\x00{len(protected) - 1}\x00'

    text = protect_re.sub(_protect, text)
    text = text.replace('%', '%%')
    for i, p in enumerate(protected):
        text = text.replace(f'\x00{i}\x00', p)

    return text.replace('"', '\\"')


def dialogue_statement_text(stmt_line: str):
    """从 say/旁白语句提取当前文本；非对话行返回 None。"""
    content = _SAY_CONTENT_RE.match(stmt_line)
    if content and content.group(1) not in ('old', 'new'):
        return content.group(3).replace('\\"', '"')
    narration = _SAY_NARRATION_RE.match(stmt_line)
    return narration.group(1).replace('\\"', '"') if narration else None


def build_identity_index(originals, pairs) -> dict:
    """构建共享原文身份索引；origins 的集合保留全部反查来源。"""
    translations = dict(pairs)
    origins = {}
    for original, translated in translations.items():
        if not translated:
            continue
        for form in {translated, escape_translation(translated)}:
            origins.setdefault(form, set()).add(original)
    all_originals = set(originals) | set(translations)
    return {'originals': all_originals, 'translations': translations,
            'origins': origins}


def resolve_statement_identity(statement_text: str, anchor, allow_anchor: bool,
                               identity: dict) -> tuple[str, str | None]:
    """返回 (ok|unknown|ambiguous, 原文)；歧义时绝不选择另一候选。"""
    direct = statement_text if statement_text in identity['originals'] else None
    candidates = identity['origins'].get(statement_text)
    if candidates is not None and len(candidates) != 1:
        return 'ambiguous', None
    inferred = next(iter(candidates)) if candidates else None
    if allow_anchor and statement_text == anchor and direct:
        return 'ok', direct
    if direct and inferred and direct != inferred:
        return 'ambiguous', None
    if direct:
        return 'ok', direct
    if inferred:
        return 'ok', inferred
    if allow_anchor and anchor in identity['translations']:
        return 'ok', anchor
    return 'unknown', None


def rewrite_dialogue_statement(stmt_line: str, text: str):
    """替换 say/旁白语句的文本并保留说话人、属性和尾参；不可解析返回 None。"""
    content = _SAY_CONTENT_RE.match(stmt_line)
    if content and content.group(1) not in ('old', 'new'):
        escaped = escape_translation(text)
        return (f'    {content.group(1)}{content.group(2)} "{escaped}"'
                f'{content.group(4) or ""}')
    narration = _SAY_NARRATION_RE.match(stmt_line)
    if narration:
        return f'    "{escape_translation(text)}"{narration.group(2) or ""}'
    return None


def rewrite_string_new_statement(stmt_line: str, text: str):
    """替换 strings new 行，采用正常导出的 !t、.format 与 % 转义规则。"""
    m = re.match(r'^(\s*new\s+")(.*)("\s*)$', stmt_line)
    if not m:
        return None
    pct = 'none' if re.search(r'\{\d', text) else 'string'
    escaped = escape_translation(markup_check.add_tflag(text), percent=pct)
    return m.group(1) + escaped + m.group(3)


def _iter_injections(db):
    """人名表/术语表的兜底注入项，逐条 dict

    每条 {'kind', 'label', 'key', 'value', 'variable', 'term_type', 'source'}：
    variable 是角色变量（术语为空），term_type/source 取术语行。顺序即注入
    顺序：人名表在前、术语表在后——库内无此条目时术语覆盖人名。
    """
    for c in db.get_characters():
        cn = effective(c)
        if cn and cn.strip():
            yield {'kind': 'name', 'label': '人名表', 'key': c['display_name'],
                   'value': cn, 'variable': c.get('variable', '') or '',
                   'term_type': '', 'source': ''}
    rows_fn = getattr(db, 'get_glossary_rows', None)
    if callable(rows_fn):
        terms = [(r['en_term'], r['cn_term'],
                  r.get('term_type', 'other') or 'other',
                  r.get('source', '') or '') for r in rows_fn()]
    else:
        terms = [(en, cn, 'other', '')
                 for en, cn in db.get_glossary().items()]
    for en, cn, term_type, source in terms:
        if cn and cn.strip():
            yield {'kind': 'glossary', 'label': '术语表', 'key': en,
                   'value': cn, 'variable': '', 'term_type': term_type,
                   'source': source}


def iter_override_conflicts(db):
    """逐条产出术语表/人名表与已译条目的同名异值冲突

    每条 {'kind', 'label', 'original', 'entry', 'injected', 'variable',
    'term_type', 'source'}：条目原文整串等于注入键、条目已有译文且与注入值
    不同。导出以条目译文为准，注入值不生效——术语表定位是提示词参考，不是
    条目译文的权威来源。
    """
    entries = dict(db.iter_translated_pairs())
    for inj in _iter_injections(db):
        key = inj['key']
        if key in entries and entries[key] != inj['value']:
            yield {'kind': inj['kind'], 'label': inj['label'], 'original': key,
                   'entry': entries[key], 'injected': inj['value'],
                   'variable': inj['variable'], 'term_type': inj['term_type'],
                   'source': inj['source']}


def _effective_entry_rows(db) -> dict:
    """原文 -> (kind, id)：已译条目中导出生效的那一行

    同原文取 id 最大，对话在前 UI 在后——与 iter_translated_pairs 同序。
    """
    rows = {}
    for kind, getter in (('dialogue', 'get_all_dialogues'),
                         ('ui', 'get_all_ui_texts')):
        fn = getattr(db, getter, None)
        if not callable(fn):
            return {}
        for r in sorted(fn(), key=lambda r: r['id']):
            if r.get('is_translated') and r.get('translated_text'):
                rows[r['original_text']] = (kind, r['id'])
    return rows


def list_override_conflicts(db) -> list[dict]:
    """全部同名冲突，每条带 entry_kind 与 entry_id（供逐条修订对话框定位）"""
    rows = _effective_entry_rows(db)
    result = []
    for conflict in iter_override_conflicts(db):
        entry_kind, entry_id = rows.get(conflict['original'], ('', 0))
        result.append({**conflict, 'entry_kind': entry_kind,
                       'entry_id': entry_id})
    return result


def scan_override_conflicts(db, sample_limit: int = 20) -> dict:
    """同名冲突统计（导出页前置警告，与导出注入同一套判定）

    样例取完整清单的前 sample_limit 条。
    """
    rows = list_override_conflicts(db)
    return {'count': len(rows), 'samples': rows[:sample_limit]}


def iter_markup_issues(db):
    """逐条产出库内已译条目的标记一致性问题（导出闸门同一套校验）

    每条 {'kind', 'id', 'file', 'line', 'original', 'translation',
    'reasons': [...]}。scan_markup_issues（导出页前置警告）与
    markup-issues 修订接口共用。
    """
    for kind, rows in (('dialogue', db.get_all_dialogues()),
                       ('ui', db.get_all_ui_texts())):
        for r in rows:
            orig = r.get('original_text') or ''
            trans = r.get('translated_text') or ''
            if not orig or not trans:
                continue
            probs = markup_check.check_pair(orig, trans)
            if probs:
                yield {'kind': kind, 'id': r['id'],
                       'file': r.get('file_path', ''),
                       'line': r.get('line_number', 0),
                       'original': orig, 'translation': trans,
                       'reasons': probs}


def dedupe_string_tables(export_dir: Path, log) -> int:
    """导出副本 tl 的 strings 表去重清扫（重复 old 是 Ren'Py 加载硬错误）

    重复的三个来源，全部只在导出副本运行时才会合流：
    - SDK 校验重新生成模板：源码中任何 _()（导出时包的 wrap、游戏
      原生 _()、游戏补丁引入的 _()）被提取成 old 条目，与 zz 撞车
    - 同一文本在游戏多处原生 _()：SDK 提取进多个模板文件
    - zz 写条目的时刻早于某些模板生成（去重只对当时存在的文件）

    保留策略：非 zz 文件优先于 zz（SDK 模板是"官方"出处）；同优先级
    有译文优先。被弃条目若带译文而保留者为空，译文回填到保留者。
    若删除后 strings 块已无任何 old 条目，必须连块头一起移除——Ren'Py
    要求 translate strings 块非空，只删 old/new 会产生编译错误。

    返回清理的重复组数。
    """
    from services.embedded_table import ZZ_NAME, _OLD_LINE_RE

    tl_dir = Path(export_dir) / 'game' / 'tl' / 'chinese'
    if not tl_dir.is_dir():
        return 0

    _STRINGS_HEAD_RE = re.compile(r'^translate\s+\w+\s+strings\s*:')
    _TRANSLATE_HEAD_RE = re.compile(r'^translate\s+\w+\s+\w+\s*:')
    _NEW_LINE_RE = re.compile(r'^\s+new\s+"(.*)"\s*$')

    entries = []
    for rpy in sorted(tl_dir.rglob('*.rpy')):
        try:
            lines = rpy.read_text(encoding='utf-8', errors='ignore').split('\n')
        except OSError:
            continue
        in_strings = False
        last_old = None  # (入库形态 old, 行号)
        for i, line in enumerate(lines):
            if _STRINGS_HEAD_RE.match(line):
                in_strings = True
                continue
            if _TRANSLATE_HEAD_RE.match(line):
                in_strings = False
                continue
            if not in_strings:
                continue
            m = _OLD_LINE_RE.match(line)
            if m:
                last_old = (m.group(1).replace('\\"', '"'), i)
                continue
            m = _NEW_LINE_RE.match(line)
            if m and last_old is not None:
                entries.append({'file': rpy, 'old': last_old[0],
                                'old_idx': last_old[1], 'new': m.group(1),
                                'new_idx': i})
                last_old = None

    groups: dict = {}
    for e in entries:
        groups.setdefault(e['old'], []).append(e)

    removals: dict = {}   # path -> 待删行号集合
    fills = []            # (path, new 行号, 译文)
    cleaned = 0
    for old, es in groups.items():
        if len(es) < 2:
            continue
        cleaned += 1
        # 保留者：非 zz 优先，再有译文优先
        es_sorted = sorted(es, key=lambda e: (e['file'].name == ZZ_NAME,
                                              not e['new']))
        keeper = es_sorted[0]
        for e in es_sorted[1:]:
            if not keeper['new'] and e['new']:
                fills.append((keeper['file'], keeper['new_idx'], e['new']))
                keeper = {**keeper, 'new': e['new']}
            removals.setdefault(e['file'], set()).update(
                (e['old_idx'], e['new_idx']))

    if not removals:
        return 0

    # 按文件应用：删行（倒序无关，集合一次性滤除）+ 填 new
    by_file: dict = {}
    for path, idx in removals.items():
        by_file.setdefault(path, {'drop': set(), 'fill': {}})
        by_file[path]['drop'] |= idx
    for path, idx, text in fills:
        by_file.setdefault(path, {'drop': set(), 'fill': {}})
        by_file[path]['fill'][idx] = text

    for path, ops in by_file.items():
        lines = path.read_text(encoding='utf-8', errors='ignore').split('\n')
        for idx, text in ops['fill'].items():
            if idx < len(lines):
                lines[idx] = re.sub(
                    r'^(\s*new\s+")(.*)("\s*)$',
                    lambda m: m.group(1) + text + m.group(3), lines[idx])
        lines = [l for i, l in enumerate(lines) if i not in ops['drop']]

        # 去重可能恰好删掉某个 strings 块里的全部条目。Ren'Py 不接受
        # 「translate ... strings:」空块；连同块头与其缩进正文一起移除，
        # 遇下一个顶层语句（含顶层注释）停止，避免误吞后续代码。
        pruned = []
        i = 0
        while i < len(lines):
            if not _STRINGS_HEAD_RE.match(lines[i]):
                pruned.append(lines[i])
                i += 1
                continue
            j = i + 1
            has_old = False
            while j < len(lines):
                line = lines[j]
                if line.strip() and not line[0].isspace():
                    break
                if re.match(r'^\s+old\s+"', line):
                    has_old = True
                j += 1
            if has_old:
                pruned.extend(lines[i:j])
            i = j
        lines = pruned
        path.write_text('\n'.join(lines), encoding='utf-8')

    log(f'已清理 {cleaned} 组重复 old 条目（保留各组一条，译文不丢失）')
    return cleaned


def scan_markup_issues(db, sample_limit: int = 20) -> dict:
    """扫描库内已译条目的标记一致性（导出预检前置）

    与导出闸门同一套校验：扫出的条目导出时会被拦截、保留英文原文。
    前置到导出页展示，让用户在导出前去翻译界面修订，而不是导出后
    才在日志里看到拦截清单。

    返回 {'count': 违规总数, 'samples': [{kind, original, translation,
    reason}]}（samples 截断到 sample_limit 条，够定位问题即可）。
    """
    samples = []
    total = 0
    for it in iter_markup_issues(db):
        total += 1
        if len(samples) < sample_limit:
            samples.append({
                'kind': it['kind'],
                'original': it['original'][:80],
                'translation': it['translation'][:80],
                'reason': '；'.join(it['reasons'])[:160],
            })
    return {'count': total, 'samples': samples}


def load_decompiled_manifest(db, key: str = 'decompiled_rpy_files') -> list:
    """读项目库里的清单（JSON 字符串数组）；缺失或空清单返回 []。

    损坏（不是合法 JSON 数组，或元素不是字符串）时抛 RuntimeError：清单
    决定哪些 .rpy 是反编译产物，认不出就不能继续——否则反编译源码会留在
    导出包里，游戏改跑反编译代码。
    """
    try:
        value = _json.loads(db.get_meta(key) or '[]')
    except ValueError:
        value = None
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise RuntimeError(
            f'项目库里的 {key} 清单损坏，无法判断哪些脚本是反编译产物。'
            '请用原始游戏「修复项目」或重新建项后再导出')
    return value


def _py_ustr(s: str) -> str:
    """生成同时兼容 Python 2.7 与 3 的 unicode 字符串字面量（纯 ASCII）。"""
    body = s.encode('unicode_escape').decode('ascii').replace('"', '\\"')
    return f'u"{body}"'


def build_font_override(table: dict) -> str:
    """生成 tl/chinese/font_override.rpy 的源码。

    table: {(规范化字体名, 粗体, 斜体): (替换字体路径, 粗体, 斜体)}。
    引擎按 (字体名, 粗体, 斜体) 精确查 config.font_replacement_map。游戏里的
    字体引用常与文件名不一致（大小写、前导斜杠、反斜杠等），所以这里放一个
    字典子类：查找时先规范化名字再查表，未命中回退到原字典。
    源码只用 ASCII 字符串字面量，兼容 Ren'Py 7.x 的 Python 2.7。
    """
    lines = [
        '# 中文字体映射（导出工具自动生成）',
        '# 查找时先把字体名规范化：大小写、前导斜杠、./、game/ 前缀、重复斜杠、',
        '# 反斜杠、Unicode 组合形式都不影响匹配。游戏自带字体通常不含中文字形，',
        '# 不映射时中文会显示为方框。',
        'init python:',
        '    import unicodedata',
        '',
        '    def _rt_norm_font_name(name):',
        '        if not isinstance(name, type(u"")):',
        '            try:',
        '                name = name.decode("utf-8", "replace")',
        '            except AttributeError:',
        '                name = str(name)',
        '        n = unicodedata.normalize("NFC", name).replace("\\\\", "/")',
        '        while "//" in n:',
        '            n = n.replace("//", "/")',
        '        n = n.lstrip("/")',
        '        while n.startswith("./"):',
        '            n = n[2:]',
        '        if n.startswith("game/"):',
        '            n = n[5:]',
        '        return n.lower()',
        '',
        '    _rt_font_map = {',
    ]
    for (name, bold, italic), (path, r_bold, r_italic) in sorted(table.items()):
        lines.append(
            f'        ({_py_ustr(name)}, {bold}, {italic}): '
            f'({_py_ustr(path)}, {r_bold}, {r_italic}),')
    lines += [
        '    }',
        '',
        '    class _RtFontReplacementMap(dict):',
        '        def get(self, key, default=None):',
        '            try:',
        '                name, bold, italic = key',
        '            except (TypeError, ValueError):',
        '                return dict.get(self, key, default)',
        '            hit = _rt_font_map.get(',
        '                (_rt_norm_font_name(name), bool(bold), bool(italic)))',
        '            if hit is not None:',
        '                return hit',
        '            return dict.get(self, key, default)',
        '',
        '    config.font_replacement_map = _RtFontReplacementMap(',
        '        config.font_replacement_map)',
        '',
    ]
    return '\n'.join(lines)


class ExportCancelled(Exception):
    """导出被取消（协作式：循环内检查 cancel_event 触发）"""


def assemble_app_shell(work_dir: Path, shell_dir: Path, app_name: str) -> Path:
    """导出收尾：把工程整体落进 macOS 应用壳的 Contents/Resources/autorun。

    shell_dir 是建项/更新时 sync_app_shell 快照的 app-shell/
    （Info.plist、MacOS 启动器、Resources/lib 运行时等骨架，不含工程根）。
    产出 work_dir.parent/<app_name>，zip 根即 Xxx.app——解压可双击运行。
    work_dir 被整体移动进壳（原地消失），返回 .app 路径。
    """
    work_dir = Path(work_dir)
    shell_dir = Path(shell_dir)
    app_out = work_dir.parent / app_name
    if app_out.exists():
        shutil.rmtree(app_out)
    shutil.copytree(shell_dir, app_out)
    autorun = app_out / 'Contents' / 'Resources' / 'autorun'
    autorun.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(work_dir), str(autorun))
    return app_out


def zip_directory(src_dir: Path, zip_path: Path, progress=None,
                  cancel_event=None):
    """把目录打成 zip（内容含目录结构），progress(0~1, 文本) 逐文件回报。

    Windows 磁盘无 unix 执行位，zf.write 会把 external_attr 写成 0——
    Mac 解压 .app 后启动器/shell 脚本不可执行，双击「无法打开」。
    对 Contents/MacOS/ 启动器与 .sh/.py 强制 0755；数据文件保持无执行位。
    """
    import zipfile
    files = [p for p in src_dir.rglob('*') if p.is_file()]
    total = len(files) or 1
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for i, p in enumerate(files, 1):
            if cancel_event is not None and cancel_event.is_set():
                raise ExportCancelled()
            rel = p.relative_to(src_dir)
            zf.write(p, rel)
            posix = rel.as_posix()
            if posix.endswith(('.sh', '.py')) or 'Contents/MacOS/' in posix:
                zi = zf.filelist[-1]
                zi.external_attr = (0o100755 << 16) | (zi.external_attr & 0xFFFF)
            if progress and (i % 10 == 0 or i == total):
                progress(i / total, f'正在打包... ({i}/{total})')


def language_inline_available(game_dir: Path) -> bool:
    """导出时能否内嵌语言按钮：游戏里有没有可注入的设置界面。

    找不到位置时界面把「内嵌按钮」置灰。判定与导出用的是同一个函数。
    """
    return object.__new__(GameExporter)._find_injectable_screens(
        Path(game_dir)) is not None


def game_has_language_switch(game_dir: Path) -> bool:
    """游戏是否自带语言切换按钮。

    自带时界面禁用「浮标」与「默认中文」：再加浮标会重复，替玩家选语言
    也不合适，由玩家在游戏里自己选。判定与导出用的是同一个函数。
    """
    return GameExporter._game_has_language_switch(Path(game_dir) / 'game')


class GameExporter:
    """导出翻译后的游戏为独立目录（阻塞式，调用方放 executor/线程）"""

    def __init__(self, project_manager: ProjectManager,
                 db: ProjectDatabase, logger: TranslationLogger):
        self.project_manager = project_manager
        self.db = db
        self.logger = logger
        self._cancel_event = None  # threading.Event，由 export() 注入
        self._blocked = []  # [(原文, 原因)] 标记校验拦截的译文（导出闸门）
        self._extract_miss = []  # [(原文, 原因)] 库有译文但条目解析异常
        self._override_conflicts = []  # 术语表/人名表与已译条目同名异值

    def _check_cancel(self):
        if self._cancel_event is not None and self._cancel_event.is_set():
            raise ExportCancelled()

    def _report_extract_miss(self, log):
        """解析异常汇总并清空清单（导出填充与自愈重填共用——重填
        路径不报告会让异常条目静默落进最终包）"""
        if self._extract_miss:
            log(f'⚠ {len(self._extract_miss)} 条译文未能写入翻译文件'
                f'（条目解析异常，游戏内将保持原文，请反馈此日志）:')
            for text, reason in self._extract_miss[:10]:
                log(f'  · {text[:40]} — {reason}')
            if len(self._extract_miss) > 10:
                log(f'  ...其余 {len(self._extract_miss) - 10} 条同理')
        self._extract_miss = []

    def _report_override_conflicts(self, log):
        """同名冲突汇总并清空清单（导出填充与自愈重填共用）"""
        conflicts = self._override_conflicts
        if conflicts:
            log(f'⚠ 术语表/人名表有 {len(conflicts)} 条与已译条目同名且译名不同，'
                f'导出以条目译文为准：')
            for c in conflicts[:10]:
                log(f'  · {c["label"]}「{c["original"][:40]}」：'
                    f'条目「{c["entry"][:40]}」，'
                    f'{c["label"]}「{c["injected"][:40]}」未生效')
            if len(conflicts) > 10:
                log(f'  ...其余 {len(conflicts) - 10} 条同理')
        self._override_conflicts = []

    def build_translation_dict(self) -> dict:
        """从库构建 原文 -> 译文 字典（导出与导出后自愈重填共用）"""
        # 只取已翻译条目的原文/译文两列，绕开分页拉全量
        # 身份索引只使用真实文本 pairs，并在人名/术语/!t 别名注入前
        # 建立；完整原文集合包含未翻译条目，供冲突检测使用。
        if hasattr(self.db, 'check_name_templates'):
            self.db.check_name_templates()
        pairs = self.db.iter_translated_pairs()
        translation_dict = dict(pairs)
        if callable(getattr(self.db, 'get_all_dialogues', None)) \
                and callable(getattr(self.db, 'get_all_ui_texts', None)):
            all_originals = [
                r['original_text'] for rows in (
                    self.db.get_all_dialogues(), self.db.get_all_ui_texts())
                for r in rows
            ]
        else:
            all_originals = [original for original, _text in pairs]
        self._identity_index = build_identity_index(all_originals, pairs)
        # 人名表/术语表是兜底注入：条目已有译文时条目优先（术语表定位是
        # 提示词参考，不是条目译文的权威来源），同名异值记入冲突清单，
        # 由导出前校验与导出日志报告。注入之间的先后沿用旧语义（术语覆盖人名）。
        self._override_conflicts = list(iter_override_conflicts(self.db))
        conflicted = {c['original'] for c in self._override_conflicts}
        kept = {c['display_name'] for c in self.db.get_characters() if c.get('keep_original')}
        for inj in _iter_injections(self.db):
            if inj['kind'] == 'glossary' and inj['key'] in kept:
                continue
            if RESERVED.search(inj['value']) and inj['value'] != inj['key']:
                raise ValueError(f"人名或术语含有未解析标记：{inj['key']}")
            if inj['key'] not in conflicted:
                translation_dict[inj['key']] = inj['value']
        # !t 值通道键变体：_sweep_ttag 给 tl 的 old 行插值补 !t（对齐
        # 改写后源码的运行时查找键），库 key 仍是源码形态（无 !t）——
        # 补一份 add_tflag 键让填充查得中（值通道翻译的键对齐）。
        # 注入的变体键记入集合：源码原文本就带 !t 的键也会被 strip_tflag
        # 判出差异，按「strip 后有变化」识别会误伤它们的 tooltip 派生
        from markup_check import add_tflag
        self._tflag_variant_keys = set()
        for k, v in list(translation_dict.items()):
            tk = add_tflag(k)
            if tk != k:
                translation_dict.setdefault(tk, v)
                self._tflag_variant_keys.add(tk)
        return translation_dict

    def export(self, project_name: str, log, progress,
               export_dir: Path = None, cancel_event=None,
               language_switch: str = 'inline') -> dict:
        """执行导出。log(str) 写日志；progress(0~1, 阶段文本) 报进度。

        export_dir: 导出目标目录（调用方给临时目录，打包后清理）；
        缺省为项目 output/（兼容旧调用）。
        cancel_event: threading.Event，置位时长循环抛 ExportCancelled。
        language_switch: 语言切换方式，见 LANGUAGE_SWITCH_MODES。
            缺省 inline 保持旧调用方的行为；界面与接口会显式传值。
        Returns: {'success': bool, 'message': str}
        """
        self._cancel_event = cancel_event
        self._blocked = []
        self._extract_miss = []
        try:
            self._check_cancel()
            # 预检：中文字体由用户自行放置（软件不携带字体，版权原因），
            # 缺失时尽早终止，不要等复制/填充完才失败
            font_files = self._require_user_fonts()
            log(f'中文字体: {font_files[0].name}')

            project_dir = self.project_manager.project_dir(project_name)
            game_work_dir = project_dir / 'game'
            export_dir = Path(export_dir) if export_dir else project_dir / 'output'

            # 清理旧输出
            if export_dir.exists():
                progress(0.01, '正在清理旧的输出目录...')
                log('清理旧的输出目录...')
                shutil.rmtree(export_dir)

            # 复制游戏文件（逐文件复制，带进度）
            progress(0.02, '正在复制游戏文件...')
            log('复制游戏文件...')
            total = sum(1 for p in game_work_dir.rglob('*') if p.is_file()) or 1
            copied = 0
            for root, dirs, files in os.walk(game_work_dir):
                rel_root = Path(root).relative_to(game_work_dir)
                dst_root = export_dir / rel_root
                dst_root.mkdir(parents=True, exist_ok=True)
                for f in files:
                    self._check_cancel()
                    shutil.copy2(Path(root) / f, dst_root / f)
                    copied += 1
                    if copied % 20 == 0 or copied == total:
                        progress(0.02 + (copied / total) * 0.48,
                                 f'正在复制游戏文件... ({copied}/{total})')
            progress(0.5, '游戏文件复制完成')
            log('游戏文件复制完成')

            self._repair_legacy_prefix_wraps(export_dir, log)
            self._apply_ttag_literals(export_dir, log)
            self._apply_marked_wraps(export_dir, log)
            self._transform_fstrings(export_dir, log)
            self._sweep_ttag(export_dir, log)
            from services.game_patches import apply_game_patches
            apply_game_patches(export_dir, log)

            # 反编译生成的 .rpy：Ren'Py 会优先加载 .rpy 而非原始 .rpyc，
            # 反编译代码仅供解析用，导出时删除以保证游戏运行原始编译代码。
            # 删除推迟到编译校验之后（drop_decompiled_sources，由导出任务
            # 调用）：校验用的 SDK 可能比编译项目字节码的 SDK 旧，只有
            # 反编译源码能让它完成加载
            decompiled_meta = self.db.get_meta('decompiled_rpy_files')
            if decompiled_meta:
                try:
                    decompiled_rels = _json.loads(decompiled_meta)
                    # 例外保留（其余反编译产物在校验后删除）：
                    # 1. 可注入语言按钮的反编译 screens.rpy（仅内嵌按钮方式）
                    # 2. 含内嵌标记 _() 的反编译文件——删掉它们游戏就跑原始
                    #    rpyc，_() 查找不存在，内嵌译文永远不生效
                    # 保留的文件由导出后编译校验兜底：报错则按文件放弃并重导出
                    keep = self._pick_kept_decompiled(
                        export_dir, decompiled_rels,
                        inline=language_switch == 'inline')
                    self.db.set_meta('kept_decompiled_files',
                                     _json.dumps(keep))

                    if keep:
                        log(f'保留 {len(keep)} 个反编译文件'
                            f'（语言切换/内嵌译文载体，编译校验兜底）: '
                            f'{", ".join(keep)}')
                except Exception as e:
                    log(f'清理反编译文件失败: {e}')
            else:
                self.db.set_meta('kept_decompiled_files', '[]')

            # 构建翻译字典
            progress(0.55, '正在构建翻译字典...')
            translation_dict = self.build_translation_dict()

            log(f'翻译字典: {len(translation_dict)} 条')
            self._report_override_conflicts(log)

            # 填充对话翻译
            tl_dir = export_dir / 'game' / 'tl' / 'chinese'
            if tl_dir.exists():
                log('填充对话翻译...')
                d_count = self._fill_dialogue(
                    tl_dir, translation_dict,
                    lambda c, t: progress(0.55 + (c / t) * 0.2,
                                          f'正在填充对话翻译... ({c}/{t})'))
                log(f'对话翻译: {d_count} 条')

                log('填充字符串翻译...')
                u_count = self._fill_strings(
                    tl_dir, translation_dict,
                    lambda c, t: progress(0.75 + (c / t) * 0.1,
                                          f'正在填充字符串翻译... ({c}/{t})'))
                log(f'字符串翻译: {u_count} 条')

                tip_count = self._add_tooltip_title_entries(
                    tl_dir, translation_dict)
                if tip_count:
                    log(f'菜单 tooltip 拆分条目: {tip_count} 条')

                # 导出闸门汇总：破坏插值/标签的译文保留英文原文，
                # 宁可显示英文也不让游戏渲染时报错
                if self._blocked:
                    log(f'⚠ 标记校验拦截 {len(self._blocked)} 条译文'
                        f'（已保留英文原文，请在翻译界面修订后重新导出）:')
                    for text, reason in self._blocked[:10]:
                        log(f'  · {text[:40]} — {reason[:90]}')
                    if len(self._blocked) > 10:
                        log(f'  ...其余 {len(self._blocked) - 10} 条同理')

                # 解析异常汇总：库有译文但条目形态解析失败——静默会让
                # 「翻译库有、游戏里是原文」无法定位，必须报出来
                self._report_extract_miss(log)

            # 语言切换方式（默认中文 / 浮标 / 内嵌按钮），并默认以中文启动
            progress(0.9, '正在添加语言选择界面...')
            log('添加语言选择界面...')
            self._apply_language_switch(export_dir, log, language_switch)

            # 运行时助手（__rt 安全立即翻译等，f-string 变换的实参依赖）
            self._write_rt_helpers(export_dir, log)

            # 添加中文字体
            progress(0.95, '正在添加中文字体支持...')
            log('添加中文字体支持...')
            self._add_chinese_font(export_dir, log, font_files)

            # 生成角色名翻译（Character("Name") 未包 _()，不在翻译系统内）
            progress(0.97, '正在生成角色名翻译...')
            n_count = self._write_character_names(export_dir, log)
            if n_count:
                log(f'角色名翻译: {n_count} 个角色')

            log('')
            log(f'导出目录: {export_dir}')

            return {'success': True, 'message': f'导出目录: {export_dir}'}

        except ExportCancelled:
            # 取消优先于兜底：不能吞成导出失败
            raise
        except Exception as e:
            log(f'导出异常: {str(e)}')
            return {'success': False, 'message': str(e)}

    def _rewrite_tl_files(self, tl_dir: Path, line_handler, progress_cb=None) -> int:
        """填充骨架：rglob 所有 .rpy → 读入 → 行扫描状态机改写 → 写回 → 进度回调。

        line_handler(lines) -> (new_lines, 本文件填充条数)：行匹配规则由
        调用方提供（对话发言 / strings old-new 两种）。
        progress_cb(已处理文件数, 总文件数) 回报进度。返回总填充条数。
        """
        filled = 0
        files = list(tl_dir.rglob('*.rpy'))
        total = len(files) or 1
        for file_idx, tl_file in enumerate(files, 1):
            self._check_cancel()
            try:
                with open(tl_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                new_lines, file_filled = line_handler(content.split('\n'))
                filled += file_filled

                with open(tl_file, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(new_lines))

            except Exception as e:
                self.logger.error(f'填充失败 {tl_file.name}: {e}', panel='export')

            if progress_cb:
                progress_cb(file_idx, total)

        return filled

    def _fill_dialogue(self, tl_dir: Path, translation_dict: dict, progress_cb=None) -> int:
        """填充对话翻译，progress_cb(已处理文件数, 总文件数) 回报进度"""
        # 引号说话人（"Ricardo" "..." 匿名角色）的名字不在 Character()
        # 定义里，zz_char_names.rpy 管不到——在 new 行直接替换说话人
        # 字面量。保留原名项（cn == 原名）与未翻译项不进表，整行原样保留
        name_map = {}
        for c in self.db.get_characters():
            cn = effective(c).strip()
            en = (c['display_name'] or '').strip()
            if cn and en and cn != en:
                name_map[en] = cn

        # 生产路径由 build_translation_dict 在别名注入前提供完整索引；
        # 直接调用时使用当前字典构造兼容索引，保持既有内部调用契约。
        identity = getattr(self, '_identity_index', None)
        if identity is None:
            identity = build_identity_index(
                translation_dict.keys(), translation_dict.items())

        def _fill_stmt(comment_text: str, stmt_line: str,
                       allow_anchor: bool = True) -> tuple:
            """单条目填充：注释文本（原文锚点来源）+ 语句行 → (新语句行, filled)

            支持 say/旁白形态；old/new 行与无法解析的语句原样返回。
            锚点在库而条目未落地时记入 _extract_miss（不得静默）。
            注释/语句数量不配对时 allow_anchor=False，禁用锚点覆盖，
            避免历史重复注释造成位置错配、译文张冠李戴。
            """
            anchor = comment_anchor(comment_text)
            content_match = _SAY_CONTENT_RE.match(stmt_line)
            narration_match = _SAY_NARRATION_RE.match(stmt_line)

            if content_match and content_match.group(1) not in ('old', 'new'):
                statement_text = content_match.group(3).replace('\\"', '"')
                # 可识别语句原文优先，当前译文通过唯一反查定位原文；
                # 两者都无法识别时才使用位置锚点。
                status, resolved = resolve_statement_identity(
                    statement_text, anchor, allow_anchor, identity)
                if status == 'ambiguous':
                    self._extract_miss.append(
                        (anchor or statement_text, '条目原文对应关系存在歧义'))
                    return stmt_line, 0
                text = resolved if status == 'ok' else statement_text
                if text in translation_dict:
                    cn = translation_dict[text]
                    probs = markup_check.check_pair(text, cn)
                    if probs:
                        # 初填保留英文；重填若保留旧坏译文会让编译错误继续
                        # 存在，因此违规替换必须恢复注释中的原文。
                        self._blocked.append((text, '；'.join(probs)))
                        if statement_text != text:
                            restored = rewrite_dialogue_statement(stmt_line, text)
                            if restored is not None:
                                return restored, 0
                        return stmt_line, 0
                    translated = escape_translation(cn)
                    speaker = content_match.group(1)
                    attrs = content_match.group(2)
                    # 行尾剩余（say 参数/注释）原样保留：尾参是代码
                    # （color/what_prefix 等演出参数），不走 escape_translation，
                    # 丢了会改变游戏演出
                    tail = content_match.group(4) or ''
                    if speaker.startswith('"'):
                        lit = speaker[1:-1].replace('\\"', '"')
                        cn_speaker = name_map.get(lit)
                        if cn_speaker:
                            speaker = ('"' + cn_speaker.replace('"', '\\"')
                                       + '"')
                    return f'    {speaker}{attrs} "{translated}"{tail}', 1
                if anchor and anchor in translation_dict:
                    self._extract_miss.append(
                        (anchor, '条目文本提取异常（与注释锚点不一致）'))
                return stmt_line, 0

            if narration_match:
                statement_text = narration_match.group(1).replace('\\"', '"')
                status, resolved = resolve_statement_identity(
                    statement_text, anchor, allow_anchor, identity)
                if status == 'ambiguous':
                    self._extract_miss.append(
                        (anchor or statement_text, '条目原文对应关系存在歧义'))
                    return stmt_line, 0
                text = resolved if status == 'ok' else statement_text
                if text in translation_dict:
                    cn = translation_dict[text]
                    probs = markup_check.check_pair(text, cn)
                    if probs:
                        self._blocked.append((text, '；'.join(probs)))
                        if statement_text != text:
                            restored = rewrite_dialogue_statement(stmt_line, text)
                            if restored is not None:
                                return restored, 0
                        return stmt_line, 0
                    translated = escape_translation(cn)
                    tail = narration_match.group(2) or ''
                    return f'    "{translated}"{tail}', 1
                if anchor and anchor in translation_dict:
                    self._extract_miss.append(
                        (anchor, '条目文本提取异常（与注释锚点不一致）'))
                return stmt_line, 0

            # 语句形态无法解析：锚点在库却落不进译文，记清单
            if anchor and anchor in translation_dict:
                self._extract_miss.append((anchor, '条目形态无法解析'))
            return stmt_line, 0

        def _handle(lines):
            filled = 0
            new_lines = []
            i = 0
            while i < len(lines):
                line = lines[i]
                comment_match = re.match(r'^\s+#\s+(.*)', line)
                if not comment_match:
                    new_lines.append(line)
                    i += 1
                    continue

                # 位置注释（# game/xxx.rpy:123、# renpy/common/00sync.rpy:305 等）：
                # 后面跟的是 old/new 行而不是对话，不能按对话处理
                comment_text = comment_match.group(1).strip()
                if (not comment_text or comment_text.startswith('game/')
                        or re.match(r'^[\w./-]+\.rpym?:\d+', comment_text)):
                    new_lines.append(line)
                    i += 1
                    continue

                # 收集连续注释序列与随后的连续语句序列，位置一一配对填充。
                # Ren'Py SDK 对多语句 translate 块的排布是注释全部在前、
                # 语句全部在后（第 N 条注释对应第 N 条语句），单语句块即
                # 1:1 特例——旧状态机只认「注释紧贴下一行」，多语句块的
                # 文本条目全部漏填（游戏里显示原文）
                cmts = []
                j = i
                while j < len(lines):
                    m = re.match(r'^\s+#\s+(.*)', lines[j])
                    if not m:
                        break
                    ct = m.group(1).strip()
                    if (not ct or ct.startswith('game/')
                            or re.match(r'^[\w./-]+\.rpym?:\d+', ct)):
                        break
                    cmts.append(ct)
                    j += 1
                stmts = []
                k = j
                while k < len(lines):
                    st = lines[k].strip()
                    if (not st or st.startswith('#')
                            or st.startswith('translate ')):
                        break
                    stmts.append(lines[k])
                    k += 1

                new_lines.extend(lines[i + idx] for idx in range(len(cmts)))
                n_pairs = min(len(cmts), len(stmts))
                dialogue_indices = [
                    idx for idx, stmt in enumerate(stmts)
                    if dialogue_statement_text(stmt) is not None
                ]
                anchor_indices = [
                    idx for idx, comment in enumerate(cmts)
                    if comment_anchor(comment) is not None
                ]
                # 正常 SDK 每个 translate 块至多一个 Say。只有块结构完整
                # 且台词/锚点同位置唯一时才允许锚点兜底；多台词或畸形块
                # 仅使用语句原文/唯一译文反查，无法消歧就安全跳过。
                reliable_idx = -1
                if (len(cmts) == len(stmts) and len(dialogue_indices) == 1
                        and dialogue_indices == anchor_indices):
                    reliable_idx = dialogue_indices[0]
                for idx in range(n_pairs):
                    new_stmt, n = _fill_stmt(
                        cmts[idx], stmts[idx], allow_anchor=idx == reliable_idx)
                    new_lines.append(new_stmt)
                    filled += n
                # 数量不配对（历史注释双写等畸形排布）时多余语句原样保留
                new_lines.extend(stmts[n_pairs:])
                i = k

            return new_lines, filled

        return self._rewrite_tl_files(tl_dir, _handle, progress_cb)

    _TOOLTIP_MARK = ' (tooltip)'

    def _add_tooltip_title_entries(self, tl_dir: Path,
                                   translation_dict: dict) -> int:
        """为含 ' (tooltip)' 的菜单 caption 派生拆分条目（标题/tooltip 各一）

        LR2 的 MenuItem 在运行时把 caption 在 ' (tooltip)' 处拆成标题与
        tooltip 两部分显示——strings 表的整串条目对拆分后的部分串必然
        查不中（"10% Extra" 这类子文本）。为每个含标记的已译条目派生
        两条部分条目（译文同步拆分），追加进 zz_embedded.rpy
        （导出副本，全量重写安全）。
        """
        from services.embedded_table import ZZ_NAME

        zz = tl_dir / ZZ_NAME
        # 收集全部 tl 文件（含 zz）的现有 old，避免写出重复条目
        olds = set()
        for rpy in tl_dir.rglob('*.rpy'):
            try:
                text = rpy.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            olds.update(re.findall(r'^\s+old "(.*)"', text, re.M))

        additions = []
        seen = set(olds)
        for orig, trans in translation_dict.items():
            if self._TOOLTIP_MARK not in orig or not trans:
                continue
            # build_translation_dict 注入的 !t 变体键跳过——同一原文的
            # 变体会重复派生一套 old 仅差 !t 的条目（按注入集合判断，
            # 不用 strip 差异：源码原文自带 !t 的键会被误伤）
            if orig in getattr(self, '_tflag_variant_keys', ()):
                continue
            title_o, tip_o = orig.split(self._TOOLTIP_MARK, 1)
            if self._TOOLTIP_MARK not in trans:
                continue   # 译文丢了标记（闸门会拦），派生无意义
            title_t, tip_t = trans.split(self._TOOLTIP_MARK, 1)
            for part_o, part_t in ((title_o, title_t), (tip_o, tip_t)):
                if not part_o or not part_t:
                    continue
                if part_o in seen:
                    continue
                seen.add(part_o)
                additions.append((part_o, part_t))

        if not additions:
            return 0
        parts = []
        if not zz.exists():
            parts.append('translate chinese strings:\n')
        for part_o, part_t in additions:
            # translation_dict 的 key/value 是入库形态（\n 字面、\ 双写、
            # 引号不转义）——写文件形态只需补引号转义。
            # 不做 % 转义：拆分条目只经 LR2 自定义菜单的 textbutton/!t
            # 显示（Text 直显，不走菜单选项的 % 格式化），%% 会原样显示
            o_file = part_o.replace('"', '\\"')
            t_file = part_t.replace('"', '\\"')
            parts.append(f'\n    # (tooltip) 拆分派生\n'
                         f'    old "{o_file}"\n'
                         f'    new "{t_file}"\n')
        with open(zz, 'a', encoding='utf-8') as f:
            f.write('\n'.join(parts) + '\n')
        return len(additions)

    def _fill_strings(self, tl_dir: Path, translation_dict: dict, progress_cb=None) -> int:
        """填充字符串翻译，progress_cb(已处理文件数, 总文件数) 回报进度"""
        def _handle(lines):
            filled = 0
            new_lines = []
            i = 0
            while i < len(lines):
                line = lines[i]
                old_match = re.match(r'^\s+old\s+"(.*)"\s*$', line)
                if old_match:
                    old_text = old_match.group(1).replace('\\"', '"')
                    new_lines.append(line)
                    translated = translation_dict.get(old_text)
                    if translated is None:
                        # 仅真实插值需要 !t 键归一；字面 [[!t 保持原样，
                        # 避免剥尾后错查成另一条原文。
                        normalized = markup_check.normalize_interpolation_flags(old_text)
                        if normalized != old_text:
                            translated = translation_dict.get(normalized)

                    if i + 1 < len(lines):
                        new_match = re.match(r'^\s+new\s+"(.*)"\s*$', lines[i + 1])
                        if new_match:
                            if translated:
                                probs = markup_check.check_pair(old_text, translated)
                                if probs:
                                    self._blocked.append(
                                        (old_text, '；'.join(probs)))
                                    # 重填时旧 new 可能仍是坏译文；按 old
                                    # 定向恢复并复用 !t/% 转义，不留编译错误。
                                    restored = rewrite_string_new_statement(
                                        lines[i + 1], old_text)
                                    new_lines.append(restored or lines[i + 1])
                                else:
                                    # .format 模板（含 {N} 占位）不做 % 转义：
                                    # {1:+.0%} 的 % 是格式规格，双写会把
                                    # .format 炸掉（生产事故）
                                    pct = ('none' if re.search(r'\{\d', old_text)
                                           else 'string')
                                    # ' (disabled)' 是游戏逻辑标记
                                    # （MenuItem 靠它判敏感），绝不可译：
                                    # 译文换了中文括注就恢复英文标记
                                    if (old_text.endswith(' (disabled)')
                                            and not translated.endswith(
                                                ' (disabled)')):
                                        translated = re.sub(
                                            r'\s*[（(][^）)]*[）)]\s*$', '',
                                            translated).rstrip() + ' (disabled)'
                                    escaped = escape_translation(
                                        markup_check.add_tflag(translated),
                                        percent=pct)
                                    new_lines.append(f'    new "{escaped}"')
                                    filled += 1
                            else:
                                # 未入库的人工译文保持原样；blank 自愈会按
                                # 报错行定向恢复，普通导出不得代为删除。
                                new_lines.append(lines[i + 1])
                            i += 2
                            continue

                new_lines.append(line)
                i += 1

            return new_lines, filled

        return self._rewrite_tl_files(tl_dir, _handle, progress_cb)

    def _write_character_names(self, export_dir: Path, log) -> int:
        """生成角色名翻译文件，返回处理的角色变量数

        游戏里 Character("Name") 的名字若未用 _() 包装，不会进入 Ren'Py
        翻译系统（tl 模板中没有对应 old/new 行），人名表译文无从生效。
        这里扫描源码中的角色定义，生成 translate python 块：
        切到中文时覆盖 .name 为人名表译文，切回英文时还原。

        按源码判断而不是按库里的标记：dynamic=True（引擎会把名字当
        Python 表达式求值）或由动态 kind 继承的角色一律不写覆盖，否则
        游戏里该角色说话时会报错；旧项目不重新提取也安全。名字被翻译
        函数包裹的也不写：这类名字走 translate strings 条目，条目译文
        优先于人名表（见 iter_override_conflicts）。
        """
        import character_defs

        characters = self.db.get_characters()
        # 身份键 -> 中文名（角色身份按变量，同名显示名不会串）
        var_cn = {}
        for c in characters:
            cn = '' if c.get('keep_original') else effective(c).strip()
            var = (c.get('variable') or '').strip()
            if cn and var:
                var_cn[var] = cn
        if not var_cn:
            return 0

        defs = character_defs.scan_directory(export_dir / 'game',
                                             skip_dirs=('tl',))
        assigns = []  # (导出目标, 原名, 中文名)
        seen = set()
        for d in defs:
            cn = var_cn.get(d.variable, '')
            # 动态名、翻译函数包裹的名字、占位符（[var]）、未翻译、
            # 保留原名（译名等于原名）都不写覆盖
            if not cn or d.dynamic or d.wrapped:
                continue
            en = d.name
            if not en.strip() or '[' in en or cn == en:
                continue
            key = (d.lhs, en)
            if key in seen:
                continue
            seen.add(key)
            assigns.append((d.lhs, en, cn))
        if not assigns:
            log('未在游戏源码中找到可替换的角色名定义，本次跳过角色名翻译；'
                '可在人名页手动翻译后重新导出')
            return 0

        lines = [
            '# 角色名翻译（导出工具自动生成）',
            '# Character() 名字未包 _()，不在翻译系统内，',
            '# 用 translate python 块在语言切换时覆盖/还原 .name。',
        ]
        for lang, use_cn in (('chinese', True), ('None', False)):
            lines.append(f'translate {lang} python:')
            for lhs, en, cn in assigns:
                name = (cn if use_cn else en).replace('"', '\\"')
                lines.append(f'    {lhs}.name = "{name}"')
            lines.append('')

        out = export_dir / 'game' / 'tl' / 'chinese' / 'zz_char_names.rpy'
        out.write_text('\n'.join(lines), encoding='utf-8')
        return len(assigns)

    _ANCHOR_NULL_HEIGHT_RE = re.compile(r'^\s*null height\b')
    _ANCHOR_HBOX_RE = re.compile(r'^\s*hbox:\s*(?:#.*)?$')
    _SCREEN_PREFERENCES_RE = re.compile(r'^screen\s+preferences\s*\(')

    def _screens_candidates(self, export_dir: Path) -> list:
        """screens.rpy 候选路径：常见位置优先，game/** 下其余同名文件兜底
        （排除 tl/ 翻译目录）"""
        game = export_dir / 'game'
        candidates = [game / 'screens.rpy', game / 'scripts' / 'screens.rpy']
        if game.exists():
            candidates += sorted(
                p for p in game.rglob('screens.rpy')
                if 'tl' not in p.relative_to(game).parts
                and p not in candidates)
        return [p for p in candidates if p.is_file()]

    def _find_injectable_screens(self, export_dir: Path):
        """找可注入语言按钮的 screens.rpy。

        返回 (path, lines, insert_index)：lines 为 None 表示该文件已注入过；
        所有候选都不可注入（无 screen preferences 块或无锚点）返回 None。
        """
        for path in self._screens_candidates(export_dir):
            try:
                lines = path.read_text(encoding='utf-8').split('\n')
            except OSError:
                continue
            if any('Language("chinese")' in l for l in lines):
                return path, None, None

            # 定位 screen preferences 块：顶级语句到下一个顶级语句之间
            start = next((i for i, l in enumerate(lines)
                          if self._SCREEN_PREFERENCES_RE.match(l)), None)
            if start is None:
                continue
            end = next(
                (i for i in range(start + 1, len(lines))
                 if lines[i] and not lines[i].startswith((' ', '\t', '#'))),
                len(lines))
            block = lines[start:end]

            # 语义锚点：模板里 radio/check 与 slider 两组设置之间的间隔
            anchor = next((i for i, l in enumerate(block)
                           if self._ANCHOR_NULL_HEIGHT_RE.match(l)
                           and 'pref_spacing' in l), None)
            if anchor is None:
                anchor = next(
                    (i for i, l in enumerate(block)
                     if self._ANCHOR_HBOX_RE.match(l)
                     and any('slider' in b and 'style_prefix' in b
                             for b in block[i + 1:i + 4])), None)
            if anchor is None:
                continue
            return path, lines, start + anchor
        return None

    def _repair_legacy_prefix_wraps(self, export_dir: Path, log) -> None:
        """还原旧版包装 bug 写入的 f_("...") 等坏包装（详见常量区注释）。

        只对导出副本动手，不改工作副本；模式极窄（前缀字母 + _( + 单行
        字面量 + 紧邻右括号），误伤面可忽略。有残留（多行/三引号）时
        输出警告行号提示人工处理。
        """
        fixed = 0
        leftovers = []
        for path in export_dir.rglob('*.rpy'):
            if 'tl' in path.parts:
                continue
            try:
                text = path.read_text(encoding='utf-8')
            except (OSError, UnicodeDecodeError):
                continue
            if not _LEGACY_WRAP_FIND_RE.search(text):
                continue
            new_text, n = _LEGACY_WRAP_FIX_RE.subn(r'\1\2', text)
            for i, line in enumerate(new_text.split('\n'), 1):
                if _LEGACY_WRAP_FIND_RE.search(line):
                    leftovers.append((path, i, line.strip()[:80]))
            if n:
                path.write_text(new_text, encoding='utf-8')
                fixed += n
        if fixed:
            log(f'已修复 {fixed} 处旧版译文写法错误，否则游戏运行时会报错')
        for path, line_no, line in leftovers:
            log(f'警告: {path.relative_to(export_dir)}:{line_no} '
                f'疑似多行前缀坏包装未自动还原: {line}')

    def _repeat_positions(self, rows, path, root):
        # Only expand positions actually reported by the scanner, never arbitrary
        # identical strings (which might be keys or comments on the same line).
        if not hasattr(self.db, 'embedded_extra_columns'):
            return rows
        extra = self.db.embedded_extra_columns(path)
        from embedded_strings import _without_comment
        expanded = [dict(r) for r in rows]
        files = {}
        for r in expanded[:]:
            if r['id'] not in extra:
                continue
            file = Path(root) / r['rel_file']
            if file not in files:
                try:
                    files[file] = file.read_text(encoding='utf-8').splitlines()
                except (UnicodeError, OSError):
                    files[file] = []
            lines = files[file]
            if not 0 < r['line'] <= len(lines):
                continue
            line = _without_comment(lines[r['line'] - 1])
            cols = [r['col_start'], *extra[r['id']]]
            # A prior wrap on the same line may have shifted all f-strings.
            if not all(line.startswith(r['raw'], col) for col in cols):
                hits = [m.start() for m in re.finditer(re.escape(r['raw']), line)]
                if len(hits) != len(cols):
                    continue
                cols = hits
                r['col_start'] = cols[0]
            expanded.extend(dict(r, col_start=col) for col in cols[1:])
        return expanded

    def _apply_marked_wraps(self, export_dir: Path, log) -> None:
        """在导出副本上应用 wrap 路径的 _() 包裹

        源码只读原则：标记阶段不改工作副本，包裹推迟到此（导出副本
        一次性应用）。wrap 行的译文条目早已由 zz 表合成入库（regen
        覆盖全部 marked 行），_() 查找与 strings 表共用存储，无需
        SDK 重新提取。行号漂移由 relocate_wrap_candidates 同文件
        重定位（重定位成功回写库内坐标）。无法定位的行跳过——zz
        条目无害残留，该处显示英文。
        """
        from embedded_strings import (apply_wrapping,
                                      relocate_wrap_candidates,
                                      resolve_source_root)

        rows = self.db.get_marked_embedded(apply_path='wrap')
        if not rows:
            return
        # 导出副本结构与工作副本一致：export_dir/game/ 为游戏根
        source_root = resolve_source_root(export_dir / 'game')
        rows = self._repeat_positions(rows, 'wrap', source_root)
        candidates, moved_ids, lost_ids = relocate_wrap_candidates(
            rows, str(source_root))
        for row_id, line, col in moved_ids:
            self.db.update_embedded_position(row_id, line, col)
        wrapped, skipped, _ok = apply_wrapping(candidates)
        if wrapped:
            log(f'已为 {wrapped} 处界面文本添加翻译标记')
        if moved_ids:
            log(f'  其中 {len(moved_ids)} 处因行号漂移已重定位')
        if skipped or lost_ids:
            log(f'警告: {skipped + len(lost_ids)} 处包裹定位失败'
                '（源码可能已更新，请重新扫描内嵌文本）；'
                '对应位置将保持英文')
        # 编译校验失败时 healer 依赖行号匹配定位失败处，
        # skipped/lost 的行号可能已漂移——healer 侧另有文本匹配兜底

    def _transform_fstrings(self, export_dir: Path, log) -> None:
        """在导出副本上把已标记的 f-string 改写为模板翻译形态

        与 wrap 应用同一批：源码只读原则下 f-string 的模板化改写
        （_("...{0}...").format(...) / _("...[var]...")）只在导出副本
        发生；模板译文条目早已由 zz 表合成入库。行号漂移同文件重定位
        并回写库坐标；定位/派生失败跳过不阻断（该处保持英文）。
        """
        from embedded_strings import resolve_source_root
        from fstring_strings import transform_fstring_literals

        rows = self.db.get_marked_embedded(apply_path='fstring')
        if not rows:
            return
        source_root = resolve_source_root(export_dir / 'game')
        rows = self._repeat_positions(rows, 'fstring', source_root)
        done, moved_ids, lost_ids = transform_fstring_literals(
            rows, str(source_root))
        for row_id, line, col in moved_ids:
            self.db.update_embedded_position(row_id, line, col)
        if done:
            log(f'已将 {done} 处带变量的界面文本改写为可翻译格式')
        if moved_ids:
            log(f'  其中 {len(moved_ids)} 处因行号漂移已重定位')
        if lost_ids:
            log(f'警告: {len(lost_ids)} 处 f-string 改写定位/派生失败'
                '（源码可能已更新，请重新扫描内嵌文本）；'
                '对应位置将保持英文')

    def _apply_ttag_literals(self, export_dir: Path, log) -> None:
        """含插值的已标记 table 行：源码字面量的插值补 !t（值通道翻译）

        Ren'Py 替换式"先译模板、后插值"——[x] 的值原样插入，[x!t] 的
        值先过 strings 表。zz 条目（regen 从行 text 生成）已带 !t，
        字面量必须同步改写才查得中。定位纪律与 wrap 应用一致
        （位置校验/同文件重定位/回写坐标/失败跳过告警）。

        必须在 _sweep_ttag 之前运行：先按 raw（无 !t）定位已标记行，
        再由幂等的清扫兜底未标记位置。
        """
        from embedded_strings import resolve_source_root
        from markup_check import add_tflag, extract_interps

        rows = [r for r in self.db.get_table_marked_embedded()
                if extract_interps(r['text'])]
        if not rows:
            return
        source_root = resolve_source_root(export_dir / 'game')

        # 逐行定位（raw 校验 → 同文件重定位），再按文件倒序改写
        file_lines: dict = {}
        located = []
        lost = 0
        for r in rows:
            rel = r['rel_file']
            if rel not in file_lines:
                try:
                    file_lines[rel] = (source_root / rel).read_text(
                        encoding='utf-8').split('\n')
                except OSError:
                    file_lines[rel] = None
            lines = file_lines[rel]
            if lines is None:
                lost += 1
                continue
            idx = r['line'] - 1
            hits = []
            if (0 <= idx < len(lines)
                    and lines[idx][r['col_start']:r['col_start'] + len(r['raw'])]
                    == r['raw']):
                hits.append((r['line'], r['col_start']))
            else:
                for ln, line in enumerate(lines, 1):
                    start = 0
                    while True:
                        col = line.find(r['raw'], start)
                        if col < 0:
                            break
                        hits.append((ln, col))
                        start = col + 1
            if not hits:
                lost += 1
                continue
            if len(hits) > 1:
                hits.sort(key=lambda h: abs(h[0] - r['line']))
            ln, col = hits[0]
            located.append((r, ln, col))
            if (ln, col) != (r['line'], r['col_start']):
                self.db.update_embedded_position(r['id'], ln, col)

        by_file: dict = {}
        for item in located:
            by_file.setdefault(item[0]['rel_file'], []).append(item)
        done = 0
        for rel, items in by_file.items():
            lines = file_lines[rel]
            changed = False
            for r, ln, col in sorted(items, key=lambda x: (x[1], x[2]),
                                     reverse=True):
                idx = ln - 1
                line = lines[idx]
                if line[col:col + len(r['raw'])] != r['raw']:
                    lost += 1
                    continue
                new_raw = add_tflag(r['raw'])
                if new_raw != r['raw']:
                    lines[idx] = line[:col] + new_raw + line[col + len(r['raw']):]
                    done += 1
                    changed = True
            if changed:
                (source_root / rel).write_text('\n'.join(lines),
                                               encoding='utf-8')
        if done:
            log(f'已为 {done} 处界面文本的变量添加翻译标记，变量内容也会被翻译')
        if lost:
            log(f'警告: {lost} 处 !t 改写定位失败（该处值将保持英文）')

    # 值通道清扫的两类字面量：
    # 1) text/textbutton/label/tooltip 属性行的字符串（含纯插值模板
    #    "[item.title!i]"——从未成候选、无 zz 条目，!t 是唯一通道）
    # 2) _() 包裹的字符串（其 old 条目在下面同步补 !t）
    # 关键字必须是屏幕语句：前不可为标识符字符/点（tooltip.append 是方法
    # 调用不是属性行），后不可为点。
    _TTAG_PROP_RE = re.compile(
        r'(?<![\w.])(?:textbutton|text|label|tooltip)\b(?!\s*\.)')

    def _sweep_ttag(self, export_dir: Path, log) -> None:
        """导出副本全量值通道清扫：剩余插值统一补 !t

        两部分，全部幂等（add_tflag 跳过已含 t 的插值）：
        - 屏幕属性行/_() 包裹的源码字面量
        - 全部 tl 文件 strings 块的 old 行（SDK 模板里的原生 _() 条目）
        zz 条目在 regen 时已带 !t，此处自然跳过。
        """
        from embedded_strings import _PY_STRING_RE, _string_prefix
        from markup_check import add_tflag

        fixed_src = 0
        game_root = export_dir / 'game'
        for rpy in game_root.rglob('*.rpy'):
            if 'tl' in rpy.parts:
                continue
            try:
                lines = rpy.read_text(encoding='utf-8',
                                      errors='ignore').split('\n')
            except OSError:
                continue
            changed = False
            for i, line in enumerate(lines):
                is_prop = bool(self._TTAG_PROP_RE.search(line))
                if not is_prop and '_(' not in line:
                    continue
                # 注意：finditer 绑定的是原字符串——改写后位置会漂移，
                # 单行多字面量时用「逐次从偏移 0 起找一个改一个」的循环
                while True:
                    edited = False
                    for m in _PY_STRING_RE.finditer(line):
                        # 带前缀字面量：含 { 的 f-string 跳过（{} 里是 Python
                        # 表达式，下标会被 add_tflag 改成非法语法——由
                        # _transform_fstrings 专门处理）；不含 { 的
                        # f-string（如 f"[obedience_label]: [...]"，只有
                        # Ren'Py 插值）安全，照常补 !t
                        if _string_prefix(line, m.start()) \
                                and '{' in m.group(0):
                            continue
                        if not is_prop:
                            # _() 规则：字面量必须紧跟 _( 之后——但不能是
                            # __(（f-string 变换已写好的立即翻译输出，
                            # 再补 !t 会把 [{0}] 改成 [{0}!t] 二次破坏）
                            prefix = line[max(0, m.start() - 3):m.start()]
                            if (not prefix.endswith('_(')
                                    or prefix.endswith('__(')):
                                continue
                        new_lit = add_tflag(m.group(0))
                        if new_lit != m.group(0):
                            line = line[:m.start()] + new_lit + line[m.end():]
                            fixed_src += 1
                            changed = True
                            edited = True
                            break
                    if not edited:
                        break
                if changed:
                    lines[i] = line
            if changed:
                rpy.write_text('\n'.join(lines), encoding='utf-8')

        fixed_tl = 0
        tl_dir = game_root / 'tl' / 'chinese'
        if tl_dir.is_dir():
            for rpy in tl_dir.rglob('*.rpy'):
                try:
                    lines = rpy.read_text(encoding='utf-8',
                                          errors='ignore').split('\n')
                except OSError:
                    continue
                changed = False
                for i, line in enumerate(lines):
                    if not re.match(r'^\s+old\s+"', line):
                        continue
                    new_line = add_tflag(line)
                    if new_line != line:
                        lines[i] = new_line
                        fixed_tl += 1
                        changed = True
                if changed:
                    rpy.write_text('\n'.join(lines), encoding='utf-8')

        if fixed_src or fixed_tl:
            log(f'已为 {fixed_src} 处游戏脚本与 {fixed_tl} 处翻译模板的变量添加翻译标记')

    def _pick_kept_decompiled(self, export_dir: Path,
                              decompiled_rels: list,
                              inline: bool = True) -> list:
        """从反编译产物中挑出必须随导出保留的文件，返回相对路径列表。

        保留两类：
        - 可注入语言按钮的 screens.rpy（rpyc-only 游戏的切换入口），
          仅内嵌按钮方式需要；浮标与默认中文方式不碰游戏屏幕脚本
        - 含内嵌标记 _() 的文件——删除后游戏跑原始 rpyc，_() 查找不存在，
          内嵌译文全部失效

        dropped_decompiled_files 记录被自愈判定编译失败而放弃的文件，
        永久排除。保留的文件由导出后编译校验兜底。
        """
        rels_set = set(decompiled_rels)
        dropped = set(_json.loads(
            self.db.get_meta('dropped_decompiled_files') or '[]'))

        keep = set()

        found = self._find_injectable_screens(export_dir) if inline else None
        if found and found[1] is not None:
            rel = found[0].relative_to(export_dir).as_posix()
            if rel in rels_set:
                keep.add(rel)

        # 内嵌候选的 rel_file 以 game/game/ 为基准（resolve_source_root），
        # 反编译清单以项目 game/ 为基准，差一层 'game/' 前缀
        for row in self.db.get_marked_embedded():
            rel = row['rel_file']
            if not rel.startswith('game/'):
                rel = 'game/' + rel
            if rel in rels_set:
                keep.add(rel)

        return sorted(keep - dropped)

    def drop_decompiled_sources(self, export_dir: Path, log) -> int:
        """编译校验之后、打包之前：移除未保留的反编译 .rpy，返回移除个数。

        源码必须留到校验结束：校验用的 SDK 可能比编译项目字节码的 SDK 旧
        （旧版本应用创建的项目、兜底建项后导出转用精确版本），此时它读不了
        项目里的 .rpyc，只有反编译源码能让校验跑完。移除失败直接抛错——
        把反编译源码打进包会让游戏改跑反编译代码。
        """
        decompiled_rels = load_decompiled_manifest(self.db, 'decompiled_rpy_files')
        kept = set(load_decompiled_manifest(self.db, 'kept_decompiled_files'))
        removed = 0
        export_root = Path(export_dir).resolve()
        for rel in decompiled_rels:
            # 清单来自项目库（导入的项目包不可信）：只删导出目录内、名字
            # 以 .rpy 结尾的普通文件，越界或可疑的路径跳过并记日志
            if not isinstance(rel, str) or rel in kept:
                continue
            candidate = Path(rel)
            if (candidate.is_absolute() or '..' in candidate.parts
                    or not (rel.endswith('.rpy')
                            or rel.endswith('.rpy.broken'))):
                log(f'跳过可疑的反编译路径: {rel}')
                continue
            target = export_dir / candidate
            try:
                inside = target.resolve().is_relative_to(export_root)
            except OSError:
                inside = False
            if not inside:
                log(f'跳过可疑的反编译路径: {rel}')
                continue
            if target.is_file():
                target.unlink()
                removed += 1
        if removed:
            log(f'已移除 {removed} 个反编译产生的 .rpy（游戏将运行原始 .rpyc）')
        return removed

    def _apply_language_switch(self, export_dir: Path, log, mode: str):
        """按导出选项添加语言切换，并让游戏默认以中文启动。

        default：只默认中文；float：加独立浮标；inline：注入游戏设置界面。
        游戏自带语言切换按钮时，浮标与默认中文都不做（界面会禁用这两个
        选项，这里是给直接调用接口的兜底）；内嵌按钮找不到位置时退回
        默认中文。
        """
        if mode not in LANGUAGE_SWITCH_MODES:
            log(f'未知的语言切换方式 {mode}，按默认中文处理')
            mode = 'default'
        native = self._game_has_language_switch(export_dir / 'game')
        if mode == 'float':
            if native:
                log('游戏自带语言切换按钮，不添加浮标')
            else:
                self._add_language_float(export_dir, log)
        elif mode == 'inline':
            if self._find_injectable_screens(export_dir) is None:
                log('警告：未找到可添加内嵌语言按钮的位置，本次不带语言切换按钮，'
                    '游戏默认以中文启动')
            else:
                self._add_language_selector(export_dir, log)
        if native:
            log('游戏自带语言切换按钮，不设置默认中文')
        else:
            # 默认以中文启动（没有切换按钮的游戏也无需手动切换）
            self._set_default_language(export_dir, log)

    def _add_language_float(self, export_dir: Path, log):
        """写独立的语言切换浮标文件（不改游戏任何屏幕脚本）"""
        game = export_dir / 'game'
        target = game / 'tl' / 'chinese' / 'zz_rt_language.rpy'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_LANGUAGE_FLOAT_SOURCE, encoding='utf-8')
        log('已添加语言切换浮标（主菜单与设置界面左上角，可拖动）')

    @staticmethod
    def _game_has_language_switch(game: Path) -> bool:
        """游戏自己的脚本里是否自带语言切换按钮（Language 动作）"""
        if not game.is_dir():
            return False
        for rpy in game.rglob('*.rpy'):
            if 'tl' in rpy.relative_to(game).parts:
                continue
            try:
                text = rpy.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            if _NATIVE_LANGUAGE_SWITCH_RE.search(text):
                return True
        return False

    def _add_language_selector(self, export_dir: Path, log):
        """添加语言选择界面。
        结构化注入：定位 screen preferences 块，在块内找语义锚点
        （radio/check 与 slider 两组设置之间的 null height 间隔，
        或 slider hbox 本身），继承锚点缩进插入。比整行精确匹配
        耐模板改动；找不到可注入目标时响亮告警。
        """
        found = self._find_injectable_screens(export_dir)
        if found is None:
            log('警告：未找到可添加语言切换的位置，本次导出不带语言选择按钮')
            return

        source, lines, insert_at = found
        if lines is None:
            log('语言选择已存在')
            return

        anchor_line = lines[insert_at]
        indent = anchor_line[:len(anchor_line) - len(anchor_line.lstrip())]
        insert = [
            f'{indent}vbox:',
            f'{indent}    label _("Language")',
            f'{indent}    textbutton "English" action Language(None)',
            f'{indent}    textbutton "中文" action Language("chinese")',
            '',
        ]
        lines[insert_at:insert_at] = insert

        with open(source, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

        log(f'已添加语言选择（{source.relative_to(export_dir)}）')

    def _set_default_language(self, export_dir: Path, log):
        """默认以中文启动（追加到已有的 tl/chinese 骨架文件，不新增文件）。

        仅首次生效：玩家之后用 Language 按钮切换的选择会被保留
        （persistent 标记记录是否已应用过默认值；Language(None) 会把
        _preferences.language 重置为 None，不能仅靠它判断是否首次）。
        """
        tl_dir = export_dir / 'game' / 'tl' / 'chinese'
        if not tl_dir.exists():
            log('警告：没有 tl/chinese 目录，跳过默认语言设置')
            return

        files = list(tl_dir.rglob('*.rpy'))
        if not files:
            log('警告：tl/chinese 下没有骨架文件，跳过默认语言设置')
            return

        marker = '_rt_default_lang'
        for p in files:
            try:
                if marker in p.read_text(encoding='utf-8', errors='ignore'):
                    log('默认语言已设置')
                    return
            except OSError:
                pass

        target = next(
            (p for p in files if p.name == 'common.rpy'),
            next((p for p in files if p.name == 'screens.rpy'), files[0]))
        block = (
            '\n\n# 默认以中文启动（导出工具自动生成）。仅首次生效，\n'
            '# 玩家之后在设置界面切换的语言选择会被保留。\n'
            'init -10 python:\n'
            f'    if not getattr(persistent, "{marker}", False):\n'
            f'        persistent.{marker} = True\n'
            '        if _preferences.language is None:\n'
            '            _preferences.language = "chinese"\n'
        )
        with open(target, 'a', encoding='utf-8') as f:
            f.write(block)

        log(f'已设置默认中文启动（追加到 {target.name}）')

    def _write_rt_helpers(self, export_dir: Path, log) -> None:
        """写运行时助手文件（tl/chinese/zz_rt_helpers.rpy，每次全量重写）

        rt_translate(s)：安全立即翻译。__() 直调 translate_string，内部
        re.sub 收到 float/int 即 TypeError（显示层替换式会先 str()，直调
        必须自带防护）——f-string 变换的实参用它。
        注意命名不能以下划线开头：屏幕代码里 `_name` 会被 Ren'Py 改编成
        屏幕局部名（_m1_screenname__name）而 NameError。
        init python 在 tl 文件里不受语言门控（只有 translate 块受门控），
        任何语言下都可用。
        """
        tl_dir = export_dir / 'game' / 'tl' / 'chinese'
        tl_dir.mkdir(parents=True, exist_ok=True)
        content = (
            '# 导出工具运行时助手（自动生成，每次导出全量重写）\n'
            'init -10 python:\n'
            '    def rt_translate(s):\n'
            '        return __(s) if isinstance(s, str) else s\n'
        )
        (tl_dir / 'zz_rt_helpers.rpy').write_text(content, encoding='utf-8')
        log('已写入导出辅助脚本')

    @staticmethod
    def _require_user_fonts() -> list:
        """用户放置的中文字体列表；未放置时抛错终止导出。

        软件不携带字体（版权原因）：用户在 数据根/fonts/ 自行放置
        .ttf/.otf/.ttc；数据根优先，exe 旁同名文件被数据根覆盖。
        """
        from rt_home import home
        from services.game_fonts import list_software_fonts

        font_files = list_software_fonts()
        if not font_files:
            raise RuntimeError(
                '未找到中文字体，导出已终止。软件不自带字体：请将一个'
                '中文字体文件（.ttf/.otf/.ttc）放入 '
                f'{home() / "fonts"}/ 后重新导出'
                '（没有字体的导出包中文将无法显示）')
        return font_files

    def _add_chinese_font(self, export_dir: Path, log, font_files: list):
        """添加中文字体支持（字体清单由 _require_user_fonts 预检提供）

        游戏自带字体通常不含中文字形：写一份字体替换表，把游戏里的字体
        （引擎内置、散文件、rpa 包内）映射到中文字体。替换关系按项目的
        字体配置决定（meta font_default / font_replacements）。
        """
        from services.game_fonts import detect_game_fonts, normalize_font_name

        dest = export_dir / 'game' / 'fonts'
        dest.mkdir(exist_ok=True)

        for f in font_files:
            try:
                shutil.copy2(f, dest / f.name)
            except Exception as e:
                log(f'复制字体失败: {e}')

        # 配置 gui.rpy
        font_name = font_files[0].name
        font_path = f'fonts/{font_name}'

        gui_paths = [
            export_dir / 'game' / 'scripts' / 'gui.rpy',
            export_dir / 'game' / 'gui.rpy',
        ]

        for gui_file in gui_paths:
            if gui_file.exists():
                with open(gui_file, 'r', encoding='utf-8') as f:
                    content = f.read()

                content = re.sub(
                    r'(define gui\.text_font\s*=\s*)"[^"]*"',
                    lambda m: f'{m.group(1)}"{font_path}"', content
                )
                content = re.sub(
                    r'(define gui\.name_text_font\s*=\s*)"[^"]*"',
                    lambda m: f'{m.group(1)}"{font_path}"', content
                )
                content = re.sub(
                    r'(define gui\.interface_text_font\s*=\s*)"[^"]*"',
                    lambda m: f'{m.group(1)}"{font_path}"', content
                )

                with open(gui_file, 'w', encoding='utf-8') as f:
                    f.write(content)

                log(f'已配置 {gui_file.name}')
                break

        tl_chinese_dir = export_dir / 'game' / 'tl' / 'chinese'
        if not tl_chinese_dir.exists():
            return

        available = {f.name for f in font_files}
        default = self.db.get_meta('font_default') or font_name
        if default not in available:
            log(f'默认替换字体 {default} 不在软件内字体里，改用 {font_name}')
            default = font_name
        try:
            replacements = _json.loads(
                self.db.get_meta('font_replacements') or '{}')
            if not isinstance(replacements, dict):
                replacements = {}
        except ValueError:
            replacements = {}

        # 刚复制进去的中文字体自身不参与映射（否则自我替换）
        own_fonts = {f'fonts/{f.name}' for f in font_files}

        table = {}
        basename_targets = {}
        replaced = kept = 0
        for font in detect_game_fonts(export_dir):
            if font.source == 'file' and font.path in own_fonts:
                continue
            target = replacements.get(font.id, default)
            if target is None or target == '':
                kept += 1
                continue
            if target not in available:
                log(f'{font.path} 配置的替换字体 {target} 不在软件内字体里，'
                    f'改用 {default}')
                target = default
            value = (f'fonts/{target}', False, False)
            for bold in (False, True):
                for italic in (False, True):
                    table[(normalize_font_name(font.path), bold, italic)] = value
            basename_targets.setdefault(
                normalize_font_name(font.name), set()).add(target)
            replaced += 1
        # 只写文件名的引用：两个同名文件的替换不同时取默认，路径键不受影响
        for key, targets in basename_targets.items():
            target = default if len(targets) > 1 else next(iter(targets))
            for bold in (False, True):
                for italic in (False, True):
                    table.setdefault((key, bold, italic),
                                     (f'fonts/{target}', False, False))

        override_file = tl_chinese_dir / 'font_override.rpy'
        override_file.write_text(build_font_override(table), encoding='utf-8')
        log(f'已写入字体映射: tl/chinese/{override_file.name}'
            f'（{replaced} 个字体替换为中文字体，{kept} 个不替换）')
