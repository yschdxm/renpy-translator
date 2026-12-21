"""AI翻译器 - 业务门面

LLM 调用封装（client 生命周期、重试、错误分类）见 llm_client.py；
提示词模板见 prompts.py。本模块只保留翻译业务流程与响应解析。
"""

import json
import difflib
from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Callable

from llm_client import (
    ContextLengthError, FatalAPIError, LLMClient, OutputTruncatedError,
    RequestCancelledError, RetryExhaustedError, StreamInterruptedError,
)


class BatchSplitRequired(Exception):
    """上下文超限、输出截断或整批结构损坏，需要保留已验证条目并对余项二分拆批。"""

    def __init__(self, message: str, *, salvaged: Optional[Dict[int, str]] = None,
                 terms: Optional[List[dict]] = None, truncated: bool = False,
                 usage: Optional[dict] = None, can_split_remaining: bool = True):
        self.salvaged = salvaged or {}
        self.terms = terms or []
        self.truncated = truncated
        self.usage = usage or {}
        self.can_split_remaining = can_split_remaining
        super().__init__(message)  # noqa: F401  (FatalAPIError 供旧路径 import)
import markup_check
from services.name_template import validate_result
import prompt_store
from provider_presets import resolve_provider
from prompts import (
    build_batch_user_prompt,
    build_name_system_prompt,
    build_name_user_prompt,
    build_style_guide_prompt,
    build_system_prompt,
    build_ui_system_prompt,
    build_ui_user_prompt,
    build_user_prompt,
    get_analysis_system_prompt,
)


def _name_issues(original, translated):
    try:
        validate_result({'original_text': original}, translated)
    except ValueError as exc:
        return [str(exc)]
    return []


@dataclass
class TranslationConfig:
    """翻译配置"""
    api_base: str = "https://api.openai.com/v1"
    api_key: str = ""
    provider: str = ''
    model: str = "gpt-3.5-turbo"
    # 温度：None=不发参数（跟随模型默认，请求体省略 temperature）
    temperature: Optional[float] = None
    # 单次最大输出（整数 Token）
    max_tokens: Optional[int] = None
    # 模型上下文窗口（整数 Token）
    max_context: Optional[int] = None
    context_lines: int = 3
    timeout: int = 600
    thinking: str = 'default'  # default/enabled/disabled，见 ModelConfig.thinking
    config_name: str = ''      # 模型配置名称（缓存键、统计与诊断分桶）


def _strip_speaker_prefix(text: str, character: str) -> str:
    """剥掉模型误加/误抄进译文开头的说话人标记（[角色]/【角色】/角色:）"""
    if character and text:
        for prefix in (f'[{character}]', f'【{character}】', f'{character}:', f'{character}：'):
            if text.startswith(prefix):
                return text[len(prefix):].strip()
    return text


# 标记校验失败后的纠正重译温度：低于创作温度，让模型专注按清单修错
# 而不是重新发挥；单句/UI/批内重试三处统一口径
_MARKUP_FIX_TEMPERATURE = 0.3


def _submit_translations_tools() -> list:
    """批翻译的 submit_translations 工具 schema（按 id 对齐提交全部译文）

    schema 必须对所有调用字节一致：OpenAI/DeepSeek 的 prompt 缓存按
    token 0 起严格前缀匹配且 tools 段计入前缀（通常还在 messages 之前
    渲染）——此前把批次大小 n 插进 description/minItems/maxItems，
    整批与重试子批的 schema 不同，从 token 0 就断掉全部缓存前缀。
    条数要求由 user prompt 文本承载（build_batch_user_prompt 的
    "共 n 条"），解析层按 id 对齐、容忍部分覆盖，不依赖 schema 强约束。
    """
    tools = [{
        "type": "function",
        "function": {
            "name": "submit_translations",
            "description": "按 id 提交本批全部译文，以及原文中新出现的游戏专有名词术语",
            "parameters": {
                "type": "object",
                "properties": {
                    "translations": {
                        "type": "array",
                        "description": "本批全部译文，每条用 id 对应输入条目的 text 译文",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "integer", "description": "输入条目的 id"},
                                "translation": {"type": "string", "description": "该条 text 的译文"},
                            },
                            "required": ["id", "translation"],
                        },
                    },
                    "terms": {
                        "type": "array",
                        "description": "原文中新出现且术语表中没有的游戏专有名词，没有则为空数组",
                        "items": {
                            "type": "object",
                            "properties": {
                                "en_term": {"type": "string"},
                                "cn_term": {"type": "string"},
                            },
                            "required": ["en_term", "cn_term"],
                        },
                    },
                },
                "required": ["translations"],
            },
        },
    }]
    from prompts import omit_extraction
    if omit_extraction():
        fn = tools[0]['function']
        fn['description'] = '按 id 提交本批全部译文'
        del fn['parameters']['properties']['terms']
    return tools


def clean_name_result(raw: str) -> str:
    """清洗人名翻译结果：去掉模型误带的引号与句号"""
    return raw.replace('"', '').replace("'", '').replace('。', '')


class AITranslator:
    """AI翻译器"""

    MAX_RETRIES = LLMClient.MAX_RETRIES  # 可重试错误的最大尝试次数

    def __init__(self, config: TranslationConfig):
        self.config = config
        self._llm = LLMClient(config)
        # prompt 缓存命中累计（DeepSeek/OpenAI 缓存优化效果指标，见
        # llm_client._extract_cache_info；cache_stats_delta 取增量）
        self.cache_hit_total = 0
        self.cache_prompt_total = 0

    @property
    def client(self):
        """底层 OpenAI client（未配置 API Key 时为 None）"""
        return self._llm.client

    @property
    def api_log_callback(self) -> Optional[Callable[[dict, dict, str], None]]:
        return self._llm.api_log_callback

    @api_log_callback.setter
    def api_log_callback(self, callback):
        self._llm.api_log_callback = callback

    def update_config(self, config: TranslationConfig):
        self.config = config
        self._llm.update_config(config)

    @property
    def last_response_meta(self) -> dict:
        return getattr(self._llm, 'last_response_meta', {}) or {}

    def chat_completion(self, messages: list, temperature: Optional[float] = None,
                        max_tokens: int = None, tools: list = None,
                        tool_choice=None, return_message: bool = False,
                        task_type: str = '', **kwargs):
        """公开的底层 LLM 调用接口（temperature/max_tokens 缺省取 config）"""
        result = self._llm.chat_completion(
            messages=messages, temperature=temperature, max_tokens=max_tokens,
            tools=tools, tool_choice=tool_choice,
            return_message=return_message, task_type=task_type, **kwargs)
        info = getattr(self._llm, 'last_cache_info', None)
        if info:
            self.cache_hit_total += info[0]
            self.cache_prompt_total += info[1]
        return result

    def _call_api(self, messages: list, temperature: Optional[float],
                  max_tokens: int,
                  tools: list = None, tool_choice: dict = None,
                  return_message: bool = False, task_type: str = '', **kwargs):
        """兼容旧签名，委托给 LLMClient.chat_completion；
        顺带累计 prompt 缓存命中（缓存优化效果的可观测指标）"""
        return self.chat_completion(
            messages=messages, temperature=temperature, max_tokens=max_tokens,
            tools=tools, tool_choice=tool_choice,
            return_message=return_message, task_type=task_type, **kwargs)

    def cache_stats_delta(self, before: tuple) -> tuple:
        """(hit, total) 自 before 以来的增量（任务/批次命中率日志用）"""
        return (self.cache_hit_total - before[0],
                self.cache_prompt_total - before[1])

    def translate_text(self, text: str, character: str = "",
                       context_before: List[dict] = None,
                       context_after: List[dict] = None,
                       glossary_text: str = "",
                       character_profile: str = "",
                       style_guide: str = "",
                       characters_text: str = "",
                       debug: bool = False) -> tuple[str, list[dict]]:
        """翻译单行文本，返回 (译文, 术语列表)

        术语列表格式: [{'en_term': '...', 'cn_term': '...'}]
        """
        if not self.client:
            raise ValueError("请先配置API Key")

        if not text.strip():
            return "", []

        # 标点符号或空白直接返回
        if not any(c.isalnum() for c in text):
            return text, []

        system_prompt = build_system_prompt(
            glossary_text=glossary_text,
            character_profile=character_profile,
            style_guide=style_guide,
            characters_text=characters_text,
        )
        user_prompt = build_user_prompt(
            text, character, context_before, context_after
        )

        if debug:
            print(f'\n{"="*50}')
            print(f'[翻译] 角色: {character or "旁白"}')
            print(f'[翻译] 原文: {text}')
            print(f'[翻译] 系统提示词:\n{system_prompt[:500]}...')
            print(f'[翻译] 用户提示词:\n{user_prompt}')
            print(f'{"="*50}\n')

        raw = self._call_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            task_type='dialogue',
        )
        translated, terms = self._parse_translation_response(raw)

        # 兜底：剥掉模型误加的说话人前缀（[角色]/【角色】/角色:）
        translated = _strip_speaker_prefix(translated, character)

        # 标记一致性：插值/标签被破坏会让游戏渲染该句时报错，
        # 带纠正指令重译一次，仍不过则保留待导出闸门拦截。
        # 换行检查同路（官方文档：字符串不支持跨行，换行必须写 \n 转义）
        probs = (markup_check.check_pair(text, translated)
                 + markup_check.check_newline(text, translated)
                 + _name_issues(text, translated))
        if probs:
            raw = self._call_api(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt +
                     prompt_store.render(
                         'retry.must_fix', problems='；'.join(probs))},
                ],
                temperature=_MARKUP_FIX_TEMPERATURE,
                max_tokens=self.config.max_tokens,
                task_type='dialogue',
            )
            fixed, fixed_terms = self._parse_translation_response(raw)
            fixed = _strip_speaker_prefix(fixed, character)
            if not (markup_check.check_pair(text, fixed)
                    + markup_check.check_newline(text, fixed)
                    + _name_issues(text, fixed)):
                translated, terms = fixed, fixed_terms

        if debug:
            print(f'[翻译] 翻译结果: {translated}')
            if terms:
                print(f'[翻译] 术语: {terms}')

        return translated, terms

    @staticmethod
    def _parse_translation_response(raw: str) -> tuple[str, list[dict]]:
        """解析 AI 翻译响应，分离译文和术语

        AI 返回格式：
        翻译结果

        【术语】
        原文1 → 译文1
        原文2 → 译文2
        """
        terms = []

        # 检查是否有术语部分
        if '【术语】' in raw:
            parts = raw.split('【术语】', 1)
            translated = parts[0].strip()
            terms_text = parts[1].strip()

            for line in terms_text.split('\n'):
                line = line.strip()
                if not line or '→' not in line:
                    continue
                term_parts = line.split('→', 1)
                if len(term_parts) == 2:
                    en = term_parts[0].strip()
                    cn = term_parts[1].strip()
                    if en and cn:
                        terms.append({'en_term': en, 'cn_term': cn})
        else:
            translated = raw

        return translated, terms

    def translate_name(self, name: str, glossary_text: str = "",
                       debug: bool = False) -> str:
        """翻译人名"""
        if not self.client:
            raise ValueError("请先配置API Key")

        if not name.strip():
            return ""

        if name.startswith('[') and name.endswith(']'):
            return name

        # 标点符号直接返回
        if not any(c.isalnum() for c in name):
            return name

        system_prompt = build_name_system_prompt(glossary_text)
        user_prompt = build_name_user_prompt(name)

        if debug:
            print(f'\n{"="*50}')
            print(f'[人名翻译] 原文: {name}')
            print(f'{"="*50}\n')

        raw = self._call_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=self.config.max_tokens,
            task_type='name',
        )
        result = clean_name_result(raw)

        if debug:
            print(f'[人名翻译] 翻译结果: {result}')

        return result

    def translate_ui(self, text: str, glossary_text: str = "",
                     character_dict: Dict[str, str] = None,
                     style_guide: str = "",
                     characters_text: str = "",
                     context_before: List[dict] = None,
                     context_after: List[dict] = None,
                     context_hint: str = "",
                     debug: bool = False) -> tuple[str, list[dict]]:
        """翻译UI文字，返回 (译文, 术语列表)"""
        if not self.client:
            raise ValueError("请先配置API Key")

        if not text.strip():
            return "", []

        # 标点符号直接返回
        if not any(c.isalnum() for c in text):
            return text, []

        system_prompt = build_ui_system_prompt(glossary_text, style_guide=style_guide,
                                               characters_text=characters_text)
        user_prompt = build_ui_user_prompt(
            text, context_before=context_before, context_after=context_after,
            context_hint=context_hint)

        raw = self._call_api(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=self.config.max_tokens,
            task_type='ui',
        )
        translated, terms = self._parse_translation_response(raw)

        # 标记一致性：带纠正指令重译一次，仍不过则保留待导出闸门拦截
        probs = (markup_check.check_pair(text, translated)
                 + markup_check.check_newline(text, translated)
                 + _name_issues(text, translated))
        if probs:
            raw = self._call_api(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt +
                     prompt_store.render(
                         'retry.must_fix', problems='；'.join(probs))},
                ],
                temperature=_MARKUP_FIX_TEMPERATURE,
                max_tokens=self.config.max_tokens,
                task_type='ui',
            )
            fixed, fixed_terms = self._parse_translation_response(raw)
            if not (markup_check.check_pair(text, fixed)
                    + markup_check.check_newline(text, fixed)
                    + _name_issues(text, fixed)):
                translated, terms = fixed, fixed_terms
        return translated, terms

    # ---- 内容级校验阈值 ----
    _MISALIGN_SIM = 0.85    # 译文与其他条目原文相似度达到该值才怀疑贴错行
    _MISALIGN_MARGIN = 0.1  # 且需明显高于与本条原文的相似度（两条原文本身相似时不误报）
    _SHORT_ORIG = 15        # 原文达到该长度才做长度悬殊检查（短句伸缩空间大）
    _MIN_LEN_RATIO = 0.12   # 译文长度 < 原文 × 0.12 视为悬殊（英译中通常 0.5~0.8）
    _MAX_LEN_RATIO = 4.0    # 译文长度 > 原文 × 4 且绝对超出 40 字符视为悬殊

    @staticmethod
    def _parse_tool_response(message, items: List[dict]
                             ) -> tuple[Dict[int, str], List[dict], Dict[int, str], Dict[int, str]]:
        """解析 tool calls 响应

        translations 是 [{id, translation}, ...]，按 id 放回位置（id 从 1 开始）。
        返回 (已放置译文 {0基索引: 译文}, 术语, 存疑原因 {0基索引: reason},
              被拒译文 {0基索引: 译文})。

        不再整批判废：结构非法（无 tool_calls / JSON 损坏 / translations 非数组）
        时返回 ({}, [], {}, {})；id 越界/重复/译文为空的条目单独跳过（成为未匹配）。
        已放置译文再做内容级校验，存疑的移出结果——被拒译文保留在 rejected 里
        （AI 毕竟返回过，失败条目页面要展示出来供人工修订/采用）。
        """
        expected = len(items)
        calls = getattr(message, 'tool_calls', None)
        if not calls:
            return {}, [], {}, {}
        try:
            args = json.loads(calls[0].function.arguments)
        except (json.JSONDecodeError, TypeError, AttributeError):
            return {}, [], {}, {}

        raw = args.get('translations')
        if not isinstance(raw, list):
            return {}, [], {}, {}

        # 按 id 对齐（兼容模型乱序返回）；无法落位的条目跳过而非整批判废
        placed: Dict[int, str] = {}
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            idx = entry.get('id')
            text = entry.get('translation')
            if not isinstance(idx, int) or not (1 <= idx <= expected) \
                    or (idx - 1) in placed:
                continue
            # 译文必须是非空字符串，否则该条静默漏译
            if not isinstance(text, str) or not text:
                continue
            placed[idx - 1] = text

        suspicious = AITranslator._content_sanity_check(items, placed)
        rejected = {idx: placed[idx] for idx in suspicious}
        for idx in suspicious:
            placed.pop(idx, None)

        terms = []
        for t in args.get('terms') or []:
            if isinstance(t, dict) and t.get('en_term') and t.get('cn_term'):
                terms.append({'en_term': str(t['en_term']), 'cn_term': str(t['cn_term'])})

        return placed, terms, suspicious, rejected

    @classmethod
    def _content_sanity_check(cls, items: List[dict],
                              placed: Dict[int, str]) -> Dict[int, str]:
        """内容级校验：贴错行与长度悬殊，返回 {0基索引: 原因}"""
        suspicious: Dict[int, str] = {}
        originals = [it.get('original_text', '') for it in items]
        for idx, text in placed.items():
            own = originals[idx]
            try:
                validate_result(items[idx], text)
            except ValueError as exc:
                suspicious[idx] = str(exc)
                continue
            # 贴错行：译文与另一条原文高度相似，且明显高于与本条原文的相似度
            # （若两条原文本身相似，本条相似度同样高，不会误报）
            own_sim = difflib.SequenceMatcher(None, text, own).ratio()
            for j, other in enumerate(originals):
                if j == idx or not other:
                    continue
                sim = difflib.SequenceMatcher(None, text, other).ratio()
                if sim >= cls._MISALIGN_SIM and sim > own_sim + cls._MISALIGN_MARGIN:
                    suspicious[idx] = f'疑似贴错行：与第 {j + 1} 条原文高度相似'
                    break
            if idx in suspicious:
                continue
            # 标记一致性：插值/标签被破坏是渲染级错误（游戏内报错），
            # 比长度悬殊更确定，违规原因同时作为重试的纠正指令
            probs = (markup_check.check_pair(own, text)
                     + markup_check.check_newline(own, text))
            if probs:
                suspicious[idx] = '标记校验未通过：' + '；'.join(probs)
                continue
            # 长度悬殊：漏译大半或多句合并进一条的典型信号
            lo, lt = len(own), len(text)
            if lo >= cls._SHORT_ORIG and (
                    lt < lo * cls._MIN_LEN_RATIO
                    or (lt > lo * cls._MAX_LEN_RATIO and lt - lo > 40)):
                suspicious[idx] = f'译文长度与原文悬殊（{lt} vs {lo} 字符）'
        return suspicious

    def translate_batch(self, items: List[dict], content_type: str = 'dialogue',
                        glossary_text: str = "", character_profiles: str = "",
                        context_before: List[dict] = None,
                        style_guide: str = "",
                        characters_text: str = "",
                        context_window_tokens: Optional[int] = None,
                        debug: bool = False) -> tuple[Optional[List[str]], List[dict]]:
        """批次翻译多句文本

        items: [{'original_text': ..., 'character': ...}]
        返回 (已匹配译文 {0基索引: 译文}, 术语列表, 未译出原因 {0基索引: reason},
              被拒译文 {0基索引: 译文})——被拒译文是 AI 返回过但内容校验
              未通过的版本，失败条目页面展示供人工修订/采用。
        解析不完整（句数不匹配）会自动重试并按 id 合并多次尝试的结果；
        重试耗尽仍缺失或内容校验存疑的条目不进 merged，原因进 fail_reasons。
        """
        if not self.client:
            raise ValueError("请先配置API Key")
        if not items:
            return [], []

        if content_type == 'ui':
            system_prompt = build_ui_system_prompt(glossary_text, style_guide=style_guide,
                                                   characters_text=characters_text)
        else:
            system_prompt = build_system_prompt(
                glossary_text=glossary_text,
                character_profile=character_profiles,
                style_guide=style_guide,
                characters_text=characters_text,
            )
        user_prompt = build_batch_user_prompt(items, context_before, content_type)

        if debug:
            print(f'\n{"="*50}')
            print(f'[批次翻译] 共 {len(items)} 句')
            print(f'[批次翻译] 系统提示词:\n{system_prompt[:500]}...')
            print(f'[批次翻译] 用户提示词:\n{user_prompt}')
            print(f'{"="*50}\n')

        # 输出长度不设上限（config.max_tokens 默认 None=不发参数）：
        # 任何显式小值都会截断译文/工具调用，缺省即模型默认上限。
        # 窗口余量由输入侧预算（TokenBudget.batch_src_token_budget）保证。
        max_tokens = self.config.max_tokens

        # Tool Calls：translations 用 {id, translation} 对象数组，靠 id 对齐
        n = len(items)
        tools = _submit_translations_tools()

        # 解析失败（句数不匹配）也重试：模型偶发漏译/多译，重新请求通常能恢复；
        # 重试只重发未译出/存疑的条目（带纠正 hint），已成功的不再浪费 token
        # 也不会被后一轮的新译文覆盖；多次尝试按 id 合并（同一句以最近一次
        # 返回为准），最后仍缺/存疑的条目随原因一并返回
        merged: Dict[int, str] = {}
        terms_all: List[dict] = []
        seen_terms: set = set()
        suspicious_all: Dict[int, str] = {}
        rejected_all: Dict[int, str] = {}  # 校验被拒的译文（失败条目页面展示用）
        send_items = items          # 本轮发送的条目（首轮全批，重试仅失败条目）
        send_map = None             # 重试时：子集索引 -> 原批索引
        current_user_prompt = user_prompt
        current_tools = tools
        last_usage: dict = {}
        batch_usages = []
        hit_truncation = False
        def _clean_salvaged() -> Dict[int, str]:
            return {
                idx: _strip_speaker_prefix(text, items[idx].get('character', ''))
                for idx, text in merged.items()
            }

        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                message = self._call_api(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": current_user_prompt}
                    ],
                    temperature=self.config.temperature,
                    max_tokens=max_tokens,
                    tools=current_tools,
                    # 注意：不能强制指定函数（{"type": "function", ...}），
                    # deepseek 思考模式会拒绝该 tool_choice（400），auto 下模型也会可靠调用
                    tool_choice="auto",
                    return_message=True,
                    task_type=content_type,
                )
            except RequestCancelledError as exc:
                if merged:
                    salvaged = _clean_salvaged()
                    remaining_indices = [idx for idx in range(n) if idx not in salvaged]
                    raise RequestCancelledError(
                        str(exc),
                        salvaged=salvaged,
                        terms=terms_all,
                        remaining_indices=remaining_indices,
                    ) from exc
                raise
            except StreamInterruptedError as exc:
                if merged:
                    salvaged = _clean_salvaged()
                    remaining_indices = [idx for idx in range(n) if idx not in salvaged]
                    raise StreamInterruptedError(
                        str(exc),
                        partial_received=True,
                        server_state_unknown=exc.server_state_unknown,
                        phase=exc.phase,
                        partial_message=exc.partial_message,
                        salvaged=salvaged,
                        terms=terms_all,
                        remaining_indices=remaining_indices,
                    ) from exc
                raise
            except ContextLengthError as exc:
                if len(send_items) > 1 or merged:
                    raise BatchSplitRequired(
                        str(exc), salvaged=_clean_salvaged(), terms=terms_all,
                        truncated=False, usage=last_usage,
                        can_split_remaining=(len(send_items) > 1),
                    ) from exc
                raise
            except OutputTruncatedError as exc:
                hit_truncation = True
                if exc.usage:
                    last_usage = exc.usage
                    batch_usages.append(last_usage)
                # 截断时先尝试抢救可完整解析且通过校验的条目，残缺 JSON 绝不入库
                if exc.partial_message is not None:
                    placed, terms, _, _ = self._parse_tool_response(
                        exc.partial_message, send_items)
                    if send_map is not None:
                        placed = {send_map[k]: v for k, v in placed.items()}
                    merged.update(placed)
                    for t in terms:
                        if t['en_term'] not in seen_terms:
                            seen_terms.add(t['en_term'])
                            terms_all.append(t)
                remaining_cnt = n - len(merged)
                if remaining_cnt == 0:
                    # 所有条目均已完整解析并通过校验，即使服务商返回 length 也不丢弃有效结果
                    break
                if merged or remaining_cnt > 1 or len(send_items) > 1:
                    raise BatchSplitRequired(
                        str(exc), salvaged=_clean_salvaged(), terms=terms_all,
                        truncated=True, usage=last_usage,
                        can_split_remaining=(remaining_cnt > 1 or len(send_items) > 1),
                    ) from exc
                raise
            except FatalAPIError as exc:
                if merged:
                    exc.salvaged = _clean_salvaged()
                    exc.terms = list(terms_all)
                raise
            except RetryExhaustedError as exc:
                if merged:
                    salvaged = _clean_salvaged()
                    remaining_indices = [idx for idx in range(n) if idx not in salvaged]
                    raise RetryExhaustedError(
                        str(exc),
                        attempts=exc.attempts,
                        reason=exc.reason,
                        retry_reasons=exc.retry_reasons,
                        salvaged=salvaged,
                        terms=terms_all,
                        remaining_indices=remaining_indices,
                    ) from exc
                raise
            except Exception as exc:
                if not merged:
                    raise
                # 后续补译请求失败时保留前面已经解析成功的句子，交由 service 落库。
                for idx in range(n):
                    if idx not in merged:
                        suspicious_all[idx] = f'补译请求失败: {exc}'
                break

            meta = getattr(self, 'last_response_meta', {}) or {}
            if meta.get('usage'):
                last_usage = meta['usage']
                batch_usages.append(last_usage)
            if meta.get('finish_reason') == 'length':
                hit_truncation = True

            placed, terms, suspicious, rejected = self._parse_tool_response(
                message, send_items)
            if send_map is not None:
                placed = {send_map[k]: v for k, v in placed.items()}
                suspicious = {send_map[k]: v for k, v in suspicious.items()}
                rejected = {send_map[k]: v for k, v in rejected.items()}
            merged.update(placed)
            for idx in placed:
                suspicious_all.pop(idx, None)  # 后续尝试正常译出的不再算存疑
                rejected_all.pop(idx, None)    # 后续尝试正常译出的不再算被拒
            suspicious_all.update(suspicious)
            rejected_all.update(rejected)
            for t in terms:
                if t['en_term'] not in seen_terms:
                    seen_terms.add(t['en_term'])
                    terms_all.append(t)

            # 整批发生输出截断且仍有未译出条目：直接触发拆批而非按原大小硬撞
            if hit_truncation and len(merged) < n and len(send_items) > 1:
                raise BatchSplitRequired(
                    '模型输出达到最大长度被截断，需拆分余项重试',
                    salvaged=_clean_salvaged(), terms=terms_all,
                    truncated=True, usage=last_usage,
                    can_split_remaining=True,
                )

            if len(merged) == n:
                break
            if attempt < self.MAX_RETRIES:
                # 若整批首轮颗粒无收（结构完全损坏且 >1 条），立即交上层二分拆批
                if attempt == 1 and not placed and not rejected and len(send_items) > 1:
                    raise BatchSplitRequired(
                        '整批返回结构无效，未解析出任何有效译文，将拆分批次重试',
                        salvaged=merged, terms=terms_all,
                        truncated=hit_truncation, usage=last_usage,
                    )
                # 未译出/存疑的条目带纠正指令重试：把失败原因写进该条
                # hint（贴着原文展示），比整批盲目重发更容易译对
                failing = [i for i in range(n) if i not in merged]
                if failing:
                    retry_items = []
                    for i in failing:
                        it = dict(items[i])
                        reason = suspicious_all.get(
                            i, '模型未返回该句译文')
                        base = it.get('hint') or ''
                        it['hint'] = (
                            (base + '；' if base else '')
                            + prompt_store.render(
                                'retry.batch_hint', reason=reason))
                        retry_items.append(it)
                    send_items = retry_items
                    send_map = failing
                    current_user_prompt = build_batch_user_prompt(
                        retry_items, context_before, content_type)
                    current_tools = _submit_translations_tools()
                print(f'[批次翻译] {n - len(merged)}/{n} 句未匹配，'
                      f'进行第 {attempt + 1}/{self.MAX_RETRIES} 次尝试...')

        # 兜底：剥掉模型误抄进译文开头的说话人标记（[角色]/【角色】/角色:）
        for idx, text in merged.items():
            merged[idx] = _strip_speaker_prefix(text, items[idx].get('character', ''))

        from usage_accounting import aggregate
        self.last_batch_telemetry = {
            'total_usage': aggregate(batch_usages),
            'sent': n,
            'missing': n - len(merged),
            'truncated': hit_truncation,
            'usage': last_usage,
        }

        fail_reasons = {i: suspicious_all.get(i, '模型未返回该句译文')
                        for i in range(n) if i not in merged}

        if debug:
            if fail_reasons:
                print(f'[批次翻译] {len(merged)}/{n} 句成功，'
                      f'{len(fail_reasons)} 句未译出（已重试 {self.MAX_RETRIES} 次）')
            else:
                print(f'[批次翻译] 成功解析 {n} 句')
            if terms_all:
                print(f'[批次翻译] 术语: {terms_all}')

        return merged, terms_all, fail_reasons, rejected_all

    def analyze_text(self, prompt: str, max_tokens: int = None,
                     temperature: float = None,
                     task_type: str = 'analysis') -> str:
        """分析文本（不使用翻译系统提示词）

        temperature: 判定类任务（预筛/复核）传 0——同一输入必须给出
        同一判定，否则全部重判时结果随机翻转；缺省用配置温度（创作类）
        task_type: API 日志分类标签（name_analysis/screener/graph/...），
        缺省 'analysis' 向后兼容
        """
        if not self.client:
            raise ValueError("请先配置API Key")

        if not prompt.strip():
            return ""

        return self._call_api(
            messages=[
                {"role": "system", "content": get_analysis_system_prompt()},
                {"role": "user", "content": prompt}
            ],
            temperature=(self.config.temperature if temperature is None
                         else temperature),
            # 输出不截断：config.max_tokens 默认 None=不发参数
            max_tokens=(self.config.max_tokens if max_tokens is None
                        else max_tokens),
            task_type=task_type,
        )

    def generate_style_guide(self, sample_text: str) -> str:
        """根据台词抽样生成作品风格指南"""
        if not sample_text.strip():
            return ""
        return self.analyze_text(build_style_guide_prompt(sample_text),
                                 task_type='style_guide')

    def test_connection(self) -> Dict[str, Any]:
        """测试API连接"""
        if not self.client:
            return {'success': False, 'error': '请先配置API Key'}

        try:
            preset = resolve_provider(
                getattr(self.config, 'provider', ''), self.config.api_base)
            is_anthropic = preset and preset.get('protocol') == 'anthropic'
            content = self._call_api(
                messages=[{"role": "user", "content": "Hello, this is a test."}],
                temperature=0.0,
                max_tokens=1024 if is_anthropic else 10,
                task_type='test',
            )
            return {
                'success': True,
                'model': self.config.model,
                'response': content
            }
        except Exception as e:
            return {'success': False, 'error': str(e)}
