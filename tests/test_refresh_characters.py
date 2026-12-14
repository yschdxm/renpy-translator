"""角色表构建测试：以源码构造证据为准，泛指说话人变量不建角色

背景：Lab Rats 2 型动态游戏的角色全在运行时由工厂函数构造；台词里
的 the_person 等泛指形参不是具体角色，不能以变量名伪装成角色。
"""
from services.game_pipeline import refresh_characters


class StubDB:
    def __init__(self):
        self.inserted = []
        self.line_updates = {}

    def insert_characters(self, characters):
        self.inserted.extend(characters)

    def get_variable_map(self):
        return {}

    def update_character_lines_count(self, display_name, count):
        self.line_updates[display_name] = count


def test_dialogue_speakers_enter_as_placeholder(tmp_path):
    """无构造证据的说话人也入表，display_name 留空

    动态游戏的泛指形参（the_person）与路人变量确实说话了，不能漏；
    没有静态显示名就留空（显示层兜底变量名），is_placeholder 是
    [动态名] 角色的专用标记，此处不用
    """
    game = tmp_path / 'game'
    game.mkdir()
    (game / 'foo.rpy').write_text(
        'label a:\n    mom "hi"\n', encoding='utf-8')

    dialogues = [{'character': 'mom'}, {'character': 'the_person'}]
    db = StubDB()
    refresh_characters(tmp_path, db, dialogues)

    by_var = {c['variable']: c for c in db.inserted}
    assert by_var['the_person']['display_name'] == ''
    assert 'is_placeholder' not in by_var['the_person']


def test_factory_character_creates_row(tmp_path):
    """工厂函数构造(name = "Lily")的角色正常入表且非占位；同名说话人
    不重复建行"""
    game = tmp_path / 'game'
    game.mkdir()
    (game / 'foo.rpy').write_text(
        'lily = create_random_person(name = "Lily", age = 19)\n'
        'label a:\n'
        '    lily "hi"\n',
        encoding='utf-8')

    db = StubDB()
    refresh_characters(tmp_path, db, [{'character': 'lily'}])

    assert len(db.inserted) == 1
    row = db.inserted[0]
    assert row['variable'] == 'lily'
    assert row['display_name'] == 'Lily'
    assert not row.get('is_placeholder')


def test_refresh_characters_keeps_static_definitions(tmp_path):
    """静态 define Character 以显示名入表；泛指说话人另作占位行"""
    game = tmp_path / 'game'
    game.mkdir()
    (game / 'foo.rpy').write_text(
        'define e = Character("Eileen")\n', encoding='utf-8')

    dialogues = [{'character': 'the_person'}]
    db = StubDB()
    refresh_characters(tmp_path, db, dialogues)

    by_var = {c['variable']: c for c in db.inserted}
    assert by_var['e']['display_name'] == 'Eileen'
    assert by_var['the_person']['display_name'] == ''
    assert 'is_placeholder' not in by_var['e']


# ---- 进度与取消（大游戏上解析是耗时大头，重新提取走任务中心） ----

def _game_with_files(tmp_path, n):
    game = tmp_path / 'game'
    game.mkdir()
    for i in range(n):
        (game / f'f{i}.rpy').write_text(
            f'define c{i} = Character("C{i}")\n', encoding='utf-8')
    return game


def test_progress_reported_per_file(tmp_path):
    """progress(已解析, 总数, 路径) 逐文件回调"""
    _game_with_files(tmp_path, 3)
    seen = []
    db = StubDB()
    refresh_characters(tmp_path, db, [], progress=lambda *a: seen.append(a))
    assert [(done, total) for done, total, _ in seen] == [(1, 3), (2, 3), (3, 3)]
    assert all(path.endswith('.rpy') for _, _, path in seen)


def test_cancel_stops_before_db_writes(tmp_path):
    """取消事件置位：解析阶段中止，不写库"""
    import threading

    import pytest

    from renpy_parser import ParseCancelled
    _game_with_files(tmp_path, 3)
    db = StubDB()
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(ParseCancelled):
        refresh_characters(tmp_path, db, [], cancel=cancel)
    assert db.inserted == []


class _JobLogger:
    def info(self, *a, **kw):
        pass


class _JobState:
    """够跑 refresh_characters_api 的最小 AppState 替身"""

    def __init__(self, tmp_path, db):
        import asyncio
        import types

        from server.appdb import AppDatabase
        from server.jobs.registry import JobRegistry
        self.current_project = 'p'
        self.project_manager = types.SimpleNamespace(
            project_dir=lambda _name: tmp_path)
        self.db = db
        self.app_db = AppDatabase(tmp_path / 'app.db')
        self.jobs = JobRegistry(self.app_db, None)
        self.logger = _JobLogger()
        self._to_thread = asyncio.to_thread

    async def run_sync(self, fn, *a, **kw):
        return await self._to_thread(fn, *a, **kw)

    async def db_call(self, fn, *a, **kw):
        return fn(*a, **kw)


async def test_refresh_api_runs_as_job_with_progress(tmp_path):
    """接口返回 job_id；任务在后台跑完，逐文件进度与完成进度都落事件"""
    from server.api.names import refresh_characters_api
    from server.jobs import TERMINAL_STATUSES
    from database import ProjectDatabase
    # 接口按 项目目录/game/game 取源码（与真实项目布局一致）
    (tmp_path / 'game').mkdir()
    _game_with_files(tmp_path / 'game', 3)
    db = ProjectDatabase(str(tmp_path / 'p.db'))
    db.connect()
    state = _JobState(tmp_path, db)
    res = await refresh_characters_api(state)
    job_id = res['job_id']
    for _ in range(200):
        record = state.app_db.get_job(job_id)
        if record['status'] in TERMINAL_STATUSES:
            break
        import asyncio
        await asyncio.sleep(0.05)
    assert record['status'] == 'succeeded', record.get('error')
    assert record['result']['total'] == 3
    texts = [e['data']['text'] for e in state.app_db.get_events(job_id)
             if e['kind'] == 'progress']
    assert any('正在解析源码... (3/3)' in t for t in texts)
    assert texts[-1].startswith('完成: 3 个角色')
    assert {c['display_name'] for c in db.get_characters()} == {'C0', 'C1', 'C2'}
    db.close()
