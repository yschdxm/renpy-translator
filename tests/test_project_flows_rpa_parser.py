"""P0 真实流程测试：RPA 解包与 Ren'Py 脚本解析的数据安全与边界分支。"""
import io
import pickle
import struct
import threading
import zlib
from pathlib import Path

import pytest

from renpy_parser import RenpyParser, ParseCancelled
from rpa_extractor import RPAExtractor, classify_rpa, extract_game_scripts, is_script_entry


# ---- RPA 合成构造辅助 ----

def _build_rpa(path: Path, entries: dict, *, version: str = 'RPA-3.0',
               key: int = 0x42424242, compress: bool = True,
               encrypt_index: bool = False, raw_index: bytes | None = None) -> Path:
    """按真实 RPA-1.0 / 2.0 / 3.0 格式构造可解包的二进制归档。"""
    buf = io.BytesIO()
    if version == 'RPA-3.0':
        header_tpl = f'RPA-3.0 {{offset:016x}} {key:08x}\n'
    elif version == 'RPA-2.0':
        header_tpl = 'RPA-2.0 {offset:016x}\n'
        key = 0
    else:
        header_tpl = 'RPA-1.0 {offset:016x}\n'
        key = 0
    # 预留固定宽度文件头
    header_len = len(header_tpl.format(offset=0).encode('utf-8'))
    buf.write(b'\x00' * header_len)

    index = {}
    for name, spec in entries.items():
        if isinstance(spec, bytes):
            data, prefix, wrapped = spec, b'', False
        else:
            data = spec['data']
            prefix = spec.get('prefix', b'')
            wrapped = spec.get('wrapped', False)
        offset = buf.tell()
        buf.write(data)
        enc_off = offset ^ key if key else offset
        enc_len = len(data) ^ key if key else len(data)
        if spec.get('int_prefix') if isinstance(spec, dict) else False:
            entry_tuple = (enc_off, enc_len, 0)
        elif spec.get('short') if isinstance(spec, dict) else False:
            entry_tuple = (enc_off,)
        elif spec.get('non_seq') if isinstance(spec, dict) else False:
            entry_tuple = 'bad-info'
        else:
            entry_tuple = (enc_off, enc_len, prefix)
        index[name] = [entry_tuple] if wrapped else entry_tuple

    index_offset = buf.tell()
    if raw_index is not None:
        index_bytes = raw_index
    else:
        payload = pickle.dumps(index)
        if compress:
            payload = zlib.compress(payload)
        if encrypt_index and key:
            key_bytes = struct.pack('<I', key)
            payload = bytes(b ^ key_bytes[i % 4] for i, b in enumerate(payload))
        index_bytes = payload
    buf.write(index_bytes)

    buf.seek(0)
    buf.write(header_tpl.format(offset=index_offset).encode('utf-8'))
    path.write_bytes(buf.getvalue())
    return path


# ---- 1. RPA 分类与提取 ----

def test_rpa_classify_and_script_entry():
    assert is_script_entry('scripts/intro.RPY') is True
    assert is_script_entry(r'scripts\helper_ren.py') is True
    assert is_script_entry('images/bg.png') is False
    assert classify_rpa(['a.rpy', 'b.rpyc']) == 'scripts'
    assert classify_rpa(['images/bg.png', 'audio/bgm.ogg']) == 'assets'
    assert classify_rpa(['script.rpy', 'images/bg.png']) == 'mixed'


def test_rpa_extract_v3_variants_and_blocks_traversal(tmp_path):
    """RPA-3.0：支持压缩/bytes 文件名/prefix/list 包装，并拒绝 ../ 与绝对路径穿越。"""
    rpa = _build_rpa(
        tmp_path / 'game.rpa',
        {
            b'scripts/intro.rpy': {
                'data': b'label start:\n    "Hi"\n',
                'prefix': b'# hdr\n',
                'wrapped': True,
            },
            'scripts/int_prefix.rpy': {
                'data': b'label next:\n    "Next"\n',
                'int_prefix': True,
            },
            'scripts/short.rpy': {'data': b'x', 'short': True},
            'scripts/bad_info.rpy': {'data': b'x', 'non_seq': True},
            'images/bg.png': b'PNGDATA',
            '../evil.rpy': b'outside',
        },
        version='RPA-3.0',
        key=0x13579BDF,
    )
    out = tmp_path / 'out'
    ext = RPAExtractor()

    files = ext.list_files(str(rpa))
    assert 'scripts/intro.rpy' in files
    assert 'images/bg.png' in files

    # only 过滤跳过图片；坏条目与 ../ 路径穿越被安全跳过
    extracted = ext.extract_rpa(str(rpa), str(out), only=is_script_entry)
    assert {'scripts/intro.rpy', 'scripts/int_prefix.rpy'}.issubset(extracted.keys())
    assert '../evil.rpy' not in extracted
    assert (out / 'scripts' / 'intro.rpy').read_bytes().startswith(b'# hdr\nlabel start:')
    assert not (out / 'images' / 'bg.png').exists()
    assert not (tmp_path / 'evil.rpy').exists()

    # read_entry 单条读取 + ../ 穿越拦截 + 缺失/异常条目
    assert ext.read_entry(str(rpa), 'scripts/intro.rpy').startswith(b'# hdr\n')
    assert ext.read_entry(str(rpa), 'scripts/int_prefix.rpy') == b'label next:\n    "Next"\n'
    assert ext.read_entry(str(rpa), '../evil.rpy') is None
    assert ext.read_entry(str(rpa), 'missing.rpy') is None
    assert ext.read_entry(str(rpa), 'scripts/short.rpy') is None
    assert ext.read_entry(str(rpa), 'scripts/bad_info.rpy') is None


def test_archive_names_are_relative_on_all_platforms(tmp_path):
    # 只读索引，不尝试向绝对地址提取文件。
    ext = RPAExtractor()
    archive = _build_rpa(tmp_path / 'names.rpa', {'/chapter.rpy': b'chapter'}, version='RPA-2.0')
    assert ext.read_entry(str(archive), '/chapter.rpy') is None


def test_rpa_v2_v1_encrypted_index_and_default_outdir(tmp_path):
    """覆盖 RPA-2.0、RPA-1.0、XOR 加密索引及未传 output_dir 时的默认目录。"""
    ext = RPAExtractor()

    # RPA-2.0 未压缩索引
    rpa2 = _build_rpa(
        tmp_path / 'v2.rpa',
        {'chapter1.rpy': b'e "Hello v2"\n'},
        version='RPA-2.0',
        compress=False,
    )
    extracted2 = ext.extract_rpa(str(rpa2))
    assert extracted2 == {'chapter1.rpy': b'e "Hello v2"\n'}
    assert (tmp_path / 'v2' / 'chapter1.rpy').read_bytes() == b'e "Hello v2"\n'
    assert ext.read_entry(str(rpa2), 'chapter1.rpy') == b'e "Hello v2"\n'
    assert ext.list_files(str(rpa2)) == ['chapter1.rpy']

    # RPA-1.0
    rpa1 = _build_rpa(
        tmp_path / 'v1.rpa',
        {'old.rpy': b'"Old"\n'},
        version='RPA-1.0',
        compress=True,
    )
    assert ext.extract_rpa(str(rpa1), str(tmp_path / 'out1')) == {'old.rpy': b'"Old"\n'}
    assert ext.read_entry(str(rpa1), 'old.rpy') == b'"Old"\n'
    assert ext.list_files(str(rpa1)) == ['old.rpy']

    # RPA-3.0 加密索引（先 XOR 解密再 zlib 解压）
    rpa3_enc = _build_rpa(
        tmp_path / 'v3enc.rpa',
        {'enc.rpy': b'"Secret"\n'},
        version='RPA-3.0',
        key=0x01020304,
        compress=True,
        encrypt_index=True,
    )
    assert ext.list_files(str(rpa3_enc)) == ['enc.rpy']
    assert ext.read_entry(str(rpa3_enc), 'enc.rpy') == b'"Secret"\n'
    assert ext.extract_rpa(str(rpa3_enc), str(tmp_path / 'out_enc')) == {'enc.rpy': b'"Secret"\n'}


def test_rpa_errors_and_corrupt_index_fallback(tmp_path):
    """不支持的版本抛 ValueError；损坏索引安全返回空/None，不崩溃。"""
    ext = RPAExtractor()
    bad_ver = tmp_path / 'bad.rpa'
    bad_ver.write_bytes(b'RPA-9.9 00000010\n')
    with pytest.raises(ValueError, match='不支持的RPA版本'):
        ext.extract_rpa(str(bad_ver), str(tmp_path / 'o'))
    with pytest.raises(ValueError, match='不支持的RPA版本'):
        ext.read_entry(str(bad_ver), 'a.rpy')
    with pytest.raises(ValueError, match='不支持的RPA版本'):
        ext.list_files(str(bad_ver))

    # 加密且损坏的索引：decrypt + decompress 均失败
    corrupt_v3 = _build_rpa(
        tmp_path / 'corrupt_v3.rpa', {}, version='RPA-3.0',
        key=0x12345678, raw_index=b'not-zlib-and-not-pickle')
    assert ext.read_entry(str(corrupt_v3), 'a.rpy') is None
    assert ext.list_files(str(corrupt_v3)) == []
    assert ext.extract_rpa(str(corrupt_v3), str(tmp_path / 'oc')) == {}

    # 无 key 损坏索引：list_files 返回 []，extract_rpa 走简单解析回退
    corrupt_v2 = _build_rpa(
        tmp_path / 'corrupt_v2.rpa', {}, version='RPA-2.0',
        raw_index=b'scripts/demo.rpy 12345 128\n')
    assert ext.list_files(str(corrupt_v2)) == []
    # _parse_index_simple 提取出文件名但偏移越界 -> 读出空字节仍不崩
    assert ext.read_entry(str(corrupt_v2), 'missing.rpy') is None

    # 非 dict 索引
    non_dict = _build_rpa(
        tmp_path / 'nondict.rpa', {}, version='RPA-2.0',
        raw_index=zlib.compress(pickle.dumps([1, 2, 3])))
    assert ext.read_entry(str(non_dict), 'a.rpy') is None

    # _decompress_index: 带头 zlib / raw deflate / 损坏回退
    sample = b'hello rpa index data'
    assert ext._decompress_index(zlib.compress(sample)) == sample
    raw_deflate = zlib.compress(sample)[2:-4]
    assert ext._decompress_index(raw_deflate) == sample
    assert ext._decompress_index(b'garbage') == b'garbage'


def test_extract_game_scripts_helper(tmp_path):
    """extract_game_scripts 扫描根与 game/，无包返回空串，坏包不中断好包。"""
    empty = tmp_path / 'empty'
    empty.mkdir()
    assert extract_game_scripts(str(empty)) == ''

    game = tmp_path / 'game_proj'
    (game / 'game').mkdir(parents=True)
    _build_rpa(game / 'game' / 'scripts.rpa', {'a.rpy': b'"A"\n'}, version='RPA-2.0')
    (game / 'game' / 'broken.rpa').write_bytes(b'BAD-HEADER 0\n')

    out_dir = extract_game_scripts(str(game))
    assert Path(out_dir).is_dir()
    assert (Path(out_dir) / 'a.rpy').read_bytes() == b'"A"\n'


# ---- 2. Ren'Py 脚本解析器 ----

def test_parser_characters_precedence_and_exclusions():
    """单元测试文件被排除；character.e 优先于 define e；支持工厂与无名主角。"""
    parser = RenpyParser()
    assert parser.extract_characters('mc = MainCharacter(home, name)', 'game/unit_test_mc.rpy') == []
    assert parser.extract_characters('define t = Character("Test")', 'tests/integration_test_x.rpy') == []

    script = '''
define e = Character("Eileen")
define character.e = Character("Eileen Store")
define narr = Character(None)
lily = create_random_person(name = "Lily", age = 20)
mc = MainCharacter(bedroom, player_name)
'''
    chars = parser.extract_characters(script, 'game/chars.rpy')
    vars_found = {c.variable: c.name for c in chars}
    assert vars_found['e'] == 'Eileen Store'
    assert vars_found['lily'] == 'Lily'
    assert vars_found['mc'] == ''
    assert 'narr' not in vars_found


def test_parser_dialogue_filters_placeholders_and_code():
    """过滤占位符/Function(/Preference(/style_，但保留带标签正文与引号说话人。"""
    parser = RenpyParser()
    script = '''
label intro:
    # comment
    "Janitor" "Clean the hall."
    character.e "Namespace speaker."
    e "[player_name]"
    e "{nw}"
    e "{i}Actual line{/i}"
    e "{b}123{/b}"
    e "Function(foo)"
    e "Preference('display', 'fullscreen')"
    e "style_normal_button"
    e "The style_ of the dress is nice."
    text_style "Not dialogue"
    e ""
'''
    dlgs = parser.extract_dialogue(script, 'game/script.rpy')
    texts = [(d.character, d.original_text, d.label) for d in dlgs]
    assert ('Janitor', 'Clean the hall.', 'intro') in texts
    assert ('e', 'Namespace speaker.', 'intro') in texts
    assert ('e', '{i}Actual line{/i}', 'intro') in texts
    assert ('e', 'The style_ of the dress is nice.', 'intro') in texts
    # 被拦下的条目不应出现
    only_texts = {d.original_text for d in dlgs}
    for blocked in ('[player_name]', '{nw}', '{b}123{/b}', 'Function(foo)',
                    "Preference('display', 'fullscreen')", 'style_normal_button',
                    'Not dialogue', ''):
        assert blocked not in only_texts
    assert 'Janitor' in parser._quoted_speakers


def test_parser_parse_file_gbk_and_config_ui(tmp_path):
    """GBK 文件回退读取不报错；screens.rpy 只提取 UI 文本不提取对话。"""
    screens = tmp_path / 'screens.rpy'
    screens.write_bytes(
        '# 注释\nscreen main_menu():\n    text "Start Game"\n    tooltip "Begin"\n    text "$code"\n'.encode('gbk')
    )
    parser = RenpyParser()
    res = parser.parse_file(str(screens))
    assert res['dialogues'] == []
    ui_texts = {u.original_text for u in res['ui_texts']}
    assert 'Start Game' in ui_texts
    assert 'Begin' in ui_texts
    assert '$code' not in ui_texts


def test_parser_parse_directory_rpa_work_dir_ren_py_and_cancel(tmp_path):
    """parse_directory 覆盖：纯资源包跳过、脚本包解包、损坏包告警、work_dir 去重、_ren.py、进度回调与取消。"""
    game = tmp_path / 'proj'
    gdir = game / 'game'
    gdir.mkdir(parents=True)
    # 排除目录不应被扫描
    (gdir / 'tl' / 'chinese').mkdir(parents=True)
    (gdir / 'tl' / 'chinese' / 'skip.rpy').write_text('"Skip me"\n', encoding='utf-8')
    # 常规脚本与 _ren.py
    (gdir / 'a_script.rpy').write_text('label s:\n    "From game"\n', encoding='utf-8')
    (gdir / 'defs_ren.py').write_text('hero = Character("Hero")\n', encoding='utf-8')
    # 纯资源包（保持不解包）、纯脚本包（只解脚本）、混合包（整包解）、坏包（告警后继续）
    _build_rpa(gdir / 'assets.rpa', {'images/logo.png': b'PNG'}, version='RPA-2.0')
    _build_rpa(gdir / 'scripts.rpa', {'from_rpa.rpy': b'"From RPA"\n'}, version='RPA-2.0')
    _build_rpa(gdir / 'mixed.rpa', {'from_mix.rpy': b'"From MIX"\n', 'images/x.png': b'IMG'}, version='RPA-2.0')
    (gdir / 'corrupt.rpa').write_bytes(b'BAD-RPA 0\n')

    # work_dir 覆盖同名文件，不重复扫描
    work = tmp_path / 'work'
    (work / 'game').mkdir(parents=True)
    (work / 'game' / 'a_script.rpy').write_text('label s:\n    "From work"\n', encoding='utf-8')
    (work / 'game' / 'defs_ren.py').write_text('hero = Character("Hero Work")\n', encoding='utf-8')

    ticks = []
    parser = RenpyParser()
    res = parser.parse_directory(
        str(game),
        include_ui=True,
        extract_rpa=True,
        work_dir=str(work),
        progress_cb=lambda done, total, path: ticks.append((done, total, Path(path).name)),
    )
    texts = {d.original_text for d in res['dialogues']}
    assert 'From work' in texts
    assert 'From game' not in texts
    assert 'From RPA' in texts
    assert 'From MIX' in texts
    assert 'Skip me' not in texts
    # assets.rpa 的图片未被解包；mixed.rpa 整包解包
    assert not (gdir / 'images' / 'logo.png').exists()
    assert (gdir / 'images' / 'x.png').exists()
    assert res['extracted_rpa'] == 2
    assert any(c.variable == 'hero' and c.name == 'Hero Work' for c in res['characters'])
    assert len(ticks) == res['total_files'] + 1  # rpy + _ren.py

    # 取消事件置位后抛 ParseCancelled
    ev = threading.Event()
    ev.set()
    with pytest.raises(ParseCancelled):
        parser.parse_directory(str(game), extract_rpa=False, work_dir=str(work), cancel=ev)


def test_parser_locate_ui_string_contexts_and_unescape(tmp_path):
    """回扫源码定位 screen/label/menu 出处，并正确反转义 Ren'Py 字符串。"""
    assert RenpyParser._unescape_renpy(r'a\nb\tc\"d\\e\q') == 'a\nb\tc"d\\e\\q'

    gdir = tmp_path / 'game'
    gdir.mkdir()
    (gdir / 'tl').mkdir()
    (gdir / 'tl' / 'ignored.rpy').write_text('text _("Ignored")\n', encoding='utf-8')
    (gdir / 'ui.rpy').write_text(
        'screen prefs():\n'
        '    textbutton _("Save Game")\n'
        '    tooltip "Save progress"\n'
        '\n'
        'label opening:\n'
        '    menu "Choose path":\n'
        '        "Go north":\n'
        '            pass\n'
        '    $ x = _("Line\\nBreak")\n'
        'text _("Top Level")\n',
        encoding='utf-8',
    )
    parser = RenpyParser()
    hints = parser.locate_ui_string_contexts(str(tmp_path))
    assert hints['Save Game'] == 'prefs界面·按钮'
    assert hints['Save progress'] == 'prefs界面·提示'
    assert hints['Choose path'] == '场景菜单·菜单标题'
    assert hints['Go north'] == 'menu选项'
    assert hints['Line\nBreak'] == 'opening场景·文本'
    assert hints['Top Level'] == '界面文本'
    assert 'Ignored' not in hints
