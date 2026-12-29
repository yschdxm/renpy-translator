"""项目概览语言面板使用的只读范围清单与单行纠正回归。"""
import asyncio
from unittest.mock import Mock

from db import ProjectDatabase
from server.api import names as names_api


class _State:
    def __init__(self, db):
        from server.jobs.registry import JobRegistry
        self.jobs = JobRegistry(None, None)
        self.current_project = 'demo'
        self.db = db
        self.logger = Mock()

    async def db_call(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)

    async def run_sync(self, fn, *args, **kwargs):
        return fn(*args, **kwargs)


def _database(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'project_language.db'))
    db.connect()
    db.insert_characters([dict(variable='jk', display_name='Jack', cn_name='杰克')])
    db.insert_dialogues([
        dict(file_path='game/Dia 1.rpy', label='intro', character='jk', line_number=10,
             original_text='Hola Jack, gracias por venir.'),
        dict(file_path='game/Dia 2.rpy', label='finale', character='jk', line_number=20,
             original_text='Hello Jack, this is the final scene.'),
    ])
    db.insert_ui_texts([
        dict(file_path='renpy/common/00gui.rpy', label='', line_number=3,
             original_text='Are you sure you want to start the game?'),
    ])
    return db


def test_language_scopes_listing_is_read_only_sorted_and_filtered(tmp_path):
    db = _database(tmp_path)
    try:
        st = _State(db)
        before = db._conn.total_changes
        data = asyncio.run(names_api.list_language_scopes(state=st))
        assert db._conn.total_changes == before

        # 文件按行数再按路径排序；场景只返回非空标签并保留两种文本的统计。
        assert [f['key'] for f in data['files']] == [
            'game/Dia 1.rpy', 'game/Dia 2.rpy', 'renpy/common/00gui.rpy',
        ]
        assert data['files'][0]['dialogue'] == 1 and data['files'][0]['ui'] == 0
        assert data['files'][2]['ui'] == 1 and data['files'][2]['dialogue'] == 0
        assert [s['key'] for s in data['scenes']] == ['finale', 'intro']
        assert data['rows'] == []

        searched = asyncio.run(names_api.list_language_scopes(
            kind='dialogue', q='GRACIAS', limit=10, state=st,
        ))
        assert [r['row_key'] for r in searched['rows']] == ['dialogue-1']
        assert searched['rows'][0]['file'] == 'game/Dia 1.rpy'
        assert searched['rows'][0]['speaker'] == 'jk'

        # LIKE 通配符按字面搜索，不作为全表通配。
        wildcard = asyncio.run(names_api.list_language_scopes(q='%', state=st))
        assert wildcard['rows'] == []

        exact = asyncio.run(names_api.list_language_scopes(row_key='ui-1', state=st))
        assert len(exact['rows']) == 1
        assert exact['rows'][0]['kind'] == 'ui'
        assert exact['rows'][0]['row_key'] == 'ui-1'
        assert exact['rows'][0]['original'].startswith('Are you sure')
        assert db._conn.total_changes == before
    finally:
        db.close()


def test_row_override_roundtrip_is_visible_to_scope_listing_and_clearable(tmp_path):
    db = _database(tmp_path)
    try:
        st = _State(db)
        req = names_api.LanguageUpdateIn(
            scope_type='row', scope_key='dialogue-1', mode='locked', language='ja',
        )
        pv = asyncio.run(names_api.preview_language_change(req, st))
        assert pv['digest']
        req.digest = pv['digest']
        applied = asyncio.run(names_api.apply_language_change(req, st))
        assert applied['ok'] is True
        assert db.build_language_config().row_overrides['dialogue-1'] == 'ja'

        exact = asyncio.run(names_api.list_language_scopes(row_key='dialogue-1', state=st))
        row = exact['rows'][0]
        assert row['override'] == 'ja' and row['effective'] == 'ja' and row['source'] == 'row_override'
        # 手工锁定时后端会同步写 detected_lang；清单不能再把锁定值伪装成自动检测结果。
        assert row['mode'] == 'locked' and row['detected'] == ''

        # 清除也先预览；带摘要清除后恢复继承，范围清单不再报告人工覆盖。
        clear = names_api.LanguageUpdateIn(
            scope_type='row', scope_key='dialogue-1', mode='auto', language='und', clear=True,
        )
        clear_pv = asyncio.run(names_api.preview_language_change(clear, st))
        clear.digest = clear_pv['digest']
        asyncio.run(names_api.apply_language_change(clear, st))
        assert 'dialogue-1' not in db.build_language_config().row_overrides
        after = asyncio.run(names_api.list_language_scopes(row_key='dialogue-1', state=st))['rows'][0]
        assert after['override'] == '' and after['source'] != 'row_override'
    finally:
        db.close()


def test_reidentify_keeps_manual_project_lock_and_override(tmp_path):
    db = _database(tmp_path)
    try:
        st = _State(db)
        lock = names_api.LanguageUpdateIn(scope_type='project', scope_key='', mode='locked', language='fr')
        pv = asyncio.run(names_api.preview_language_change(lock, st))
        lock.digest = pv['digest']
        asyncio.run(names_api.apply_language_change(lock, st))

        detected = asyncio.run(names_api.detect_language_api(names_api.LanguageDetectIn(save=True), st))
        assert detected['project']['language'] == 'es'
        cfg = db.build_language_config()
        assert cfg.mode == 'locked' and cfg.project_language == 'fr'
        profile = next(p for p in db.get_source_language_profiles() if p['scope_type'] == 'project')
        assert profile['mode'] == 'locked' and profile['override_lang'] == 'fr'
        assert profile['detected_lang'] == 'es'
    finally:
        db.close()
