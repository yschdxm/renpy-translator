"""P0 真实流程测试：项目创建、官中处理、模板自愈、版本更新与回滚数据保护。"""
import asyncio
import io
import json
import zipfile
from pathlib import Path
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from project_manager import ProjectManager
from services.project_creation import (
    ProjectCreator,
    cleanup_conflicts,
    dedupe_translations,
    detect_official_chinese,
    extract_game_zip,
    generate_tl_templates,
    heal_missing_module,
    normalize_official_chinese,
    parse_tl_dir,
    remove_official_chinese,
)
from services.project_update import ProjectUpdater, merge_translations
from test_project_flows_rpa_parser import _build_rpa


class _RecorderLogger:
    def __init__(self):
        self.events = []

    def info(self, msg, **kw):
        self.events.append(('info', msg))

    def warning(self, msg, **kw):
        self.events.append(('warning', msg))

    def error(self, msg, **kw):
        self.events.append(('error', msg))

    def debug(self, msg, **kw):
        self.events.append(('debug', msg))


def _make_source_game(root: Path, *, script: str, tl_files: dict[str, str] | None = None,
                      renpy_version: str = '8.3.0') -> Path:
    """构建最小可运行的合成 Ren'Py 游戏目录。"""
    gdir = root / 'game'
    gdir.mkdir(parents=True, exist_ok=True)
    (gdir / 'script.rpy').write_text(script, encoding='utf-8')
    (gdir / 'options.rpy').write_text(
        'define config.name = "Demo"\n', encoding='utf-8')
    (root / 'renpy').mkdir(exist_ok=True)
    (root / 'renpy' / '__init__.py').write_text(
        f'version_tuple = ({renpy_version.replace(".", ", ")}, 0)\n', encoding='utf-8')
    for rel, content in (tl_files or {}).items():
        p = gdir / 'tl' / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
    return root


def _make_fake_sdk(monkeypatch, *, tl_script: str, extra_tl: dict[str, str] | None = None,
                   results: list[dict] | None = None, fail_hook=None):
    """在 SDKManager 边界替换外部 SDK 子进程调用，真实写入 tl/chinese/*.rpy。"""
    calls = []

    class FakeSDKManager:
        def __init__(self, sdk_path=''):
            self.sdk_path = sdk_path

        def generate_translations(self, game_dir, language, cancel_event=None):
            calls.append((game_dir, language))
            if fail_hook:
                fail_hook(len(calls), Path(game_dir), language)
            if results:
                res = results.pop(0)
                if not res.get('success'):
                    return res
            tl = Path(game_dir) / 'game' / 'tl' / language
            tl.mkdir(parents=True, exist_ok=True)
            (tl / 'script.rpy').write_text(tl_script, encoding='utf-8')
            for rel, content in (extra_tl or {}).items():
                p = tl / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding='utf-8')
            return {'success': True, 'message': 'ok', 'output': ''}

    monkeypatch.setattr('sdk_manager.SDKManager', FakeSDKManager, raising=True)
    return calls


def _write_zip(zip_path: Path, files: dict[str, str | bytes]) -> Path:
    with zipfile.ZipFile(zip_path, 'w') as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return zip_path


# ---- 1. 官中检测 / 删除 / 归并 / 去重 ----

def test_official_chinese_detect_normalize_remove(tmp_path):
    """检测、多中文目录告警不覆盖、单目录归并及删除清理。"""
    logger = _RecorderLogger()
    assert detect_official_chinese(tmp_path) == 0
    assert normalize_official_chinese(tmp_path, logger) is None
    remove_official_chinese(tmp_path, logger)

    # 非中文目录被忽略
    en_dir = tmp_path / 'game' / 'tl' / 'english'
    en_dir.mkdir(parents=True)
    (en_dir / 'a.rpy').write_text('# en', encoding='utf-8')
    assert detect_official_chinese(tmp_path) == 0

    # 仅存在 schinese -> 检出 2 个文件（rpy + rpyc），归并到 chinese
    sc_dir = tmp_path / 'game' / 'tl' / 'schinese'
    sc_dir.mkdir(parents=True)
    (sc_dir / 's1.rpy').write_text('# sc', encoding='utf-8')
    (sc_dir / 's2.rpyc').write_bytes(b'bin')
    assert detect_official_chinese(tmp_path) == 2
    assert normalize_official_chinese(tmp_path, logger) == 'schinese'
    assert (tmp_path / 'game' / 'tl' / 'chinese' / 's1.rpy').exists()
    assert not sc_dir.exists()

    # 同时存在 chinese 与 zh -> 告警保留原样，不覆盖 chinese
    zh_dir = tmp_path / 'game' / 'tl' / 'zh'
    zh_dir.mkdir(parents=True)
    (zh_dir / 'z.rpy').write_text('# zh', encoding='utf-8')
    assert normalize_official_chinese(tmp_path, logger) is None
    assert zh_dir.exists()
    assert any(lvl == 'warning' and '多个中文翻译目录' in msg for lvl, msg in logger.events)

    # 删除官中目录（不误删 english）
    remove_official_chinese(tmp_path, logger)
    assert not (tmp_path / 'game' / 'tl' / 'chinese').exists()
    assert not zh_dir.exists()
    assert (en_dir / 'a.rpy').exists()


def test_dedupe_translations_respects_language_layer():
    """同层同文件同角色同原文有已译行时丢弃未译重复行，但不跨大小写语言层删除。"""
    result = dedupe_translations({
        'dialogues': [
            {'tl_language': 'chinese', 'file_path': 'a.rpy', 'character': 'e',
             'original_text': 'Hi', 'translated_text': '嗨'},
            {'tl_language': 'chinese', 'file_path': 'a.rpy', 'character': 'e',
             'original_text': 'Hi', 'translated_text': ''},
            {'tl_language': 'Chinese', 'file_path': 'a.rpy', 'character': 'e',
             'original_text': 'Hi', 'translated_text': ''},
        ],
        'ui_texts': [
            {'tl_language': 'chinese', 'file_path': 'ui.rpy',
             'original_text': 'Start', 'translated_text': '开始'},
            {'tl_language': 'chinese', 'file_path': 'ui.rpy',
             'original_text': 'Start', 'translated_text': ''},
        ],
    })
    assert len(result['dialogues']) == 2
    assert {(d['tl_language'], d['translated_text']) for d in result['dialogues']} == {
        ('chinese', '嗨'), ('Chinese', ''),
    }
    assert len(result['ui_texts']) == 1
    assert result['ui_texts'][0]['translated_text'] == '开始'


def test_cleanup_conflicts_keeps_assets_rpa_removes_scripts_and_auto_rpy(tmp_path):
    """纯资源 rpa 保留，含脚本/损坏 rpa 删除，自动提取的 .rpy 删除而正常 .rpy 保留。"""
    logger = _RecorderLogger()
    gdir = tmp_path / 'game'
    scripts_dir = gdir / 'scripts'
    scripts_dir.mkdir(parents=True)

    assets = _build_rpa(gdir / 'assets.rpa', {'images/bg.png': b'PNG'}, version='RPA-2.0')
    scripts = _build_rpa(gdir / 'scripts.rpa', {'story.rpy': b'"Hi"\n'}, version='RPA-2.0')
    corrupt = gdir / 'corrupt.rpa'
    corrupt.write_bytes(b'NOT-RPA 0\n')

    # 同名 .py 存在且包含自动提取标记 -> 删除
    auto_rpy = scripts_dir / 'auto.rpy'
    auto_rpy.write_text('# 从.rpyc文件自动提取\n', encoding='utf-8')
    (scripts_dir / 'auto.py').write_text('# py', encoding='utf-8')
    # 同名 .py 存在但正常 -> 保留
    real_rpy = scripts_dir / 'real.rpy'
    real_rpy.write_text('label real:\n    "ok"\n', encoding='utf-8')
    (scripts_dir / 'real.py').write_text('# py', encoding='utf-8')

    cleanup_conflicts(tmp_path, logger)
    assert assets.exists()
    assert not scripts.exists()
    assert not corrupt.exists()
    assert not auto_rpy.exists()
    assert real_rpy.exists()


def test_extract_game_zip_nested_and_flat(tmp_path):
    """单顶层目录返回该子目录；平铺含 game/ 返回解压根。"""
    nested = _write_zip(tmp_path / 'nested.zip', {'MyGame/game/script.rpy': '"Hi"\n'})
    calls = []
    out1 = extract_game_zip(nested, tmp_path / 'e1', lambda c, t: calls.append((c, t)))
    assert Path(out1).name == 'MyGame'
    assert (Path(out1) / 'game' / 'script.rpy').exists()
    assert calls == [(1, 1)]

    flat = _write_zip(tmp_path / 'flat.zip', {'game/script.rpy': '"Hi"\n'})
    out2 = extract_game_zip(flat, tmp_path / 'e2')
    assert Path(out2) == tmp_path / 'e2'
    assert (Path(out2) / 'game' / 'script.rpy').exists()


def test_heal_missing_module_copies_package(tmp_path):
    """缺失依赖为包目录（含 __init__.py）时整包复制到项目 game/。"""
    lib_pkg = tmp_path / 'lib' / 'python3.11' / 'fakepkg'
    lib_pkg.mkdir(parents=True)
    (lib_pkg / '__init__.py').write_text('V = 1\n', encoding='utf-8')
    (lib_pkg / 'sub.py').write_text('X = 2\n', encoding='utf-8')
    (tmp_path / 'game').mkdir()

    assert heal_missing_module(tmp_path, "ModuleNotFoundError: No module named 'fakepkg'") == 'fakepkg'
    assert (tmp_path / 'game' / 'fakepkg' / 'sub.py').exists()


# ---- 2. generate_tl_templates 隔离/取消/空模板 ----

def test_generate_tl_templates_quarantine_and_meta(tmp_path, monkeypatch):
    """反编译文件报错会被隔离为 .broken 并重试成功，同时回写 decompiled_rpy_files。"""
    work = _make_source_game(tmp_path, script='label s:\n    "Hi"\n')
    bad_rel = 'game/bad_dec.rpy'
    (work / bad_rel).write_text('invalid syntax !!!\n', encoding='utf-8')
    _make_fake_sdk(
        monkeypatch,
        tl_script='translate chinese s_1:\n    "Hi"\n',
        results=[
            {'success': False, 'message': 'err', 'output': 'File "game/bad_dec.rpy", line 1\nSyntaxError'},
            {'success': True, 'message': 'ok', 'output': ''},
        ],
    )
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    logger = _RecorderLogger()

    async def rie(fn, *args):
        return fn(*args)

    try:
        events = []
        q = asyncio.run(generate_tl_templates(
            'fake-sdk', work, [bad_rel], db, logger, lambda p, t: events.append(t), rie))
        assert events.count('正在生成 SDK 翻译模板... (0 s)') == 2
        assert q == [bad_rel + '.broken']
        assert (work / (bad_rel + '.broken')).exists()
        assert json.loads(db.get_meta('decompiled_rpy_files')) == [bad_rel, bad_rel + '.broken']
    finally:
        db.close()


def test_generate_tl_templates_cancelled_too_many_broken_and_empty_tl(tmp_path, monkeypatch):
    """取消报错、隔离过多报错、只有 common.rpy 报错。"""
    work = _make_source_game(tmp_path, script='label s:\n    "Hi"\n')
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    logger = _RecorderLogger()

    async def rie(fn, *args):
        return fn(*args)

    try:
        # 取消
        _make_fake_sdk(monkeypatch, tl_script='', results=[
            {'success': False, 'cancelled': True, 'message': 'cancel', 'output': ''}])
        with pytest.raises(Exception, match='已取消'):
            asyncio.run(generate_tl_templates('sdk', work, [], db, logger, lambda p, t: None, rie))

        # 5 次全部报反编译文件错误 -> 损坏过多
        bad_rels = [f'game/b{i}.rpy' for i in range(5)]
        for rel in bad_rels:
            (work / rel).write_text('bad', encoding='utf-8')
        _make_fake_sdk(monkeypatch, tl_script='', results=[
            {'success': False, 'message': 'err', 'output': f'File "{r}", line 1'} for r in bad_rels
        ])
        with pytest.raises(Exception, match='损坏的反编译文件过多'):
            asyncio.run(generate_tl_templates('sdk', work, bad_rels, db, logger, lambda p, t: None, rie))

        # 只有 common.rpy
        common_only = tmp_path / 'empty_tl'
        _make_source_game(common_only, script='label s:\n    "Hi"\n')
        class CommonOnlySDK:
            def __init__(self, *a): pass
            def generate_translations(self, game_dir, language, cancel_event=None):
                tl = Path(game_dir) / 'game' / 'tl' / language
                tl.mkdir(parents=True, exist_ok=True)
                (tl / 'common.rpy').write_text('translate chinese strings:\n    old "x"\n    new ""\n', encoding='utf-8')
                return {'success': True, 'message': 'ok', 'output': ''}
        monkeypatch.setattr('sdk_manager.SDKManager', CommonOnlySDK, raising=True)
        with pytest.raises(Exception, match='只有 common.rpy'):
            asyncio.run(generate_tl_templates('sdk', common_only, [], db, logger, lambda p, t: None, rie))
    finally:
        db.close()


# ---- 3. parse_tl_dir 多层与模糊层 ----

def test_parse_tl_dir_ambiguous_and_multi_layer(tmp_path):
    """多层均不匹配目标层时不静默择一；存在目标层时非目标层只读保留。"""
    logger = _RecorderLogger()
    tl_root = tmp_path / 'game' / 'tl' / 'chinese'
    tl_root.mkdir(parents=True)
    (tl_root / 'a.rpy').write_text(
        'translate Spanish intro_1:\n    # "Hello"\n    "Hola"\n\n'
        'translate French intro_1:\n    # "Hello"\n    "Bonjour"\n',
        encoding='utf-8',
    )
    res_amb = parse_tl_dir(tl_root, tmp_path, logger, target_language='chinese')
    assert res_amb['layer_selection']['ambiguous'] is True
    assert res_amb['dialogues'] == []
    assert all(u['is_active_layer'] is False for u in res_amb['tl_units'])

    (tl_root / 'b.rpy').write_text(
        'translate chinese intro_1:\n    # "Hello"\n    "你好"\n', encoding='utf-8')
    res_ok = parse_tl_dir(tl_root, tmp_path, logger, target_language='chinese')
    assert res_ok['active_language'] == 'chinese'
    assert len(res_ok['dialogues']) == 1
    assert any(u['is_active_layer'] is True for u in res_ok['tl_units'])
    assert any(u['is_active_layer'] is False for u in res_ok['tl_units'])


# ---- 4. ProjectCreator 全链路 ----

def test_project_creator_keep_delete_cancel_and_missing_callback(tmp_path, monkeypatch):
    """创建流程验证保留官中归并、删除官中重译、用户取消清库、缺少回调报错。"""
    pm = ProjectManager(str(tmp_path / 'projects'))
    logger = _RecorderLogger()
    sdk_dir = tmp_path / 'sdk'
    sdk_dir.mkdir()

    src = _make_source_game(
        tmp_path / 'src_game',
        script='define e = Character("Eileen")\nlabel start:\n    e "Hello"\n    e "World"\n',
        tl_files={
            'schinese/script.rpy': 'translate chinese start_1:\n    # e "Hello"\n    e "你好"\n',
        },
    )
    _make_fake_sdk(
        monkeypatch,
        tl_script=(
            'translate chinese start_1:\n    # e "Hello"\n    e "你好"\n\n'
            'translate chinese start_2:\n    # e "World"\n    e ""\n\n'
            'translate chinese strings:\n    old "Start"\n    new ""\n'
        ),
    )

    creator = ProjectCreator(pm, logger, get_sdk_path=lambda gd=None: str(sdk_dir))

    # 1) 保留官中：归并 schinese -> chinese，写入 DB 并执行 initialize
    async def keep_cb(n):
        assert n == 1
        return 'keep'

    inited = []
    res_keep = asyncio.run(creator.create(
        'keep_proj', str(src), lambda p, t: None,
        confirm_official_chinese=keep_cb,
        initialize=lambda db: inited.append(db.set_meta('init_mark', 'yes')),
    ))
    assert res_keep['success'] is True
    assert res_keep['dialogues'] == 2
    assert res_keep['ui_texts'] == 1
    assert len(inited) == 1
    db = pm.open_project('keep_proj')
    try:
        assert db.get_meta('init_mark') == 'yes'
        dlgs = {d['original_text']: d['translated_text'] for d in db.get_all_dialogues()}
        assert dlgs['Hello'] == '你好'
        assert dlgs['World'] == ''
    finally:
        db.close()

    # 2) 删除官中：旧布尔 True 等价 'delete'
    async def bool_true(n):
        return True
    res_del = asyncio.run(creator.create(
        'del_proj', str(src), lambda p, t: None, confirm_official_chinese=bool_true))
    assert res_del['success'] is True
    assert pm.project_exists('del_proj')

    # 3) 取消：旧布尔 False 等价 'cancel'，并清理项目目录
    async def bool_false(n):
        return False
    res_cancel = asyncio.run(creator.create(
        'cancel_proj', str(src), lambda p, t: None, confirm_official_chinese=bool_false))
    assert res_cancel == {'cancelled': True}
    assert not pm.project_exists('cancel_proj')

    # 4) 检测到官中但未提供回调 -> 报错并关闭 db
    with pytest.raises(RuntimeError, match='未提供确认回调'):
        asyncio.run(creator.create('nocb_proj', str(src), lambda p, t: None))


# ---- 5. merge_translations 精确/标签/模糊/层隔离 ----

def test_merge_translations_exact_tag_fuzzy_review_and_layer_isolation():
    """验证精确命中、剥标签自动继承、difflib≥0.95 自动留痕、0.85-0.95 待复核、失效及跨层隔离。"""
    old_dlgs = [
        {'id': 1, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_exact',
         'tl_block_occ': 0, 'tl_seq': 0, 'tl_unit_key': 'uk1', 'character': 'e',
         'file_path': 'a.rpy', 'original_text': 'Exact line.', 'translated_text': '精确行。',
         'is_translated': True},
        {'id': 2, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_tag',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
         'file_path': 'a.rpy', 'original_text': '{i}Tagged line{/i}', 'translated_text': '标签行',
         'is_translated': True},
        {'id': 3, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_auto',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
         'file_path': 'a.rpy', 'original_text': 'This is a very long sentence for fuzzy auto matching!',
         'translated_text': '长句自动匹配', 'is_translated': True},
        {'id': 4, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_rev',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
         'file_path': 'a.rpy', 'original_text': 'Please walk to the old wooden bridge.',
         'translated_text': '请走到旧木桥。', 'is_translated': True},
        {'id': 5, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_obs',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
         'file_path': 'a.rpy', 'original_text': 'Removed sentence.', 'translated_text': '已删句。',
         'is_translated': True},
        {'id': 6, 'tl_language': 'Chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_other',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
         'file_path': 'a.rpy', 'original_text': 'Layer isolated text', 'translated_text': '他层译文',
         'is_translated': True},
    ]
    new_tl = {
        'layers': {'chinese': {}, 'Chinese': {}},
        'dialogues': [
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_exact',
             'tl_block_occ': 0, 'tl_seq': 0, 'tl_unit_key': 'uk1', 'character': 'e',
             'file_path': 'a.rpy', 'original_text': 'Exact line.', 'translated_text': ''},
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_tag2',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
             'file_path': 'a.rpy', 'original_text': '{b}Tagged line{/b}', 'translated_text': ''},
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_auto2',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
             'file_path': 'a.rpy', 'original_text': 'This is a very long sentence for fuzzy auto matching.',
             'translated_text': ''},
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_rev2',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
             'file_path': 'a.rpy', 'original_text': 'Please walk to the new wooden bridge.',
             'translated_text': ''},
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 'id_iso',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'e',
             'file_path': 'a.rpy', 'original_text': 'Layer isolated text', 'translated_text': ''},
        ],
        'ui_texts': [
            {'tl_language': 'chinese', 'tl_file': 'ui.rpy', 'tl_identifier': 'strings',
             'tl_block_occ': 0, 'tl_seq': 0, 'file_path': 'ui.rpy',
             'original_text': 'Official New', 'translated_text': '新官中'},
        ],
    }
    merged = merge_translations(old_dlgs, [], new_tl)
    by_orig = {d['original_text']: d for d in merged['dialogues']}
    assert by_orig['Exact line.']['translated_text'] == '精确行。'
    assert by_orig['{b}Tagged line{/b}']['translated_text'] == '标签行'
    assert by_orig['This is a very long sentence for fuzzy auto matching.']['translated_text'] == '长句自动匹配'
    assert by_orig['Please walk to the new wooden bridge.']['translated_text'] == ''
    # 跨大小写层不得静默继承
    assert by_orig['Layer isolated text']['translated_text'] == ''
    assert merged['stats']['carried'] == 2  # Exact + Official New
    assert merged['stats']['edited'] == 2   # Tag + Fuzzy auto
    assert merged['stats']['review'] == 1
    assert any(r['status'] == 'applied' for r in merged['review'])
    assert any(r['status'] == 'pending' and 0.85 <= r['ratio'] < 0.95 for r in merged['review'])
    # 待复核的译文尚未写入新版，保留归档，防止下一轮更新重建复核表时丢失。
    assert {o['original_text'] for o in merged['obsolete']} == {
        'Removed sentence.', 'Layer isolated text', 'Please walk to the old wooden bridge.'}


# ---- 6. ProjectUpdater 全链路：升级继承 / 取消回滚 / 失败回滚 ----

def test_project_updater_happy_path_cancel_and_rollback(tmp_path, monkeypatch):
    """完整更新继承旧译文、记录更新报告；取消和异常均回滚 DB 与 game/ 目录。"""
    pm = ProjectManager(str(tmp_path / 'projects'))
    logger = _RecorderLogger()
    sdk_dir = tmp_path / 'sdk'
    sdk_dir.mkdir()

    # 先创建 v1 项目并写入人工译文
    v1_src = _make_source_game(tmp_path / 'v1', script='label start:\n    "Keep me"\n    "Old only"\n')
    _make_fake_sdk(
        monkeypatch,
        tl_script=(
            'translate chinese start_1:\n    # "Keep me"\n    "Keep me"\n\n'
            'translate chinese start_2:\n    # "Old only"\n    "Old only"\n'
        ),
    )
    creator = ProjectCreator(pm, logger, get_sdk_path=lambda gd=None: str(sdk_dir))
    assert asyncio.run(creator.create('demo', str(v1_src), lambda p, t: None))['success']

    db = pm.open_project('demo')
    for d in db.get_all_dialogues():
        if d['original_text'] == 'Keep me':
            db.update_dialogue(d['id'], '保留我')
        elif d['original_text'] == 'Old only':
            db.update_dialogue(d['id'], '旧版独有')
    db.close()

    # v2 带官中：取消更新 -> 必须回滚并保留旧译文
    v2_cancel = _make_source_game(
        tmp_path / 'v2_cancel',
        script='label start:\n    "Changed"\n',
        tl_files={'schinese/script.rpy': 'translate chinese start_1:\n    "Changed"\n'},
    )
    updater = ProjectUpdater(pm, logger, get_sdk_path=lambda gd=None: str(sdk_dir))

    async def cancel_cb(n):
        return 'cancel'

    # 首个进度回调就取消时尚未打开库，不能清理上次会话的 WAL。
    wal = pm.project_dir('demo') / 'project.db-wal'
    assert not wal.exists()
    wal.write_bytes(b'untouched')
    def stop_before_open(value, stage):
        raise RuntimeError('取消更新')

    with pytest.raises(RuntimeError, match='取消更新'):
        asyncio.run(updater.update('demo', str(v2_cancel), stop_before_open))
    assert wal.read_bytes() == b'untouched'
    wal.unlink()

    def stop_backup(value, stage):
        if stage.startswith('正在备份当前项目... (') and value > .02:
            raise RuntimeError('中断备份')

    with pytest.raises(RuntimeError, match='中断备份'):
        asyncio.run(updater.update('demo', str(v2_cancel), stop_backup))
    assert not list((tmp_path / 'projects/demo').rglob('*.part'))
    db = pm.open_project('demo')
    assert {d['translated_text'] for d in db.get_all_dialogues()} == {'保留我', '旧版独有'}
    db.close()

    res_cancel = asyncio.run(updater.update(
        'demo', str(v2_cancel), lambda p, t: None, confirm_official_chinese=cancel_cb))
    assert res_cancel == {'cancelled': True}
    db = pm.open_project('demo')
    assert {d['original_text']: d['translated_text'] for d in db.get_all_dialogues()} == {
        'Keep me': '保留我', 'Old only': '旧版独有',
    }
    db.close()

    # v2 升级时 SDK 报错 -> 自动回滚，旧游戏文件与旧译文完好
    v2_src = _make_source_game(
        tmp_path / 'v2',
        script='label start:\n    "Keep me"\n    "New line"\n',
        tl_files={'schinese/script.rpy': 'translate chinese start_1:\n    "Keep me"\n'},
    )
    _make_fake_sdk(monkeypatch, tl_script='', results=[
        {'success': False, 'message': 'sdk boom', 'output': 'fatal'}])

    async def keep_cb(n):
        return 'keep'

    with pytest.raises(Exception, match='生成翻译文件失败'):
        asyncio.run(updater.update(
            'demo', str(v2_src), lambda p, t: None, confirm_official_chinese=keep_cb))
    db = pm.open_project('demo')
    assert {d['original_text']: d['translated_text'] for d in db.get_all_dialogues()} == {
        'Keep me': '保留我', 'Old only': '旧版独有',
    }
    db.close()
    assert 'Old only' in (pm.project_dir('demo') / 'game' / 'game' / 'script.rpy').read_text(encoding='utf-8')

    # v2 正常升级：继承 "Keep me"，新增 "New line"，"Old only" 进入 obsolete
    _make_fake_sdk(
        monkeypatch,
        tl_script=(
            'translate chinese start_1:\n    # "Keep me"\n    ""\n\n'
            'translate chinese start_2:\n    # "New line"\n    ""\n'
        ),
    )
    shell = pm.project_dir('demo') / 'app-shell'
    shell.mkdir()
    (shell / 'original').write_bytes(b'previous')

    def fail_after_shell(db):
        assert not shell.exists()
        db.set_meta('original_backup', 'changed')
        raise RuntimeError('after shell')

    with pytest.raises(RuntimeError, match='after shell'):
        asyncio.run(updater.update('demo', str(v2_src), lambda p, t: None,
                                   confirm_official_chinese=keep_cb, on_updated=fail_after_shell))
    assert (shell / 'original').read_bytes() == b'previous'
    db = pm.open_project('demo')
    assert db.get_meta('original_backup') != 'changed'
    assert {d['translated_text'] for d in db.get_all_dialogues()} == {'保留我', '旧版独有'}
    db.close()
    updated_flag = []
    report = asyncio.run(updater.update(
        'demo', str(v2_src), lambda p, t: None,
        confirm_official_chinese=keep_cb,
        on_updated=lambda d: updated_flag.append(d.set_meta('on_upd', '1')),
    ))
    assert report['success'] is True
    assert report['carried'] == 1
    assert report['new'] == 1
    assert report['obsolete'] == 1
    assert updated_flag == [None]
    assert not shell.exists()

    db = pm.open_project('demo')
    try:
        assert db.get_meta('on_upd') == '1'
        assert {d['original_text']: d['translated_text'] for d in db.get_all_dialogues()} == {
            'Keep me': '保留我', 'New line': '',
        }
        obs = db.get_obsolete()
        assert len(obs) == 1 and obs[0]['original_text'] == 'Old only'
    finally:
        db.close()
    # 成功后旧版备份目录已清理
    assert not list(pm.project_dir('demo').glob('game.bak-*'))


# ---- 7. 补充边界：tl 非目录项、rmtree 异常、模糊跨角色兜底、更新备份轮转与层保护 ----

def test_official_chinese_non_dir_and_rmtree_error(tmp_path, monkeypatch):
    """tl/ 下存在普通文件不影响检测/删除；rmtree 失败仅记告警不崩。"""
    logger = _RecorderLogger()
    tl_root = tmp_path / 'game' / 'tl'
    tl_root.mkdir(parents=True)
    (tl_root / 'README.txt').write_text('not a dir', encoding='utf-8')
    zh = tl_root / 'zh'
    zh.mkdir()
    (zh / 'a.rpy').write_text('# zh', encoding='utf-8')

    assert detect_official_chinese(tmp_path) == 1
    orig_rmtree = __import__('shutil').rmtree

    def _boom(path, *a, **k):
        raise OSError('locked')

    monkeypatch.setattr('services.project_creation.shutil.rmtree', _boom)
    remove_official_chinese(tmp_path, logger)
    assert any(lvl == 'warning' and '删除中文目录失败' in msg for lvl, msg in logger.events)
    monkeypatch.setattr('services.project_creation.shutil.rmtree', orig_rmtree)
    assert (tl_root / 'README.txt').exists()


def test_cleanup_conflicts_unreadable_auto_rpy(tmp_path):
    """含非法 UTF-8 字节的冲突 .rpy 记录告警并安全清理。"""
    logger = _RecorderLogger()
    scripts_dir = tmp_path / 'game' / 'scripts'
    scripts_dir.mkdir(parents=True)
    bad_rpy = scripts_dir / 'bad.rpy'
    bad_rpy.write_bytes(b'\xff\xfe\x00invalid')
    (scripts_dir / 'bad.py').write_text('# py', encoding='utf-8')

    cleanup_conflicts(tmp_path, logger)
    assert not bad_rpy.exists()
    assert any(lvl == 'warning' and 'bad.rpy' in msg for lvl, msg in logger.events)


def test_project_creator_returns_ambiguous_layer_selection(tmp_path, monkeypatch):
    """建项解析到多个不匹配目标层时返回 layer_selection 供人工确认，不静默择一。"""
    pm = ProjectManager(str(tmp_path / 'projects'))
    logger = _RecorderLogger()
    sdk_dir = tmp_path / 'sdk'
    sdk_dir.mkdir()
    src = _make_source_game(tmp_path / 'amb_game', script='label s:\n    "Hi"\n')
    _make_fake_sdk(
        monkeypatch,
        tl_script=(
            'translate Spanish s_1:\n    # "Hi"\n    "Hola"\n\n'
            'translate French s_1:\n    # "Hi"\n    "Salut"\n'
        ),
    )
    creator = ProjectCreator(pm, logger, get_sdk_path=lambda gd=None: str(sdk_dir))
    res = asyncio.run(creator.create('amb_proj', str(src), lambda p, t: None))
    assert res['success'] is True
    assert res['dialogues'] == 0
    assert res['layer_selection']['ambiguous'] is True


def test_merge_translations_strings_cross_char_fuzzy_and_legacy_empty_lang():
    """覆盖 strings 物理单元匹配、同角色池未命中回退全池、UI 模糊复核、旧空层兼容及已消费跳过。"""
    old_dlgs = [
        {'id': 1, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 's_a',
         'tl_block_occ': 0, 'tl_seq': 0, 'tl_unit_key': 'uk_dup', 'character': 'alice',
         'file_path': 'a.rpy', 'original_text': 'Meet me at the old harbor pier tonight.',
         'translated_text': '今晚在旧港口码头见。', 'is_translated': True},
        {'id': 2, 'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 's_b',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'bob',
         'file_path': 'a.rpy', 'original_text': 'Shared line',
         'translated_text': '共用台词', 'is_translated': True},
        {'id': 3, 'tl_language': '', 'tl_file': '', 'tl_identifier': '',
         'tl_block_occ': 0, 'tl_seq': 0, 'character': 'bob',
         'file_path': 'old.rpy', 'original_text': 'Legacy untranslated',
         'translated_text': '', 'is_translated': False},
    ]
    old_ui = [
        {'id': 10, 'tl_language': 'chinese', 'tl_file': 'ui.rpy', 'tl_identifier': 'strings',
         'tl_block_occ': 0, 'tl_seq': 0, 'file_path': 'ui.rpy',
         'original_text': 'Save Game', 'translated_text': '保存游戏', 'is_translated': True},
        {'id': 11, 'tl_language': 'chinese', 'tl_file': 'ui.rpy', 'tl_identifier': 'strings',
         'tl_block_occ': 0, 'tl_seq': 1, 'file_path': 'ui.rpy',
         'original_text': 'Return to the main title menu screen',
         'translated_text': '返回主标题菜单', 'is_translated': True},
    ]
    new_tl = {
        'layers': {'chinese': {}},
        'dialogues': [
            # 说话人从 alice 变为 bob：同角色池未命中后回退同层全池模糊匹配
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 's_x',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'bob',
             'file_path': 'a.rpy', 'original_text': 'Meet me at the old harbor pier tonight!',
             'translated_text': ''},
            # 同原文不同说话人，通过同层原文键命中
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 's_y',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'carol',
             'file_path': 'a.rpy', 'original_text': 'Shared line',
             'translated_text': ''},
            # 两侧均未译 -> still_untranslated
            {'tl_language': 'chinese', 'tl_file': 'a.rpy', 'tl_identifier': 's_z',
             'tl_block_occ': 0, 'tl_seq': 0, 'character': 'bob',
             'file_path': 'a.rpy', 'original_text': 'Legacy untranslated',
             'translated_text': ''},
        ],
        'ui_texts': [
            {'tl_language': 'chinese', 'tl_file': 'ui.rpy', 'tl_identifier': 'strings',
             'tl_block_occ': 0, 'tl_seq': 0, 'file_path': 'ui.rpy',
             'original_text': 'Save Game', 'translated_text': ''},
            {'tl_language': 'chinese', 'tl_file': 'ui.rpy', 'tl_identifier': 'strings',
             'tl_block_occ': 0, 'tl_seq': 1, 'file_path': 'ui.rpy',
             'original_text': 'Return to the main title menu screen?',
             'translated_text': ''},
        ],
    }
    merged = merge_translations(old_dlgs, old_ui, new_tl, old_layer_languages={'chinese'})
    assert merged['stats']['carried'] == 2  # Shared line + Save Game
    assert merged['stats']['edited'] == 2   # cross-char dialogue fuzzy + UI fuzzy
    assert merged['stats']['still_untranslated'] == 1
    assert merged['stats']['obsolete'] == 0


def test_project_updater_backup_rotation_delete_tl_and_layer_guards(tmp_path, monkeypatch):
    """覆盖备份只留 3 份、更新选择删除官中、SDK 未生成 tl 目录、新版多层歧义与缺少项目 DB。"""
    pm = ProjectManager(str(tmp_path / 'projects'))
    logger = _RecorderLogger()
    sdk_dir = tmp_path / 'sdk'
    sdk_dir.mkdir()
    updater = ProjectUpdater(pm, logger, get_sdk_path=lambda gd=None: str(sdk_dir))

    # 项目不存在 -> 报错且不破坏任何目录
    with pytest.raises(RuntimeError, match='项目数据库不存在'):
        asyncio.run(updater.update('missing_proj', str(tmp_path), lambda p, t: None))

    v1 = _make_source_game(tmp_path / 'v1', script='label s:\n    "Hi"\n')
    _make_fake_sdk(monkeypatch, tl_script='translate chinese s_1:\n    # "Hi"\n    ""\n')
    creator = ProjectCreator(pm, logger, get_sdk_path=lambda gd=None: str(sdk_dir))
    assert asyncio.run(creator.create('rot', str(v1), lambda p, t: None))['success']

    # 预置 4 份历史备份 -> 更新后只保留最近 3 份
    bdir = pm.project_dir('rot') / 'backups'
    bdir.mkdir(exist_ok=True)
    for i in range(4):
        f = bdir / f'project-2020010{i}-000000.db'
        f.write_bytes(b'old')

    v2_del = _make_source_game(
        tmp_path / 'v2_del',
        script='label s:\n    "Hi"\n',
        tl_files={'schinese/s.rpy': 'translate chinese s_1:\n    "嗨"\n'},
    )

    async def del_cb(n):
        return True  # 旧布尔 True -> delete

    res = asyncio.run(updater.update(
        'rot', str(v2_del), lambda p, t: None, confirm_official_chinese=del_cb))
    assert res['success'] is True
    assert len(list(bdir.glob('project-*.db'))) == 3

    # SDK 报错/返回后 tl/chinese 目录被删 -> 抛 RuntimeError 并回滚
    class NoDirSDK:
        def __init__(self, *a): pass
        def generate_translations(self, game_dir, language, cancel_event=None):
            return {'success': True, 'message': 'ok', 'output': ''}
    monkeypatch.setattr('sdk_manager.SDKManager', NoDirSDK, raising=True)
    monkeypatch.setattr('services.project_update.generate_tl_templates',
                        lambda *a, **k: asyncio.sleep(0))
    with pytest.raises(RuntimeError, match='未生成翻译模板目录'):
        asyncio.run(updater.update('rot', str(v1), lambda p, t: None))

    # 新版出现多个不匹配目标层 -> 抛 ValueError 并回滚
    monkeypatch.undo()
    _make_fake_sdk(
        monkeypatch,
        tl_script=(
            'translate Spanish s_1:\n    # "Hi"\n    "Hola"\n\n'
            'translate French s_1:\n    # "Hi"\n    "Salut"\n'
        ),
    )
    with pytest.raises(ValueError, match='无法确定新版活动翻译层'):
        asyncio.run(updater.update('rot', str(v1), lambda p, t: None))


def test_screen_python_repaired_before_quarantine(tmp_path, monkeypatch):
    work = _make_source_game(tmp_path, script='label s:\n    "Hi"\n')
    rel = 'game/screen.rpy'
    path = work / rel
    original = b'screen example():\r\n    $        \r\n        a = [\r\n            1,\r\n        ]\r\n    $ b = 2\r\n'
    path.write_bytes(original)
    path.with_suffix('.rpyc.orig').write_bytes(b'original')
    _make_fake_sdk(monkeypatch, tl_script='translate chinese s_1:\n    "Hi"\n', results=[
        {'success': False, 'message': 'rc 1', 'output':
         f'File "{rel}", line 3: Line is indented, but the preceding one-line python statement does not expect a block.'},
        {'success': True, 'message': 'ok', 'output': ''},
    ])

    async def rie(fn, *args):
        return fn(*args)

    result = asyncio.run(generate_tl_templates('sdk', work, [rel], None, _RecorderLogger(), lambda *a: None, rie))
    assert result == []
    assert path.read_bytes() == original.replace(b'$        ', b'python:')
    assert path.with_suffix('.rpyc.orig').read_bytes() == b'original'
    assert not path.with_suffix('.rpy.broken').exists()


def test_screen_repair_short_indent_and_scope(tmp_path):
    import re
    from services.project_creation import _repair_screen_blocks
    game = tmp_path / 'game'
    game.mkdir()
    original = (b'screen sample():\n    $  \n  values = [\n  1,\n  2,\n  ]\n\n'
                b'    frame:\n        text "OK"\n')
    for name in ('ui.rpy', 'native.rpy'):
        (game / name).write_bytes(original)
    bad = game / 'bad.rpy'
    bad.write_bytes(original.replace(b'  ]', b'  ,'))
    single = game / 'single.rpy'
    single.write_bytes(original.replace(b'$  ', b'$ a = 1'))
    errors = [re.match(r'(.+):(\d+):(.*)', 'game/' + name + ':3: Indentation mismatch.')
              for name in ['ui.rpy', 'native.rpy', 'bad.rpy', 'single.rpy']]
    assert _repair_screen_blocks(tmp_path, errors, {'game/ui.rpy', 'game/bad.rpy', 'game/single.rpy'}) == 1
    result = (game / 'ui.rpy').read_bytes()
    assert b'    python:\n        values = [' in result
    assert result.endswith(b'    frame:\n        text "OK"\n')
    assert (game / 'native.rpy').read_bytes() == original
    assert bad.read_bytes() == original.replace(b'  ]', b'  ,')
    assert single.read_bytes() == original.replace(b'$  ', b'$ a = 1')


def test_no_script_or_path_in_sdk_error_log(tmp_path, monkeypatch):
    work = _make_source_game(tmp_path, script='label start:\n    return\n')
    _make_fake_sdk(monkeypatch, tl_script='', results=[{
        'success': False, 'message': 'rc 1',
        'output': 'private-script-content\nException: Could not load file C:\\private\\title.rpyc.'}])
    logger = _RecorderLogger()

    async def rie(fn, *args):
        return fn(*args)

    with pytest.raises(Exception, match='无法读取编译脚本') as error:
        asyncio.run(generate_tl_templates('sdk', work, [], None, logger, lambda *a: None, rie))
    assert 'private' not in str(error.value)
    assert 'private' not in str(logger.events)


def test_screen_repairs_do_not_consume_quarantine_budget(tmp_path, monkeypatch):
    work = _make_source_game(tmp_path, script='label start:\n    return\n')
    scripts = [f'game/screen{i}.rpy' for i in range(6)]
    results = []
    for rel in scripts:
        (work / rel).write_bytes(b'screen probe():\n    $     \n        x = 0\n')
        results.append({'success': False, 'message': 'rc 1', 'output':
                        f'File "{rel}", line 3: preceding one-line python statement does not expect a block.'})
    results.append({'success': True, 'message': 'ok', 'output': ''})
    _make_fake_sdk(monkeypatch, tl_script='translate chinese s_1:\n    "Hi"\n', results=results)

    async def rie(fn, *args):
        return fn(*args)

    result = asyncio.run(generate_tl_templates('sdk', work, scripts, None, _RecorderLogger(), lambda *a: None, rie))
    assert not result
    assert all(b'python:' in (work / name).read_bytes() for name in scripts)


@pytest.mark.parametrize('body', [
    b'values = [\n"literal ]", # )\n\n"two",\n]\n',
    b'  values = {"key": (\n  "a",\n  "b")}\n',
    b'    values = (\n  1,\n  2)\n',
])
@pytest.mark.parametrize('newline', [b'\n', b'\r\n'])
def test_screen_assignment_containers(tmp_path, body, newline):
    from services.project_creation import _repair_screen_blocks

    path = tmp_path / 'game' / 'nested' / 'probe.rpy'
    path.parent.mkdir(parents=True)
    script = b'screen sample():\n    $  \n\n' + body + b'    text "End"\n'
    path.write_bytes(script.replace(b'\n', newline))
    errors = [(None, 'game\\nested\\probe.rpy', '4', 'Indentation mismatch.')] * 2
    generated = {'game/nested/probe.rpy'}
    assert _repair_screen_blocks(tmp_path, errors, generated) == 1
    updated = path.read_bytes()
    assert b'    python:' + newline + newline + b'        values =' in updated
    assert updated.endswith(b'    text "End"' + newline)
    assert updated.count(newline) == script.count(b'\n')
    assert _repair_screen_blocks(tmp_path, errors, generated) == 0


@pytest.mark.parametrize('body', [
    b'  text "label"\n', b'  v = [1, 2}\n', b'  v = [1]; other = 2\n',
    b'  v = ["""multi\nline"""]\n', b'  v = [1]\n        action Return()\n',
    b'  v = [1,\n', b'  v = [\xff]\n', b'\n', b'  v = [1] \\\n',
])
def test_screen_ambiguous_assignment_not_rewritten(tmp_path, body):
    from services.project_creation import _repair_screen_blocks

    path = tmp_path / 'game' / 'ui.rpy'
    path.parent.mkdir()
    script = b'screen demo():\n    $\n' + body
    path.write_bytes(script)
    errors = [(None, 'game/ui.rpy', '3', 'Indentation mismatch.')]
    assert not _repair_screen_blocks(tmp_path, errors, {'game/ui.rpy'})
    assert path.read_bytes() == script


def test_screen_invalid_locations_and_sibling_preservation(tmp_path):
    from services.project_creation import _repair_screen_blocks

    path = tmp_path / 'game' / 'ui.rpy'
    path.parent.mkdir()
    source = b'\n\ntext "UI"\n    $\n    a = [1]\n'
    path.write_bytes(source)
    errors = [(None, rel, line, 'Indentation mismatch.') for rel, line in [
        ('game/ui.rpy', '0'), ('game/ui.rpy', '1'), ('game/ui.rpy', '3'), ('game/ui.rpy', '100'),
        ('game/missing.rpy', '2'), ('game/../external.rpy', '5')]]
    errors.append((None, 'game/ui.rpy', '5', 'Something else'))
    (tmp_path / 'external.rpy').write_bytes(source)
    assert not _repair_screen_blocks(tmp_path, errors, {e[1] for e in errors})
    assert path.read_bytes() == (tmp_path / 'external.rpy').read_bytes() == source
