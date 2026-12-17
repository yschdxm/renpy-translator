"""Token 预算统一计算、运行时消耗统计与共用动态分批规划

职责：
1. 精确组装与估算真实请求消耗（提示词 + 匹配术语/人名/风格/角色档案 + 参考行 + 工具定义 + 消息历史），
   明确记录估算方式（tiktoken / 启发式）并留出安全余量，绝不把估算当作模型容量。
2. 按 (模型配置标识, 任务阶段, 思考模式) 分别统计实际输入/输出 token、高分位输出比例、
   截断率、漏项率与延迟；思考消耗按服务商用量口径只计一次；缺失 usage 不记作 0。
3. 动态分批：同时满足输入预算、输出预算和阶段条数上限；稳定后缓慢放大，截断或漏项增多时收缩；
   接近容量时优先按文件/场景自然边界切分；优先缩减可选上下文，保留必需指令与待译原文；
   单条无法容纳时给出明确条目与容量缺口。
4. 精确去重辅助：仅合并请求依据完全一致的候选，结果按原始键独立回填。
"""

import json
import math
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import tiktoken

# BPE 编码器（cl100k_base，惰性加载；打包缺插件时降级启发式粗估）
_ENC = None
_ENC_FAILED = False


def tokenizer_mode() -> str:
    """明确返回当前使用的 token 估算方式。"""
    global _ENC, _ENC_FAILED
    if _ENC is None and not _ENC_FAILED:
        try:
            _ENC = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _ENC_FAILED = True
    return "tiktoken:cl100k_base" if _ENC is not None else "heuristic:chars_div_3"


def estimate_safety_margin_ratio() -> float:
    """非精确分词器时留出安全余量比例（cl100k_base 12%，启发式 25%）。"""
    return 0.12 if tokenizer_mode().startswith("tiktoken:") else 0.25


def count_tokens(text: str) -> int:
    """估算文本 token 数（编码器不可用时退化为 len//3 粗估）"""
    global _ENC, _ENC_FAILED
    if _ENC is None and not _ENC_FAILED:
        try:
            _ENC = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _ENC_FAILED = True
    if not text:
        return 0
    if _ENC is None:
        return max(1, len(text) // 3)
    return len(_ENC.encode(text))


def estimate_messages_tokens(messages: list, tools: Optional[list] = None) -> int:
    """估算完整消息历史 + 工具定义的真实输入 token 数（含消息帧开销）。"""
    total = 3  # 对话根帧
    for msg in messages or ():
        total += 4  # role + framing
        if isinstance(msg, dict):
            content = msg.get('content')
            if isinstance(content, str):
                total += count_tokens(content)
            elif isinstance(content, list):
                total += count_tokens(json.dumps(content, ensure_ascii=False))
            tcs = msg.get('tool_calls')
            if tcs:
                total += count_tokens(json.dumps(tcs, ensure_ascii=False))
        else:
            content = getattr(msg, 'content', None)
            if isinstance(content, str):
                total += count_tokens(content)
            tcs = getattr(msg, 'tool_calls', None)
            if tcs:
                for tc in tcs:
                    fn = getattr(tc, 'function', None)
                    total += count_tokens(getattr(fn, 'name', '') or '')
                    total += count_tokens(getattr(fn, 'arguments', '') or '') + 8
    if tools:
        total += count_tokens(json.dumps(tools, ensure_ascii=False)) + 16
    return total


def compute_effective_max_tokens(
    messages: list,
    tools: Optional[list],
    *,
    window_tokens: Optional[int],
    requested_max_tokens: Optional[int],
    independent_output: bool = False,
) -> Optional[int]:
    """按最终组装的完整消息与工具定义，动态收敛本次请求的 max_tokens。

    - 输入/输出独立限制的服务商：保持用户配置的最大输出长度；
    - 共享上下文窗口的服务商：按 剩余输出容量 = 窗口 - 完整输入估算 - 安全余量 收敛，
      确保 完整输入 + 本次 max_tokens 绝不超过上下文窗口；无剩余空间时抛出 ContextLengthError。
    """
    if requested_max_tokens is None or type(requested_max_tokens) is not int or requested_max_tokens <= 0:
        return requested_max_tokens
    if independent_output or type(window_tokens) is not int or window_tokens <= 0:
        return requested_max_tokens

    actual_input = estimate_messages_tokens(messages, tools=tools)
    margin = max(64, int(math.ceil(actual_input * estimate_safety_margin_ratio())))
    remaining = window_tokens - actual_input - margin
    if remaining <= 0:
        from llm_client import ContextLengthError
        raise ContextLengthError(
            f'完整请求输入（估算 {actual_input:,} Tokens + 安全余量 {margin:,} Tokens）'
            f'已超出模型上下文窗口 {window_tokens:,} Tokens，无剩余输出空间。'
        )
    return min(requested_max_tokens, remaining)


def extract_effective_usage(usage: Optional[dict]) -> tuple[Optional[int], Optional[int]]:
    """按服务商统一口径提取 (actual_input_tokens, actual_output_tokens)。

    - 思考消耗只计一次：OpenAI/DeepSeek/Anthropic 的 completion_tokens / output_tokens
      已包含计入额度的思考消耗；仅当提供商额外上报且大于 completion_tokens 时取较大值。
    - 缺失 usage 返回 (None, None)，绝不记作 0。
    """
    if not isinstance(usage, dict) or not usage:
        return None, None
    in_tok = usage.get('prompt_tokens')
    if in_tok is None:
        in_tok = usage.get('input_tokens')
    out_tok = usage.get('completion_tokens')
    if out_tok is None:
        out_tok = usage.get('output_tokens')

    parsed_in = int(in_tok) if (type(in_tok) is int and in_tok > 0) else None
    parsed_out = int(out_tok) if (type(out_tok) is int and out_tok > 0) else None
    if parsed_out is not None:
        reasoning = usage.get('reasoning_tokens')
        if reasoning is None and isinstance(usage.get('completion_tokens_details'), dict):
            reasoning = usage['completion_tokens_details'].get('reasoning_tokens')
        if type(reasoning) is int and reasoning > parsed_out:
            parsed_out = reasoning
    return parsed_in, parsed_out


class SingleItemOverflowError(ValueError):
    """单条待译内容即使剔除全部可选上下文仍超过模型配置容量。"""

    def __init__(self, item_id, needed_tokens: int, available_tokens: int,
                 detail: str = ''):
        self.item_id = item_id
        self.needed_tokens = needed_tokens
        self.available_tokens = available_tokens
        self.deficit_tokens = max(1, needed_tokens - max(0, available_tokens))
        msg = (
            f'条目 #{item_id} 超出当前模型配置容量：单条请求估算需 {needed_tokens:,} Tokens，'
            f'可用上限仅 {max(0, available_tokens):,} Tokens（缺口 {self.deficit_tokens:,} Tokens）。'
        )
        if detail:
            msg += f' {detail}'
        super().__init__(msg)


class TokenBudget:
    """统一 token 预算计算（兼容既有调用点与新版动态规划）"""

    PROMPT_TEMPLATE_TOKENS = 270   # 系统提示词模板（单句/上下文场景）
    BATCH_FIXED_TOKENS = 1000      # 批次模板 + 前文参考 + tool schema
    NAME_PROMPT_OVERHEAD = 800     # 人名分析提示词开销
    NAME_OUTPUT_RESERVE = 2000     # 人名分析输出预留（仅输入侧分批，不发 API）
    NAME_MAX_INPUT_LINES = 300     # 人物分析台词抽样上限
    CONTEXT_LINE_TOKENS = 50       # 每行上下文（原文 + 译文 + 角色名）
    NAME_LINE_TOKENS = 20          # 每条台词（英文平均）
    OUTPUT_RATIO = 1.2             # 输出 / 原文放大系数
    OUTPUT_FLOOR = 300             # 输出基础余量（格式开销）
    NAME_USAGE_RATIO = 0.6         # 人名分析安全系数（只用 60% 可用空间）

    def __init__(self, window_tokens: int):
        self.window_tokens = int(window_tokens)

    def batch_src_token_budget(self, glossary_tokens: int = 0,
                               profile_tokens: int = 0,
                               declared_max_tokens: int = 0,
                               *, output_ratio: Optional[float] = None,
                               safety_margin: int = 0,
                               independent_output: bool = False) -> int:
        """批次原文 token 上限。

        共享窗口约束：固定开销 + 原文 + 输出(原文×ratio + OUTPUT_FLOOR) + 安全余量 ≤ 窗口；
        且输出 ≤ declared_max_tokens（若显式声明 > 0）。
        """
        ratio = output_ratio if (output_ratio and output_ratio > 0) else self.OUTPUT_RATIO
        fixed = self.BATCH_FIXED_TOKENS + glossary_tokens + profile_tokens + safety_margin
        if independent_output:
            window_cap = int(self.window_tokens - fixed)
        else:
            window_cap = int((self.window_tokens - fixed - self.OUTPUT_FLOOR) / (1 + ratio))
        if not declared_max_tokens or declared_max_tokens <= 0:
            return max(0, window_cap)
        declared_cap = int((declared_max_tokens - self.OUTPUT_FLOOR) / ratio)
        return max(0, min(window_cap, declared_cap))

    def context_line_count(self, glossary_tokens: int = 0,
                           profile_tokens: int = 0,
                           min_lines: int = 3, max_lines: int = 20) -> int:
        """按剩余窗口动态计算可携带的上下文行数"""
        fixed = self.PROMPT_TEMPLATE_TOKENS + glossary_tokens + profile_tokens
        available = self.window_tokens - fixed
        count = max(min_lines, available // self.CONTEXT_LINE_TOKENS)
        return min(count, max_lines)

    def name_batch_size(self, total_lines: int) -> int:
        """人名分析每段台词条数（可用空间的 60%，安全余量）"""
        available = (self.window_tokens - self.NAME_PROMPT_OVERHEAD
                     - self.NAME_OUTPUT_RESERVE)
        size = max(10, int(available * self.NAME_USAGE_RATIO
                           / self.NAME_LINE_TOKENS))
        return min(size, total_lines)


# ---- 运行时统计与自适应分批 ----

# 各阶段冷启动起始值与内部上限（dialogue/ui 以原 100 作为首版内部上限）
STAGE_BATCH_LIMITS: dict[str, tuple[int, int]] = {
    'dialogue': (32, 100),
    'ui': (40, 100),
    'name_review_smart': (32, 80),
    'name_review_deep': (20, 40),
    'name_review_r2': (8, 16),
    'name_review_r3': (4, 8),
    'embedded_coarse': (40, 80),
    'embedded_refine': (6, 8),
}


@dataclass
class _StageBucket:
    start_cap: int
    max_cap: int
    current_cap: int
    ratios: deque = field(default_factory=lambda: deque(maxlen=32))
    out_per_item: deque = field(default_factory=lambda: deque(maxlen=32))
    in_tokens: deque = field(default_factory=lambda: deque(maxlen=32))
    out_tokens: deque = field(default_factory=lambda: deque(maxlen=32))
    latencies_ms: deque = field(default_factory=lambda: deque(maxlen=32))
    stable_streak: int = 0
    truncations: int = 0
    total_batches: int = 0
    missing_items_total: int = 0
    sent_items_total: int = 0


class BatchRuntimeTracker:
    """按 (model_key, stage, thinking) 统计真实消耗并平滑调整批次容量。"""

    COLD_START_MIN_SAMPLES = 5

    def __init__(self):
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str, str], _StageBucket] = {}

    def _get_bucket_locked(self, model_key: str, stage: str, thinking: str) -> _StageBucket:
        key = (model_key or 'default', stage or 'dialogue', thinking or 'default')
        b = self._buckets.get(key)
        if b is None:
            start, max_c = STAGE_BATCH_LIMITS.get(stage, (24, 100))
            # 开启思考模式时冷启动更保守，留足思考输出额度
            if thinking == 'enabled' and stage in ('dialogue', 'ui'):
                start = max(12, start // 2)
            b = _StageBucket(start_cap=start, max_cap=max_c, current_cap=start)
            self._buckets[key] = b
        return b

    def current_limits(self, model_key: str, stage: str, thinking: str) -> dict:
        """返回当前推荐的 (item_cap, output_ratio, output_per_item_p85, samples)。"""
        with self._lock:
            b = self._get_bucket_locked(model_key, stage, thinking)
            samples = len(b.ratios)
            if samples < self.COLD_START_MIN_SAMPLES:
                # 历史不足时保守，不激进压缩输出额度
                base_ratio = 1.6 if thinking == 'enabled' else 1.35
                est_ratio = max(base_ratio, max(b.ratios) if b.ratios else base_ratio)
            else:
                sorted_r = sorted(b.ratios)
                idx = min(len(sorted_r) - 1, int(math.ceil(len(sorted_r) * 0.85)) - 1)
                est_ratio = max(1.15, sorted_r[idx] * 1.1)

            p85_item = 0.0
            if b.out_per_item:
                s_item = sorted(b.out_per_item)
                idx = min(len(s_item) - 1, int(math.ceil(len(s_item) * 0.85)) - 1)
                p85_item = s_item[idx]

            return {
                'item_cap': b.current_cap,
                'max_cap': b.max_cap,
                'output_ratio': est_ratio,
                'output_per_item_p85': p85_item,
                'samples': samples,
                'truncations': b.truncations,
                'stable_streak': b.stable_streak,
            }

    def record(self, model_key: str, stage: str, thinking: str, *,
               sent_items: int, missing_items: int = 0,
               src_tokens: int = 0, usage: Optional[dict] = None,
               truncated: bool = False, latency_ms: Optional[int] = None) -> None:
        """记录单批真实运行结果，更新动态容量建议。缺失 usage 不记作 0。"""
        in_tok, out_tok = extract_effective_usage(usage)
        with self._lock:
            b = self._get_bucket_locked(model_key, stage, thinking)
            b.total_batches += 1
            b.sent_items_total += max(0, sent_items)
            b.missing_items_total += max(0, missing_items)

            if in_tok is not None:
                b.in_tokens.append(in_tok)
            if out_tok is not None:
                b.out_tokens.append(out_tok)
                if src_tokens > 0:
                    ratio = max(0.5, min(8.0, out_tok / max(1, src_tokens)))
                    b.ratios.append(ratio)
                if sent_items > 0:
                    b.out_per_item.append(out_tok / sent_items)
            if latency_ms is not None and latency_ms >= 0:
                b.latencies_ms.append(latency_ms)

            missing_rate = (missing_items / sent_items) if sent_items > 0 else 0.0
            if truncated or missing_rate >= 0.15:
                if truncated:
                    b.truncations += 1
                b.stable_streak = 0
                # 出现截断或高漏项：立刻收缩批次上限（至少留 1）
                shrink_base = min(b.current_cap, max(1, sent_items))
                b.current_cap = max(1, int(math.floor(shrink_base * 0.6)))
            elif missing_items == 0 and sent_items > 0:
                b.stable_streak += 1
                # 连续稳定 2 批后缓慢放大，不超过阶段硬上限
                if b.stable_streak >= 2 and b.current_cap < b.max_cap:
                    step = max(2, int(math.ceil(b.current_cap * 0.2)))
                    b.current_cap = min(b.max_cap, b.current_cap + step)
                    b.stable_streak = 0
            else:
                # 少量漏项：保持当前容量，重置连胜
                b.stable_streak = 0


# 进程级共享运行时统计器（对话/UI/人名审查/内嵌审查各自按 stage 分桶互不串扰）
RUNTIME_TRACKER = BatchRuntimeTracker()


def plan_dynamic_batch(
    remaining_items: list,
    *,
    window_tokens: int,
    max_output_tokens: Optional[int],
    fixed_tokens: int,
    item_tokens_fn: Callable[[Any], int],
    profile_tokens_fn: Optional[Callable[[Any, set], int]] = None,
    boundary_key_fn: Optional[Callable[[Any], Any]] = None,
    stage: str = 'dialogue',
    model_key: str = 'default',
    thinking: str = 'default',
    independent_output: bool = False,
    tracker: Optional[BatchRuntimeTracker] = None,
    hard_item_cap: Optional[int] = None,
    min_output_reserve: int = 300,
) -> list:
    """从 remaining_items 头部动态规划下一批条目。

    同时约束：
    1. 输入 + 计划输出 + 安全余量 ≤ 上下文窗口（共享窗口）或输入 + 安全余量 ≤ 上下文窗口（独立窗口）
    2. 计划输出 ≤ 最大输出长度
    3. 批内条数 ≤ 动态阶段上限（并受 hard_item_cap 约束）
    接近容量（≥70%）时优先在文件/场景自然边界切分。
    单条仍超限时抛出 SingleItemOverflowError 标明条目与缺口。
    """
    if not remaining_items:
        return []

    rt = tracker or RUNTIME_TRACKER
    limits = rt.current_limits(model_key, stage, thinking)
    item_cap = limits['item_cap']
    if hard_item_cap is not None and hard_item_cap > 0:
        item_cap = min(item_cap, hard_item_cap)
    output_ratio = limits['output_ratio']
    output_per_item_p85 = limits['output_per_item_p85']
    margin_ratio = estimate_safety_margin_ratio()

    eff_window = int(window_tokens)
    eff_max_out = int(max_output_tokens) if (max_output_tokens and max_output_tokens > 0) else 0
    safety_tokens = max(128, int(eff_window * margin_ratio * 0.5))

    def _planned_output(src_tok: int, count: int) -> int:
        by_ratio = int(math.ceil(src_tok * output_ratio)) + min_output_reserve
        by_item = int(math.ceil(count * output_per_item_p85)) + 64 if output_per_item_p85 > 0 else 0
        est = max(by_ratio, by_item)
        if eff_max_out > 0:
            return min(est, eff_max_out)
        return est

    def _fits(src_tok: int, prof_tok: int, count: int) -> tuple[bool, int, int]:
        input_est = int(math.ceil((fixed_tokens + prof_tok + src_tok) * (1 + margin_ratio)))
        out_raw = int(math.ceil(src_tok * output_ratio)) + min_output_reserve
        if output_per_item_p85 > 0 and count > 1:
            out_raw = max(out_raw, int(math.ceil(count * output_per_item_p85)) + 64)

        if eff_max_out > 0 and out_raw > eff_max_out:
            # 单条时允许模型在 max_output_tokens 内尽力输出，只要输入不越界且单条本身输出预估未严重超限
            if count > 1 or src_tok > eff_max_out:
                return False, out_raw, eff_max_out

        out_budget = _planned_output(src_tok, count)
        if independent_output:
            needed = input_est + safety_tokens
        else:
            needed = input_est + out_budget + safety_tokens
        return needed <= eff_window, needed, eff_window

    batch = []
    used_src = 0
    used_prof = 0
    seen_profiles: set = set()
    prev_boundary = None

    for item in remaining_items:
        it_tok = max(1, int(item_tokens_fn(item)))
        add_prof = int(profile_tokens_fn(item, seen_profiles)) if profile_tokens_fn else 0
        boundary = boundary_key_fn(item) if boundary_key_fn else None

        if batch:
            if len(batch) >= item_cap:
                break
            fits, _, _ = _fits(used_src + it_tok, used_prof + add_prof, len(batch) + 1)
            if not fits:
                break
            # 接近容量（≥70% 条数或 ≥70% 窗口/输出预算）时优先按自然边界切分
            if boundary is not None and prev_boundary is not None and boundary != prev_boundary:
                cur_in = int(math.ceil((fixed_tokens + used_prof + used_src) * (1 + margin_ratio)))
                cur_out = _planned_output(used_src, len(batch))
                near_count = len(batch) >= max(4, int(item_cap * 0.7))
                near_win = (cur_in + (0 if independent_output else cur_out) + safety_tokens) >= int(eff_window * 0.7)
                near_out = eff_max_out > 0 and cur_out >= int(eff_max_out * 0.7)
                if near_count or near_win or near_out:
                    break
        else:
            # 首条就放不下：显式报告条目与容量缺口
            fits, needed, avail = _fits(it_tok, add_prof, 1)
            if not fits:
                item_id = item.get('id', '?') if isinstance(item, dict) else getattr(item, 'id', '?')
                raise SingleItemOverflowError(
                    item_id, needed, avail,
                    detail=f'估算方式：{tokenizer_mode()}；请调大上下文窗口或最大输出长度，或拆分超长条目。',
                )

        batch.append(item)
        used_src += it_tok
        used_prof += add_prof
        if profile_tokens_fn:
            # profile_tokens_fn 内部或调用方可更新 seen_profiles；此处确保幂等
            pass
        prev_boundary = boundary

    return batch


def trim_context_to_budget(
    context_lines: list,
    *,
    available_tokens: int,
    format_line_fn: Optional[Callable[[dict], str]] = None,
    prefer_recent: bool = True,
) -> list:
    """按可用 token 预算裁减可选参考行，默认优先保留离待译句最近的上下文。"""
    if not context_lines or available_tokens <= 0:
        return []
    fmt = format_line_fn or (
        lambda r: f"{r.get('character', '')} {r.get('original_text', '')} {r.get('translated_text', '')}"
    )
    ordered = list(reversed(context_lines)) if prefer_recent else list(context_lines)
    kept = []
    used = 0
    for row in ordered:
        tok = count_tokens(fmt(row)) + 6
        if used + tok > available_tokens:
            break
        used += tok
        kept.append(row)
    if prefer_recent:
        kept.reverse()
    return kept


def dedup_identical_candidates(items: list, key_fn: Callable[[Any], Any]) -> tuple[list, dict]:
    """仅合并请求依据完全一致的候选；返回 (去重代表列表, {dedup_key: [原条目, ...]})。

    不同源码位置、上下文或角色存在差异时保留独立请求；结果须按原始键分别校验回填。
    """
    representatives = []
    groups: dict = {}
    for item in items:
        dk = key_fn(item)
        if dk not in groups:
            groups[dk] = [item]
            representatives.append(item)
        else:
            groups[dk].append(item)
    return representatives, groups
