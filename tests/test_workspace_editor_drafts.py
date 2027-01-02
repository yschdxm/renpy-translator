"""Exercise the editor resource allowlists through the real local API."""
from live_app import running
from test_private_drafts import owner, project, write


async def test_recover_scoped_reviews_and_prices_after_reopening(tmp_path):
    home = 'home/drafts/'
    reviews = ['quality.names', 'quality.ui', 'quality.dialogue', 'export.conflicts']
    prices = ['usage.prices', 'models.prices', 'usage.quota']
    async with running(tmp_path) as (client, _):
        editor = await project(client)
        for key in reviews + prices:
            own, wrong = (editor, home) if key in reviews else (home, editor)
            data = write(key, language='' if own == home else 'chinese',
                         value=[{'revision': 2, 'draft': key}])
            result = await client.post(own + 'save', json=data)
            assert result.status_code == 200, (key, result.text)
            assert (await client.post(own + 'save', json=data)).json() == {'revision': 1}
            stale = dict(data, value=[{'draft': 'other editor'}])
            assert (await client.post(own + 'save', json=stale)).status_code == 409
            assert (await client.post(wrong + 'save', json=data)).status_code == 400
            data['value'] = [{'api_key': 'never-persist'}]
            assert (await client.post(own + 'save', json=data)).status_code == 400
        editor = await project(client)
        for path, resources in ((home, prices), (editor, reviews)):
            data = (await client.post(path + 'read', json=owner)).raise_for_status().json()
            assert set(data['records']) == set(resources)
            for key, row in data['records'].items():
                assert row['value'] == [{'revision': 2, 'draft': key}]
                assert row['dirty'] and row['revision'] == 1
