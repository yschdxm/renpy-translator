"""质量检查仅使用本地项目与模拟模型。"""
import pytest
from live_app import running_project
from translator import AITranslator


async def test_quality_workflow(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        await state.db_call(db.update_character_cn_name, 'Anna1', '安娜（译注：音译）', 'a1')
        await state.db_call(db.update_ui_text, 1, '港口 [added]（变量占位符）')
        await state.db_call(db.update_dialogue, 1, 'a1: 欢迎')
        info = (await client.get(client.project + '/export/info')).raise_for_status().json()
        assert info['markup_issues']['count'] == 1
        assert info['quality']['counts'] == {'name': 1, 'ui': 1, 'dialogue': 1}
        assert info['quality']['total'] == 3

        async def row(kind):
            data = (await client.get(client.project + '/quality/' + kind)).raise_for_status().json()
            return data['rows'][0]

        async def act(r, action, text=''):
            return await client.post(f"{client.project}/quality/{r['kind']}/{r['id']}", json={
                'action': action, 'project': 'sample', 'revision': r['revision'], 'translation': text})

        ui = await row('ui')
        assert ui['issues'] == ['markup', 'note']
        assert (await act(ui, 'ignore')).status_code == 409
        assert (await act(ui, 'save', '港口')).raise_for_status().json()['row'] is None
        assert (await act(ui, 'save', '过期')).status_code == 409
        assert db.get_ui_text(1)['translated_text'] == '港口'
        name = await row('name')
        assert (await act(name, 'save', '安娜')).raise_for_status().json()['row'] is None
        assert db.get_character_by_name('Anna1')['cn_name'] == '安娜'
        dlg = await row('dialogue')
        assert (await act(dlg, 'ignore')).raise_for_status().json()['row']['ignored']
        assert (await client.get(client.project + '/export/info')).json()['quality']['total'] == 0
        assert (await act(await row('dialogue'), 'restore')).raise_for_status().json()['row']['ignored'] is False
        await act(await row('dialogue'), 'ignore')
        await state.db_call(db.update_dialogue, 1, 'a1: 人工修订')
        assert not (await row('dialogue'))['ignored']
        assert (await act(dlg, 'save', '旧草稿')).status_code == 409
        assert db.get_dialogue(1)['translated_text'] == 'a1: 人工修订'
        assert not state.app_db.list_jobs()


@pytest.mark.parametrize('kind, source, target, expected', [
    ('name', '[hero] (Text)', '[hero]（短信）', []),
    ('name', '[hero] (Text)', '[hero]', ['missing']),
    ('name', '[hero]', '[hero]', []),
    ('name', 'Anne', 'Anne', ['same']),
    ('dialogue', 'Go!', '走吧（译者注：命令）', ['note']),
    ('dialogue', 'Go!', '走吧\n走吧', ['newline']),
    ('ui', 'Score: %d', '分数', ['format']),
    ('ui', '100% complete', '100% 完成', []),
    ('ui', 'Save [slot!t]', '保存 [slot]', []),
    ('ui', 'Play', '开始游戏' * 5, ['repeat']),
    ('dialogue', 'Someone is coming. We must leave now!', '走', ['short']),
    ('ui', 'Save', '', ['empty']),
    ('ui', '...', '...', []),
    ('dialogue', '[player]', '[player]', []),
])
def test_rules(kind, source, target, expected):
    from services.translation_quality import check
    assert check(kind, source, target) == expected


async def test_suggest_is_scoped_and_non_writing(tmp_path, monkeypatch):
    from test_names_batch import configure
    calls = []

    def ui(self, text, **kwargs):
        calls.append(text)
        return '仅供核对', [{'en_term': 'NewTerm', 'cn_term': '新增'}]

    monkeypatch.setattr(AITranslator, 'translate_ui', ui)
    async with running_project(tmp_path) as (client, state):
        await configure(client)
        db = state.db
        db.update_ui_text(1, 'Harbor 1')
        before = db.get_glossary()
        data = (await client.get(client.project + '/quality/ui')).json()
        row = data['rows'][0]
        body = dict(project='sample', revision=row['revision'], action='suggest',
                    model_revision=data['model_revision'])
        url = client.project + '/quality/ui/1'
        for patch in [dict(project='other'), dict(revision='0' * 64), dict(model_revision='')]:
            assert (await client.post(url, json=body | patch)).status_code == 409
        assert (await client.post(url, json=body | {'ids': []})).status_code == 422
        assert not calls
        assert (await client.post(url, json=body)).raise_for_status().json() == {'draft': '仅供核对'}
        assert calls == ['Harbor 1']
        assert db.get_ui_text(1)['translated_text'] == 'Harbor 1'
        assert db.get_glossary() == before

        def slow(self, text, **kwargs):
            db.update_ui_text(1, '人工译文')
            return '迟到的回答', []

        monkeypatch.setattr(AITranslator, 'translate_ui', slow)
        assert (await client.post(url, json=body)).status_code == 409
        assert db.get_ui_text(1)['translated_text'] == '人工译文'
        assert 'post' in client._transport.app.openapi()['paths']['/api/sessions/{sid}/quality/{kind}/{item_id}']


def test_scope_ignore_and_rollback(tmp_path, monkeypatch):
    from database import ProjectDatabase
    from services.translation_quality import scan
    db = ProjectDatabase(tmp_path / 'quality.db')
    db.connect()
    try:
        db.insert_ui_texts([dict(file_path='menu.rpy', label='', line_number=i,
                                 original_text='Play', tl_language=layer)
                            for i, layer in enumerate(['chinese', 'Chinese', ''])])
        db.update_ui_texts_batch([(1, 'Play'), (2, 'Play'), (3, 'Play')])
        assert scan(db)['quality']['total'] == 1
        item, = scan(db, 'ui')['rows']
        assert item['id'] == 1
        with monkeypatch.context() as patch:
            def fail(*args):
                raise RuntimeError('simulated write failure')
            patch.setattr(db, '_set_meta_conn', fail)
            with pytest.raises(RuntimeError):
                db.revise_quality('ui', 1, item['revision'], 'save', '开始')
        assert db.get_ui_text(1)['translated_text'] == 'Play'
        db.revise_quality('ui', 1, item['revision'], 'ignore')
        db.close()
        db.connect()
        assert scan(db)['quality']['total'] == 0
        assert scan(db, 'ui')['rows'][0]['ignored']
        db.update_ui_text(1, '$action')
        assert scan(db, 'ui')['rows'][0]['issues'] == ['code']
        assert scan(db)['quality']['total'] == 1
    finally:
        db.close()


@pytest.mark.parametrize('kind, src, dst, code', [
    ('name', '[d["k"]] (Text)', '[d["k"]]', 'missing'),
    ('name', 'Ari (Text)', '艾莉', 'missing'),
    ('name', '[x]', '[x]（此为变量，故保留不译）', 'note'),
    ('name', '[x]', '[x]（変数のため翻訳しない）', 'note'),
    ('ui', 'Buy [item]', '[item]', 'short'),
    ('ui', 'Buy [item]', '购买 @@RTN1@@', 'markup'),
    ('ui', 'Buy', '购买 @@RTN1@@', 'markup'),
    ('ui', 'File {}', '文件 {} {}', 'markup'),
    ('ui', 'Go (tooltip)Buy [x]', '走[x] (tooltip)购买', 'markup'),
    ('ui', 'Go (tooltip)Buy', '走', 'markup'),
    ('ui', 'Time %H:%M', '时间', 'format'),
    ('ui', 'Save %s / %d', '保存 %d / %s', 'format'),
    ('dialogue', 'Go', '译文：走', 'note'),
    ('dialogue', 'Hi [x] [x]', '嗨 [x]', 'format'),
    ('dialogue', '{b}Hi{/b}', '{/b}嗨{b}', 'markup'),
    ('dialogue', 'Go', '走' * 8, 'repeat'),
])
def test_review_examples(kind, src, dst, code):
    from services.translation_quality import check
    assert code in check(kind, src, dst)


def test_no_false_notes_and_no_damaged_names():
    from services.translation_quality import check
    from translator import clean_name_result
    assert clean_name_result(' "O\'Neil" ') == "O'Neil"
    assert clean_name_result('[d["k"]]（短信）') == '[d["k"]]（短信）'
    assert check('ui', 'Keep Original', '保留原文') == []
    assert check('dialogue', 'Do not translate.', '不要翻译。') == []
    assert check('ui', '100%ready', '100%就绪') == []
    assert check('ui', 'Clock %H:%M', '时间 %H:%M') == []
    assert check('ui', 'Hello [x!t]', 'Hello [x]') == ['same']


def test_derived_export_rechecks_final_text(tmp_path):
    from services.game_export import GameExporter, escape_translation
    ex = object.__new__(GameExporter)
    ex._blocked = []
    ex._cancel_event = None
    assert ex._add_tooltip_title_entries(tmp_path, {
        'Go (tooltip)Buy [x]': '走 (tooltip)购买 [wrong]',
        'Buy (tooltip)Play [x]': '购买 [x] (tooltip)开始',
    }) == 0
    f = tmp_path / 'screen.rpy'
    f.write_text('translate chinese strings:\n    old "Buy [item] (disabled)"\n    new ""\n'
                 '    old "Go"\n    new ""\n', encoding='utf8')
    ex._fill_strings(tmp_path, {'Buy [item] (disabled)': '购买（[item]）', 'Go': '   '})
    out = f.read_text(encoding='utf8')
    assert 'new "购买（[item!t]） (disabled)"' in out
    assert 'new "   "' not in out
    assert escape_translation('Slot %02d', 'string') == 'Slot %02d'


async def test_name_ignore_list_and_stale_project_and_binding(tmp_path, monkeypatch):
    from test_names_batch import configure
    from llm_client import get_request_context

    async with running_project(tmp_path) as (client, state):
        await configure(client)
        db = state.db
        db.update_character_cn_name('Anna1', '安娜（译注：音译）', 'a1')
        name, = (await client.get(client.project + '/quality/name')).json()['rows']
        body = dict(project='sample', revision=name['revision'], action='ignore')
        url = client.project + '/quality/name/1'
        (await client.post(url, json=body)).raise_for_status()
        assert not (await client.get(client.project + '/names')).json()['rows'][0]['name_note']
        (await client.post(url, json=body | dict(action='restore'))).raise_for_status()
        assert (await client.get(client.project + '/names')).json()['rows'][0]['name_note']
        original_id = db.get_meta('translation_project_id')
        db.set_meta('translation_project_id', 'replacement')
        assert (await client.post(url, json=body)).status_code == 409

        db.update_dialogue(1, 'Welcome 1')
        data = (await client.get(client.project + '/quality/dialogue')).json()
        row, = data['rows']
        url = client.project + '/quality/dialogue/1'
        body = dict(project='sample', revision=row['revision'], action='suggest',
                    model_revision=data['model_revision'])
        calls = []

        def model(self, **kw):
            assert not kw['context_after'] and not kw['context_before']
            get_request_context()['quality_guard']()
            calls.append(kw['text'])
            return '欢迎', []

        monkeypatch.setattr(AITranslator, 'translate_text', model)
        stale = await client.post(url, json=body)
        assert stale.status_code == 409 and 'SCOPE_CHANGED' in stale.text
        assert calls == []
        db.set_meta('translation_project_id', original_id)
        data = (await client.get(client.project + '/quality/dialogue')).raise_for_status().json()
        body.update(revision=data['rows'][0]['revision'], model_revision=data['model_revision'])
        assert (await client.post(url, json=body)).raise_for_status().json() == {'draft': '欢迎'}
        db.update_character_cn_name('Anna1', '安娜', 'a1')
        assert (await client.post(url, json=body | dict(action='save', translation='欢迎'))).status_code == 409
        assert db.get_dialogue(1)['translated_text'] == 'Welcome 1'
        assert calls == ['Welcome 1']


def test_preview_does_not_retry_on_markup_errors(monkeypatch):
    from llm_client import bind_request_context
    from translator import TranslationConfig
    model = AITranslator(TranslationConfig(api_key='offline', api_base='http://127.0.0.1:1/v1'))
    calls = []

    def answer(**kwargs):
        calls.append(kwargs['task_type'])
        return '你好'

    monkeypatch.setattr(model, '_call_api', answer)
    with bind_request_context(extra={'quality_preview': True}):
        model.translate_text('Hello [player]')
        model.translate_ui('Hello [player]')
    assert calls == ['dialogue', 'ui']


def test_group_protection_and_keep_original(tmp_path):
    from database import ProjectDatabase
    from services.name_policy import preview_policy_changes, apply_policy_changes
    from services.translation_quality import scan
    db = ProjectDatabase(tmp_path / 'groups.db')
    db.connect()
    try:
        db.insert_characters([dict(variable=v, display_name='Alice', cn_name='Alice') for v in ('a', 'b')])
        changes = [{'op': 'set_identity_group', 'member_ids': [1, 2], 'primary_id': 1}]
        preview = preview_policy_changes(db, changes)
        apply_policy_changes(db, changes, preview['digest'])
        first, second = scan(db, 'name')['rows']
        assert first['grouped'] and second['grouped']
        with pytest.raises(ValueError, match='同名组'):
            db.revise_quality('name', 1, first['revision'], 'save', '艾丽丝')
        assert {c['cn_name'] for c in db.get_characters()} == {'Alice'}
        db.keep_original_names(True, False, [1, 2])
        assert not scan(db, 'name')['rows']
    finally:
        db.close()


def test_unidentified_databases_never_share_write_revisions(tmp_path):
    from database import ProjectDatabase
    from services.translation_quality import scan
    first, second = [ProjectDatabase(tmp_path / f'{i}.db') for i in range(2)]
    try:
        for db in (first, second):
            db.connect()
            db.insert_ui_texts([dict(file_path='a', line_number=1, label='', original_text='Go')])
            db.update_ui_text(1, 'Go')
            assert not db.get_meta('translation_project_id')
        row, = scan(first, 'ui')['rows']
        with pytest.raises(ValueError):
            second.revise_quality('ui', 1, row['revision'], 'save', '走')
        assert second.get_ui_text(1)['translated_text'] == 'Go'
    finally:
        first.close()
        second.close()


def test_safe_ui_percentage_and_duplicated_tags():
    from services.game_export import escape_translation
    from services.translation_quality import safety_problems
    assert escape_translation('10%+5HP', 'string') == '10%%+5HP'
    assert escape_translation('10%+5HP', 'string') % {} == '10%+5HP'
    assert safety_problems('{b}A{/b}{b}B{/b}', '{b}甲{b}乙{/b}')
    assert not safety_problems('{b}A{/b}{b}B{/b}', '{b}甲乙{/b}')


@pytest.mark.parametrize('fmt', ['%dHP', '%sButton', '%.1fkg', '%02dHP', '%+5dHP', '%*.*fkg'])
def test_adjacent_format_survives_export(fmt):
    from services.game_export import escape_translation
    from services.translation_quality import check, safety_problems
    args = (4, 1, 3) if '*' in fmt else 3
    assert escape_translation(fmt, 'string') % args == fmt % args
    assert 'format' in check('ui', fmt, '生命值')
    assert safety_problems(fmt, '生命值')


def test_format_gate_and_interpolation_multiplicity(tmp_path):
    from services.game_export import GameExporter, escape_translation
    from services.translation_quality import check, safety_problems
    assert check('dialogue', '[x] [x] [y]', '[x] [y] [y]') == ['format']
    assert not check('ui', '[[ [x[0]!t] [x[0]]', '[x[0]] [x[0]!t]')
    for old, new in [('Score %d', '得分'), ('%s %d', '%d %s'), ('%(foo)s', '%(bar)s'),
                     ('%d', '%d%d'), ('%s', '%r'), ('Go', '走 %02d')]:
        assert safety_problems(old, new)
    for old, new in [('100%ready', '100%就绪'), ('%H:%M %d/%m', '%m/%d %H:%M'),
                     ('%Y %m %d', '%d %m %Y'), ('%(a)d %(b)s', '%(b)s %(a)d'),
                     ('10%+5HP', '10%+5生命'), ('%%d', '%%'), ('%H:%M', '时间')]:
        assert not safety_problems(old, new)
    assert escape_translation('100%ready', 'string') % {} == '100%ready'
    assert escape_translation('%% %dHP', 'string') % 5 == '% 5HP'
    ex = object.__new__(GameExporter)
    ex._blocked, ex._cancel_event = [], None
    f = tmp_path / 'screen.rpy'
    f.write_text('translate chinese strings:\n    old "Score %d"\n    new ""\n'
                 '    old "HP %dHP"\n    new ""\n', encoding='utf8')
    ex._fill_strings(tmp_path, {'Score %d': '分数', 'HP %dHP': '生命 %dHP'})
    out = f.read_text(encoding='utf8')
    assert ex._blocked[0][0] == 'Score %d'
    assert 'new "分数"' not in out and 'new "生命 %dHP"' in out


async def test_format_is_blocking_and_scan_is_off_lock(tmp_path, monkeypatch):
    from services import translation_quality as quality
    async with running_project(tmp_path) as (client, state):
        db = state.db
        db.update_ui_text(1, '港口 %d')
        locks = []
        original = quality.check

        def observe(*args, **kwargs):
            locks.append(state.db_lock.locked())
            return original(*args, **kwargs)
        monkeypatch.setattr(quality, 'check', observe)
        info = (await client.get(client.project + '/export/info')).raise_for_status().json()
        row, = (await client.get(client.project + '/quality/ui')).raise_for_status().json()['rows']
        assert locks == [False, False]
        assert info['markup_issues']['count'] == 1
        assert row['error'] and row['issues'] == ['format']
        body = dict(project='sample', revision=row['revision'], action='ignore')
        assert (await client.post(client.project + '/quality/ui/1', json=body)).status_code == 409
        db.update_ui_text(1, '人工修订')
        assert (await client.post(client.project + '/quality/ui/1', json=body | dict(action='save', translation='旧稿'))).status_code == 409
        assert db.get_ui_text(1)['translated_text'] == '人工修订'


async def test_export_snapshot_matches_legacy_checks(tmp_path):
    from services.game_export import list_override_conflicts
    async with running_project(tmp_path) as (client, state):
        db = state.db
        db.update_ui_text(1, '港口 (tooltip)帮助')
        db.update_ui_text(2, '港口二')
        db.add_glossary_term('Harbor 2', '港湾二')
        info = (await client.get(client.project + '/export/info')).raise_for_status().json()
        assert info['override_conflicts']['count'] == 1
        assert info['override_conflicts']['samples'] == list_override_conflicts(db)
        legacy, = (await client.get(client.project + '/export/markup-issues')).json()['rows']
        data = (await client.get(client.project + '/quality/ui')).json()
        row, = data['rows']
        assert data['checked'] == 2
        assert row['markers'] == [[], ['(tooltip)']]
        assert row['id'] == legacy['id'] == 1 and row['reasons'] == legacy['reasons']
        db.update_ui_text(1, '港口 [wrong]')
        edited, = (await client.get(client.project + '/quality/ui')).json()['rows']
        assert row['origin'] == edited['origin'] and row['revision'] != edited['revision']
        db.set_meta('translation_project_id', 'replacement')
        fresh, = (await client.get(client.project + '/quality/ui')).json()['rows']
        assert fresh['origin'] != edited['origin']


async def test_reviewed_binding_blocks_old_snapshot_and_invalid_input_is_editable(tmp_path):
    async with running_project(tmp_path) as (client, state):
        db = state.db
        db.update_dialogue(1, 'Welcome 1')
        row, = (await client.get(client.project + '/quality/dialogue')).json()['rows']
        body = dict(project='sample', revision=row['revision'], action='save', translation='旧稿')
        url = client.project + '/quality/dialogue/1'
        with db.exclusive_transaction() as conn:
            conn.execute('UPDATE dialogues SET name_reviewed=1 WHERE id=1')
        assert (await client.post(url, json=body)).status_code == 409
        assert db.get_dialogue(1)['translated_text'] == 'Welcome 1'
        fresh, = (await client.get(client.project + '/quality/dialogue')).json()['rows']
        body['revision'] = fresh['revision']
        invalid = await client.post(url, json=body | dict(translation='@@RTN1@@'))
        assert invalid.status_code == 422 and invalid.json()['error']['code'] == 'QUALITY_INVALID'
        assert (await client.post(url, json=body | dict(translation='欢迎'))).status_code == 200


async def test_conflict_revision_guards_both_sides_and_draft(tmp_path, monkeypatch):
    from test_names_batch import configure
    calls = []

    def translate(self, text, **kwargs):
        calls.append(text)
        return '仅供核对', []

    monkeypatch.setattr(AITranslator, 'translate_ui', translate)
    async with running_project(tmp_path) as (client, state):
        db = state.db
        await configure(client)
        db.update_ui_text(1, '港口')
        db.add_glossary_term('Harbor 1', '码头', 'ui', 'ai')
        conflicts = client.project + '/export/override-conflicts'
        url = client.project + '/quality/ui/1'

        async def snapshot():
            data = (await client.get(conflicts)).raise_for_status().json()
            row, = data['rows']
            return dict(project=data['project'], revision=row['revision'], reference=row['kind'],
                        model_revision=data['model_revision'], variable=row['variable'],
                        action='save', translation='新译文')

        body = await snapshot()
        draft = await client.post(url, json=body | dict(action='suggest', translation=''))
        assert draft.raise_for_status().json() == {'draft': '仅供核对'}
        assert db.get_ui_text(1)['translated_text'] == '港口'
        db.update_ui_text(1, '人工')
        for action in ('save', 'suggest', 'save_reference'):
            assert (await client.post(url, json=body | dict(action=action))).status_code == 409
        assert calls == ['Harbor 1'] and db.get_ui_text(1)['translated_text'] == '人工'
        body = await snapshot()
        db.add_glossary_term('Harbor 1', '海港', 'ui', 'ai')
        assert (await client.post(url, json=body)).status_code == 409
        fresh = await snapshot()
        assert (await client.post(url, json=fresh | dict(action='save_reference'))).status_code == 200
        term = db.get_glossary_term('Harbor 1')
        assert (term['cn_term'], term['source'], term['term_type']) == ('新译文', 'ai', 'ui')
        assert (await client.post(url, json=await snapshot())).status_code == 200
        assert db.get_ui_text(1)['translated_text'] == '新译文'
        assert not (await client.get(conflicts)).json()['rows']
        db.update_character_cn_name('Anna1', '安娜', 'a1')
        db.insert_ui_texts([dict(original_text='Anna1', translated_text='安娜一', is_translated=True)])
        body = await snapshot()
        assert body['reference'] == 'name'
        cid = db.get_character_by_name('Anna1')['id']
        with state.jobs.claim_one('sample', 'names', cid):
            busy = await client.post(client.project + '/quality/ui/66', json=body | dict(action='save_reference'))
            assert busy.status_code == 409 and busy.json()['error']['code'] == 'JOB_ACTIVE'
            assert db.get_character_by_name('Anna1')['cn_name'] == '安娜'
        res = await client.post(client.project + '/quality/ui/66', json=body | dict(action='save_reference'))
        assert res.status_code == 200
        assert db.get_character_by_name('Anna1')['cn_name'] == '新译文'
