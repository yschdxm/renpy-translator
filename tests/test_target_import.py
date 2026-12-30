"""跨项目导入目标语言校验、活动层隔离、摘要加固与多类原子回滚测试。"""
import asyncio
import pytest
from fastapi.testclient import TestClient

from database import ProjectDatabase
from server.app import create_app
from services import text_import, translation_targets


def _set_target(db: ProjectDatabase, *, locale: str = '', layer: str = '',
                directory: str = '') -> None:
    if locale:
        db.set_meta('translation_target_locale', locale)
    if layer:
        db.set_meta('tl_target_language', layer)
    if directory:
        db.set_meta('tl_target_dir', directory)


def _seed_project(db: ProjectDatabase, *, locale: str = '', layer: str = '',
                  directory: str = '', dialogues=None, ui_texts=None,
                  characters=None) -> None:
    _set_target(db, locale=locale, layer=layer, directory=directory)
    if dialogues:
        db.insert_dialogues(dialogues)
    if ui_texts:
        db.insert_ui_texts(ui_texts)
    if characters:
        db.insert_characters(characters)


def _make_app_env(tmp_path, monkeypatch):
    monkeypatch.setenv('RT_HOME', str(tmp_path))
    app = create_app(tmp_path)
    return app


def _create_managed_project(state, name: str, *, locale: str = '', layer: str = '',
                            directory: str = '', dialogues=None, ui_texts=None,
                            characters=None) -> None:
    db = state.project_manager.create_project(name, str(state.project_manager.projects_dir / f'{name}_game'))
    try:
        _seed_project(db, locale=locale, layer=layer, directory=directory,
                      dialogues=dialogues, ui_texts=ui_texts, characters=characters)
    finally:
        db.close()


# ---- 1. 异目标（含简繁）在预览与提交均被拒绝 ----

@pytest.mark.parametrize('src_meta,tgt_meta', [
    ({'locale': 'zh-Hans', 'layer': 'chinese', 'directory': 'chinese'},
     {'locale': 'zh-Hant', 'layer': 'tchinese', 'directory': 'tchinese'}),
    ({'locale': 'zh-Hant', 'layer': 'tchinese', 'directory': 'tchinese'},
     {'locale': 'zh-Hans', 'layer': 'chinese', 'directory': 'chinese'}),
    ({'layer': 'schinese'}, {'layer': 'cht'}),
    ({'locale': 'ja', 'layer': 'japanese', 'directory': 'japanese'},
     {'locale': 'zh-Hans', 'layer': 'chinese', 'directory': 'chinese'}),
])
def test_cross_project_rejects_different_target_in_preview_and_apply(
        tmp_path, monkeypatch, src_meta, tgt_meta):
    app = _make_app_env(tmp_path, monkeypatch)

    with TestClient(app) as client:
        state = app.state.app_state
        _create_managed_project(
            state, 'src_proj', **src_meta,
            dialogues=[{'original_text': 'Hello!', 'translated_text': '源译文',
                        'is_translated': True, 'tl_language': src_meta.get('layer', 'chinese')}],
            ui_texts=[{'original_text': 'Start', 'translated_text': '开始',
                       'is_translated': True, 'tl_language': src_meta.get('layer', 'chinese')}],
        )
        _create_managed_project(
            state, 'tgt_proj', **tgt_meta,
            dialogues=[{'original_text': 'Hello!', 'translated_text': '',
                        'is_translated': False, 'tl_language': tgt_meta.get('layer', 'chinese')}],
            ui_texts=[{'original_text': 'Start', 'translated_text': '',
                       'is_translated': False, 'tl_language': tgt_meta.get('layer', 'chinese')}],
        )
        r = client.post('/api/sessions', json={'name': 'tgt_proj'})
        project = '/api/sessions/' + r.raise_for_status().json()['sid']
        assert r.status_code == 200

        prev = client.post(project + '/import/from-project/preview',
                           json={'source_project': 'src_proj', 'types': ['dialogue', 'ui']})
        assert prev.status_code == 400
        assert '目标语言' in prev.json().get('detail', prev.text)

        app_res = client.post(project + '/import/from-project/apply', json={
            'source_project': 'src_proj',
            'types': ['dialogue', 'ui'],
            'expected_digest': 'fake-digest',
            'selections': [{'type': 'dialogue', 'key': 1}],
        })
        assert app_res.status_code == 400
        assert '目标语言' in app_res.json().get('detail', app_res.text)

        # 目标库不得被修改
        db = state.project_manager.open_project('tgt_proj')
        try:
            assert all(not r['translated_text'] for r in db.get_all_dialogues())
            assert all(not r['translated_text'] for r in db.get_all_ui_texts())
        finally:
            db.close()


def test_list_source_projects_marks_target_compatibility(tmp_path, monkeypatch):
    app = _make_app_env(tmp_path, monkeypatch)

    with TestClient(app) as client:
        state = app.state.app_state
        _create_managed_project(state, 'cur_hans', locale='zh-Hans', layer='chinese', directory='chinese')
        _create_managed_project(state, 'alias_hans', layer='schinese')
        _create_managed_project(state, 'other_hant', locale='zh-Hant', layer='tchinese', directory='tchinese')
        _create_managed_project(state, 'other_ja', locale='ja', layer='japanese', directory='japanese')
        opened = client.post('/api/sessions', json={'name': 'cur_hans'})
        project = '/api/sessions/' + opened.raise_for_status().json()['sid']
        res = client.get(project + '/import/from-projects')
        assert res.status_code == 200
        data = res.json()
        assert data['current_target']['locale'] == 'zh-Hans'
        by_name = {p['name']: p for p in data['projects']}
        assert by_name['alias_hans']['target_locale'] == 'zh-Hans'
        assert by_name['alias_hans']['compatible'] is True
        assert by_name['other_hant']['target_locale'] == 'zh-Hant'
        assert by_name['other_hant']['compatible'] is False
        assert by_name['other_ja']['target_locale'] == 'ja'
        assert by_name['other_ja']['compatible'] is False


# ---- 2. 同目标别名按各自活动层匹配，非活动层（含大小写差异）绝不读写 ----

def test_same_target_aliases_read_and_write_only_active_layer(tmp_path, monkeypatch):
    app = _make_app_env(tmp_path, monkeypatch)

    with TestClient(app) as client:
        state = app.state.app_state
        # 源项目使用别名 schinese，同时混有 tchinese 和错误大小写 Chinese 行
        _create_managed_project(
            state, 'src_alias', locale='zh-Hans', layer='schinese', directory='schinese',
            dialogues=[
                {'original_text': 'Line A', 'translated_text': '活动层译文A',
                 'is_translated': True, 'tl_language': 'schinese'},
                {'original_text': 'Line B', 'translated_text': '繁体层译文B',
                 'is_translated': True, 'tl_language': 'tchinese'},
                {'original_text': 'Line C', 'translated_text': '大写层译文C',
                 'is_translated': True, 'tl_language': 'Chinese'},
                {'original_text': 'Line D', 'translated_text': '空层译文D',
                 'is_translated': True, 'tl_language': ''},
            ],
            ui_texts=[
                {'original_text': 'UI Ok', 'translated_text': '确定',
                 'is_translated': True, 'tl_language': 'schinese'},
                {'original_text': 'UI Hant', 'translated_text': '確定(繁)',
                 'is_translated': True, 'tl_language': 'tchinese'},
            ],
            characters=[{'variable': 'a', 'display_name': 'Alice', 'cn_name': '爱丽丝'}],
        )
        # 目标项目使用 chinese，同时混有 tchinese、Chinese 和空层行
        _create_managed_project(
            state, 'tgt_main', locale='zh-Hans', layer='chinese', directory='chinese',
            dialogues=[
                {'original_text': 'Line A', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
                {'original_text': 'Line A', 'translated_text': '保留繁体',
                 'is_translated': True, 'tl_language': 'tchinese'},
                {'original_text': 'Line A', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'Chinese'},
                {'original_text': 'Line A', 'translated_text': '',
                 'is_translated': False, 'tl_language': ''},
                {'original_text': 'Line B', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
                {'original_text': 'Line C', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
                {'original_text': 'Line D', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
            ],
            ui_texts=[
                {'original_text': 'UI Ok', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
                {'original_text': 'UI Ok', 'translated_text': '保留繁体UI',
                 'is_translated': True, 'tl_language': 'tchinese'},
                {'original_text': 'UI Hant', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
            ],
            characters=[{'variable': 'a', 'display_name': 'Alice', 'cn_name': ''}],
        )

        opened = client.post('/api/sessions', json={'name': 'tgt_main'})
        project = '/api/sessions/' + opened.raise_for_status().json()['sid']
        prev = client.post(project + '/import/from-project/preview',
                           json={'source_project': 'src_alias', 'types': ['dialogue', 'ui', 'names']})
        assert prev.status_code == 200
        data = prev.json()
        assert data['target']['locale'] == 'zh-Hans'
        assert data['source_target']['layer'] == 'schinese'
        assert data['target']['layer'] == 'chinese'

        direct_keys = {(r['type'], r['original']) for r in data['direct']}
        assert direct_keys == {
            ('dialogue', 'Line A'),
            ('ui', 'UI Ok'),
            ('names', 'Alice'),
        }
        assert len([r for r in data['direct'] if r['type'] == 'dialogue']) == 1

        selections = [{'type': r['type'], 'key': r['key']} for r in data['direct']]
        res = client.post(project + '/import/from-project/apply', json={
            'source_project': 'src_alias',
            'types': ['dialogue', 'ui', 'names'],
            'expected_digest': data['digest'],
            'selections': selections,
        })
        assert res.status_code == 200
        assert res.json()['counts'] == {'names': 1, 'dialogue': 1, 'ui': 1}

        db = state.project_manager.open_project('tgt_main')
        try:
            rows = {(r['original_text'], r['tl_language']): r['translated_text']
                    for r in db.get_all_dialogues()}
            assert rows[('Line A', 'chinese')] == '活动层译文A'
            assert rows[('Line A', 'tchinese')] == '保留繁体'
            assert rows[('Line A', 'Chinese')] == ''
            assert rows[('Line A', '')] == ''
            assert rows[('Line B', 'chinese')] == ''
            assert rows[('Line C', 'chinese')] == ''
            assert rows[('Line D', 'chinese')] == ''

            ui_rows = {(r['original_text'], r['tl_language']): r['translated_text']
                       for r in db.get_all_ui_texts()}
            assert ui_rows[('UI Ok', 'chinese')] == '确定'
            assert ui_rows[('UI Ok', 'tchinese')] == '保留繁体UI'
            assert ui_rows[('UI Hant', 'chinese')] == ''

            chars = {c['display_name']: c['cn_name'] for c in db.get_characters()}
            assert chars['Alice'] == '爱丽丝'
        finally:
            db.close()


# ---- 3. 摘要加固：双方项目身份、精确活动层与目标代码 ----

def test_digest_includes_project_identities_layers_and_target_code(tmp_path):
    def _make_pair(name_prefix: str, src_layer: str, tgt_layer: str):
        src = ProjectDatabase(str(tmp_path / f'{name_prefix}_src.db'))
        src.connect()
        _seed_project(src, locale='zh-Hans', layer=src_layer, directory=src_layer,
                      dialogues=[{'original_text': 'Hi', 'translated_text': '嗨',
                                  'is_translated': True, 'tl_language': src_layer}])
        tgt = ProjectDatabase(str(tmp_path / f'{name_prefix}_tgt.db'))
        tgt.connect()
        _seed_project(tgt, locale='zh-Hans', layer=tgt_layer, directory=tgt_layer,
                      dialogues=[{'original_text': 'Hi', 'translated_text': '',
                                  'is_translated': False, 'tl_language': tgt_layer}])
        return src, tgt

    src1, tgt1 = _make_pair('a', 'chinese', 'chinese')
    src2, tgt2 = _make_pair('b', 'schinese', 'chinese')
    try:
        pairs1 = text_import.read_translated_pairs(src1, ['dialogue'])
        pairs2 = text_import.read_translated_pairs(src2, ['dialogue'])

        p_base = text_import.build_cross_project_plan(
            tgt1, pairs1, ['dialogue'],
            source_db=src1, source_project='proj_s', target_project='proj_t')
        p_diff_src_name = text_import.build_cross_project_plan(
            tgt1, pairs1, ['dialogue'],
            source_db=src1, source_project='proj_s2', target_project='proj_t')
        p_diff_tgt_name = text_import.build_cross_project_plan(
            tgt1, pairs1, ['dialogue'],
            source_db=src1, source_project='proj_s', target_project='proj_t2')
        p_diff_src_layer = text_import.build_cross_project_plan(
            tgt2, pairs2, ['dialogue'],
            source_db=src2, source_project='proj_s', target_project='proj_t')

        assert p_base['digest'] != p_diff_src_name['digest']
        assert p_base['digest'] != p_diff_tgt_name['digest']
        assert p_base['digest'] != p_diff_src_layer['digest']

        # 目标层改名也必须令摘要失效
        _set_target(tgt1, locale='zh-Hans', layer='schinese', directory='schinese')
        p_diff_tgt_layer = text_import.build_cross_project_plan(
            tgt1, pairs1, ['dialogue'],
            source_db=src1, source_project='proj_s', target_project='proj_t')
        assert p_base['digest'] != p_diff_tgt_layer['digest']
    finally:
        src1.close()
        tgt1.close()
        src2.close()
        tgt2.close()


# ---- 4. 保护人工译文（含 keep_original 与并发/行级校验） ----

def test_protects_manual_translations_and_keep_original(tmp_path):
    src = ProjectDatabase(str(tmp_path / 'src.db'))
    tgt = ProjectDatabase(str(tmp_path / 'tgt.db'))
    src.connect()
    tgt.connect()
    try:
        _seed_project(
            src, locale='zh-Hans', layer='chinese', directory='chinese',
            dialogues=[
                {'original_text': 'Stay', 'translated_text': '源译文',
                 'is_translated': True, 'tl_language': 'chinese'},
                {'original_text': 'Fresh', 'translated_text': '新译文',
                 'is_translated': True, 'tl_language': 'chinese'},
            ],
            characters=[
                {'variable': 'k', 'display_name': 'Keeper', 'cn_name': '不该覆盖'},
            ],
        )
        _seed_project(
            tgt, locale='zh-Hans', layer='chinese', directory='chinese',
            dialogues=[
                {'original_text': 'Stay', 'translated_text': '人工译文',
                 'is_translated': True, 'tl_language': 'chinese'},
                {'original_text': 'Fresh', 'translated_text': '',
                 'is_translated': False, 'tl_language': 'chinese'},
            ],
            characters=[
                {'variable': 'k', 'display_name': 'Keeper', 'cn_name': ''},
            ],
        )
        # 标记角色为保留原文（人工决定）
        tgt._conn.execute("UPDATE characters SET keep_original=1 WHERE variable='k'")
        tgt._conn.commit()

        pairs = text_import.read_translated_pairs(src, ['dialogue', 'names'])
        plan = text_import.build_cross_project_plan(
            tgt, pairs, ['dialogue', 'names'], source_db=src)

        assert all(r['type'] != 'names' for r in plan['direct'])
        assert [(r['type'], r['original']) for r in plan['direct']] == [('dialogue', 'Fresh')]
        assert [(r['type'], r['original'], r['current']) for r in plan['conflict']] == [
            ('dialogue', 'Stay', '人工译文')
        ]

        # 模拟在预览后、提交前人工写入了 Fresh 译文
        fresh_id = plan['direct'][0]['key']
        tgt.update_dialogue(fresh_id, '抢先人工译文')
        with pytest.raises(ValueError, match='变化'):
            text_import.apply_cross_project_plan(
                tgt,
                [{'type': 'dialogue', 'key': fresh_id, 'translated': '新译文',
                  'expected_current': ''}],
                target_layer=translation_targets.from_db(tgt).layer,
            )
        saved = {r['id']: r['translated_text'] for r in tgt.get_all_dialogues()}
        assert saved[fresh_id] == '抢先人工译文'
    finally:
        src.close()
        tgt.close()


# ---- 5. 跨项目多类写入中途异常可整批回滚 ----

def test_atomic_rollback_across_multiple_categories(tmp_path):
    tgt = ProjectDatabase(str(tmp_path / 'tgt.db'))
    tgt.connect()
    try:
        _seed_project(
            tgt, locale='zh-Hans', layer='chinese', directory='chinese',
            dialogues=[{'original_text': 'D1', 'translated_text': '',
                        'is_translated': False, 'tl_language': 'chinese'}],
            ui_texts=[{'original_text': 'U1', 'translated_text': '',
                       'is_translated': False, 'tl_language': 'chinese'}],
            characters=[{'variable': 'c1', 'display_name': 'Hero', 'cn_name': ''}],
        )
        d_id = tgt.get_all_dialogues()[0]['id']
        u_id = tgt.get_all_ui_texts()[0]['id']
        c_id = tgt.get_characters()[0]['id']

        # 前两类（names、dialogue）合法，最后一类（ui）expected_current 不匹配触发中途异常
        plan = [
            {'type': 'names', 'key': c_id, 'translated': '英雄', 'expected_current': ''},
            {'type': 'dialogue', 'key': d_id, 'translated': '对话译文', 'expected_current': ''},
            {'type': 'ui', 'key': u_id, 'translated': 'UI译文', 'expected_current': '错误期望值'},
        ]
        with pytest.raises(ValueError, match='变化'):
            text_import.apply_cross_project_plan(
                tgt, plan, target_layer='chinese', allow_empty_layer=False)

        # 三类必须全部回滚，无部分提交
        assert tgt.get_characters()[0]['cn_name'] == ''
        assert tgt.get_all_dialogues()[0]['translated_text'] == ''
        assert tgt.get_all_ui_texts()[0]['translated_text'] == ''
    finally:
        tgt.close()


# ---- 6. MCP import_texts_from_project 兼容 ----

def test_mcp_import_texts_from_project_respects_target(tmp_path, monkeypatch):
    from server.mcp_service.app import install_mcp

    app = _make_app_env(tmp_path, monkeypatch)
    mcp = install_mcp(app)
    tools = {tool.name: tool.fn for tool in mcp._tool_manager.list_tools()}

    with TestClient(app) as client:
        state = app.state.app_state
        _create_managed_project(
            state, 'src_hans', locale='zh-Hans', layer='schinese', directory='schinese',
            dialogues=[{'original_text': 'Hi', 'translated_text': '你好',
                        'is_translated': True, 'tl_language': 'schinese'}],
        )
        _create_managed_project(
            state, 'src_hant', locale='zh-Hant', layer='tchinese', directory='tchinese',
            dialogues=[{'original_text': 'Hi', 'translated_text': '你好(繁)',
                        'is_translated': True, 'tl_language': 'tchinese'}],
        )
        _create_managed_project(
            state, 'tgt_hans', locale='zh-Hans', layer='chinese', directory='chinese',
            dialogues=[{'original_text': 'Hi', 'translated_text': '',
                        'is_translated': False, 'tl_language': 'chinese'}],
        )
        from server.mcp_service.bridge import connection

        async def exercise():
            token = connection.set('test-target-import')
            try:
                target = next(p for p in client.get('/api/projects').json() if p['name'] == 'tgt_hans')
                tab = await tools['open_project'](project_id=target['project_id'])
                sid = tab['sid']
                with pytest.raises(Exception, match='目标语言'):
                    await tools['preview_import_texts'](sid, 'src_hant')
                data = await tools['preview_import_texts'](sid, 'src_hans')
                selections = [{'type': r['type'], 'key': r['key']} for r in data['direct']]
                out = await tools['import_texts_from_project'](
                    sid, 'src_hans', data['digest'], selections, confirm=True)
                assert out['counts'] == {'dialogue': 1}
                await tools['close_project'](sid)
            finally:
                connection.reset(token)

        asyncio.run(exercise())
        db = state.project_manager.open_project('tgt_hans')
        try:
            assert db.get_all_dialogues()[0]['translated_text'] == '你好'
        finally:
            db.close()


# ---- 7. 复用 p.target 不二次开库 + 不再暴露 atomic_batch_transaction ----

def test_list_source_projects_uses_project_info_target_without_reopen(tmp_path, monkeypatch):
    from types import SimpleNamespace

    app = _make_app_env(tmp_path, monkeypatch)
    with TestClient(app) as client:
        state = app.state.app_state
        _create_managed_project(state, 'cur_hans', locale='zh-Hans', layer='chinese', directory='chinese')
        opened = client.post('/api/sessions', json={'name': 'cur_hans'})
        project = '/api/sessions/' + opened.raise_for_status().json()['sid']

        fake_projects = [
            SimpleNamespace(name='cur_hans', target={
                'locale': 'zh-Hans', 'name': '简体中文', 'native': '简体中文',
                'layer': 'chinese', 'directory': 'chinese', 'rtl': False,
            }),
            SimpleNamespace(name='peer_hans', target={
                'locale': 'zh-Hans', 'name': '简体中文', 'native': '简体中文',
                'layer': 'schinese', 'directory': 'schinese', 'rtl': False,
            }),
            SimpleNamespace(name='peer_hant', target={
                'locale': 'zh-Hant', 'name': '繁体中文', 'native': '繁體中文',
                'layer': 'tchinese', 'directory': 'tchinese', 'rtl': False,
            }),
            SimpleNamespace(name='broken_proj', target=None),
        ]
        monkeypatch.setattr(state.project_manager, 'list_projects', lambda: fake_projects)

        def _forbid_open(_name):
            raise AssertionError('存在 p.target 字段时不得二次开库')

        monkeypatch.setattr(state.project_manager, 'open_project', _forbid_open)

        res = client.get(project + '/import/from-projects')
        assert res.status_code == 200
        by_name = {p['name']: p for p in res.json()['projects']}
        assert 'cur_hans' not in by_name
        assert by_name['peer_hans']['compatible'] is True
        assert by_name['peer_hans']['target_layer'] == 'schinese'
        assert by_name['peer_hant']['compatible'] is False
        assert by_name['peer_hant']['target_locale'] == 'zh-Hant'
        assert by_name['broken_proj']['compatible'] is False


def test_cross_project_uses_exclusive_transaction_and_rendered_expected_current(tmp_path):
    tgt = ProjectDatabase(str(tmp_path / 'tgt.db'))
    tgt.connect()
    try:
        assert not hasattr(tgt, 'atomic_batch_transaction')
        _seed_project(
            tgt, locale='zh-Hans', layer='chinese', directory='chinese',
            characters=[{'variable': 'a', 'display_name': 'Alice', 'cn_name': '爱丽丝'}],
            dialogues=[{'original_text': 'Alice smiled.', 'translated_text': '爱丽丝笑了。',
                        'is_translated': True, 'tl_language': 'chinese'}],
        )
        # 确保有已渲染值；若存在模板触发器，expected_current 须与 rendered_dialogues 一致
        rendered_row = tgt.get_all_dialogues()[0]
        raw_row = tgt._conn.execute(
            "SELECT translated_text, original_template, translated_template "
            "FROM dialogues WHERE id=?", (rendered_row['id'],)
        ).fetchone()
        assert raw_row is not None
        tgt._conn.execute(
            "INSERT OR REPLACE INTO name_scan_summary (id, version, dirty, summary) "
            "VALUES (1, 'v1', 0, '{}')"
        )
        tgt._conn.commit()

        counts = tgt.apply_cross_project_import_batch(
            [{
                'type': 'dialogue',
                'key': rendered_row['id'],
                'translated': '爱丽丝微笑着。',
                'expected_current': rendered_row['translated_text'],
            }],
            target_layer='chinese',
            allow_empty_layer=False,
        )
        assert counts == {'dialogue': 1}
        assert tgt.get_all_dialogues()[0]['translated_text'] == '爱丽丝微笑着。'
        dirty = tgt._conn.execute(
            "SELECT dirty FROM name_scan_summary WHERE id=1"
        ).fetchone()['dirty']
        assert dirty == 1
    finally:
        tgt.close()
