"""验证并条件保存每条结果，隔离不可用的译文。"""
from services.name_template import RESERVED, validate_result
from llm_client import RequestCancelledError


class TranslationChanged(RequestCancelledError):
    """提交后内容发生变化，停止本次发送，禁止传输层重试。"""


def commit_partial(db, filter_terms, items, request_items, content_type, eff_opts,
                   t_map: dict, t_terms: list, f_reasons: dict, r_map: dict,
                  stash_missing: bool) -> tuple[dict, int]:
    saved = {}
    for i, it in enumerate(items):
        text = t_map.get(i)
        if not text:
            continue
        try:
            request = request_items[i]
            validate_result(request, text)
            source = request.get('name_template') or ''
            if hasattr(db, 'name_templates'):
                kwargs = (
                    dict(source=source, target=text, expected_source=source)
                    if source else dict(expected_source='')
                )
            else:
                kwargs = dict(source=source, target=text) if source else {}
            text = db.save_translation_if_unchanged(
                content_type, it['id'], it.get('translated_text', ''), text, **kwargs)
        except ValueError as exc:
            t_map.pop(i, None)
            f_reasons[i] = str(exc)
            continue
        if text:
            saved[it['id']] = text
    if t_terms and eff_opts.term_extract:
        terms_filtered = filter_terms(t_terms)
        for t in terms_filtered:
            t['term_type'] = 'ui' if content_type == 'ui' else 'other'
            t['source'] = 'ai'
        if terms_filtered:
            db.add_glossary_batch(terms_filtered)
    failed_items = [
        {'id': it['id'],
         'original_text': it.get('original_text', ''),
         'character': it.get('character', ''),
         'reason': f_reasons.get(i, '模型未返回该句译文'),
         'rejected': ('' if RESERVED.search(r_map.get(i, '') or '')
                      else r_map.get(i, ''))}
        for i, it in enumerate(items) if not t_map.get(i)
    ]
    if failed_items and stash_missing:
        db.add_failed_batch(
            content_type, failed_items,
            f'批次内 {len(failed_items)}/{len(items)} 条未译出')
    return saved, len(failed_items)
