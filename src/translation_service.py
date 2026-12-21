"""统一翻译调度服务

单句翻译、批量翻译共用同一套逻辑。
翻译结果立即写入 SQLite。
翻译后自动提取新术语。
"""

import asyncio
import uuid
import time
from typing import Optional, Callable
from concurrent.futures import ThreadPoolExecutor

from config_manager import is_independent_output_limit
from llm_client import (
    ContextLengthError, OutputTruncatedError, RequestCancelledError,
    RetryExhaustedError, StreamInterruptedError, get_request_context,
    run_in_executor_with_context, run_with_request_context,
)
from services.name_template import RESERVED, clean_terms, effective, validate_result
from translator import AITranslator, BatchSplitRequired, FatalAPIError
from token_budget import (
    RUNTIME_TRACKER, SingleItemOverflowError, TokenBudget, count_tokens,
    estimate_messages_tokens, plan_dynamic_batch, trim_context_to_budget,
)
from database import ProjectDatabase
from logger import TranslationLogger


class TranslationService:
    """统一翻译调度服务"""

    def __init__(self, translator: AITranslator, db: ProjectDatabase,
                 logger: TranslationLogger, max_concurrent: int = 5,
                 max_context_k: Optional[int] = None, max_tokens: Optional[int] = None,
                 batch_lines: int = 100, max_context_tokens: Optional[int] = None):
        self.translator = translator
        self.db = db
        self.logger = logger
        self.max_concurrent = max_concurrent
        if max_context_tokens is not None:
            self.max_context_tokens = int(max_context_tokens)
        elif max_context_k is not None:
            self.max_context_tokens = int(max_context_k) * 1024
        else:
            cfg_ctx = getattr(getattr(translator, 'config', None), 'max_context', None)
            self.max_context_tokens = int(cfg_ctx) if cfg_ctx else 8192
        self.max_tokens = max_tokens
        self.batch_lines = batch_lines
        # 可选：每次批量翻译前拉取最新模型配置的回调
        # 返回 (max_context_tokens, max_tokens) 或旧版 3 元组
        self.config_provider: Optional[Callable] = None
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._cancel_event = asyncio.Event()
        self._running = False
        self._executor = ThreadPoolExecutor(max_workers=max_concurrent)
        self._closed = False

    @property
    def max_context_k(self) -> int:
        return max(1, self.max_context_tokens // 1024)

    @max_context_k.setter
    def max_context_k(self, value: int):
        if value is not None:
            self.max_context_tokens = int(value) * 1024

    def set_model_config(self, max_context_k: Optional[int] = None,
                         max_tokens: Optional[int] = None,
                         batch_lines: Optional[int] = None,
                         max_context_tokens: Optional[int] = None):
        """设置模型配置"""
        if max_context_tokens is not None:
            self.max_context_tokens = int(max_context_tokens)
        elif max_context_k is not None:
            self.max_context_tokens = int(max_context_k) * 1024
        self.max_tokens = max_tokens
        if batch_lines is not None:
            self.batch_lines = batch_lines

    def close(self):
        """关闭内部线程池。

        项目关闭/切换时由 state 调用；不 shutdown 的话 ThreadPoolExecutor
        线程只能靠 GC 回收，反复开关项目会持续累积线程。
        """
        self._closed = True
        self._executor.shutdown(wait=False)

    def _check_open(self):
        """executor 关闭后继续翻译是全局不可恢复错误（项目切换/服务停止
        后旧任务仍在跑）——必须当中止任务的致命错误抛出，否则后续每批
        都炸 'cannot schedule new futures after shutdown'，把全部剩余条目
        暂存成垃圾失败记录（实测 57,952 条）"""
        if self._closed:
            raise FatalAPIError(
                503,
                '翻译服务已关闭（项目切换或服务停止）。请重新启动翻译，'
                '未翻译条目会自动拾起。')

    def _calc_context_count(self, glossary_text: str = "", character_profile: str = "",
                            requested_lines: Optional[int] = None) -> int:
        """根据模型上下文能力和提示词实际大小动态计算上下文行数

        优先采用项目级 translate_options.context_lines；可用空间不足时按预算裁减。
        """
        if requested_lines is None:
            requested_lines = getattr(self.translator.config, 'context_lines', 3)
        requested = max(0, int(requested_lines or 0))
        if requested == 0:
            return 0
        return TokenBudget(self.max_context_tokens).context_line_count(
            glossary_tokens=count_tokens(glossary_text),
            profile_tokens=count_tokens(character_profile),
            min_lines=0, max_lines=requested,
        )

    @property
    def is_running(self) -> bool:
        return self._running

    def _get_glossary_text(self) -> str:
        """获取术语表 + 人名表提示词文本（同步，在线程池中调用）

        全量注入（人名翻译的风格锚点与分批预算估算仍用它）；
        对话/UI 批翻译走 _matched_prompt_texts 按批匹配注入。
        """
        glossary = self.db.get_glossary_for_prompt()
        characters = self.db.get_characters_for_prompt()
        parts = []
        if characters:
            parts.append(characters)
        if glossary:
            parts.append(glossary)
        return "\n\n".join(parts) if parts else ""

    def _matched_prompt_texts(self, items: list, extra_texts=None, *, content_type: str = 'dialogue') -> tuple:
        """按批内容匹配注入（同步，在线程池中调用）

        返回 (characters_text, glossary_text)：只注入本批待译原文与前文
        上下文命中的条目（词面命中或归一化边界包含，见 prompt_match）。
        命中率 ≥95% 时回退全量注入——此时全量与匹配几乎等价，保持提示
        词稳定还能吃前缀缓存。
        P2-1：独立 UI 身份冲突项不作为人名词典命中依据，也不注入冲突角色译名。
        """
        from prompt_match import match_entries

        templates = self.db.name_templates() if hasattr(self.db, 'name_templates') else None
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
        rows = [dict(c, cn_name=effective(c)) for c in self.db.get_characters()]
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
        var_map = self.db.get_variable_map()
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
                characters_text = self.db.get_characters_for_prompt()
            else:
                lines = []
                if kept:
                    lines.append("人名对照表（翻译时请使用以下中文名，保持一致性）：")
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

        # ---- 术语表（静态 UI 参考译表 + 库内词条，按当前批有效语言作用域过滤，同格式分节） ----
        glossary_text = ''
        db_rows = self.db.get_glossary_rows_for_prompt()
        # 静态表已有的英文不重复注入（静态条目随后统一进 UI 分节）
        static_keys = set(self.db.UI_GLOSSARY)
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
            if r['en_term'] in static_keys:
                continue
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
        all_entries = (
            [{'ui': True, 'en': en, 'cn': cn} for en, cn in self.db.UI_GLOSSARY.items()]
            + [{'ui': r.get('term_type') == 'ui', 'en': r['en_term'], 'cn': r['cn_term']}
               for r in filtered_db_rows])
        hits = match_entries(all_texts, all_entries, lang=eff_match_lang)
        if not filtered_glossary and all_entries and len(hits) >= len(all_entries) * 0.95:
            glossary_text = self.db.get_glossary_for_prompt()
        elif hits:
            ui_hits = [h for h in hits if h['ui']]
            game_hits = [h for h in hits if not h['ui']]
            lines = ["已有术语表（以下术语已有翻译，请直接使用，不要重复提取）："]
            lines.append("")
            lines.append("【UI/菜单文字】")
            for h in ui_hits:
                lines.append(f"  {h['en']} → {h['cn']}")
            if game_hits:
                lines.append("")
                lines.append("【游戏术语】")
                for h in game_hits:
                    lines.append(f"  {h['en']} → {h['cn']}")
            glossary_text = "\n".join(lines)

        return characters_text, glossary_text

    def _filter_extracted_terms(self, terms: list) -> list:
        """过滤 AI 提取的术语：清除保留标记，并按大小写归一化禁止将存在 UI 身份冲突的角色名写入通用术语表。"""
        cleaned = clean_terms(terms)
        if not cleaned or not hasattr(self.db, 'name_templates'):
            return cleaned
        tpl = self.db.name_templates()
        conflict_cf = getattr(tpl, 'ui_conflict_spellings_cf', None)
        if not conflict_cf and not hasattr(tpl, 'ui_speaker_conflict_ids'):
            return cleaned
        kept = []
        for t in cleaned:
            en = (t.get('en_term') or '').strip() if isinstance(t, dict) else ''
            if en:
                if conflict_cf and en.casefold() in conflict_cf:
                    continue
                if hasattr(tpl, 'ui_speaker_conflict_ids'):
                    u_spk, u_oth = tpl.ui_speaker_conflict_ids(en)
                    if u_spk and u_oth:
                        continue
            kept.append(t)
        return kept

    async def _run_sub_batches(
        self,
        sub_groups: list[list[dict]],
        content_type: str,
        *,
        stash_on_failure: bool,
        opts,
        split_depth: int,
        attempt_budget: Optional[list],
        tracker,
        initial_saved: Optional[dict] = None,
        exhaust_reason: str = '',
        check_budget: bool = False,
    ) -> dict:
        """顺序执行拆分子批，统一处理断流/重试耗尽/主动取消，合并已保存结果并暂存未执行子批。"""
        loop = asyncio.get_event_loop()
        saved_now = dict(initial_saved or {})
        for sub_idx, sub in enumerate(sub_groups):
            if check_budget and attempt_budget is not None and attempt_budget[0] <= 0:
                if stash_on_failure:
                    await loop.run_in_executor(
                        None,
                        lambda _s=sub: self.db.add_failed_batch(
                            content_type,
                            [{'id': it['id'], 'original_text': it.get('original_text', ''),
                              'character': it.get('character', ''),
                              'reason': f'拆批尝试次数耗尽：{exhaust_reason}'} for it in _s],
                            f'拆批耗尽 {len(_s)} 条'),
                    )
                continue
            try:
                sub_res = await self.translate_batch(
                    sub, content_type, stash_on_failure=stash_on_failure,
                    opts=opts, _split_depth=split_depth,
                    _attempt_budget=attempt_budget, tracker=tracker,
                )
            except (StreamInterruptedError, RetryExhaustedError) as sub_int:
                # 合并父批/已完成子批的成功结果与当前中断子批的有效结果，并仅暂存未执行的后续子批
                combined_saved = dict(saved_now)
                sub_saved = getattr(sub_int, 'saved_results', None) or {}
                combined_saved.update(sub_saved)
                sub_int.saved_results = combined_saved
                unrun = [it for later in sub_groups[sub_idx + 1:] for it in later]
                if stash_on_failure and unrun:
                    unrun_reason = f'拆批前序子批中断，后续子批未执行：{sub_int}'
                    await loop.run_in_executor(
                        None,
                        lambda _u=unrun, _r=unrun_reason: self.db.add_failed_batch(
                            content_type,
                            [{'id': it['id'], 'original_text': it.get('original_text', ''),
                              'character': it.get('character', ''),
                              'reason': _r} for it in _u],
                            f'拆批未执行 {len(_u)} 条'),
                    )
                raise
            except RequestCancelledError as sub_cancel:
                # 主动取消：合并累计已保存结果继续向上传递，未执行项不记为模型失败
                combined_saved = dict(saved_now)
                sub_saved = getattr(sub_cancel, 'saved_results', None) or {}
                combined_saved.update(sub_saved)
                sub_cancel.saved_results = combined_saved
                raise
            saved_now.update(sub_res)
        return saved_now

    def _get_style_guide(self) -> str:
        """获取作品风格指南（同步，在线程池中调用）"""
        return self.db.get_meta('style_guide')

    # 角色特征注入优先级：语气相关的排前面，其余截断避免稀释
    _PROFILE_PRIORITY = ['说话风格', '翻译建议', '口癖', '称谓', '语气']
    _PROFILE_FIELD_MAX = 300  # 非优先字段的最大字符数

    def _load_options(self):
        """读项目翻译模式选项（同步，调用方放 executor）"""
        from translate_options import parse_options
        return parse_options(self.db.get_meta('translate_options'))

    @classmethod
    def _format_character_profiles(cls, chars: list, get_profile,
                                   only_keys=None) -> str:
        """汇总批内角色特征，按语气相关度排序注入

        only_keys 非空时只保留键名含其一的字段（轻量模式只留「翻译建议」）。
        """
        parts = []
        for c in chars:
            profile = get_profile(c)
            if not profile:
                continue
            priority, rest = [], []
            for k, v in profile.items():
                if not v:
                    continue
                if only_keys and not any(p in k for p in only_keys):
                    continue
                line = f"- {k}：{v}"
                if any(p in k for p in cls._PROFILE_PRIORITY):
                    priority.append(line)
                else:
                    rest.append(line[:cls._PROFILE_FIELD_MAX])
            lines = priority + rest
            if not lines:
                continue
            parts.append(f"[{c}] 人物特征：\n" + "\n".join(lines))
        return "\n\n".join(parts)

    # ===== 批次翻译 =====

    def group_into_batches(self, items: list, glossary_tokens: int = 0,
                           profile_tokens: int = 0,
                           profile_tokens_by_character: Optional[dict[str, int]] = None) -> list:
        """按句数与 token 双重上限分组

        1. 每批最多 batch_lines 句（模型配置）
        2. 整体输入（含提示词）+ 估算输出（批原文 × 1.2 + 300）≤ 上下文窗口
        3. 估算输出 ≤ 模型声明 max_tokens

        角色资料按候选批次内的不同角色累加，不能给每批扣除全项目角色资料。
        profile_tokens 保留给固定的额外资料；角色映射中的值含段落分隔开销。
        """
        token_budget = TokenBudget(self.max_context_tokens)
        profiles = profile_tokens_by_character or {}

        def source_budget(profile_size):
            return token_budget.batch_src_token_budget(
                glossary_tokens=glossary_tokens,
                profile_tokens=profile_size,
                declared_max_tokens=self.max_tokens or 0,
            )

        batches, current, used = [], [], 0
        current_chars = set()
        current_profile_tokens = profile_tokens
        for item in items:
            char = item.get('character', '')
            # 编号 + [角色] 标记 + 格式开销
            line_tokens = count_tokens(item.get('original_text', '')) \
                + (count_tokens(char) + 2 if char else 0) + 4
            added_profile_tokens = profiles.get(char, 0) if char not in current_chars else 0
            if current and (len(current) >= self.batch_lines
                            or used + line_tokens > source_budget(
                                current_profile_tokens + added_profile_tokens)):
                batches.append(current)
                current, used = [], 0
                current_chars = set()
                current_profile_tokens = profile_tokens
                added_profile_tokens = profiles.get(char, 0)
            current.append(item)
            used += line_tokens
            current_chars.add(char)
            current_profile_tokens += added_profile_tokens
        if current:
            batches.append(current)
        return batches

    async def prepare_batches(self, items: list, content_type: str) -> list:
        """读取术语表与角色特征后按实测 token 预算分组

        每次批量翻译前通过 config_provider 拉取最新模型配置，
        配置面板保存后无需重新打开项目即可生效。
        """
        loop = asyncio.get_event_loop()
        if self.config_provider:
            cfg = await loop.run_in_executor(None, self.config_provider)
            if cfg:
                if len(cfg) == 2:
                    ctx_tok, self.max_tokens = cfg
                    if ctx_tok:
                        self.max_context_tokens = int(ctx_tok)
                else:
                    ctx_k, self.max_tokens, self.batch_lines = cfg
                    if ctx_k:
                        self.max_context_tokens = int(ctx_k) * 1024
        def prepare():
            opts = self._load_options()
            glossary_tokens = 0
            if opts.glossary:
                glossary_tokens += count_tokens(self._get_glossary_text())
            if opts.style_guide:
                glossary_tokens += count_tokens(self._get_style_guide())
            profiles = {}
            if content_type == 'dialogue' and opts.character_profile != 'off':
                only_keys = ('翻译建议',) if opts.character_profile == 'advice_only' else None
                chars = {it.get('character', '') for it in items if it.get('character')}
                for char in chars:
                    text = self._format_character_profiles(
                        [char], self.db.get_profile, only_keys=only_keys)
                    profiles[char] = count_tokens(text) + 2 if text else 0
            return self.group_into_batches(
                items, glossary_tokens, profile_tokens_by_character=profiles)

        # 大项目分词与分组也放在线程池，避免准备阶段阻塞 API 事件循环。
        return await loop.run_in_executor(None, prepare)

    # 二分拆批硬边界：防止异常场景无限递归
    MAX_SPLIT_DEPTH = 4
    MAX_SPLIT_ATTEMPTS = 8

    def _model_tracker_key(self) -> tuple[str, str]:
        cfg = getattr(self.translator, 'config', None)
        name = getattr(cfg, 'config_name', '') or getattr(cfg, 'api_base', '') or 'default'
        model = getattr(cfg, 'model', '') or 'default'
        thinking = getattr(cfg, 'thinking', 'default') or 'default'
        return f'{name}:{model}', thinking

    def _is_independent_output(self) -> bool:
        cfg = getattr(self.translator, 'config', None)
        return is_independent_output_limit(
            getattr(cfg, 'provider', '') or '',
            getattr(cfg, 'api_base', '') or '',
        )

    def _estimate_batch_fixed_tokens(self, content_type: str, opts) -> int:
        from prompts import build_system_prompt, build_ui_system_prompt
        from translator import _submit_translations_tools
        style_guide = self._get_style_guide() if opts.style_guide else ''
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
            full_dict = count_tokens(self._get_glossary_text())
            extra_budget += min(full_dict, max(256, int(self.max_context_tokens * 0.15)))
        if opts.context and opts.context_lines > 0:
            extra_budget += min(opts.context_lines * 45, max(160, int(self.max_context_tokens * 0.1)))
        return base_tokens + extra_budget

    async def plan_next_batch(self, remaining_items: list, content_type: str,
                              *, opts=None, hard_item_cap: Optional[int] = None,
                              tracker=None) -> list:
        """基于当前真实配置容量与运行时消耗统计，动态规划下一批待译条目。"""
        if not remaining_items:
            return []
        loop = asyncio.get_event_loop()

        def _plan():
            eff_opts = opts if opts is not None else self._load_options()
            fixed_tokens = self._estimate_batch_fixed_tokens(content_type, eff_opts)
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
                    text = self._format_character_profiles(
                        [char], self.db.get_profile, only_keys=only_keys)
                    profile_cache[char] = count_tokens(text) + 4 if text else 0
                return profile_cache[char]

            def _boundary(it: dict):
                if content_type == 'dialogue':
                    return (it.get('file_path', '') or '', it.get('label', '') or '')
                return it.get('file_path', '') or ''

            model_key, thinking = self._model_tracker_key()
            try:
                return plan_dynamic_batch(
                    remaining_items,
                    window_tokens=self.max_context_tokens,
                    max_output_tokens=self.max_tokens,
                    fixed_tokens=fixed_tokens,
                    item_tokens_fn=_item_tokens,
                    profile_tokens_fn=_profile_tokens,
                    boundary_key_fn=_boundary,
                    stage=content_type,
                    model_key=model_key,
                    thinking=thinking,
                    independent_output=self._is_independent_output(),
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
                    window_tokens=self.max_context_tokens,
                    max_output_tokens=self.max_tokens,
                    fixed_tokens=min_fixed,
                    item_tokens_fn=_item_tokens,
                    stage=content_type,
                    model_key=model_key,
                    thinking=thinking,
                    independent_output=self._is_independent_output(),
                    tracker=tracker or RUNTIME_TRACKER,
                    hard_item_cap=1,
                )

        return await loop.run_in_executor(None, _plan)

    async def translate_batch(self, items: list, content_type: str,
                              stash_on_failure: bool = True,
                              *, opts=None, _split_depth: int = 0,
                              _attempt_budget: Optional[list] = None,
                              tracker=None) -> dict:
        """批次翻译一组条目（支持可选上下文动态裁减、截断/超限二分拆批与按项落库）。

        能匹配的译文直接入库；未匹配/存疑的条目在 stash_on_failure=True 时
        逐条暂存到 failed_batches 表，False 时仅从返回 dict 中缺席。
        FatalAPIError / RequestCancelledError / StreamInterruptedError 原样上抛。
        """
        if not items:
            return {}
        self._check_open()
        loop = asyncio.get_event_loop()
        if _attempt_budget is None:
            _attempt_budget = [self.MAX_SPLIT_ATTEMPTS]
        rt = tracker or RUNTIME_TRACKER

        # 翻译模式开关：若任务启动时已冻结 opts 则直接复用，否则从 DB 读取
        eff_opts = opts if opts is not None else await loop.run_in_executor(None, self._load_options)

        # P2-1：混合 UI 批次若同时包含“独立 UI 身份冲突项”与正常 UI 项，自动拆分单独处理，
        # 既保证正常项的确定性人名注入，又防止同批人名对照表污染冲突 UI 项。
        if content_type == 'ui' and len(items) > 1 and hasattr(self.db, 'name_templates'):
            def _split_ui_conflicts():
                tpl = self.db.name_templates()
                if not hasattr(tpl, 'ui_speaker_conflict_ids'):
                    return None
                conf, norm = [], []
                for it in items:
                    u_spk, u_oth = tpl.ui_speaker_conflict_ids(it.get('original_text', ''))
                    if u_spk and u_oth:
                        conf.append(it)
                    else:
                        norm.append(it)
                if conf and norm:
                    return norm, conf
                return None
            split_pair = await loop.run_in_executor(None, _split_ui_conflicts)
            if split_pair is not None:
                norm_items, conf_items = split_pair
                return await self._run_sub_batches(
                    [norm_items, conf_items],
                    content_type,
                    stash_on_failure=stash_on_failure,
                    opts=eff_opts,
                    split_depth=_split_depth,
                    attempt_budget=None,
                    tracker=rt,
                )

        # 批内角色特征汇总（仅对话；轻量模式只注入「翻译建议」）
        character_profiles = ""
        if content_type == 'dialogue' and eff_opts.character_profile != 'off':
            chars = sorted({it.get('character', '') for it in items if it.get('character')})
            only_keys = ('翻译建议',) if eff_opts.character_profile == 'advice_only' else None
            if chars:
                character_profiles = await loop.run_in_executor(
                    None, lambda: self._format_character_profiles(
                        chars, self.db.get_profile, only_keys=only_keys)
                )

        style_guide = ''
        if eff_opts.style_guide:
            style_guide = await loop.run_in_executor(None, self._get_style_guide)

        # 前文上下文：移除隐藏 8 条上限，先按项目设定 context_lines 读取，再按真实剩余预算裁减（优先保留最近行）
        context_before = []
        if eff_opts.context and eff_opts.context_lines > 0:
            first_id = items[0]['id']
            req_lines = int(eff_opts.context_lines)

            def _get_context():
                return self.db.get_dialogue_context(first_id, content_type, count=req_lines)

            context_before, _ = await loop.run_in_executor(None, _get_context)

        # 术语表 + 人名表：按批内容（含上下文行）匹配注入
        names_text = glossary_text = ''
        if eff_opts.glossary or eff_opts.names:
            def _match():
                extra = [r.get('original_text', '') for r in context_before]
                nt, gt = self._matched_prompt_texts(items, extra, content_type=content_type)
                return (nt if eff_opts.names else ''), (gt if eff_opts.glossary else '')
            names_text, glossary_text = await loop.run_in_executor(None, _match)

        request_items = items
        if hasattr(self.db, 'name_templates'):
            templates = await loop.run_in_executor(None, self.db.name_templates)
            approved = await loop.run_in_executor(
                None, self.db.approved_names, content_type, [it['id'] for it in items])
            request_items, names_text = templates.prepare(
                items, names_text, approved, content_type=content_type)

        # 按真实提示词 + 输出预留检查并按需裁减可选上下文（优先保留离批首最近的参考行）
        if context_before and self.max_context_tokens:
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
                out_reserve = 0 if self._is_independent_output() else (
                    min(self.max_tokens or 10**9, int(src_tok * 1.35) + 300)
                )
                avail_ctx = self.max_context_tokens - base_in - out_reserve - 256
                return trim_context_to_budget(
                    context_before, available_tokens=avail_ctx, prefer_recent=True)

            context_before = await loop.run_in_executor(None, _fit_context)

        def _save_partial(t_map: dict, t_terms: list, f_reasons: dict, r_map: dict,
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
                    if hasattr(self.db, 'name_templates'):
                        kwargs = (
                            dict(source=source, target=text, expected_source=source)
                            if source else dict(expected_source='')
                        )
                    else:
                        kwargs = dict(source=source, target=text) if source else {}
                    text = self.db.save_translation_if_unchanged(
                        content_type, it['id'], it.get('translated_text', ''), text, **kwargs)
                except ValueError as exc:
                    t_map.pop(i, None)
                    f_reasons[i] = str(exc)
                    continue
                if text:
                    saved[it['id']] = text
            if t_terms and eff_opts.term_extract:
                terms_filtered = self._filter_extracted_terms(t_terms)
                for t in terms_filtered:
                    t['term_type'] = 'ui' if content_type == 'ui' else 'other'
                    t['source'] = 'ai'
                if terms_filtered:
                    self.db.add_glossary_batch(terms_filtered)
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
                self.db.add_failed_batch(
                    content_type, failed_items,
                    f'批次内 {len(failed_items)}/{len(items)} 条未译出')
            return saved, len(failed_items)

        src_tokens = sum(count_tokens(it.get('original_text', '')) for it in request_items)
        model_key, thinking = self._model_tracker_key()
        started_at = time.monotonic()

        # 仅在实际发起 API 请求期间持有并发信号量，释放后再做落库、拆批与递归子批调用（避免并发数较低时死锁）
        stream_exc: Optional[StreamInterruptedError] = None
        split_exc: Optional[Exception] = None
        fatal_exc: Optional[FatalAPIError] = None
        cancel_exc: Optional[RequestCancelledError] = None
        other_exc: Optional[Exception] = None
        translated_map = terms = fail_reasons = rejected_map = None

        async with self._semaphore:
            cache_before = (getattr(self.translator, 'cache_hit_total', 0),
                            getattr(self.translator, 'cache_prompt_total', 0))
            _attempt_budget[0] -= 1
            try:
                translated_map, terms, fail_reasons, rejected_map = \
                    await run_in_executor_with_context(
                        loop,
                        self._executor,
                        self.translator.translate_batch,
                        request_items,
                        content_type=content_type,
                        glossary_text=glossary_text,
                        character_profiles=character_profiles,
                        context_before=context_before,
                        style_guide=style_guide,
                        characters_text=names_text,
                        context_window_tokens=self.max_context_tokens,
                        extra_ctx={'stage': content_type, 'batch_id': uuid.uuid4().hex[:12], 'batch_size': len(items),
                                   'term_extract': eff_opts.term_extract},
                    )
            except RequestCancelledError as exc:
                cancel_exc = exc
            except FatalAPIError as exc:
                if isinstance(exc, (ContextLengthError, OutputTruncatedError)):
                    split_exc = exc
                else:
                    fatal_exc = exc
            except (StreamInterruptedError, RetryExhaustedError) as exc:
                stream_exc = exc
            except BatchSplitRequired as exc:
                split_exc = exc
            except Exception as exc:
                other_exc = exc

        if cancel_exc is not None:
            # 用户主动取消时保存此前已通过校验的译文与术语；未完成项保持未翻译，不记为失败
            salvaged = dict(getattr(cancel_exc, 'salvaged', None) or {})
            salvaged_terms = list(getattr(cancel_exc, 'terms', None) or [])
            if salvaged:
                saved_now, _ = await loop.run_in_executor(
                    None, _save_partial, salvaged, salvaged_terms, {}, {}, False)
                cancel_exc.saved_results = saved_now
            raise cancel_exc

        if fatal_exc is not None:
            salvaged = dict(getattr(fatal_exc, 'salvaged', None) or {})
            salvaged_terms = list(getattr(fatal_exc, 'terms', None) or [])
            if salvaged:
                await loop.run_in_executor(
                    None, _save_partial, salvaged, salvaged_terms, {}, {}, False)
            raise fatal_exc

        if stream_exc is not None:
            # 流中断/首包超时/底层重试耗尽：先保存已验证译文与术语，再仅暂存剩余未译项并中止上层继续重试
            is_retry_exhausted = isinstance(stream_exc, RetryExhaustedError)
            salvaged = dict(getattr(stream_exc, 'salvaged', None) or {})
            salvaged_terms = list(getattr(stream_exc, 'terms', None) or [])
            saved_now = {}
            if salvaged:
                saved_now, _ = await loop.run_in_executor(
                    None, _save_partial, salvaged, salvaged_terms, {}, {}, False)
                stream_exc.saved_results = saved_now
            remaining = [it for i, it in enumerate(items) if i not in salvaged]
            if stash_on_failure and remaining:
                reason = (
                    f'网络重试预算已耗尽：{stream_exc}'
                    if is_retry_exhausted
                    else f'请求中断或首包超时（服务端状态未知）：{stream_exc}'
                )
                label = (
                    f'重试耗尽 {len(remaining)} 条'
                    if is_retry_exhausted
                    else f'流中断 {len(remaining)} 条（服务端状态未知）'
                )
                await loop.run_in_executor(
                    None,
                    lambda: self.db.add_failed_batch(
                        content_type,
                        [{'id': it['id'],
                          'original_text': it.get('original_text', ''),
                          'character': it.get('character', ''),
                          'reason': reason} for it in remaining],
                        label),
                )
            raise stream_exc

        if split_exc is not None:
            salvaged = dict(getattr(split_exc, 'salvaged', None) or {})
            salvaged_terms = list(getattr(split_exc, 'terms', None) or [])
            is_trunc = isinstance(split_exc, OutputTruncatedError) or getattr(split_exc, 'truncated', False)
            usage = getattr(split_exc, 'usage', None) or {}
            rt.record(
                model_key, content_type, thinking,
                sent_items=len(items),
                missing_items=len(items) - len(salvaged),
                src_tokens=src_tokens, usage=usage,
                truncated=is_trunc,
                latency_ms=int((time.monotonic() - started_at) * 1000),
            )
            saved_now = {}
            if salvaged:
                saved_now, _ = await loop.run_in_executor(
                    None, _save_partial, salvaged, salvaged_terms, {}, {}, False)
            remaining = [it for i, it in enumerate(items) if i not in salvaged]
            if not remaining:
                return saved_now
            # 受限于最大拆分深度与总尝试次数进行二分拆批（此时已释放父批信号量，无死锁风险）
            allow_split = getattr(split_exc, 'can_split_remaining', True)
            can_split = (
                allow_split
                and _split_depth < self.MAX_SPLIT_DEPTH
                and _attempt_budget[0] > 0
                and (len(remaining) > 1 or (len(remaining) == 1 and len(items) > 1))
            )
            if can_split:
                self.logger.warning(
                    f'批次触发拆批（深度 {_split_depth + 1}，余 {len(remaining)} 条）：{split_exc}',
                    panel=content_type)
                if len(remaining) == 1:
                    sub_groups = [remaining]
                else:
                    mid = len(remaining) // 2
                    sub_groups = [remaining[:mid], remaining[mid:]]
                return await self._run_sub_batches(
                    sub_groups,
                    content_type,
                    stash_on_failure=stash_on_failure,
                    opts=eff_opts,
                    split_depth=_split_depth + 1,
                    attempt_budget=_attempt_budget,
                    tracker=rt,
                    initial_saved=saved_now,
                    exhaust_reason=str(split_exc),
                    check_budget=True,
                )
            # 单条仍超限/截断或深度耗尽：明确报错并暂存
            err_msg = f'单条或拆批耗尽仍失败：{split_exc}'
            if stash_on_failure:
                await loop.run_in_executor(
                    None,
                    lambda: self.db.add_failed_batch(
                        content_type,
                        [{'id': it['id'], 'original_text': it.get('original_text', ''),
                          'character': it.get('character', ''),
                          'reason': err_msg} for it in remaining],
                        f'无法容纳或截断 {len(remaining)} 条'),
                )
                self.logger.error(err_msg, panel=content_type)
                return saved_now
            raise RuntimeError(err_msg) from split_exc

        if other_exc is not None:
            e = other_exc
            if 'cannot schedule new futures' in str(e):
                raise FatalAPIError(
                    503,
                    '翻译服务已关闭（项目切换或服务停止）。请重新启动翻译，'
                    '未翻译条目会自动拾起。') from e
            reason = f'整批异常（已重试 {self.translator.MAX_RETRIES} 次）: {e}'
            if stash_on_failure:
                def _stash_all():
                    self.db.add_failed_batch(
                        content_type,
                        [{'id': it['id'],
                          'original_text': it.get('original_text', ''),
                          'character': it.get('character', ''),
                          'reason': reason} for it in items],
                        f'整批失败 {len(items)} 条')
                await loop.run_in_executor(None, _stash_all)
                self.logger.error(
                    f'整批 {len(items)} 条翻译失败已暂存'
                    '（任务收尾将自动重试）: ' + str(e)[:200],
                    panel=content_type)
                return {}
            raise RuntimeError(
                f"批次翻译失败（{len(items)} 条，已重试 "
                f"{self.translator.MAX_RETRIES} 次）: {e}") from e

        results, n_failed = await loop.run_in_executor(
            None, _save_partial, translated_map, terms, fail_reasons, rejected_map, stash_on_failure)

        # 上报本批真实消耗给运行时动态分批统计器
        tel = getattr(self.translator, 'last_batch_telemetry', None) or {}
        rt.record(
            model_key, content_type, thinking,
            sent_items=len(items),
            missing_items=n_failed,
            src_tokens=src_tokens,
            usage=tel.get('usage'),
            truncated=bool(tel.get('truncated')),
            latency_ms=int((time.monotonic() - started_at) * 1000),
        )

        if n_failed:
            self.logger.warning(
                f'{n_failed} 条未译出已暂存，'
                '可在翻译页「失败条目」中重试/单翻/手动',
                panel=content_type)
        self.logger.info(f"批次翻译完成: {len(results)}/{len(items)} 条", panel=content_type)
        if hasattr(self.translator, 'cache_stats_delta'):
            hit, total = self.translator.cache_stats_delta(cache_before)
            if hit and total:
                self.logger.info(
                    f'prompt 缓存命中 {hit}/{total} tokens'
                    f'（{hit / total * 100:.0f}%）', panel=content_type)
        return results

    async def translate_single(self, item_id: int, content_type: str,
                                original_text: str, character: str = '') -> bool:
        """翻译单条内容 -> 立即写入 SQLite"""
        self.logger.info(f"开始翻译条目 #{item_id}", panel=content_type)

        async with self._semaphore:
            loop = asyncio.get_event_loop()
            try:
                # 翻译模式开关：关闭的注入项置空（[[?token]] 整段消失）
                opts = await loop.run_in_executor(None, self._load_options)

                # 获取角色特征（对话翻译时；轻量模式只留「翻译建议」）
                character_profile = ""
                if character and content_type == 'dialogue' and opts.character_profile != 'off':
                    only_keys = ('翻译建议',) if opts.character_profile == 'advice_only' else None

                    def _get_profile():
                        profile = self.db.get_profile(character)
                        if not profile:
                            return ""
                        lines = [f"- {k}：{v}" for k, v in profile.items() if v
                                 and (not only_keys or any(p in k for p in only_keys))]
                        if not lines:
                            return ""
                        return f"当前说话角色 [{character}] 的人物特征：\n" + "\n".join(lines)
                    character_profile = await loop.run_in_executor(None, _get_profile)

                # 动态计算上下文行数（项目级 context_lines，0 表示不附带）
                context_before, context_after = [], []
                if opts.context and opts.context_lines > 0 and content_type != 'name':
                    budget_text = (await loop.run_in_executor(None, self._get_glossary_text)
                                   if (opts.glossary or opts.names) else '')
                    context_count = self._calc_context_count(
                        budget_text, character_profile, requested_lines=opts.context_lines
                    )
                    if context_count > 0:
                        def _get_context():
                            return self.db.get_dialogue_context(item_id, content_type, count=context_count)

                        context_before, context_after = await loop.run_in_executor(None, _get_context)

                style_guide = ''
                if opts.style_guide:
                    style_guide = await loop.run_in_executor(None, self._get_style_guide)

                # 先读取当前行完整元数据（file_path / label / expected / context_hint），
                # 确保 _matched_prompt_texts、prepare() 与 save_translation_if_unchanged() 处于同一上下文快照
                current = None
                expected = ''
                context_hint = ''
                if content_type != 'name':
                    getter = self.db.get_ui_text if content_type == 'ui' else self.db.get_dialogue
                    current = await loop.run_in_executor(None, getter, item_id)
                    expected = (current or {}).get('translated_text', '')
                    context_hint = (current or {}).get('context_hint', '') if content_type == 'ui' else ''
                cur_file = (current or {}).get('file_path', '') or ''
                cur_label = (current or {}).get('label', '') or ''

                # 术语表 + 人名表：按本句+上下文匹配注入（name 类型保持全量——
                # 人名翻译需要完整人名表做风格锚点）
                names_text = glossary_text = ''
                if content_type == 'name':
                    if opts.glossary:
                        glossary_text = await loop.run_in_executor(None, self._get_glossary_text)
                elif opts.glossary or opts.names:
                    def _match():
                        extra = [r.get('original_text', '')
                                 for r in context_before + context_after]
                        item = {
                            'id': item_id,
                            'original_text': original_text,
                            'character': character,
                            'file_path': cur_file,
                            'label': cur_label,
                        }
                        nt, gt = self._matched_prompt_texts([item], extra, content_type=content_type)
                        return (nt if opts.names else ''), (gt if opts.glossary else '')
                    names_text, glossary_text = await loop.run_in_executor(None, _match)

                request = {
                    'id': item_id,
                    'original_text': original_text,
                    'file_path': cur_file,
                    'label': cur_label,
                }
                if content_type != 'name' and hasattr(self.db, 'name_templates'):
                    templates = await loop.run_in_executor(None, self.db.name_templates)
                    approved = await loop.run_in_executor(
                        None, self.db.approved_names, content_type, [item_id])
                    masked, names_text = templates.prepare(
                        [request], names_text, approved, content_type=content_type)
                    request = masked[0]
                # 翻译（透传当前任务请求上下文：取消信号、实时活动回调与诊断元数据）
                result = await run_in_executor_with_context(
                    loop,
                    self._executor,
                    self._translate_one_sync,
                    text=request["original_text"],
                    content_type=content_type,
                    character=character,
                    glossary_text=glossary_text,
                    character_profile=character_profile,
                    context_before=context_before,
                    context_after=context_after,
                    style_guide=style_guide,
                    characters_text=names_text,
                    context_hint=context_hint,
                    extra_ctx={'stage': content_type, 'batch_id': uuid.uuid4().hex[:12], 'batch_size': 1,
                               'term_extract': opts.term_extract},
                )

                # 解析结果：name 返回 str，ui/dialogue 返回 (str, list)
                if content_type == 'name':
                    translated = result
                    terms = []
                else:
                    translated, terms = result if isinstance(result, tuple) else (result, [])

                if translated:
                    if content_type != 'name':
                        validate_result(request, translated)
                    terms = clean_terms(terms)
                    def _save():
                        nonlocal translated
                        if content_type == 'name':
                            self.db.update_character_cn_name(original_text, translated)
                        elif hasattr(self.db, 'name_templates'):
                            source = request.get('name_template') or ''
                            kwargs = (
                                dict(source=source, target=translated, expected_source=source)
                                if source else dict(expected_source='')
                            )
                            translated = self.db.save_translation_if_unchanged(
                                content_type, item_id, expected, translated, **kwargs)
                        elif content_type == 'ui':
                            self.db.update_ui_text(item_id, translated)
                        elif content_type == 'dialogue':
                            self.db.update_dialogue(item_id, translated)
                        # 保存 AI 提取的术语（term_extract 关闭时丢弃；禁止写入 UI 身份冲突角色名）
                        if terms and opts.term_extract:
                            terms_filtered = self._filter_extracted_terms(terms)
                            for t in terms_filtered:
                                t['term_type'] = 'ui' if content_type == 'ui' else 'other'
                                t['source'] = 'ai'
                            if terms_filtered:
                                self.db.add_glossary_batch(terms_filtered)

                    await loop.run_in_executor(None, _save)

                    self.logger.info(
                        f"翻译完成 #{item_id}",
                        panel=content_type
                    )
                    return True
                else:
                    self.logger.warning(f"翻译返回空结果 #{item_id}", panel=content_type)
                    return False

            except FatalAPIError:
                # 不可重试的致命错误（认证失败、余额不足等），向上传递以中止批量任务
                raise
            except Exception as e:
                self.logger.error(f"翻译失败 #{item_id} - {type(e).__name__}", panel=content_type)
                return False

    async def stop(self):
        self._cancel_event.set()
        self.logger.info("正在停止翻译...", panel="")

    def _translate_one_sync(self, text: str, content_type: str,
                            character: str = '',
                            glossary_text: str = "",
                            character_profile: str = "",
                            context_before: list = None,
                            context_after: list = None,
                            style_guide: str = "",
                            characters_text: str = "",
                            context_hint: str = ""):
        """在线程池中执行的单条翻译（同步方法）

        返回：
        - name: str
        - ui/dialogue: tuple[str, list[dict]]  (译文, 术语列表)
        """
        if content_type == 'name':
            return self.translator.translate_name(
                text, glossary_text=glossary_text, debug=False
            )
        elif content_type == 'ui':
            ui_kwargs = dict(
                glossary_text=glossary_text, style_guide=style_guide,
                characters_text=characters_text, debug=False,
            )
            if context_before or context_after or context_hint:
                ui_kwargs.update(
                    context_before=context_before,
                    context_after=context_after,
                    context_hint=context_hint,
                )
            return self.translator.translate_ui(text, **ui_kwargs)
        elif content_type == 'dialogue':
            return self.translator.translate_text(
                text=text,
                character=character,
                context_before=context_before,
                context_after=context_after,
                glossary_text=glossary_text,
                character_profile=character_profile,
                style_guide=style_guide,
                characters_text=characters_text,
                debug=False
            )
        return ""
