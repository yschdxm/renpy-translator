"""角色定义提取：语句级定位 Character() 调用、名字分类、变量赋值解析

renpy_parser（入库）与 game_export（导出）共用，纯函数、零第三方依赖。

为什么不用行级正则：官方文档里的角色名写法有十几种（关键字 name=、
多行调用、character 命名空间、dynamic=True 的表达式名、kind 继承……），
逐条补正则会一直漏。这里按「语句 → 调用 → 参数 → 分类」拆开：
静态可解的写法一次覆盖，解不出的统一归无名，不猜。

导出侧用同一套提取器扫导出目录源码判断 dynamic，不依赖库里的标记，
所以旧项目不重新提取也不会写出坏覆盖。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# dynamic 名字变量的候选值上限：超过视为噪声（变量被挪作他用），按不可解处理
MAX_DYNAMIC_CANDIDATES = 8

# 引擎内置的 kind（00library.rpy），都是静态角色
BUILTIN_KINDS = {
    'adv', 'nvl', 'nvl_narrator', 'name_only', 'centered', 'vcentered',
    'narrator', 'extend',
}

_NAMESPACE_PREFIXES = ('renpy.store.', 'store.', 'character.')
_OPEN = '([{'
_CLOSE = ')]}'
_QUOTES = '"\''
_IDENT_PATH_RE = re.compile(r'^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*$')
_ASSIGN_RE = re.compile(r'^((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)\s*=(?!=)')
_GLOBAL_RE = re.compile(r'^global\s+([\w\s,]+)$')
# (?<![\w.]) 挡掉 MainCharacter / TestMainCharacter / self.Character 之类
_CALL_RE = re.compile(r'(?<![\w.])(?:(?:renpy|store)\.)?(Dynamic)?Character\s*\(')
_MASK_CAND_RE = re.compile(r'["\'#]')
_SPECIAL_RE = re.compile(r'[\n;()\[\]{}#\\]')
_HAS_ALNUM_RE = re.compile(r'[^\W_]')
_UNESCAPE_QUOTE_RE = re.compile(r'\\(["\'])')


@dataclass
class Statement:
    """一条逻辑语句（可能跨行）"""
    lineno: int
    indent: int
    text: str   # 原文
    mask: str   # 等长掩码：字符串内容与注释替换成空格，引号定界符保留


@dataclass
class Assignment:
    """一次字面量赋值"""
    value: str
    level: str       # 'init' | 'runtime'
    priority: int    # init N 的 N（没写为 0）
    order: int       # 全局出现序号（文件序 + 行号）


class AssignmentTable:
    """变量 → 字面量赋值列表"""

    def __init__(self):
        self.vars: dict[str, list[Assignment]] = {}
        self._order = 0

    def add(self, key: str, value: str, level: str, priority: int):
        self._order += 1
        self.vars.setdefault(key, []).append(
            Assignment(value, level, priority, self._order))

    def merge(self, other: 'AssignmentTable'):
        """并入另一张表（order 接在当前表之后，保持文件先后）"""
        base = self._order
        for key, items in other.vars.items():
            bucket = self.vars.setdefault(key, [])
            for a in items:
                bucket.append(Assignment(a.value, a.level, a.priority,
                                         a.order + base))
        self._order = base + other._order

    def resolve_dynamic(self, key: str) -> Optional[tuple]:
        """运行时名字变量的取值 → (主名, [别名])；解析不出返回 None。

        候选过滤：空白、无字母数字（???）、含 [ 或 { 的不算名字。
        主名排序：出现次数多 → init 级优先 → 先出现。
        """
        counts: dict[str, int] = {}
        first: dict[str, int] = {}
        init: dict[str, bool] = {}
        for a in self.vars.get(key, ()):
            if not _is_name_candidate(a.value):
                continue
            counts[a.value] = counts.get(a.value, 0) + 1
            first.setdefault(a.value, a.order)
            if a.level == 'init':
                init[a.value] = True
        if not counts or len(counts) > MAX_DYNAMIC_CANDIDATES:
            return None
        order = sorted(counts, key=lambda v: (
            -counts[v], 0 if init.get(v) else 1, first[v]))
        return order[0], order[1:]

    def resolve_static(self, key: str) -> Optional[str]:
        """非 dynamic 名字变量在 define 时的取值：只用 init 级赋值。

        多个时取（init 优先级, 出现顺序）最大的一个，近似引擎的 init
        执行顺序（优先级先于文件顺序）。不做候选过滤，调用方自行判断
        空白与含 [ 的情况。
        """
        inits = [a for a in self.vars.get(key, ()) if a.level == 'init']
        if not inits:
            return None
        return max(inits, key=lambda a: (a.priority, a.order)).value


@dataclass
class CharDef:
    """一处 Character() 定义及其解析结果"""
    variable: str                 # 身份键（character.e → e）
    lhs: str                      # 导出目标（原始左值）
    lineno: int = 0
    file: str = ''
    name_kind: str = 'missing'    # missing | none | literal | ident | expr
    name_value: str = ''          # literal 的值 / ident 的文本
    wrapped: bool = False         # 名字被 _()/__()/___()/_p() 包裹
    dynamic_explicit: Optional[bool] = None   # 显式 dynamic= 的值
    dyn_call: bool = False        # DynamicCharacter(...)
    kind_ref: str = ''            # kind= 指向的角色变量（'' = 没有或不可解析）
    kind_text: str = ''           # kind= 的原文（掩码形态）
    kind_given: bool = False
    in_character_store: bool = False
    # —— 解析结果 ——
    name: str = ''
    aliases: list = field(default_factory=list)
    dynamic: bool = False
    pending_name: bool = False    # 自身没给名字，等 kind 继承


# ---------------------------------------------------------------- 扫描

def _read_literal(s: str, i: int):
    """s[i] 是引号：返回 (字面量内部原文, 结束下标)；不是合法字面量返回 None"""
    q = s[i]
    triple = s[i:i + 3] == q * 3
    n = len(s)
    j = i + 3 if triple else i + 1
    while j < n:
        ch = s[j]
        if ch == '\\':
            j += 2
            continue
        if triple:
            if s[j:j + 3] == q * 3:
                return s[i + 3:j], j + 3
        elif ch == q:
            return s[i + 1:j], j + 1
        elif ch == '\n':
            return None   # 单行字符串不能跨行：这不是字符串（散落的撇号）
        j += 1
    return None


def _blank(s: str) -> str:
    """把一段文本替换成空格（保留换行，保证行号对齐）"""
    return re.sub(r'[^\n]', ' ', s)


def mask_content(content: str) -> str:
    """等长掩码：字符串内容与注释替换成空格，引号定界符保留。

    之后的括号配对、逗号切分、调用定位都只看掩码，字符串和注释里的
    Character( / 逗号 / 括号不会造成误判。
    """
    pieces = []
    pos = 0      # 下一段原文的起点
    guard = 0    # 这个下标之前的引号/# 已处理过（闭合引号也是候选，要跳过）
    for m in _MASK_CAND_RE.finditer(content):
        i = m.start()
        if i < guard:
            continue
        ch = m.group()
        if ch == '#':
            j = content.find('\n', i)
            if j < 0:
                j = len(content)
            pieces.append(content[pos:i])
            pieces.append(_blank(content[i:j]))
            pos = guard = j
            continue
        lit = _read_literal(content, i)
        if lit is None:
            continue   # 不是真字符串（未闭合/三引号未闭合）：当普通字符
        _, end = lit
        qlen = 3 if content[i:i + 3] == ch * 3 else 1
        pieces.append(content[pos:i + qlen])
        pieces.append(_blank(content[i + qlen:end - qlen]))
        pos = end - qlen   # 闭合定界符留给下一段（与开引号一起保留在掩码里）
        guard = end
    if not pieces:
        return content
    pieces.append(content[pos:])
    return ''.join(pieces)


def iter_statements(content: str, mask: Optional[str] = None) -> list:
    """切出逻辑语句：括号未闭合或行尾反斜杠时并入下一行，顶层 ; 拆开"""
    if mask is None:
        mask = mask_content(content)
    stmts: list = []
    n = len(content)
    pos = 0
    start_line = 1
    start_ls = 0     # 语句起始行在 content 中的起点
    line = 1
    line_start = 0
    depth = 0

    def emit(a: int, b: int):
        raw = content[a:b]
        mk = mask[a:b]
        if not mk.strip():
            return
        lead = content[start_ls:a]
        if lead.strip():
            indent = len(lead)            # 行内（; 之后）起头的语句
        else:
            indent = len(lead) + len(raw) - len(raw.lstrip(' \t'))
        stmts.append(Statement(start_line, indent, raw, mk))

    for m in _SPECIAL_RE.finditer(mask):
        i = m.start()
        ch = m.group()
        if ch == '\n':
            if depth == 0 and not mask[line_start:i].rstrip(' \t').endswith('\\'):
                emit(pos, i)
                pos = i + 1
                start_line = line + 1
                start_ls = i + 1
            line += 1
            line_start = i + 1
        elif ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        elif ch == ';' and depth == 0:
            emit(pos, i)
            pos = i + 1
    emit(pos, n)
    return stmts


def _first_top_colon(mask: str) -> int:
    depth = 0
    for i, ch in enumerate(mask):
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        elif ch == ':' and depth == 0:
            return i
    return -1


def _header_kind(head: str, level: str):
    """块头 → (块类型, init 优先级或 None)；不是块头返回 None"""
    m = re.match(r'^init(?:\s+(-?\d+))?(?:\s+python)?$', head)
    if m:
        return 'init', int(m.group(1) or 0)
    if head == 'python':
        return ('runtime' if level == 'runtime' else 'init'), None
    if re.match(r'^(label|screen)\s+\w+\s*(\(.*\))?$', head):
        return 'runtime', None
    if re.match(r'^menu\s*$', head) or re.match(r'^menu\s+["\']', head):
        return 'runtime', None
    if re.match(r'^(def|class)\s+\w+', head):
        return 'local', None
    if re.match(r'^(transform|style|image)\s+\w+\s*$', head):
        return 'init', None
    return None


def _split_args(raw: str, mask: str) -> list:
    """按顶层逗号切分参数；掩码里字符串内容已是空格，只需跟踪三种括号"""
    parts = []
    depth = 0
    start = 0
    for i, ch in enumerate(mask):
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        elif ch == ',' and depth == 0:
            parts.append((raw[start:i], mask[start:i]))
            start = i + 1
    parts.append((raw[start:], mask[start:]))
    return [(r.strip(), m.strip()) for r, m in parts if m.strip()]


def _match_paren(mask: str, open_idx: int) -> int:
    """mask[open_idx] 是 '('：返回配对 ')' 的下标，找不到返回 -1"""
    depth = 0
    for i in range(open_idx, len(mask)):
        ch = mask[i]
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth -= 1
            if depth == 0:
                return i
    return -1


def _classify_name_arg(raw: str, mask: str):
    """名字参数 → (kind, value, wrapped)

    kind: literal（字符串字面量）/ ident（标识符或点分路径）/
          none / expr（其他表达式）/ missing（没给）
    """
    wrapped = False
    while True:
        m = re.match(r'^(_|__|___|_p)\s*\(', mask)
        if not m:
            break
        close = _match_paren(mask, m.end() - 1)
        if close < 0 or mask[close + 1:].strip():
            break
        raw, mask = raw[m.end():close], mask[m.end():close]
        wrapped = True
    mask = mask.strip()
    raw = raw.strip()
    if not mask:
        return 'missing', '', wrapped
    if mask == 'None':
        return 'none', '', wrapped
    if mask[0] in _QUOTES:
        lit = _read_literal(raw, 0)
        if lit is not None and not mask[lit[1]:].strip():
            return 'literal', _UNESCAPE_QUOTE_RE.sub(r'\1', lit[0]), wrapped
        return 'expr', '', wrapped
    if _IDENT_PATH_RE.match(mask):
        return 'ident', mask, wrapped
    return 'expr', '', wrapped


def _find_calls(mask: str) -> list:
    """掩码里所有 Character 调用 → [(是否 DynamicCharacter, ( 位置, ) 位置)]

    列表/字典字面量里的调用（[(var, Character(...))] 之类）不算角色定义：
    变量名取不到，身份键无从对齐。
    """
    out = []
    for m in _CALL_RE.finditer(mask):
        if _in_literal_container(mask, m.start()):
            continue
        close = _match_paren(mask, m.end() - 1)
        if close < 0:
            continue
        out.append((bool(m.group(1)), m.end() - 1, close))
    return out


def _in_literal_container(mask: str, idx: int) -> bool:
    depth = 0
    for ch in mask[:idx]:
        if ch in '[{':
            depth += 1
        elif ch in ']}':
            depth = max(0, depth - 1)
    return depth > 0


def _parse_call(raw: str, mask: str, open_idx: int, close: int, dyn_call: bool):
    """一处调用 → CharDef（未解析）；参数形态不对返回 None"""
    args = _split_args(raw[open_idx + 1:close], mask[open_idx + 1:close])
    positional = []
    kwargs = {}
    for r, m in args:
        km = re.match(r'^(\w+)\s*=(?!=)', m)
        if km:
            kwargs[km.group(1)] = (r[km.end():].strip(), m[km.end():].strip())
        else:
            positional.append((r, m))
    d = CharDef(variable='', lhs='')
    d.dyn_call = dyn_call
    if 'name' in kwargs:
        name_raw, name_mask = kwargs['name']
    elif positional:
        name_raw, name_mask = positional[0]
    else:
        name_raw, name_mask = '', ''
    d.name_kind, d.name_value, d.wrapped = _classify_name_arg(name_raw, name_mask)
    if 'dynamic' in kwargs:
        d.dynamic_explicit = kwargs['dynamic'][1] != 'False'
    if 'kind' in kwargs:
        d.kind_given = True
        d.kind_text = kwargs['kind'][1]
        if _IDENT_PATH_RE.match(d.kind_text):
            d.kind_ref = _strip_namespace(d.kind_text)
    return d


def _strip_namespace(name: str) -> str:
    for prefix in _NAMESPACE_PREFIXES:
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def _is_namespace_lhs(lhs: str) -> bool:
    return any(lhs.startswith(p) for p in _NAMESPACE_PREFIXES)


def _is_name_candidate(value: str) -> bool:
    return (bool(value.strip()) and bool(_HAS_ALNUM_RE.search(value))
            and '[' not in value and '{' not in value)


def _process_statement(raw: str, mask: str, level: str, priority: int,
                       table: AssignmentTable, defs: list, meta: dict,
                       globals_set: Optional[set]):
    kw = None
    m = re.match(r'^\$\s*', mask)
    if m:
        kw, level = '$', 'runtime'
    else:
        m = re.match(r'^(default|define)\s+', mask)
        if m:
            kw, level = m.group(1), 'init'
    if m:
        raw, mask = raw[m.end():], mask[m.end():]
    mask = mask.strip()
    raw = raw.strip()
    if not mask:
        return
    if level == 'local' and globals_set is not None:
        gm = _GLOBAL_RE.match(mask)
        if gm:
            globals_set.update(
                p.strip() for p in gm.group(1).split(',') if p.strip())
            return
    am = _ASSIGN_RE.match(mask)
    if not am:
        return
    lhs = am.group(1)
    has_ns = _is_namespace_lhs(lhs)
    if '.' in lhs and not has_ns:
        return   # 属性赋值（self.char = ...）：不是 store 变量
    identity = _strip_namespace(lhs) if has_ns else lhs
    if level == 'local' and kw is None and (
            globals_set is None or identity not in globals_set):
        return   # 函数/类体内的局部变量
    rhs_raw, rhs_mask = raw[am.end():], mask[am.end():]
    # 字面量赋值 → 变量取值表
    if rhs_mask.lstrip()[:1] in _QUOTES and rhs_mask.lstrip():
        offset = len(rhs_raw) - len(rhs_raw.lstrip())
        lit = _read_literal(rhs_raw, offset)
        if lit is not None and not rhs_mask[offset + lit[1]:].strip():
            table.add(identity, _UNESCAPE_QUOTE_RE.sub(r'\1', lit[0]),
                      level, priority)
    # 角色定义：语句里恰好一处 Character 调用
    calls = _find_calls(mask)
    if len(calls) != 1:
        return
    dyn_call, open_idx, close = calls[0]
    d = _parse_call(raw, mask, open_idx, close, dyn_call)
    if d is None:
        return
    d.variable = identity
    d.lhs = lhs
    d.lineno = meta['lineno']
    d.file = meta['file']
    d.in_character_store = lhs.startswith('character.')
    defs.append(d)


def extract_definitions(content: str, file_path: str = '',
                        file_index: int = 0) -> tuple:
    """一份源码 → (未解析的 CharDef 列表, 本文件的赋值表)"""
    mask = mask_content(content)
    table = AssignmentTable()
    defs: list = []
    stack: list = []   # [缩进, 类型, init 优先级, global 声明集合]
    for st in iter_statements(content, mask):
        while stack and st.indent <= stack[-1][0]:
            stack.pop()
        level = 'init'
        if any(b[1] == 'local' for b in stack):
            level = 'local'
        elif any(b[1] == 'runtime' for b in stack):
            level = 'runtime'
        priority = 0
        for b in reversed(stack):
            if b[1] == 'init' and b[2] is not None:
                priority = b[2]
                break
        m = st.mask.strip()
        raw = st.text.strip()
        off = len(st.text) - len(st.text.lstrip())
        colon = _first_top_colon(m)
        header = _header_kind(m[:colon].strip(), level) if colon >= 0 else None
        if header:
            kind, prio = header
            rest = m[colon + 1:].strip()
            if rest:
                # 单行块：冒号后的代码按新块级别处理，不入栈
                r_off = st.mask.index(rest, colon + 1)
                inner_level = 'local' if kind == 'local' else (
                    'runtime' if kind == 'runtime' else level)
                _process_statement(
                    st.text[off + r_off:], rest, inner_level,
                    prio if prio is not None else priority,
                    table, defs, {'lineno': st.lineno, 'file': file_path},
                    set() if kind == 'local' else None)
            else:
                stack.append([st.indent, kind, prio,
                              set() if kind == 'local' else None])
            continue
        top = stack[-1] if stack else None
        _process_statement(
            raw, m, level, priority, table, defs,
            {'lineno': st.lineno, 'file': file_path},
            top[3] if top and top[1] == 'local' else None)
    return defs, table


# ---------------------------------------------------------------- 解析

def _own_dynamic(d: CharDef, by_var: dict) -> bool:
    """自身显式 / DynamicCharacter / kind 链传播后的 dynamic"""
    if d.dyn_call:
        return True
    if d.dynamic_explicit is not None:
        return d.dynamic_explicit
    seen = {d.variable}
    cur = d
    while cur.kind_given:
        if not cur.kind_ref:
            break
        kd = by_var.get(cur.kind_ref)
        if kd is None:
            break
        if kd.variable in seen:
            return False   # kind 成环：没有来源，视为静态
        seen.add(kd.variable)
        if kd.dyn_call:
            return True
        if kd.dynamic_explicit is not None:
            return kd.dynamic_explicit
        cur = kd
    # kind 给了但解析不到角色定义：内置 kind（nvl 等）静态，
    # 其余（命名空间、自定义 kind）保守按动态，导出侧宁可不写覆盖
    return cur.kind_given and _strip_namespace(cur.kind_text) not in BUILTIN_KINDS


def _own_name(d: CharDef, table: AssignmentTable, dynamic: bool):
    """自身名字参数 → (名字, 别名)；没给名字返回 None（等 kind 继承）"""
    kind = d.name_kind
    if kind == 'missing':
        return None
    if kind in ('none', 'expr'):
        return '', []
    if kind == 'literal':
        value = d.name_value
        if '[' in value:
            return value, []          # 名字模板，运行时插值
        if not dynamic:
            return (value if value.strip() else ''), []
        expr = value.strip()
        if len(expr) >= 2 and expr[0] in _QUOTES and expr[-1] == expr[0]:
            lit = _read_literal(expr, 0)
            if lit is not None and lit[1] == len(expr):
                inner = _UNESCAPE_QUOTE_RE.sub(r'\1', lit[0])
                return (inner if inner.strip() else ''), []
        if _IDENT_PATH_RE.match(expr):
            hit = table.resolve_dynamic(_strip_namespace(expr))
            return (hit[0], list(hit[1])) if hit else ('', [])
        return '', []
    # ident：非字面量的名字参数
    key = _strip_namespace(d.name_value)
    if dynamic:
        hit = table.resolve_dynamic(key)
        return (hit[0], list(hit[1])) if hit else ('', [])
    value = table.resolve_static(key)
    if value is None:
        return '', []
    if not value.strip():
        return '', []
    return value, []   # 含 [ 的值原样保留，由调用方按占位符处理


def resolve_definitions(defs: list, table: AssignmentTable):
    """就地把 CharDef 的 name / aliases / dynamic 解析出来（含 kind 继承）"""
    by_var: dict = {}
    for d in defs:
        if d.in_character_store or d.variable not in by_var:
            by_var[d.variable] = d
    state = {}
    for d in defs:
        dynamic = _own_dynamic(d, by_var)
        own = _own_name(d, table, dynamic)
        state[id(d)] = (dynamic, own)
    # kind 链：名字只在自身没给时继承；dynamic 已在 _own_dynamic 里沿链传播
    for _ in range(len(defs) + 2):
        changed = False
        for d in defs:
            dynamic, own = state[id(d)]
            if own is None:
                kd = by_var.get(d.kind_ref) if d.kind_ref else None
                if kd is not None and kd is not d:
                    kd_dynamic, kd_own = state[id(kd)]
                    if kd_own is not None:
                        own = kd_own
                        state[id(d)] = (dynamic, own)
                        changed = True
            if d.name != (own[0] if own else '') or d.dynamic != dynamic:
                changed = True
            d.dynamic = dynamic
            d.name = own[0] if own else ''
            d.aliases = list(own[1]) if own else []
            d.pending_name = own is None
        if not changed:
            break
    for d in defs:
        dynamic, own = state[id(d)]
        d.dynamic = dynamic
        d.name = own[0] if own else ''
        d.aliases = list(own[1]) if own else []
        d.pending_name = own is None


def scan_directory(root: Path, skip_dirs=('tl',)) -> list:
    """扫游戏目录（.rpy + _ren.py，排序、跳过 tl 与测试文件），返回解析后的定义"""
    root = Path(root)
    if not root.is_dir():
        return []
    files = sorted(
        {p for p in root.rglob('*.rpy')} | {p for p in root.rglob('*_ren.py')},
        key=lambda p: p.relative_to(root).as_posix())
    all_defs: list = []
    table = AssignmentTable()
    for idx, path in enumerate(files):
        rel = path.relative_to(root)
        if any(part in skip_dirs for part in rel.parts):
            continue
        norm = rel.as_posix().lower()
        if 'unit_test' in norm or 'integration_test' in norm:
            continue
        try:
            content = path.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        defs, file_table = extract_definitions(content, str(path), idx)
        all_defs.extend(defs)
        table.merge(file_table)
    resolve_definitions(all_defs, table)
    return all_defs
