"""走实际剧情解析、任务编排和临时 SQLite，只有模型响应由测试提供。"""
import json
import sqlite3
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from server.errors import ApiError
from server.tasks.graph import start_relations_build, start_story_build


@pytest.fixture
def graph(tmp_path, sample_project):
    async def invoke(fn, *args):
        return fn(*args)

    source = tmp_path / 'game'
    source.mkdir()
    script = source / 'script.rpy'
    script.write_text('label start:\n    a "Hello"\n    jump dock\nlabel dock:\n    b "Hi"\n    return\n')
    sample_project.insert_characters([dict(variable='b', display_name='Ben', cn_name='')])
    sample_project.upsert_relation(dict(source_var='b', target_var='a', relation='手工'))
    model = Mock(cache_prompt_total=0, cache_hit_total=0)
    model.cache_stats_delta.return_value = (0, 0)
    model.analyze_text.return_value = json.dumps({
        'relations': [dict(source='Anna', target='Ben', relation='guide'),
                      dict(source='Ben', target='Anna'), dict(source='Anna', target='Anna'),
                      dict(source='unknown', target='Ben')],
        'factions': [dict(name='Anna', faction='port')],
    })
    state = SimpleNamespace(db=sample_project, run_sync=invoke, current_project='sample',
                            translator=model, jobs=Mock(), project_manager=Mock(), script=script)
    state.project_manager.project_dir.return_value = tmp_path
    state.jobs.create.return_value.id = 'test'
    return state


async def execute(state, starter, cancel=None, **kwargs):
    assert await starter(state, **kwargs) == {'job_id': 'test'}
    task = state.jobs.create.call_args
    assert task.kwargs['exclusive']
    job = Mock(cancel_event=cancel or Event())
    result = await task.args[3](job)
    job.emit_progress.assert_called_with(1.0, '完成')
    return result


async def test_story_incremental_keeps_titles(graph):
    graph.translator.analyze_text.return_value = '[{"id":"start","title":"码头","summary":"见面"}]'
    stats = await execute(graph, start_story_build)
    assert (stats['nodes'], stats['edges'], stats['ai_titles']) == (2, 1, 1)
    assert graph.db.get_story_scenes()['scenes'][0]['title'] == '码头'
    await execute(graph, start_story_build, incremental=True)
    assert graph.translator.analyze_text.call_count == 1


async def test_relations_rebuild_preserves_manual_and_filters_invalid_edges(graph):
    for _ in range(2):
        stats = await execute(graph, start_relations_build)
        assert stats['relations'] == stats['factions'] == 1
        assert sorted(r['relation'] for r in graph.db.get_relations()) == ['guide', '手工']
        assert any(c['variable'] == 'a' and c['faction'] == 'port' for c in graph.db.get_characters())
    graph.translator = None
    with pytest.raises(ApiError, match='模型'):
        await start_relations_build(graph)
    assert (await execute(graph, start_story_build))['ai_titles'] == 0


@pytest.mark.parametrize('starter', [start_story_build, start_relations_build])
async def test_cancel_during_invalid_response_stops_retries(graph, starter):
    cancel = Event()

    def abort(*args, **kwargs):
        cancel.set()
        return 'invalid'

    graph.translator.analyze_text.side_effect = abort
    with pytest.raises(InterruptedError):
        await execute(graph, starter, cancel)
    assert graph.translator.analyze_text.call_count == 1
    assert graph.db.get_story_graph()['nodes'] == []
    assert [r['relation'] for r in graph.db.get_relations()] == ['手工']


@pytest.mark.parametrize('starter,trigger', [
    (start_story_build, 'INSERT ON story_scenes'),
    (start_relations_build, 'UPDATE OF faction ON characters'),
])
async def test_late_write_failure_rolls_back_all_graph_data(graph, starter, trigger):
    if starter is start_story_build:
        graph.translator = None
        await execute(graph, starter)
        graph.script.write_text('label start:\n    a "Different"\n    return\n')
    before = (graph.db.get_story_graph(), graph.db.get_story_scenes(), graph.db.get_relations())
    with graph.db.exclusive_transaction() as conn:
        conn.execute(f"CREATE TEMP TRIGGER fault BEFORE {trigger} BEGIN SELECT RAISE(ABORT,'fault'); END")
    with pytest.raises(sqlite3.IntegrityError, match='fault'):
        await execute(graph, starter)
    assert before == (graph.db.get_story_graph(), graph.db.get_story_scenes(), graph.db.get_relations())
