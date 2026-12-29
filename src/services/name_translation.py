"""人名翻译 + 人物分析服务（从 name_panel 抽取，无 UI 依赖）

UI 层通过 hooks 接收行状态/进度回调：
    service.on_row_busy = lambda en_name: ...      # 开始处理（同步）
    service.on_row_done = async def(en_name): ...  # 处理结束刷新行（协程）
    service.on_progress = lambda i, total, text: ...
"""
import asyncio
import math
import re
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import cache

import line_sampling
from database import ProjectDatabase
from llm_client import RequestCancelledError, get_request_context, run_in_executor_with_context
from logger import TranslationLogger
from prompts import (build_analyze_only_prompt, build_continue_prompt,
                     build_merge_summaries_prompt, build_translate_analyze_prompt,
                     build_name_system_prompt, build_name_user_prompt, get_analysis_system_prompt)
from token_budget import TokenBudget, estimate_messages_tokens, estimate_safety_margin_ratio
from translation_service import TranslationService
from translator import AITranslator, FatalAPIError, clean_name_result
from services.translation_quality import check, safety_problems
from services.translation_commit import TranslationChanged
from db.character_repo import character_revision

PROFILE_KEYS = ['性格特点', '外貌特征', '说话风格', '口癖与口头禅', '称谓习惯',
                '行为习惯', '人物关系', '背景故事', '角色定位', '代表台词',
                '语气词建议', '翻译建议']


# 模型输出的协议字段映射回现有库键，显示时再本地化。
_PROFILE_FIELDS = dict(zip([
    'Personality', 'Appearance', 'Speech', 'Verbal tics', 'Forms of address',
    'Habits', 'Relationships', 'Backstory', 'Role', 'Sample lines',
    'Tone advice', 'Translation advice',
], PROFILE_KEYS, strict=True))


def split_self_check(text: str) -> tuple:
    """切出【自检】段：其行会被 parse_profile 误并入上一个键的值，
    解析档案前必须剥掉；补样/合并时保留全文（自检是定向补样的依据）。"""
    idx = (text or '').find('【自检】')
    if idx < 0:
        idx = (text or '').find('[SELF-CHECK]')
    if idx < 0:
        return text or '', ''
    return text[:idx], text[idx:]


def format_lines(rows) -> str:
    return '\n'.join(f'"{r["original_text"]}"' for r in rows)


def format_style_signals(signals: dict, evidence: dict) -> str:
    """line_sampling 统计结果 → 提示词文本；空结果返回 ''（可选段整段消失）"""
    parts = []
    tics = signals.get('tics') or []
    if tics:
        parts.append('口癖候选：' + '、'.join(
            f"{t['word']}（{t['count']}句/{t['scenes']}幕）" for t in tics))
    addrs = signals.get('addresses') or []
    if addrs:
        parts.append('称谓线索：' + '、'.join(
            f"{a['form']}（{a['count']}次）" for a in addrs))
    puncts = signals.get('punctuation') or []
    if puncts:
        parts.append('标点习惯：' + '、'.join(
            f"{p['form']}（{p['count']}次）" for p in puncts))
    if evidence.get('low_evidence'):
        parts.append(f"证据规模：约 {evidence.get('words', 0)} 词"
                     '（低于 3000 词，风格结论仅供参考）')
    solo = evidence.get('single_scene_tics') or []
    if solo:
        parts.append('仅单幕出现（存疑，可能是场景用词）：' + '、'.join(solo))
    return '\n'.join(parts)


def extract_name(text: str) -> str:
    """从 AI 返回中提取人名翻译"""
    match = re.search(r'(?:【人名翻译】|\[NAME\])\s*\n\s*(?:中文名|译名|Translation)[：:][^\S\r\n]*([^\r\n]+)', text)
    if match:
        return clean_name_result(match.group(1)).strip()
    return ''


def parse_profile(text: str) -> dict:
    """把 AI 结构化输出解析为 profile dict；解析不到任何键返回 None"""
    profile = {}
    current_key = None
    current_value = []

    for line in text.split('\n'):
        line = line.strip()
        if not line:
            continue
        found_key = False
        for key in (*PROFILE_KEYS, *_PROFILE_FIELDS):
            if line.startswith(key + '：') or line.startswith(key + ':'):
                if current_key:
                    profile[current_key] = '\n'.join(current_value).strip()
                current_key = _PROFILE_FIELDS.get(key, key)
                value_part = line[len(key) + 1:].strip()
                current_value = [value_part] if value_part else []
                found_key = True
                break
        if not found_key and current_key:
            current_value.append(line)

    if current_key:
        profile[current_key] = '\n'.join(current_value).strip()
    return profile if any(profile.values()) else None


class NameTranslationService:
    """融合流程：一次 AI 调用同时完成人名翻译和人物分析（顺序处理）"""

    def __init__(self, db: ProjectDatabase, translator: AITranslator,
                 translation_service: TranslationService,
                 logger: TranslationLogger, max_context_k: int = None,
                 max_context_tokens: int = None):
        self.db = db
        self.translator = translator
        self.translation_service = translation_service
        self.logger = logger
        if max_context_tokens is not None:
            self.max_context_tokens = int(max_context_tokens)
        elif max_context_k is not None:
            self.max_context_tokens = int(max_context_k) * 1024
        else:
            cfg_ctx = getattr(getattr(translator, 'config', None), 'max_context', None)
            self.max_context_tokens = int(cfg_ctx) if cfg_ctx else 8192
        self._executor = ThreadPoolExecutor(max_workers=2)
        self._cancel = False

        # UI hooks（皆可 None）
        self.on_row_busy = None    # (en_name) -> None
        self.on_row_done = None    # (en_name) -> coroutine
        self.on_progress = None    # (i, total, text) -> None
        self.on_stage = None       # 本地处理阶段，空串恢复角色进度
        self.recheck_action = None  # 批量任务按原选区逐个缩小待处理字段

    def stop(self):
        self._cancel = True

    def close(self):
        """关闭内部线程池。

        本服务由 state 按项目会话缓存，项目切换/配置变化重建实例时
        必须先 close 旧实例，否则 ThreadPoolExecutor 线程持续累积。
        """
        self._executor.shutdown(wait=False)

    def begin_single(self):
        """单条翻译前重置批量任务残留状态。

        服务实例在项目会话内被缓存复用：上次批量任务可能留下取消标记
        （不重置会让分段循环直接 break）和指向已结束 job 的 hooks。
        """
        self._cancel = False
        self.on_progress = None
        self.on_stage = None
        self.on_row_busy = None
        self.on_row_done = None

    @property
    def cancelled(self) -> bool:
        return self._cancel

    async def _emit_busy(self, en_name: str):
        if self.on_row_busy:
            self.on_row_busy(en_name)

    async def _emit_done(self, en_name: str):
        if self.on_row_done:
            await self.on_row_done(en_name)

    def _dict_text(self) -> str:
        """人名表 + 术语表提示词文本（同步，调用方放 executor）"""
        glossary_text = self.db.get_glossary_for_prompt(include_ui=False)
        char_prompt = self.db.get_characters_for_prompt()
        text = ""
        if char_prompt:
            text += char_prompt + "\n"
        if glossary_text:
            text += glossary_text
        return text

    def _fits(self, prompt: str, *, system: str | None = None, output: int = TokenBudget.NAME_OUTPUT_RESERVE) -> bool:
        """按实际消息估算，给共享上下文中的分析输出和分词误差留空间。"""
        messages = [dict(role='system', content=get_analysis_system_prompt() if system is None else system),
                    dict(role='user', content=prompt)]
        size = estimate_messages_tokens(messages)
        reserve = min(output, self.max_context_tokens // 3)
        margin = max(64, math.ceil(size * estimate_safety_margin_ratio()))
        return size + margin + reserve <= self.max_context_tokens

    @staticmethod
    def _fit_prefix(length: int, fits: Callable[[int], bool]) -> int:
        """保留能放入窗口的最长前缀。调用方已验证空前缀可用。"""
        low, high = 0, length
        while low < high:
            mid = (low + high + 1) // 2
            if fits(mid):
                low = mid
            else:
                high = mid - 1
        return low

    def _fit_lines(self, rows: list, build: Callable, dictionary: str = '') -> str:
        """优先保留抽样证据。只按整条词条或整句削减，不截断模板或台词。"""
        lines = format_lines(rows)
        prompt = build(lines, dictionary)
        if self._fits(prompt):
            return prompt
        if dictionary and self._fits(build(lines, '')):
            entries = dictionary.splitlines()
            n = self._fit_prefix(len(entries), lambda i: self._fits(build(lines, '\n'.join(entries[:i]))))
            return build(lines, '\n'.join(entries[:n]))
        n = self._fit_prefix(len(rows), lambda i: self._fits(build(format_lines(rows[:i]), '')))
        if not n:
            raise ValueError('分析提示和一条台词已超过模型上下文，请增大上下文窗口')
        return build(format_lines(rows[:n]), '')

    def _name_dictionary(self, en_name: str) -> str:
        prompt = build_name_user_prompt(en_name)

        def fits(text):
            return self._fits(prompt, system=build_name_system_prompt(text), output=128)

        dictionary = self._dict_text()
        if fits(dictionary):
            return dictionary
        if not fits(''):
            raise ValueError('人名翻译提示已超过模型上下文')
        entries = dictionary.splitlines()
        n = self._fit_prefix(len(entries), lambda i: fits('\n'.join(entries[:i])))
        return '\n'.join(entries[:n])

    async def _request_name(self, en_name: str) -> str:
        loop = asyncio.get_running_loop()
        dictionary = await run_in_executor_with_context(loop, None, self._name_dictionary, en_name)
        cn = await run_in_executor_with_context(
            loop, self._executor, self.translator.translate_name,
            en_name, glossary_text=dictionary,
            extra_ctx={'stage': 'name', 'batch_size': 1})
        return clean_name_result(cn or '').strip()

    async def translate_name_only(self, en_name: str, variable: str = None) -> bool:
        """仅翻译人名，未提取到有效译名时返回 False。"""
        return await self.translate_and_analyze(en_name, variable, 'name')

    async def translate_and_analyze(self, en_name: str, variable: str = None,
                                    mode: str = 'both', *, target: dict | None = None,
                                    original: dict | None = None,
                                    background: Callable[[], Counter] | None = None) -> bool:
        """返回本次要求的字段是否齐全。批量按角色快照补缺，单条允许主动重新分析。"""
        loop = asyncio.get_running_loop()
        if target is None and hasattr(self.db, 'single_character_snapshot'):
            current = await loop.run_in_executor(None, self.db.single_character_snapshot, en_name, variable)
            if original is not None and (not current or character_revision(current) != character_revision(original)):
                raise TranslationChanged()
            if current is None:
                return False
            original = current
            en_name = original['display_name'] or ''
            variable = original['variable'] or None
        elif en_name and variable and target is None:
            chars = await loop.run_in_executor(None, self.db.get_characters)
            row = next((c for c in chars if c.get('variable') == variable), None)
            if row is not None and not (row.get('display_name') or '').strip():
                en_name = ''
        label = en_name or variable or ''
        placeholder = not en_name.strip() or (en_name.startswith('[') and en_name.endswith(']'))
        needs_name = mode != 'analyze' and not placeholder
        if mode == 'name' and not needs_name:
            return False

        def save(cn, profile):
            if target is not None:
                return self.db.save_character_result(target, cn, profile)
            if original is not None:
                if not self.db.save_single_character_result(original, cn, profile):
                    return False
            else:
                if cn:
                    self.db.update_character_cn_name(en_name, cn, variable=variable)
                if profile:
                    self.db.save_profile(en_name, profile, variable=variable)
            return (not needs_name or bool(cn)) and (mode == 'name' or bool(profile))

        def load_rows():
            var = variable
            if not var:
                var = next((key for key, value in self.db.get_variable_map().items()
                            if value == en_name), None)
            return self.db.get_dialogues_by_character(var) if var else []

        await self._emit_busy(label)
        try:
            cn = en_name if placeholder and mode == 'both' else ''
            profile = None
            if mode == 'name':
                self._phase(.2, '正在翻译人名...')
                cn = await self._request_name(en_name)
            else:
                char_rows = await loop.run_in_executor(None, load_rows)
                if not char_rows:
                    if needs_name:
                        cn = await self._request_name(en_name)
                    profile = {'性格特征': '该角色没有台词', '说话风格': '无', '背景': '无'}
                else:
                    name, profile = await self._analyze(label, char_rows, needs_name, background)
                    if needs_name:
                        cn = name
            if self._cancel:
                return False
            if needs_name and cn:
                problems = safety_problems(en_name, cn, name=True)
                issues = check('name', en_name, cn, markup=problems)
                if problems or 'note' in issues:
                    cn = ''  # 仍保存有效画像，留待用户核对译名
                elif issues:
                    self.logger.info('译名需核对，请查看译文检查', panel='names')
            self._phase(.9, '正在保存角色结果...')
            complete = await loop.run_in_executor(None, save, cn, profile)
            if not complete:
                self.logger.error('角色结果不完整，请检查译名、画像格式和角色是否变更', panel='names')
            return complete
        except (FatalAPIError, RequestCancelledError):
            raise
        except Exception as exc:
            self.logger.error(f'角色处理失败（{type(exc).__name__}）', panel='names')
            return False
        finally:
            await self._emit_done(label)

    def _phase(self, value, text):
        if getattr(self, 'on_step', None):
            self.on_step(value, text)
        elif self.on_stage:
            self.on_stage(text)

    def _load_background(self) -> Counter:
        if self.on_stage:
            self.on_stage('正在统计项目台词词频')
        from services.transfer_progress import subprogress
        return line_sampling.corpus_background(self.db.get_dialogue_original_texts(),
                                               progress=subprogress(self._phase, .03, .15))

    async def _analyze(self, label: str, char_rows: list, needs_name: bool,
                       background: Callable[[], Counter] | None) -> tuple[str, dict | None]:
        loop = asyncio.get_running_loop()

        # 零 LLM 预筛 + 槽位抽样（调研结论：均匀抽样漏稀缺口癖）；
        # 预算 = 上限 300 句，且 Pass1（core ≈ 60%）要装进单次调用窗口
        stop = get_request_context().get('cancel_event')

        def _sample():
            bg = (background or self._load_background)()
            if self._cancel or (stop is not None and stop.is_set()):
                raise RequestCancelledError('已停止角色分析')
            if self.on_stage:
                self.on_stage(f'正在去重和抽样（{len(char_rows)} 条台词）')
            per_call = TokenBudget(self.max_context_tokens).name_batch_size(
                len(char_rows))
            budget = min(TokenBudget.NAME_MAX_INPUT_LINES,
                         max(20, int(per_call / 0.6)))
            from services.transfer_progress import subprogress
            return line_sampling.sample_with_background(
                char_rows, bg, budget=budget, progress=subprogress(self._phase, .15, .27))

        sample = await loop.run_in_executor(None, _sample)
        style_signals = format_style_signals(sample['signals'],
                                             sample['evidence'])
        core_rows, support_rows = sample['core'], sample['support']
        if not core_rows and not support_rows:
            # 全是极短句/模板句时打分会清空池：退回原始台词兜底
            core_rows = char_rows[:30]
        stats = sample['stats']
        self.logger.info(
            f'{label} 台词 {stats["total"]} 条（去重后 {stats["after_dedup"]}），'
            f'抽样 {len(core_rows) + len(support_rows)} 条'
            + ('（两段分析）' if support_rows else '（单次分析）'),
            panel='names')

        cn_name = ''
        summaries = []
        total_passes = 2 if support_rows else 1

        def first_pass():
            if not needs_name:
                return self._fit_lines(core_rows, lambda lines, terms: self._build_analyze_only_prompt(
                    label, lines, 0, total_passes, style_signals, terms),
                    self.db.get_glossary_for_prompt(include_ui=False))
            return self._fit_lines(core_rows, lambda lines, terms: self._build_translate_analyze_prompt(
                label, lines, 0, total_passes, terms, style_signals), self._dict_text())

        prompt = await run_in_executor_with_context(loop, None, first_pass)
        self._phase(.3, f'正在分析角色... (0/{total_passes})')
        result = await run_in_executor_with_context(
            loop, self._executor,
            self.translator.analyze_text,
            prompt=prompt, task_type='name_analysis',
            extra_ctx={'stage': 'name_analysis', 'batch_size': 1},
        )
        if needs_name:
            cn_name = extract_name(result)
        summaries.append(result)
        self._phase(.55 if support_rows else .85, f'正在分析角色... (1/{total_passes})')

        if not support_rows:
            return cn_name, parse_profile(split_self_check(result)[0])

        # 普通停止保留已提取的译名，不再发起补样或合并，也不保存半份画像。
        ctx = get_request_context()
        stop, abort = ctx.get('cancel_event'), ctx.get('abort_event')

        def draining():
            return stop is not None and stop.is_set() and abort is not None and not abort.is_set()

        try:
            if self._cancel:
                self.logger.info(f'{label} 已取消，丢弃未完成分析', panel='names')
                return '', None
            if draining():
                return cn_name, None
            self._phase(.6, '正在补充分析... (1/2)')
            self.logger.info(f'[2/{total_passes}] 补充分析 {label}', panel='names')
            prompt = await run_in_executor_with_context(loop,
                None, self._fit_lines, support_rows, lambda lines, _: self._build_continue_prompt(
                    label, lines, 1, 2, summaries))
            result = await run_in_executor_with_context(
                loop, self._executor,
                self.translator.analyze_text,
                prompt=prompt, task_type='name_analysis',
                extra_ctx={'stage': 'name_analysis', 'batch_size': 1},
            )
            if self._cancel:
                self.logger.info(f'{label} 已取消，丢弃未完成分析', panel='names')
                return '', None
            summaries.append(result)

            if draining():
                return cn_name, None
            self._phase(.75, '正在补充分析... (2/2)')
            self._phase(.8, '正在合并角色分析...')
            return cn_name, await self._merge_summaries(label, summaries)
        except RequestCancelledError:
            if draining():
                return cn_name, None
            raise
        except FatalAPIError:
            raise
        except Exception as exc:
            self.logger.error(f'补充分析失败（{type(exc).__name__}）', panel='names')
            return cn_name, None

    async def translate_all(self, mode: str = 'both', *, todo=None) -> dict:
        """批量处理角色。mode: 'both' 翻译+分析 / 'name' 仅翻译 /
        'analyze' 仅分析。

        'both' 逐行按缺口补：缺人名的翻译+分析，已有人名只缺画像的
        仅分析（不覆盖人工译名/保留原名标记）。
        Returns: {'completed': int, 'total': int, 'stopped': bool, 'nothing': bool}
        """
        self._cancel = False
        loop = asyncio.get_event_loop()
        completed_count = 0
        action = {'both': '翻译+分析', 'name': '翻译', 'analyze': '分析'}[mode]

        if todo is None:
            if mode == 'name':
                chars_todo = await loop.run_in_executor(
                    None, self.db.get_untranslated_characters)
                todo = [(c['display_name'], c['variable'] or None, 'name')
                        for c in chars_todo]
            else:
                all_chars = await loop.run_in_executor(None, self.db.get_characters)
                todo = []
                for c in all_chars:
                    if c['is_placeholder']:
                        continue
                    display = (c.get('display_name') or '').strip()
                    named = c.get('keep_original') or bool((c.get('cn_name') or '').strip())
                    if mode == 'both' and display and not named:
                        # 缺人名：翻译+分析（画像也一并出）
                        todo.append((c['display_name'], c['variable'] or None,
                                     'both'))
                    elif not c.get('profile_json'):
                        # 只缺画像（含无显示名角色）：仅分析，不动人名
                        todo.append((display, c['variable'] or None, 'analyze'))

        total = len(todo)
        if total == 0:
            return {'completed': 0, 'total': 0, 'stopped': False, 'nothing': True}
        self.logger.info(f'开始{action} {total} 个角色', panel='names')

        # 懒加载且仅本次顺序批处理共享，单条、跨任务及切换项目后均重新读取。
        background = cache(self._load_background)
        for i, item in enumerate(todo):
            target = item if isinstance(item, dict) else None
            if target is None:
                name, var, row_mode = item
            else:
                name, var, row_mode = target['display_name'], target['variable'], target['resume_action']
            stop = get_request_context().get('cancel_event')
            if self._cancel or (stop is not None and stop.is_set()):
                self._cancel = True
                break
            if target is not None and self.recheck_action:
                row_mode = await self.recheck_action(target)
                if not row_mode:
                    if self.on_progress:
                        self.on_progress(i, total, '')
                        self._phase(.99, '已跳过，角色已处理')
                    completed_count += 1
                    continue
                target['resume_action'] = row_mode
            if self.on_progress:
                self.on_progress(i, total, f'正在{action}... ({i+1}/{total}) {name}')
            try:
                if await self.translate_and_analyze(name, variable=var, mode=row_mode,
                                                    target=target, background=background):
                    completed_count += 1
            except RequestCancelledError:
                self._cancel = True
                raise
            except FatalAPIError as e:
                self.logger.error(f'API 致命错误，批量任务中止: {e}', panel='names')
                self._cancel = True
                raise

        self.logger.info(f'{action}完成: {completed_count}/{total}', panel='names')
        return {'completed': completed_count, 'total': total,
                'stopped': self._cancel, 'nothing': False}

    async def _merge_summaries(self, name: str, summaries: list) -> dict | None:
        """合并多段分析结果为最终人物特征"""
        loop = asyncio.get_event_loop()
        prompt = build_merge_summaries_prompt(name, summaries)
        if not self._fits(prompt):
            raise ValueError('合并画像所需上下文不足')

        result = await run_in_executor_with_context(
            loop, self._executor,
            self.translator.analyze_text,
            prompt=prompt, task_type='name_analysis',
            extra_ctx={'stage': 'name_analysis', 'batch_size': 1},
        )
        return parse_profile(split_self_check(result)[0])

    # ---- 提示词构建（实现在 prompts.py） ----

    @staticmethod
    def _build_analyze_only_prompt(en_name, lines_text, batch_idx, total_batches,
                                   style_signals='', dict_text=''):
        return build_analyze_only_prompt(en_name, lines_text, batch_idx,
                                         total_batches, style_signals, dict_text)

    @staticmethod
    def _build_translate_analyze_prompt(en_name, lines_text, batch_idx,
                                        total_batches, dict_text,
                                        style_signals=''):
        return build_translate_analyze_prompt(en_name, lines_text, batch_idx,
                                              total_batches, dict_text,
                                              style_signals)

    @staticmethod
    def _build_continue_prompt(en_name, lines_text, batch_idx, total_batches, summaries):
        return build_continue_prompt(en_name, lines_text, batch_idx, total_batches, summaries)
