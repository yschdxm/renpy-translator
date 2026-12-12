"""pick_sdk 三级匹配：精确 x.y.z → 同大版本最新 → ''。"""
from sdk_manager import DEFAULT_SDK_7, DEFAULT_SDK_8, pick_sdk, plan_sdk

INSTALLED = [
    ((8, 3, 2), '/sdks/renpy-8.3.2-sdk'),
    ((8, 5, 3), '/sdks/renpy-8.5.3-sdk'),
    ((7, 4, 11), '/sdks/renpy-7.4.11-sdk'),
]


def test_exact_version_wins_over_newer_same_major():
    assert pick_sdk(INSTALLED, (8, 3, 2)) == '/sdks/renpy-8.3.2-sdk'
    assert pick_sdk(INSTALLED, (8, 5, 3)) == '/sdks/renpy-8.5.3-sdk'


def test_same_major_falls_back_to_newest():
    assert pick_sdk(INSTALLED, (8, 1, 0)) == '/sdks/renpy-8.5.3-sdk'
    assert pick_sdk(INSTALLED, (7, 5, 0)) == '/sdks/renpy-7.4.11-sdk'


def test_missing_major_returns_empty():
    assert pick_sdk(INSTALLED, (6, 99, 9)) == ''
    assert pick_sdk([], (8, 3, 2)) == ''


def test_no_game_version_prefers_eight_then_any():
    assert pick_sdk(INSTALLED, None) == '/sdks/renpy-8.5.3-sdk'
    seven_only = [INSTALLED[2]]
    assert pick_sdk(seven_only, None) == '/sdks/renpy-7.4.11-sdk'
    assert pick_sdk([], None) == ''


def test_plan_exact_installed():
    plan = plan_sdk(INSTALLED, (8, 3, 2))
    assert plan['path'] == '/sdks/renpy-8.3.2-sdk'
    assert plan['version'] == (8, 3, 2)
    assert plan['exact'] is True
    assert plan['download'] == ''


def test_plan_exact_missing_wants_download():
    plan = plan_sdk(INSTALLED, (8, 2, 3))
    assert plan['path'] == ''
    assert plan['download'] == '8.2.3'
    assert plan['exact'] is False
    assert plan['reason'] == 'exact-missing'


def test_plan_no_exact_download_falls_back_to_same_major():
    plan = plan_sdk(INSTALLED, (8, 2, 3), allow_exact_download=False)
    assert plan['path'] == '/sdks/renpy-8.5.3-sdk'
    assert plan['download'] == ''
    assert plan['exact'] is False


def test_plan_synthetic_version_is_not_exact():
    plan = plan_sdk(INSTALLED, (8, 0, 0), exact=False)
    assert plan['path'] == '/sdks/renpy-8.5.3-sdk'
    assert plan['exact'] is False
    assert plan['download'] == ''


def test_plan_no_same_major_wants_major_default():
    plan = plan_sdk([INSTALLED[2]], (8, 1, 0), allow_exact_download=False)
    assert plan['path'] == ''
    assert plan['download'] == DEFAULT_SDK_8
    assert plan['reason'] == 'major-missing'

    seven = plan_sdk([INSTALLED[0]], (7, 5, 0), allow_exact_download=False)
    assert seven['download'] == DEFAULT_SDK_7


def test_plan_unknown_version_uses_newest_eight():
    plan = plan_sdk(INSTALLED, None)
    assert plan['path'] == '/sdks/renpy-8.5.3-sdk'
    assert plan['exact'] is False
    assert plan['download'] == ''

    empty = plan_sdk([], None)
    assert empty['path'] == ''
    assert empty['download'] == DEFAULT_SDK_8
    assert empty['reason'] == 'unknown-version'


def test_plan_major_without_default_returns_empty_download():
    plan = plan_sdk(INSTALLED, (6, 99, 9))
    assert plan['path'] == ''
    assert plan['download'] == ''
