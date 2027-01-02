"""译文质量规则。检查只读，不负责重试或修改项目。"""
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterator
import hashlib
import json
import re

import markup_check
from services.translation_targets import from_db
from services.name_template import validate_result

KINDS = ('name', 'ui', 'dialogue')
ERRORS = {'markup', 'empty'}
IGNORE_KEY = 'quality_ignored_v1'

# 只检查译名中新出现的翻译指令，避免把正常的括注（短信、旁白等）当成说明。
_NAME_NOTE = re.compile(
    r'(?:^|(?<=[（(【\s，,：:）)\]]))'
    r'(?:(?:变量|變數|變量)?[占佔]位符|(?:[译譯]者?[注註]|翻[译譯][说說]明)|'
    r'(?:无需|無需|不需要|不要|不必|不)翻[译譯]|保留原[样樣文]|原[样樣]保留|保持原[样樣]|'
    r'(?:variable )?placeholder|do not translate|keep (?:as[- ]is|unchanged)|translator[’\']?s note)'
    r'(?=[：:，,。；;、）)】\s.!]|$)',
    re.IGNORECASE,
)

# 顺序匹配 %%、映射、位置和日期字段。数字后的百分数（100%ready、
# 10%+5HP）不吞后续单词，字段后的单位（%dHP）不影响识别。
_CONVERSIONS = 'diouxXeEfFgGcrsa'
_POSITION = rf'[-+#0 ]*(?:[1-9]\d*|\*)?(?:\.(?:\d*|\*))?[hlL]?[{_CONVERSIONS}]'
NAMED_FORMAT = rf'%\([^)]+\)[#0\- +]*\d*(?:\.\d*)?[hlL]?[{_CONVERSIONS}]'
# 数字后只认独立单位。百分比加成 dmg、exp 不能拆成字段和单位（%d + mg、%e + xp）。
_WORD_GUARD = r'(?! +(?:[a-z][a-z]|[A-Z][a-zA-Z]))'
_UNIT_END = (r'(?=(?:ns|us|ms|s|sec|min|h|hr|mm|cm|m|km|mg|g|kg|ml|l|px|fps|hz|'
             r'kb|mb|gb|hp|mp|xp)(?![a-zA-Z])|[^a-z]|$)')
UI_FORMAT = (rf'{NAMED_FORMAT}|(?<![0-9])%{_WORD_GUARD}(?:{_POSITION}|[a-zA-Z])'
             rf'|%{_WORD_GUARD}{_POSITION}{_UNIT_END}|%[a-zA-Z](?![a-zA-Z])')
STRING_FIELDS = re.compile(r'%%|' + UI_FORMAT)
_DATE_FIELDS = {'%' + code for code in 'aAbBcdHIjmMpSUwWxXyYfzZGVu'}
_DATE_ONLY = _DATE_FIELDS - {'%' + code for code in _CONVERSIONS}
_FORMAT_ERROR = '格式占位符缺失、新增或顺序改变'
_CODE = re.compile(r'\$[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*', re.ASCII)
_REPEAT = re.compile(r'([^\W\d_][^\n]{3,31}?)\1{3,}|([^\W\d_])\2{7,}')
_LABEL = re.compile(r'[（(]([^()（）]+)[)）]\s*$')
_NOTE_EXPLANATION = re.compile(
    r'(?:变量|變數|變量|変数|\bvariable\b|placeholder)[^）)\n]{0,28}'
    r'(?:(?:不需(?:要)?|[无無]需|不必|不要|不作|不)翻?[译譯]|保留|保持不[变變]|翻訳しない|\bunchanged\b|\bnot translated\b)|'
    r'^(?:译文|翻译结果|譯文|translation)\s*[：:]', re.I)
_TOOLTIP = ' (tooltip)'


def has_name_note(original: str, translated: str) -> bool:
    """只标记新增的注释或处理指令，允许菜单本身就是“保留原文”等文字。"""
    source = original.casefold()
    if _NOTE_EXPLANATION.search(translated) and not _NOTE_EXPLANATION.search(original):
        return True
    for match in _NAME_NOTE.finditer(translated):
        word = match[0].casefold()
        if word in source:
            continue
        if (match.start() or '[' in original or word.startswith(('译注', '译者', '譯', '翻译说明', 'translator'))
                or translated[match.end():].startswith(('：', ':'))):
            return True
    return False


def _format_changes(original: str, translation: str) -> tuple[bool, bool]:
    """返回是否需要提示、是否阻止导出。只允许原文确定日期上下文。"""
    def fields(text):
        return [m[0] for m in iter_string_fields(text) if m[0] != '%%']

    before, after = fields(original), fields(translation)
    if before == after:
        return False, False
    # %a、%d 等也可用于 Python。只有出现日期专用字段且整串符合日期语法时，
    # 才允许重排和仅提示缺失。译文新添 %Y 不能改变原串的参数约束。
    if _DATE_ONLY.intersection(before) and _DATE_FIELDS.issuperset(before):
        return Counter(before) != Counter(after), not _DATE_FIELDS.issuperset(after)

    def signature(items):
        return (Counter(f for f in items if f.startswith('%(')),
                [f for f in items if not f.startswith('%(')])

    changed = signature(before) != signature(after)
    return changed, changed


def _interpolation_counts(text: str) -> Counter:
    return Counter(map(markup_check.strip_tflag, markup_check.interpolations(text)))


def _visible(text):
    for expression in markup_check.extract_interps(text):
        text = text.replace('[' + expression + ']', '')
    return re.sub(r'\{[^{}]*\}', '', text).strip()


# Ren'Py 7/8 内置成对标签。{w}、{p} 等单独生效的标签不入栈。
_STYLE = re.compile(
    r'\{(/?(?:a|alpha|alt|art|axis|b|color|cps|feature|font|i|instance|k|noalt|'
    r'outlinecolor|plain|rb|rt|s|shader|size|u))(?:=[^{}]*)?\}')


def _open_styles(text):
    stack = []
    for token in _STYLE.findall(text.replace('{{', '')):
        if token.startswith('/'):
            if not stack or stack.pop() != token[1:]:
                return None
        else:
            stack.append(token)
    return Counter(stack)


def safety_problems(original: str, translation: str, *, name: bool = False) -> list[str]:
    """供质量清单和导出写入共用。保留原文字面标记及空白排版。"""
    if not translation.strip() and original.strip():
        return ['译文为空']
    problems = markup_check.check_pair(original, translation)
    if ('%' in original or '%' in translation) and _format_changes(original, translation)[1]:
        problems.append(_FORMAT_ERROR)
    if name and ('\n' in translation or '\r' in translation):
        problems.append('译名包含真实换行')
    if '@@' in translation:
        try:
            validate_result({'original_text': original}, translation)
        except ValueError as exc:
            problems.append(str(exc))
    if '{' in original or '{' in translation:
        def empty_fields(text):
            return text.replace('{{', '').count('{}')
        if empty_fields(original) != empty_fields(translation):
            problems.append('空格式占位符 {} 数量改变')
        src, dst = _open_styles(original), _open_styles(translation)
        if src is not None and (dst is None or dst - src):
            problems.append('文本标签闭合顺序异常')
    if _TOOLTIP in original or _TOOLTIP in translation:
        before, after = original.split(_TOOLTIP), translation.split(_TOOLTIP)
        if len(before) != len(after):
            problems.append('菜单 (tooltip) 标记数量改变')
        elif not problems:
            for part, result in zip(before, after):
                problems.extend(safety_problems(part, result))
    return problems


def check(kind: str, original: str, translation: str, speaker: str = '',
          *, markup: list | None = None) -> list[str]:
    """检查一条已译内容，返回按优先级排列的规则代码。未译行由扫描入口排除。"""
    if not translation.strip():
        return ['empty'] if original.strip() else []
    problems = safety_problems(original, translation, name=kind == 'name') if markup is None else markup
    issues = ['markup'] if any(p != _FORMAT_ERROR for p in problems) else []
    if has_name_note(original, translation):
        issues.append('note')
    if markup_check.check_newline(original, translation):
        issues.append('newline')
    if (('%' in original or '%' in translation) and _format_changes(original, translation)[0]
            or not problems and '[' in original
            and _interpolation_counts(original) != _interpolation_counts(translation)):
        issues.append('format')
    if kind == 'ui' and Counter(_CODE.findall(original)) != Counter(_CODE.findall(translation)):
        issues.append('code')
    if kind == 'dialogue' and speaker:
        for prefix in (speaker + ':', speaker + '：', '【' + speaker + '】'):
            if translation.lstrip().startswith(prefix) and not original.lstrip().startswith(prefix):
                issues.append('speaker')
                break
    if len(translation) >= 8 and _REPEAT.search(translation) and not _REPEAT.search(original):
        issues.append('repeat')
    src, dst = _visible(original), _visible(translation)
    label = _LABEL.search(src) if kind == 'name' else None
    if label and any(c.isalpha() for c in label[1]) and not _LABEL.search(dst) and (
            not any(c.isalpha() for c in dst) or label[1].casefold() in ('text', 'phone', 'sms', 'call')):
        issues.append('missing')
    elif not problems and ((len(src) >= 32 and len(dst) * 6 < len(src)) or
                           (not dst and any(c.isalpha() for c in src))):
        issues.append('short')
    limit = 24 if kind == 'name' else 40 if kind == 'ui' else 80
    if len(dst) > max(limit, len(src) * 4):
        issues.append('long')
    if src == dst and any(c.isalpha() for c in src):
        issues.append('same')
    return issues


def _translated_rows_for_export_check(db, kind: str) -> list[dict]:
    """只读取已译条目做导出预检；12 万行未译项目可免去全表 rendered_* 视图扫描与长锁。"""
    filtered_name = 'get_dialogues_filtered' if kind == 'dialogue' else 'get_ui_texts_filtered'
    filtered_fn = getattr(db, filtered_name, None)
    if callable(filtered_fn):
        return filtered_fn(filter_mode='translated')
    all_name = 'get_all_dialogues' if kind == 'dialogue' else 'get_all_ui_texts'
    all_fn = getattr(db, all_name, None)
    if callable(all_fn):
        return all_fn()
    return []


def _has_multi_layer_evidence(db, target_lang: str, all_dlgs=None, all_uis=None) -> bool:
    """判断项目库是否存在多层证据（用于统一决定是否禁止将空 tl_language 视作目标层）。"""
    check = getattr(db, 'has_multi_layer_evidence', None)
    if callable(check):
        result = check(target_lang)
        if isinstance(result, bool):
            return result
    if all_dlgs is not None or all_uis is not None:
        for rows in (all_dlgs or (), all_uis or ()):
            if any((r.get('tl_language') or '') not in ('', target_lang) for r in rows):
                return True
    if callable(getattr(db, 'get_tl_layer_summary', None)):
        try:
            ls = db.get_tl_layer_summary()
            if ls.get('has_multiple_layers') or any(
                (l.get('tl_language') or '') not in ('', target_lang)
                for l in (ls.get('layers') or ())
            ):
                return True
        except Exception:
            pass
    return False


def active_text_rows(db: Any, kind: str = '') -> Iterator[tuple[str, dict]]:
    """按导出层规则读取已译文本。多层项目不混入缺失层标识的旧数据。"""
    layer = from_db(db).layer
    dlgs = _translated_rows_for_export_check(db, 'dialogue') if kind != 'ui' else []
    uis = _translated_rows_for_export_check(db, 'ui') if kind != 'dialogue' else []
    strict = _has_multi_layer_evidence(db, layer, dlgs, uis)
    for domain, rows in (('dialogue', dlgs), ('ui', uis)):
        for row in rows:
            lang = row.get('tl_language') or ''
            if lang == layer or (not lang and not strict):
                yield domain, row


def _values(kind, row):
    if kind == 'name':
        return row.get('display_name') or '', row.get('cn_name') or ''
    return row.get('original_text') or '', row.get('translated_text') or ''


def _eligible(kind, row):
    source, target = _values(kind, row)
    if kind == 'name':
        return bool(source and target and not row.get('keep_original') and not row.get('is_placeholder'))
    return bool(source and row.get('is_translated', bool(target)))


def _scope(db):
    target = from_db(db)
    identity = db.get_meta('translation_project_id') if hasattr(db, 'get_meta') else ''
    return ([target.locale, target.layer, target.directory],
            (identity or '') + getattr(db, 'quality_session', ''))


def name_notes(data: "QualitySnapshot") -> set[int]:
    """列表标记沿用质量检查的活动范围和忽略版本，不额外查询角色。"""
    ignored = data.ignored
    found = set()
    for char in data.characters:
        if not _eligible('name', char) or not has_name_note(*_values('name', char)):
            continue
        if f"name:{char['id']}" in ignored:
            item = _issue('name', char, data.scope, ignored, True,
                          safety_problems(*_values('name', char), name=True))
            if item['ignored']:
                continue
        found.add(char['id'])
    return found


def _name_version(characters):
    data = [(c['id'], c['variable'], c['display_name'], c['cn_name'], c.get('keep_original'),
             c.get('aliases')) for c in characters]
    return hashlib.sha256(json.dumps(data, ensure_ascii=False).encode()).hexdigest()


def _markers(text: str) -> list[str]:
    """返回可直接对照的语法片段，供不同界面语言显示。"""
    return (['[' + expr + ']' for expr in markup_check.interpolations(text)]
            + re.findall(r'\{[^{}]*\}|@@\w+@@|\(tooltip\)|\n|\r', text.replace('{{', ''))
            + [m[0] for m in iter_string_fields(text) if m[0] != '%%'])


def _issue(kind, row, scope, ignored, details, reasons, name_version='', reference=None):
    source, target = _values(kind, row)
    issues = check(kind, source, target, row.get('character') or '', markup=reasons)
    if not issues and not reference:
        return None
    key = f"{kind}:{row['id']}"
    error = bool(reasons or ERRORS.intersection(issues))
    if not details and (error or key not in ignored):
        return {'ignored': False}
    language, session = scope
    fields = [language, key, source, target, issues, row.get('variable'), row.get('file_path'),
              row.get('line_number'), row.get('character'), row.get('tl_language'),
              row.get('tl_unit_key'), row.get('label'), row.get('context_hint'), row.get('created_at')]
    if row.get('_binding'):
        fields.append(row['_binding'])
    if reference:
        fields.append(reference)
    revision = hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()
    skipped = not reference and not error and ignored.get(key) == revision
    # 同一条目可以保留过期草稿供人工比对，跨项目、语言或来源则只能复制。
    origin = hashlib.sha256(json.dumps([session, *fields[:3], *fields[5:]], ensure_ascii=False).encode()).hexdigest()
    markers = [_markers(source), _markers(target)] if error or 'format' in issues else None
    return dict(kind=kind, id=row['id'], original=source, translation=target,
                origin=origin, markers=markers,
                file=row.get('file_path') or '', line=row.get('line_number') or 0,
                speaker=row.get('variable') or row.get('character') or '',
                issues=issues, reasons=reasons, error=error, ignored=skipped,
                content=revision, revision=hashlib.sha256((revision + name_version + session).encode()).hexdigest())


@dataclass(frozen=True)
class QualitySnapshot:
    """同一项目的脱离数据库的只读材料，供工作线程扫描。"""
    kind: str
    scope: tuple
    ignored: dict
    characters: list[dict]
    texts: list[tuple[str, dict]]
    policies: dict


def collect(db: Any, kind: str = '') -> QualitySnapshot:
    """在仓库锁内一次读取指定类别，空类别表示全部。仅同步导出兼容精简库。"""
    raw = db.get_meta(IGNORE_KEY) if hasattr(db, 'get_meta') else ''
    ignored = json.loads(raw) if isinstance(raw, str) and raw else {}
    characters = getattr(db, 'get_characters', lambda: [])()
    texts = list(active_text_rows(db, kind)) if kind != 'name' else []
    if texts and hasattr(db, 'quality_bindings'):
        bindings = {domain: db.quality_bindings(domain) for domain in {k for k, _ in texts}}
        for domain, row in texts:
            row['_binding'] = bindings[domain].get(row['id'])
    policies = db.validated_name_policies() if kind == 'name' else {}
    return QualitySnapshot(kind, _scope(db), ignored, characters, texts, policies)


def scan(db: Any, kind: str = '', *, sample_limit: int = 20) -> dict:
    """同步导出入口。异步请求先取快照，再在数据库锁外执行检查。"""
    return inspect_snapshot(collect(db, kind), sample_limit=sample_limit)


def inspect_snapshot(data: QualitySnapshot, *, sample_limit: int = 20) -> dict:
    """只计算异常、计数与导出样例，不访问数据库。指定类别时返回修订条目。"""
    kind, scope, ignored = data.kind, data.scope, data.ignored
    counts = dict.fromkeys(KINDS, 0)
    characters = data.characters
    name_version = _name_version(characters) if kind in ('ui', 'dialogue') else ''
    samples, rows = [], []
    blocked = checked = 0

    def entries():
        if kind in ('', 'name'):
            for char in characters:
                yield 'name', char
        yield from data.texts

    for domain, row in entries():
        if not _eligible(domain, row):
            continue
        checked += 1
        source, target = _values(domain, row)
        reasons = safety_problems(source, target, name=domain == 'name')
        if reasons and target and domain != 'name':
            blocked += 1
            if len(samples) < sample_limit:
                samples.append(dict(kind=domain, original=source[:80], translation=target[:80],
                                    reason='；'.join(reasons)[:160]))
        item = _issue(domain, row, scope, ignored, bool(kind), reasons, name_version)
        if item:
            if not item['ignored']:
                counts[domain] += 1
            if kind:
                rows.append(item)
    if kind == 'name' and rows:
        for item in rows:
            item['grouped'] = item['id'] in data.policies['active_identity_map']
    return dict(checked=checked, quality=dict(total=sum(counts.values()), counts=counts), rows=rows,
                markup_issues=dict(count=blocked, samples=samples))


def conflict_revisions(data: QualitySnapshot, conflicts: list[dict]) -> None:
    """为导出同名冲突附加双侧版本，避免对每条冲突再次查库。"""
    entries = {(kind, row['id']): row for kind, row in data.texts}
    version = _name_version(data.characters)
    for conflict in conflicts:
        kind, item_id = conflict['entry_kind'], conflict['entry_id']
        row = entries[kind, item_id]
        ref = (conflict['kind'], conflict['variable'], conflict['injected'])
        issue = _issue(kind, row, data.scope, {}, True, safety_problems(*_values(kind, row)), version, ref)
        conflict['revision'] = issue['revision']


def current(db: Any, kind: str, item_id: int, ignored: dict, *,
            reference: str = '', variable: str = '') -> dict | None:
    """复核单条的活动层、翻译状态和当前内容。缺失、已修复或非活动行返回 None。"""
    layer = from_db(db).layer
    characters = db.get_characters()
    if kind == 'name':
        row = next((r for r in characters if r['id'] == item_id), None)
    else:
        row = (db.get_dialogue if kind == 'dialogue' else db.get_ui_text)(item_id)
        if row:
            lang = row.get('tl_language') or ''
            if lang != layer and (lang or _has_multi_layer_evidence(db, layer)):
                return None
    if not row or not _eligible(kind, row):
        return None
    if kind != 'name':
        row['_binding'] = db.quality_bindings(kind, item_id).get(item_id)
    ref, reference_id = None, None
    if reference:
        source, target = _values(kind, row)
        if db.effective_export_entry(source, layer) != (kind, item_id):
            return None
        if reference == 'name':
            matches = [c for c in characters if c['display_name'] == source
                       and (c.get('variable') or '') == variable and not c.get('keep_original')]
            if len(matches) != 1:
                return None
            value, reference_id = matches[0]['cn_name'], matches[0]['id']
        elif reference == 'glossary' and not variable:
            value = (db.get_glossary_term(source) or {}).get('cn_term')
        else:
            return None
        if not value or not value.strip() or value == target:
            return None
        ref = (reference, variable, value)
    result = _issue(kind, row, _scope(db), ignored, True,
                    safety_problems(*_values(kind, row), name=kind == 'name'),
                    '' if kind == 'name' else _name_version(characters), ref)
    if result and reference_id is not None:
        result['reference_id'] = reference_id
    if result and kind == 'name':
        result['grouped'] = item_id in db.validated_name_policies()['active_identity_map']
    return result


_STAT_PERCENT = re.compile(r'%(?:dmg|exp)(?![a-zA-Z])', re.I)
_MASS_PREFIX = re.compile(r'(?:\b(?:dose|dosage|mass|weight)|剂量|劑量|重量)\s*[:：]?\s*\d+$', re.I)


def iter_string_fields(text: str) -> Iterator[re.Match]:
    """质量检查与写出共用。数字后默认按游戏百分比加成处理，明确的剂量单位除外。"""
    for match in STRING_FIELDS.finditer(text):
        pos = match.start()
        if pos and text[pos - 1].isdigit() and _STAT_PERCENT.match(text, pos):
            # 只用相邻标签判断，避免同一句中的其他加成被当成格式参数。
            if not (text.startswith('%dmg', pos) and _MASS_PREFIX.search(text, max(0, pos - 48), pos)):
                continue
        yield match
