"""导出流水线真实流程测试：server/tasks/export.py 与 src/services/game_export.py。

使用独立 RT_HOME、真实 SQLite 项目库与本地临时游戏目录，不依赖外部 SDK 或真实 API。
"""
import json
import threading
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from db import ProjectDatabase
from logger import TranslationLogger
from server.tasks.export import start_export_game
from services import game_export, original_rpyc
from services.export_healer import ExportHealer
from services.game_export import (
    ExportCancelled,
    GameExporter,
    assemble_app_shell,
    dedupe_string_tables,
    escape_translation,
    game_has_language_switch,
    iter_markup_issues,
    language_inline_available,
    list_override_conflicts,
    rewrite_dialogue_statement,
    rewrite_string_new_statement,
    scan_override_conflicts,
    zip_directory,
)


def _make_font(rt_home: Path, name: str = 'TestCJK.ttf') -> Path:
    fonts_dir = rt_home / 'fonts'
    fonts_dir.mkdir(parents=True, exist_ok=True)
    font = fonts_dir / name
    font.write_bytes(b'\x00\x01\x00\x00FAKEFONT')
    return font


def _make_project_dir(root: Path, name: str = 'demo') -> Path:
    proj = root / 'projects' / name
    # Ren'Py 引擎根在 project_dir/game/，脚本与 tl 在 project_dir/game/game/ 下
    game = proj / 'game' / 'game'
    tl_zh = game / 'tl' / 'chinese'
    tl_zh.mkdir(parents=True, exist_ok=True)
    (game / 'gui.rpy').write_text(
        'define gui.text_font = "DejaVuSans.ttf"\n'
        'define gui.name_text_font = "DejaVuSans.ttf"\n'
        'define gui.interface_text_font = "DejaVuSans.ttf"\n',
        encoding='utf-8',
    )
    (game / 'script.rpy').write_text(
        'define e = Character("Eileen")\n'
        'label start:\n'
        '    e "Hello harbor!"\n',
        encoding='utf-8',
    )
    (tl_zh / 'common.rpy').write_text(
        'translate chinese strings:\n\n'
        '    # game/common.rpy:1\n'
        '    old "Settings"\n'
        '    new "Settings"\n\n'
        '    # game/common.rpy:5\n'
        '    old "100% ready [name]"\n'
        '    new "100% ready [name]"\n',
        encoding='utf-8',
    )
    (tl_zh / 'script.rpy').write_text(
        '# game/script.rpy:3\n'
        'translate chinese start_1234:\n\n'
        '    # e "Hello harbor!"\n'
        '    e "Hello harbor!"\n\n'
        '# game/script.rpy:4\n'
        'translate chinese start_5678:\n\n'
        '    # e "Broken tag [name]"\n'
        '    e "Broken tag [name]"\n\n'
        '# 非目标层 Chinese 必须字节级保留\n'
        'translate Chinese start_1234:\n\n'
        '    # e "Hello harbor!"\n'
        '    e "OLD_TRADITIONAL_KEEP"\n',
        encoding='utf-8',
    )
    return proj


def _make_pm(project_dir: Path):
    pm = Mock()
    pm.project_dir.return_value = project_dir
    return pm


def _make_db(path: Path) -> ProjectDatabase:
    db = ProjectDatabase(path)
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    return db


# ---------- server/tasks/export.py 编排 ----------

@pytest.mark.parametrize('has_shell,include_shell', [(True, True), (True, False), (False, True)])
async def test_export_task_assembles_app_shell_and_writes_real_zip(
        tmp_path, monkeypatch, has_shell, include_shell):
    """仅在启用且存在应用壳时保留 .app 顶层目录，否则直接打包工程内容。"""
    _make_font(tmp_path)
    proj_dir = _make_project_dir(tmp_path, 'mygame')
    if has_shell:
        shell_dir = proj_dir / 'app-shell'
        (shell_dir / 'Contents' / 'MacOS').mkdir(parents=True)
        (shell_dir / 'Contents' / 'MacOS' / 'launcher').write_text('#!/bin/sh\n', encoding='utf-8')
        (shell_dir / 'Contents' / 'Info.plist').write_text('<plist/>', encoding='utf-8')

    db = _make_db(proj_dir / 'project.db')
    try:
        db.insert_dialogues([
            dict(file_path='game/script.rpy', label='start', line_number=3,
                 character='e', original_text='Hello harbor!',
                 translated_text='你好，港口！', is_translated=1),
        ])
        db.insert_ui_texts([
            dict(file_path='game/common.rpy', label='', line_number=1,
                 original_text='Settings', translated_text='设置', is_translated=1),
        ])

        async def invoke(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        state = SimpleNamespace(
            db=db, run_sync=invoke, db_call=invoke,
            logger=TranslationLogger(root=tmp_path),
            project_manager=_make_pm(proj_dir),
            current_project='mygame', jobs=Mock(),
            root=tmp_path, translator=None,
        )
        monkeypatch.setattr('server.sdk_download.ensure_sdk', AsyncMock(return_value=str(tmp_path / 'sdk')))
        monkeypatch.setattr('services.game_pipeline.record_sdk_usage', Mock())
        monkeypatch.setattr(original_rpyc, 'restore_original_rpyc', Mock(return_value={'restored': 0}))
        monkeypatch.setattr(ExportHealer, 'validate_and_heal', AsyncMock(return_value='ok'))

        job = Mock()
        job.cancel_event = threading.Event()
        await start_export_game(state, include_shell=include_shell, language_switch='none')
        execute = state.jobs.create.call_args.args[3]
        result = await execute(job)

        assert result['success'] is True
        zip_path = Path(result['package'])
        assert zip_path.is_file()
        assert zip_path.name == 'mygame-translated.zip'
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
            if has_shell and include_shell:
                assert {name.split('/')[0] for name in names} == {'mygame.app'}
                assert 'mygame.app/Contents/Info.plist' in names
                launcher = zf.getinfo('mygame.app/Contents/MacOS/launcher')
                assert launcher.create_system == 3
                assert (launcher.external_attr >> 16) & 0o777 == 0o755
                prefix = 'mygame.app/Contents/Resources/autorun/'
            else:
                assert not any(name.startswith(('mygame.app/', 'Contents/')) for name in names)
                prefix = ''
            assert prefix + 'game/tl/chinese/script.rpy' in names
            assert prefix + 'game/fonts/TestCJK.ttf' in names
        if has_shell and include_shell:
            previous = zip_path.read_bytes()
            (shell_dir / 'Contents/MacOS/launcher').unlink()
            (shell_dir / 'Contents/MacOS/.DS_Store').write_bytes(b'metadata')
            with pytest.raises(RuntimeError, match='启动器'):
                await execute(job)
            assert zip_path.read_bytes() == previous
    finally:
        db.close()


async def test_export_task_fails_on_exporter_failure_and_reexport_failure(tmp_path, monkeypatch):
    """export 返回 success=False（首导或重导）均抛 RuntimeError，不产出新 zip。"""
    proj_dir = _make_project_dir(tmp_path, 'badexp')
    db = _make_db(proj_dir / 'project.db')
    try:
        async def invoke(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        state = SimpleNamespace(
            db=db, run_sync=invoke, db_call=invoke,
            logger=TranslationLogger(root=tmp_path),
            project_manager=_make_pm(proj_dir),
            current_project='badexp', jobs=Mock(),
            root=tmp_path, translator=None,
        )
        monkeypatch.setattr('server.sdk_download.ensure_sdk', AsyncMock(return_value=str(tmp_path / 'sdk')))
        monkeypatch.setattr('services.game_pipeline.record_sdk_usage', Mock())

        # 首导失败
        bad = Mock()
        bad.export.return_value = {'success': False, 'message': 'no font'}
        monkeypatch.setattr(game_export, 'GameExporter', Mock(return_value=bad))
        job = Mock()
        job.cancel_event = threading.Event()
        await start_export_game(state)
        execute = state.jobs.create.call_args.args[3]
        with pytest.raises(RuntimeError, match='no font'):
            await execute(job)

        # 首导成功，healer 返回 reexport，重导失败
        bad.export.side_effect = [
            {'success': True, 'message': 'ok'},
            {'success': False, 'message': 'reexport boom'},
        ]
        monkeypatch.setattr(ExportHealer, 'validate_and_heal', AsyncMock(return_value='reexport'))
        await start_export_game(state)
        execute = state.jobs.create.call_args.args[3]
        with pytest.raises(RuntimeError, match='reexport boom'):
            await execute(job)
    finally:
        db.close()


# ---------- GameExporter 完整端到端导出 ----------

def test_exporter_full_real_export_preserves_non_target_layer_and_reports_issues(tmp_path):
    """端到端导出验证：译文落地、标记闸门拦截、非目标层字节级保留、字体与助手脚本写入、反编译清单保留。"""
    _make_font(tmp_path)
    proj_dir = _make_project_dir(tmp_path, 'full')
    (proj_dir / 'game' / 'game' / 'screens.rpy').write_text(
        'screen preferences():\n'
        '    vbox:\n'
        '        textbutton _("Back") action Return()\n',
        encoding='utf-8',
    )
    db = _make_db(proj_dir / 'project.db')
    try:
        db.insert_characters([dict(variable='e', display_name='Eileen', cn_name='艾琳')])
        db.add_glossary_term('Settings', '参数设置')  # 与 UI 译文同名异值冲突
        db.insert_dialogues([
            dict(file_path='game/script.rpy', label='start', line_number=3,
                 character='e', original_text='Hello harbor!',
                 translated_text='你好，港口！', is_translated=1,
                 tl_language='chinese'),
            dict(file_path='game/script.rpy', label='start', line_number=4,
                 character='e', original_text='Broken tag [name]',
                 translated_text='坏标签 [wrong]', is_translated=1,
                 tl_language='chinese'),
            # 多层证据下的无层标识旧行：导出时必须跳过并告警
            dict(file_path='game/old.rpy', label='old', line_number=1,
                 character='e', original_text='Legacy orphan',
                 translated_text='旧孤儿译文', is_translated=1,
                 tl_language=''),
            dict(file_path='game/script.rpy', label='start', line_number=3,
                 character='e', original_text='Hello harbor!',
                 translated_text='OTHER_LAYER_VAL', is_translated=1,
                 tl_language='Chinese'),
        ])
        db.insert_ui_texts([
            dict(file_path='game/common.rpy', label='', line_number=1,
                 original_text='Settings', translated_text='设置', is_translated=1,
                 tl_language='chinese'),
            dict(file_path='game/common.rpy', label='', line_number=5,
                 original_text='100% ready [name]', translated_text='已就绪 100% [name]',
                 is_translated=1, tl_language='chinese'),
        ])
        db.set_meta('decompiled_rpy_files', json.dumps(['game/screens.rpy', 'game/script.rpy']))
        # 制造 12 条阻塞告警检查日志截断分支
        for i in range(11):
            db.insert_dialogues([
                dict(file_path='game/script.rpy', label='blk', line_number=20 + i,
                     character='e', original_text=f'Extra bad {i} [x]',
                     translated_text=f'坏 {i}', is_translated=1,
                     tl_language='chinese'),
            ])

        out_dir = tmp_path / 'out'
        # 预放旧输出目录，验证导出会先清理
        out_dir.mkdir(parents=True)
        (out_dir / 'stale.txt').write_text('old', encoding='utf-8')

        logs = []
        progress = []
        exporter = GameExporter(_make_pm(proj_dir), db, TranslationLogger(root=tmp_path))
        res = exporter.export(
            'full',
            log=logs.append,
            progress=lambda v, t: progress.append((v, t)),
            export_dir=out_dir,
            language_switch='float',
        )
        assert res['success'] is True
        assert not (out_dir / 'stale.txt').exists()

        script_out = (out_dir / 'game' / 'tl' / 'chinese' / 'script.rpy').read_text(encoding='utf-8')
        assert 'e "你好，港口！"' in script_out
        assert 'e "Broken tag [name]"' in script_out  # 标记违规被拦截保留原文
        assert 'e "OLD_TRADITIONAL_KEEP"' in script_out  # 非目标层原样保留
        assert 'OTHER_LAYER_VAL' not in script_out

        common_out = (out_dir / 'game' / 'tl' / 'chinese' / 'common.rpy').read_text(encoding='utf-8')
        assert 'new "设置"' in common_out
        assert '100%%' in common_out  # 字符串表裸 % 必须转义
        assert '_rt_default_lang' in common_out

        gui_out = (out_dir / 'game' / 'gui.rpy').read_text(encoding='utf-8')
        assert gui_out == (proj_dir / 'game/game/gui.rpy').read_text(encoding='utf-8')
        mapping = (out_dir / 'game/tl/chinese/font_override.rpy').read_text(encoding='utf-8')
        assert '(u"dejavusans.ttf", False, False): (u"fonts/TestCJK.ttf", False, False)' in mapping
        assert (out_dir / 'game' / 'tl' / 'chinese' / 'zz_rt_helpers.rpy').is_file()
        assert (out_dir / 'game' / 'fonts' / 'TestCJK.ttf').is_file()
        assert any('术语表/人名表' in m and '译名不同' in m for m in logs)
        assert any('标记校验拦截' in m for m in logs)
        assert any('缺少翻译层标识' in m for m in logs)
        assert progress and progress[-1][0] >= 0.95
    finally:
        db.close()


def test_input_default_is_translated_only_for_display(tmp_path):
    _make_font(tmp_path)
    proj = _make_project_dir(tmp_path)
    game = proj / 'game/game'
    script = '''label start:
    python:
        hero = renpy.input("Your name")
        hero = hero.strip()
        if not hero:
            hero = "Rowan"
        persistent.hero = hero
    e "Hi [hero]"
screen badge():
    text "[hero]"
    textbutton "ID [hero]" action Jump("ID [hero]")
    text "Welcome [hero]"
    text "Title [hero]"
define player = DynamicCharacter("hero")
define player2 = Character("Mr [hero]")
'''
    (game / 'script.rpy').write_text(script, encoding='utf8')
    tl = game / 'tl/chinese/script.rpy'
    tl.write_text('''translate chinese start_1234:
    # e "Hi [hero]"
    e "Hi [hero]"

translate Chinese start_1234:
    # e "Hi [hero]"
    e "Other [hero]"

translate chinese strings:
    old "Rowan"
    new ""
    old "ID [hero]"
    new ""
    old "Welcome [hero!t]"
    new ""
    old 'Title [hero]'
    new '称呼 [hero]'
''', encoding='utf8')
    db = _make_db(proj / 'project.db')
    try:
        def row(orig, trans):
            return dict(file_path='game/script.rpy', label='start', line_number=8,
                        original_text=orig, translated_text=trans, is_translated=1,
                        tl_language='chinese')
        db.insert_dialogues([dict(row('Hi [hero]', '你好 [hero]'), character='e')])
        db.insert_ui_texts([row('Rowan', '罗文'), row('ID [hero]', '编号 [hero]')])
        db.insert_ui_texts([row('Welcome [hero!t]', '欢迎 [hero!t]')])
        db.add_glossary_term('Rowan', '不覆盖人工翻译')
        db.set_meta('decompiled_rpy_files', '["game/script.rpy"]')
        out = tmp_path / 'out'
        ex = GameExporter(_make_pm(proj), db, TranslationLogger(root=tmp_path))
        logs = []
        assert ex.export('demo', logs.append, lambda *_: None, out)['success'], logs
        ex.drop_decompiled_sources(out, logs.append)
        assert (game / 'script.rpy').read_text(encoding='utf8') == script
        assert db.get_all_dialogues()[0]['translated_text'] == '你好 [hero]'
        rendered = (out / 'game/tl/chinese/script.rpy').read_text(encoding='utf8')
        assert '你好 [rt_player_names.hero]' in rendered
        assert '编号 [rt_player_names.hero]' in rendered
        assert 'Other [hero]' in rendered and 'new "罗文"' in rendered
        source = (out / 'game/script.rpy').read_text(encoding='utf8')
        assert 'rt_player_default_hero' in source
        assert 'Jump("ID [hero]")' in source and 'persistent.hero = hero' in source
        helpers = (out / 'game/tl/chinese/zz_rt_helpers.rpy').read_text(encoding='utf8')
        assert 'new "[rt_player_names.hero]"' in helpers
        assert 'old "Welcome [hero]"\n    new "欢迎 [rt_player_names.hero]"' in helpers
        assert 'new "Mr [rt_player_names.hero]"' in helpers and 'player.name' in helpers
        assert 'old "Title [hero]"' not in helpers
        assert '称呼 [rt_player_names.hero]' in rendered
        assert any('默认姓名' in msg for msg in logs)
    finally:
        db.close()


@pytest.mark.parametrize('visible', [True, False])
def test_player_wrap_position_and_unused_sources(tmp_path, visible):
    from embedded_strings import Candidate
    _make_font(tmp_path)
    proj = _make_project_dir(tmp_path)
    script = proj / 'game/game/script.rpy'
    line = '    $ hero = renpy.input("Name").strip() or "Rowan"'
    script.write_text('label start:\n' + line + '\n' + (
        'screen badge():\n    text "[hero]"\n' if visible else ''), encoding='utf8')
    db = _make_db(proj / 'project.db')
    try:
        db.add_glossary_term('Rowan', '罗文')
        db.set_meta('decompiled_rpy_files', '["game/script.rpy"]')
        if visible:
            col = line.index('"Rowan"')
            c = Candidate(str(script), 'script.rpy', 2, col, col + 7,
                          '"Rowan"', 'Rowan', 'python', 'name', 'low')
            rid = db.merge_embedded_candidates([c])[0]['id']
            db.update_embedded_ai(rid, 1, 'name', False, 'script.rpy:2', 'wrap', 'refine')
            db.set_embedded_status([rid], 'marked')
        ex = GameExporter(_make_pm(proj), db, TranslationLogger(root=tmp_path))
        logs = []
        out = proj / 'output' if visible else tmp_path / 'out'
        assert ex.export('demo', logs.append, lambda *_: None, None if visible else out)['success'], logs
        ex.drop_decompiled_sources(out, logs.append)
        dest = out / 'game/script.rpy'
        assert dest.exists() == visible
        if visible:
            source = dest.read_text(encoding='utf8')
            assert '__("Rowan")' not in source and 'rt_player_default_hero' in source
            assert db.get_marked_embedded()[0]['col_start'] == col
    finally:
        db.close()


def test_exporter_missing_fonts_and_cancel_and_unexpected_error(tmp_path, monkeypatch):
    """缺字体明确失败；取消抛 ExportCancelled 不吞；异常返回 success=False。"""
    proj_dir = _make_project_dir(tmp_path, 'errs')
    db = _make_db(proj_dir / 'project.db')
    try:
        exporter = GameExporter(_make_pm(proj_dir), db, TranslationLogger(root=tmp_path))
        logs = []
        # 隔离开发机 exe 旁的字体，复现全新便携环境。
        monkeypatch.setattr('rt_home.exe_dir', lambda: tmp_path)
        res = exporter.export('errs', log=logs.append, progress=lambda *_: None, export_dir=tmp_path / 'o1')
        assert res['success'] is False
        assert '未找到中文字体' in res['message']

        # 取消信号
        _make_font(tmp_path)
        ev = threading.Event()
        ev.set()
        with pytest.raises(ExportCancelled):
            exporter.export('errs', log=logs.append, progress=lambda *_: None,
                            export_dir=tmp_path / 'o2', cancel_event=ev)

        # game 目录复制期间抛异常 -> 返回 success=False（不吞异常外抛）
        monkeypatch.setattr(game_export.ByteProgress, 'copy_file', Mock(side_effect=OSError('copy boom')))
        res2 = exporter.export('errs', log=logs.append, progress=lambda *_: None, export_dir=tmp_path / 'o3')
        assert res2['success'] is False
        assert 'copy boom' in res2['message']
    finally:
        db.close()


def test_exporter_drop_decompiled_sources_and_language_helpers(tmp_path):
    """drop_decompiled_sources 仅删除非保留反编译文件；损坏清单抛错；语言辅助探测正确。"""
    proj_dir = _make_project_dir(tmp_path, 'drop')
    db = _make_db(proj_dir / 'project.db')
    try:
        export_dir = tmp_path / 'exp'
        (export_dir / 'game').mkdir(parents=True)
        keep_f = export_dir / 'game' / 'screens.rpy'
        drop_f = export_dir / 'game' / 'script.rpy'
        keep_f.write_text('screen preferences():\n    textbutton "Language"\n', encoding='utf-8')
        drop_f.write_text('label start:\n    pass\n', encoding='utf-8')

        db.set_meta('decompiled_rpy_files', json.dumps(['game/screens.rpy', 'game/script.rpy', 'game/gone.rpy']))
        db.set_meta('kept_decompiled_files', json.dumps(['game/screens.rpy']))
        logs = []
        exporter = GameExporter(_make_pm(proj_dir), db, TranslationLogger(root=tmp_path))
        exporter.drop_decompiled_sources(export_dir, logs.append)
        assert keep_f.exists()
        assert not drop_f.exists()

        # 语言切换探测
        assert game_has_language_switch(export_dir) is False
        keep_f.write_text('action Language("chinese")\n', encoding='utf-8')
        assert game_has_language_switch(export_dir) is True
        assert exporter._game_has_language_switch(export_dir) is True
        assert isinstance(language_inline_available(export_dir), bool)

        # 损坏 manifest 拒绝静默吞错
        db.set_meta('decompiled_rpy_files', '{bad json')
        with pytest.raises(RuntimeError):
            exporter.drop_decompiled_sources(export_dir, logs.append)
    finally:
        db.close()


def test_exporter_default_language_and_font_config_edge_cases(tmp_path):
    """_set_default_language 与 _add_chinese_font 异常/缺省分支。"""
    font = _make_font(tmp_path, 'Alt.ttf')
    proj_dir = _make_project_dir(tmp_path, 'cfg')
    db = _make_db(proj_dir / 'project.db')
    try:
        db.set_meta('font_default', 'MissingFont.ttf')
        db.set_meta('font_replacements', '{not json')
        exporter = GameExporter(_make_pm(proj_dir), db, TranslationLogger(root=tmp_path))

        empty_exp = tmp_path / 'empty_exp'
        empty_exp.mkdir()
        logs = []
        exporter._set_default_language(empty_exp, logs.append)
        assert any('没有 tl/chinese' in m for m in logs)

        tl_dir = empty_exp / 'game' / 'tl' / 'chinese'
        tl_dir.mkdir(parents=True)
        exporter._set_default_language(empty_exp, logs.append)
        assert any('没有骨架文件' in m for m in logs)

        # 字体配置缺 tl/chinese 直接返回，不报错
        no_tl = tmp_path / 'no_tl'
        (no_tl / 'game').mkdir(parents=True)
        exporter._add_chinese_font(no_tl, logs.append, [font])

        # 有 tl/chinese + 缺失默认字体回退 + 损坏 font_replacements JSON
        (tl_dir / 'screens.rpy').write_text('# stub\n', encoding='utf-8')
        exporter._set_default_language(empty_exp, logs.append)
        assert '_rt_default_lang' in (tl_dir / 'screens.rpy').read_text(encoding='utf-8')
        # 幂等：再次调用不重复追加
        exporter._set_default_language(empty_exp, logs.append)
        assert any('默认语言已设置' in m for m in logs)

        exporter._add_chinese_font(empty_exp, logs.append, [font])
        assert any('不在软件内字体里' in m for m in logs)
    finally:
        db.close()


# ---------- 辅助函数与边界保护 ----------

def test_escape_and_rewrite_helpers():
    assert escape_translation('50% done {0} "q"', percent='none') == '50% done {0} \\"q\\"'
    assert escape_translation('100% ok [name]', percent='say') == '100%% ok [name]'
    assert escape_translation('100% ok %(n)s', percent='string') == '100%% ok %(n)s'

    assert rewrite_dialogue_statement('not a dialogue line', 'x') is None
    assert rewrite_dialogue_statement('    "Narration."', '旁白。') == '    "旁白。"'
    assert rewrite_string_new_statement('    old "x"', 'y') is None
    assert rewrite_string_new_statement('    new "a"', '进度 100%') == '    new "进度 100%%"'
    assert rewrite_string_new_statement('    new "a"', '{0} 100%') == '    new "{0} 100%"'


def test_zip_large_file_reports_progress_within_one_file(tmp_path):
    src = tmp_path / 'game'
    src.mkdir()
    (src / 'file').write_bytes(b'x' * (2 << 20))
    events = []
    zip_directory(src, tmp_path / 'out.zip', progress=lambda p, text: events.append((p, text)))
    assert (.5, '正在打包... (1/2 MiB)') in events
    assert events[-1] == (1, '正在打包... (2/2 MiB)')

    cancel = threading.Event()
    events.clear()

    def stop_mid_file(value, text):
        events.append(value)
        if value >= .5:
            cancel.set()

    with pytest.raises(ExportCancelled):
        zip_directory(src, tmp_path / 'cancelled.zip', progress=stop_mid_file, cancel_event=cancel)
    assert events == [0, .5]


def test_zip_directory_and_assemble_app_shell(tmp_path):
    src = tmp_path / 'src_dir'
    (src / 'sub').mkdir(parents=True)
    (src / 'a.txt').write_text('hello', encoding='utf-8')
    (src / 'sub' / 'b.txt').write_text('world', encoding='utf-8')
    shell = tmp_path / 'shell'
    (shell / 'Contents').mkdir(parents=True)
    (shell / 'Contents' / 'Info.plist').write_text('plist', encoding='utf-8')

    app = assemble_app_shell(src, shell, 'Demo.app')
    assert (app / 'Contents' / 'Resources' / 'autorun' / 'sub' / 'b.txt').read_text(encoding='utf-8') == 'world'

    out_zip = tmp_path / 'out.zip'
    ticks = []
    zip_directory(app, out_zip, progress=lambda v, t: ticks.append(v))
    assert ticks and ticks[-1] == 1.0
    with zipfile.ZipFile(out_zip) as zf:
        assert 'Contents/Resources/autorun/a.txt' in zf.namelist()

    # 取消时抛 ExportCancelled
    ev = threading.Event()
    ev.set()
    with pytest.raises(ExportCancelled):
        zip_directory(app, tmp_path / 'cancelled.zip', cancel_event=ev)


def test_dedupe_string_tables_preserves_non_target_layer_and_drops_empty_block(tmp_path):
    tl_dir = tmp_path / 'game' / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'a_official.rpy').write_text(
        'translate chinese strings:\n\n'
        '    old "Shared"\n'
        '    new ""\n\n'
        'translate Chinese strings:\n\n'
        '    old "Shared"\n'
        '    new "KEEP_TRADITIONAL"\n',
        encoding='utf-8',
    )
    (tl_dir / 'zz_embedded.rpy').write_text(
        'translate chinese strings:\n\n'
        '    old "Shared"\n'
        '    new "共享"\n',
        encoding='utf-8',
    )
    logs = []
    removed = dedupe_string_tables(tmp_path, logs.append, target_language='chinese')
    assert removed == 1
    official = (tl_dir / 'a_official.rpy').read_text(encoding='utf-8')
    assert 'new "共享"' in official  # 译文回填到非 zz 保留条目
    assert 'new "KEEP_TRADITIONAL"' in official  # 非目标层字节级未动
    zz_text = (tl_dir / 'zz_embedded.rpy').read_text(encoding='utf-8')
    assert 'translate chinese strings:' not in zz_text  # 空 strings 块头已移除


def test_override_conflicts_and_markup_issues_respect_multi_layer_evidence(tmp_path):
    db = _make_db(tmp_path / 'checks.db')
    try:
        db.insert_characters([dict(variable='a', display_name='Anna', cn_name='安娜')])
        db.add_glossary_term('Harbor', '海港')
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='s', line_number=1,
                 character='a', original_text='Harbor', translated_text='港口',
                 is_translated=1, tl_language='chinese'),
            dict(file_path='game/s.rpy', label='s', line_number=2,
                 character='a', original_text='Bad [x]', translated_text='坏 [y]',
                 is_translated=1, tl_language='chinese'),
            dict(file_path='game/s.rpy', label='s', line_number=3,
                 character='a', original_text='Other [a]', translated_text='错 [b]',
                 is_translated=1, tl_language='Chinese'),
            dict(file_path='game/s.rpy', label='s', line_number=4,
                 character='a', original_text='EmptyLayer [a]', translated_text='错 [b]',
                 is_translated=1, tl_language=''),
        ])
        conflicts = list_override_conflicts(db)
        assert len(conflicts) == 1
        assert conflicts[0]['original'] == 'Harbor'
        assert conflicts[0]['entry_kind'] == 'dialogue'
        scan = scan_override_conflicts(db, sample_limit=5)
        assert scan['count'] == 1

        issues = list(iter_markup_issues(db))
        assert [i['original'] for i in issues] == ['Bad [x]']  # 忽略非目标层与多层下空层行
    finally:
        db.close()


def test_fill_dialogue_and_strings_conflict_protection(tmp_path):
    """同物理单元/同文件存在多条冲突译文时必须跳过防覆盖，旁白与说话人严格隔离。"""
    db = _make_db(tmp_path / 'fill.db')
    try:
        db.insert_dialogues([
            dict(file_path='game/s.rpy', label='s', line_number=1, character='e',
                 original_text='Same', translated_text='译文一', is_translated=1,
                 tl_language='chinese', tl_file='s.rpy', tl_block_type='dialogue',
                 tl_identifier='blk_1', tl_block_occ=0, tl_seq=0),
            dict(file_path='game/s.rpy', label='s', line_number=2, character='e',
                 original_text='Same', translated_text='译文二', is_translated=1,
                 tl_language='chinese', tl_file='s.rpy', tl_block_type='dialogue',
                 tl_identifier='blk_1', tl_block_occ=0, tl_seq=0),
            dict(file_path='game/s.rpy', label='s', line_number=3, character='e',
                 original_text='OnlyE', translated_text='只有E', is_translated=1,
                 tl_language='chinese'),
        ])
        db.insert_ui_texts([
            dict(file_path='game/u.rpy', label='', line_number=1,
                 original_text='Btn', translated_text='按钮A', is_translated=1,
                 tl_language='chinese', tl_file='u.rpy', tl_block_type='strings',
                 tl_block_occ=0, tl_seq=0),
            dict(file_path='game/u.rpy', label='', line_number=2,
                 original_text='Btn', translated_text='按钮B', is_translated=1,
                 tl_language='chinese', tl_file='u.rpy', tl_block_type='strings',
                 tl_block_occ=0, tl_seq=0),
        ])
        tl = tmp_path / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 's.rpy').write_text(
            'translate chinese blk_1:\n\n'
            '    # e "Same"\n'
            '    e "Same"\n\n'
            'translate chinese blk_2:\n\n'
            '    # b "OnlyE"\n'
            '    b "OnlyE"\n',
            encoding='utf-8',
        )
        (tl / 'u.rpy').write_text(
            'translate chinese strings:\n\n'
            '    old "Btn"\n'
            '    new "Btn"\n',
            encoding='utf-8',
        )
        exporter = GameExporter(_make_pm(tmp_path), db, TranslationLogger(root=tmp_path))
        tdict = exporter.build_translation_dict()
        d_filled = exporter._fill_dialogue(tl, tdict)
        u_filled = exporter._fill_strings(tl, tdict)
        assert d_filled == 0
        assert u_filled == 0
        assert 'e "Same"' in (tl / 's.rpy').read_text(encoding='utf-8')
        assert 'b "OnlyE"' in (tl / 's.rpy').read_text(encoding='utf-8')
        assert 'new "Btn"' in (tl / 'u.rpy').read_text(encoding='utf-8')
    finally:
        db.close()


def test_fill_dialogue_relocation_quoted_speaker_and_ui_file_fallback(tmp_path):
    """模板跨文件搬移/行号漂移时按唯一物理单元回退；引号说话人与 character.xxx 正确归一；UI 按同文件唯一回退。"""
    db = _make_db(tmp_path / 'reloc.db')
    try:
        db.insert_dialogues([
            dict(file_path='game/a.rpy', label='s', line_number=1, character='Janitor',
                 original_text='Sweeping.', translated_text='正在打扫。', is_translated=1,
                 tl_language='chinese', tl_file='old_a.rpy', tl_block_type='dialogue',
                 tl_identifier='blk_j', tl_block_occ=0, tl_seq=0),
            dict(file_path='game/a.rpy', label='s', line_number=2, character='hero',
                 original_text='Forward!', translated_text='前进！', is_translated=1,
                 tl_language='chinese', tl_file='old_a.rpy', tl_block_type='dialogue',
                 tl_identifier='blk_h', tl_block_occ=0, tl_seq=0),
        ])
        db.insert_ui_texts([
            dict(file_path='game/u.rpy', label='', line_number=1,
                 original_text='Continue', translated_text='继续', is_translated=1,
                 tl_language='chinese', tl_file='u.rpy', tl_block_type='strings',
                 tl_block_occ=0, tl_seq=9),  # seq 漂移，走同文件回退
        ])
        tl = tmp_path / 'tl' / 'chinese'
        tl.mkdir(parents=True)
        (tl / 'moved_a.rpy').write_text(
            'translate chinese blk_j:\n\n'
            '    # "Janitor" "Sweeping."\n'
            '    "Janitor" "Sweeping."\n\n'
            'translate chinese blk_h:\n\n'
            '    # character.hero "Forward!"\n'
            '    character.hero "Forward!"\n',
            encoding='utf-8',
        )
        (tl / 'u.rpy').write_text(
            'translate chinese strings:\n\n'
            '    old "Continue"\n'
            '    new "Continue"\n',
            encoding='utf-8',
        )
        exporter = GameExporter(_make_pm(tmp_path), db, TranslationLogger(root=tmp_path))
        tdict = exporter.build_translation_dict()
        assert exporter._fill_dialogue(tl, tdict) == 2
        assert exporter._fill_strings(tl, tdict) == 1
        moved_out = (tl / 'moved_a.rpy').read_text(encoding='utf-8')
        assert '"Janitor" "正在打扫。"' in moved_out
        assert 'character.hero "前进！"' in moved_out
        assert 'new "继续"' in (tl / 'u.rpy').read_text(encoding='utf-8')
    finally:
        db.close()


def test_export_precheck_lightweight_db_fallback_and_ttag_literal_rewrite(tmp_path):
    """无 get_*_filtered 方法的轻量库也能完成冲突/标记预检；table 通道含插值行自动补 !t。"""
    class LightDB:
        def get_meta(self, k):
            return 'chinese' if k == 'tl_target_language' else ''

        def get_all_dialogues(self):
            return [dict(id=1, file_path='game/s.rpy', line_number=1,
                         original_text='Hi [x]', translated_text='嗨 [y]',
                         is_translated=1, tl_language='chinese')]

        def get_all_ui_texts(self):
            return []

        def get_characters(self):
            return []

        def get_glossary(self):
            return {}

        def iter_translated_pairs(self):
            return [('Hi [x]', '嗨 [y]')]

    issues = list(iter_markup_issues(LightDB()))
    assert len(issues) == 1 and issues[0]['original'] == 'Hi [x]'
    assert scan_override_conflicts(LightDB())['count'] == 0

    # table 通道已标记插值行：导出时把 [name] 改写为 [name!t]
    db = _make_db(tmp_path / 'ttag.db')
    try:
        from embedded_strings import find_candidates
        exp_dir = tmp_path / 'exp'
        (exp_dir / 'game').mkdir(parents=True)
        src_file = exp_dir / 'game' / 'hud.rpy'
        src_file.write_text('screen hud():\n    text "Hi [name]"\n', encoding='utf-8')
        cands = find_candidates(str(exp_dir))
        assert len(cands) == 1
        db.merge_embedded_candidates(cands)
        with db._lock:
            row_id = db._conn.execute("SELECT id FROM embedded_candidates").fetchone()[0]
        db.set_embedded_status([row_id], 'marked')
        db.update_embedded_apply_paths({row_id: 'table'})
        exporter = GameExporter(_make_pm(tmp_path), db, TranslationLogger(root=tmp_path))
        logs = []
        exporter._apply_ttag_literals(exp_dir, logs.append)
        assert 'Hi [name!t]' in src_file.read_text(encoding='utf-8')
    finally:
        db.close()
