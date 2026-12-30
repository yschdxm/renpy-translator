"""真实建项确认与译本选择。仅使用合成游戏、临时数据库和本地 SDK 替身。"""
import pytest

from services.translation_targets import from_db
from test_project_flows_api import (
    _answer_job, _install_fake_sdk, _make_game_dir, _setup_sdk_getter, _wait_job, api_env,
)


def table(lang, old, new):
    return f'translate {lang} strings:\n    old "{old}"\n    new "{new}"\n'


def create(env, monkeypatch, files, locale='fr', layer='french'):
    client, state, root = env
    game = _make_game_dir(root / 'input', tl_files=files)
    _install_fake_sdk(monkeypatch, root / 'sdk', f'translate {layer} s_1:\n    # "Hello"\n    ""\n')
    _setup_sdk_getter(state, root / 'sdk', monkeypatch)
    jid = client.post('/api/projects/create', json={
        'name': 'probe', 'game_dir': str(game), 'backup': False, 'target_locale': locale,
    }).raise_for_status().json()['job_id']
    job = _wait_job(client, state, jid, allow_waiting=True)
    assert job['status'] == 'waiting_input', job
    payload = client.get('/api/jobs/' + jid).json()['question']['payload']

    def finish(answer, expected='succeeded'):
        _answer_job(client, state, jid, answer)
        job = _wait_job(client, state, jid)
        assert job['status'] == expected, job
        for name, body in files.items():
            assert (game / 'game/tl' / name).read_text(encoding='utf8') == body
        if expected == 'cancelled':
            assert not state.project_manager.project_exists('probe')
            return
        db = state.project_manager.open_project('probe')
        try:
            rows = [tuple(r) for r in db._conn.execute('SELECT original_text,translated_text FROM ui_texts')]
            assert len(rows) == len(dict(rows))
            return from_db(db), dict(rows)
        finally:
            db.close()
    return payload, finish


@pytest.mark.parametrize(('locale', 'lang'), [('fr', 'fr'), ('ja', 'jpn'), ('ko', 'koreana'), ('zh-Hans', 'zh_CN')])
def test_keep_native_alias_and_package_target(api_env, monkeypatch, locale, lang):
    payload, answer = create(api_env, monkeypatch, {lang + '/a.rpy': table(lang, 'A', 'B')}, locale, lang)
    assert 'candidates' not in payload and payload['translation_choice'] == 'create'
    target, rows = answer({'action': 'keep'})
    assert target.layer == target.directory == lang
    assert target.locale == locale and rows == {'A': 'B'}


@pytest.mark.parametrize('choice', ['all', 'one', 'delete', 'invalid', 'empty', 'cancel'])
def test_multiple_folders_selection(api_env, monkeypatch, choice):
    files = {
        'french/a.rpy': table('french', 'A', 'Premier') + table('french', 'B', ''),
        'fr/a.rpy': table('fr', 'A', 'Second') + table('fr', 'B', 'Suite'),
        'fra/a.rpy': table('fra', 'C', 'Fin'),
        'german/f.rpy': table('german', 'B', 'Andere'),
    }
    payload, answer = create(api_env, monkeypatch, files, layer='fr' if choice == 'one' else 'french')
    items = {r['layer']: r for r in payload['candidates']}
    assert set(items) == {'fr', 'fra', 'french'} and payload['can_delete']
    assert all(x['selected'] for x in items.values())
    assert items['french']['total'] == 2 and items['french']['translated'] == 1
    assert 'Premier' in str(items['french']['preview'])
    selected = [v['id'] for v in items.values()]
    if choice in ('cancel', 'invalid', 'empty'):
        return answer({'action': 'cancel' if choice == 'cancel' else 'keep',
                       'selected': ['../german'] if choice == 'invalid' else []}, 'cancelled')
    if choice == 'one':
        selected = [items['fr']['id']]
    _, rows = answer({'action': 'delete' if choice == 'delete' else 'keep', 'selected': selected})
    assert rows == {'one': {'A': 'Second', 'B': 'Suite'}, 'all': {'A': 'Premier', 'B': 'Suite', 'C': 'Fin'},
                    'delete': {}}[choice]
    work = api_env[1].project_manager.project_dir('probe') / 'game/game/tl'
    assert (work / 'german/f.rpy').read_text(encoding='utf8') == files['german/f.rpy']


@pytest.mark.parametrize('action', ['keep', 'skip', 'delete', 'forged'])
def test_unknown_and_regional_opt_in_only(api_env, monkeypatch, action):
    payload, answer = create(api_env, monkeypatch, {
        'custom/lang.rpy': table('fan', 'A', 'Custom') + table('german', 'A', 'Other'),
        'fr_CA/file.rpy': table('fr_CA', 'B', 'Variant'),
    })
    items = {r['layer']: r for r in payload['candidates']}
    assert not payload['can_delete']
    assert items['fr_CA']['kind'] == 'variant' and items['fan']['kind'] == 'unknown'
    assert not any(x['selected'] for x in items.values())
    if action in ('forged', 'delete'):
        return answer({'action': 'delete'} if action == 'delete' else {
            'action': 'keep', 'selected': [items['fan']['id'], 'german']}, 'cancelled')
    _, rows = answer({'action': 'skip'} if action == 'skip' else
                     {'action': 'keep', 'selected': [items['fan']['id']]})
    assert rows == ({} if action == 'skip' else {'A': 'Custom'})


def test_anchors_from_separate_sdk_pass(api_env, monkeypatch):
    from pathlib import Path
    payload, answer = create(api_env, monkeypatch, {
        'french/a.rpy': 'translate french intro_2:\n    e "Bonjour"\n',
    })
    calls = []

    def generate(self, game_dir, language, cancel_event=None):
        calls.append(language)
        if language != 'french':
            path = Path(game_dir) / 'game/tl' / language
            path.mkdir(exist_ok=True)
            (path / 'script.rpy').write_text(
                f'# game/script.rpy:2\ntranslate {language} intro_2:\n    # e "Hello"\n    e ""\n', encoding='utf8')
        return {'success': True}
    monkeypatch.setattr('sdk_manager.SDKManager.generate_translations', generate)
    answer({'action': 'keep'})
    db = api_env[1].project_manager.open_project('probe')
    try:
        assert [(r['original_text'], r['translated_text']) for r in db.get_all_dialogues()] == [('Hello', 'Bonjour')]
    finally:
        db.close()
    assert len(calls) == 2 and calls[0] == 'french'
    assert not (api_env[1].project_manager.project_dir('probe') / 'game/game/tl' / calls[1]).exists()


@pytest.mark.parametrize(('lang', 'name'), [('tr', 'turkish'), ('te', 'telugu'), ('a', 'english')])
def test_replace_only_language_token(tmp_path, lang, name):
    from tl_parser import translation_alias_edits
    path = tmp_path / 'existing.rpy'
    content = table(lang, 'Test', 'Title')
    path.write_text(content, encoding='utf8', newline='\n')
    assert dict(translation_alias_edits(tmp_path, name, lang, mixed=False))[path] == table(name, 'Test', 'Title').encode()


def test_partial_multi_delete_is_rejected(api_env, monkeypatch):
    payload, answer = create(api_env, monkeypatch, {
        'french/a.rpy': table('french', 'A', 'One'), 'fr/b.rpy': table('fr', 'B', 'Two'),
    })
    assert payload['can_delete']
    answer({'action': 'delete', 'selected': [payload['candidates'][0]['id']]}, 'cancelled')


def test_manual_mapping_reused_only_in_its_own_project(api_env, monkeypatch):
    payload, answer = create(api_env, monkeypatch, {'custom/lang.rpy': table('fan', 'A', 'Translated')})
    assert not payload['candidates'][0]['selected']
    _, rows = answer({'action': 'keep', 'selected': [payload['candidates'][0]['id']]})
    assert rows == {'A': 'Translated'}
    client, state, root = api_env
    for expected in [True, False]:
        jid = client.post('/api/projects/probe/update', json={
            'game_dir': str(root / 'input'), 'backup': False,
        }).raise_for_status().json()['job_id']
        assert _wait_job(client, state, jid, allow_waiting=True)['status'] == 'waiting_input'
        item = client.get('/api/jobs/' + jid).json()['question']['payload']['candidates'][0]
        assert item['selected'] is expected and item['remembered'] is expected
        _answer_job(client, state, jid, {'action': 'skip'})
        assert _wait_job(client, state, jid)['status'] == 'succeeded'


def test_explicit_selection_does_not_reimport_unselected_same_script_name(api_env, monkeypatch):
    payload, answer = create(api_env, monkeypatch, {
        'french/a.rpy': table('fr', 'A', 'Other'),
        'custom/b.rpy': table('fr', 'B', 'Selected'),
    })
    item = next(v for v in payload['candidates'] if v['folder'] == 'custom')
    _, rows = answer({'action': 'keep', 'selected': [item['id']]})
    assert rows == {'B': 'Selected'}
