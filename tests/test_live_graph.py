"""从图谱 API 建图，验证翻译进度、用户偏好与落盘图片。"""
from io import BytesIO

from PIL import Image

from live_app import text_edit, conflict, running_project, wait_job



async def test_incremental_story_keeps_thumbnail_and_counts_live_edits(tmp_path):
    async with running_project(tmp_path) as (client, _):
        graph_base = client.project + '/graph/'
        project = tmp_path / 'projects/sample'
        source = project / 'game/game'
        source.mkdir(parents=True, exist_ok=True)
        (source / 'start.rpy').write_text(
            'label start:\n    a1 "Welcome 1"\n    jump dock\n'
            'label dock:\n    "Harbor"\n    return\n', encoding='utf-8')

        async def build(**params):
            response = await client.post(graph_base + 'story/build', json=params or None)
            job = await wait_job(client, response.raise_for_status().json()['job_id'], 'succeeded', 'failed')
            assert job['status'] == 'succeeded', job

        async def scene():
            graph = (await client.get(graph_base + 'scenes')).raise_for_status().json()
            assert graph['characters']['a1']['original'] == 'Anna1'
            return next(s for s in graph['scenes'] if s['tl_total'] == 65)

        await build()
        story = (await client.get(graph_base + 'story')).raise_for_status().json()
        assert story['characters']['a1']['name'] == 'Anna1'
        assert story['edges']
        start = await scene()
        assert start['translated_count'] == 0
        ident = start['scene_id']
        res = await client.patch(client.project + '/texts/dialogue/1', json=await text_edit(client, 'dialogue', 1, '欢迎'))
        res.raise_for_status()
        assert (await scene())['translated_count'] == 1
        lines = (await client.get(graph_base + f'scenes/{ident}/dialogue')).raise_for_status().json()['lines']
        assert any(row['character_cn'] == 'a1' and row['translated_text'] == '欢迎' for row in lines)
        assert (await client.get(graph_base + 'scenes/unknown/dialogue')).status_code == 404

        thumb = project / 'graph_cache/manual.png'
        thumb.parent.mkdir(exist_ok=True)
        Image.new('RGB', (32, 20), 'red').save(thumb)
        url = graph_base + 'story/thumb_pref'
        assert (await client.post(url, json=dict(scene_id=ident, file='../project.db'))).status_code == 404
        (await client.post(url, json=dict(scene_id=ident, file=thumb.name))).raise_for_status()
        await build(incremental=True)
        assert (await scene())['thumb_file'] == thumb.name
        assert (await client.get(graph_base + 'story/thumb/' + thumb.name)).content == thumb.read_bytes()
        (await client.post(url, json=dict(scene_id=ident))).raise_for_status()
        assert (await scene())['thumb_file'] == start['thumb_file']


async def test_manual_relations_work_offline_and_preferred_portrait_changes_circle(tmp_path):
    async with running_project(tmp_path) as (client, state):
        graph_base = client.project + '/graph/'
        url = graph_base + 'relations'
        conflict(await client.post(url + '/build', json={'engine_render': True}), 'NO_MODEL')

        async def relations():
            return (await client.get(url)).raise_for_status().json()['relations']

        link = dict(source_var='a1', target_var='a2', relation='同事')
        link['id'] = (await client.post(url + '/edge', json=link)).raise_for_status().json()['id']
        assert [r['relation'] for r in await relations()] == ['同事']
        (await client.post(url + '/edge', json={**link, 'relation': '朋友'})).raise_for_status()
        assert [r['relation'] for r in await relations()] == ['朋友']
        (await client.delete(url + '/edge/' + str(link['id']))).raise_for_status()
        assert await relations() == []

        project = tmp_path / 'projects/sample'
        original = project / 'game/game/anna.png'
        alternate = project / 'graph_cache/render.png'
        for path, color in [(original, 'blue'), (alternate, 'yellow')]:
            path.parent.mkdir(parents=True, exist_ok=True)
            Image.new('RGB', (40, 80), color).save(path)
        path = '@cache/render.png'
        await state.db_call(state.db.replace_char_avatars, {'a1': original.name},
                            {'a1': [original.name, path]})
        for kind in ['avatar/', 'avatar_circle/']:
            assert (await client.get(graph_base + kind + 'none')).status_code == 404
        assert (await client.get(graph_base + 'avatar/a1')).content == original.read_bytes()
        circle = graph_base + 'avatar_circle/a1?ring=%23ff0000'
        raw = (await client.get(circle)).raise_for_status().content
        with Image.open(BytesIO(raw)) as image:
            assert image.size == (256, 256)
            assert image.getpixel((0, 0))[3] == 0
            assert image.getpixel((128, 128)) == (0, 0, 255, 255)
            assert image.getpixel((128, 10)) == (255, 0, 0, 255)
        assert (await client.get(circle)).content == raw
        pref = url + '/avatar_pref'
        (await client.post(pref, json=dict(variable='a1', path=path))).raise_for_status()
        with Image.open(BytesIO((await client.get(circle)).content)) as image:
            assert image.getpixel((128, 128)) == (255, 255, 0, 255)
        assert (await client.get(graph_base + 'avatar/a1')).content == alternate.read_bytes()
        (await client.post(pref, json=dict(variable='a1'))).raise_for_status()
        assert (await client.get(graph_base + 'avatar/a1')).content == original.read_bytes()
