"""仅允许用户在失败暂存里选择可核对的原任务。"""
from live_app import running_project, wait_job
from server.jobs.scope import capture


async def test_batch_auto_retry_retains_origin_and_resume_omits_manual_edits(tmp_path, monkeypatch):
    from tests.test_names_batch import configure
    from translator import AITranslator

    async with running_project(tmp_path) as (client, rt):
        await configure(client)
        calls = []
        done = False

        def model(self, items, **kwargs):
            calls.append([item['id'] for item in items])
            if not done:
                return {}, [], {}, {}
            return {i: '重试结果' for i in range(len(items))}, [], {}, {}

        monkeypatch.setattr(AITranslator, 'translate_batch', model)
        path = client.project + '/texts/ui/'
        response = await client.post(path + 'translate-selected', json={'project':'sample','ids':[1,2]})
        job = response.raise_for_status().json()['job_id']
        row = await wait_job(client, job, 'failed', 'succeeded')
        assert row['status'] == 'failed' and row['result']['stashed'] == 2
        assert len(calls) >= 2
        calls.clear()
        preview = (await client.get(path + 'failed-batches/tasks')).raise_for_status().json()
        assert [(r['id'], r['remaining']) for r in preview['jobs']] == [(job, 2)]
        assert not calls
        rt.db.update_ui_text(1, '手工校对')
        done = True
        resume = client.project + '/jobs/' + job + '/resume'
        retry = (await client.post(resume)).raise_for_status().json()['job_id']
        await wait_job(client, retry, 'succeeded')
        assert (await client.post(resume)).raise_for_status().json()['job_id'] is None
        assert calls == [[2]]
        assert rt.db.get_ui_text(1)['translated_text'] == '手工校对'
        assert (await client.get(path + 'failed-batches/tasks')).json()['jobs'] == []


async def test_stashed_result_keeps_scoped_failure_and_task_choice(tmp_path):
    async with running_project(tmp_path) as (client, rt):
        db = rt.db
        app = rt.app_db
        rows = db.get_ui_texts_filtered()[:5]
        rows = [row for row in rows if not row['is_translated']]
        assert len(rows) >= 4
        first, second, third, fourth = rows[:4]
        path = client.project + '/texts/ui/failed-batches'
        # Legacy stashes without a verified origin cannot be inferred from overlapping IDs.
        db.add_failed_batch('ui', [fourth], 'legacy')

        async def body(job):
            await rt.db_call(db.add_failed_batch, 'ui', [first, second], 'fixture')
            app.record_completed(job.id, [second['id']])
            return dict(translated=1, total=3, stashed=1)

        scope = capture(db, rt.current_project, 'ui', [first, second, third])
        task = rt.jobs.create('texts.translate-page.ui', 'fixture',
                              {'_scope':scope, '_claim':(rt.current_project, 'ui', list(scope['entries']))}, body)
        result = await wait_job(client, task.id, 'failed', 'succeeded')
        assert result['status'] == 'failed'
        assert result['result']['translated'] == 1
        assert app.job_scope(task.id)['entries'].keys() == {str(first['id']),str(third['id'])}
        assert db.list_failed_batches('ui')[-1]['items'][0]['source_job_id'] == task.id
        preview = (await client.get(path + '/tasks')).raise_for_status().json()
        assert preview['unassigned'] == 2
        assert [(row['id'], row['remaining']) for row in preview['jobs']] == [(task.id,2)]
        assert preview['jobs'][0]['payload'] == {'resume_version':1}
        assert 'entries' not in str(preview)
        assert (await client.post(path + '/retry')).status_code == 404
        assert (await client.get(client.project + '/texts/dialogue/failed-batches/tasks')).json()['jobs'] == []
        db.update_ui_text(first['id'], '手工校对')
        assert (await client.get(path + '/tasks')).json()['jobs'] == []
        assert db.get_ui_text(first['id'])['translated_text'] == '手工校对'


async def test_source_picker_rejects_foreign_stale_and_unverifiable_jobs(tmp_path):
    async with running_project(tmp_path) as (client, rt):
        db = rt.db
        app = rt.app_db
        rows = [row for row in db.get_ui_texts_filtered() if not row['is_translated']]
        path = client.project + '/texts/ui/failed-batches/tasks'
        jobs = []
        for i, case in enumerate(('valid','foreign','generation','missing','type','language','cancelled','other')):
            row = rows[i]
            scope = capture(db, rt.current_project, 'ui', [rows[-1] if case == 'other' else row])
            if case == 'language':
                scope['context'] = 'changed'
            jid = app.create_job('texts.translate-all.' + ('dialogue' if case == 'type' else 'ui'), case,
                                 {} if case == 'missing' else {'_scope':scope}, project=rt.current_project,
                                 project_id='another' if case == 'foreign' else rt.workspace_id,
                                 generation=rt.generation + int(case == 'generation'))
            jobs.append(jid)
            app.update_job(jid, status='cancelled' if case == 'cancelled' else 'interrupted')
            db.replace_failures('ui', [], [([dict(row, source_job_id=jid)], 'fixture')])
        result = (await client.get(path)).raise_for_status().json()
        assert [row['id'] for row in result['jobs']] == jobs[:1]
        assert result['unassigned'] == 7
        assert len(db.list_failed_batches('ui')) == len(jobs)
        assert len(app.list_jobs()) == len(jobs)
