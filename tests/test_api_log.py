"""API 轨迹日志：常开与脱敏、失败记录、DB 持久化/裁剪/翻页、不泄露 key。"""
import json
from types import SimpleNamespace

import pytest

from llm_client import LLMClient
from server.state import AppState, _api_json_safe

META = {'ok': True, 'duration_ms': 12, 'attempt': 1, 'error': ''}


@pytest.fixture
def state(tmp_path):
    return AppState(tmp_path)


def _entries(state, **kw):
    return state.app_db.list_api_log_entries(**kw)


@pytest.mark.parametrize('old', [None, '0', '1'])
def test_always_records(state, old):
    if old is not None:
        state.app_db.set_setting('api_log', old)
    state._on_api_log({'model': 'm', 'headers': {'Authorization': 'private'},
                       'messages': [{'content': 'visible', 'api_key': 'secret'}]},
                      {'usage': {}, 'error': 'Bearer secret'}, 'dialogue', META)
    full = _entries(state)[0]
    assert 'secret' not in json.dumps(full) and 'private' not in json.dumps(full)
    assert full['request']['messages'][0]['content'] == 'visible'
    summary = _entries(state, summary=True)[0]
    assert 'request' not in summary and 'response' not in summary
    assert _entries(state, summary=True, after_id=summary['id']) == []


def test_records_entries(state):
    state._on_api_log({'model': 'm', 'messages': [{'role': 'user', 'content': 'hi'}]},
                      {'usage': {'prompt_tokens': 3}}, 'dialogue', META)
    e = _entries(state)[0]
    assert e['task_type'] == 'dialogue' and e['model'] == 'm'
    assert e['usage']['prompt_tokens'] == 3
    assert e['ok'] and e['duration_ms'] == 12
    assert 'api_key' not in e['request']
    # 持久化：重开库仍在（不依赖内存/进程）
    state.app_db.close()
    from server.appdb import AppDatabase
    db2 = AppDatabase(state.root / 'data' / 'app.db')
    try:
        assert len(db2.list_api_log_entries()) == 1
    finally:
        db2.close()


def test_legacy_env_does_not_duplicate_plaintext(state, monkeypatch):
    monkeypatch.setenv('API_LOG', '1')
    state._on_api_log({'model': 'm'}, {}, 'test', META)
    assert len(_entries(state)) == 1
    assert not (state.root / 'logs/api.log').exists()


def test_failure_entry_records_error(state):
    state._on_api_log({'model': 'm'}, {'error': '请求超时'}, 'dialogue',
                      {'ok': False, 'duration_ms': 9, 'attempt': 3,
                       'error': '请求超时'})
    e = _entries(state)[0]
    assert not e['ok'] and e['error'] == '请求超时' and e['attempt'] == 3


def test_filter_and_pagination(state):
    for i in range(5):
        state._on_api_log({'model': f'm{i}'}, {}, 'dialogue' if i % 2 else 'name', META)
    entries = _entries(state, limit=10)
    assert [e['model'] for e in entries] == ['m0', 'm1', 'm2', 'm3', 'm4']
    only_name = _entries(state, limit=10, task_type='name')
    assert [e['model'] for e in only_name] == ['m0', 'm2', 'm4']
    page = _entries(state, limit=2, before_id=entries[3]['id'])
    # 向前翻页 = before_id 之前最近的 N 条（紧邻的更早历史）
    assert [e['model'] for e in page] == ['m1', 'm2']
    tail = _entries(state, limit=2)
    assert [e['model'] for e in tail] == ['m3', 'm4']


def test_prune_keeps_recent(state):
    keep = state.app_db.API_LOG_KEEP
    for i in range(keep + 30):
        state._on_api_log({'model': f'm{i}'}, {}, 'dialogue', META)
    rows = _entries(state, limit=1000)
    # 懒裁剪：每20条一裁，上界 = keep + 裁剪周期
    assert len(rows) <= keep + state.app_db._API_LOG_PRUNE_EVERY
    assert rows[-1]['model'] == f'm{keep + 29}'  # 最新保留


def test_legacy_jsonl_import_duration_null(state):
    """旧 jsonl 一次性导入：耗时置 NULL（迁移产物不可信）、防重导"""
    logs = state.root / 'logs'
    logs.mkdir(parents=True, exist_ok=True)
    rec = {'id': 7, 'ts': '2026-10-18 10:00:00', 'duration_ms': 0,
           'ok': True, 'attempt': 1, 'error': '', 'task_type': 'dialogue',
           'model': 'm', 'usage': {}, 'request': {'model': 'm'}, 'response': {}}
    (logs / 'api.log.jsonl').write_text(json.dumps(rec) + '\n', encoding='utf-8')
    state._import_legacy_api_jsonl()
    rows = _entries(state)
    assert len(rows) == 1 and rows[0]['duration_ms'] is None
    # 防重导：再跑一次不重复
    state._import_legacy_api_jsonl()
    assert len(_entries(state)) == 1


def test_api_json_safe_deep_converts():
    class _Msg:
        def model_dump(self):
            return {'role': 'tool', 'content': 'x'}

    out = _api_json_safe({'messages': [_Msg(), 'plain'], 'n': 1})
    assert out == {'messages': [{'role': 'tool', 'content': 'x'}, 'plain'], 'n': 1}


# ---- llm_client：成功/失败都回调 meta；不发 max_tokens ----

class _FakeCompletions:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.kwargs_seen = []

    def create(self, **kwargs):
        self.kwargs_seen.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.response


def _client(callback, completions):
    cfg = SimpleNamespace(api_key='x', api_base='http://localhost', model='m',
                          temperature=None, max_tokens=None, timeout=1)
    c = LLMClient(cfg, api_log_callback=callback)
    c.client = SimpleNamespace(
        chat=SimpleNamespace(completions=completions))
    return c


def _response():
    return SimpleNamespace(
        model_dump=lambda: {'usage': {'prompt_tokens': 10}},
        choices=[SimpleNamespace(
            message=SimpleNamespace(content='ok', tool_calls=None))])


def test_success_logs_meta_and_omits_max_tokens():
    logged = []
    comp = _FakeCompletions(response=_response())
    c = _client(lambda *a: logged.append(a), comp)
    out = c.chat_completion([{'role': 'user', 'content': 'hi'}], task_type='dialogue')
    assert out == 'ok'
    req, resp, task_type, meta = logged[0]
    assert meta['ok'] is True and meta['attempt'] == 1 and 'max_tokens' not in req
    assert 'max_tokens' not in comp.kwargs_seen[0]
    assert resp['usage']['prompt_tokens'] == 10


def test_retry_exhaustion_logs_failure(monkeypatch):
    import httpx
    import openai
    from llm_client import time as llm_time
    monkeypatch.setattr(llm_time, 'sleep', lambda _s: None)
    logged = []
    err = openai.APIConnectionError(request=None)
    err.__cause__ = httpx.ConnectError('connection refused')
    comp = _FakeCompletions(error=err)
    c = _client(lambda *a: logged.append(a), comp)
    with pytest.raises(Exception, match='API 调用失败'):
        c.chat_completion([{'role': 'user', 'content': 'hi'}], task_type='test')
    assert len(comp.kwargs_seen) == LLMClient.MAX_RETRIES
    assert len(logged) == LLMClient.MAX_RETRIES
    assert len({entry[3]['send_id'] for entry in logged}) == len(logged)
    assert len({entry[3]['request_id'] for entry in logged}) == 1
    req, resp, task_type, meta = logged[-1]
    assert not meta['ok'] and meta['attempt'] == LLMClient.MAX_RETRIES
    assert 'error' in resp and meta['error']


def test_daily_counts_survive_detail_prune_and_clear(state):
    db = state.app_db
    db.API_LOG_BYTES = 1024
    for i in range(20):
        usage = {'prompt_tokens': 1000, 'completion_tokens': 25,
                 'prompt_cache_hit_tokens': 800 if i % 2 else 0}
        state._on_api_log({'model': 'm', 'messages': ['a' * 1000]},
                          {'usage': usage}, 'dialogue', META)
    assert len(_entries(state)) == 1
    db.clear_api_details()
    assert not _entries(state)
    record, = db.daily_usage()
    assert record['calls'] == 20 and record['known'] == 20
    assert record['cached'] / record['measured'] == .4
    assert record['input'] == 20000 and record['output'] == 500
    state._on_api_log({}, {}, 'name', META)
    assert db.daily_usage('name')[0]['known'] == 0


def test_transport_matrix_has_stable_prefix_and_no_implicit_cache_fields():
    from provider_presets import list_provider_presets
    from prompts import build_system_prompt, build_batch_user_prompt
    from translator import _submit_translations_tools
    presets = list_provider_presets()
    assert len(presets) >= 20
    for p in presets + [dict(id='deepseek', api_base='https://custom.invalid', models=[])]:
        comp = _FakeCompletions(response=_response())
        logged = []
        c = _client(lambda *args: logged.append(args), comp)
        c.config.provider = p['id']
        c.config.api_base = p['api_base']
        c.config.model = (p['models'] or [{'id': 'other'}])[0]['id']
        assert c._is_anthropic() == (p.get('protocol') == 'anthropic')
        for value in ['Hello', 'Goodbye']:
            msgs = [dict(role='system', content=build_system_prompt()),
                    dict(role='user', content=build_batch_user_prompt([dict(original_text=value)]))]
            c.chat_completion(msgs, tools=_submit_translations_tools(), task_type='dialogue')
        first, second = comp.kwargs_seen
        assert first['messages'][0] == second['messages'][0]
        assert first['tools'] == second['tools']
        assert first['messages'][1] != second['messages'][1]
        assert not {'cache_control', 'extra_body', '_cache_prefix'} & first.keys()
        if p['id'] in ('volcengine', 'mistral'):
            assert first['prompt_cache_key'] == second['prompt_cache_key']
        else:
            assert 'prompt_cache_key' not in first
        assert logged[-1][3]['provider'] == (p['id'] if p in presets else 'custom')


def test_diagnostics_fills_missing_labels_and_handles_non_dict_response(state):
    from server.diagnostics import record_call

    record_call(state.app_db, {'model': ''}, {'model': 'resp-model', 'usage': 'invalid'}, '  ', {})
    row = _entries(state)[-1]
    assert row['task_type'] == 'unknown'
    assert row['model'] == 'resp-model'
    assert row['meta']['provider'] == 'unknown'
    assert row['usage'] == {}

    record_call(state.app_db, 'bad-req', 'bad-resp', None, {'provider': '  '})
    row2 = _entries(state)[-1]
    assert row2['task_type'] == 'unknown'
    assert row2['meta']['provider'] == 'unknown'
    assert row2['usage'] == {}

    usage_rows = state.app_db.daily_usage('unknown')
    assert len(usage_rows) == 2
    by_model = {r['model']: r for r in usage_rows}
    assert by_model['resp-model']['input_total'] is None
    assert by_model['unknown']['input_total'] is None
    assert by_model['unknown']['cache_hit_rate'] is None
    assert by_model['unknown']['measurable_ratio'] == 0.0


def test_daily_usage_weighted_ratios_breakdown_and_old_db_migration(tmp_path):
    import sqlite3
    from server.appdb import AppDatabase

    db_path = tmp_path / 'legacy.db'
    conn = sqlite3.connect(str(db_path))
    conn.executescript('''
        CREATE TABLE api_log_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL, duration_ms INTEGER, ok INTEGER NOT NULL DEFAULT 1,
            attempt INTEGER NOT NULL DEFAULT 1, error TEXT, task_type TEXT,
            model TEXT, usage_json TEXT, request_json TEXT, response_json TEXT
        );
        CREATE TABLE api_usage_daily (
            day TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, task_type TEXT NOT NULL,
            calls INTEGER NOT NULL, failed INTEGER NOT NULL, known INTEGER NOT NULL,
            input INTEGER NOT NULL, output INTEGER NOT NULL, cached INTEGER NOT NULL,
            measured INTEGER NOT NULL, written INTEGER NOT NULL, cache_known INTEGER NOT NULL,
            PRIMARY KEY(day,provider,model,task_type)
        );
        INSERT INTO api_usage_daily VALUES
            ('2026-12-01','openai','gpt-old','dialogue',2,0,2,1000,200,300,1000,0,2),
            ('2026-12-01','custom','m-unknown','name',1,1,0,0,0,0,0,0,0);
    ''')
    conn.commit()
    conn.close()

    # 重复打开旧库应幂等且保留历史数据
    db = AppDatabase(db_path)
    db.close()
    db = AppDatabase(db_path)
    try:
        old_dialogue, = db.daily_usage('dialogue')
        assert old_dialogue['input_known'] == 2 and old_dialogue['output_known'] == 2
        assert old_dialogue['input_total'] == 1000 and old_dialogue['output_total'] == 200
        assert old_dialogue['cached_total'] == 300
        assert old_dialogue['uncached_total'] is None
        assert old_dialogue['written_total'] is None
        assert old_dialogue['reasoning_total'] is None
        assert old_dialogue['cache_hit_rate'] == pytest.approx(0.3)
        assert old_dialogue['measurable_ratio'] == pytest.approx(1.0)

        old_name, = db.daily_usage('name')
        assert old_name['input_total'] is None
        assert old_name['output_total'] is None
        assert old_name['cached_total'] is None
        assert old_name['cache_hit_rate'] is None
        assert old_name['measurable_ratio'] == 0.0

        # 写入新记录：验证加权命中率、可计量比例、思考量与不重复计算
        db.insert_api_log_entry({
            'ts': '2026-12-02T10:00:00', 'ok': True, 'task_type': 'dialogue', 'model': 'm-new',
            'meta': {'provider': 'custom'},
            'usage': {
                'prompt_tokens': 1000,
                'prompt_tokens_details': {'cached_tokens': 800, 'cache_creation_input_tokens': 50},
                'completion_tokens': 100,
                'completion_tokens_details': {'reasoning_tokens': 40},
            },
            'request': {}, 'response': {},
        })
        db.insert_api_log_entry({
            'ts': '2026-12-02T10:01:00', 'ok': True, 'task_type': 'dialogue', 'model': 'm-new',
            'meta': {'provider': 'custom'},
            'usage': {'prompt_tokens': 200, 'prompt_tokens_details': {'cached_tokens': 0}},
            'request': {}, 'response': {},
        })
        db.insert_api_log_entry({
            'ts': '2026-12-02T10:02:00', 'ok': True, 'task_type': 'dialogue', 'model': 'm-new',
            'meta': {'provider': 'custom'},
            'usage': {'prompt_tokens': 500, 'completion_tokens': 50},
            'request': {}, 'response': {},
        })
        new_row = [r for r in db.daily_usage('dialogue') if r['day'] == '2026-12-02'][0]
        assert new_row['calls'] == 3
        assert new_row['input_total'] == 1700
        assert new_row['output_total'] == 150
        assert new_row['cached_total'] == 800
        assert new_row['written_total'] == 50
        assert new_row['uncached_total'] == 350  # (1000-800-50) + 200
        assert new_row['reasoning_total'] == 40
        assert new_row['measured'] == 1200
        assert new_row['cache_hit_rate'] == pytest.approx(800 / 1200)
        assert new_row['measurable_ratio'] == pytest.approx(2 / 3)
        assert new_row['usage_known_ratio'] == pytest.approx(2 / 3)

        db.clear_api_details()
        assert db.list_api_log_entries() == []
        after = [r for r in db.daily_usage('dialogue') if r['day'] == '2026-12-02'][0]
        assert after == new_row
    finally:
        db.close()


def test_legacy_import_retry_preserves_distinct_lines(state, monkeypatch):
    logs = state.root / 'logs'
    logs.mkdir(exist_ok=True)
    entry = json.dumps({'ts': '2025-12-12T12:21:22Z', 'model': 'm', 'task_type': 'ui',
                        'meta': {'provider': 'mock'}, 'request': {'token': 'sensitive'}})
    (logs / 'api.log.jsonl').write_text(entry + '\n' + entry + '\nnull\n{}\n', encoding='utf8')
    insert = state.app_db.insert_api_log_entry
    with monkeypatch.context() as patch:
        def interrupted(record):
            if _entries(state):
                raise OSError('interrupted')
            return insert(record)
        patch.setattr(state.app_db, 'insert_api_log_entry', interrupted)
        state._import_legacy_api_jsonl()
        assert len(_entries(state)) == 1
    state._import_legacy_api_jsonl()
    assert len(_entries(state)) == 2
    assert state.app_db.get_setting('api_log_imported') == '1'
    assert 'sensitive' not in json.dumps(_entries(state))
    assert state.app_db.usage_report()['summary']['count'] == 2
    assert state.app_db._conn.execute('SELECT offset FROM usage_hourly').fetchone()[0] == '+00:00'


def test_untrusted_model_and_token_keys(state):
    state._on_api_log({'model': ['invalid'], 'X-Auth-Token': 'sensitive', 'tokens': 14,
                       'OpenAI-API-Key': 'sensitive', 'X-Goog-Api-Key': 'sensitive',
                       'anthropic_api_key': 'sensitive', 'Bearer': 'sensitive',
                       'credentials': 'sensitive', 'credential': 'sensitive',
                       'Bearer sensitive': {'id_token': 'sensitive', 'private_key': 'sensitive'}},
                      {'model': ' safe ', 'secret_key': 'sensitive'}, 'ui', META)
    record, = _entries(state)
    assert record['model'] == 'safe'
    assert record['request']['tokens'] == 14
    assert 'sensitive' not in json.dumps(record)
