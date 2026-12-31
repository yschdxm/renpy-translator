"""默认玩家名只在显示时翻译。只读分析游戏脚本，改写限于临时导出目录。"""
import ast
import keyword
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from character_defs import extract_definitions, iter_statements, mask_content
from markup_check import add_tflag, interpolation_spans, strip_tflag
from services.translation_quality import safety_problems
from source_tree import SourceTree
from embedded_strings import _PY_STRING_RE, _unescape, _without_comment
from services.embedded_table import escape_tl_old, to_db_form


_INPUT = re.compile(r'^(?:\$\s*)?([A-Za-z]\w*)\s*=\s*renpy\.input\s*\(')
_SIMPLE = re.compile(r'([A-Za-z]\w*)(![tqiulc]+)?')
_SHADOW = re.compile(r'^[ \t]*(?:screen|label)\s+\w+\s*\(([^)]*)\)|^[ \t]*for\s+([\w, ]+)\s+in\b', re.M)
_LOCAL = re.compile(r'^\s+(?:default\s+|\$\s*)?([\w*, ()\[\]]+)\s*=(?!=)')
_READ_NAME = re.compile(r'\b(\w+)\s*\.\s*name\b')
_PURGE = re.compile(r'\brenpy\.block_rollback\s*\(\s*(?:purge\s*=\s*)?True\b')
_WRITER = re.compile(r"""\b(?:VariableInputValue|SetVariable|SetScreenVariable|SetLocalVariable)\s*\(\s*["'](\w+)["']""")
_RESERVED = re.compile(r'\b(?:RTPlayerNames|rt_player_(?:values|names|choice|default_\w+))\b')
_DISPLAY = re.compile(r'(?<![\w.])(?:textbutton|text|label|tooltip)\s*$|(?<!_)_\($')


def _references(text):
    for a, b in interpolation_spans(text):
        match = _SIMPLE.fullmatch(text[a + 1:b - 1].strip())
        if match:
            yield match[1]


def player_name_warnings(game: Path, texts: list[tuple[str, dict]], injections: list[dict],
                         dropped: set[str], target: dict) -> list[str]:
    """用活动层快照预检，不写入项目。仅返回需核对的变量标识，不返回玩家输入。"""
    plan = PlayerNames()
    values = {item['key']: item['value'] for item in injections}
    ui = defaultdict(set)
    for kind, row in texts:
        if kind == 'ui' and row.get('is_translated') and row.get('translated_text'):
            ui[row['original_text']].add(row['translated_text'])
    for key, choices in ui.items():
        values[key] = next(iter(choices)) if len(choices) == 1 else ''
    visible = set()
    plan._analyze(game, values, dropped, lambda _: None, lambda: None, visible)
    pending = plan.names.keys() - visible
    sources = defaultdict(set)
    for _, row in texts:
        if not pending:
            break
        text = row.get('translated_text') or ''
        if not row.get('is_translated') or '[' not in text:
            continue
        names = pending.intersection(_references(text))
        original = row['original_text']
        if names and not safety_problems(original, text):
            sources[strip_tflag(original)].update(names)
    # 历史项目可能缺少磁盘翻译块。只有活动层中的键能支撑数据库译文。
    if sources and target.get('directory'):
        root = game / 'tl' / target['directory']
        for path in root.rglob('*.rpy'):
            if pending <= visible:
                break
            try:
                lines = path.read_text(encoding='utf-8-sig').splitlines()
            except (OSError, UnicodeError):
                continue
            active = False
            for line in lines:
                if line and not line[0].isspace():
                    head = re.match(r'translate\s+(\S+)\s+(\S+)\s*:', line)
                    active = bool(head and head[1] == target['layer'] and head[2] != 'python')
                elif active and '[' in line:
                    for m in _PY_STRING_RE.finditer(line):
                        key = strip_tflag(to_db_form(_unescape(m[0][1:-1])))
                        visible.update(sources.get(key, ()))
    return sorted(plan.unresolved | (plan.names.keys() - visible))


@dataclass(frozen=True)
class _Input:
    rel: str
    line: int
    default_line: int
    default: str
    strip: bool
    expression: str
    fallback: str


def _literal(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        value = node.value
        if value.strip() and value.isprintable() and not re.search(r'[\[\]{}\\]', value):
            return value
    return ''


def _parse(stmt):
    try:
        return ast.parse(stmt.text.strip().removeprefix('$').strip()).body[0]
    except (IndexError, SyntaxError, ValueError, RecursionError):
        return None


def _match(stmts, i, name, rel):
    """只接受同一作用域内连续的输入、可选 strip、空值回退。"""
    stmt = stmts[i]
    assign = _parse(stmt)
    if not isinstance(assign, ast.Assign) or '\n' in stmt.text:
        return None
    source = stmt.text.strip().removeprefix('$').strip()
    expr = assign.value
    inline = isinstance(expr, ast.BoolOp) and isinstance(expr.op, ast.Or) and len(expr.values) == 2
    fallback_expr = 'None'
    if inline:
        default = _literal(expr.values[1])
        fallback_expr = ast.get_source_segment(source, expr.values[1])
        expr = expr.values[0]
    expression = ast.get_source_segment(source, expr)
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == 'strip':
        if expr.args or expr.keywords:
            return None
        expr = expr.func.value
    if not isinstance(expr, ast.Call) or ast.unparse(expr.func) != 'renpy.input':
        return None
    strip = False
    if not inline:
        i += 1
        if i < len(stmts) and re.fullmatch(
                rf'(?:\$\s*)?{name}\s*=\s*{name}\.strip\(\)', stmts[i].mask.strip()):
            strip = True
            i += 1
        if i + 1 >= len(stmts) or stmts[i].indent != stmt.indent:
            return None
        test, fallback = stmts[i:i + 2]
        empty_test = rf"""if\s+\(?\s*(?:not\s+{name}|{name}\s*==\s*(?:""|''))\s*\)?\s*:"""
        if not re.fullmatch(empty_test, test.mask.strip()) or fallback.indent <= stmt.indent:
            return None
        value = _parse(fallback)
        if not (isinstance(value, ast.Assign) and len(value.targets) == 1
                and isinstance(value.targets[0], ast.Name) and value.targets[0].id == name):
            return None
        default = _literal(value.value)
    if default:
        return _Input(rel, stmt.lineno, stmt.lineno if inline else fallback.lineno,
                      default, strip, expression, fallback_expr)


def _inputs(text, rel, mask=None):
    if mask is None:
        mask = mask_content(text)
    stmts = iter_statements(text, mask)
    lines = mask.split('\n')
    scope = []
    purged = False
    for i, stmt in enumerate(stmts):
        while scope and scope[-1].indent >= stmt.indent:
            scope.pop()
        code = stmt.mask.strip()
        if code.startswith('label '):
            purged = False
        if _PURGE.search(code):
            purged = True
        if code.endswith(':'):
            scope.append(stmt)
            continue
        match = _INPUT.match(code)
        if not scope or not scope[0].mask.startswith('label '):
            continue
        if any(re.match(r'(?:def |class |python (?:hide|in ))', s.mask.strip()) for s in scope):
            continue
        if not match:
            # 表达式、解包或其他输入写法可覆盖此前的选择，不能再相信旧标记。
            if 'renpy.input' in code and isinstance(assign := _parse(stmt), ast.Assign):
                for target in assign.targets:
                    for node in ast.walk(target):
                        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                            yield node.id, None, purged
            continue
        name = match[1]
        if keyword.iskeyword(name) or not name.isascii():
            continue
        # 一行多语句时不能安全替换单行的赋值右侧。
        site = None if ';' in lines[stmt.lineno - 1] else _match(stmts, i, name, rel)
        yield name, site, purged


@dataclass
class PlayerNames:
    """每次导出单独创建。键与显示内容分开处理，禁止修改翻译库和逻辑引用。"""
    inputs: set[str] = field(default_factory=set)
    names: dict[str, tuple[str, str]] = field(default_factory=dict)
    keep: set[str] = field(default_factory=set)
    templates: set[str] = field(default_factory=set)
    existing: set[str] = field(default_factory=set)
    aliases: dict[str, str] = field(default_factory=dict)
    dynamic: dict[str, str] = field(default_factory=dict)
    defaults: set[tuple[str, int, str]] = field(default_factory=set)
    edits: dict[str, list] = field(default_factory=dict)
    shown: set[str] = field(default_factory=set)
    unresolved: set[str] = field(default_factory=set)

    def _analyze(self, game, translations, dropped, log, check, visible=None):
        tree = SourceTree(str(game))
        sites = defaultdict(list)
        characters = []
        read_names = set()
        shadowed = set()
        conflict = False
        for rel in tree.files():
            check()
            try:
                text = (game / rel).read_text(encoding='utf-8-sig')
            except (OSError, UnicodeDecodeError):
                continue
            if visible is not None and '[' in text:
                for line in text.splitlines():
                    if '[' in line:
                        for literal in _PY_STRING_RE.finditer(_without_comment(line)):
                            if _DISPLAY.search(line[:literal.start()]):
                                visible.update(_references(literal[0]))
            if not any(k in text for k in ('screen ', 'label ', 'for ', 'rt_player_', 'RTPlayerNames',
                                           'Character', 'Variable', 'renpy.input', '.name')):
                continue
            mask = mask_content(text)
            read_names.update(_READ_NAME.findall(mask))
            if _RESERVED.search(mask):
                conflict = True
            for match in _SHADOW.finditer(mask):
                shadowed.update(re.findall(r'\w+', match[1] or match[2] or ''))
            for match in _WRITER.finditer(text):
                if mask[match.start()].isalpha():
                    shadowed.add(match[1])
            if 'screen ' in mask:
                in_screen = False
                for line in mask.splitlines():
                    if line and not line[0].isspace():
                        in_screen = line.startswith('screen ')
                    elif in_screen and (local := _LOCAL.match(line)):
                        shadowed.update(re.findall(r'\w+', local[1]))
            if 'Character' in mask:
                lines = mask.splitlines()
                for char in extract_definitions(text)[0]:
                    if char.name_kind == 'literal' and lines[char.lineno - 1].startswith('define '):
                        characters.append(char)
            if 'renpy.input' in text:
                for name, site, purged in _inputs(text, rel, mask):
                    sites[name].append(site)
                    if purged:
                        shadowed.add(name)
        edits = defaultdict(list)
        for name, candidates in sites.items():
            known = [c for c in candidates if c is not None]
            if not known:
                continue
            self.defaults.update((c.rel, c.default_line, c.default) for c in known)
            self.inputs.add(name)
            default = known[0].default
            translated = translations.get(default, '')
            if (conflict or name in shadowed or len(known) != len(candidates)
                    or any(c.default != default or 'game/' + c.rel in dropped for c in known)):
                self.unresolved.add(name)
                log(f'提示：默认姓名 {name} 的来源或作用域不确定，保留原值')
                continue
            if not translated or safety_problems(default, translated, name=True):
                self.unresolved.add(name)
                log(f'提示：默认姓名 {name} 缺少可用译文，请检查内嵌提取和 UI 字符串')
                continue
            if translated == default:
                continue
            self.names[name] = (default, translated)
            for site in known:
                edits[site.rel].append((name, site))
        for char in characters:
            if char.dyn_call or char.dynamic_explicit:
                if char.name_value in self.names and char.lhs.isidentifier():
                    if char.lhs in read_names:
                        self.unresolved.add(char.name_value)
                        log(f'提示：角色 {char.lhs} 的姓名表达式用于游戏逻辑，保留原表达式')
                        continue
                    self.dynamic[char.lhs] = char.name_value
                    self.shown.add(char.name_value)
            elif self.protects(char.name_value):
                self.templates.add(char.name_value)
        if visible is not None:
            visible.update(self.shown)
            for template in self.templates:
                visible.update(_references(template))
        return edits

    def prepare(self, game: Path, translations: dict[str, str], dropped: set[str],
                log: Callable, check: Callable) -> None:
        """在任何包裹或列偏移发生前定位默认名字面量。"""
        self.edits = self._analyze(game, translations, dropped, log, check)

    def apply(self, game: Path) -> None:
        """显示位置确认后再改写输入，避免干扰旧内嵌坐标或保留无关反编译文件。"""
        for rel, rows in self.edits.items():
            wanted = {(name, c.line, c.default) for name, c in rows if name in self.shown}
            if not wanted:
                continue
            text = (game / rel).read_text(encoding='utf8')
            lines = text.split('\n')
            for name, site, _ in _inputs(text.lstrip('\ufeff'), rel):
                if not site or (name, site.line, site.default) not in wanted:
                    continue
                wanted.remove((name, site.line, site.default))
                line = lines[site.line - 1]
                # 保留行号、原始表达式、引号和尾注释。只包装输入的结果，不重复求值。
                start = line.index(name)
                rhs = line[line.index('=', start) + 1:]
                tail = rhs[len(mask_content(rhs).rstrip()):]
                # 原语言启动时 tl 脚本可能延迟加载。内联表达式只求值一次。
                value = 'v' if site.fallback == 'None' else f'v or {site.fallback}'
                check = 'v.strip()' if site.strip else 'v'
                lines[site.line - 1] = (
                    f'{line[:start]}{name}, rt_player_default_{name} = '
                    f'(lambda v: ({value}, not {check}))({site.expression}){tail}')
            if wanted:
                raise ValueError('导出时默认姓名的输入语句发生变化，请检查该脚本的内嵌标记')
            (game / rel).write_text('\n'.join(lines), encoding='utf-8')
            self.keep.add('game/' + rel)

    def display(self, text: str) -> str:
        """改写安全校验后的插值，跳过转义、下标和复杂表达式。"""
        if not self.inputs or '[' not in text:
            return text
        for a, b in reversed(list(interpolation_spans(text))):
            match = _SIMPLE.fullmatch(text[a + 1:b - 1].strip())
            if not match or match[1] not in self.inputs:
                continue
            name = match[1]
            field = strip_tflag(match[0])
            if name in self.names:
                self.shown.add(name)
                field = 'rt_player_names.' + field
            text = text[:a] + '[' + field + ']' + text[b:]
        return text

    def protects(self, text: str) -> bool:
        """玩家姓名模板的原始查表键不补 !t，避免误译自定义姓名。"""
        return bool(self.inputs) and not self.inputs.isdisjoint(_references(text))

    def template_line(self, line: str, keyword: str) -> str:
        """解析时统一单、双引号及转义，导出时保留原 old 行。"""
        if self.inputs and line.lstrip().startswith(keyword + ' '):
            literal = _without_comment(line).strip()[len(keyword):].strip()
            if _PY_STRING_RE.fullmatch(literal):
                value = _unescape(literal[1:-1])
                if self.protects(value):
                    return f'    {keyword} "{escape_tl_old(value)}"'
        return line

    def _runtime(self, layer: str, quote: Callable) -> str:
        """生成兼容 Ren'Py 7/8 的属性插值。旧档没有来源标记时只匹配已知默认值。"""
        if not self.shown:
            return ''
        pairs = ', '.join(f'"{key}": ({quote(orig)}, {quote(trans)})'
                          for key, (orig, trans) in self.names.items() if key in self.shown)
        result = f'''
    rt_player_values = {{{pairs}}}

    class RTPlayerNames(object):
        def __getattr__(self, key):
            if key not in rt_player_values:
                raise AttributeError(key)
            original, translated = rt_player_values[key]
            value = getattr(renpy.store, key)
            if (_preferences.language == {quote(layer)} and value == original
                    and getattr(renpy.store, "rt_player_default_" + key, True)):
                return translated
            return value

    rt_player_names = RTPlayerNames()
'''
        # 动态角色先求值再查表。让表达式返回插值模板，避免玩家输入本身被查表。
        for lhs, key in sorted(self.dynamic.items()):
            template = repr('[rt_player_names.' + key + ']')
            for lang, old, new in ((layer, key, template), ('None', template, key)):
                result += (f'\ntranslate {lang} python:\n'
                           f'    if getattr(getattr(renpy.store, "{lhs}", None), "name", None) == {quote(old)}:\n'
                           f'        {lhs}.name = {quote(new)}\n')
        return result

    def helpers(self, layer: str, quote: Callable, log: Callable) -> str:
        """先补齐界面查表键，即使姓名本身暂时无译文也要保留模板译文。"""
        extra = []
        for text in sorted(self.templates):
            if to_db_form(text) not in self.existing:
                # 早期内嵌表的 old 已带 !t，源码仍是原键。复用已校验的整句译文。
                rendered = self.aliases.get(to_db_form(add_tflag(text)))
                if not rendered:
                    rendered = escape_tl_old(self.display(add_tflag(text)))
                if rendered != escape_tl_old(text):
                    extra.append(f'    old "{escape_tl_old(text)}"\n    new "{rendered}"\n')
        result = self._runtime(layer, quote)
        if extra:
            result += f'\ntranslate {layer} strings:\n' + ''.join(extra)
        for name in sorted(self.names.keys() - self.shown):
            log(f'提示：默认姓名 {name} 有译文但未找到可安全替换的显示位置，请在游戏中核对')
        if self.shown:
            log(f'已为 {len(self.shown)} 个默认姓名变量设置显示译名，保留自定义输入')
        return result
