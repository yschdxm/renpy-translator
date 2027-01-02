# -*- coding: utf-8 -*-
"""静态提取 *_ren.py 模块中的显示字符串。

明确显示调用保留原始查表键。构造器、展示字段、集合和字符串函数
沿用低置信度候选，交给后续用途筛查。
"""
import ast
import re
from pathlib import Path

from embedded_strings import Candidate, _EXCLUDE_DIRS, _is_noise, _PY_STRING_RE
from markup_check import add_tflag

# 旧规则：构造器前两项（显示名、描述）和显示字段
_DISPLAY_CTORS = {
    'Goal', 'SerumTrait', 'SerumDesign', 'Action', 'Room', 'JobDefinition',
    'Role', 'Duty', 'Outfit', 'Clothing', 'Position', 'SexPosition',
    'Trainable', 'Fetish', 'Opinion', 'Policy', 'Business', 'Division',
    'Location', 'Hub', 'IT_Project', 'Project', 'Serum', 'Stat',
}

_DISPLAY_KWARGS = {
    'name', 'title', 'display_name', 'formal_name', 'description',
    'tooltip', 'the_tooltip', 'menu_tooltip', 'button_text', 'caption',
    'label', 'text', 'hover_text', 'placeholder',
}

# (位置下标, 关键字)。此类调用的其它参数即使名为 name、text 等也不推断。
_DISPLAY_ARGS = {
    'renpy.say': (1, 'what'), 'say': (1, 'what'),
    'renpy.notify': (0, 'message'), 'renpy.display_notify': (0, 'message'),
    'notify': (0, 'message'), 'Notify': (0, 'message'),
    'renpy.input': (0, 'prompt'),
    'renpy.confirm': (0, 'message'), 'Confirm': (0, 'prompt'),
    'renpy.translate_string': (0, 's'), 'renpy.translation.translate_string': (0, 's'),
    'translate_string': (0, 's'),
    'Text': (0, 'text'), 'renpy.text.text.Text': (0, 'text'),
    'ui.text': (0, 'text'), 'ui.textbutton': (0, 'label'), 'ui.label': (0, 'label'),
}
_CONTROL_CALLS = {
    '_', '__', 'Jump', 'Call', 'Return', 'Show', 'ShowMenu', 'ShowTransient', 'Hide',
    'Play', 'Queue', 'Stop', 'Function', 'SetVariable', 'SetScreenVariable',
    'SetField', 'SetDict', 'Image', 'Transform', 'Style', 'Key',
}
_CONTROL_FIELDS = {
    'action', 'audio', 'file', 'filename', 'font', 'id', 'image', 'jump', 'key',
    'label', 'layer', 'mode', 'music', 'path', 'screen', 'sound', 'style', 'tag', 'variable',
}


def _call_name(func: ast.expr) -> str:
    parts = []
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    parts.append(func.id if isinstance(func, ast.Name) else '')
    return '.'.join(reversed(parts))


def _display_arg(node: ast.Call, index: int, keyword: str) -> ast.expr | None:
    """只接受可唯一定位的实参，不推测展开参数的内容。"""
    if any(isinstance(arg, ast.Starred) for arg in node.args) or any(
            kw.arg is None for kw in node.keywords):
        return None
    args = [kw.value for kw in node.keywords if kw.arg == keyword]
    if len(node.args) > index:
        args.append(node.args[index])
    return args[0] if len(args) == 1 else None


def _control_name(name: str) -> bool:
    return any(part.removesuffix('s') in _CONTROL_FIELDS for part in name.lower().split('_'))


def _is_module_noise(value: str, *, table_only: bool, collection: bool) -> bool:
    if re.search(r'[\x00-\x08\x0b-\x1f\ud800-\udfff]', value):
        return True
    plain = re.sub(r'\{[^{}]*\}', '', value).strip()
    if ('_' in plain and plain.isidentifier()) or re.fullmatch(r'F\d{1,2}', plain):
        return True
    if table_only and len(plain) == 1:
        return plain.isascii() or not plain.isalpha()
    return _is_noise(plain, 'screen' if table_only or collection else 'python')


def find_module_string_candidates(game_dir: str, progress=None) -> list:
    """扫描 *_ren.py，定向提取显示字符串候选（kind='python'）"""
    game_path = Path(game_dir)
    roots = [p for p in (game_path / 'game', game_path) if p.exists()]
    base = game_path / 'game' if (game_path / 'game').exists() else game_path

    candidates = []
    from services.transfer_progress import tracked
    paths = dict.fromkeys(p for root in roots for pattern in ('*_ren.py',)
                          for p in sorted(root.rglob(pattern))
                          if not _EXCLUDE_DIRS.intersection(p.relative_to(game_path).parts[:-1]))
    for py_file in tracked(paths, progress, '正在扫描模块内嵌文本'):
        try:
            content = py_file.read_text(encoding='utf-8')
            tree = ast.parse(content.removeprefix('\ufeff'))
        except (OSError, SyntaxError, ValueError, RecursionError):
            continue
        try:
            rel = py_file.relative_to(base).as_posix()
        except ValueError:
            rel = py_file.relative_to(game_path).as_posix()
        _scan_module(str(py_file), rel, content, tree, candidates)

    candidates.sort(key=lambda c: (c.rel_file, c.line, c.col_start))
    return candidates


def _scan_module(file_path: str, rel_file: str, content: str,
                 tree: ast.AST, out: list):
    lines = content.removeprefix('\ufeff').split('\n')

    def emit(arg: ast.expr | None, hint: str, *, table_only=False, collection=False):
        if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
            return
        value = arg.value
        if arg.lineno != arg.end_lineno or _is_module_noise(
                value, table_only=table_only, collection=collection):
            return

        # AST 以 UTF-8 字节计列。整段必须恰好是一个普通引号串，拒绝
        # Python 合并的相邻字面量、三引号及带前缀字面量。
        line = lines[arg.lineno - 1]
        col = arg.col_offset
        if line.isascii():
            raw = line[col:arg.end_col_offset]
        else:
            encoded = line.encode('utf-8')
            raw = encoded[col:arg.end_col_offset].decode('utf-8')
            col = len(encoded[:col].decode('utf-8'))
        if not _PY_STRING_RE.fullmatch(raw):
            return
        if arg.lineno == 1 and content.startswith('\ufeff'):
            col += 1
        out.append(Candidate(
            file=file_path, rel_file=rel_file, line=arg.lineno,
            col_start=col, col_end=col + len(raw), raw=raw,
            text=value if table_only else add_tflag(value),
            kind='python', hint=hint, confidence='high' if table_only else 'low',
            table_only=table_only))

    def scan_call(node: ast.Call):
        name = _call_name(node.func)
        owner, _, fname = name.rpartition('.')
        signature = _DISPLAY_ARGS.get('renpy.' + fname if owner == 'renpy.exports' else name)
        if signature:
            index, keyword = signature
            emit(_display_arg(node, index, keyword),
                 f'模块显示·{name}({keyword})', table_only=True)
            return
        if (name.startswith(('renpy.', 'ui.')) or fname in _CONTROL_CALLS
                or fname in _DISPLAY_ARGS):
            return
        hint = '模块定义·' + (fname or 'kwarg')
        if fname in _DISPLAY_CTORS:
            for arg in node.args[:2]:
                if isinstance(arg, ast.Starred):
                    break
                emit(arg, hint)
        for kw in node.keywords:
            if kw.arg in _DISPLAY_KWARGS:
                emit(kw.value, hint)
        if isinstance(node.func, ast.Attribute) and fname in ('append', 'insert'):
            index = 0 if fname == 'append' else 1
            if len(node.args) == index + 1 and not _control_name(owner.rpartition('.')[2]):
                emit(node.args[index], f'列表元素·{fname}')

    # 单次遍历记录最近的函数，嵌套函数不继承外层的返回规则。
    # 调用内部的字典可能是 scope、**kwargs 等控制数据，仍扫描嵌套显示调用。
    stack = [(tree, '', False)]
    while stack:
        node, function, in_call = stack.pop()
        if isinstance(node, ast.Call):
            scan_call(node)
            in_call = True
        elif isinstance(node, ast.Dict) and not in_call:
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    if key.value not in _DISPLAY_KWARGS:
                        if key.value.isidentifier() and _control_name(key.value):
                            continue
                        emit(key, '映射表', collection=True)
                emit(value, '映射表', collection=True)
        elif isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Tuple)):
            for target in node.targets:
                tname = target.id.lower() if isinstance(target, ast.Name) else ''
                if ('list' in tname or 'names' in tname) and not _control_name(tname):
                    for elt in node.value.elts:
                        emit(elt, f'字符串列表·{tname}', collection=True)
                    break
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function = node.name
        elif isinstance(node, ast.Return) and function:
            lowered = function.lower()
            # 标题和不可用原因仍可展示，例如 get_screen_title、action_requirement。
            is_title_or_reason = 'title' in lowered or lowered.endswith('_requirement')
            if isinstance(node.value, (ast.List, ast.Tuple)) and not _control_name(lowered):
                for elt in node.value.elts:
                    emit(elt, f'列表返回·{function}', collection=True)
            elif is_title_or_reason or (
                    ('string' in lowered or 'name' in lowered) and not _control_name(lowered)):
                emit(node.value, f'字符串函数·{function}')
        stack.extend((child, function, in_call) for child in ast.iter_child_nodes(node))
