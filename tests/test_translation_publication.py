"""合成游戏走建项和更新发布，核对逻辑源码位置、物理译本位置和人工选择。"""
from contextlib import closing
from pathlib import Path

import pytest

from services.translation_import import _apply, discover
from services.translation_targets import resolve
from test_project_flows_api import (
    _install_fake_sdk, _make_game_dir, _setup_sdk_getter, _wait_job, api_env,
)
from tl_parser import parse_translation_files


def test_create_then_update_keeps_file_language_and_live_source_paths(api_env, monkeypatch):
    client, state, root = api_env
    _install_fake_sdk(monkeypatch, root / 'sdk', '''# game/script.rpy:2
translate chinese intro:
    # "Hello"
    "Hello"

translate chinese strings:
    # game/options.rpy:1
    old "Start"
    new ""
''')
    _setup_sdk_getter(state, root / 'sdk', monkeypatch)
    project = state.project_manager.project_dir('demo')
    sources = project / 'game/game'
    expected = {sources / 'script.rpy': 'es', sources / 'options.rpy': 'fr'}
    for version, endpoint in enumerate(('create', 'demo/update', 'demo/update'), 1):
        game = _make_game_dir(root / f'v{version}')
        (game / 'game/options.rpy').write_text('define config.name = _("Start")\n', encoding='utf8')
        req = dict(game_dir=str(game), backup=False)
        if version == 1:
            req['name'] = 'demo'
        jid = client.post('/api/projects/' + endpoint, json=req).raise_for_status().json()['job_id']
        job = _wait_job(client, state, jid)
        assert job['status'] == 'succeeded', job
        with closing(state.project_manager.open_project('demo')) as db:
            assert db.get_meta('workspace_generation') == str(version)
            rows = db.get_all_dialogues() + db.get_all_ui_texts()
            assert {Path(r['file_path']) for r in rows} == set(expected)
            assert {Path(r[0]) for r in db._conn.execute('SELECT source_file FROM tl_units')} == set(expected)
            if version == 1:
                for path, lang in expected.items():
                    db.set_source_language_profile('file', str(path), mode='locked', override_lang=lang)
                db.update_dialogue(rows[0]['id'], '人工保留')
            else:
                assert rows[0]['translated_text'] == '人工保留'
            config = db.build_language_config()
            for row in rows:
                key = row['file_path']
                assert Path(key).is_file()
                assert config.resolve(row['original_text'], file_path=key) == (expected[Path(key)], 'file_override')
            if version == 2:
                # 兼容修复前已经针对暂存路径和重复 game 前缀保存过的人工文件覆盖。
                stale = project.parent / '.updating@/abc123def456/new/demo/game/game'
                for path, lang in expected.items():
                    assert db.delete_source_language_profile('file', str(path))
                    old = stale / ('game' if lang == 'fr' else '') / path.name
                    db.set_source_language_profile('file', str(old), mode='locked', override_lang=lang)


@pytest.mark.parametrize('manual', [False, True])
def test_grouped_comments_share_candidate_and_merge_rules(tmp_path, manual):
    folder = tmp_path / 'game/tl/chinese'
    folder.mkdir(parents=True)
    for lang, first, second in [('chinese', '人工' if manual else 'One', 'Two'),
                                ('schinese', '甲', '乙')]:
        (folder / f'{lang}.rpy').write_text(f'''translate {lang} same:
    # a "One"
    # b "Two"
    a "{first}"
    b "{second}"
''', encoding='utf8')
    target = resolve('zh-Hans')
    inv = discover(tmp_path, target)
    primary, alias = inv.rows
    assert (primary.total, primary.translated, primary.preview) == (2, int(manual), ['人工'] if manual else [])
    assert (alias.total, alias.translated, alias.preview) == (2, 2, ['甲', '乙'])
    _apply(tmp_path, target, inv, inv.rows, False)
    result = parse_translation_files(folder, str(tmp_path), target_language=target.layer)
    assert [r['translated_text'] for r in result['dialogues']] == (['人工', ''] if manual else ['甲', '乙'])
    assert len(result['tl_units']) == 4


def test_transfer_keeps_location_and_physical_key_separate(tmp_path):
    dest = tmp_path / 'game/tl/chinese'
    dest.mkdir(parents=True)
    (dest / 'entry.rpy').write_text('translate chinese kept:\n    # "A"\n    "甲"\n', encoding='utf8')
    other = tmp_path / 'game/tl/schinese/sub/extra.rpy'
    other.parent.mkdir(parents=True)
    keep = '# game/other.rpy:78\r\ntranslate french other:\r\n    # "Other"\r\n    "Autre"\r\n'
    other.write_bytes(('\ufeff# game/sub/extra.rpy:65\r\n\r\ntranslate schinese moved:\r\n'
                       '    # "B"\r\n    "乙"\r\n' + keep).encode())
    target = resolve('zh-Hans')
    inv = discover(tmp_path, target)
    _apply(tmp_path, target, inv, inv.rows, False)
    parsed = parse_translation_files(dest, str(tmp_path), target_language=target.layer)
    row, = [r for r in parsed['dialogues'] if r['tl_identifier'] == 'moved']
    assert (row['line_number'], Path(row['file_path'])) == (65, tmp_path / 'game/sub/extra.rpy')
    assert row['tl_file'] == 'rt_import_1/sub/extra.rpy'
    assert row['tl_file'] in row['tl_unit_key']
    assert b'# game/sub/extra.rpy:65\r\n' in (dest / row['tl_file']).read_bytes()
    assert other.read_bytes() == ('\ufeff' + keep).encode()


def test_old_file_profile_moves_are_transactional_and_unambiguous(sample_project, monkeypatch):
    db = sample_project
    source = '/projects/demo/game/game/'
    old = '/projects/.updating@/0123456789ab/new/demo/game/game/'
    keys = {old + 'a.rpy': 'es', old + 'b.rpy': 'de', source + 'b.rpy': 'it',
            source + 'game/c.rpy': 'ja', old + 'd.rpy': 'fr',
            old.replace('0123456789ab', '0123456789ac') + 'd.rpy': 'tr'}
    for key, lang in keys.items():
        db.set_source_language_profile('file', key, mode='locked', override_lang=lang)
    merged = dict(dialogues=[dict(file_path=source + f'{name}.rpy', original_text=name)
                             for name in 'abcd'], ui_texts=[], review=[], obsolete=[])

    def fail(*_):
        raise RuntimeError('模拟写入中断')

    def overrides():
        return db.build_language_config().file_overrides

    with monkeypatch.context() as patch:
        patch.setattr(db, '_replace_ui_texts_conn', fail)
        with pytest.raises(RuntimeError, match='模拟写入中断'):
            db.replace_updated_content(merged, None, 'chinese')
    assert overrides() == keys
    db.replace_updated_content(merged, None, 'chinese')
    keys[source + 'a.rpy'] = keys.pop(old + 'a.rpy')
    # 已有正式键、多解、真实 game 子目录下的对白不应被误迁移。
    assert overrides() == keys


def test_native_import_like_folder_and_unanchored_preview(tmp_path):
    folder = tmp_path / 'game/tl/chinese'
    path = folder / 'rt_import_1/example.rpy'
    path.parent.mkdir(parents=True)
    path.write_text('translate chinese original:\n    # "One"\n    "One"\n'
                    'translate chinese missing:\n    "已有"\n', encoding='utf8')
    row, = discover(tmp_path, resolve('zh-Hans')).rows
    assert (row.total, row.translated, row.preview) == (2, None, ['已有'])
    item, = parse_translation_files(folder, str(tmp_path))['dialogues']
    assert Path(item['file_path']) == tmp_path / 'game/rt_import_1/example.rpy'


def test_collected_translations_use_each_safe_header_source(tmp_path):
    dest = tmp_path / 'game/tl/chinese'
    dest.mkdir(parents=True)
    other = tmp_path / 'game/tl/schinese/collected.rpy'
    other.parent.mkdir()
    other.write_text('''# game/story/first.rpy:20
translate schinese first:
    # "A"
    "甲"

# game/../outside.rpy:33
translate schinese second:
    # "B"
    "乙"
''', encoding='utf8')
    target = resolve('zh-Hans')
    inv = discover(tmp_path, target)
    _apply(tmp_path, target, inv, inv.rows, False)
    rows = parse_translation_files(dest, str(tmp_path), target_language=target.layer)['dialogues']
    assert [(Path(r['file_path']), r['line_number']) for r in rows] == [
        (tmp_path / 'game/story/first.rpy', 20), (tmp_path / 'game/collected.rpy', 33)]
    assert {r['tl_file'] for r in rows} == {'rt_import_0/collected.rpy'}


@pytest.mark.parametrize(('speaker', 'original', 'suffix', 'expected'), [
    ('a', 'Old', '', ''), ('b', 'Current', '', ''), ('a', 'Current', ' nointeract', ''),
    ('a', 'Current', '', '人工'),
])
def test_alias_only_fills_matching_target_without_moving_source(tmp_path, speaker, original, suffix, expected):
    folder = tmp_path / 'game/tl/chinese'
    folder.mkdir(parents=True)
    primary = folder / 'current.rpy'
    primary.write_bytes(b'\xef\xbb\xbf# game/current.rpy:45\r\ntranslate chinese story:\r\n'
                        b'    # a "Current"\r\n    a "Current"\r\n')
    alias = folder / 'old.rpy'
    alias.write_text(f'translate schinese story:\n    # {speaker} "{original}"{suffix}\n'
                     f'    {speaker} "人工"{suffix}\n', encoding='utf8')
    before = alias.read_bytes()
    target = resolve('zh-Hans')
    inv = discover(tmp_path, target)
    _apply(tmp_path, target, inv, inv.rows, False)
    parsed = parse_translation_files(folder, str(tmp_path), target_language=target.layer)
    row, = parsed['dialogues']
    assert (row['character'], row['original_text'], row['translated_text']) == ('a', 'Current', expected)
    assert (row['tl_file'], row['line_number']) == ('current.rpy', 45)
    assert alias.read_bytes() == before and primary.read_bytes().startswith(b'\xef\xbb\xbf')
    assert primary.read_bytes().endswith(f'    a "{expected or "Current"}"\r\n'.encode())


@pytest.mark.parametrize('note', ['译者备注', '译者备注\n    # $ flag = True'])
def test_translator_notes_do_not_consume_human_translation(tmp_path, note):
    folder = tmp_path / 'game/tl/chinese'
    folder.mkdir(parents=True)
    replay = '    $ flag = True\n' if '$' in note else ''
    (folder / 'story.rpy').write_text(f'translate chinese same:\n    # {note}\n'
                                      f'    # a "Current"\n{replay}    a "人工"\n', encoding='utf8')
    row, = discover(tmp_path, resolve('zh-Hans')).rows
    assert (row.total, row.translated, row.preview) == (1, 1, ['人工'])
    item, = parse_translation_files(folder, str(tmp_path))['dialogues']
    assert (item['original_text'], item['translated_text']) == ('Current', '人工')


def test_export_after_note_keeps_original_anchor_and_non_dialogue(tmp_path, sample_project):
    from services.game_export import GameExporter
    from unittest.mock import Mock
    path = tmp_path / 'story.rpy'
    text = ('translate chinese same:\n    # 译者备注\n    # $ flag = True\n'
            '    # a "Current"\n    $ flag = True\n    a "人工"\n')
    path.write_text(text, encoding='utf8')
    exporter = GameExporter(Mock(), sample_project, Mock())
    exporter._active_target_language = lambda: 'chinese'
    assert exporter._fill_dialogue(tmp_path, {'Current': '新人工'}) == 1
    assert path.read_text(encoding='utf8') == text.replace('a "人工"', 'a "新人工"')


def test_ambiguous_group_never_assigns_human_line_to_first_anchor(tmp_path):
    folder = tmp_path / 'game/tl/chinese'
    folder.mkdir(parents=True)
    path = folder / 'story.rpy'
    text = 'translate chinese same:\n    # a "One"\n    # a "Two"\n    a "人工"\n'
    path.write_text(text, encoding='utf8')
    row, = discover(tmp_path, resolve('zh-Hans')).rows
    assert row.translated is None and row.preview == ['人工']
    rows = parse_translation_files(folder, str(tmp_path))['dialogues']
    assert [(r['original_text'], r['translated_text']) for r in rows] == [('One', ''), ('Two', '')]
    assert path.read_text(encoding='utf8') == text


def test_split_strings_and_transfer_preserve_locations_with_notes(tmp_path):
    folder = tmp_path / 'game/tl/chinese'
    folder.mkdir(parents=True)
    (folder / 'a.rpy').write_text('translate chinese strings:\n    old "A"\n    new "优先"\n', encoding='utf8')
    other = folder.parent / 'schinese/base.rpy'
    other.parent.mkdir()
    other.write_text('''translate schinese strings:
    # game/a.rpy:11
    old "A"
    new "冲突"
    # game/b.rpy:73
    # 备注一
    old "B"
    new "独有"
# game/source.rpy:65
# 备注二
translate schinese story:
    # "Hello"
    "你好"
''', encoding='utf8')
    target = resolve('zh-Hans')
    inv = discover(tmp_path, target)
    _apply(tmp_path, target, inv, inv.rows, False)
    parsed = parse_translation_files(folder, str(tmp_path), target_language=target.layer)
    rows = {r['original_text']: r for r in parsed['dialogues'] + parsed['ui_texts']}
    for key, file, number in [('B', 'b.rpy', 73), ('Hello', 'source.rpy', 65)]:
        assert (rows[key]['file_path'], rows[key]['line_number']) == (str(tmp_path / 'game' / file), number)
    moved = (folder / rows['B']['tl_file']).read_text(encoding='utf8')
    assert 'translate chinese strings:\n    # game/b.rpy:73\n    # 备注一' in moved
    assert '# game/source.rpy:65\n# 备注二\ntranslate chinese story:' in moved


def test_renamed_project_recovers_only_locally_attested_staged_profile(sample_project):
    db = sample_project
    db.set_meta('translation_project_id', 'a' * 32)
    old = '/projects/.updating@/0123456789ab/new/before/game/game/'
    new = '/projects/after/game/game/'
    for name in ('a', 'b'):
        db.set_source_language_profile('file', old + name + '.rpy', mode='locked', override_lang='es')
    db.insert_dialogues([dict(file_path=old + 'a.rpy', original_text='abc', line_number=1,
                              label='start', character='a', translated_text='', is_translated=False)])
    db.replace_updated_content(dict(dialogues=[dict(file_path=new + name + '.rpy', original_text=name)
                                                for name in ('a', 'b')], ui_texts=[], review=[], obsolete=[]),
                               None, 'chinese')
    assert db.build_language_config().file_overrides == {new + 'a.rpy': 'es', old + 'b.rpy': 'es'}
