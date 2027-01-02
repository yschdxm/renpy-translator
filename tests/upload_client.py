"""Exercise the same one-use registration as the browser, using only synthetic files."""
from uuid import uuid4


def manifest(path, data, files):
    parts = files.items() if isinstance(files, dict) else files
    return dict(operation_id=uuid4().hex, document_id=uuid4().hex, path=path,
                fields=data, files=[dict(field=key, name=item[0], size=len(item[1]))
                                    for key, item in parts])


def headers(data, reply):
    info = reply.raise_for_status().json()
    assert info['operation_id'] == data['operation_id']
    return {'X-Operation-ID': info['operation_id'], 'X-Document-ID': data['document_id'],
            'X-Upload-Permit': info['permit']}


def post_upload(client, path, *, data=None, files=()):
    data = data or {}
    plan = manifest(path, data, files)
    client.get('/api/operations').raise_for_status()
    reply = client.post('/api/operations', json=plan)
    if not reply.is_success:
        return reply
    # httpx encodes data alone as urlencoded, unlike browser FormData.
    if not files:
        files = [(key, (None, value)) for key, value in data.items()]
        data = {}
    return client.post(path, data=data, files=files, headers=headers(plan, reply))


async def async_upload(client, path, *, data, files=(), **kwargs):
    plan = manifest(path if path.startswith('/api/') else '/api/' + path, data, files)
    route = '/api/operations' if path.startswith('/api/') else 'operations'
    (await client.get(route, **kwargs)).raise_for_status()
    reply = await client.post(route, json=plan, **kwargs)
    if not reply.is_success:
        return reply
    if not files:
        files = [(key, (None, value)) for key, value in data.items()]
        data = {}
    return await client.post(path, data=data, files=files, headers=headers(plan, reply), **kwargs)
