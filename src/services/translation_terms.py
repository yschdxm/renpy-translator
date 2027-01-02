"""按批次对齐上下文、角色与术语。"""
from services.name_template import effective


def translation_references(db, rows, *, include_ui=True):
    """所有项目术语归入术语表。仅对未被项目覆盖的原文补充内置 UI 参考。"""
    from services.translation_targets import ui_reference

    terms = [(r['en_term'], r['cn_term']) for r in rows]
    if not include_ui:
        return [], terms
    project_keys = {en for en, _ in terms}
    builtin = [(en, cn) for en, cn in ui_reference(db).items() if en not in project_keys]
    return builtin, terms


def format_translation_references(builtin: list[tuple[str, str]], game_terms: list[tuple[str, str]]) -> str:
    """按输入顺序格式化两类原文和译文。省略空分节，两类均为空时返回空串。"""
    sections = []
    for title, entries in (('内置 UI 字符串参考', builtin), ('术语表', game_terms)):
        if entries:
            lines = [f'【{title}】']
            lines.extend(f'  {source} → {target}' for source, target in entries)
            sections.append('\n'.join(lines))
    if not sections:
        return ''
    return '以下条目已有译文，请直接使用，不要重复提取。\n\n' + '\n\n'.join(sections)


def matched_prompt_texts(db, items: list, extra_texts=None, *, content_type: str = 'dialogue') -> tuple:
    """按批内容匹配注入（同步，在线程池中调用）

    返回 (characters_text, glossary_text)：只注入本批待译原文与前文
    上下文命中的条目（词面命中或归一化边界包含，见 prompt_match）。
    命中率 ≥95% 时回退全量注入——此时全量与匹配几乎等价，保持提示
    词稳定还能吃前缀缓存。
    P2-1：独立 UI 身份冲突项不作为人名词典命中依据，也不注入冲突角色译名。
    """
    from prompt_match import match_entries

    templates = db.name_templates() if hasattr(db, 'name_templates') else None
    all_texts = [it.get('original_text', '') for it in items]
    all_texts += [t for t in (extra_texts or []) if t]

    conflict_char_ids: set[str] = set()
    conflict_spellings: set[str] = set()
    name_texts: list[str] = []
    if content_type == 'ui' and templates is not None and hasattr(templates, 'ui_speaker_conflict_ids'):
        has_non_conflict_item = False
        for it in items:
            txt = it.get('original_text', '')
            ui_spk, ui_other = templates.ui_speaker_conflict_ids(txt)
            if ui_spk and ui_other:
                conflict_char_ids.update(ui_spk)
                conflict_char_ids.update(ui_other)
                conflict_spellings.add(txt.strip().casefold())
            else:
                has_non_conflict_item = True
                name_texts.append(txt)
        # 当本批全为冲突 UI 项时，也不从上下文里把冲突角色拉入人名对照表
        for t in (extra_texts or []):
            if not t:
                continue
            ui_spk, ui_other = templates.ui_speaker_conflict_ids(t)
            if not (ui_spk and ui_other):
                name_texts.append(t)
        # 若批内既有正常 UI 又有冲突 UI，则正常 UI 仍保留确定性人名；纯冲突批屏蔽冲突角色 ID 与冲突 AI 术语
        if has_non_conflict_item:
            conflict_char_ids.clear()
            conflict_spellings.clear()
    else:
        name_texts = list(all_texts)

    # ---- 人名表（与统一位置分析器一致：已排除普通词不带入角色译名，真实说话人走独立元数据直通） ----
    characters_text = ''
    rows = [dict(c, cn_name=effective(c)) for c in db.get_characters()]
    excluded_body_ids = (
        set(getattr(templates, 'speaker_only_ids', ()))
        | set(getattr(templates, 'anonymous_ids', ()))
        | conflict_char_ids
    ) if templates is not None else set()
    proj_lang = 'und'
    if templates is not None and getattr(templates, 'language_config', None) is not None:
        proj_lang = templates.language_config.project_language or 'und'

    # 通过统一位置分析器收集本批有效出现（auto 与 unresolved，绝不含 excluded 普通词）的角色 ID
    analyzed_active_ids: set[str] = set()
    analyzed_excluded_ids: set[str] = set()
    used_analyzer = False
    if templates is not None and hasattr(templates, 'analyze') and name_texts:
        used_analyzer = True
        kind = 'ui' if content_type == 'ui' else 'dialogue'
        # 先按完整条目上下文分析（带 file_path / label / row_key）
        analyzed_texts: set[str] = set()
        for it in items:
            txt = it.get('original_text', '')
            if not txt or txt not in name_texts:
                continue
            analyzed_texts.add(txt)
            rkey = f"{kind}-{it['id']}" if it.get('id') is not None else ''
            an = templates.analyze(
                txt, include_unknown=False, kind=kind,
                file_path=it.get('file_path', '') or '',
                label=it.get('label', '') or '',
                row_key=rkey,
            )
            for occ in an['occurrences']:
                if occ['decision'] != 'excluded':
                    analyzed_active_ids.update(occ['effective_candidates'])
                    if occ.get('auto_id'):
                        analyzed_active_ids.add(str(occ['auto_id']))
                else:
                    analyzed_excluded_ids.update(occ.get('effective_candidates') or occ.get('candidates') or ())
        for t in name_texts:
            if t in analyzed_texts:
                continue
            an = templates.analyze(t, include_unknown=False, kind=kind)
            for occ in an['occurrences']:
                if occ['decision'] != 'excluded':
                    analyzed_active_ids.update(occ['effective_candidates'])
                    if occ.get('auto_id'):
                        analyzed_active_ids.add(str(occ['auto_id']))
                else:
                    analyzed_excluded_ids.update(occ.get('effective_candidates') or occ.get('candidates') or ())

    name_entries = []
    eligible = set()   # 有可匹配条目的行号（阈值分母按行数算，不按条目数）
    for i, c in enumerate(rows):
        if c.get('is_placeholder') or not (c.get('cn_name') or '').strip():
            continue
        display = (c.get('display_name') or '').strip()
        if not display:
            continue
        # speaker_only / 匿名符号 / 纯冲突 UI 涉及角色不参与正文词面匹配，但仍保留说话人直通路径
        if str(c.get('id', '')) in excluded_body_ids:
            continue
        eligible.add(i)
        if not used_analyzer:
            name_entries.append({'i': i, 'en': display})
        # 保留原名的角色：别名也是可匹配条目（台词只提到别名时
        # 同样要注入「别名 → 别名」，否则 AI 会自行音译）
        if c.get('cn_name') == c.get('display_name'):
            name_entries.extend(
                {'i': i, 'en': a} for a in (c.get('aliases') or []) if a)
    # 本批说话人的显示名/变量直通注入（台词里没提到、或设为 speaker_only 时也必须保留真实说话人）
    var_map = db.get_variable_map()
    speaker_vars = {it.get('character') for it in items if it.get('character')}
    speakers = {var_map.get(v, '') for v in speaker_vars} | speaker_vars
    speakers.discard('')
    if eligible or speakers:
        hits: set[int] = set()
        if used_analyzer and analyzed_active_ids:
            for i in eligible:
                cid = str(rows[i].get('id', ''))
                eff_cid = templates.resolve_id(cid) if templates is not None else cid
                if cid in analyzed_active_ids or eff_cid in analyzed_active_ids:
                    hits.add(i)
        if name_entries and name_texts:
            hits.update(h['i'] for h in match_entries(name_texts, name_entries, lang=proj_lang))
        kept = [rows[i] for i in sorted(hits)]
        kept_ids = {c.get('id') for c in kept}
        speaker_meta_only: list[dict] = []
        for c in rows:
            if c.get('id') in kept_ids:
                continue
            if c.get('is_placeholder') or not (c.get('cn_name') or '').strip():
                continue
            if ((c.get('display_name') or '').strip() in speakers
                    or (c.get('variable') or '') in speaker_vars):
                cid_str = str(c.get('id', ''))
                # 第 6.2 节第 1 点：speaker_only 或正文已排除普通词的说话人走独立元数据，不混入正文强译人名表
                if cid_str in excluded_body_ids or cid_str in analyzed_excluded_ids:
                    speaker_meta_only.append(c)
                else:
                    kept.append(c)
                    kept_ids.add(c.get('id'))
        has_exclusions = bool(excluded_body_ids or analyzed_excluded_ids)
        if not has_exclusions and eligible and len(kept) >= len(eligible) * 0.95:
            characters_text = db.get_characters_for_prompt()
        else:
            lines = []
            if kept:
                lines.append("人名对照表（翻译时请使用以下译名，保持一致性）：")
                for c in kept:
                    lines.append(f"  {c['display_name']} → {c['cn_name']}")
                    if c.get('cn_name') == c.get('display_name'):
                        lines.extend(f"  {a} → {a}"
                                     for a in (c.get('aliases') or []) if a)
            if speaker_meta_only:
                lines.append("本批说话人元数据（仅作说话人身份与语气参考，正文中出现的普通词请按语境自然翻译，不要强行套用）：")
                for c in speaker_meta_only:
                    lines.append(f"  说话人：{c['display_name']} → {c['cn_name']}")
            characters_text = "\n".join(lines)

    # ---- UI 字符串与术语表按当前批有效语言作用域过滤，分别注入 ----
    glossary_text = ''
    db_rows = db.get_glossary_rows_for_prompt()
    # 计算本批各行有效源语言集合（供术语表 source_lang 隔离与 match_entries 语言感知匹配）
    from services.name_matching.resources import base_language as _base_lang
    batch_langs: set[str] = set()
    lc = getattr(templates, 'language_config', None) if templates is not None else None
    if lc is not None:
        kind = 'ui' if content_type == 'ui' else 'dialogue'
        for it in items:
            txt = it.get('original_text', '')
            if not txt:
                continue
            rkey = f"{kind}-{it['id']}" if it.get('id') is not None else ''
            el, _ = lc.resolve(
                txt, kind=kind,
                file_path=it.get('file_path', '') or '',
                label=it.get('label', '') or '',
                row_key=rkey,
            )
            if el and el != 'und':
                batch_langs.add(_base_lang(el))
    eff_match_lang = next(iter(batch_langs)) if len(batch_langs) == 1 else proj_lang
    # P2-2 & P3-1：纯冲突 UI 批过滤与冲突姓名完全匹配的未确认 AI/自动提取术语（保留手工新增与人工校正后的术语）；
    # 同时执行第 6.2 节第 4 点语言作用域隔离（避免西语 pan 与英语 pan 跨语种串用）
    filtered_glossary = False
    filtered_db_rows = []
    for r in db_rows:
        r_lang = _base_lang(r.get('source_lang') or '')
        if r_lang != 'und' and batch_langs and r_lang not in batch_langs:
            filtered_glossary = True
            continue
        src = (r.get('source') or '').strip().lower()
        is_user_maintained = bool(r.get('user_confirmed')) or src == 'manual'
        if (conflict_spellings
                and r['en_term'].strip().casefold() in conflict_spellings
                and not is_user_maintained
                and src in ('ai', 'auto', '')):
            filtered_glossary = True
            continue
        filtered_db_rows.append(r)
    builtin, game_terms = translation_references(db, filtered_db_rows)
    all_entries = [
        {'builtin': is_builtin, 'en': en, 'cn': cn}
        for is_builtin, entries in ((True, builtin), (False, game_terms))
        for en, cn in entries
    ]
    hits = match_entries(all_texts, all_entries, lang=eff_match_lang)
    if not filtered_glossary and all_entries and len(hits) >= len(all_entries) * 0.95:
        glossary_text = db.get_glossary_for_prompt()
    elif hits:
        glossary_text = format_translation_references(
            [(h['en'], h['cn']) for h in hits if h['builtin']],
            [(h['en'], h['cn']) for h in hits if not h['builtin']],
        )

    return characters_text, glossary_text
