"""逐句列表与角色策略使用相同的待判位置，不能按行数重复计组。"""
from database import ProjectDatabase
from server.api.names import ReviewPageIn
from server.api.review import Request, plan
from services.name_policy import apply_policy_changes, build_role_report, preview_policy_changes
from services.name_review import page


def test_check_page_selection_and_filtered_review_use_occurrence_only(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'queues.db'))
    try:
        db.insert_characters([
            dict(variable='lake', display_name='Lake'),
            dict(variable='lake2', display_name='Lake'),
            dict(variable='may', display_name='May'),
        ])
        db.insert_dialogues([
            dict(original_text='I saw Lake.'),
            dict(original_text='I met May.'),
            dict(original_text='I saw Lake and May.'),
        ])
        req = ReviewPageIn(pending=True, deep=True, tab='check', size=1, selection=True)
        data = page(db, req)
        assert data['total'] == data['counts']['check'] == data['occurrence_check'] == 2
        assert data['buckets']['role_only'] == data['role_check'] == 1
        assert len(data['rows']) == 1
        chosen = {r['key'] for r in data['chosen']}
        assert chosen == {'dialogue-2', 'dialogue-3'}
        for mode in ('smart', 'deep'):
            preview, targets = plan(db, Request(domain='names', mode=mode, scope='filtered',
                                                filters=req.model_dump()))
            assert preview['total'] == 2
            assert {r['key'] for r in targets} == chosen
        roles = page(db, req.model_copy(update={'action_scope': 'role'}))
        assert roles['total'] == roles['counts']['check'] == 1
        assert roles['chosen'][0]['key'] == 'dialogue-1'
        assert not roles['smart_count']
        report = build_role_report(db)
        assert report['role_issues_count'] == 1
        assert report['duplicate_groups'][0]['pending_rows'] == 2  # 混合行亦受影响
    finally:
        db.close()


def test_shared_spelling_does_not_create_second_duplicate_task(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'shared.db'))
    try:
        db.insert_characters([
            dict(variable=v, display_name='Erik', is_dynamic=True) for v in ('er', 'erg')
        ])
        db.save_character_name_sources([
            dict(variable=v, name_source_var='Erik_name', candidates=['Erik']) for v in ('er', 'erg')
        ])
        db.insert_dialogues([dict(original_text='Erik and Erik.')])
        report = build_role_report(db)
        assert report['role_issues_count'] == 1
        assert report['shared_dynamic_groups'][0]['pending_rows'] == 1
        assert not report['duplicate_groups'][0]['pending']
        ops = [dict(op='set_shared_dynamic_spelling', primary_id=1, surface_form='Erik')]
        apply_policy_changes(db, ops, preview_policy_changes(db, ops)['digest'])
        assert build_role_report(db)['role_issues_count'] == 0
    finally:
        db.close()
