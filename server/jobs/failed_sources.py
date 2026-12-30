"""Read-only original task choices. The resume endpoint repeats all checks."""
from ..errors import ApiError
from .scope import remaining


async def failed_sources(state, content: str, records: list[dict]) -> dict:
    db, project = state.db, state.current_project
    identity = getattr(state, 'workspace_id', ''), getattr(state, 'generation', None)
    grouped = {}
    total = 0
    for rec in records:
        for item in rec['items']:
            total += 1
            origin = item.get('source_job_id')
            if isinstance(origin, str) and origin:
                grouped.setdefault(origin, set()).add(item['id'])

    def check():
        choices = []
        matched = 0
        if not identity[0] or not identity[1] or identity != (
                db.get_meta('translation_project_id'), int(db.get_meta('workspace_generation') or 0)):
            return {'jobs': [], 'unassigned': total}
        for jid, ids in grouped.items():
            row = state.app_db.get_job(jid)
            if (not row or row.get('history_only') or row['owner_kind'] != 'project'
                    or (row['project_id'], row['generation']) != identity or row['project'] != project
                    or row['kind'] not in (f'texts.translate-all.{content}', f'texts.translate-page.{content}')
                    or row['status'] not in ('failed', 'interrupted')
                    or (row.get('payload') or {}).get('resume_version') != 1):
                continue
            try:
                scope = state.app_db.job_scope(jid)
                if not scope or scope.get('content') != content:
                    continue
                pending = remaining(db, project, scope, preview_texts=True)
            except (ApiError, ValueError, TypeError, KeyError, AttributeError):
                # Legacy or damaged scopes must never fall back to guessing from
                # the project name or the IDs visible on the current page.
                continue
            overlap = ids.intersection(it['id'] for it in pending)
            if not overlap:
                continue
            matched += len(overlap)
            choice = {k:row[k] for k in ('id', 'label', 'status', 'kind', 'created_at')}
            choices.append(dict(choice, payload={'resume_version': 1}, remaining=len(pending)))
        choices.sort(key=lambda item: item['created_at'], reverse=True)
        return {'jobs': choices, 'unassigned': total - matched}

    result = await state.db_call(check)
    if state.db is not db:
        raise ApiError(409, 'SCOPE_CHANGED', '项目已切换，请重新选择')
    return result
