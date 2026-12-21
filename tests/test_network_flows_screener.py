"""AI 预筛与精审（src/ai_screener.py）真实临时项目、多轮工具与异常边界测试。"""
import hashlib
import json
import threading
from types import SimpleNamespace

import pytest

from ai_screener import AIScreener, ScreeningCancelled, _coarse_reason_cn, model_cache_id
from llm_client import (
    ContextLengthError,
    FatalAPIError,
    OutputTruncatedError,
    RequestCancelledError,
    StreamInterruptedError,
)
from token_budget import SingleItemOverflowError


def _make_cand(text='Hello', rel_file='script.rpy', line=2, file_path='', **extra):
    raw = f'"{text}"'
    data = dict(
        text=text, raw=raw, hint='dialogue', kind='string',
        rel_file=rel_file, line=line, file=file_path,
        static_verdict='unknown', static_reason='', static_danger=False,
        static_fragment=False, static_sites=[], static_sites_truncated=False,
        ai_keep=None, ai_confident=False, ai_reason='', ai_evidence='',
        ai_apply='', ai_failed=False, ai_needs_verify=False,
    )
    data.update(extra)
    return SimpleNamespace(**data)


def _write_game(tmp_path, files: dict[str, str]):
    game_dir = tmp_path / 'game'
    game_dir.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = game_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
    return game_dir


def _tool_call(name: str, args, tc_id='tc_1'):
    return SimpleNamespace(
        id=tc_id, type='function',
        function=SimpleNamespace(
            name=name,
            arguments=args if isinstance(args, str) else json.dumps(args, ensure_ascii=False),
        ),
    )


def _msg(content='', tool_calls=None):
    return SimpleNamespace(role='assistant', content=content, tool_calls=tool_calls or [])


def _cfg(**overrides):
    data = dict(config_name='local', provider='custom', model='mock', thinking='default', max_context=0, max_tokens=2048)
    data.update(overrides)
    return SimpleNamespace(**data)


def test_helpers_static_only_and_snippet_fallback(tmp_path):
    assert model_cache_id(SimpleNamespace(config=None)) == ''
    assert _coarse_reason_cn('v') == '界面文本'
    assert _coarse_reason_cn('custom reason') == 'custom reason'

    game_dir = _write_game(tmp_path, {
        'ui.rpy': 'screen menu:\n    textbutton "Play" action NullAction()\n    if flag == "secret":\n        pass\n    $ x = "Mystery"\n',
    })
    c_keep = _make_cand('Play', 'ui.rpy', 2, str(game_dir / 'ui.rpy'))
    c_drop = _make_cand('secret', 'ui.rpy', 3, str(game_dir / 'ui.rpy'))
    c_unk = _make_cand('Mystery', 'ui.rpy', 5, str(game_dir / 'ui.rpy'))
    outside = tmp_path / 'outside.rpy'
    outside.write_text('label outside:\n    "Out"\n', encoding='utf-8')
    c_out = _make_cand('Out', '../outside.rpy', 2, str(outside))
    c_missing = _make_cand('Gone', 'missing.rpy', 1, str(tmp_path / 'missing.rpy'))

    screener = AIScreener(None, str(game_dir))
    try:
        progress = {}
        screener.screen_all([c_keep, c_drop, c_unk, c_out, c_missing], progress, static_only=True)
        assert progress['finished'] is True
        assert c_keep.ai_keep is True and c_keep.ai_confident is True
        assert c_drop.ai_keep is False and c_drop.ai_confident is True
        assert c_unk.ai_confident is False
        assert 'Out' in screener._snippet(c_out)
        assert screener._snippet(c_missing) == ''
        ev = screener._evidence(SimpleNamespace(
            static_sites=[{'site': f'a.rpy:{i}', 'kind': 'display', 'text': f't{i}'} for i in range(1, 5)],
            static_sites_truncated=True,
        ))
        assert '截断' in ev['panorama']
        assert len(ev['examples']) == 3
    finally:
        screener.close()


def test_coarse_dynamic_batching_split_retry_and_escalation(tmp_path):
    game_dir = _write_game(tmp_path, {
        'a.rpy': 'label start:\n    $ a = "One"\n    $ b = "Two"\n    $ c = "Three"\n',
    })
    c1 = _make_cand('One', 'a.rpy', 2, static_danger=True, static_fragment=True, static_reason='混合')
    c2 = _make_cand('Two', 'a.rpy', 3)
    calls = []

    def _analyze_text(prompt, temperature=0, task_type=''):
        calls.append(prompt)
        n = len(calls)
        if n == 1:
            raise OutputTruncatedError('too long', usage={'prompt_tokens': 50, 'completion_tokens': 20})
        if n == 2:
            raise ValueError('bad json once')
        if n == 3:
            return 'no json array here'
        return json.dumps([
            {'id': 0, 'keep': True, 'reason': 'V'},
            {'id': 1, 'keep': False, 'reason': 'K'},
        ])

    translator = SimpleNamespace(
        config=_cfg(max_context=12000, max_tokens=2048),
        analyze_text=_analyze_text,
        last_response_meta={'usage': {'prompt_tokens': 40, 'completion_tokens': 15}, 'finish_reason': 'stop'},
    )
    screener = AIScreener(translator, str(game_dir))
    screener.COARSE_ALWAYS_3 = True
    try:
        progress = {}
        screener._coarse_screen([c1, c2], progress)
        # c1 为 keep + danger + fragment -> 必须升级精审（ai_confident=False）
        assert c1.ai_keep is True and c1.ai_confident is False
        assert c2.ai_keep is False and c2.ai_confident is True
    finally:
        screener.close()


def test_coarse_overflow_cancel_and_fatal_propagation(tmp_path):
    game_dir = _write_game(tmp_path, {'a.rpy': 'label s:\n    $ a = "x"\n'})
    huge = _make_cand('x' * 5000, 'a.rpy', 2)
    screener = AIScreener(
        SimpleNamespace(config=_cfg(max_context=1000, max_tokens=200), analyze_text=lambda *a, **kw: '[]'),
        str(game_dir),
    )
    try:
        with pytest.raises(SingleItemOverflowError):
            screener._coarse_screen([huge], {})
    finally:
        screener.close()

    # FatalAPIError 直接向上抛出
    screener2 = AIScreener(
        SimpleNamespace(
            config=_cfg(),
            analyze_text=lambda *a, **kw: (_ for _ in ()).throw(FatalAPIError(401, 'bad key')),
        ),
        str(game_dir),
    )
    try:
        with pytest.raises(FatalAPIError):
            screener2._coarse_screen([_make_cand('hi', 'a.rpy', 2)], {})
    finally:
        screener2.close()

    # 取消异常映射为 ScreeningCancelled
    screener3 = AIScreener(
        SimpleNamespace(
            config=_cfg(),
            analyze_text=lambda *a, **kw: (_ for _ in ()).throw(RequestCancelledError()),
        ),
        str(game_dir),
    )
    try:
        with pytest.raises(ScreeningCancelled):
            screener3._coarse_screen([_make_cand('hi', 'a.rpy', 2)], {})
    finally:
        screener3.close()


def test_coarse_vote_unparseable_and_empty_verdicts(tmp_path):
    game_dir = _write_game(tmp_path, {'a.rpy': 'label s:\n    $ a = "x"\n'})
    t = SimpleNamespace(
        config=_cfg(),
        analyze_text=lambda *a, **kw: '[{"id": 999, "keep": true}]',
        last_response_meta={},
    )
    screener = AIScreener(t, str(game_dir))
    try:
        with pytest.raises(ValueError, match='粗筛返回为空'):
            screener._coarse_vote([{'id': 0, 'text': 'x'}], 0)
    finally:
        screener.close()


def test_refine_tools_read_search_trace_and_errors(tmp_path):
    many_hits = '\n'.join(f'    text "repeat_word_{i}"' for i in range(25))
    game_dir = _write_game(tmp_path, {
        'defs.rpy': 'define label_var = "Hello"\nlabel start:\n    text label_var\n' + many_hits + '\n',
    })
    screener = AIScreener(SimpleNamespace(config=_cfg()), str(game_dir))
    try:
        assert '参数解析失败' in screener._execute_tool('read_code', '{bad')
        assert '未知工具' in screener._execute_tool('no_such_tool', '{}')
        assert '文件不存在' in screener._execute_tool('read_code', json.dumps({'file': '../secret.txt', 'start_line': 1, 'end_line': 2}))
        assert '行区间越界' in screener._execute_tool('read_code', json.dumps({'file': 'defs.rpy', 'start_line': 999, 'end_line': 1000}))
        obs = {}
        rc = screener._execute_tool('read_code', json.dumps({'file': 'defs.rpy', 'start_line': 3, 'end_line': 1}), obs_ranges=obs)
        assert 'define label_var' in rc and 'defs.rpy' in obs
        assert 'query 为空' in screener._execute_tool('search_code', json.dumps({'query': ''}))
        assert '无匹配' in screener._execute_tool('search_code', json.dumps({'query': 'nonexistent_token'}))
        sc = screener._execute_tool('search_code', json.dumps({'query': 'repeat_word_'}), obs_ranges=obs)
        assert '以下只显示前 20 处' in sc
        assert 'name 为空' in screener._execute_tool('trace_symbol', json.dumps({'name': ''}))
        traced = set()
        ts = screener._execute_tool('trace_symbol', json.dumps({'name': 'label_var'}), obs_ranges=obs, traced_sites=traced)
        assert '[定义]' in ts and traced
    finally:
        screener.close()


def test_refine_batch_partial_submit_context_compression_and_round_limit(tmp_path):
    game_dir = _write_game(tmp_path, {
        'a.rpy': 'label start:\n' + ('    $ x = "' + 'A' * 60 + '"\n') * 20,
    })
    c0 = _make_cand('First', 'a.rpy', 2)
    c1 = _make_cand('Second', 'a.rpy', 3)
    seq = [
        # 第1轮：调用 read_code 产生大输出，随后触发上下文压缩
        _msg(tool_calls=[_tool_call('read_code', {'file': 'a.rpy', 'start_line': 1, 'end_line': 20}, 'r1')]),
        # 第2轮：坏 JSON submit_verdicts + 同轮 read_code
        _msg(tool_calls=[
            _tool_call('submit_verdicts', '{broken', 's1'),
            _tool_call('read_code', {'file': 'a.rpy', 'start_line': 1, 'end_line': 2}, 'r2'),
        ]),
        # 第3轮：只提交 id=0（部分覆盖 -> 追问）
        _msg(tool_calls=[_tool_call('submit_verdicts', {
            'verdicts': [{'id': 0, 'keep': True, 'reason': '显示', 'evidence': 'a.rpy:2', 'apply': 'wrap'}]
        }, 's2')]),
        # 第4轮：纯文本返回 id=1（完成）
        _msg(content='[{"id": 1, "keep": false, "reason": "键名", "evidence": "a.rpy:3"}]'),
    ]
    translator = SimpleNamespace(
        config=_cfg(max_context=5000, max_tokens=1024),
        chat_completion=lambda **_kw: seq.pop(0),
        last_response_meta={'usage': {'prompt_tokens': 100, 'completion_tokens': 30}, 'finish_reason': 'stop'},
    )
    screener = AIScreener(translator, str(game_dir))
    try:
        got = screener._refine_batch([(0, c0), (1, c1)])
        assert got[0] == (True, '显示', 'a.rpy:2', 'wrap')
        assert got[1] == (False, '键名', 'a.rpy:3', '')
    finally:
        screener.close()

    # 达轮数上限：未锚定抛 RuntimeError（含 >8 条展示截断）
    cands = [(i, _make_cand(f'Item{i}', 'a.rpy', 2)) for i in range(9)]
    screener_fail = AIScreener(
        SimpleNamespace(
            config=_cfg(),
            chat_completion=lambda **_kw: _msg(content='not json'),
            last_response_meta={},
        ),
        str(game_dir),
    )
    screener_fail.MAX_ROUNDS = 1
    try:
        with pytest.raises(RuntimeError, match='等 9 条'):
            screener_fail._refine_batch(cands)
    finally:
        screener_fail.close()

    # 达轮数上限：锚定复核维持原判
    screener_anch = AIScreener(
        SimpleNamespace(
            config=_cfg(),
            chat_completion=lambda **_kw: _msg(content='still no verdict'),
            last_response_meta={},
        ),
        str(game_dir),
    )
    screener_anch.MAX_ROUNDS = 1
    try:
        got_a = screener_anch._refine_batch([(0, c0)], anchored={0: {'keep': True, 'reason': '原判保留'}})
        assert got_a[0][0] is True
    finally:
        screener_anch.close()


def test_refine_screen_tiebreak_abort_and_grayzone_evidence(tmp_path):
    src = 'label start:\n    text "Hello"\n    if mode == "Hello":\n        pass\n'
    game_dir = _write_game(tmp_path, {'a.rpy': src})
    lines = src.split('\n')
    good_hash = hashlib.sha256('\n'.join(lines[0:4]).encode()).hexdigest()

    c = _make_cand('Hello', 'a.rpy', 2, context_hash=good_hash)
    screener = AIScreener(SimpleNamespace(config=_cfg()), str(game_dir))
    try:
        # 证据校验各种分支
        ok, err = screener._verify_grayzone_evidence(c, 'no citation', {}, set(), prior_keep=True, new_keep=False)
        assert not ok and '没有可核对' in err

        bad_hash_c = _make_cand('Hello', 'a.rpy', 2, context_hash='deadbeef')
        ok, err = screener._verify_grayzone_evidence(bad_hash_c, 'a.rpy:2', {'a.rpy': [(1, 4)]}, set(), prior_keep=True, new_keep=False)
        assert not ok and '源码已变化' in err

        ok, err = screener._verify_grayzone_evidence(c, 'missing.rpy:1', {}, set(), prior_keep=True, new_keep=False)
        assert not ok and '越界' in err

        ok, err = screener._verify_grayzone_evidence(c, 'a.rpy:3', {}, set(), prior_keep=True, new_keep=False)
        assert ok and err == ''

        # 远行未在工具查证范围内 -> 拒绝
        ok, err = screener._verify_grayzone_evidence(
            _make_cand('Hello', 'a.rpy', 2), 'a.rpy:3', {}, set(), prior_keep=False, new_keep=True
        )
        assert ok is True  # line 3 在 line 2 ±6 范围内且窗口含 text "Hello"

        # 双跑分歧 -> 第 3 跑决胜 & 流中断中止
        run_count = 0
        def _tie_chat(**_kw):
            nonlocal run_count
            run_count += 1
            if run_count == 1:
                return _msg(tool_calls=[_tool_call('submit_verdicts', {
                    'verdicts': [{'id': 0, 'keep': True, 'reason': '显示', 'evidence': 'a.rpy:2'}]
                })])
            if run_count == 2:
                return _msg(tool_calls=[_tool_call('submit_verdicts', {
                    'verdicts': [{'id': 0, 'keep': False, 'reason': '比较', 'evidence': 'a.rpy:3'}]
                })])
            return _msg(tool_calls=[_tool_call('submit_verdicts', {
                'verdicts': [{'id': 0, 'keep': False, 'reason': '比较', 'evidence': 'a.rpy:3'}]
            })])

        screener.translator = SimpleNamespace(config=_cfg(), chat_completion=_tie_chat, last_response_meta={})
        c_tb = _make_cand('Hello', 'a.rpy', 2)
        screener._refine_screen([c_tb], {}, anchored={0: {'keep': True, 'reason': '旧判'}})
        assert c_tb.ai_keep is False and c_tb.ai_confident is True

        # 决胜阶段抛 OutputTruncatedError -> 标记 ai_failed=True
        c_fail = _make_cand('Hello', 'a.rpy', 2)
        calls_f = 0
        def _fail_tb(**_kw):
            nonlocal calls_f
            calls_f += 1
            if calls_f <= 2:
                raise RuntimeError('parse error')
            raise OutputTruncatedError('truncated')

        screener.translator = SimpleNamespace(config=_cfg(), chat_completion=_fail_tb, last_response_meta={})
        screener._refine_screen([c_fail], {})
        assert c_fail.ai_failed is True and c_fail.ai_confident is False

        # StreamInterruptedError 立即向外传播
        screener.translator = SimpleNamespace(
            config=_cfg(),
            chat_completion=lambda **_kw: (_ for _ in ()).throw(StreamInterruptedError('broken')),
            last_response_meta={},
        )
        with pytest.raises(StreamInterruptedError):
            screener._refine_screen([_make_cand('Hello', 'a.rpy', 2)], {})
    finally:
        screener.close()


def test_screen_all_full_flow_and_remaining_refine_branches(tmp_path):
    """补齐 screen_all 全流程、粗筛 ContextLengthError、精审 1:1 未决、锚定校验与上下文超限提前退出。"""
    src = 'label start:\n    $ x = "Ambiguous"\n    text "Other"\n'
    game_dir = _write_game(tmp_path, {'a.rpy': src})
    c = _make_cand('Ambiguous', 'a.rpy', 2)

    # 1) screen_all 全流程（规则 unknown -> 粗筛分裂 -> 精审双跑一致）
    def _analyze_text(_prompt, temperature=0, task_type=''):
        if not hasattr(_analyze_text, 'n'):
            _analyze_text.n = 0
        _analyze_text.n += 1
        return json.dumps([{'id': 0, 'keep': _analyze_text.n == 1, 'reason': 'V'}])

    translator = SimpleNamespace(
        config=_cfg(),
        analyze_text=_analyze_text,
        chat_completion=lambda **_kw: _msg(tool_calls=[_tool_call('submit_verdicts', {
            'verdicts': [{'id': 0, 'keep': True, 'reason': '可见', 'evidence': 'a.rpy:2'}]
        })]),
        last_response_meta={},
    )
    screener = AIScreener(translator, str(game_dir))
    try:
        progress = {}
        screener.screen_all([c], progress)
        assert progress['finished'] is True
        assert c.ai_keep is True and c.ai_confident is True
    finally:
        screener.close()

    # 2) _coarse_screen：ContextLengthError 对半拆分后重试成功
    c_a = _make_cand('A', 'a.rpy', 2)
    c_b = _make_cand('B', 'a.rpy', 2)
    ctx_calls = 0

    def _ctx_split(_prompt, temperature=0, task_type=''):
        nonlocal ctx_calls
        ctx_calls += 1
        if ctx_calls == 1:
            raise ContextLengthError('too big')
        return json.dumps([{'id': 0, 'keep': True, 'reason': 'V'}, {'id': 1, 'keep': True, 'reason': 'V'}])

    sc_ctx = AIScreener(SimpleNamespace(config=_cfg(), analyze_text=_ctx_split, last_response_meta={}), str(game_dir))
    try:
        sc_ctx._coarse_screen([c_a, c_b], {})
        assert ctx_calls >= 3
    finally:
        sc_ctx.close()

    # 3) _refine_screen：双跑 1 有效 1 失败，决胜跑给反对票 -> 1:1 保持未决
    c_tie = _make_cand('Ambiguous', 'a.rpy', 2)
    n_tie = 0

    def _one_to_one(**_kw):
        nonlocal n_tie
        n_tie += 1
        if n_tie == 1:
            return _msg(tool_calls=[_tool_call('submit_verdicts', {
                'verdicts': [{'id': 0, 'keep': True, 'reason': 'keep', 'evidence': 'a.rpy:2'}]
            })])
        if n_tie == 2:
            raise RuntimeError('transient parse')
        return _msg(tool_calls=[_tool_call('submit_verdicts', {
            'verdicts': [{'id': 0, 'keep': False, 'reason': 'drop', 'evidence': 'a.rpy:2'}]
        })])

    sc_tie = AIScreener(SimpleNamespace(config=_cfg(), chat_completion=_one_to_one, last_response_meta={}), str(game_dir))
    try:
        sc_tie._refine_screen([c_tie], {})
        assert c_tie.ai_keep is None and c_tie.ai_confident is False
    finally:
        sc_tie.close()

    # 4) _refine_screen 锚定模式无多数票 -> 维持原判并置 ai_needs_verify=True
    c_anc = _make_cand('Ambiguous', 'a.rpy', 2)
    sc_anc = AIScreener(
        SimpleNamespace(
            config=_cfg(),
            chat_completion=lambda **_kw: (_ for _ in ()).throw(RuntimeError('fail')),
            last_response_meta={},
        ),
        str(game_dir),
    )
    try:
        sc_anc._refine_screen([c_anc], {}, anchored={0: {'keep': True, 'reason': '旧判'}})
        assert c_anc.ai_keep is True and c_anc.ai_needs_verify is True
    finally:
        sc_anc.close()

    # 5) _verify_grayzone_evidence：缺失源文件 & 静态证据点 & 远行未关联
    far_file = game_dir / 'far.rpy'
    far_file.write_text('\n'.join(f'    pass  # {i}' for i in range(1, 20)), encoding='utf-8')
    sc_ev = AIScreener(SimpleNamespace(config=_cfg()), str(game_dir))
    try:
        ok, err = sc_ev._verify_grayzone_evidence(
            _make_cand('X', 'missing.rpy', 1, context_hash='abc'),
            'a.rpy:2', {}, set(), prior_keep=True, new_keep=False,
        )
        assert not ok and '缺失' in err

        ok2, err2 = sc_ev._verify_grayzone_evidence(
            _make_cand('Ambiguous', 'a.rpy', 2, static_sites=[{'site': 'far.rpy:10', 'kind': 'display', 'text': 'x'}]),
            'far.rpy:10', {}, set(), prior_keep=False, new_keep=True,
        )
        assert ok2 and err2 == ''

        ok3, err3 = sc_ev._verify_grayzone_evidence(
            _make_cand('Ambiguous', 'a.rpy', 2),
            'far.rpy:15', {}, set(), prior_keep=True, new_keep=False,
        )
        assert not ok3 and '查证范围' in err3
    finally:
        sc_ev.close()

    # 6) _refine_batch 工具循环与强行交卷时抛出 OutputTruncatedError 均正确传播
    sc_tr = AIScreener(
        SimpleNamespace(
            config=_cfg(),
            chat_completion=lambda **_kw: (_ for _ in ()).throw(OutputTruncatedError('trunc', usage={'prompt_tokens': 10, 'completion_tokens': 5})),
            last_response_meta={},
        ),
        str(game_dir),
    )
    try:
        with pytest.raises(OutputTruncatedError):
            sc_tr._refine_batch([(0, _make_cand('Ambiguous', 'a.rpy', 2))])
    finally:
        sc_tr.close()
