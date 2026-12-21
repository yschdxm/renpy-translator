"""动态批次预算。仅规划候选条目，不发送也不写入。"""
import asyncio
from typing import Optional

from token_budget import (RUNTIME_TRACKER, SingleItemOverflowError, count_tokens,
                          estimate_messages_tokens, plan_dynamic_batch)


def estimate_fixed_tokens(service, content_type: str, opts) -> int:
    from prompts import build_system_prompt, build_ui_system_prompt
    from translator import _submit_translations_tools
    style_guide = service._get_style_guide() if opts.style_guide else ''
    # 粗估静态系统模板 + 风格指南 + 工具 schema（术语/人名按批匹配在估算中留保守余量）
    base_sys = (
        build_ui_system_prompt('', style_guide=style_guide)
        if content_type == 'ui'
        else build_system_prompt('', '', style_guide=style_guide)
    )
    base_tokens = estimate_messages_tokens(
        [{"role": "system", "content": base_sys}],
        tools=_submit_translations_tools(),
    )
    # 预留少量术语/人名匹配与前文空间（真正发送时按批实测再精准裁减可选上下文）
    extra_budget = 0
    if opts.glossary or opts.names:
        full_dict = count_tokens(service._get_glossary_text())
        extra_budget += min(full_dict, max(256, int(service.max_context_tokens * 0.15)))
    if opts.context and opts.context_lines > 0:
        extra_budget += min(opts.context_lines * 45, max(160, int(service.max_context_tokens * 0.1)))
    return base_tokens + extra_budget

async def plan_next_batch(service, remaining_items: list, content_type: str,
                          *, opts=None, hard_item_cap: Optional[int] = None,
                          tracker=None) -> list:
    """基于当前真实配置容量与运行时消耗统计，动态规划下一批待译条目。"""
    if not remaining_items:
        return []
    loop = asyncio.get_event_loop()

    def _plan():
        eff_opts = opts if opts is not None else service._load_options()
        fixed_tokens = service._estimate_batch_fixed_tokens(content_type, eff_opts)
        profile_cache: dict[str, int] = {}
        only_keys = ('翻译建议',) if eff_opts.character_profile == 'advice_only' else None

        def _item_tokens(it: dict) -> int:
            orig = it.get('original_text', '') or ''
            char = it.get('character', '') or ''
            hint = it.get('context_hint', '') or it.get('hint', '') or ''
            label = (it.get('label', '') or '') if content_type == 'dialogue' else ''
            return (
                count_tokens(orig)
                + (count_tokens(char) + 4 if char else 0)
                + (count_tokens(hint) + 4 if hint else 0)
                + (count_tokens(label) + 3 if label else 0)
                + 12  # JSON 键与引号开销
            )

        def _profile_tokens(it: dict, seen: set) -> int:
            if content_type != 'dialogue' or eff_opts.character_profile == 'off':
                return 0
            char = it.get('character', '') or ''
            if not char or char in seen:
                return 0
            seen.add(char)
            if char not in profile_cache:
                text = service._format_character_profiles(
                    [char], service.db.get_profile, only_keys=only_keys)
                profile_cache[char] = count_tokens(text) + 4 if text else 0
            return profile_cache[char]

        def _boundary(it: dict):
            if content_type == 'dialogue':
                return (it.get('file_path', '') or '', it.get('label', '') or '')
            return it.get('file_path', '') or ''

        model_key, thinking = service._model_tracker_key()
        try:
            return plan_dynamic_batch(
                remaining_items,
                window_tokens=service.max_context_tokens,
                max_output_tokens=service.max_tokens,
                fixed_tokens=fixed_tokens,
                item_tokens_fn=_item_tokens,
                profile_tokens_fn=_profile_tokens,
                boundary_key_fn=_boundary,
                stage=content_type,
                model_key=model_key,
                thinking=thinking,
                independent_output=service._is_independent_output(),
                tracker=tracker or RUNTIME_TRACKER,
                hard_item_cap=hard_item_cap,
            )
        except SingleItemOverflowError:
            # 单条超限时先剥离全部可选上下文预算（保留必需指令与待译原文）再检一次
            from prompts import build_system_prompt, build_ui_system_prompt
            from translator import _submit_translations_tools
            min_sys = (
                build_ui_system_prompt('') if content_type == 'ui'
                else build_system_prompt('')
            )
            min_fixed = estimate_messages_tokens(
                [{"role": "system", "content": min_sys}],
                tools=_submit_translations_tools(),
            )
            return plan_dynamic_batch(
                remaining_items[:1],
                window_tokens=service.max_context_tokens,
                max_output_tokens=service.max_tokens,
                fixed_tokens=min_fixed,
                item_tokens_fn=_item_tokens,
                stage=content_type,
                model_key=model_key,
                thinking=thinking,
                independent_output=service._is_independent_output(),
                tracker=tracker or RUNTIME_TRACKER,
                hard_item_cap=1,
            )

    return await loop.run_in_executor(None, _plan)
