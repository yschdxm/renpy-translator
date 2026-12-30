"""翻译文本导入：JSON / 翻译Word 回导译文

- JSON（本工具导出格式）：按原文匹配，顺序无关；同原文多条全部写回
  （与 game_export.build_translation_dict 的 dict 化语义互逆）
- 翻译Word（tword，仅原文、每条一段）：按段落顺序与条目一一对应，
  条目顺序与 tword 导出完全同源（ordered_entries），段落数不一致直接报错

两段式导入：build_*_plan 生成计划 + digest（预览），apply_plan 前重算
比对 digest（确认），防止预览后库内数据变化造成错配。
"""

import hashlib
import io
import json
from pathlib import Path

from . import translation_targets
from .text_export import EXPORT_TYPES

# json 导出文件的顶层键与行内字段（见 text_export.SECTION_KEYS / COLUMN_DEFS）
_JSON_SECTIONS = {
    'dialogue': ('dialogues', 'original', 'translated'),
    'ui': ('ui_texts', 'original', 'translated'),
    'names': ('names', 'original', 'translated'),
    'glossary': ('glossary', 'en', 'cn'),
}


def ordered_entries(db, types: list[str], flt: dict | None = None) -> list[dict]:
    """tword 导出/导入对齐的条目序列：规范类型序 + 剧情书写序。

    每项 {type, key, original}：对话/UI/人名 key 为 id，术语 key 为 en_term。
    读取路径与 text_export.collect_data 完全一致（同 repo 方法、同排序）。
    """
    entries = []
    for t in EXPORT_TYPES:
        if t not in types:
            continue
        if t == 'dialogue':
            rows = (db.get_dialogues_filtered(
                        flt.get('filter_mode', 'all'), flt.get('character', ''),
                        flt.get('search', ''))
                    if flt and flt.get('content_type') == 'dialogue'
                    else db.get_all_dialogues())
            entries += [{'type': t, 'key': r['id'], 'original': r['original_text']}
                        for r in rows]
        elif t == 'ui':
            rows = (db.get_ui_texts_filtered(
                        flt.get('filter_mode', 'all'), flt.get('search', ''))
                    if flt and flt.get('content_type') == 'ui'
                    else db.get_all_ui_texts())
            entries += [{'type': t, 'key': r['id'], 'original': r['original_text']}
                        for r in rows]
        elif t == 'names':
            entries += [{'type': t, 'key': r['id'], 'original': r['display_name']}
                        for r in db.get_characters()]
        else:
            entries += [{'type': t, 'key': r['en_term'], 'original': r['en_term']}
                        for r in db.get_glossary_rows()]
    return entries


# ---- 解析 ----

def parse_json_import(text: str) -> dict[str, list[tuple[str, str]]]:
    """解析导出的 JSON：{type: [(原文, 译文)]}（同原文取最后出现，空译文跳过）"""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f'JSON 解析失败: {e}') from e
    if not isinstance(doc, dict) or 'format_version' not in doc:
        raise ValueError('这不是本工具导出的翻译文件，请选择本工具导出的 json 文件')
    out = {}
    for t, (section, key_o, key_t) in _JSON_SECTIONS.items():
        rows = doc.get(section)
        if not isinstance(rows, list):
            continue
        latest = {}
        for r in rows:
            if not isinstance(r, dict):
                continue
            o, tr = r.get(key_o), r.get(key_t)
            if o and tr:
                latest[o] = tr
        if latest:
            out[t] = list(latest.items())
    if not out:
        raise ValueError('JSON 中没有可导入的译文（需要原文与译文均非空的条目）')
    return out


def read_tword_lines(content: bytes) -> list[str]:
    """读翻译 Word 的段落文本（<w:br/> 还原为换行）；去掉末尾空段
    （Word 保存常带尾部空段），中间空段保留以维持对齐。"""
    from docx import Document

    doc = Document(io.BytesIO(content))
    lines = [p.text for p in doc.paragraphs]
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


# ---- 计划（预览） ----

def build_json_plan(db, pairs_by_type: dict) -> tuple[list[dict], dict]:
    """JSON 导入计划：按原文匹配生成变更项 [{type, key, original, translated}]，
    返回 (plan, 各类型统计)。当前译文已相同的跳过（unchanged）。"""
    plan, stats = [], {}
    for t, pairs in pairs_by_type.items():
        matched = unmatched = unchanged = 0
        if t == 'dialogue' or t == 'ui':
            rows = (db.get_all_dialogues() if t == 'dialogue'
                    else db.get_all_ui_texts())
            by_orig = {}
            for r in rows:
                by_orig.setdefault(r['original_text'], []).append(r)
            for o, tr in pairs:
                hit = by_orig.get(o)
                if not hit:
                    unmatched += 1
                    continue
                for r in hit:
                    if (r['translated_text'] or '') == tr:
                        unchanged += 1
                        continue
                    plan.append({'type': t, 'key': r['id'],
                                 'original': o, 'translated': tr})
                    matched += 1
        elif t == 'names':
            by_name = {}
            for c in db.get_characters():
                by_name.setdefault(c['display_name'], []).append(c)
            for o, tr in pairs:
                hit = by_name.get(o)
                if not hit:
                    unmatched += 1
                    continue
                for c in hit:
                    if (c['cn_name'] or '') == tr:
                        unchanged += 1
                        continue
                    plan.append({'type': t, 'key': c['id'],
                                 'original': o, 'translated': tr})
                    matched += 1
        else:
            existing = {r['en_term']: r for r in db.get_glossary_rows()}
            for o, tr in pairs:
                cur = existing.get(o)
                if cur is None:
                    plan.append({'type': t, 'key': o,
                                 'original': o, 'translated': tr})
                    matched += 1  # 新增术语
                elif (cur['cn_term'] or '') == tr:
                    unchanged += 1
                else:
                    plan.append({'type': t, 'key': o,
                                 'original': o, 'translated': tr})
                    matched += 1
        stats[t] = {'matched': matched, 'unmatched': unmatched,
                    'unchanged': unchanged}
    return plan, stats


def build_tword_plan(db, lines: list[str], types: list[str],
                     flt: dict | None = None) -> tuple[list[dict], dict]:
    """翻译Word 导入计划：段落 i 对应条目 i（顺序对齐）。"""
    entries = ordered_entries(db, types, flt)
    if len(lines) != len(entries):
        raise ValueError(
            f'段落数（{len(lines)}）与条目数（{len(entries)}）不一致：'
            '导入的文件需与所选内容类型、范围同导出时完全一致')
    plan, stats = [], {}
    for e, text in zip(entries, lines):
        tr = text.strip()
        st = stats.setdefault(e['type'], {'matched': 0, 'unchanged': 0,
                                          'skipped_empty': 0})
        if not tr:
            st['skipped_empty'] += 1  # 空段不写回，但占位维持对齐
            continue
        if tr == (e['original'] or '').strip():
            st['unchanged'] += 1  # 译者未改动该行（保留原文）
            continue
        plan.append({'type': e['type'], 'key': e['key'],
                     'original': e['original'], 'translated': text})
        st['matched'] += 1
    return plan, stats


def plan_digest(kind: str, plan: list[dict]) -> str:
    """计划签名：apply 时重算比对，防止预览后数据变化错配"""
    return hashlib.sha256(json.dumps(
        [kind, plan], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


# ---- 跨项目导入（从其他项目复用已翻译文段）----

_CROSS_TYPES = ('dialogue', 'ui', 'names')  # 术语表不在范围（维护者红线）


def _has_multi_layer_evidence(db, active_layer: str) -> bool:
    """通过仓库接口判断库内是否存在多层证据（含大小写差异的非活动层）。"""
    return bool(db.has_multi_layer_evidence(active_layer))


def _row_in_active_layer(row: dict, active_layer: str, allow_empty: bool) -> bool:
    """严格区分大小写匹配活动层；仅在纯旧单层库中允许空 tl_language。"""
    lang = row.get('tl_language') or ''
    return lang == active_layer or (allow_empty and lang == '')


def _project_identity(db, project_name: str = '') -> dict:
    """生成用于摘要绑定的项目身份。"""
    getter = getattr(db, 'get_meta', None)
    name = project_name or (getter('name') if callable(getter) else '') or ''
    db_path = getattr(db, 'db_path', None)
    resolved = str(Path(db_path).resolve()) if db_path else ''
    return {'name': name, 'db_path': resolved,
            'project_id': getter('translation_project_id') if callable(getter) else '',
            'generation': getter('workspace_generation') if callable(getter) else ''}


def ensure_compatible_targets(source_db, target_db):
    """校验源项目与目标项目是否为同一目标语言（严格区分简繁与全部 41 项）。"""
    src_target = translation_targets.from_db(source_db)
    tgt_target = translation_targets.from_db(target_db)
    if src_target.locale != tgt_target.locale:
        raise ValueError(
            f'目标语言不一致：源项目为 {src_target.name}（{src_target.locale}），'
            f'当前项目为 {tgt_target.name}（{tgt_target.locale}）'
        )
    return src_target, tgt_target


def read_translated_pairs(source_db, types: list[str], *,
                          source_target=None,
                          target_locale: str | None = None) -> dict:
    """从源项目库活动层读已翻译对：{type: [(原文/显示名, 译文)]}，同 key 取最后"""
    src_target = source_target or translation_targets.from_db(source_db)
    if target_locale is not None and src_target.locale != target_locale:
        tgt_target = translation_targets.resolve(target_locale)
        raise ValueError(
            f'目标语言不一致：源项目为 {src_target.name}（{src_target.locale}），'
            f'当前项目为 {tgt_target.name}（{tgt_target.locale}）'
        )
    allow_empty = not _has_multi_layer_evidence(source_db, src_target.layer)
    out = {}
    for t in types:
        if t not in _CROSS_TYPES:
            raise ValueError('跨项目导入仅支持对话/UI/人名')
        pairs = []
        if t == 'dialogue':
            for r in source_db.get_all_dialogues():
                if not _row_in_active_layer(r, src_target.layer, allow_empty):
                    continue
                if r.get('is_translated') and (r.get('translated_text') or '').strip():
                    pairs.append((r['original_text'], r['translated_text']))
        elif t == 'ui':
            for r in source_db.get_all_ui_texts():
                if not _row_in_active_layer(r, src_target.layer, allow_empty):
                    continue
                if r.get('is_translated') and (r.get('translated_text') or '').strip():
                    pairs.append((r['original_text'], r['translated_text']))
        else:
            for c in source_db.get_characters():
                if (c.get('cn_name') or '').strip() and (c.get('display_name') or '').strip():
                    pairs.append((c['display_name'], c['cn_name']))
        latest = {}
        for o, tr in pairs:
            if o and tr:
                latest[o] = tr
        out[t] = list(latest.items())
    return out


def build_cross_project_plan(db, source_pairs: dict, types: list[str], *,
                             source_db=None,
                             source_project: str = '',
                             target_project: str = '',
                             source_target=None,
                             target_target=None) -> dict:
    """跨项目导入预览分组（不落库）。分组语义：

    - direct  自动匹配且当前未译 → 默认导入
    - conflict 自动匹配、双方译文不同 → 逐条对比选择（默认保留当前）
    - review  模糊匹配（相似但差距较大）→ 一律人工筛选
    - same    自动匹配且译文相同 → 跳过，仅计数

    每项 {type, key, original, current, incoming, score, kind}。
    """
    from text_fuzzy import match_texts

    tgt_target = target_target or translation_targets.from_db(db)
    if source_db is not None:
        src_target = source_target or translation_targets.from_db(source_db)
        if src_target.locale != tgt_target.locale:
            raise ValueError(
                f'目标语言不一致：源项目为 {src_target.name}（{src_target.locale}），'
                f'当前项目为 {tgt_target.name}（{tgt_target.locale}）'
            )
    elif source_target is not None:
        src_target = source_target
        if src_target.locale != tgt_target.locale:
            raise ValueError(
                f'目标语言不一致：源项目为 {src_target.name}（{src_target.locale}），'
                f'当前项目为 {tgt_target.name}（{tgt_target.locale}）'
            )
    else:
        src_target = tgt_target

    allow_empty = not _has_multi_layer_evidence(db, tgt_target.layer)
    direct, conflict, review = [], [], []
    same_count = {}
    digest_plan = []

    def _classify(t, key, original, current, incoming, score, kind,
                  source_original=''):
        row = {'type': t, 'key': key, 'original': original,
               'source_original': source_original or original,
               'current': current or '', 'incoming': incoming,
               'score': score, 'kind': kind}
        # current 进签名：预览后人工改过译文必须让 digest 失效
        digest_plan.append({'type': t, 'key': key, 'original': original,
                            'current': current or '', 'incoming': incoming,
                            'score': score, 'kind': kind})
        if kind == 'fuzzy':
            review.append(row)
        elif not (current or '').strip():
            direct.append(row)
        elif current.strip() == incoming.strip():
            same_count[t] = same_count.get(t, 0) + 1
        else:
            conflict.append(row)

    for t in types:
        if t not in _CROSS_TYPES:
            raise ValueError('跨项目导入仅支持对话/UI/人名')
        pairs = dict(source_pairs.get(t, []))
        if t == 'dialogue':
            targets = [{'key': r['id'], 'original': r['original_text'],
                        'translated': r.get('translated_text') or ''}
                       for r in db.get_all_dialogues()
                       if _row_in_active_layer(r, tgt_target.layer, allow_empty)]
        elif t == 'ui':
            targets = [{'key': r['id'], 'original': r['original_text'],
                        'translated': r.get('translated_text') or ''}
                       for r in db.get_all_ui_texts()
                       if _row_in_active_layer(r, tgt_target.layer, allow_empty)]
        else:
            targets = [{'key': c['id'], 'original': c.get('display_name') or '',
                        'translated': c.get('cn_name') or ''}
                       for c in db.get_characters()
                       if (c.get('display_name') or '').strip()
                       and not c.get('keep_original')]

        if t == 'names':
            # 人名是短标识：只认精确匹配，不做模糊
            for tit in targets:
                incoming = pairs.get(tit['original'])
                if incoming:
                    _classify(t, tit['key'], tit['original'],
                              tit['translated'], incoming, 1.0, 'exact')
        else:
            by_key = {tit['key']: tit for tit in targets}
            source_items = [{'key': o, 'original': o, 'translated': tr}
                            for o, tr in pairs.items()]
            matched = match_texts(targets, source_items)
            for row in matched['auto'] + matched['fuzzy']:
                tit = by_key[row['target_key']]
                _classify(t, tit['key'], tit['original'], tit['translated'],
                          row['source_translated'], row['score'], row['kind'],
                          source_original=row.get('source_original', ''))

    digest_context = {
        'source_project': (_project_identity(source_db, source_project)
                           if source_db is not None
                           else {'name': source_project, 'db_path': ''}),
        'target_project': _project_identity(db, target_project),
        'source_locale': src_target.locale,
        'target_locale': tgt_target.locale,
        'source_layer': src_target.layer,
        'target_layer': tgt_target.layer,
        'source_directory': src_target.directory,
        'target_directory': tgt_target.directory,
        'types': sorted(set(types)),
    }
    digest = plan_digest('cross_project', {
        'context': digest_context,
        'plan': sorted(digest_plan, key=lambda r: (r['type'], r['key'])),
    })
    return {'direct': direct, 'conflict': conflict, 'review': review,
            'same': same_count, 'digest': digest,
            'target': tgt_target.public(),
            'source_target': src_target.public()}


def apply_cross_project_plan(db, plan: list[dict], *,
                             target_layer: str = '',
                             allow_empty_layer: bool | None = None) -> dict:
    """跨项目导入单事务原子写回：委托仓库接口执行，仅写活动层、保护人工译文。"""
    tgt_layer = target_layer or translation_targets.from_db(db).layer
    return db.apply_cross_project_import_batch(
        plan, target_layer=tgt_layer, allow_empty_layer=allow_empty_layer,
    )


# ---- 应用（确认） ----

def apply_plan(db, plan: list[dict]) -> dict:
    """按计划写回译文，返回各类型写回条数（术语含新增）"""
    groups: dict[str, list] = {t: [] for t in EXPORT_TYPES}
    for p in plan:
        groups[p['type']].append((p['key'], p['translated']))
    counts = {}
    if groups['names']:
        db.update_cn_names_batch(groups['names'])
        counts['names'] = len(groups['names'])
    if groups['dialogue']:
        db.update_dialogues_batch(groups['dialogue'])
        counts['dialogue'] = len(groups['dialogue'])
    if groups['ui']:
        db.update_ui_texts_batch(groups['ui'])
        counts['ui'] = len(groups['ui'])
    if groups['glossary']:
        updated, inserted = db.upsert_glossary_batch(groups['glossary'])
        counts['glossary'] = updated + inserted
    return counts
