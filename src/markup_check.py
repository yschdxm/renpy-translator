"""译文标记一致性校验（[插值] 与 {标签}）——翻译链路与导出闸门共用

Ren'Py 文本里有两类机器语法，译文破坏它们会让游戏在渲染该句时报错：
- [表达式] 插值：渲染时 eval，表达式被改写（如 [tribe_name] 译成 [部落名]）
  即 NameError；未闭合的 [ 抛 "String ends with an open format operation"。
- {标签} 文本标签：未知标签 7.x 必崩、8.x 降级为纯文本显示；丢失 {w}/{i}
  等则停顿/强调静默损失。

历史教训（Lab Rats/Wartribe 系生产事故）：提示词只有"保留原样"的软约束，
AI 违反时全链路无代码级检查，坏译文一路入库、导出、进游戏。本模块把
约束变成硬校验，两侧输入统一用库内的 rpy 转义形式（[[ 表示字面 [，
{{ 表示字面 {，与 AI 看到的原文同源）。

校验规则（原文 vs 译文，[[/{{ 先占位再比较集合，{#注释} 两端剔除）：
- 译文出现原文没有的插值 → 违规（改写/编造表达式，渲染时 NameError）
- 原文插值在译文中缺失 → 违规（玩家名等动态内容不再显示）
- 译文出现原文没有的标签 → 违规（编造标签在 7.x 上崩）
- 原文标签在译文中缺失 → 违规（停顿/强调丢失）
- 译文中 [ 或 { 单侧不配对 → 违规（未闭合格式，渲染必炸）；
  原文本身就不平衡时豁免——那是源头的错误（英文版同样会炸），
  译文保持原样不该背锅

Python str.format 占位符（{} / {0} / {0:>3}）无需特判：本身配对，
平衡扫描天然通过；{0} 这类带内容的会作为"标签"参与集合比较，
丢失即违规——正是期望行为（.format 参数丢了运行期一样炸）。

check_pair 返回违规原因列表（空 = 通过）；消息写成对模型的纠正指令，
可直接拼进重试提示。
"""

import re
from collections.abc import Iterator

_TAG_RE = re.compile(r'\{([^{}]+)\}')


def _strip_escapes(text: str) -> str:
    # [[ 与 {{ 是字面转义，先占位避免被当语法解析
    return text.replace('[[', '\x00').replace('{{', '\x01')


def extract_interps(text: str) -> set[str]:
    """保留原有去重接口，标记检查与统计使用相同解析。"""
    return set(interpolations(text))


def interpolation_spans(text: str) -> Iterator[tuple[int, int]]:
    """按原字符串下标返回完整外层插值的半开区间，包含括号，跳过字面 [[。"""
    if '[' not in text:
        return
    depth = 0
    start = i = 0
    while i < len(text):
        ch = text[i]
        if ch == '[':
            if depth == 0:
                if text.startswith('[[', i):
                    i += 2
                    continue
                start = i
            depth += 1
        elif ch == ']' and depth > 0:
            depth -= 1
            if depth == 0:
                yield start, i + 1
        i += 1


def interpolations(text: str, *, include_empty: bool = False) -> list[str]:
    """按出现顺序提取最外层表达式，保留重复项。未闭合尾部由平衡检查处理。"""
    return [expr for start, end in interpolation_spans(text)
            if (expr := text[start + 1:end - 1].strip()) or include_empty]


def strip_tflag(text: str) -> str:
    r"""移除插值旗标链中的 t 旗标（add_tflag 的逆，键归一用）

    栈式扫描（与 add_tflag 对称）：只处理最外层 [...]表达式的尾部旗标
    链——[names[0]!t] → [names[0]]、[mc.stats["str"]!t] →
    [mc.stats["str"]]、[d[_return][0]!t] → [d[_return][0]]，嵌套组内部
    原样（[^\[\]] 类正则处理不了嵌套，最外层 !t 剥不掉会让 check_pair
    对正确译文报「丢失+新增插值」双重误报）。无括号输入视为表达式体
    （extract_interps 的输出，check_pair 归一用）剥尾旗标；字面标点
    不动：'Really!' 的尾 ! 不是旗标（旗标需非空字母），误剥会把
    fallback 查库键改成另一条目（'Really!' → 'Really' 张冠李戴）。
    [[ 字面转义与未闭合尾部不动；格式规格（[x:.1f]）无旗标不动。
    """
    def _strip_expr_tail(expr: str) -> str:
        m = re.search(r'!([a-z?]+)$', expr)
        if not m:
            return expr
        flags = m.group(1).replace('t', '')
        return expr[:m.start()] + (('!' + flags) if flags else '')

    if '[' not in text:
        return _strip_expr_tail(text)

    t = _strip_escapes(text)
    depth = 0
    start = -1
    edits = []   # (组内起, 组内止, 新表达式)——只动最外层组
    for i, ch in enumerate(t):
        if ch == '[':
            if depth == 0:
                start = i
            depth += 1
        elif ch == ']' and depth > 0:
            depth -= 1
            if depth == 0 and start >= 0:
                expr = t[start + 1:i]
                new_expr = _strip_expr_tail(expr)
                if new_expr != expr:
                    edits.append((start + 1, i, new_expr))
                start = -1
    for s, e, ne in reversed(edits):
        t = t[:s] + ne + t[e:]
    # 表达式体场景（extract_interps 输出，如 d[_return][0]!t）：旗标在
    # 整个字符串末尾而非 [...] 组内——组内剥离后再剥一次字符串尾部
    t = _strip_expr_tail(t)
    return t.replace('\x00', '[[').replace('\x01', '{{')


def normalize_interpolation_flags(text: str) -> str:
    """仅在存在真实插值时归一 !t；字面 !t 与转义 [[ 保持原样。"""
    return strip_tflag(text) if extract_interps(text) else text


def add_tflag(text: str) -> str:
    """给文本里每个最外层插值补 !t 旗标（值通道翻译）

    Ren'Py 替换式"先译模板、后插值"——[x] 的值原样插入；[x!t] 的值
    先过 strings 表。已有旗标追加到旗标链（[x!i] → [x!it]，官方文档：
    旗标顺序无关）；已含 t 的幂等跳过（[x!t]/[x!tq] 不重复）。
    栈式扫描、嵌套感知（[d[_return][0]] → [d[_return][0]!t]）；
    [[ 字面转义不动；未闭合的尾部不动。

    跳过带格式规格的插值（[x:.1f] 等）：!t 把值变成字符串后
    format(str, '.1f') 必炸，且格式规格值本就是数字无可译内容。
    """
    t = _strip_escapes(text)
    depth = 0
    start = -1
    # 自后向前插入，保持前部偏移有效
    inserts = []   # (位置, 结束位置, 替换片段)
    for i, ch in enumerate(t):
        if ch == '[':
            if depth == 0:
                start = i
            depth += 1
        elif ch == ']' and depth > 0:
            depth -= 1
            if depth == 0 and start >= 0:
                expr = t[start + 1:i]
                stripped = expr.strip()
                if stripped:
                    repl_expr = _tflag_position(stripped)
                    if repl_expr is not None:
                        # 保留插值内容原有的首尾空白
                        lead = expr[:len(expr) - len(expr.lstrip())]
                        trail = expr[len(expr.rstrip()):]
                        inserts.append((start, i, lead + repl_expr + trail))
                start = -1
    if not inserts:
        return text
    for pos, end, repl in reversed(inserts):
        t = t[:pos + 1] + repl + t[end:]
    return t.replace('\x00', '[[').replace('\x01', '{{')


def _tflag_position(expr: str):
    """判定插值可否补 !t：可补返回补好旗标的表达式，不可补返回 None

    不可补：带顶层格式规格（[x:.1f]——!t 字符串化后 format 必炸）；
    旗标链已含 t；含裸 !（如 != 比较——Ren'Py 按 ! 切旗标，这种
    表达式本身就无法安全追加）。
    可补：无旗标（→ expr!t）/ 有旗标无 t（→ expr + 't'，追加链尾）。
    """
    # 顶层 ':'（不在 []/() 内）= 格式规格起点
    d = 0
    for ch in expr:
        if ch in '[(':
            d += 1
        elif ch in '])':
            d -= 1
        elif ch == ':' and d == 0:
            return None
    # 花括号内容（[{0}] 是"括号包格式占位"的字面文本——.format 后才轮到
    # 它，不是 Ren'Py 插值；加 !t 会把显示值当变量 eval 而 NameError）
    if '{' in expr or '}' in expr:
        return None
    if '!' not in expr:
        return expr + '!t'
    # 旗标链从顶层首个 !字母 起（!= 比较里的 ! 后跟 =，不算旗标）
    for m in re.finditer(r'!([a-zA-Z])', expr):
        flags = expr[m.end() - 1:]
        if re.fullmatch(r'[a-z]+', flags):
            return expr + 't' if 't' not in flags else None
    return None

def extract_tags(text: str) -> set:
    """提取文本标签集合；{#...} 是注释标签（渲染丢弃、翻译查找时剥掉），
    不参与比较。

    标签体必须按原样比较：标签名前导空白会让 Ren'Py 把 `` w`` 当作
    标签名并在运行时抛 Unknown text tag，不能用 strip() 把这种非法
    形态归一成合法标签。注释标签同样只认首字符 #，``{ #...}`` 不在
    白名单内。
    """
    t = _strip_escapes(text)
    return {g for g in _TAG_RE.findall(t) if not g.startswith('#')}


def check_newline(original: str, translation: str) -> list:
    """译文真实换行检查，返回违规原因列表（空 = 通过）

    官方文档口径：Ren'Py 字符串不支持跨行（say/menu/translate 字符串
    都是单逻辑行），字符串内的换行必须写成转义形式 \\n；多行文本要用
    三引号或 _p() 块。AI 把原文的 \\n（两字符）"贴心"展开成真实换行是
    最常见的违规形态——原文没有真实换行而译文有，即为违规。

    原文本身含真实换行（多行模板/_p 块）时译文同形不算违规；
    导出层 escape_translation 本来就能把真实换行安全写成 \\n，
    所以这里只进翻译期纠正链路，不进导出拦截闸门。
    """
    if ('\n' in translation or '\r' in translation) \
            and '\n' not in original and '\r' not in original:
        return ['译文包含原文没有的真实换行符——Ren\'Py 字符串不支持跨行，'
                '请把换行写成转义形式 \\n（反斜杠+n 两字符），'
                '与原文的 \\n 位置一一对应']
    return []


def check_pair(original: str, translation: str) -> list:
    """校验译文相对原文的标记一致性，返回违规原因列表（空 = 通过）

    消息即纠正指令：翻译重试时原样拼给模型，导出闸门里拼进拦截清单。
    """
    problems = []
    o = _strip_escapes(original)
    t = _strip_escapes(translation)

    # 未闭合检测：括号平衡扫描（嵌套感知，如 [len(x[i])] 是合法插值）。
    # 孤立的 ] 与 } 是合法字面字符（depth 为 0 时的闭合侧忽略），Ren'Py
    # 只要求 [ 与 { 转义。原文本身不平衡是源头的错误，译文保持原样不拦
    if _unbalanced(t, '[', ']') and not _unbalanced(o, '[', ']'):
        problems.append('译文存在未闭合的 [（没有配对的 ]）。'
                        '字面方括号必须写成 [[')
    if _unbalanced(t, '{', '}') and not _unbalanced(o, '{', '}'):
        problems.append('译文存在未闭合的 {（没有配对的 }）。'
                        '字面花括号必须写成 {{')

    # 旗标归一（!t 值通道键对齐）：[x!t] 与 [x] 是同一表达式——tl 的
    # old 行被值通道清扫补过 !t，库译文保持源码形态，一致性比较必须
    # 忽略旗标差异，否则正确译文被误判「丢失插值」而拦回英文
    before = interpolations(original, include_empty=True)
    after = interpolations(translation, include_empty=True)
    if after.count('') > before.count(''):
        problems.append('译文新增了空插值 []，字面方括号必须写成 [[')
    o_i = {strip_tflag(e) for e in before if e}
    t_i = {strip_tflag(e) for e in after if e}
    lost_i = o_i - t_i
    if lost_i:
        problems.append('译文丢失了原文的插值表达式 '
                        f'{_fmt(sorted(lost_i), "[", "]")}——必须原样保留，'
                        '不要翻译、不要改名、不要删除')
    new_i = t_i - o_i
    if new_i:
        problems.append('译文出现了原文没有的插值表达式 '
                        f'{_fmt(sorted(new_i), "[", "]")}——禁止添加或改写，'
                        '只能使用原文中的表达式')

    # 标签参数也可能含插值（{a=[url!t]}）：与上方表达式比较同样归一
    # !t，否则导出器重导入会把同一标签误报成「丢失 + 新增」。
    original_tags = extract_tags(strip_tflag(original))
    translation_tags = extract_tags(strip_tflag(translation))
    lost_t = original_tags - translation_tags
    if lost_t:
        problems.append('译文丢失了原文的文本标签 '
                        f'{_fmt(sorted(lost_t), "{", "}")}——必须原样保留')
    new_t = translation_tags - original_tags
    if new_t:
        problems.append('译文出现了原文没有的文本标签 '
                        f'{_fmt(sorted(new_t), "{", "}")}——'
                        '不要添加原文没有的标签')

    return problems


def _unbalanced(t: str, open_ch: str, close_ch: str) -> bool:
    """括号平衡扫描：嵌套合法（[len(x[i])]）；孤立闭合侧视为字面字符"""
    depth = 0
    for ch in t:
        if ch == open_ch:
            depth += 1
        elif ch == close_ch and depth > 0:
            depth -= 1
    return depth > 0


def _fmt(items: list, open_ch: str, close_ch: str) -> str:
    shown = [f'{open_ch}{i}{close_ch}' for i in items[:3]]
    more = f' 等 {len(items)} 个' if len(items) > 3 else ''
    return '、'.join(shown) + more
