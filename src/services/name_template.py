"""Internal character references. Only model requests and the two template columns use tokens."""
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

TOKEN = re.compile(r'@@RTN([0-9]+)@@')
RESERVED = re.compile(r'@@\s*RTN|@\s*RTN\s*[0-9]+@', re.I)
# Never match inside Ren'Py interpolation, text tags or format placeholders.
PROTECTED = re.compile(r'\[(?:[^\[\]]|\[[^\]]*\])*\]|\{[^{}]*\}|\\.')
AMBIGUOUS = frozenset('may will rose mark bill hope grace summer dawn april june joy '
                      'jack faith lily grant pat guy miss sir mom dad unknown narrator '
                      'player you me i she he her him man woman girl boy'.split())


def effective(c):
    return c['display_name'] if c.get('keep_original') else c.get('cn_name') or ''


def validate(source, target, *, allow_detached=False):
    expected, actual = Counter(TOKEN.findall(source)), Counter(TOKEN.findall(target))
    if ((actual != expected and not (allow_detached and not actual - expected))
            or RESERVED.search(TOKEN.sub('', target))
            or any(TOKEN.search(m[0]) for m in PROTECTED.finditer(target))):
        raise ValueError('人名标记缺失、重复或格式错误，请重新翻译')


def _words(values):
    words = sorted(values, key=lambda w: (-len(w), w))
    if not words:
        return None
    return re.compile(r'(?<![a-zA-Z0-9_])(?:' + '|'.join(map(re.escape, words))
                      + r')(?![a-zA-Z0-9_])')


def _outside(text, pattern, replace):
    if not pattern:
        return text
    parts, pos = [], 0
    for match in PROTECTED.finditer(text):
        parts.extend((pattern.sub(replace, text[pos:match.start()]), match[0]))
        pos = match.end()
    return ''.join(parts) + pattern.sub(replace, text[pos:])


class NameTemplates:
    def __init__(self, characters, history=None):
        self.characters = list(characters)
        owners = defaultdict(set)
        self.names = {}
        self.values = {}
        self.targets = defaultdict(set)
        for c in self.characters:
            name = (c.get('display_name') or '').strip()
            if not name or not c.get('id') or c.get('is_placeholder'):
                continue
            key = str(c['id'])
            owners[name].add(key)
            for alias in c.get('aliases') or ():
                owners[alias].add(key)
            self.names[key] = name
            self.values[key] = effective(c).strip() or name
            for value in (name, c.get('cn_name'), (history or {}).get(name)):
                if value:
                    self.targets[value].add(key)
        # Aliases may be player-selected names. Do not collapse them to a canonical name.
        self.keys = {}
        for name, ids in owners.items():
            if (len(ids) == 1 and name == self.names[next(iter(ids))]
                    and len(name) >= 2 and name.lower() not in AMBIGUOUS
                    and not re.search(r'[\[\]{}@\n]', name)):
                self.keys[name] = next(iter(ids))
        self.pattern = _words(owners)
        self.owners = defaultdict(set)
        for spelling, ids in owners.items():
            self.owners[spelling.casefold()].update(ids)
        self.loose = re.compile(self.pattern.pattern, re.I) if self.pattern else None
        self.spellings = defaultdict(set)
        for value, ids in self.targets.items():
            if len(ids) == 1 and len(value) >= 2 and not RESERVED.search(value):
                self.spellings[next(iter(ids))].add(value)

    def mentions(self, text):
        matches = []
        def collect(m):
            matches.append(m[0])
            return m[0]
        _outside(text, self.loose, collect)
        return matches

    def incomplete(self, text, template):
        return len(self.mentions(text)) != len(TOKEN.findall(template))

    def source(self, text):
        if RESERVED.search(text):
            return ''

        def replace(m):
            key = self.keys.get(m[0])
            return f'@@RTN{key}@@' if key else m[0]
        result = _outside(text, self.pattern, replace)
        return result if result != text else ''

    def render(self, template):
        def replace(m):
            value = self.values.get(m[1])
            if not value or RESERVED.search(value):
                raise ValueError('人名引用无效，请检查角色表并重新翻译')
            return value
        return TOKEN.sub(replace, template)

    def bind(self, source, text):
        """Only link unique known spellings with the same occurrence count."""
        if not source or not text or RESERVED.search(text):
            return ''
        wanted = Counter(TOKEN.findall(source))
        candidates = {v: k for k in wanted for v in self.spellings.get(k, ())}
        pattern = _words(candidates)
        def replace(m):
            return f'@@RTN{candidates[m[0]]}@@'

        result = _outside(text, pattern, replace)
        return result if Counter(TOKEN.findall(result)) == wanted else ''

    def edit(self, previous, text):
        """Preserve unchanged visible spans. A changed name becomes literal text."""
        if not previous or not text or RESERVED.search(text):
            return ''
        try:
            before = self.render(previous)
        except ValueError:
            return ''
        blocks = SequenceMatcher(None, before, text, autojunk=False).get_matching_blocks()
        offset = 0
        changes = []
        protected = [m.span() for m in PROTECTED.finditer(text)]
        for match in TOKEN.finditer(previous):
            start = match.start() + offset
            size = len(self.values[match[1]])
            offset += size - len(match[0])
            for a, b, count in blocks:
                if a <= start and start + size <= a + count:
                    pos = b + start - a
                    if not any(x < pos + size and y > pos for x, y in protected):
                        changes.append((pos, size, match[0]))
                    break
        if not changes:
            return ''
        for pos, size, marker in reversed(changes):
            text = text[:pos] + marker + text[pos + size:]
        return text

    def prepare(self, items, prompt, approved=None):
        masked, used = [], set()
        for item in items:
            key = item.get('id')
            template = (approved[key] if approved and key in approved
                        else self.source(item['original_text']))
            if template and not set(TOKEN.findall(template)) <= self.names.keys():
                template = self.source(item['original_text'])
            if template:
                used.update(TOKEN.findall(template))
                item = dict(item, original_text=template, name_template=template)
            masked.append(item)
        if used:
            prompt += '\n人名标记必须逐字保留，允许调整语序，不得增删、翻译或写入术语表：\n'
            prompt += '\n'.join(f'@@RTN{k}@@ = {self.names[k]}' for k in sorted(used))
        return masked, prompt


def validate_result(item, target):
    if item.get('name_template'):
        validate(item['name_template'], target)
    elif RESERVED.search(target) or RESERVED.search(item['original_text']):
        # A literal token in game text is never interpreted as our reference.
        if (Counter(TOKEN.findall(item['original_text'])) != Counter(TOKEN.findall(target))
                or RESERVED.search(TOKEN.sub('', target))):
            raise ValueError('译文含有异常的人名标记')


def clean_terms(terms):
    return [t for t in terms or [] if not RESERVED.search(str(t))]
