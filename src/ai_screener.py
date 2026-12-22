"""AI 预筛：粗筛（带代码上下文 + 自评置信度）+ agentic 精审（tool calling 循环）

阶段 1（粗筛）：分批发送候选及出处 ±6 行代码，一次调用判定 keep/drop
并自评 confident；不置信的进入阶段 2。
阶段 2（精审）：对 uncertain 候选分批并发处理，AI 可通过 read_code /
search_code 工具自由查看源码（多轮循环，上限 10 轮），最后 submit_verdicts
提交判决（含理由）。

失败即抛错（粗筛批次失败、精审批次失败、判决未覆盖全部候选），
不做启发式降级——自用工具，失败要大声暴露。
"""

import hashlib
import json

import prompt_store
import random
import re
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

from config_manager import is_independent_output_limit
from llm_client import (
    ContextLengthError, FatalAPIError, OutputTruncatedError,
    RequestCancelledError, RetryExhaustedError, StreamInterruptedError,
    get_request_context, run_with_request_context,
)
from token_budget import (
    RUNTIME_TRACKER, SingleItemOverflowError, count_tokens,
    estimate_messages_tokens, estimate_safety_margin_ratio,
    extract_effective_usage, plan_dynamic_batch,
)

_EVIDENCE_LOCAL = threading.local()

SCREENER_ALGO_VERSION = '2'
SCREENER_PROMPTS = (
    'screener.coarse_a', 'screener.coarse_b', 'screener.coarse_c',
    'screener.refine_system', 'screener.anchor_section',
    'screener.verdict_partial_followup', 'screener.verdict_text_followup',
    'screener.round_limit_force',
)

_CITATION_RE = re.compile(r'([^\s,;()\[\]"\']+\.(?:rpy|py)):([1-9]\d*)\b', re.I)
_DISPLAY_CODE_RE = re.compile(
    r'\b(?:text|textbutton|tooltip|notify|label|renpy\.say|renpy\.notify|'
    r'renpy\.input|Show|Notify|Text|_\()\b|_\s*\(',
)
_NONDISPLAY_CODE_RE = re.compile(
    r'==|!=|\bin\b|\[|\.\s*get\s*\(|(?:image|scene|show|play|audio|define|default)\s',
)


def current_prompt_version() -> str:
    return prompt_store.prompt_signature(*SCREENER_PROMPTS)


def model_cache_id(translator) -> str:
    cfg = getattr(translator, 'config', None)
    if cfg is None:
        return ''
    return '|'.join([
        str(getattr(cfg, 'config_name', '') or ''),
        str(getattr(cfg, 'provider', '') or ''),
        str(getattr(cfg, 'model', '') or ''),
        str(getattr(cfg, 'thinking', 'default') or 'default'),
    ])

# agentic 精审工具 schema
_TOOLS = [
    {"type": "function", "function": {
        "name": "read_code",
        "description": "读取游戏源码文件的一段（按行区间，带行号返回）。用于查看字符串候选周边的完整上下文（函数定义、数据结构、屏幕布局等）。",
        "parameters": {"type": "object", "properties": {
            "file": {"type": "string", "description": "相对游戏 game/ 目录的文件路径，如 definitions/phone.rpy"},
            "start_line": {"type": "integer", "description": "起始行（1-based）"},
            "end_line": {"type": "integer", "description": "结束行（含），单次最多 200 行"}},
         "required": ["file", "start_line", "end_line"]}}},
    {"type": "function", "function": {
        "name": "search_code",
        "description": "在游戏全部源码中做子串搜索，返回匹配行及前后各 2 行上下文（文件:行号:内容）。用于查清一个字符串在哪里被使用、是否会被显示给玩家。注意：是纯子串匹配（短词会命中更长的字符串），结果超过 20 处时会显示总数并截断，此时应用更长或带引号的 query 重搜。",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "搜索子串（建议用候选的完整原文，短词容易误命中）"}},
         "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "trace_symbol",
        "description": "追踪一个符号（变量/screen/函数名）的定义点与全部引用点，每个引用点带用途分类（display=显示/nondisplay=逻辑/容器传递/函数参数等）。用于回答『这个字符串经过变量传递最终流向了哪里』——比反复 search_code 拼数据流更直接。",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "符号名（标识符），如 mood_text、stats_screen"}},
         "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "submit_verdicts",
        "description": "提交本批候选字符串的最终判定",
        "parameters": {"type": "object", "properties": {
            "verdicts": {"type": "array", "items": {"type": "object", "properties": {
                "id": {"type": "integer"},
                "keep": {"type": "boolean", "description": "true=玩家可见应当翻译，false=噪音不翻译"},
                "reason": {"type": "string", "description": "一句话中文理由"},
                "evidence": {"type": "string", "description": "判定依据的代码位置（file:line，可空格分隔多个），必须来自工具实际查到的代码"},
                "apply": {"type": "string", "enum": ["table", "wrap"], "description": "可选。仅当你有明确证据表明该字符串会被拼接/格式化进更大文本（翻译表整串匹配会失效）时填 wrap；其余情况不要填"}},
             "required": ["id", "keep", "reason", "evidence"]}}},
         "required": ["verdicts"]}}},
]

# 粗筛提示词三变体（任务等价、措辞不同）：票间去相关性来自输入差异
# （确定性洗牌 + 变体），而非温度——判定任务全部 temperature=0。
# 模板正文在 prompt_store（可自定义），三变体须保持互异
_COARSE_IDS = ('screener.coarse_a', 'screener.coarse_b', 'screener.coarse_c')

# 粗筛 reason 枚举码 → 中文文案（码表经 12,649 条真实判定实证校验）。
# 模型只输出单字母码（自由文本理由平均 28.8 字，是粗筛输出 token 大头），
# 中文在 _coarse_vote 解析处映射回，入库/展示/复核链路不变。
# 未知码、旧版自由文本、自定义提示词输出原样保留（不丢信息）。
_COARSE_REASON_CN = {
    'V': '界面文本',            # 界面/按钮/菜单选项/列表项
    'M': '消息/叙事文本',        # 对话/旁白/通知/帖子
    'H': '提示/帮助文本',        # tooltip/条件不足/不可用原因/输入提示
    'T': '标题/显示名称',        # 角色名/称号/物品/房间/职位/章节标题
    'D': '描述文本',            # 物品/技能/属性说明 description
    'K': '键名/内部标识',        # 字典/映射键、参数值标识（姿势/话题键）
    'P': '路径/资源名称',        # 文件路径/图像标签/图标/音频资源名
    'F': '格式模板/代码标记',    # 非显示格式串/变量占位
    'N': '纯数字/时间/符号',     # 纯数字/时间标记/纯符号
    'C': '代码/技术字符串',      # 代码表达式/逻辑条件串/配置/日志
}


def _coarse_reason_cn(value: str) -> str:
    """粗筛 reason 码 → 中文；未知值（旧中文/自由文本/空串）原样保留"""
    raw = str(value)
    return _COARSE_REASON_CN.get(raw.strip().upper(), raw)


class ScreeningCancelled(Exception):
    """AI 预筛/精审被取消（cancel_event 置位）"""


def _valid_verdicts(entries, allowed):
    """Reject missing/ambiguous votes (including JSON strings like "false")."""
    valid, seen = {}, set()
    for entry in entries if isinstance(entries, list) else ():
        key = entry.get('id') if isinstance(entry, dict) else None
        if type(key) is not int or key not in allowed:
            continue
        if key in seen:
            valid.pop(key, None)
            continue
        seen.add(key)
        if type(entry.get('keep')) is bool:
            valid[key] = entry
    return valid.values()


class AIScreener:
    """内嵌文本 AI 预筛器"""

    # 精审单批最大 tool 循环轮数。按实测校准：部分模型不批查
    # （每轮只有 1-2 个工具调用），16 轮 × ~2 次 ≈ 30 次查询，
    # 摊 6 条候选每条 ~5 次——与"4 轮 × 6 并行"的设计预算等价
    MAX_ROUNDS = 16
    REFINE_CONCURRENCY = 3
    COARSE_BATCH = 40
    # 精审批量必须小：每条判决都要求引用证据，批大了模型在轮数上限内
    # 查不完，被强制交卷的半成品判决会把双跑不一致率推高（实测 15 条/批
    # 时几乎每批触发 10 轮上限、42% 不一致）
    REFINE_BATCH = 6

    def __init__(self, translator, game_root: str, logger=None,
                 source_tree=None):
        from embedded_strings import resolve_source_root
        from source_tree import SourceTree
        self.translator = translator
        self.game_root = Path(game_root)
        # 调用方传入的是 find_candidates 的 rel_file 基准（可能是 game/game），
        # 只有传入项目根时才需要再下一层
        self.game_sub = resolve_source_root(self.game_root)
        self.logger = logger
        # 源码缓存：静态分流/粗筛片段/精审工具共用一棵树（一次实例即一次调用）
        self._tree = source_tree or SourceTree(str(self.game_sub))
        self._pool = ThreadPoolExecutor(max_workers=self.REFINE_CONCURRENCY)
        self._cancel_event = None  # screen_all/_refine_screen 调用时设置
        self._analyzer = None      # UsageAnalyzer 惰性自建（trace_symbol 工具）
        self._thread_local = threading.local()

    def close(self):
        """关闭精审线程池（不等待在飞任务；screener 为一次性使用）"""
        self._pool.shutdown(wait=False)

    def _check_cancel(self):
        if self._cancel_event is not None and self._cancel_event.is_set():
            raise ScreeningCancelled('AI 预筛已取消')

    def _log(self, msg):
        if self.logger:
            self.logger.info(msg, panel='ui')

    # ========== 总入口 ==========

    def screen_all(self, candidates: list, progress: dict, cancel_event=None,
                   static_only: bool = False):
        """规则分流 → 粗筛 → 精审全流程（同步，在线程池中调用）

        progress: 共享进度字典 {phase, done, total, finished}
        cancel_event: 可选 threading.Event，批次间检查，置位则抛
            ScreeningCancelled（已写入的判定保留在候选对象上，由调用方
            决定是否入库）
        static_only=True：只做零 token 规则分流（「跳过 AI 预筛」选项）——
            静态 unknown 候选保持未决，交人工复核或按需精判；
            translator 可为 None。
        结果写回候选的 ai_keep / ai_confident / ai_reason。
        """
        self._cancel_event = cancel_event
        try:
            targets = self._static_screen(candidates, progress)
            if targets and not static_only:
                self._check_cancel()
                self._coarse_screen(targets, progress)
                self._check_cancel()
                self._refine_screen(targets, progress)
            # 危险用途标记（static_danger）由 pipeline 随判定一起入库，
            # 前端以独立 ⚠ 徽标展示，不拼进 reason（避免与 AI 核实结论矛盾）
        finally:
            progress['finished'] = True

    # ========== 阶段 0：静态规则分流 ==========

    def _static_screen(self, candidates: list, progress: dict):
        """规则分流：确定 keep/drop 的直接写回，返回需交 AI 的候选"""
        from usage_rules import KEEP, DROP, RULE_REASON_PREFIX, UsageAnalyzer
        progress.update(phase='规则分流', done=0, total=len(candidates))
        # 复用源码缓存，不再全树重读；留存实例供精审 trace_symbol 工具复用。
        # 分流可能跑几分钟：把进度回调接进共享进度字典，界面进度条才动
        self._analyzer = UsageAnalyzer(str(self.game_root),
                                       files=self._tree.as_dict())
        self._analyzer.classify_all(
            candidates, on_step=lambda done, _total: progress.update(done=done))
        progress['done'] = len(candidates)

        targets = []
        kept = dropped = 0
        for c in candidates:
            if c.static_verdict == KEEP:
                c.ai_keep, c.ai_confident = True, True
                c.ai_reason = RULE_REASON_PREFIX + c.static_reason
                kept += 1
            elif c.static_verdict == DROP:
                c.ai_keep, c.ai_confident = False, True
                c.ai_reason = RULE_REASON_PREFIX + c.static_reason
                dropped += 1
            else:
                targets.append(c)
        self._log(f'规则分流: 确定保留 {kept} / 确定丢弃 {dropped} / '
                  f'交 AI 判定 {len(targets)}')
        return targets

    # ========== 阶段 1：粗筛（多票级联） ==========

    def _snippet(self, c, ctx: int = 6) -> str:
        """候选前后 ctx 行代码（带行号）"""
        lines = self._tree.lines(c.rel_file)
        if not lines:
            # rel_file 不在源码树内（如 game/ 之外的文件）：回退直读绝对路径
            try:
                lines = Path(c.file).read_text(
                    encoding='utf-8', errors='ignore').split('\n')
            except OSError:
                return ''
        start = max(0, c.line - 1 - ctx)
        end = min(len(lines), c.line + ctx)
        return '\n'.join(f'{i + 1:>5}│{lines[i]}' for i in range(start, end))

    # True 时固定三票；默认自适应——前两票一致即定案，只给分裂条目投第三票
    # （结局与固定三票等价：第三票只在分裂时才有意义），省 1/3 调用
    COARSE_ALWAYS_3 = False

    _KIND_CN = {'display': '显示', 'nondisplay': '非显示', 'format': '格式化',
                'fragment': '拼接', 'assign': '赋值', 'unknown': '未分类'}

    def _evidence(self, c) -> dict:
        """从静态分析的出现点证据蒸馏判定输入：全景统计 + 分类样本

        静态能算的不让 LLM 猜：出现点计数与用途分类是确定性扫描的结果，
        直接给出结论比让模型从裸代码里数出现点更准、更省 token。
        """
        sites = getattr(c, 'static_sites', None) or []
        if not sites:
            return {}
        counts = {}
        samples = {}
        for s in sites:
            k = s['kind']
            counts[k] = counts.get(k, 0) + 1
            samples.setdefault(k, []).append(s)
        parts = [f'{self._KIND_CN.get(k, k)} {n}' for k, n in counts.items()]
        panorama = f"出现点 {len(sites)} 处：" + ' / '.join(parts)
        if getattr(c, 'static_sites_truncated', False):
            panorama += '（截断，还有更多未列出）'
        examples = []
        for k, group in samples.items():
            for s in group[:3]:
                examples.append({'site': s['site'],
                                 'role': self._KIND_CN.get(k, k),
                                 'line': s['text']})
        return {'panorama': panorama, 'examples': examples[:8]}

    def _is_independent_output(self) -> bool:
        cfg = getattr(self.translator, 'config', None)
        return is_independent_output_limit(
            getattr(cfg, 'provider', '') or '',
            getattr(cfg, 'api_base', '') or '',
        )

    def _coarse_screen(self, candidates: list, progress: dict):
        items = []
        for i, c in enumerate(candidates):
            item = {
                'id': i, 'text': c.text, 'hint': c.hint, 'kind': c.kind,
                'code': self._snippet(c),
            }
            ev = self._evidence(c)
            if ev:
                item['evidence'] = ev
            if getattr(c, 'static_danger', False):
                item['warning'] = (
                    '该字符串另有比较/键名/资源引用等非显示用途（'
                    + c.static_reason + '）。这些用途不受翻译影响：选中的'
                    '字符串默认写入翻译表（不改源码），逻辑代码仍使用原文值，'
                    '只有显示给玩家时才替换为译文')
            items.append(item)

        votes = {i: [] for i in range(len(items))}  # id -> [(keep, reason)]
        progress.update(phase='粗筛', done=0, total=len(items))

        def _plan_next_coarse_batch(rem: list) -> list:
            if not rem:
                return []
            cfg = getattr(self.translator, 'config', None)
            raw_win = getattr(cfg, 'max_context', None)
            raw_out = getattr(cfg, 'max_tokens', None)
            if not (type(raw_win) is int and raw_win > 0):
                return rem[:self.COARSE_BATCH]
            max_out = raw_out if (type(raw_out) is int and raw_out > 0) else 8192
            thinking = getattr(cfg, 'thinking', 'default')
            thinking = thinking if isinstance(thinking, str) else 'default'
            m_key = model_cache_id(self.translator) or 'default'
            try:
                return plan_dynamic_batch(
                    rem,
                    window_tokens=raw_win,
                    max_output_tokens=max_out,
                    fixed_tokens=900,
                    item_tokens_fn=lambda it: count_tokens(json.dumps(it, ensure_ascii=False)) + 8,
                    stage='embedded_coarse',
                    model_key=m_key,
                    thinking=thinking,
                    independent_output=self._is_independent_output(),
                    tracker=RUNTIME_TRACKER,
                )
            except SingleItemOverflowError as exc:
                head = rem[0]
                cid = head.get('id', '?')
                cand = candidates[cid] if isinstance(cid, int) and 0 <= cid < len(candidates) else None
                loc = f'{cand.rel_file}:{cand.line}' if cand is not None else f'#{cid}'
                raise SingleItemOverflowError(
                    loc, exc.needed_tokens, exc.available_tokens,
                    detail=f'内嵌粗筛候选 {loc} 超出模型配置容量，请调大上下文窗口或最大输出长度。',
                ) from exc

        def run_vote(vote_idx: int, vote_items: list):
            """对给定条目集合投一票（按预算 40-80 动态分批并实时回写统计；批失败收尾统一重试，仍败该票留空）"""
            failed = []
            progress.update(phase=f'粗筛·第 {vote_idx + 1} 票', done=0,
                            total=len(vote_items))
            rem = list(vote_items)
            while rem:
                self._check_cancel()
                batch = _plan_next_coarse_batch(rem)
                if not batch:
                    break
                rem = rem[len(batch):]
                try:
                    verdicts = self._coarse_vote(batch, vote_idx)
                except (ScreeningCancelled, RequestCancelledError):
                    raise ScreeningCancelled('AI 预筛已取消')
                except (OutputTruncatedError, ContextLengthError):
                    if len(batch) > 1:
                        mid = len(batch) // 2
                        failed.extend([batch[:mid], batch[mid:]])
                    else:
                        failed.append(batch)
                    progress['done'] = min(progress['done'] + len(batch),
                                           len(vote_items))
                    continue
                except (StreamInterruptedError, FatalAPIError, RetryExhaustedError, SingleItemOverflowError):
                    raise
                except Exception:  # noqa: BLE001 - 仅 JSON/格式解析类失败留待收尾重试
                    failed.append(batch)
                    progress['done'] = min(progress['done'] + len(batch),
                                           len(vote_items))
                    continue
                for it in batch:
                    v = verdicts.get(it['id'])
                    if v is not None:
                        votes[it['id']].append(v)
                progress['done'] = min(progress['done'] + len(batch),
                                       len(vote_items))
            for batch in failed:
                self._check_cancel()
                try:
                    verdicts = self._coarse_vote(batch, vote_idx)
                except (ScreeningCancelled, RequestCancelledError):
                    raise ScreeningCancelled('AI 预筛已取消')
                except (OutputTruncatedError, ContextLengthError):
                    continue
                except (StreamInterruptedError, FatalAPIError, RetryExhaustedError, SingleItemOverflowError):
                    raise
                except Exception:  # noqa: BLE001 - 重试仍败，该票留空按分裂处理
                    continue
                for it in batch:
                    v = verdicts.get(it['id'])
                    if v is not None:
                        votes[it['id']].append(v)

        # 前两票（措辞变体 + 确定性洗牌去相关）
        run_vote(0, items)
        run_vote(1, items)

        # 第三票只在固定模式投：自适应模式下前两票一旦分裂，三票结果
        # 必是 2:1（照样升级精审），第三票改变不了结局，不花这个钱
        if self.COARSE_ALWAYS_3:
            run_vote(2, items)

        # 计票定案。升级精审的只有两类：票间分裂、keep×危险×拼接
        # （wrap 路径——_() 包裹会改变逻辑值，这个方向值得花精审的钱；
        # table 路径下逻辑仍拿原文值，误判 keep 几乎无害，不必升级）
        escalated = 0
        for i, c in enumerate(candidates):
            keep, reason, decided = self._tally(votes[i])
            if decided:
                c.ai_keep, c.ai_confident, c.ai_reason = keep, True, reason
                if (keep and getattr(c, 'static_danger', False)
                        and getattr(c, 'static_fragment', False)):
                    c.ai_confident = False
                    escalated += 1
            else:
                c.ai_confident = False
                escalated += 1
        if escalated:
            self._log(f'粗筛完成：{escalated} 条升级精审'
                      '（票间分裂或拼接 keep 需证据核实）')

    @staticmethod
    def _tally(votes: list) -> tuple:
        """计票：[(keep, reason), ...] → (keep|None, reason, decided)

        全票一致（≥2 票）→ 定案；任何分歧或票不足 → 未决（升级精审，
        由带工具的精审用代码证据定死）
        """
        keeps = [k for k, _ in votes]
        if len(keeps) >= 2 and all(k == keeps[0] for k in keeps):
            return keeps[0], votes[0][1], True
        return None, '', False

    def _tracker_key(self) -> tuple[str, str]:
        cfg = getattr(self.translator, 'config', None)
        raw_thinking = getattr(cfg, 'thinking', 'default')
        thinking = raw_thinking if isinstance(raw_thinking, str) else 'default'
        return model_cache_id(self.translator) or 'default', thinking

    def _coarse_vote(self, batch: list, vote_idx: int) -> dict:
        """单批投一票，返回 {id: (keep, reason)}

        批内顺序按票种子确定性洗牌（同票同序、异票异序）：票间去相关性
        来自输入差异而非温度——temperature 固定 0（可复现性契约）；
        批次组成不变（保文件局部性，相关条目互为上下文）。
        """
        order = list(batch)
        random.Random(vote_idx).shuffle(order)
        items_json = json.dumps(order, ensure_ascii=False)
        prompt = prompt_store.render(
            _COARSE_IDS[vote_idx % len(_COARSE_IDS)], items_json=items_json)
        req_ctx = dict(get_request_context())
        req_ctx['stage'] = f'embedded_coarse_v{vote_idx + 1}'
        req_ctx['batch_size'] = len(batch)
        m_key, thinking = self._tracker_key()
        src_tokens = count_tokens(items_json)
        started_at = time.monotonic()
        try:
            result = run_with_request_context(
                req_ctx,
                self.translator.analyze_text,
                prompt,
                temperature=0, task_type='screener')
        except OutputTruncatedError as exc:
            RUNTIME_TRACKER.record(
                m_key, 'embedded_coarse', thinking,
                sent_items=len(batch),
                missing_items=len(batch),
                src_tokens=src_tokens,
                usage=exc.usage,
                truncated=True,
                latency_ms=int((time.monotonic() - started_at) * 1000),
            )
            raise
        meta = getattr(self.translator, 'last_response_meta', None)
        meta = meta if isinstance(meta, dict) else {}
        usage = meta.get('usage') if isinstance(meta.get('usage'), dict) else None
        truncated = str(meta.get('finish_reason') or '').lower() in ('length', 'max_tokens')

        m = re.search(r'\[.*\]', result, re.S)
        if not m:
            RUNTIME_TRACKER.record(
                m_key, 'embedded_coarse', thinking,
                sent_items=len(batch), missing_items=len(batch),
                src_tokens=src_tokens, usage=usage, truncated=truncated,
                latency_ms=int((time.monotonic() - started_at) * 1000),
            )
            raise ValueError(f'粗筛返回无法解析: {result[:100]}')
        parsed = json.loads(m.group(0))
        verdicts = {}
        for entry in _valid_verdicts(parsed, {it['id'] for it in batch}):
            verdicts[entry['id']] = (entry['keep'], _coarse_reason_cn(str(entry.get('reason', ''))))
        RUNTIME_TRACKER.record(
            m_key, 'embedded_coarse', thinking,
            sent_items=len(batch),
            missing_items=max(0, len(batch) - len(verdicts)),
            src_tokens=src_tokens,
            usage=usage,
            truncated=truncated,
            latency_ms=int((time.monotonic() - started_at) * 1000),
        )
        if not verdicts:
            raise ValueError('粗筛返回为空')
        return verdicts

    def _plan_refine_batches(self, uncertain: list, *, anchored: dict = None) -> list[list]:
        """按动态 token 预算规划精审批次（起步 6，上限 8，并保留多轮工具调用上下文余量）。"""
        if not uncertain:
            return []
        cfg = getattr(self.translator, 'config', None)
        raw_win = getattr(cfg, 'max_context', None)
        raw_out = getattr(cfg, 'max_tokens', None)
        if not (type(raw_win) is int and raw_win > 0):
            return [uncertain[i:i + self.REFINE_BATCH]
                    for i in range(0, len(uncertain), self.REFINE_BATCH)]
        max_out = raw_out if (type(raw_out) is int and raw_out > 0) else 8192
        m_key, thinking = self._tracker_key()
        # 为系统提示词 + 工具定义 + 多轮工具返回预留固定开销
        fixed_tok = 1600
        def _cand_tokens(pair):
            idx, c = pair
            base = count_tokens(getattr(c, 'text', '') or '') + count_tokens(getattr(c, 'hint', '') or '') + 80
            if getattr(c, 'static_reason', ''):
                base += count_tokens(c.static_reason) + 32
            if anchored and idx in anchored:
                base += count_tokens(str(anchored[idx].get('reason', ''))) + 24
            return base

        batches, rem = [], list(uncertain)
        while rem:
            try:
                b = plan_dynamic_batch(
                    rem,
                    window_tokens=raw_win,
                    max_output_tokens=max_out,
                    fixed_tokens=fixed_tok,
                    item_tokens_fn=_cand_tokens,
                    boundary_key_fn=lambda pair: getattr(pair[1], 'rel_file', ''),
                    stage='embedded_refine',
                    model_key=m_key,
                    thinking=thinking,
                    independent_output=self._is_independent_output(),
                    tracker=RUNTIME_TRACKER,
                )
            except SingleItemOverflowError as exc:
                _, cand = rem[0]
                loc = f'{getattr(cand, "rel_file", "?")}:{getattr(cand, "line", 0)}'
                raise SingleItemOverflowError(
                    loc, exc.needed_tokens, exc.available_tokens,
                    detail=f'内嵌精审候选 {loc} 超出模型配置容量，请调大上下文窗口或最大输出长度。',
                ) from exc
            if not b:
                break
            batches.append(b)
            rem = rem[len(b):]
        return batches

    # ========== 阶段 2：agentic 精审（双跑决胜） ==========

    def _refine_screen(self, candidates: list, progress: dict,
                       cancel_event=None, anchored: dict = None):
        """分裂票与危险 keep 的最终判定

        双跑决胜协议：每批独立精审两次（全新消息链，互不看见）；逐候选
        两次一致 → 定案，不一致 → 第三跑决胜（三票必有多数；极端的
        一票对一票保持未决，不猜）。
        anchored: 可选 {候选索引: {'keep','reason'}}——灰区复核模式，
        上轮判定随条目给出，除非工具找到矛盾新证据否则维持原判。
        """
        if cancel_event is not None:
            self._cancel_event = cancel_event
        if anchored is not None:
            uncertain = list(enumerate(candidates))
        else:
            uncertain = [(i, c) for i, c in enumerate(candidates)
                         if not c.ai_confident]
        if not uncertain:
            return

        batches = self._plan_refine_batches(uncertain, anchored=anchored)

        # 双跑：每批两个独立 future（消息链互不看见）。
        # 进度按"跑次"计（批次×2），决胜阶段另起——避免 ×2 总量被误读
        progress.update(phase='精审·双跑', done=0, total=len(batches) * 2)
        parent_ctx = get_request_context()
        # 收集每个候选在本次精审全部工具调用中真实读取过的源码证据区间
        observed_by_idx: dict[int, dict[str, list[tuple[int, int]]]] = {}
        traced_by_idx: dict[int, set[tuple[str, int]]] = {}

        def _merge_evidence(batch_indices, obs, traced):
            for idx in batch_indices:
                dst_obs = observed_by_idx.setdefault(idx, {})
                for fkey, rngs in obs.items():
                    dst_obs.setdefault(fkey, []).extend(rngs)
                traced_by_idx.setdefault(idx, set()).update(traced)

        # 有界滚动提交 + 独立中止信号：任一在途批次触发不可恢复错误（断流/鉴权/余额等）或取消时，
        # 立即停止提交后续批次、中止同组在途请求并向上抛错，不再吞掉异常继续烧钱。
        run_abort = threading.Event()
        base_cancel = parent_ctx.get('cancel_event') or self._cancel_event

        def _worker_ctx():
            ctx = dict(parent_ctx)
            if base_cancel is None:
                ctx['cancel_event'] = run_abort
            else:
                class _CombinedEvent:
                    def is_set(self):
                        return base_cancel.is_set() or run_abort.is_set()

                    def wait(self, timeout=None):
                        deadline = None if timeout is None else time.monotonic() + timeout
                        while not self.is_set():
                            remaining = None if deadline is None else deadline - time.monotonic()
                            if remaining is not None and remaining <= 0:
                                return self.is_set()
                            step = 0.05 if remaining is None else min(0.05, remaining)
                            if run_abort.wait(step):
                                return True
                        return True

                ctx['cancel_event'] = _CombinedEvent()
            return ctx

        def _run_batch_wrapped(b):
            if run_abort.is_set():
                raise RequestCancelledError('精审任务已中止')
            obs: dict[str, list[tuple[int, int]]] = {}
            traced: set[tuple[str, int]] = set()
            _EVIDENCE_LOCAL.evidence_sink = (obs, traced)
            try:
                verdicts = run_with_request_context(
                    _worker_ctx(), self._refine_batch, b, progress, anchored,
                )
            finally:
                _EVIDENCE_LOCAL.evidence_sink = None
            return verdicts, obs, traced

        task_queue = [b for b in batches for _ in range(2)]
        max_in_flight = max(1, self.REFINE_CONCURRENCY)
        pair_votes = {}  # idx -> [(keep, reason, evidence, apply)]
        in_flight: dict = {}

        def _cancel_remaining():
            run_abort.set()
            for pending in in_flight:
                pending.cancel()

        def _fill():
            while task_queue and len(in_flight) < max_in_flight:
                self._check_cancel()
                b = task_queue.pop(0)
                in_flight[self._pool.submit(_run_batch_wrapped, b)] = b

        try:
            _fill()
            while in_flight:
                done_set, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                for fut in done_set:
                    b = in_flight.pop(fut)
                    self._check_cancel()
                    try:
                        verdicts, obs, traced = fut.result()
                    except (ScreeningCancelled, RequestCancelledError):
                        _cancel_remaining()
                        raise ScreeningCancelled('AI 精审已取消')
                    except (OutputTruncatedError, ContextLengthError):
                        # 截断/上下文超限允许进入单跑/决胜兜底
                        progress['done'] = min(progress['done'] + 1,
                                               len(batches) * 2)
                        continue
                    except (StreamInterruptedError, FatalAPIError, RetryExhaustedError, SingleItemOverflowError):
                        _cancel_remaining()
                        raise
                    except Exception:  # noqa: BLE001 - 仅解析/工具偶发异常由另一跑/决胜跑兜底
                        progress['done'] = min(progress['done'] + 1,
                                               len(batches) * 2)
                        continue
                    _merge_evidence([idx for idx, _ in b], obs, traced)
                    for idx, v in verdicts.items():
                        pair_votes.setdefault(idx, []).append(v)
                    progress['done'] = min(progress['done'] + 1, len(batches) * 2)
                _fill()
        except Exception:
            _cancel_remaining()
            raise

        decided = {}
        tiebreak = []
        cand_by_idx = dict(uncertain)
        for idx, c in uncertain:
            vs = pair_votes.get(idx, [])
            keeps = [v[0] for v in vs]
            if len(keeps) >= 2 and keeps[0] == keeps[1]:
                decided[idx] = vs[0]
            else:
                tiebreak.append((idx, c))
        if tiebreak:
            self._log(f'精审双跑 {len(tiebreak)} 条不一致，第三跑决胜...')
            tb_batches = self._plan_refine_batches(tiebreak, anchored=anchored)
            progress.update(phase='精审·决胜', done=0, total=len(tb_batches))
            for b in tb_batches:
                self._check_cancel()
                obs: dict[str, list[tuple[int, int]]] = {}
                traced: set[tuple[str, int]] = set()
                _EVIDENCE_LOCAL.evidence_sink = (obs, traced)
                try:
                    verdicts = self._refine_batch(b, anchored=anchored)
                except (ScreeningCancelled, RequestCancelledError):
                    raise ScreeningCancelled('AI 精审已取消')
                except (OutputTruncatedError, ContextLengthError) as e:
                    msg = str(e)
                    for idx, c in b:
                        c.ai_keep = None
                        c.ai_confident = False
                        c.ai_failed = True
                        c.ai_reason = f'精审失败，保持未决: {msg[:160]}'
                    self._log(f'决胜跑后仍有 {len(b)} 条未获判决（已保留为'
                              '未决，可人工判定或再次精判）')
                    progress['done'] = min(progress['done'] + 1,
                                           len(tb_batches))
                    continue
                except (StreamInterruptedError, FatalAPIError, RetryExhaustedError, SingleItemOverflowError):
                    raise
                except Exception as e:  # noqa: BLE001 - 决胜仍败，保持未决
                    msg = str(e)
                    for idx, c in b:
                        c.ai_keep = None
                        c.ai_confident = False
                        c.ai_failed = True
                        c.ai_reason = f'精审失败，保持未决: {msg[:160]}'
                    self._log(f'决胜跑后仍有 {len(b)} 条未获判决（已保留为'
                              '未决，可人工判定或再次精判）')
                    progress['done'] = min(progress['done'] + 1,
                                           len(tb_batches))
                    continue
                finally:
                    _EVIDENCE_LOCAL.evidence_sink = None
                _merge_evidence([idx for idx, _ in b], obs, traced)
                for idx, v in verdicts.items():
                    prior = pair_votes.get(idx, [])
                    keeps = [x[0] for x in prior] + [v[0]]
                    t, f = keeps.count(True), keeps.count(False)
                    if max(t, f) < 2:
                        # 极端的一票对一票：不猜，保持未决
                        c = cand_by_idx[idx]
                        c.ai_keep = None
                        c.ai_confident = False
                        c.ai_reason = '精审判定分歧或有效票不足，保持未决'
                        continue
                    win = t > f
                    chosen = v if v[0] == win else next(
                        (x for x in prior if x[0] == win), v)
                    decided[idx] = chosen
                progress['done'] = min(progress['done'] + 1, len(tb_batches))
        if anchored:
            for idx, prior in anchored.items():
                verdict = decided.get(idx)
                cand = candidates[idx]
                if not verdict:
                    decided[idx] = (
                        prior['keep'],
                        prior.get('reason') or '复核未获得有效多数票，维持原判（待人工核实）',
                        getattr(cand, 'ai_evidence', ''),
                        getattr(cand, 'ai_apply', ''),
                    )
                    cand.ai_needs_verify = True
                    continue
                if verdict[0] != prior['keep']:
                    ok, verify_err = self._verify_grayzone_evidence(
                        cand, verdict[2],
                        observed_by_idx.get(idx, {}),
                        traced_by_idx.get(idx, set()),
                        prior_keep=prior['keep'],
                        new_keep=verdict[0],
                    )
                    if not ok:
                        decided[idx] = (
                            prior['keep'],
                            f'{verify_err}，维持原判（待人工核实）',
                            getattr(cand, 'ai_evidence', ''),
                            getattr(cand, 'ai_apply', ''),
                        )
                        cand.ai_needs_verify = True
        self._apply_verdicts(candidates, decided)

    def _verify_grayzone_evidence(self, candidate, evidence_str: str,
                                  observed_ranges: dict, traced_sites: set,
                                  *, prior_keep: bool, new_keep: bool) -> tuple[bool, str]:
        """严格校验灰区改判的源码引用：项目内路径、文件存在、行号有效、源码版本未变、
        必须落在工具实际读取或已提供证据范围内，且代码内容能关联候选原文/变量追踪/用途语义。
        """
        citations = _CITATION_RE.findall(evidence_str or '')
        if not citations:
            return False, '没有可核对的源码引用'

        # 校验候选自身源码版本是否已变化（context_hash 不一致时拒绝改判）
        expected_hash = getattr(candidate, 'context_hash', '') or ''
        if expected_hash:
            cand_lines = self._tree.lines(candidate.rel_file)
            if not cand_lines:
                return False, '候选源文件缺失或已变更'
            ctx_slice = '\n'.join(
                cand_lines[max(0, candidate.line - 3):candidate.line + 2])
            actual_hash = hashlib.sha256(ctx_slice.encode()).hexdigest()
            if actual_hash != expected_hash:
                return False, '源码已变化，旧扫描结果失效'

        # 构造该候选已知的合法证据集合（静态分析出现点 + 候选自身 ±6 行 + 本次工具实读区间）
        static_site_set: set[tuple[str, int]] = set()
        for s in (getattr(candidate, 'static_sites', None) or ()):
            site = s.get('site', '')
            m = _CITATION_RE.search(site)
            if m:
                sp = self._resolve(m.group(1))
                if sp and sp.exists():
                    skey = sp.relative_to(self.game_sub.resolve()).as_posix()
                    static_site_set.add((skey, int(m.group(2))))

        cand_path = self._resolve(candidate.rel_file)
        cand_key = (
            cand_path.relative_to(self.game_sub.resolve()).as_posix()
            if (cand_path and cand_path.exists()) else ''
        )

        # 候选文本关键词（用于校验引用行是否与候选相关）
        cand_text = (getattr(candidate, 'text', '') or '').strip()
        cand_raw = (getattr(candidate, 'raw', '') or '').strip()
        tokens = [
            tok for tok in re.findall(r'[A-Za-z_][A-Za-z0-9_]{2,}', cand_text)
            if tok.lower() not in ('the', 'and', 'for', 'with', 'from', 'that', 'this')
        ]

        any_existing = False
        for rel_raw, line_str in citations:
            line_no = int(line_str)
            resolved = self._resolve(rel_raw)
            if not resolved or not resolved.exists():
                continue
            key = resolved.relative_to(self.game_sub.resolve()).as_posix()
            lines = self._tree.lines(key)
            if not lines or line_no < 1 or line_no > len(lines):
                continue
            any_existing = True

            # 1) 必须在本次工具实际读取/搜索/追踪区间内，或是已提供的候选/静态分析证据点
            in_observed = any(
                lo <= line_no <= hi for lo, hi in observed_ranges.get(key, ())
            )
            in_static = (key, line_no) in static_site_set
            in_cand_snippet = (
                key == cand_key and abs(line_no - int(candidate.line)) <= 6
            )
            if not (in_observed or in_static or in_cand_snippet):
                continue

            # 2) 内容关联与改判支持度校验（引用行 ±3 行窗口）
            lo = max(0, line_no - 4)
            hi = min(len(lines), line_no + 3)
            window_text = '\n'.join(lines[lo:hi])
            mentions_candidate = (
                (cand_raw and cand_raw in window_text)
                or (cand_text and len(cand_text) >= 3 and cand_text in window_text)
                or any(tok in window_text for tok in tokens[:5])
                or (key, line_no) in traced_sites
                or in_static
            )
            if not mentions_candidate:
                continue

            # 若涉及翻转方向，检查窗口内是否包含显示调用或非显示用途语义（或直接命中静态/追踪点）
            if new_keep:
                supported = bool(
                    _DISPLAY_CODE_RE.search(window_text)
                    or (key, line_no) in traced_sites
                    or in_static
                )
            else:
                supported = bool(
                    _NONDISPLAY_CODE_RE.search(window_text)
                    or (key, line_no) in traced_sites
                    or in_static
                )
            if supported:
                return True, ''

        if any_existing:
            return False, '引用位置未在工具查证范围内或代码内容不足以支持改判'
        return False, '引用的文件路径越界、不存在或行号越界'

    @staticmethod
    def _apply_verdicts(candidates: list, verdicts: dict):
        """把 {候选索引: (keep, reason, evidence, apply)} 写回候选并标记已决"""
        for idx, (keep, reason, evidence, apply) in verdicts.items():
            candidates[idx].ai_keep = keep
            candidates[idx].ai_reason = reason
            candidates[idx].ai_evidence = evidence
            candidates[idx].ai_apply = apply
            candidates[idx].ai_confident = True
            candidates[idx].ai_failed = False

    def _refine_batch(self, batch: list, progress: dict = None,
                      anchored: dict = None) -> dict:
        """单批 agentic 精审：多轮 tool 循环，
        返回 {候选索引: (keep, reason, evidence, apply)}

        progress 非空时每轮更新 phase 文本（并发批次相互覆盖无碍，仅作展示）。
        anchored 非空时条目带 prior_verdict/prior_reason（灰区复核锚定）。
        """
        sink = getattr(_EVIDENCE_LOCAL, 'evidence_sink', None)
        obs_ranges = sink[0] if sink else None
        traced_sites = sink[1] if sink else None
        id_map = {n: idx for n, (idx, _) in enumerate(batch)}
        items = []
        for n, (idx, c) in enumerate(batch):
            item = {'id': n, 'text': c.text, 'hint': c.hint, 'kind': c.kind,
                    'file': c.rel_file, 'line': c.line}
            ev = self._evidence(c)
            if ev:
                item['evidence'] = ev
            if getattr(c, 'static_reason', ''):
                item['static_analysis'] = c.static_reason
            if getattr(c, 'static_danger', False):
                item['warning'] = (
                    '该字符串另有比较/键名/资源引用等非显示用途（'
                    + c.static_reason + '）。这些用途不受翻译影响'
                    '（翻译表路径下逻辑仍用原文值），你要核实的只是它'
                    '是否真的会被玩家读到')
            if anchored and idx in anchored:
                item['prior_verdict'] = anchored[idx]['keep']
                item['prior_reason'] = anchored[idx]['reason']
            items.append(item)

        system = (prompt_store.render('screener.refine_system')
                  + (prompt_store.render('screener.anchor_section')
                     if anchored else ''))
        user_payload = '本批候选（JSON 数组）：\n' + json.dumps(items, ensure_ascii=False)
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_payload},
        ]

        cfg = getattr(self.translator, 'config', None)
        raw_win = getattr(cfg, 'max_context', None)
        max_context = raw_win if (type(raw_win) is int and raw_win > 0) else 0
        raw_out = getattr(cfg, 'max_tokens', None)
        output_reserve = min(raw_out, 4096) if (type(raw_out) is int and raw_out > 0) else 2048
        m_key, thinking = self._tracker_key()
        src_tokens = count_tokens(user_payload)
        started_at = time.monotonic()
        totals = {}
        hit_truncation = False

        def _acc_usage(usage_dict):
            for key, value in zip(('prompt_tokens', 'completion_tokens'),
                                  extract_effective_usage(usage_dict)):
                if value is not None:
                    totals[key] = totals.get(key, 0) + value

        def _record_refine(accepted_cnt: int, *, truncated: bool = False):
            usage_agg = totals or None
            RUNTIME_TRACKER.record(
                m_key, 'embedded_refine', thinking,
                sent_items=len(batch),
                missing_items=max(0, len(batch) - accepted_cnt),
                src_tokens=src_tokens,
                usage=usage_agg,
                truncated=truncated or hit_truncation,
                latency_ms=int((time.monotonic() - started_at) * 1000),
            )

        compressed_msg_ids: set[int] = set()
        tool_result_msgs: dict[tuple[str, str], dict] = {}

        def _tool_cache_key(name: str, arguments: str) -> tuple[str, str]:
            try:
                norm = json.dumps(json.loads(arguments or '{}'), sort_keys=True, ensure_ascii=False)
            except (TypeError, ValueError):
                norm = (arguments or '').strip()
            return name, norm

        def _append_tool_result(tc):
            tkey = _tool_cache_key(tc.function.name, tc.function.arguments)
            prev_msg = tool_result_msgs.get(tkey)
            if prev_msg is not None and id(prev_msg) not in compressed_msg_ids:
                messages.append({
                    "role": "tool", "tool_call_id": tc.id,
                    "content": f'（{tc.function.name} 相同参数的查询结果已在前文返回，已去重省略）',
                })
                return
            content = self._execute_tool(
                tc.function.name, tc.function.arguments,
                obs_ranges=obs_ranges, traced_sites=traced_sites)
            tool_msg = {
                "role": "tool", "tool_call_id": tc.id,
                "content": content,
            }
            tool_result_msgs[tkey] = tool_msg
            messages.append(tool_msg)

        def _ensure_context_capacity() -> bool:
            """多轮工具调用期间检查剩余上下文容量；超阈值先压缩早期工具结果，仍紧张则提前收敛提交。"""
            if not max_context:
                return True
            avail = max_context if self._is_independent_output() else (max_context - output_reserve)
            margin_ratio = estimate_safety_margin_ratio()
            budget_limit = int(avail * (1.0 - margin_ratio))
            if budget_limit <= 0:
                return False
            used = estimate_messages_tokens(messages, tools=_TOOLS)
            if used <= budget_limit:
                return True
            # 压缩早期轮次（保留最近 2 条消息不动）的冗长工具输出
            for i in range(2, max(2, len(messages) - 2)):
                msg_i = messages[i]
                if isinstance(msg_i, dict) and msg_i.get('role') == 'tool':
                    content_i = msg_i.get('content', '')
                    if isinstance(content_i, str) and len(content_i) > 200:
                        msg_i['content'] = (
                            content_i[:160] + '\n...[早期工具输出已按上下文预算压缩]...'
                        )
                        compressed_msg_ids.add(id(msg_i))
            used_after = estimate_messages_tokens(messages, tools=_TOOLS)
            return used_after <= budget_limit

        accepted = {}  # 累计已受理的判决 {候选索引: (keep, reason, evidence, apply)}
        for round_no in range(1, self.MAX_ROUNDS + 1):
            self._check_cancel()
            if round_no > 1 and not _ensure_context_capacity():
                self._log(f'精审第 {round_no} 轮剩余上下文紧张，提前进入最终判决提交')
                break
            req_ctx = dict(get_request_context())
            req_ctx['stage'] = 'embedded_recheck' if anchored else 'embedded_refine'
            req_ctx['batch_size'] = len(batch)
            req_ctx['tool_rounds'] = round_no
            try:
                message = run_with_request_context(
                    req_ctx,
                    self.translator.chat_completion,
                    messages=messages,
                    temperature=0,
                    tools=_TOOLS, tool_choice="auto",
                    return_message=True, task_type='screener',
                )
            except OutputTruncatedError as exc:
                hit_truncation = True
                _acc_usage(exc.usage)
                _record_refine(len(accepted), truncated=True)
                raise
            meta = getattr(self.translator, 'last_response_meta', None)
            if isinstance(meta, dict):
                _acc_usage(meta.get('usage'))
                if str(meta.get('finish_reason') or '').lower() in ('length', 'max_tokens'):
                    hit_truncation = True

            if message.tool_calls:
                # submit_verdicts 优先：提取判决
                submit = next((tc for tc in message.tool_calls
                               if tc.function.name == 'submit_verdicts'), None)
                if submit is not None:
                    err = None
                    try:
                        accepted.update(self._parse_verdict_args(
                            submit.function.arguments, id_map))
                    except ValueError as e:
                        err = str(e)
                    missing = [n for n, idx in id_map.items()
                               if idx not in accepted]
                    if not missing:
                        _record_refine(len(accepted))
                        return accepted
                    self._log(f'精审第 {round_no} 轮判决不全'
                              + (f'（{err}）' if err else '')
                              + f'，缺 {len(missing)} 条，追问补齐')
                    messages.append(message)
                    for tc in message.tool_calls:
                        if tc is submit:
                            content = prompt_store.render(
                                'screener.verdict_partial_followup',
                                accepted_count=len(accepted),
                                total_count=len(id_map),
                                err_note=err or '',
                                missing_ids=missing)
                            messages.append({
                                "role": "tool", "tool_call_id": tc.id,
                                "content": content,
                            })
                        else:
                            _append_tool_result(tc)
                    continue

                self._log(f'精审第 {round_no} 轮: ' +
                          ', '.join(tc.function.name for tc in message.tool_calls))
                messages.append(message)
                for tc in message.tool_calls:
                    _append_tool_result(tc)
                continue

            # 无 tool call：兜底从文本解析（允许部分覆盖，累计后追问缺失）
            if message.content:
                got = self._parse_verdicts_text(message.content, id_map)
                if got:
                    accepted.update(got)
                missing = [n for n, idx in id_map.items()
                           if idx not in accepted]
                if not missing:
                    _record_refine(len(accepted))
                    return accepted
                messages.append(message)
                messages.append({"role": "user", "content":
                    prompt_store.render('screener.verdict_text_followup',
                                        missing_ids=missing)})
            else:
                self._log(f'精审第 {round_no} 轮返回空内容且无工具调用，提前进入最终判决提交')
                break

        # 达到轮数上限或上下文接近上限：强制要求用纯文本输出判决，再做最后一轮解析
        missing = [n for n, idx in id_map.items() if idx not in accepted]
        self._log(f'精审批次进入最终判决提交（待补 {len(missing)} 条）')
        messages.append({"role": "user", "content":
            prompt_store.render('screener.round_limit_force',
                                missing_ids=missing if accepted else '')})
        force_ctx = dict(get_request_context())
        force_ctx['stage'] = 'embedded_recheck' if anchored else 'embedded_refine'
        force_ctx['batch_size'] = len(batch)
        force_ctx['tool_rounds'] = self.MAX_ROUNDS + 1
        try:
            message = run_with_request_context(
                force_ctx,
                self.translator.chat_completion,
                messages=messages,
                # 判定任务固定 0 温度（理由同多轮循环）：重判可复现
                temperature=0,
                return_message=True, task_type='screener',
            )
        except OutputTruncatedError as exc:
            hit_truncation = True
            _acc_usage(exc.usage)
            _record_refine(len(accepted), truncated=True)
            raise
        meta = getattr(self.translator, 'last_response_meta', None)
        if isinstance(meta, dict):
            _acc_usage(meta.get('usage'))
            if str(meta.get('finish_reason') or '').lower() in ('length', 'max_tokens'):
                hit_truncation = True
        if message.content:
            got = self._parse_verdicts_text(message.content, id_map)
            if got:
                accepted.update(got)
        missing = [n for n, idx in id_map.items() if idx not in accepted]
        if not missing:
            _record_refine(len(accepted))
            return accepted
        if anchored is not None:
            # 复核模式兜底：查不出矛盾证据就等于维持原判（锚定语义本身），
            # 未获判决的行按上轮判定落地，不按批次失败重烧一遍决胜跑
            for n in missing:
                idx = id_map[n]
                if idx in anchored:
                    accepted[idx] = (anchored[idx]['keep'],
                                     '复核未找到矛盾的新证据，维持原判', '', '')
            self._log(f'复核 {len(missing)} 条未获新判决，按锚定维持原判')
            _record_refine(len(accepted))
            return accepted
        _record_refine(len(accepted))
        # 附 AI 最后输出：批次最终失败时（跳过+收尾重试仍败），用户能
        # 看到模型实际回了什么来定位问题
        last = (getattr(message, 'content', '') or '')
        if not last and getattr(message, 'tool_calls', None):
            last = '; '.join(
                (tc.function.arguments or '')[:120]
                for tc in message.tool_calls)
        shown = missing[:8]
        more = f' 等 {len(missing)} 条' if len(missing) > 8 else ''
        raise RuntimeError(
            f'精审批次 {self.MAX_ROUNDS} 轮追问后仍有 {len(missing)} 条'
            f'候选未获判决（id: {shown}{more}）；'
            f'AI 最后输出: {last[:200]!r}')

    def _parse_verdict_args(self, arguments: str, id_map: dict) -> dict:
        """解析 submit_verdicts 工具参数，
        返回 {候选索引: (keep, reason, evidence, apply)}。

        允许部分覆盖：缺漏由调用方追问补齐；仅参数 JSON 损坏时报错
        （调用方同样转为追问）。"""
        try:
            args = json.loads(arguments)
        except json.JSONDecodeError as e:
            raise ValueError(f'submit_verdicts 参数解析失败: {e}') from e
        return self._parsed_entries(args.get('verdicts') if isinstance(args, dict) else [], id_map)

    @staticmethod
    def _parsed_entries(entries, id_map):
        verdicts = {}
        for entry in _valid_verdicts(entries, id_map):
            apply = entry.get('apply')
            verdicts[id_map[entry['id']]] = (
                entry['keep'], str(entry.get('reason') or ''), str(entry.get('evidence') or ''),
                apply if apply in ('table', 'wrap') else '')
        return verdicts

    def _parse_verdicts_text(self, content: str, id_map: dict) -> dict:
        """兜底：从文本内容解析判决 JSON。允许部分覆盖（缺漏由调用方
        追问补齐）；找不到可解析的 JSON 才返回 None"""
        m = re.search(r'\[.*\]|\{.*\}', content, re.S)
        if not m:
            return None
        try:
            parsed = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
        entries = parsed if isinstance(parsed, list) else parsed.get('verdicts', [])
        verdicts = self._parsed_entries(entries, id_map)
        return verdicts or None

    # ========== 工具执行（只读） ==========

    def _resolve(self, rel_file: str):
        """把相对路径解析到 game/ 内，越界返回 None"""
        try:
            p = (self.game_sub / rel_file).resolve()
            p.relative_to(self.game_sub.resolve())
            return p
        except (ValueError, OSError):
            return None

    def _execute_tool(self, name: str, arguments: str, *,
                      obs_ranges=None, traced_sites=None) -> str:
        try:
            args = json.loads(arguments) if arguments else {}
        except json.JSONDecodeError as e:
            return f'参数解析失败: {e}'

        if name == 'read_code':
            return self._tool_read_code(args, obs_ranges=obs_ranges)
        if name == 'search_code':
            return self._tool_search_code(args, obs_ranges=obs_ranges)
        if name == 'trace_symbol':
            return self._tool_trace_symbol(
                args, obs_ranges=obs_ranges, traced_sites=traced_sites)
        return f'未知工具: {name}'

    def _tool_read_code(self, args: dict, *, obs_ranges=None) -> str:
        rel = str(args.get('file', ''))
        start = int(args.get('start_line', 1))
        end = int(args.get('end_line', start))
        if end < start:
            start, end = end, start
        end = min(end, start + 199)  # 单次最多 200 行

        path = self._resolve(rel)
        if not path or not path.exists():
            return f'文件不存在: {rel}'
        # _resolve 已校验在 game_sub 内，可直接取缓存 key
        key = path.relative_to(self.game_sub.resolve()).as_posix()
        lines = self._tree.lines(key)
        start = max(1, start)
        end = min(end, len(lines))
        if start > end:
            return f'行区间越界（文件共 {len(lines)} 行）'
        if obs_ranges is not None:
            obs_ranges.setdefault(key, []).append((start, end))
        out = [f'{i + 1:>5}│{lines[i]}' for i in range(start - 1, end)]
        return '\n'.join(out)

    def _tool_search_code(self, args: dict, *, obs_ranges=None) -> str:
        query = str(args.get('query', ''))
        if not query:
            return 'query 为空'
        MAX_SHOW = 20
        CTX = 2
        blocks = []
        total = 0
        hit_files = set()
        for rel, i, line in self._tree.search(query):
            total += 1
            hit_files.add(rel)
            if len(blocks) < MAX_SHOW:
                lines = self._tree.lines(rel)
                lo = max(1, i - CTX)
                hi = min(len(lines), i + CTX) if lines else i
                if obs_ranges is not None:
                    obs_ranges.setdefault(rel, []).append((lo, hi))
                block = '\n'.join(
                    f'{"▶" if no == i else " "} {no}: '
                    f'{lines[no - 1].rstrip()[:120]}'
                    for no in range(lo, hi + 1))
                blocks.append(f'--- {rel}:{i}\n{block}')
        if not total:
            return '（无匹配）'
        header = f'共 {total} 处匹配（{len(hit_files)} 个文件）'
        if total > MAX_SHOW:
            header += (f'，以下只显示前 {MAX_SHOW} 处——判定前请注意结果不完整，'
                       '可用更长/带引号的 query 缩小范围')
        return header + '\n' + '\n'.join(blocks)

    def _tool_trace_symbol(self, args: dict, *, obs_ranges=None, traced_sites=None) -> str:
        """符号定义点 + 引用点分类报告：回答"这串经变量传递最终流向哪"，
        比让模型反复 search_code 拼数据流省轮次也省 token"""
        name = str(args.get('name', '')).strip()
        if not name:
            return 'name 为空'
        if self._analyzer is None:
            from usage_rules import UsageAnalyzer
            self._analyzer = UsageAnalyzer(str(self.game_root),
                                           files=self._tree.as_dict())
        rep = self._analyzer.trace_symbol_report(name)
        out = [f'符号 {name}：定义点 {len(rep["definitions"])} 处，'
               f'引用点 {len(rep["references"])} 处'
               + ('（截断仅显示前 50）' if rep['truncated'] else '')]
        for entry_list, prefix in ((rep['definitions'], '[定义]'), (rep['references'], None)):
            for item in entry_list:
                site = item['site']
                m = _CITATION_RE.search(site)
                if m:
                    p = self._resolve(m.group(1))
                    if p and p.exists():
                        key = p.relative_to(self.game_sub.resolve()).as_posix()
                        ln = int(m.group(2))
                        if obs_ranges is not None:
                            obs_ranges.setdefault(key, []).append((max(1, ln - 2), ln + 2))
                        if traced_sites is not None:
                            traced_sites.add((key, ln))
                tag = prefix or f'[{item["kind"]}]'
                out.append(f'{tag} {site}: {item["text"]}')
        return '\n'.join(out)
