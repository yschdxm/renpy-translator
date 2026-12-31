"""仅扫描 .rpy 中有直接显示证据的固定值，不执行游戏代码。"""

import ast
import io
import re
import tokenize
from collections import defaultdict
from dataclasses import dataclass, field
from tokenize import TokenInfo

from embedded_strings import Candidate, _is_noise, _PY_STRING_RE
from markup_check import add_tflag, interpolation_spans


_PROPS = {"text": "界面文本", "textbutton": "按钮", "label": "标题", "tooltip": "提示"}
_ACTIONS = {"action", "hovered", "unhovered", "alternate", "selected_hovered"}
_DISPLAYABLES = {"add", "idle", "hover", "selected_idle", "selected_hover",
                 "insensitive", "background", "foreground"}
_INTERP = re.compile(r"\[(\w+)(?:\[(-?[0-9]{1,9})\])?(?:![itq]+)?\]")
_SHORTCUT = re.compile(r"(?:F\d{1,2}|(?:(?:ctrl|shift|alt|meta|super|cmd)[+-])+\w+)", re.I)
_FILE = re.compile(r"\.(?:pdf|zip|rar|7z|psd|m4a|ini|py|yaml|xml|csv|exe|dll)$", re.I)
_URL = re.compile(r"(?:\w+://|www\.)\S+", re.I)
_SEQUENCE = (ast.Tuple, ast.List)


def _visible(value: str, *, layer: bool) -> bool:
    # 去掉链接、账号、样式和插值后仍须有文案。保留原文作为完整查表键。
    parts = []
    last = 0
    for start, end in interpolation_spans(value):
        parts.append(value[last:start])
        last = end
    parts.append(value[last:])
    plain = re.sub(r"\{[^{}]*\}", "", "".join(parts)).strip()
    plain = _URL.sub("", plain).strip()
    plain = re.sub(r"^@[\w.-]+", "", plain).strip()
    if (not plain or _SHORTCUT.fullmatch(plain) or _FILE.search(plain)
            or ("_" in plain and plain.isidentifier())
            or any(ord(c) < 32 and c != "\n" or 0xD800 <= ord(c) <= 0xDFFF for c in value)):
        return False
    if len(plain) == 1:
        return ("\u3400" <= plain <= "\u9fff" or "\uac00" <= plain <= "\ud7a3"
                or layer and last > 0 and plain.isalpha())
    return not _is_noise(plain, "screen")


def _statements(content):
    """按逻辑行分组，续行缩进和字面量内的井号、括号不参与作用域判断。"""
    line = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(content).readline):
            if token.type == tokenize.NEWLINE:
                if line:
                    yield line
                    line = []
            elif token.type not in (tokenize.COMMENT, tokenize.NL, tokenize.INDENT,
                                    tokenize.DEDENT, tokenize.ENDMARKER):
                line.append(token)
    except (tokenize.TokenError, SyntaxError, UnicodeError):
        # 未闭合的括号或三引号后，不把残余内容重新解释成独立的屏幕语句。
        return


def _parse(tokens, literals, *, loop=False):
    """只解析选中的表达式。记录每个独立字面量的原始字符坐标。"""
    positions = {}
    offset = 0
    for t in tokens:
        if t.type == tokenize.STRING:
            if t.start[0] != t.end[0] or re.search(r"""\\(?![\\'"ntuxU])""", t.string):
                return None
            positions[offset] = t
        if t.type == tokenize.FSTRING_START:
            return None
        offset += len(t.string.encode("utf-8")) + 1
    source = " ".join(t.string for t in tokens)
    try:
        if loop:
            node = ast.parse(source + " pass").body[0]
        else:
            node = ast.parse(source, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return None
    for child in ast.walk(node):
        if not isinstance(child, ast.Constant) or not isinstance(child.value, str):
            continue
        t = positions.get(child.col_offset)
        # Python 会折叠隐式拼接，只有 AST 范围恰好等于单个 token 才能定位。
        if (t and _PY_STRING_RE.fullmatch(t.string)
                and child.end_col_offset - child.col_offset == len(t.string.encode("utf-8"))):
            literals[child] = t
    return node


def _top_level(tokens):
    depth = 0
    for i, t in enumerate(tokens):
        if not depth:
            yield i
        if t.string in ("(", "[", "{"):
            depth += 1
        elif t.string in (")", "]", "}"):
            depth -= 1


def _value(tokens, start, literals):
    # Screen Language 的下一个属性以独立名称起头。遇运算符、条件和拼接，
    # 不能只截取开头的固定片段。
    end = len(tokens)
    for i in _top_level(tokens[start:]):
        t = tokens[start + i]
        if i and (t.string == ":" or t.type == tokenize.NAME):
            if t.string in {"if", "else", "is", "not", "in", "and", "or"}:
                return None
            if tokens[start + i - 1].string not in {".", "+"}:
                end = start + i
                break
    return _parse(tokens[start:end], literals)


def _bind(target, value):
    """同时匹配一行的所有列，解构长度不符时整行作废。"""
    if isinstance(target, ast.Name):
        return {target.id: value}
    if (not isinstance(target, _SEQUENCE) or not isinstance(value, _SEQUENCE)
            or len(target.elts) != len(value.elts)
            or any(isinstance(x, ast.Starred) for x in value.elts)):
        return None
    result = {}
    for name, item in zip(target.elts, value.elts):
        part = _bind(name, item)
        if part is None or result.keys() & part.keys():
            return None
        result.update(part)
    return result


def _columns(loop):
    # 即便遍历动态集合，也要遮蔽同名外层变量。
    columns = {n.id: [] for n in ast.walk(loop.target) if isinstance(n, ast.Name)}
    if isinstance(loop.iter, _SEQUENCE):
        for row in loop.iter.elts:
            for name, value in (_bind(loop.target, row) or {}).items():
                columns[name].append(value)
    return columns


def _argument(call, index, name):
    if any(isinstance(a, ast.Starred) for a in call.args) or any(
            kw.arg is None for kw in call.keywords):
        return None
    values = [kw.value for kw in call.keywords if kw.arg == name]
    if index < len(call.args):
        values.append(call.args[index])
    return values[0] if len(values) == 1 else None


@dataclass
class _Screen:
    name: str
    indent: int
    loops: list = field(default_factory=list)
    shown: set = field(default_factory=set)
    assigned: dict = field(default_factory=lambda: defaultdict(list))

    def display(self, node, emit):
        index = None
        if isinstance(node, ast.Name):
            name = node.id
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            sub = node.slice
            negative = isinstance(sub, ast.UnaryOp) and isinstance(sub.op, ast.USub)
            if negative:
                sub = sub.operand
            if not isinstance(sub, ast.Constant) or type(sub.value) is not int:
                return
            name, index = node.value.id, -sub.value if negative else sub.value
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            match = _INTERP.fullmatch(node.value)
            if not match:
                return
            name = match[1]
            if match[2]:
                index = int(match[2])
        else:
            return
        for _, columns in reversed(self.loops):
            if name in columns:
                for value in columns[name]:
                    if index is None:
                        emit(value, f"循环列 {name}")
                    elif (isinstance(value, _SEQUENCE) and -len(value.elts) <= index < len(value.elts)
                          and not any(isinstance(x, ast.Starred) for x in value.elts)):
                        emit(value.elts[index], f"循环列 {name}[{index}]")
                return
        if index is None:
            self.shown.add(name)
            for value in self.assigned.pop(name, []):
                emit(value, f"屏幕变量 {name}")

    def action(self, node, emit):
        if isinstance(node, _SEQUENCE):
            for item in node.elts:
                self.action(item, emit)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            kind = node.func.id
            if kind == "Confirm":
                emit(_argument(node, 0, "prompt"), "确认提示")
            if kind in {"Confirm", "If", "SelectedIf", "SensitiveIf"}:
                for sub in node.args[1:]:
                    self.action(sub, emit)
                for kw in node.keywords:
                    if kw.arg in {"yes", "no", "true", "false"}:
                        self.action(kw.value, emit)
            elif kind == "SetScreenVariable":
                key = _argument(node, 0, "name")
                value = _argument(node, 1, "value")
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    if key.value in self.shown:
                        emit(value, f"屏幕变量 {key.value}")
                    else:
                        self.assigned[key.value].append(value)


def scan_display_literals(file_path: str, rel_file: str, content: str) -> list[Candidate]:
    """从单文件源码提取候选。两条路径仅用于定位，不读写文件。

    行号自 1 起，列为自 0 起的字符偏移。空输入返回空列表，无法解析的
    表达式跳过。仅普通屏幕属性使用导出清扫后的 !t 查表键。
    """
    found = {}
    literals = {}
    screen = None
    python_indent = atl_indent = None

    def emit(node, hint, *, prop=False, layer=False, fragment=False):
        token = literals.get(node)
        if token is None or not _visible(node.value, layer=layer):
            return
        line, col = token.start
        text = add_tflag(node.value) if prop or fragment else node.value
        if screen:
            hint = f"{screen.name}界面·{hint}"
        found[token.start] = Candidate(
            file_path, rel_file, line, col, token.end[1], token.string, text,
            "screen", hint, "high", table_only=not fragment)

    def displayable(expr):
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "Text":
            emit(_argument(expr, 0, "text"), "Text 界面文本", layer=screen is None)

    for tokens in _statements(content):
        first = tokens[0].string
        indent = tokens[0].start[1]
        if screen and indent <= screen.indent:
            screen = None
        if python_indent is not None:
            if indent > python_indent:
                continue
            python_indent = None
        if atl_indent is not None and indent <= atl_indent:
            atl_indent = None

        words = [t.string for t in tokens]
        block = words[-1] == ":"
        if block and (first == "python" or first == "init" and "python" in words):
            python_indent = indent
            continue
        if block and first == "screen" and len(tokens) >= 3 and tokens[1].type == tokenize.NAME:
            screen = _Screen(words[1], indent)
            continue

        if screen:
            while screen.loops and screen.loops[-1][0] >= indent:
                screen.loops.pop()
            if first == "for" and block:
                loop = _parse(tokens, literals, loop=True)
                if isinstance(loop, ast.For):
                    screen.loops.append((indent, _columns(loop)))
                continue
            if first in {"if", "elif", "showif", "default", "$", "use"}:
                continue
            for i in _top_level(tokens):
                key = words[i]
                if i + 1 == len(tokens) or (i and words[i - 1] == "."):
                    continue
                if key in _PROPS and (i == 0 or key == "tooltip"):
                    expr = _value(tokens, i + 1, literals)
                    # 导出清扫只匹配紧跟属性名的字面量，不越过括号或换行。
                    direct = literals.get(expr) is tokens[i + 1] and tokens[i].end[0] == tokens[i + 1].start[0]
                    emit(expr, _PROPS[key], prop=direct)
                    # 首项由普通屏幕扫描处理。只补同一行 + 右侧的结果字面量，
                    # 不进入索引、函数实参或比较。片段沿用原有的包裹路径。
                    part = expr
                    while isinstance(part, ast.BinOp) and isinstance(part.op, ast.Add):
                        tok = literals.get(part.right)
                        if tok and tok.line[:tok.start[1]].rstrip().endswith("+"):
                            emit(part.right, "拼接片段", fragment=True)
                        part = part.left
                    if not isinstance(expr, ast.Constant) or expr in literals:
                        screen.display(expr, emit)
                elif key == "alt":
                    emit(_value(tokens, i + 1, literals), "辅助文本")
                elif key in _ACTIONS:
                    screen.action(_value(tokens, i + 1, literals), emit)
                elif key in _DISPLAYABLES:
                    displayable(_value(tokens, i + 1, literals))
            continue

        if block and first in {"image", "layeredimage", "transform", "show", "scene", "camera"}:
            atl_indent = indent
        if first == "alt":
            emit(_value(tokens, 1, literals), "辅助文本")
        elif first == "image" and "=" in words:
            displayable(_value(tokens, words.index("=") + 1, literals))
        elif first in {"show", "scene"} and len(words) > 2:
            if words[1] == "expression":
                displayable(_value(tokens, 2, literals))
            elif words[1] == "text":
                emit(_value(tokens, 2, literals), "图层文本", prop=True)
        elif atl_indent is not None and first in {"Text", "contains"}:
            displayable(_value(tokens, 1 if first == "contains" else 0, literals))

    return [found[key] for key in sorted(found)]
