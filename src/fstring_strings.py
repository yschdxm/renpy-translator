# -*- coding: utf-8 -*-
"""f-string 动态文本翻译：AST 模板化扫描 + 导出时改写

问题：Ren'Py 翻译查找（strings 表渲染时查整串、_() 查参数值）都是精确
匹配，f-string 的值在到达翻译系统之前就已拼接完成，永远查不中。

解法：模板与插值分离，单一急切形态（两个历史教训：形态 A 惰性
_("[expr!t]") 在"赋值后流转"场景把括号原样漏出；`_()` 在 Ren'Py 是
**恒等函数**（minstore.py: `def _(s): return s`，翻译留给显示层），
数据层要拿译文必须用 `__()`（= translate_string，minstore.py:54）：

    f"...{expr}..." → __("...{0}...").format(__(expr))

__() 在构造时刻查静态模板（zz 表 old 条目）得中文模板，.format 拼值；
实参包 __() 让值在数据层现译（__() 与 strings 表共用存储；非字符串值
引擎内 str() 后查不中即原样）。构造产物是全中文串，显示层二次查表
必然查不中（old 全是英文），无双重翻译风险。

define/default 行的 f-string 跳过（init 期求值时语言设置可能未就位，
__() 会把英文烤进默认值）——init python 块里几乎全是 def 定义，
函数体运行时才执行，不在此列。

扫描期用 AST 预生成模板写进 Candidate.text（zz 表 old 条目的文本）；
导出时从 raw 现派生模板/参数做改写，并与 DB 模板一致性校验
（不一致=源码/扫描口径变了，跳过+告警）。全部改写只在导出副本发生。

仅处理单行、纯 f 前缀的字面量，所在调用可跨行。无 Python 插值的
明确显示文本只提供精确表键，不参与模板改写。
"""
import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

from character_defs import _match_paren, iter_statements
from embedded_strings import (Candidate, _EXCLUDE_DIRS, _PY_BLOCK_START_RE,
                              _PY_STRING_RE, _is_noise, _path_like)
from markup_check import add_tflag


# ---------------------------------------------------------------- 解析

@dataclass
class Fmt:
    """一个 f-string 的模板化解析结果"""
    form: str            # 恒 'B'（单一急切形态；保留字段供 hint 兼容）
    template: str        # 翻译模板（{i}/{i!r}/{i:spec}，字面花括号双写）
    args: list = field(default_factory=list)   # 插值表达式源码（按序）


def parse_fstring(raw: str, in_def: bool = False):
    """解析单行 f-string 字面量（含 f 前缀），返回 Fmt 或 None（跳过）

    raw: 'f"..."' 形式的源码文本（单/双引号均可）。
    跳过：ast 解析失败、无插值。
    in_def: 保留参数（兼容旧调用），急切形态与作用域无关。
    """
    try:
        tree = ast.parse(raw, mode='eval')
    except (SyntaxError, ValueError):
        return None
    if not isinstance(tree.body, ast.JoinedStr):
        return None

    parts = []   # ('lit', text) | ('fmt', idx)
    args = []    # (expr_src, conv, spec)
    for node in tree.body.values:
        if isinstance(node, ast.Constant):
            parts.append(('lit', str(node.value)))
        elif isinstance(node, ast.FormattedValue):
            expr = ast.get_source_segment(raw, node.value)
            if expr is None:
                return None
            conv = ''
            if node.conversion in (114, 115, 97):   # !r !s !a
                conv = chr(node.conversion)
            spec = ''
            if node.format_spec is not None:
                spec_text = ast.get_source_segment(raw, node.format_spec)
                if spec_text is None:
                    return None
                # format_spec 节点的源码段可能带上前导冒号（实现相关）
                spec = (spec_text[1:] if spec_text.startswith(':')
                        else spec_text)
                # 嵌套替换字段（{x:{w}}）：format 支持 {0:{1}}，
                # 但作为参数表达式重排太绕，v1 保守跳过
                if any(isinstance(n, ast.FormattedValue)
                       for n in ast.walk(node.format_spec)):
                    return None
            args.append((expr, conv, spec))
            parts.append(('fmt', len(args) - 1))
    if not args:
        return None   # 无插值：静态 f-string，不是本管线对象

    template = ''
    for p in parts:
        if p[0] == 'lit':
            # f-string 的 {{ 与 .format 的转义一致——ast 已单反，重新双写
            # 字面片段里的 Ren'Py 插值 [x] 补 !t：f-string 急切求值后，
            # 拼好的值里的 [x] 仍会在显示层替换——值通道靠 !t 过表
            # （f"[energy_label]: {...}" 字面片段的 [energy_label] 不加 !t
            # 时 energy_label 的值"Energy"原样插入=英文）
            template += add_tflag(
                p[1].replace('{', '{{').replace('}', '}}'))
        else:
            _expr, conv, spec = args[p[1]]
            template += ('{' + str(p[1])
                         + (('!' + conv) if conv else '')
                         + ((':' + spec) if spec else '') + '}')
    return Fmt(form='B', template=template, args=[a[0] for a in args])


# ---------------------------------------------------------------- 扫描

_DISPLAY_ARGS = {
    'renpy.notify': (0, 'message'), 'renpy.display_notify': (0, 'message'),
    'notify': (0, 'message'), 'Notify': (0, 'message'),
    'renpy.input': (0, 'prompt'), 'renpy.say': (1, 'what'),
    'renpy.confirm': (0, 'message'), 'Confirm': (0, 'prompt'),
    'Text': (0, 'text'), 'ui.text': (0, 'text'),
    'ui.label': (0, 'label'), 'ui.textbutton': (0, 'label'),
}
_CONTROL_NAME = re.compile(
    r'(?:^|_)(?:action|file|filename|font|id|image|jump|key|layer|mode|path|screen|style|tag|target)s?(?:_|$)',
    re.I)
_F_PREFIX = re.compile(r'''(?<![\w.])[fF]["']''')
_PROPS = {'text', 'textbutton', 'label', 'tooltip'}
_SCREEN_PART = re.compile(
    r'[\[({]|(?<!\S)(textbutton|text|label|tooltip|add|action|alternate|hovered|unhovered)\s+')
_ATOM = re.compile(r'''[fF](?:" *"|' *')|(?:[\w.]+\s*)?[\[(]''')


def _screen_parts(mask):
    """只截取顶层属性的单个表达式，避免把调用参数或其余控件属性当正文。"""
    if re.match(r'\s*(?:if|elif|showif|for|use)\b', mask):
        return
    end = 0
    for match in _SCREEN_PART.finditer(mask):
        if match.start() < end:
            continue
        prop = match[1]
        if not prop:
            close = _match_paren(mask, match.start())
            if close < 0:
                return
            end = close + 1
            continue
        start = match.end()
        atom = _ATOM.match(mask, start)
        if not atom:
            continue
        end = atom.end()
        if mask[end - 1] in '([':
            close = _match_paren(mask, end - 1)
            if close < 0:
                return
            end = close + 1
        # 后面只允许块尾或下一属性，不能是比较、拼接、方法调用等。
        if re.match(r'\s*(?:$|:)|\s+(?!(?:if|in|is|and|or|not|else)\b)\w+\s', mask[end:]):
            yield start, end, prop


def _call_name(func):
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return func.value.id + '.' + func.attr
    return ''


def _display_values(value, prop):
    """返回 (字面量, 用途)。legacy 仅保留原有动态模板，不据此推断固定表键。"""
    if isinstance(value, ast.JoinedStr):
        if prop in _PROPS or prop == 'legacy':
            yield value, prop
    elif isinstance(value, ast.IfExp) and prop in _PROPS:
        # 两个分支都直接显示，条件中的比较值必须保持原样。
        yield from _display_values(value.body, prop)
        yield from _display_values(value.orelse, prop)
    elif isinstance(value, (ast.List, ast.Tuple)) and prop not in _PROPS:
        for item in value.elts:
            yield from _display_values(item, prop)
    elif isinstance(value, ast.Call):
        if (any(isinstance(arg, ast.Starred) for arg in value.args)
                or any(kw.arg is None for kw in value.keywords)):
            return
        name = _call_name(value.func)
        args = value.args
        if name == 'Function' and args:
            name, args = _call_name(args[0]), args[1:]
        if name in _DISPLAY_ARGS:
            index, key = _DISPLAY_ARGS[name]
            matches = args[index:index + 1] + [kw.value for kw in value.keywords if kw.arg == key]
            if len(matches) == 1 and isinstance(matches[0], ast.JoinedStr):
                yield matches[0], name
        # 兼容旧动态候选。变量名、跳转标识和其他任意实参均不递归。
        if name == 'SetScreenVariable' and len(args) == 2 and isinstance(args[1], ast.JoinedStr):
            yield args[1], 'legacy'
        if name.endswith('.log_event') and args and isinstance(args[0], ast.JoinedStr):
            yield args[0], 'legacy'
        if name in ('If', 'Confirm'):
            for action in args[1:]:
                yield from _display_values(action, 'action')
            for kw in value.keywords:
                if kw.arg in ('yes', 'no', 'true', 'false'):
                    yield from _display_values(kw.value, 'action')


def _source_literals(stmt, start, end, prop):
    """用 AST 限定显示实参，按原文字符列定位（AST 列是 UTF-8 字节偏移）。"""
    source = stmt.text[start:end]
    try:
        body = ast.parse(source).body
    except (SyntaxError, ValueError, RecursionError):
        return
    if len(body) != 1:
        return
    node = body[0]
    if prop == 'python' and isinstance(node, (ast.Assign, ast.AnnAssign, ast.Return)):
        # 保留原单行赋值与返回的动态模板。续行只扩展明确显示调用。
        targets = (node.targets if isinstance(node, ast.Assign) else
                   [node.target] if isinstance(node, ast.AnnAssign) else [])
        if '\n' not in source and all(
                isinstance(t, ast.Name) and not _CONTROL_NAME.search(t.id) for t in targets):
            prop = 'legacy'
    elif not isinstance(node, ast.Expr):
        return

    lines = source.split('\n')
    prefix = stmt.text[:start]
    first = stmt.lineno + prefix.count('\n')
    first_col = len(prefix.rsplit('\n', 1)[-1])
    if first == stmt.lineno:  # 同一物理行用分号分开的后续语句
        first_col += stmt.indent - (len(stmt.text) - len(stmt.text.lstrip(' \t')))
    for literal, use in _display_values(node.value, prop):
        if literal.lineno != literal.end_lineno:
            continue
        line = lines[literal.lineno - 1].encode()
        raw = line[literal.col_offset:literal.end_col_offset].decode()
        # AST 合并相邻字面量，改写前必须证明是单个纯 f 前缀字面量。
        if not _F_PREFIX.match(raw) or not _PY_STRING_RE.fullmatch(raw[1:]):
            continue
        col = len(line[:literal.col_offset].decode())
        if literal.lineno == 1:
            col += first_col
        yield literal, use, raw, first + literal.lineno - 1, col


def _fixed_visible(text):
    plain = re.sub(r'\{[^{}]*\}', '', text).strip()
    if ('_' in plain and plain.isidentifier()) or re.fullmatch(r'F\d{1,2}', plain):
        return False
    if len(plain) == 1:
        return not plain.isascii() and plain.isalpha()
    return not _is_noise(plain, 'screen')


def _simple_value(expr):
    """新增显示位置只接受变量、属性和简单下标，不执行或猜测函数结果。"""
    while isinstance(expr, (ast.Attribute, ast.Subscript)):
        if isinstance(expr, ast.Subscript) and not isinstance(expr.slice, (ast.Name, ast.Constant)):
            return False
        expr = expr.value
    return isinstance(expr, ast.Name)


def _dynamic_template(raw, fields, use, multiline):
    for field in fields:
        if field.format_spec is not None or field.conversion != -1:
            return None
        # 旧的单行屏幕属性和赋值/返回允许直接调用（如拼接多项显示值）。
        if not _simple_value(field.value) and (
                multiline or use in _DISPLAY_ARGS or not isinstance(field.value, ast.Call)):
            return None
    fmt = parse_fstring(raw)
    # 插值若属于文本标签的参数，翻译它会改变颜色、图片名等控制值。
    if fmt is None or re.search(r'\{\{[^{}]*\{\d+\}', fmt.template):
        return None
    # 先排除路径，不能因多参数、标签或方括号绕过。
    plain = re.sub(r'\{\{.*?\}\}', '', fmt.template)
    static = re.sub(r'\{\d+\}', '', plain).strip()
    if _path_like(static) or re.fullmatch(r'\S*(?:/\{\d+\}|\{\d+\}/)\S*', plain):
        return None
    # 纯插值和标点跳过。保留标签、方括号和多参数值翻译通道。
    if (sum(c.isalpha() for c in static) < 2 and '[' not in static
            and '{{' not in fmt.template and len(fields) < 2):
        return None
    return fmt.template


def find_fstring_candidates(game_dir: str, progress=None) -> list:
    """扫描动态模板和明确显示的固定 f-string 候选。

    常规扫描器（_PY_STRING_RE 前缀跳过）刻意不含前缀字面量——
    本 pass 独立处理。.rpy 与 *_ren.py（纯 Python 模块，LR2 的数据
    定义层）都扫：_ren.py 里全是 python 上下文。返回按文件、行、
    列排序的 Candidate。
    """
    game_path = Path(game_dir)
    roots = [p for p in (game_path / 'game', game_path) if p.exists()]
    base = game_path / 'game' if (game_path / 'game').exists() else game_path

    candidates = []
    from services.transfer_progress import tracked
    paths = dict.fromkeys(p for root in roots for pattern in ('*.rpy', '*.rpym', '*_ren.py')
                          for p in sorted(root.rglob(pattern))
                          if not _EXCLUDE_DIRS.intersection(p.relative_to(game_path).parts[:-1]))
    for src_file in tracked(paths, progress, '正在扫描内嵌插值文本'):
        try:
            content = src_file.read_text(encoding='utf-8')
        except (OSError, UnicodeDecodeError):
            continue
        try:
            rel = src_file.relative_to(base).as_posix()
        except ValueError:
            rel = src_file.relative_to(game_path).as_posix()
        _scan_fstring_file(str(src_file), rel, content, candidates,
                           in_python_always=src_file.name.endswith('_ren.py'))

    candidates.sort(key=lambda c: (c.rel_file, c.line, c.col_start))
    return candidates


def _scan_fstring_file(file_path: str, rel_file: str, content: str,
                       out: list, in_python_always: bool = False):
    if not _F_PREFIX.search(content):
        return
    bom = content.startswith('\ufeff')
    py_indent = screen_indent = init_indent = def_indent = None
    for stmt in iter_statements(content.removeprefix('\ufeff')):
        head = stmt.mask.strip()
        indent = stmt.indent
        if py_indent is not None and indent <= py_indent:
            py_indent = None
        if screen_indent is not None and indent <= screen_indent:
            screen_indent = None
        if init_indent is not None and indent <= init_indent:
            init_indent = None
        if def_indent is not None and indent <= def_indent:
            def_indent = None
        if re.match(r'^init\b', head):
            init_indent = indent
        if _PY_BLOCK_START_RE.match(head):
            py_indent = indent
            continue
        if re.match(r'^screen\s+\w+', head):
            screen_indent = indent
            continue
        if re.match(r'^def\s+\w+', head):
            def_indent = indent
            continue
        if (not _F_PREFIX.search(head)
                or re.match(r'^(?:define|default|init)\b', head)):
            continue

        in_init = init_indent is not None and def_indent is None
        in_python = in_python_always or py_indent is not None or head.startswith('$')
        if in_python:
            start = len(stmt.text) - len(stmt.text.lstrip(' \t$'))
            parts = [(start, len(stmt.text), 'python')]
        elif screen_indent is not None:
            parts = _screen_parts(stmt.mask)
        elif image := re.match(r'\s*image\s+[\w ]+\s*=\s*(?=Text\s*\()', stmt.mask):
            parts = [(image.end(), len(stmt.text), 'image')]
        else:
            continue

        for start, end, prop in parts:
            for literal, use, raw, line, col in _source_literals(stmt, start, end, prop):
                if line == 1 and bom:
                    col += 1
                location = dict(file=file_path, rel_file=rel_file, line=line,
                                col_start=col, col_end=col + len(raw), raw=raw)
                if any(re.search(r'[\x00-\x08\x0b-\x1f\ud800-\udfff]', v.value)
                       for v in literal.values if isinstance(v, ast.Constant)):
                    continue
                fields = [v for v in literal.values if isinstance(v, ast.FormattedValue)]
                if not fields:
                    if use == 'legacy' or in_init:
                        continue
                    text = ''.join(v.value for v in literal.values)
                    if _fixed_visible(text):
                        out.append(Candidate(
                            **location, text=text, kind='python' if in_python else 'screen',
                            hint='固定显示·' + use, confidence='high', table_only=True))
                    continue

                if prop == 'image' or (in_init and use != 'legacy'):
                    continue
                if use == 'legacy' and in_python and '\n' in stmt.text:
                    continue
                template = _dynamic_template(raw, fields, use, '\n' in stmt.text)
                if template is not None:
                    out.append(Candidate(
                        **location, text=template, kind='fstring',
                        hint='f-string模板', confidence='low'))

# ---------------------------------------------------------------- 导出改写

def build_replacement(fmt: Fmt, quote: str) -> str:
    """模板 → 替换源码文本：__("模板").format(rt_translate(arg1), ...)

    __() = translate_string（立即翻译；_() 是恒等函数——显示层查的是
    拼好的整串，模板/实参都必须在这里于数据层现译，否则全英文）。
    实参用 rt_translate（导出注入的存储助手，非字符串原样返回）——
    __() 直调 translate_string，内部 re.sub 收到 float/int 即 TypeError
    （显示层替换式会先 str()，直调不防护）。
    命名不能以下划线开头：屏幕代码里 `_name` 会被 Ren'Py 改编成
    屏幕局部名而 NameError。"""
    esc = (fmt.template
           .replace('\\', '\\\\')
           .replace('\n', '\\n')
           .replace(quote, '\\' + quote))
    lit = quote + esc + quote
    args = ', '.join('rt_translate(' + a + ')' for a in fmt.args)
    return '__(' + lit + ').format(' + args + ')'


def transform_fstring_literals(rows: list, source_root: str) -> tuple:
    """导出副本上把 f-string 候选改写为模板翻译形态

    定位纪律与 relocate_wrap_candidates 一致：记录位置校验 raw →
    漂移则限同文件当前仍具显示用途的唯一候选（返回 moved 供调用方回写坐标）→
    按文件分组倒序替换。替换内容从 raw 现派生并与 DB 模板（row['text']）
    一致性校验——不一致说明源码/扫描口径已变，跳过+告警。

    返回 (done, moved_ids, lost_ids)：lost 含定位失败与派生失败。
    """
    source_root = Path(source_root)
    done = 0
    moved_ids = []
    lost_ids = []
    file_cache: dict = {}
    valid = {}

    def _lines(rel):
        if rel not in file_cache:
            try:
                content = (source_root / rel).read_text(encoding='utf-8')
                file_cache[rel] = content.split('\n')
                # 更新后同一个字面量可能已变成跳转名或资源路径。即使原坐标
                # 精确命中，也必须重新核对当前语句的显示用途。
                fresh = []
                _scan_fstring_file(str(source_root / rel), rel, content, fresh,
                                   in_python_always=rel.endswith('_ren.py'))
                valid[rel] = {}
                for c in fresh:
                    if c.kind == 'fstring':
                        valid[rel].setdefault(c.raw, []).append((c.line, c.col_start))
            except (OSError, UnicodeError):
                file_cache[rel] = None
        return file_cache[rel]

    # 先按文件分组并逐行定位（raw 校验 → 同文件重定位）
    located = []   # (row, rel, ln, col, fmt)
    for r in rows:
        lines = _lines(r['rel_file'])
        if lines is None:
            lost_ids.append(r['id'])
            continue
        hits = valid[r['rel_file']].get(r['raw'], [])
        pos = (r['line'], r['col_start'])
        if pos not in hits and len(hits) != 1:
            lost_ids.append(r['id'])
            continue
        ln, col = pos if pos in hits else hits[0]

        # 从 raw 现派生，与 DB 模板一致性校验
        fmt = parse_fstring(r['raw'])
        if fmt is None or fmt.template != r['text']:
            lost_ids.append(r['id'])
            continue
        located.append((r, ln, col, fmt))
        if (ln, col) != (r['line'], r['col_start']):
            moved_ids.append((r['id'], ln, col))

    # 按文件分组倒序替换
    by_file: dict = {}
    for item in located:
        by_file.setdefault(item[0]['rel_file'], []).append(item)
    for rel, items in by_file.items():
        lines = _lines(rel)
        changed = False
        for r, ln, col, fmt in sorted(items, key=lambda x: (x[1], x[2]),
                                      reverse=True):
            idx = ln - 1
            line = lines[idx]
            if line[col:col + len(r['raw'])] != r['raw']:
                lost_ids.append(r['id'])
                continue
            quote = r['raw'][-1]
            repl = build_replacement(fmt, quote)
            lines[idx] = line[:col] + repl + line[col + len(r['raw']):]
            done += 1
            changed = True
        if changed:
            (source_root / rel).write_text('\n'.join(lines), encoding='utf-8')

    return done, moved_ids, lost_ids
