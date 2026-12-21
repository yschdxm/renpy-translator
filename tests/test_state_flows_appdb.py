"""app.db 数据迁移、任务状态、事件裁剪、定时任务 CRUD 与用量隔离测试。"""
import json
import sqlite3

import pytest

from server.appdb import EVENT_KEEP, AppDatabase


def test_old_app_db_migrates_missing_meta_json_column(tmp_path):
    """旧版本 app.db 的 api_log_entries 缺少 meta_json 列时，打开库应自动补列并保留历史行。"""
    db_path = tmp_path / 'data' / 'app.db'
    db_path.parent.mkdir(parents=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute("""
        CREATE TABLE api_log_entries (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            ts            TEXT NOT NULL,
            duration_ms   INTEGER,
            ok            INTEGER NOT NULL DEFAULT 1,
            attempt       INTEGER NOT NULL DEFAULT 1,
            error         TEXT,
            task_type     TEXT,
            model         TEXT,
            usage_json    TEXT,
            request_json  TEXT,
            response_json TEXT
        )
    """)
    conn.execute(
        "INSERT INTO api_log_entries(ts, duration_ms, ok, attempt, error, task_type, model, "
        "usage_json, request_json, response_json) VALUES(?,?,?,?,?,?,?,?,?,?)",
        ('2026-10-01T10:00:00', 120, 1, 1, '', 'translate', 'mock-model',
         '{"input_tokens": 10, "output_tokens": 5}', '{"messages": []}', '{"text": "你好"}'),
    )
    conn.commit()
    conn.close()

    db = AppDatabase(db_path)
    try:
        rows = db.list_api_log_entries(limit=10)
        assert len(rows) == 1
        assert rows[0]['model'] == 'mock-model'
        assert rows[0]['meta'] == {}

        # 新写入带 meta 的记录也应正常持久化
        new_id = db.insert_api_log_entry({
            'ts': '2026-10-02T11:00:00',
            'duration_ms': 80,
            'ok': True,
            'attempt': 1,
            'task_type': 'translate',
            'model': 'mock-model',
            'usage': {'prompt_tokens': 20, 'completion_tokens': 10},
            'request': {'messages': ['hi']},
            'response': {'text': '嗨'},
            'meta': {'provider': 'openai', 'mode': 'batch'},
        })
        assert new_id > rows[0]['id']
        all_rows = db.list_api_log_entries(limit=10)
        assert len(all_rows) == 2
        assert all_rows[1]['meta'] == {'provider': 'openai', 'mode': 'batch'}
    finally:
        db.close()


def test_scheduled_task_update_fields_and_empty_noop(tmp_path):
    """update_scheduled_task 覆盖 enabled/params/schedule 字段更新及空参数 no-op。"""
    db = AppDatabase(tmp_path / 'app.db')
    try:
        tid = db.add_scheduled_task({
            'name': '初始计划',
            'kind': 'texts.translate-all.dialogue',
            'project': 'demo',
            'params': {'filter_mode': 'untranslated'},
            'schedule_type': 'window',
            'schedule': {'start': '01:00', 'end': '04:00'},
            'repeat_policy': 'once',
            'enabled': True,
        })

        # 无任何更新字段 → 返回 False 且不改动数据
        assert db.update_scheduled_task(tid) is False
        orig = db.get_scheduled_task(tid)
        assert orig['enabled'] is True
        assert orig['params'] == {'filter_mode': 'untranslated'}
        assert orig['schedule'] == {'start': '01:00', 'end': '04:00'}

        # 同时更新 enabled、params、schedule、repeat_policy 与状态字段
        ok = db.update_scheduled_task(
            tid,
            enabled=False,
            params={'filter_mode': 'all', 'character': 'anna'},
            schedule={'start': '02:30', 'end': '05:30'},
            repeat_policy='daily',
            last_job_id='job-xyz',
            last_status='已触发',
            last_fired_at='2026-10-17T02:31:00',
        )
        assert ok is True
        updated = db.get_scheduled_task(tid)
        assert updated['enabled'] is False
        assert updated['params'] == {'filter_mode': 'all', 'character': 'anna'}
        assert updated['schedule'] == {'start': '02:30', 'end': '05:30'}
        assert updated['repeat_policy'] == 'daily'
        assert updated['last_job_id'] == 'job-xyz'
        assert updated['last_status'] == '已触发'
        assert updated['last_fired_at'] == '2026-10-17T02:31:00'

        # 更新不存在的任务返回 False
        assert db.update_scheduled_task('missing-id', enabled=True) is False
    finally:
        db.close()


def test_job_scope_completion_and_terminal_cleanup(tmp_path):
    """job_scope/record_completed 在终态 succeeded/cancelled 时清理，failed/interrupted 时保留。"""
    db = AppDatabase(tmp_path / 'app.db')
    try:
        jid = db.create_job('translate', '翻译批次', {
            'project': 'demo',
            '_scope': {'entries': {'1': 'a', '2': 'b', '3': 'c'}, 'version': 1},
        })
        job = db.get_job(jid)
        assert '_scope' not in job['payload']
        assert job['payload']['resume_version'] == 1

        db.record_completed(jid, [1])
        remaining = db.job_scope(jid)
        assert remaining == {'entries': {'2': 'b', '3': 'c'}, 'version': 1}

        # interrupted 终态保留未完成范围以供后续恢复
        db.update_job(jid, status='interrupted')
        assert db.job_scope(jid) == {'entries': {'2': 'b', '3': 'c'}, 'version': 1}

        # succeeded 后清理 scope 和 completed 记录
        db.update_job(jid, status='succeeded', result={'done': 3})
        assert db.job_scope(jid) is None
        assert db.get_job(jid)['result'] == {'done': 3}

        # mark_interrupted 仅标记活跃任务
        j_run = db.create_job('translate', '运行中', {})
        j_wait = db.create_job('translate', '等待输入', {})
        db.update_job(j_wait, status='waiting_input', question={'prompt': 'ok?'})
        assert len(db.list_jobs(active_only=True)) == 2
        assert db.mark_interrupted() == 2
        assert db.list_jobs(active_only=True) == []
        assert db.get_job(j_run)['status'] == 'interrupted'
        assert db.get_job(j_wait)['status'] == 'interrupted'
    finally:
        db.close()


def test_event_pruning_and_api_details_clear_preserves_daily_usage(tmp_path):
    """事件超出 EVENT_KEEP 会裁剪最旧事件；清理 API 明细不影响每日用量汇总。"""
    db = AppDatabase(tmp_path / 'app.db')
    try:
        jid = db.create_job('translate', '事件测试', {})
        # 只插入少量超出阈值的条目，直接验证边界语义
        for i in range(EVENT_KEEP + 3):
            seq = db.add_event(jid, 'progress', {'i': i})
        assert seq == EVENT_KEEP + 3
        events = db.get_events(jid, after_seq=0)
        assert len(events) == EVENT_KEEP
        assert events[0]['seq'] == 4
        assert events[-1]['seq'] == EVENT_KEEP + 3

        # 写入两条调用轨迹并检查 clear_api_details 后 daily_usage 保留
        for idx in range(2):
            db.insert_api_log_entry({
                'ts': '2026-10-17T12:00:00',
                'duration_ms': 50 + idx,
                'ok': idx == 0,
                'attempt': 1,
                'task_type': 'dialogue',
                'model': 'fake-llm',
                'usage': {'input_tokens': 100, 'output_tokens': 25},
                'request': {'q': idx},
                'response': {'a': idx},
                'meta': {'provider': 'mock'},
            })
        assert len(db.list_api_log_entries(limit=10)) == 2
        usage_before = db.daily_usage('dialogue')
        assert len(usage_before) == 1
        assert usage_before[0]['calls'] == 2
        assert usage_before[0]['failed'] == 1
        assert usage_before[0]['input'] == 200
        assert usage_before[0]['output'] == 50

        db.clear_api_details()
        assert db.list_api_log_entries(limit=10) == []
        usage_after = db.daily_usage('dialogue')
        assert usage_after == usage_before
    finally:
        db.close()
