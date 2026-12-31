"""静态回溯 label/screen 传参。只解析结构，不导入或执行游戏代码。"""
import ast
import inspect
import re
from collections import defaultdict, deque
from dataclasses import dataclass

from embedded_strings import Candidate, _is_noise, _PY_STRING_RE, _without_comment


_HEADER = re.compile(r'^(label|screen)\s+(\w+)\s*(\(|:)')
_CALL = re.compile(r'^\s*(call\s+screen|show\s+screen|use|call)\s+(\w+)\s*(\()')
_ACTION = re.compile(r'(?<![\w.])(Show|ShowTransient|ShowMenu|Call)\s*(\()')
_PROP = re.compile(r'^(?:textbutton|text|label|tooltip)\s+')
_ASSIGN = re.compile(r'^(?:\$\s*|default\s+)?(\w+(?:\s*,\s*\w+)*)\s*=(?!=)\s*(.*)')
_LOOKUP = re.compile(r'renpy\.translate_string\(\s*(\w+)\s*\)')
_PARTITION = re.compile(r'(\w+)\.r?partition\(\s*(?:' + _PY_STRING_RE.pattern + r')\s*\)')
_TOKEN = re.compile(_PY_STRING_RE.pattern + r"""|[()"']""")
_Param = inspect.Parameter
_Key = tuple[str, str]
_Slot = tuple[_Key, str]


def parenthesized(lines: list[str], index: int, col: int) -> str:
    """返回含括号的连续表达式，忽略字面量中的括号。损坏或过长时放弃。"""
    parts = []
    depth = 0
    for i in range(index, min(index + 80, len(lines))):
        line = _without_comment(lines[i][col if i == index else 0:])
        for match in _TOKEN.finditer(line):
            token = match[0]
            if token == '(':
                depth += 1
            elif token == ')':
                depth -= 1
                if not depth:
                    parts.append(line[:match.end()])
                    return '\n'.join(parts)
            elif len(token) == 1:  # 引号没有在本行闭合
                return ''
        parts.append(line)
    return ''


def _signature(params: str) -> inspect.Signature | None:
    if not params:
        return None
    try:
        args = ast.parse('def f' + params + ':\n pass').body[0].args
        # 不求值默认表达式。变长参数内部的索引和解包不在可证明的绑定范围内。
        parameters = []
        pos = args.posonlyargs + args.args
        for i, arg in enumerate(pos):
            kind = _Param.POSITIONAL_ONLY if i < len(args.posonlyargs) else _Param.POSITIONAL_OR_KEYWORD
            default = _Param.empty if i < len(pos) - len(args.defaults) else None
            parameters.append(_Param(arg.arg, kind, default=default))
        for arg, value in zip(args.kwonlyargs, args.kw_defaults):
            parameters.append(_Param(arg.arg, _Param.KEYWORD_ONLY,
                                     default=None if value is not None else _Param.empty))
        return inspect.Signature(parameters)
    except (SyntaxError, ValueError, RecursionError):
        return None


def _shown(expr: str) -> str | None:
    # 不沿属性、下标、比较、函数调用或拼接追踪。
    literal = _PY_STRING_RE.match(expr)
    match = literal or _LOOKUP.match(expr) or re.match(r'(\w+)', expr)
    if not match:
        return None
    tail = expr[match.end():]
    if not re.match(r'(?:\s*:?$|\s+(?!(?:if|in|and|or|is|not)\b)[a-zA-Z_]\w*\s)', tail):
        return None
    if literal:
        interp = re.fullmatch(r'\[(\w+)(?:![itq]+)?\]', literal[0][1:-1])
        return interp[1] if interp else None
    return match[1]


@dataclass
class _Call:
    owner: _Key
    target: _Key
    node: ast.Call
    file: str
    rel: str
    line: int
    column: int
    source: str

    def literal(self, arg: ast.Constant, name: str) -> Candidate | None:
        text = arg.value
        if not isinstance(text, str) or arg.lineno != arg.end_lineno:
            return None
        if _is_noise(text, 'screen') or re.search(r'[\x00-\x09\x0b-\x1f\ud800-\udfff]', text):
            return None
        # AST 位置为 UTF-8 字节偏移，候选位置为字符下标。
        line = self.source.split('\n')[arg.lineno - 1].encode()
        raw = line[arg.col_offset:arg.end_col_offset].decode()
        if not _PY_STRING_RE.fullmatch(raw):
            return None
        start = len(line[:arg.col_offset].decode())
        if arg.lineno == 1:
            start += self.column - 1  # 解析时补的函数名 f
        hint = f'{self.target[1]} · 显示参数 {name}'
        return Candidate(self.file, self.rel, self.line + arg.lineno, start,
                         start + len(raw), raw, text,
                         'screen' if self.target[0] == 'screen' else 'python',
                         hint, 'high', table_only=True)


class DisplayFlow:
    """单次扫描共享的调用索引。每个节点为 (定义作用域, 形参)，不会跨游戏复用。"""

    def __init__(self):
        self.defs: dict[_Key, inspect.Signature | None] = {}
        self.calls: list[_Call] = []
        self.sinks: set[_Slot] = set()
        self.shadowed: set[_Slot] = set()
        self.aliases: dict[_Slot, _Slot] = {}
        self.used: set[_Slot] = set()

    def collect(self, file: str, rel: str, content: str) -> None:
        """按文件登记声明、显示与实参位置，行列从零开始。"""
        lines = content.split('\n')
        owner = None
        triple = ''
        for i, raw in enumerate(lines):
            line = _without_comment(raw.removeprefix('\ufeff') if i == 0 else raw)
            if triple:
                if triple in raw:
                    triple = ''
                continue
            if not line.strip():
                continue
            if '"""' in line or "'''" in line:
                for q in ('"""', "'''"):
                    if line.count(q) % 2:
                        triple = q
                continue
            if not line[0].isspace():
                header = _HEADER.match(line)
                owner = None
                body_indent = None
                if header:
                    owner = (header[1], header[2])
                    params = '()' if header[3] == ':' else parenthesized(lines, i, header.start(3))
                    self.defs[owner] = None if owner in self.defs else _signature(params)
                continue
            if owner is None:
                continue
            indent = len(line) - len(line.lstrip())
            if body_indent is None:
                body_indent = indent
            stmt = line.strip()
            assignment = _ASSIGN.match(stmt)
            if assignment:
                # 查表结果也可能只用于逻辑。必须证明结果（或查表后拆分的列）被显示。
                names = re.split(r'\s*,\s*', assignment[1])
                lookup = _LOOKUP.fullmatch(assignment[2])
                split = _PARTITION.fullmatch(assignment[2]) if len(names) == 3 else None
                for index, name in enumerate(names):
                    slot = (owner, name)
                    if (slot in self.shadowed or slot in self.used or slot in self.sinks
                            or indent != body_indent):
                        self.aliases.pop(slot, None)
                    elif len(names) == 1 and (lookup or assignment[2].isidentifier()):
                        self.aliases[slot] = (owner, lookup[1] if lookup else assignment[2])
                    elif split and index != 1 and (owner, split[1]) in self.aliases:
                        self.aliases[slot] = (owner, split[1])
                    self.shadowed.add(slot)
                    if slot in self.aliases:
                        self.used.add(self.aliases[slot])
            if owner[0] == 'screen':
                if loop := re.match(r'for\s+(.+?)\s+in\b', stmt):
                    for var in re.findall(r'\w+', loop[1]):
                        self.shadowed.add((owner, var))
                        self.aliases.pop((owner, var), None)
                if prop := _PROP.match(stmt):
                    expr = stmt[prop.end():]
                    if var := _shown(expr):
                        self.sinks.add((owner, var))
                if 'Show' in line or 'Call' in line:
                    masked = _PY_STRING_RE.sub(lambda m: ' ' * len(m[0]), line)
                    for action in _ACTION.finditer(masked):
                        self._record(owner, file, rel, lines, i, action.start(2),
                                     'label' if action[1] == 'Call' else 'screen')
            if call := _CALL.match(line):
                self._record(owner, file, rel, lines, i, call.start(3),
                             'label' if call[1] == 'call' else 'screen', call[2])

    def _record(self, owner, file, rel, lines, i, col, kind, name=None):
        source = 'f' + parenthesized(lines, i, col)
        if source == 'f':
            return
        try:
            call = ast.parse(source, mode='eval').body
        except (SyntaxError, ValueError, RecursionError):
            return
        if name is None:
            if not call.args or not isinstance(call.args[0], ast.Constant):
                return
            name = call.args.pop(0).value
            if not isinstance(name, str):
                return
        if any(isinstance(arg, ast.Starred) for arg in call.args):
            return
        if any(not kw.arg for kw in call.keywords) or len({kw.arg for kw in call.keywords}) != len(call.keywords):
            return
        self.used.update((owner, arg.id) for arg in ast.walk(call) if isinstance(arg, ast.Name))
        self.calls.append(_Call(owner, (kind, name), call, file, rel, i, col, source))

    def candidates(self) -> list[Candidate]:
        """从显示端反向搜索可证明的参数传递，每个节点至多访问一次。"""
        edges = defaultdict(set)
        values = defaultdict(list)
        for call in self.calls:
            signature = self.defs.get(call.target)
            if signature is None or self.defs.get(call.owner) is None:
                continue
            try:
                bound = signature.bind(*call.node.args, **{k.arg: k.value for k in call.node.keywords})
            except TypeError:
                continue
            for name, value in bound.arguments.items():
                slot = (call.target, name)
                if isinstance(value, ast.Name):
                    edges[slot].add((call.owner, value.id))
                elif isinstance(value, ast.Constant):
                    values[slot].append((call, value))
        found = []
        queue = deque(self.sinks)
        seen = set()
        while queue:
            slot = queue.popleft()
            if slot in seen:
                continue
            seen.add(slot)
            if slot in self.shadowed:
                if slot in self.aliases:
                    queue.append(self.aliases[slot])
                continue
            queue.extend(edges[slot])
            for call, value in values[slot]:
                if candidate := call.literal(value, slot[1]):
                    found.append(candidate)
        return found
