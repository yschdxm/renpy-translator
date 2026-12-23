"""组织请求所需的上下文、名称模板与提示词预算。"""
import asyncio
import math

from llm_client import run_in_executor_with_context

from token_budget import (
    RUNTIME_TRACKER, count_tokens, estimate_messages_tokens,
    estimate_safety_margin_ratio, trim_context_to_budget,
)


async def prepare_request(service, items, content_type, eff_opts):
    loop = asyncio.get_running_loop()
    # 批内角色特征汇总（仅对话；轻量模式只注入「翻译建议」）
    character_profiles = ""
    if content_type == 'dialogue' and eff_opts.character_profile != 'off':
        chars = sorted({it.get('character', '') for it in items if it.get('character')})
        only_keys = ('翻译建议',) if eff_opts.character_profile == 'advice_only' else None
        if chars:
            character_profiles = await loop.run_in_executor(
                None, lambda: service._format_character_profiles(
                    chars, service.db.get_profile, only_keys=only_keys)
            )

    style_guide = ''
    if eff_opts.style_guide:
        style_guide = await loop.run_in_executor(None, service._get_style_guide)

    # 前文上下文：移除隐藏 8 条上限，先按项目设定 context_lines 读取，再按真实剩余预算裁减（优先保留最近行）
    context_before = []
    if eff_opts.context and eff_opts.context_lines > 0:
        first_id = items[0]['id']
        req_lines = int(eff_opts.context_lines)

        def _get_context():
            return service.db.get_dialogue_context(first_id, content_type, count=req_lines)

        context_before, _ = await loop.run_in_executor(None, _get_context)
        if context_before:
            batch_ids = {it.get('id') for it in items if it.get('id') is not None}
            seen_ctx_ids = set()
            deduped_ctx = []
            for row in context_before:
                rid = row.get('id')
                if rid is not None:
                    if rid in batch_ids or rid in seen_ctx_ids:
                        continue
                    seen_ctx_ids.add(rid)
                deduped_ctx.append(row)
            context_before = deduped_ctx

    # 术语表 + 人名表：按批内容（含上下文行）匹配注入
    names_text = glossary_text = ''
    if eff_opts.glossary or eff_opts.names:
        def _match():
            extra = [r.get('original_text', '') for r in context_before]
            nt, gt = service._matched_prompt_texts(items, extra, content_type=content_type)
            return (nt if eff_opts.names else ''), (gt if eff_opts.glossary else '')
        names_text, glossary_text = await loop.run_in_executor(None, _match)

    request_items = items
    if hasattr(service.db, 'name_templates'):
        templates = await loop.run_in_executor(None, service.db.name_templates)
        approved = await loop.run_in_executor(
            None, service.db.approved_names, content_type, [it['id'] for it in items])
        request_items, names_text = templates.prepare(
            items, names_text, approved, content_type=content_type)

    # 按真实提示词 + 输出预留检查并按需裁减可选上下文（优先保留离批首最近的参考行）
    if context_before and service.max_context_tokens:
        def _fit_context():
            from prompts import (
                build_batch_user_prompt, build_system_prompt, build_ui_system_prompt,
            )
            from translator import _submit_translations_tools
            sys_p = (
                build_ui_system_prompt(glossary_text, style_guide=style_guide, characters_text=names_text)
                if content_type == 'ui'
                else build_system_prompt(glossary_text, character_profiles, style_guide, names_text)
            )
            base_user = build_batch_user_prompt(request_items, None, content_type)
            base_in = estimate_messages_tokens(
                [{"role": "system", "content": sys_p}, {"role": "user", "content": base_user}],
                tools=_submit_translations_tools(),
            )
            src_tok = sum(count_tokens(it.get('original_text', '')) for it in request_items)
            if service._is_independent_output():
                out_reserve = 0
            else:
                model_key, thinking = service._model_tracker_key()
                limits = RUNTIME_TRACKER.current_limits(model_key, content_type, thinking)
                by_ratio = int(math.ceil(src_tok * limits['output_ratio'])) + 300
                p85_item = limits['output_per_item_p85']
                by_item = int(math.ceil(len(request_items) * p85_item)) + 64 if p85_item > 0 else 0
                est_out = max(by_ratio, by_item)
                out_reserve = min(service.max_tokens or 10**9, est_out)
            margin = max(256, int(math.ceil(base_in * estimate_safety_margin_ratio())))
            avail_ctx = service.max_context_tokens - base_in - out_reserve - margin
            return trim_context_to_budget(
                context_before, available_tokens=avail_ctx, prefer_recent=True)

        context_before = await run_in_executor_with_context(loop, None, _fit_context)
    return request_items, names_text, glossary_text, character_profiles, style_guide, context_before
