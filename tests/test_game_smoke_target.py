"""scripts/game_smoke.py 目标语言与合成字体校验单测（不启动游戏、不读本机字体）。"""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
for p in (str(SCRIPTS), str(ROOT / 'src')):
    if p not in sys.path:
        sys.path.insert(0, p)

import game_smoke  # noqa: E402
from services.translation_targets import DEFAULT, resolve  # noqa: E402


def _write_synthetic_export(play_dir: Path, target, *, layer=None, pref_layer=None,
                            extra_dir=None, float_layer=None):
    tl_dir = play_dir / 'game' / 'tl' / target.directory
    tl_dir.mkdir(parents=True, exist_ok=True)
    actual_layer = target.layer if layer is None else layer
    actual_pref = target.layer if pref_layer is None else pref_layer
    (tl_dir / 'script.rpy').write_text(
        f'translate {actual_layer} start_1:\n'
        f'    "港口一"\n'
        f'init -10 python:\n'
        f'    _preferences.language = "{actual_pref}"\n',
        encoding='utf-8',
    )
    if extra_dir:
        other = play_dir / 'game' / 'tl' / extra_dir
        other.mkdir(parents=True, exist_ok=True)
        (other / 'script.rpy').write_text(f'translate {extra_dir} strings:\n', encoding='utf-8')
    if float_layer is not None:
        (tl_dir / 'zz_rt_language.rpy').write_text(
            f'textbutton "T" action Language("{float_layer}")\n',
            encoding='utf-8',
        )


def test_smoke_matrix_uses_all_native_labels(tmp_path, monkeypatch):
    from services.translation_targets import TARGETS
    calls = []

    def check(sdk, root, expected):
        calls.append(sdk.name)
        assert len(expected) == 82
        script = (root / 'game/script.rpy').read_text('utf8')
        for index, target in enumerate(TARGETS.values()):
            table = root / 'game/tl' / target.directory / 'zz_embedded.rpy'
            source = table.read_text('utf8')
            assert f'translate {target.layer} strings:' in source
            assert expected[2 * index] == target.native + ' 0123 [slot] !'
            assert expected[2 * index] in source
            assert expected[2 * index + 1] == 'Probe 0123 [slot] !'
            assert f"'{target.layer}', None" in script

    monkeypatch.setattr(game_smoke, 'play', check)
    game_smoke.verify_language_matrix(tmp_path, tmp_path / 'sdk')
    assert calls == ['sdk']


def test_parse_args_defaults_and_custom_target(tmp_path):
    default_args = game_smoke.parse_args(['--sdk', '8.5.3'])
    assert default_args.target_locale == DEFAULT == 'zh-Hans'
    assert default_args.font is None

    fake_font = tmp_path / 'synth.ttf'
    fake_font.write_bytes(b'synthetic-font-bytes')
    custom_args = game_smoke.parse_args([
        '--sdk', '8.5.3',
        '--target-locale', 'ja',
        '--font', str(fake_font),
    ])
    assert custom_args.target_locale == 'ja'
    assert custom_args.font == fake_font.resolve()


def test_unknown_target_locale_rejected():
    with pytest.raises(ValueError, match='不支持'):
        resolve('xx-unknown')


def test_make_game_and_create_payload():
    zh = resolve('zh-Hans')
    ja = resolve('ja')
    hant = resolve('zh-Hant')
    ar = resolve('ar')

    assert game_smoke.GAME == game_smoke.make_game(zh)
    assert 'renpy.game.preferences.language = "chinese"' in game_smoke.GAME
    assert 'renpy.game.preferences.language = "japanese"' in game_smoke.make_game(ja)
    assert 'renpy.game.preferences.language = "tchinese"' in game_smoke.make_game(hant)
    assert 'renpy.game.preferences.language = "arabic"' in game_smoke.make_game(ar)

    payload = game_smoke.build_create_payload(Path('/tmp/synth-game'), ja)
    assert payload['target_locale'] == 'ja'
    assert payload['backup'] is False
    assert payload['name'] == 'probe'


def test_install_font_custom_and_sdk_fallback(tmp_path):
    home = tmp_path / 'home'
    home.mkdir()
    fake_font = tmp_path / 'custom-synth.ttf'
    fake_font.write_bytes(b'custom-synth')

    # 指定合成字体时不读取 SDK 目录
    dest = game_smoke.install_font(home, tmp_path / 'nonexistent-sdk', '8.5.3', font=fake_font)
    assert dest == home / 'fonts' / 'custom-synth.ttf'
    assert dest.read_bytes() == b'custom-synth'

    # 未指定合成字体时保持既有 SDK 字体路径（使用临时伪造 SDK 目录）
    for version, rel in [('7.4.11', 'launcher/game/fonts'), ('8.5.3', 'sdk-fonts')]:
        sub_home = tmp_path / f'home-{version}'
        sub_sdk = tmp_path / f'sdk-{version}'
        src_font = sub_sdk / rel / 'SourceHanSansLite.ttf'
        src_font.parent.mkdir(parents=True)
        src_font.write_bytes(f'sdk-{version}'.encode())
        copied = game_smoke.install_font(sub_home, sub_sdk, version)
        assert copied == sub_home / 'fonts' / 'SourceHanSansLite.ttf'
        assert copied.read_bytes() == f'sdk-{version}'.encode()

    with pytest.raises(FileNotFoundError):
        game_smoke.install_font(home, tmp_path, '8.5.3', font=tmp_path / 'missing.ttf')


@pytest.mark.parametrize('locale', ['zh-Hans', 'zh-Hant', 'ja'])
def test_verify_export_accepts_matching_target(tmp_path, locale):
    target = resolve(locale)
    play_dir = tmp_path / locale
    _write_synthetic_export(play_dir, target, float_layer=target.layer)
    game_smoke.verify_export(play_dir, target, language_switch='default')
    game_smoke.verify_export(play_dir, target, language_switch='float')


def test_verify_export_rejects_mismatches(tmp_path):
    ja = resolve('ja')

    missing_dir = tmp_path / 'missing'
    _write_synthetic_export(missing_dir, resolve('zh-Hans'))
    with pytest.raises(AssertionError, match='缺少目标目录'):
        game_smoke.verify_export(missing_dir, ja)

    extra_dir = tmp_path / 'extra'
    _write_synthetic_export(extra_dir, ja, extra_dir='chinese')
    with pytest.raises(AssertionError, match='非目标语言目录'):
        game_smoke.verify_export(extra_dir, ja)

    wrong_layer = tmp_path / 'wrong-layer'
    _write_synthetic_export(wrong_layer, ja, layer='chinese')
    with pytest.raises(AssertionError, match='导出层与目标语言不一致'):
        game_smoke.verify_export(wrong_layer, ja)

    wrong_pref = tmp_path / 'wrong-pref'
    _write_synthetic_export(wrong_pref, ja, pref_layer='chinese')
    with pytest.raises(AssertionError, match='未找到默认语言设置'):
        game_smoke.verify_export(wrong_pref, ja)

    missing_float = tmp_path / 'missing-float'
    _write_synthetic_export(missing_float, ja)
    with pytest.raises(AssertionError, match='缺少浮标切换文件'):
        game_smoke.verify_export(missing_float, ja, language_switch='float')

    wrong_float = tmp_path / 'wrong-float'
    _write_synthetic_export(wrong_float, ja, float_layer='chinese')
    with pytest.raises(AssertionError, match='浮标未切换到目标层'):
        game_smoke.verify_export(wrong_float, ja, language_switch='float')
