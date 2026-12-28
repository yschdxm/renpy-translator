"""角色入库、提示词、导出与迁移：动态名 / 别名 / 占位标记的端到端行为"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT))

from database import ProjectDatabase  # noqa: E402
from services.game_export import GameExporter  # noqa: E402
from translation_service import TranslationService  # noqa: E402


def _db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    db.connect()
    return db


def _row(variable, display, cn='', placeholder=False, dynamic=False, aliases=()):
    return {'variable': variable, 'display_name': display, 'cn_name': cn,
            'is_placeholder': placeholder, 'is_dynamic': dynamic,
            'aliases': list(aliases)}


# ---- 入库：已有行同步更新 ----

def test_dynamic_row_round_trip(tmp_path):
    db = _db(tmp_path)
    db.insert_characters([_row('spencer', 'Spencer', dynamic=True,
                               aliases=['Apollo', 'Solomon'])])
    c = db.get_characters()[0]
    assert c['is_dynamic'] is True and c['aliases'] == ['Apollo', 'Solomon']
    db.close()


def test_legacy_keep_original_follows_new_display_name(tmp_path):
    """旧译名等于旧显示名（旧的保留原名标记）→ 跟随新显示名"""
    db = _db(tmp_path)
    db.insert_characters([_row('diego', 'diegoName', 'diegoName')])
    db.insert_characters([_row('diego', 'Diego', dynamic=True)])
    c = db.get_characters()[0]
    assert (c['display_name'], c['cn_name']) == ('Diego', 'Diego')
    assert c['is_dynamic'] is True
    db.close()


def test_real_translation_not_touched(tmp_path):
    db = _db(tmp_path)
    db.insert_characters([_row('diego', 'diegoName', '迭戈')])
    db.insert_characters([_row('diego', 'Diego', dynamic=True)])
    assert db.get_characters()[0]['cn_name'] == '迭戈'
    db.close()


def test_empty_old_display_does_not_follow(tmp_path):
    """旧显示名和译名都是空串：不算保留原名标记，解析出真名后仍是未翻译"""
    db = _db(tmp_path)
    db.insert_characters([_row('e', '')])
    db.insert_characters([_row('e', 'Alex')])
    c = db.get_characters()[0]
    assert (c['display_name'], c['cn_name']) == ('Alex', '')
    db.close()


def test_blank_name_clears_blank_translation(tmp_path):
    db = _db(tmp_path)
    db.insert_characters([_row('narratordiego', ' ', ' ')])
    db.insert_characters([_row('narratordiego', '')])
    c = db.get_characters()[0]
    assert (c['display_name'], c['cn_name']) == ('', '')
    db.close()


def test_placeholder_and_resolved_switch_both_ways(tmp_path):
    db = _db(tmp_path)
    # 占位 → 已解析（DynamicCharacter("diegoName") 旧解析器包成 [diegoName]）
    db.insert_characters([_row('diego', '[diegoName]', placeholder=True)])
    db.insert_characters([_row('diego', 'Diego', dynamic=True)])
    c = db.get_characters()[0]
    assert c['is_placeholder'] is False and c['display_name'] == 'Diego'
    # 已解析 → 占位
    db.insert_characters([_row('diego', '[mc_name]', placeholder=True)])
    c = db.get_characters()[0]
    assert c['is_placeholder'] is True and c['display_name'] == '[mc_name]'
    db.close()


def test_prompt_lists_aliases_only_for_keep_original(tmp_path):
    db = _db(tmp_path)
    db.insert_characters([
        _row('spencer', 'Spencer', 'Spencer', dynamic=True,
             aliases=['Apollo', 'Solomon']),
        _row('diego', 'Diego', '迭戈', dynamic=True, aliases=['D']),
        _row('narrator', ''),
    ])
    text = db.get_characters_for_prompt()
    assert '  Spencer → Spencer' in text
    assert '  Apollo → Apollo' in text and '  Solomon → Solomon' in text
    assert '  Diego → 迭戈' in text
    assert 'D →' not in text
    assert '→ \n' not in text and '  →' not in text   # 无名行不进对照表
    db.close()


def test_old_unique_schema_keeps_new_columns(tmp_path):
    """极老库（display_name 带 UNIQUE）：先拆约束再补列，新列与数据都在"""
    path = tmp_path / 'old.db'
    conn = sqlite3.connect(str(path))
    conn.executescript('''
        CREATE TABLE characters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            variable TEXT DEFAULT '',
            display_name TEXT NOT NULL UNIQUE,
            cn_name TEXT DEFAULT '',
            lines_count INTEGER DEFAULT 0,
            profile_json TEXT DEFAULT '',
            is_placeholder INTEGER DEFAULT 0,
            created_at TEXT DEFAULT ''
        );
        INSERT INTO characters (variable, display_name, cn_name)
            VALUES ('e', 'Eileen', '艾琳');
    ''')
    conn.commit()
    conn.close()
    db = ProjectDatabase(str(path))
    db.connect()
    cols = {r[1] for r in db._conn.execute('PRAGMA table_info(characters)')}
    assert {'faction', 'is_dynamic', 'aliases'} <= cols
    c = db.get_characters()[0]
    assert (c['display_name'], c['cn_name']) == ('Eileen', '艾琳')
    assert c['is_dynamic'] is False and c['aliases'] == []
    db.close()


# ---- 批匹配：别名 ----

class _PromptDB:
    UI_GLOSSARY = {}

    def __init__(self, rows):
        self._rows = rows

    def get_characters(self):
        return self._rows

    def get_variable_map(self):
        return {r['variable']: r['display_name'] for r in self._rows
                if r.get('display_name')}

    def get_glossary_rows_for_prompt(self):
        return []

    def get_glossary_for_prompt(self, *, include_ui=True):
        return 'FULL'

    def get_characters_for_prompt(self):
        return 'FULL'


def _matched(rows, text, character=''):
    svc = TranslationService.__new__(TranslationService)
    svc.db = _PromptDB(rows)
    chars_text, _ = svc._matched_prompt_texts(
        [{'original_text': text, 'character': character}])
    return chars_text


def _spencer():
    return {'variable': 'spencer', 'display_name': 'Spencer',
            'cn_name': 'Spencer', 'is_placeholder': False,
            'aliases': ['Apollo', 'Solomon']}


def test_alias_only_hit_injects_row():
    text = _matched([_spencer(), {'variable': 'diego', 'display_name': 'Diego',
                                  'cn_name': '迭戈', 'is_placeholder': False,
                                  'aliases': []}], 'Apollo knows the way.')
    assert '  Spencer → Spencer' in text
    assert '  Apollo → Apollo' in text and '  Solomon → Solomon' in text
    assert 'Diego' not in text


def test_display_and_alias_hit_same_row_not_duplicated():
    """部分命中路径：显示名和别名同时命中同一行，只输出一遍"""
    rows = [_spencer(), {'variable': 'diego', 'display_name': 'Diego',
                         'cn_name': '迭戈', 'is_placeholder': False,
                         'aliases': []}]
    text = _matched(rows, 'Spencer told Apollo.')
    assert text.count('  Spencer → Spencer') == 1
    assert text.count('  Apollo → Apollo') == 1
    assert 'Diego' not in text


def test_aliases_not_matched_for_translated_character():
    text = _matched([{'variable': 'spencer', 'display_name': 'Spencer',
                      'cn_name': '斯宾塞', 'is_placeholder': False,
                      'aliases': ['Apollo']}], 'Apollo knows the way.')
    assert text == ''


def test_full_fallback_threshold_counts_rows_not_entries():
    """两行都命中（其中一行带两个别名）→ 命中率按行数算，达到回退全量"""
    rows = [_spencer(), {'variable': 'diego', 'display_name': 'Diego',
                         'cn_name': '迭戈', 'is_placeholder': False,
                         'aliases': []}]
    assert _matched(rows, 'Apollo met Diego.') == 'FULL'


# ---- 导出：按源码判断 dynamic ----

class _ExportDB:
    def __init__(self, rows):
        self._rows = rows

    def get_characters(self):
        return self._rows


class _Log:
    def info(self, *a, **kw):
        pass

    def warning(self, *a, **kw):
        pass

    def error(self, *a, **kw):
        pass


def _write_names(tmp_path, source: str, rows):
    game = tmp_path / 'game'
    (game / 'tl' / 'chinese').mkdir(parents=True)
    (game / 'chars.rpy').write_text(source, encoding='utf-8')
    ex = GameExporter.__new__(GameExporter)
    ex.db = _ExportDB(rows)
    n = ex._write_character_names(tmp_path, _Log().info)
    out = game / 'tl' / 'chinese' / 'zz_char_names.rpy'
    return n, (out.read_text(encoding='utf-8') if out.exists() else '')


def _plain(variable, display, cn):
    """旧库行：没有 is_dynamic / aliases 键"""
    return {'variable': variable, 'display_name': display, 'cn_name': cn}


def test_export_skips_dynamic_from_source_for_old_rows(tmp_path):
    """未刷新的旧库（无 is_dynamic）+ 源码 dynamic=True：不写覆盖"""
    n, out = _write_names(
        tmp_path,
        'define diego = Character("diegoName", dynamic=True)\n',
        [_plain('diego', 'diegoName', '迭戈')])
    assert n == 0 and out == ''


def test_export_skips_kind_inherited_dynamic(tmp_path):
    n, out = _write_names(
        tmp_path,
        'define tpl = Character("tplName", dynamic=True)\n'
        'define role = Character(kind=tpl)\n',
        [_plain('role', 'Role', '角色')])
    assert n == 0 and out == ''


def test_export_writes_new_syntax_static_names(tmp_path):
    n, out = _write_names(
        tmp_path,
        'define e = Character(\n    "Eileen",\n    color="#fff")\n'
        'define k = Character(name="Kate")\n'
        'define character.n = Character("Nina")\n',
        [_plain('e', 'Eileen', '艾琳'), _plain('k', 'Kate', '凯特'),
         _plain('n', 'Nina', '妮娜')])
    assert n == 3
    assert '    e.name = "艾琳"' in out
    assert '    k.name = "凯特"' in out
    assert '    character.n.name = "妮娜"' in out
    assert '    e.name = "Eileen"' in out          # None 语言还原
    assert 'e.name = "Nina"' not in out


def test_export_skips_wrapped_keep_original_and_placeholder(tmp_path):
    n, out = _write_names(
        tmp_path,
        'define w = Character(_("Wrapped"))\n'
        'define s = Character("Same")\n'
        'define p = Character("[mc_name]")\n'
        'define v = Character(name_var)\n'
        'default name_var = "[player]"\n',
        [_plain('w', 'Wrapped', '包裹'), _plain('s', 'Same', 'Same'),
         _plain('p', '[mc_name]', '主角'), _plain('v', '[player]', '玩家')])
    assert n == 0 and out == ''


def test_export_scans_ren_py_and_skips_tl(tmp_path):
    game = tmp_path / 'game'
    (game / 'tl' / 'chinese').mkdir(parents=True)
    (game / 'defs_ren.py').write_text('extra = Character("Extra")\n',
                                       encoding='utf-8')
    (game / 'tl' / 'chinese' / 'leak.rpy').write_text(
        'define leak = Character("Leak")\n', encoding='utf-8')
    ex = GameExporter.__new__(GameExporter)
    ex.db = _ExportDB([_plain('extra', 'Extra', '额外')])
    n = ex._write_character_names(tmp_path, _Log().info)
    out = (game / 'tl' / 'chinese' / 'zz_char_names.rpy').read_text(
        encoding='utf-8')
    assert n == 1 and '    extra.name = "额外"' in out and 'leak' not in out
