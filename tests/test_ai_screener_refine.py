"""AI 精审：判决未覆盖整批时追问补齐而非抛错"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from ai_screener import AIScreener  # noqa: E402


def _tool_msg(name, arguments, call_id='call_1'):
    tc = SimpleNamespace(id=call_id,
                         function=SimpleNamespace(name=name,
                                                  arguments=arguments))
    return SimpleNamespace(tool_calls=[tc], content=None)


def _text_msg(content):
    return SimpleNamespace(tool_calls=None, content=content)


def _verdicts(*ids):
    return json.dumps({'verdicts': [
        {'id': i, 'keep': True, 'reason': f'r{i}',
         'evidence': f'a.rpy:{i + 1}'} for i in ids]})


class FakeTranslator:
    """按脚本逐轮返回消息"""

    def __init__(self, scripted):
        self.scripted = list(scripted)
        self.rounds = 0
        self.config = SimpleNamespace(temperature=0.2, max_tokens=2000)
        self.temps = []          # chat_completion 收到的温度（判定应固定 0）
        self.analyze_temps = []  # analyze_text 收到的温度
        self.analyze_reply = '[]'

    def chat_completion(self, messages, **kwargs):
        self.rounds += 1
        self.temps.append(kwargs.get('temperature'))
        assert self.scripted, '脚本外的额外调用'
        return self.scripted.pop(0)

    def analyze_text(self, prompt, max_tokens=None, temperature=None, task_type='analysis'):
        self.analyze_temps.append(temperature)
        return self.analyze_reply


def _mk_screener(translator, tmp_path):
    s = object.__new__(AIScreener)
    s.translator = translator
    s.logger = None
    s._cancel_event = None
    s.game_sub = tmp_path  # 工具执行兜底用，本测试不触发
    return s


def _batch(n):
    cands = []
    for i in range(n):
        cands.append(SimpleNamespace(text=f't{i}', hint='h', kind='python',
                                     rel_file='a.rpy', line=i + 1,
                                     static_reason='', static_danger=False))
    return list(enumerate(cands))


class TestRefineBatchPartialVerdicts:
    def test_partial_then_complete(self, tmp_path):
        """首轮缺 1 条 → 追问 → 次轮补齐，两轮内返回全集"""
        tr = FakeTranslator([
            _tool_msg('submit_verdicts', _verdicts(0, 1)),
            _tool_msg('submit_verdicts', _verdicts(2), 'call_2'),
        ])
        s = _mk_screener(tr, tmp_path)
        result = s._refine_batch(_batch(3))
        assert sorted(result) == [0, 1, 2]
        assert result[2] == (True, 'r2', 'a.rpy:3', '')
        assert tr.rounds == 2

    def test_broken_json_then_complete(self, tmp_path):
        """submit_verdicts 参数损坏 → 追问而非抛错"""
        tr = FakeTranslator([
            _tool_msg('submit_verdicts', '{bad json'),
            _tool_msg('submit_verdicts', _verdicts(0, 1), 'call_2'),
        ])
        s = _mk_screener(tr, tmp_path)
        result = s._refine_batch(_batch(2))
        assert sorted(result) == [0, 1]

    def test_partial_text_then_complete(self, tmp_path):
        """无 tool call 的文本判决也允许部分覆盖"""
        tr = FakeTranslator([
            _text_msg(json.dumps([{'id': 0, 'keep': False, 'reason': 'x'}])),
            _tool_msg('submit_verdicts', _verdicts(1), 'call_2'),
        ])
        s = _mk_screener(tr, tmp_path)
        result = s._refine_batch(_batch(2))
        assert result[0] == (False, 'x', '', '')
        assert result[1] == (True, 'r1', 'a.rpy:2', '')


class TestDeterministicTemperature:
    """判定任务固定 0 温度：票间去相关性来自输入差异（洗牌+变体），
    而非温度——温度注入的是噪声不是独立信息。"""

    def test_refine_uses_zero_temperature(self, tmp_path):
        tr = FakeTranslator([_tool_msg('submit_verdicts', _verdicts(0))])
        s = _mk_screener(tr, tmp_path)
        s._refine_batch(_batch(1))
        assert tr.temps == [0]

    def test_coarse_uses_zero_temperature(self, tmp_path):
        tr = FakeTranslator([])
        tr.analyze_reply = json.dumps(
            [{'id': 0, 'keep': True, 'reason': 'V'}],
            ensure_ascii=False)
        s = _mk_screener(tr, tmp_path)
        verdicts = s._coarse_vote(
            [{'id': 0, 'text': 'Settings', 'hint': '界面',
              'kind': 'screen', 'rel_file': 'a.rpy', 'line': 1}], 0)
        assert verdicts[0] == (True, '界面文本')  # 枚举码映射回中文
        assert tr.analyze_temps == [0]


class TestCoarseReasonMapping:
    """粗筛 reason 枚举码 → 中文：省输出 token，入库/展示链路不变。
    未知码与旧版自由文本原样保留（自定义提示词兼容）。"""

    def _vote(self, tmp_path, reason):
        tr = FakeTranslator([])
        tr.analyze_reply = json.dumps(
            [{'id': 0, 'keep': True, 'reason': reason}], ensure_ascii=False)
        s = _mk_screener(tr, tmp_path)
        return s._coarse_vote(
            [{'id': 0, 'text': 'x', 'hint': 'h', 'kind': 'python',
              'rel_file': 'a.rpy', 'line': 1}], 0)[0][1]

    def test_code_mapped(self, tmp_path):
        assert self._vote(tmp_path, 'K') == '键名/内部标识'

    def test_lowercase_code_mapped(self, tmp_path):
        assert self._vote(tmp_path, 'v') == '界面文本'

    def test_code_with_whitespace(self, tmp_path):
        assert self._vote(tmp_path, ' M ') == '消息/叙事文本'

    def test_unknown_code_passthrough(self, tmp_path):
        assert self._vote(tmp_path, 'Z') == 'Z'

    def test_legacy_chinese_passthrough(self, tmp_path):
        assert self._vote(tmp_path, '界面按钮文字') == '界面按钮文字'

    def test_empty_reason(self, tmp_path):
        assert self._vote(tmp_path, '') == ''


class TestBatchFailureNotFatal:
    def test_all_rounds_incomplete_raises(self, tmp_path):
        """追问到轮数上限仍缺 → 响亮失败（不静默降级）"""
        s = _mk_screener(FakeTranslator([]), tmp_path)
        s.MAX_ROUNDS = 2
        # 每轮都只交 id 0；轮数上限后强制文本轮仍只交 id 0
        s.translator = FakeTranslator([
            _tool_msg('submit_verdicts', _verdicts(0), 'c1'),
            _tool_msg('submit_verdicts', _verdicts(0), 'c2'),
            _text_msg(json.dumps([{'id': 0, 'keep': True, 'reason': 'x'}])),
        ])
        with pytest.raises(RuntimeError, match='仍有 1 条'):
            s._refine_batch(_batch(2))

    def test_forced_final_round_merges(self, tmp_path):
        """轮数上限后的强制文本轮可以补齐缺口"""
        s = _mk_screener(FakeTranslator([]), tmp_path)
        s.MAX_ROUNDS = 1
        s.translator = FakeTranslator([
            _tool_msg('submit_verdicts', _verdicts(0), 'c1'),
            _text_msg(json.dumps([{'id': 1, 'keep': True, 'reason': 'y'}])),
        ])
        result = s._refine_batch(_batch(2))
        assert sorted(result) == [0, 1]


class TestRefineContextOptimization:
    def test_empty_response_breaks_early_to_force_round(self, tmp_path):
        """返回空内容且无工具调用时立即跳出多轮循环进入最终判决提交，不浪费剩余轮次"""
        tr = FakeTranslator([
            _text_msg(''),
            _text_msg(json.dumps([{'id': 0, 'keep': True, 'reason': 'ok'}])),
        ])
        s = _mk_screener(tr, tmp_path)
        s.MAX_ROUNDS = 4
        result = s._refine_batch(_batch(1))
        assert result[0] == (True, 'ok', '', '')
        assert tr.rounds == 2

    def test_duplicate_tool_call_deduped_within_batch(self, tmp_path):
        """同批内等价 JSON 参数的重复工具调用只执行一次并去重省略结果"""
        calls = []

        def fake_exec(name, arguments, obs_ranges=None, traced_sites=None):
            calls.append((name, arguments))
            return 'FOUND_LINE_123'

        seen_messages = []

        class RecordingTranslator(FakeTranslator):
            def chat_completion(self, messages, **kwargs):
                seen_messages.append([dict(m) if isinstance(m, dict) else m for m in messages])
                return super().chat_completion(messages, **kwargs)

        tr = RecordingTranslator([
            _tool_msg('search_code', '{"a": 1, "b": 2}', 'c1'),
            _tool_msg('search_code', '{"b":2,"a":1}', 'c2'),
            _tool_msg('submit_verdicts', _verdicts(0), 'c3'),
        ])
        s = _mk_screener(tr, tmp_path)
        s._execute_tool = fake_exec
        result = s._refine_batch(_batch(1))
        assert sorted(result) == [0]
        assert len(calls) == 1
        third_round_tools = [
            m['content'] for m in seen_messages[2]
            if isinstance(m, dict) and m.get('role') == 'tool'
        ]
        assert third_round_tools[0] == 'FOUND_LINE_123'
        assert '已去重省略' in third_round_tools[1]

    def test_compressed_tool_result_reexecutes_instead_of_deduping(self, tmp_path, monkeypatch):
        """早期工具输出被上下文预算压缩后，再次调用相同参数会重新执行而不是误指向已压缩内容"""
        import ai_screener as mod

        calls = []

        def fake_exec(name, arguments, obs_ranges=None, traced_sites=None):
            calls.append((name, arguments))
            return 'X' * 4000

        seen_messages = []

        class RecordingTranslator(FakeTranslator):
            def chat_completion(self, messages, **kwargs):
                seen_messages.append([dict(m) if isinstance(m, dict) else m for m in messages])
                return super().chat_completion(messages, **kwargs)

        # 仅统计工具消息字符数，确保测试与系统提示词长度无关
        def fake_estimate(messages, tools=None):
            return sum(
                len(m.get('content', '')) for m in messages
                if isinstance(m, dict) and m.get('role') == 'tool'
            )

        monkeypatch.setattr(mod, 'estimate_messages_tokens', fake_estimate)
        monkeypatch.setattr(mod, 'estimate_safety_margin_ratio', lambda: 0.0)

        tr = RecordingTranslator([
            _tool_msg('read_file', '{"path": "a.rpy"}', 'c1'),
            _tool_msg('read_file', '{"path": "other.rpy"}', 'c2'),
            _tool_msg('read_file', '{"path": "a.rpy"}', 'c3'),
            _tool_msg('submit_verdicts', _verdicts(0), 'c4'),
        ])
        # budget_limit = 6000 - 200 = 5800：
        # 第 2 轮工具总长 4000 <= 5800 不压缩；
        # 第 3 轮工具总长 8000 > 5800 触发压缩 c1（降至 ~180，总长 ~4180 <= 5800）；
        # 第 3 轮再次调用 a.rpy 时因 c1 已被压缩，必须重新执行而非返回“已去重省略”。
        tr.config = SimpleNamespace(
            provider='openai', api_base='http://127.0.0.1:9/v1',
            max_context=6000, max_tokens=200,
        )
        s = _mk_screener(tr, tmp_path)
        s.MAX_ROUNDS = 4
        s._execute_tool = fake_exec
        result = s._refine_batch(_batch(1))
        assert sorted(result) == [0]
        assert len(calls) == 3
        assert any(
            '早期工具输出已按上下文预算压缩' in m.get('content', '')
            for m in seen_messages[2] if isinstance(m, dict)
        )
        assert not any(
            '已去重省略' in m.get('content', '')
            for m in seen_messages[3] if isinstance(m, dict)
        )

    def test_independent_output_helper_and_shared_budget_convergence(self, tmp_path, monkeypatch):
        """共享窗口在极小上下文下提前收敛到最终提交；独立输出服务商按窗口全额计算输入预算"""
        import ai_screener as mod

        tr_shared = FakeTranslator([
            _tool_msg('read_file', '{"path": "a.rpy"}', 'c1'),
            _text_msg(json.dumps([{'id': 0, 'keep': True, 'reason': 'forced'}])),
        ])
        tr_shared.config = SimpleNamespace(
            provider='openai', api_base='https://api.openai.com/v1',
            max_context=100, max_tokens=2000,
        )
        s_shared = _mk_screener(tr_shared, tmp_path)
        s_shared.MAX_ROUNDS = 4
        s_shared._execute_tool = lambda *a, **kw: 'line'
        assert not s_shared._is_independent_output()
        res = s_shared._refine_batch(_batch(1))
        assert res[0] == (True, 'forced', '', '')
        assert tr_shared.rounds == 2

        monkeypatch.setattr(mod, 'is_independent_output_limit', lambda p, b: p == 'indep-mock')
        tr_indep = FakeTranslator([])
        tr_indep.config = SimpleNamespace(
            provider='indep-mock', api_base='https://example.test/v1',
            max_context=8192, max_tokens=4096,
        )
        s_indep = _mk_screener(tr_indep, tmp_path)
        assert s_indep._is_independent_output()
        batches = s_indep._plan_refine_batches(_batch(2))
        assert len(batches) == 1 and len(batches[0]) == 2
