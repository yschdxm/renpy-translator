"""同名角色组（同一人物多变量）聚类建议、主角色映射、改名同步、冲突暂停与导出回归测试。"""
import pytest

from database import ProjectDatabase
from services.game_export import GameExporter
from services.name_policy import (
    apply_group_rename,
    apply_policy_changes,
    build_role_report,
    check_group_rename_impact,
    preview_policy_changes,
)
from services.name_review import group
from services.name_template import TOKEN


def test_duplicate_lake_lifecycle_group_distinct_and_lake_ordinary_word(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'lake.db'))
    try:
        db.insert_characters([
            dict(variable='lake', display_name='Lake', cn_name='莱克', lines_count=20),
            dict(variable='nvl_lake', display_name='Lake', cn_name='莱克', lines_count=5),
            dict(variable='nvl_d_lake', display_name='Lake', cn_name='莱克', lines_count=2),
        ])
        db.insert_dialogues([
            dict(character='lake', original_text='I met Lake by the lake.'),
            dict(character='nvl_lake', original_text='Lake smiled.'),
        ])

        # 1) 未分组：Lake 触发 duplicate_name（action_scope=role），the lake 语法排除
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['action_scope'] == 'role'
        assert 'duplicate_name' in idx['dialogue-1']['reason_codes']
        assert [e['text'] for e in idx['dialogue-1']['excluded_spans']] == ['lake']
        assert idx['dialogue-1']['smart_candidate'] is False

        # 2) 角色报告给出 Lake 分组建议，推荐台词最多的 #1 为主角色
        rep = build_role_report(db)
        g = next(x for x in rep['duplicate_groups'] if x['display_name'] == 'Lake')
        assert g['status'] == 'suggested'
        assert g['can_group'] is True
        assert g['primary_id'] == 1

        # 3) 确认同名组（主角色 #1）
        ops = [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2, 3]}]
        pv = preview_policy_changes(db, ops)
        assert pv['can_apply'] is True
        apply_policy_changes(db, ops, pv['digest'])

        # 建组后：Lake 身份唯一，但仍须区分湖泊与人（ambiguous_word，action_scope=occurrence）
        names = db.name_templates()
        assert names.owners['lake'] == {'1'}
        idx2 = db.review_index(True, True)
        assert idx2['dialogue-1']['candidates'] == [1]
        assert 'ambiguous_word' in idx2['dialogue-1']['reason_codes']
        assert idx2['dialogue-1']['action_scope'] == 'occurrence'
        assert idx2['dialogue-1']['smart_candidate'] is True

        # 若设为 proper，精确大写 Lake 自动绑定为主角色 #1，the lake 仍保持排除
        pv_p = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'proper'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'proper'}], pv_p['digest'])
        assert db.name_templates().source('I met Lake by the lake.') == 'I met @@RTN1@@ by the lake.'

        # 4) 标记为“不同人” -> 解组并记录成员签名；新增第4个 Lake 后重新提示
        ops_dist = [{'op': 'mark_distinct', 'display_name': 'Lake', 'member_ids': [1, 2, 3]}]
        pv_d = preview_policy_changes(db, ops_dist)
        apply_policy_changes(db, ops_dist, pv_d['digest'])
        idx3 = db.review_index(True, True)
        assert 'duplicate_name_distinct' in idx3['dialogue-1']['reason_codes']
        assert idx3['dialogue-1']['action_scope'] == 'occurrence'
        rep_d = build_role_report(db)
        assert next(x for x in rep_d['duplicate_groups'] if x['display_name'] == 'Lake')['status'] == 'distinct'

        db.insert_characters([dict(variable='lake_alt', display_name='Lake', cn_name='莱克')])
        rep_d2 = build_role_report(db)
        assert next(x for x in rep_d2['duplicate_groups'] if x['display_name'] == 'Lake')['status'] == 'suggested'
    finally:
        db.close()


def test_identity_group_blocking_rules_and_outside_same_cn_name(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'block.db'))
    try:
        db.insert_characters([
            dict(variable='tai1', display_name='Tai', cn_name='泰'),
            dict(variable='tai2', display_name='Tai', cn_name='太'),          # 译名冲突
            dict(variable='dyn1', display_name='Kai', cn_name='凯', is_dynamic=True),
            dict(variable='dyn2', display_name='Kai', cn_name='凯'),
            dict(variable='al1', display_name='Ren', cn_name='莲', aliases=['R']),
            dict(variable='al2', display_name='Ren', cn_name='莲'),
            dict(variable='s1', display_name='Sora', cn_name='空'),
            dict(variable='s2', display_name='Sora', cn_name='空'),
            dict(variable='other', display_name='Sky', cn_name='空'),        # 组外同译名
        ])

        # 1) 译名冲突阻止建组
        pv1 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        assert pv1['can_apply'] is False
        assert any('译名' in c for c in pv1['conflicts'])

        # 2) 动态名阻止建组
        pv2 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 3, 'member_ids': [3, 4]}])
        assert pv2['can_apply'] is False
        assert any('动态名' in c for c in pv2['conflicts'])

        # 3) 别名差异阻止建组
        pv3 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 5, 'member_ids': [5, 6]}])
        assert pv3['can_apply'] is False
        assert any('别名' in c for c in pv3['conflicts'])

        # 4) Sora 建组成功，但因组外 Sky 也译作“空”，译名“空”仍保持歧义
        pv4 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 7, 'member_ids': [7, 8]}])
        assert pv4['can_apply'] is True
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 7, 'member_ids': [7, 8]}], pv4['digest'])
        names = db.name_templates()
        assert names.source('Hello Sora') == 'Hello @@RTN7@@'
        assert names.targets['空'] == {'7', '9'}
        assert '空' not in names.spellings['7']
    finally:
        db.close()


def test_group_rename_sync_ungroup_external_inconsistency_and_export(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'sync.db'))
    try:
        db.insert_characters([
            dict(variable='tai', display_name='Tai', cn_name='泰'),
            dict(variable='kidtai', display_name='Tai', cn_name='泰'),
        ])
        db.insert_dialogues([
            dict(original_text='Hello Tai', translated_text='你好泰', is_translated=True),
            dict(original_text='Bye Tai'),
        ])
        # 先人为在第一句保存历史成员 #2 的绑定，验证保留历史 @@RTN2@@ 且同步改名生效
        db._conn.execute(
            "UPDATE dialogues SET original_template='Hello @@RTN2@@', "
            "translated_template='你好@@RTN2@@', name_reviewed=1 WHERE id=1"
        )
        db._conn.commit()

        pv = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv['digest'])

        # 未人工处理的第2句已自动生成主角色 #1 模板，第1句保留历史 #2
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=2').fetchone()[0] == 'Bye @@RTN1@@'
        assert db._conn.execute('SELECT translated_template FROM dialogues WHERE id=1').fetchone()[0] == '你好@@RTN2@@'

        # 改名影响检查看到历史标记和受影响行
        impact = check_group_rename_impact(db, 1)
        assert impact['in_group'] is True
        assert impact['affected_rows'] == 2
        assert impact['token_counts'][2] == 1

        # 同步改名：同一事务更新所有成员，历史 @@RTN2@@ 也跟着渲染新名字
        apply_group_rename(db, 1, cn_name='阿泰', group_action='sync')
        chars = {c['id']: c['cn_name'] for c in db.get_characters()}
        assert chars == {1: '阿泰', 2: '阿泰'}
        assert db.get_dialogue(1)['translated_text'] == '你好阿泰'
        # 导出校验与渲染正常
        db.check_name_templates()
        assert GameExporter(None, db, None).build_translation_dict()['Hello Tai'] == '你好阿泰'

        # 外部写入造成译名不一致 -> 自动暂停同名组并告警，不静默重定向历史标记
        db.update_character_cn_name('Tai', '小泰', variable='kidtai')
        val = db.validated_name_policies()
        assert not val['active_groups']
        assert len(val['paused_groups']) == 1
        assert db._conn.execute('SELECT translated_template FROM dialogues WHERE id=1').fetchone()[0] == '你好@@RTN2@@'
        assert db.get_dialogue(1)['translated_text'] == '你好小泰'

        # 重新同步译名恢复一致性后，演示解组并单改
        db.update_character_cn_name('Tai', '阿泰', variable='kidtai')
        assert db.validated_name_policies()['active_groups'] == {1: [1, 2]}
        apply_group_rename(db, 2, cn_name='幼年阿泰', group_action='ungroup')
        assert not db.validated_name_policies()['active_groups']
        # 解组后未固定来源模板重算为空（恢复重名未决），已确认第1句保留原 ID #2
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=2').fetchone()[0] == ''
        assert db._conn.execute('SELECT translated_template FROM dialogues WHERE id=1').fetchone()[0] == '你好@@RTN2@@'
        assert db.get_dialogue(1)['translated_text'] == '你好幼年阿泰'

        # 游戏更新路径（snapshot + replace + refresh）保留策略与历史绑定
        items = db.get_all_dialogues()
        db.snapshot_templates('dialogues', items)
        new_ids = db.replace_dialogues(items)
        db.refresh_name_sources()
        assert db.get_dialogue(new_ids[0])['translated_text'] == '你好幼年阿泰'
        assert TOKEN.findall(
            db._conn.execute('SELECT translated_template FROM dialogues WHERE id=?', (new_ids[0],)).fetchone()[0]
        ) == ['2']
    finally:
        db.close()


def test_untranslated_group_allowed_and_rechecked_after_translation(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'untrans.db'))
    try:
        db.insert_characters([
            dict(variable='v1', display_name='Echo', cn_name=''),
            dict(variable='v2', display_name='Echo', cn_name=''),
        ])
        # 全组未定译名允许建组
        pv = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        assert pv['can_apply'] is True
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv['digest'])
        assert db.name_templates().source('Hello Echo') == 'Hello @@RTN1@@'

        # 翻译其中一个成员导致译名不一致时自动暂停
        db.update_character_cn_name('Echo', '回声', variable='v1')
        assert not db.validated_name_policies()['active_groups']
        assert db.name_templates().source('Hello Echo') == ''
    finally:
        db.close()


def test_p2_4_backend_rejects_partial_group_rename_without_group_action(tmp_path):
    """P2-4：后端接口拒绝绕过前端对已确认同名组单个成员静默改名或单切保留原名。"""
    import asyncio
    from unittest.mock import Mock
    from server.api import names as names_api
    from server.errors import ApiError

    db = ProjectDatabase(str(tmp_path / 'guard.db'))
    try:
        db.insert_characters([
            dict(variable='lake', display_name='Lake', cn_name='莱克'),
            dict(variable='nvl_lake', display_name='Lake', cn_name='莱克'),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv['digest'])

        class _State:
            def __init__(self, d):
                self.db = d
                self.logger = Mock()

            async def db_call(self, fn, *a, **kw):
                return fn(*a, **kw)

        st = _State(db)

        # 未传 group_action 的单人改名必须被 409 拒绝
        with pytest.raises(ApiError) as exc1:
            asyncio.run(names_api.update_name('Lake', names_api.UpdateNameIn(cn_name='湖泊', variable='lake'), st))
        assert exc1.value.status == 409 and exc1.value.code == 'GROUP_ACTION_REQUIRED'

        # 未传 group_action 且仅选部分成员的保留原名切换必须被 409 拒绝
        with pytest.raises(ApiError) as exc2:
            asyncio.run(names_api.keep_original_all(
                names_api.KeepNamesIn(enabled=True, untranslated_only=False, ids=[1],
                                      expected_identities={'1': {'display_name': 'Lake', 'variable': 'lake'}}), st
            ))
        assert exc2.value.status == 409 and exc2.value.code == 'GROUP_ACTION_REQUIRED'

        # 全选同组所有成员（ids=[1, 2]）或显式 group_action='sync' + 合法摘要放行并保持一致
        chk_sync = check_group_rename_impact(db, 1)
        res = asyncio.run(names_api.keep_original_all(
            names_api.KeepNamesIn(
                enabled=True, untranslated_only=False, ids=[1],
                group_action='sync', group_digest=chk_sync['digest'],
            ), st,
        ))
        assert res['updated'] == 2
        assert all(c['keep_original'] for c in db.get_characters())
        assert db.validated_name_policies()['active_groups'] == {1: [1, 2]}

        # R2 P2-2 绕过路径1：提交不一致的 character_id（非组成员）与 variable（组成员）必须被 400 拒绝
        db.insert_characters([dict(variable='alice', display_name='Alice', cn_name='爱丽丝')])
        with pytest.raises(ApiError) as exc3:
            asyncio.run(names_api.update_name(
                'Lake',
                names_api.UpdateNameIn(cn_name='破坏组', variable='lake', character_id=3),
                st,
            ))
        assert exc3.value.status == 400 and exc3.value.code == 'BAD_CHARACTER_TARGET'
        assert db.validated_name_policies()['active_groups'] == {1: [1, 2]}

        # R2 P2-2 绕过路径2：多选 ids=[3, 1] 同时传入 group_action='sync' 必须被 400 拒绝，不能漏同步 #2
        with pytest.raises(ApiError) as exc4:
            asyncio.run(names_api.keep_original_all(
                names_api.KeepNamesIn(enabled=False, untranslated_only=False, ids=[3, 1], group_action='sync'),
                st,
            ))
        assert exc4.value.status == 400 and exc4.value.code == 'BAD_GROUP_ACTION'
        assert all(c['keep_original'] for c in db.get_characters() if c['id'] in (1, 2))

        # R3 P1-1：传入已失效的 variable 必须返回 404，绝不回退按 display_name 误改另一同名角色
        with pytest.raises(ApiError) as exc5:
            asyncio.run(names_api.update_name(
                'Lake',
                names_api.UpdateNameIn(cn_name='错位', variable='nvl_lake_old'),
                st,
            ))
        assert exc5.value.status == 404 and exc5.value.code == 'CHAR_NOT_FOUND'
        assert {c['id']: c['cn_name'] for c in db.get_characters() if c['id'] in (1, 2)} == {1: '莱克', 2: '莱克'}

        # R3 P1-1：不传 variable/character_id 且存在同名角色时返回 409 AMBIGUOUS_CHARACTER_TARGET
        with pytest.raises(ApiError) as exc6:
            asyncio.run(names_api.update_name('Lake', names_api.UpdateNameIn(cn_name='歧义'), st))
        assert exc6.value.status == 409 and exc6.value.code == 'AMBIGUOUS_CHARACTER_TARGET'

        # R3 P1-1：传 character_id 但路径 display_name 与该角色身份不符时返回 400 BAD_CHARACTER_TARGET
        with pytest.raises(ApiError) as exc7:
            asyncio.run(names_api.update_name('Lake', names_api.UpdateNameIn(cn_name='错名', character_id=3), st))
        assert exc7.value.status == 400 and exc7.value.code == 'BAD_CHARACTER_TARGET'
    finally:
        db.close()


def test_r3_p3_1_identity_group_policy_consistency_sync_and_pause(tmp_path):
    """R3 P3-1：同名组统一同步正文策略；建组前策略冲突阻止建组；外部造成组内策略冲突自动暂停归并。"""
    import json
    from services.name_template import character_identity_snapshot

    db = ProjectDatabase(str(tmp_path / 'p3_1.db'))
    try:
        db.insert_characters([
            dict(variable='l1', display_name='Lake', cn_name='莱克'),
            dict(variable='l2', display_name='Lake', cn_name='莱克'),
        ])

        # 1) 建组前：l1=proper、l2=review -> 策略冲突阻止建组
        pv_pre = preview_policy_changes(db, [
            {'op': 'set_policy', 'character_id': 1, 'mode': 'proper'},
            {'op': 'set_policy', 'character_id': 2, 'mode': 'review'},
        ])
        apply_policy_changes(db, [
            {'op': 'set_policy', 'character_id': 1, 'mode': 'proper'},
            {'op': 'set_policy', 'character_id': 2, 'mode': 'review'},
        ], pv_pre['digest'])
        pv_grp_bad = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        assert pv_grp_bad['can_apply'] is False
        assert any('策略不一致' in c for c in pv_grp_bad['conflicts'])
        rep = build_role_report(db)
        assert next(g for g in rep['duplicate_groups'] if g['display_name'] == 'Lake')['can_group'] is False

        # 2) 统一策略后成功建组，且修改组内任一成员策略时自动同步全组
        pv_sync = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'proper'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'proper'}], pv_sync['digest'])
        pv_grp = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        assert pv_grp['can_apply'] is True
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv_grp['digest'])

        pv_rev = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'review'}])
        assert '统一设为逐处判断' in pv_rev['summary']
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'review'}], pv_rev['digest'])
        assert db.name_templates().policy_modes == {'1': 'review', '2': 'review'}
        assert db.name_templates().source('I met Lake.') == ''

        # 3) 若外部直接写库造成组内 #1=proper、#2=review 冲突 -> 自动暂停同名组并告警
        c1 = db.get_characters()[0]
        db._conn.execute(
            "INSERT OR REPLACE INTO name_mention_policy (character_id, mode, identity_snapshot, updated_at) "
            "VALUES (1, 'proper', ?, '')",
            (json.dumps(character_identity_snapshot(c1), ensure_ascii=False, sort_keys=True),),
        )
        db._conn.commit()
        val = db.validated_name_policies()
        assert not val['active_groups']
        assert len(val['paused_groups']) == 1
        assert any('正文策略不一致' in r for r in val['paused_groups'][0]['reasons'])
        assert db.name_templates().source('I met Lake.') == ''
    finally:
        db.close()


def test_r4_p1_1_paused_identity_group_does_not_propagate_policy_and_exposes_ungroup(tmp_path):
    """R4 P1-1：游戏更新导致同名组暂停后，修改原成员策略绝不传播到已改名成员，且角色报告仍保留暂停组解组入口。"""
    db = ProjectDatabase(str(tmp_path / 'r4_p1_1.db'))
    try:
        db.insert_characters([
            dict(variable='l', display_name='Lake', cn_name='莱克'),
            dict(variable='ll', display_name='Lake', cn_name='莱克'),
        ])
        pv_grp = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv_grp['digest'])

        # 模拟游戏更新后重新提取：ll 从 Lake 改名为 Eve，触发同名组暂停
        db._conn.execute("UPDATE characters SET display_name='Eve', cn_name='伊芙' WHERE id=2")
        db._conn.commit()
        db.insert_dialogues([dict(original_text='I saw Eve.', translated_text='', is_translated=False)])
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0] == 'I saw @@RTN2@@.'

        val_before = db.validated_name_policies()
        assert len(val_before['active_groups']) == 0
        assert len(val_before['paused_groups']) == 1

        # 角色报告在显示名已不再相同的情况下，依然展示暂停同名组供用户解组
        rep = build_role_report(db)
        paused_entries = [g for g in rep['duplicate_groups'] if g['status'] == 'paused']
        assert len(paused_entries) == 1
        assert paused_entries[0]['primary_id'] == 1
        assert {m['id'] for m in paused_entries[0]['members']} == {1, 2}

        # 将 Lake (#1) 设为 speaker_only，绝不能传播修改 Eve (#2) 的策略或清除其模板
        pv_spk = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv_spk['digest'])

        modes = db.name_templates().policy_modes
        assert modes.get('1') == 'speaker_only'
        assert '2' not in modes
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0] == 'I saw @@RTN2@@.'

        # 通过暂停组入口成功解组
        pv_ug = preview_policy_changes(db, [{'op': 'ungroup_identity', 'primary_id': 1}])
        apply_policy_changes(db, [{'op': 'ungroup_identity', 'primary_id': 1}], pv_ug['digest'])
        assert len(db.validated_name_policies()['paused_groups']) == 0
    finally:
        db.close()


def test_r4_p1_2_update_name_variable_identity_mismatch_and_no_legacy_fallback(tmp_path):
    """R4 P1-2：传 variable 时校验显示名身份；以变量名作路径且不传字段时也不得绕过同名组保护或回退旧写入路径。"""
    import asyncio
    from types import SimpleNamespace
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api import names as names_api
    from server.errors import ApiError

    db = ProjectDatabase(str(tmp_path / 'r4_p1_2.db'))
    try:
        db.insert_characters([
            dict(variable='l', display_name='Lake', cn_name='莱克'),
            dict(variable='ll', display_name='Lake', cn_name='莱克'),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv['digest'])

        async def _db_call(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        st = SimpleNamespace(db=db, db_call=_db_call, logger=SimpleNamespace(info=lambda *a, **k: None))

        # 场景 B：不传 variable / character_id，用成员变量名 ll 作为路径参数（而其显示名非空为 Lake）-> 必须被 400 拦截，绝不绕过组保护
        with pytest.raises(ApiError) as exc_b:
            asyncio.run(names_api.update_name('ll', names_api.UpdateNameIn(cn_name='单独篡改'), st))
        assert exc_b.value.status == 400 and exc_b.value.code == 'BAD_CHARACTER_TARGET'
        assert {c['id']: c['cn_name'] for c in db.get_characters()} == {1: '莱克', 2: '莱克'}
        assert db.validated_name_policies()['active_groups'] == {1: [1, 2]}

        # 不存在的显示名直接返回 404，绝不回退旧函数新建或误写
        with pytest.raises(ApiError) as exc_nf:
            asyncio.run(names_api.update_name('NoSuchChar', names_api.UpdateNameIn(cn_name='不存在'), st))
        assert exc_nf.value.status == 404 and exc_nf.value.code == 'CHAR_NOT_FOUND'
        assert len(db.get_characters()) == 2

        # 场景 A：游戏更新后 ll 从 Lake 变为 Eve，旧界面仍以路径 Lake + variable='ll' 提交 -> 必须 400 拒绝
        db._conn.execute("UPDATE characters SET display_name='Eve', cn_name='伊芙' WHERE id=2")
        db._conn.commit()
        with pytest.raises(ApiError) as exc_a:
            asyncio.run(names_api.update_name('Lake', names_api.UpdateNameIn(cn_name='旧角色译名', variable='ll'), st))
        assert exc_a.value.status == 400 and exc_a.value.code == 'BAD_CHARACTER_TARGET'
        assert {c['id']: c['cn_name'] for c in db.get_characters()} == {1: '莱克', 2: '伊芙'}
    finally:
        db.close()


def test_r5_p1_1_same_variable_and_old_display_name_rejects_renamed_character(tmp_path):
    """R5 P1-1：变量名与旧显示名相同（如 variable='Lake'），显示名改为 Eve 后旧请求必须被 400 拒绝；仅显示名为空时允许变量兜底。"""
    import asyncio
    from types import SimpleNamespace
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api import names as names_api
    from server.errors import ApiError

    db = ProjectDatabase(str(tmp_path / 'r5_p1_1.db'))
    try:
        db.insert_characters([
            dict(variable='Lake', display_name='Lake', cn_name='莱克'),
            dict(variable='nvl_sys', display_name='', cn_name=''),
        ])

        async def _db_call(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        st = SimpleNamespace(db=db, db_call=_db_call, logger=SimpleNamespace(info=lambda *a, **k: None))

        # 模拟游戏更新：ID=1 变量名仍是 Lake，但显示名变为 Eve
        db._conn.execute("UPDATE characters SET display_name='Eve', cn_name='伊芙' WHERE id=1")
        db._conn.commit()

        # 旧界面携带 character_id=1 + variable='Lake' + 路径 /names/Lake -> 必须 400 拒绝
        with pytest.raises(ApiError) as exc1:
            asyncio.run(names_api.update_name(
                'Lake',
                names_api.UpdateNameIn(cn_name='旧角色译名', variable='Lake', character_id=1),
                st,
            ))
        assert exc1.value.status == 400 and exc1.value.code == 'BAD_CHARACTER_TARGET'
        assert db.get_characters()[0]['cn_name'] == '伊芙'

        # 仅传 variable='Lake' + 路径 /names/Lake -> 同样 400 拒绝
        with pytest.raises(ApiError) as exc2:
            asyncio.run(names_api.update_name(
                'Lake',
                names_api.UpdateNameIn(cn_name='旧角色译名', variable='Lake'),
                st,
            ))
        assert exc2.value.status == 400 and exc2.value.code == 'BAD_CHARACTER_TARGET'
        assert db.get_characters()[0]['cn_name'] == '伊芙'

        # 传最新显示名 /names/Eve + expected_display_name='Eve' -> 允许正常更新
        res = asyncio.run(names_api.update_name(
            'Eve',
            names_api.UpdateNameIn(cn_name='伊芙新名', variable='Lake', character_id=1, expected_display_name='Eve'),
            st,
        ))
        assert res['ok'] is True
        assert db.get_characters()[0]['cn_name'] == '伊芙新名'

        # 显示名为空的角色（nvl_sys）允许以变量名作为路径更新；一旦有了显示名，旧空显示名快照被拒绝
        res2 = asyncio.run(names_api.update_name(
            'nvl_sys',
            names_api.UpdateNameIn(cn_name='系统旁白', variable='nvl_sys', character_id=2, expected_display_name=''),
            st,
        ))
        assert res2['ok'] is True
        assert db.get_characters()[1]['cn_name'] == '系统旁白'

        db._conn.execute("UPDATE characters SET display_name='Narrator' WHERE id=2")
        db._conn.commit()
        with pytest.raises(ApiError) as exc3:
            asyncio.run(names_api.update_name(
                'nvl_sys',
                names_api.UpdateNameIn(cn_name='过期写入', variable='nvl_sys', character_id=2, expected_display_name=''),
                st,
            ))
        assert exc3.value.status == 400 and exc3.value.code == 'BAD_CHARACTER_TARGET'
        assert db.get_characters()[1]['cn_name'] == '系统旁白'
    finally:
        db.close()


def test_r6_p2_1_group_rename_digest_rejects_concurrent_member_change_and_paused_group(tmp_path):
    """R6 P2-1：同名组同步/解组前校验预览摘要，组成员变更或组已暂停时均返回 409，绝不误改新成员或退化为单人修改。"""
    import asyncio
    from types import SimpleNamespace
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api import names as names_api
    from server.errors import ApiError

    db = ProjectDatabase(str(tmp_path / 'r6_p2_1.db'))
    try:
        db.insert_characters([
            dict(variable='l1', display_name='Lake', cn_name='莱克'),
            dict(variable='l2', display_name='Lake', cn_name='莱克'),
            dict(variable='l3', display_name='Lake', cn_name='莱克'),
        ])
        pv1 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 2]}], pv1['digest'])

        async def _db_call(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        st = SimpleNamespace(db=db, db_call=_db_call, logger=SimpleNamespace(info=lambda *a, **k: None))

        # 1) 预览时组成员为 [1, 2]，拿到旧摘要
        chk_old = check_group_rename_impact(db, 1)
        assert chk_old['in_group'] is True and chk_old['digest']

        # 2) 确认前组成员变更为 [1, 3]
        pv2 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 3]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 3]}], pv2['digest'])

        # 提交旧摘要 -> 必须 409 拒绝，角色 3 不得被修改
        with pytest.raises(ApiError) as exc_stale:
            asyncio.run(names_api.update_name(
                'Lake',
                names_api.UpdateNameIn(
                    cn_name='湖泊', variable='l1', character_id=1,
                    expected_display_name='Lake', group_action='sync',
                    group_digest=chk_old['digest'],
                ),
                st,
            ))
        assert exc_stale.value.status == 409 and exc_stale.value.code == 'GROUP_RENAME_CONFLICT'
        assert {c['id']: c['cn_name'] for c in db.get_characters()} == {1: '莱克', 2: '莱克', 3: '莱克'}

        # 使用最新摘要提交 -> 正常同步更新 [1, 3]
        chk_new = check_group_rename_impact(db, 1)
        assert chk_new['digest'] != chk_old['digest']
        res_ok = asyncio.run(names_api.update_name(
            'Lake',
            names_api.UpdateNameIn(
                cn_name='湖泊', variable='l1', character_id=1,
                expected_display_name='Lake', group_action='sync',
                group_digest=chk_new['digest'],
            ),
            st,
        ))
        assert res_ok['ok'] is True
        assert {c['id']: c['cn_name'] for c in db.get_characters()} == {1: '湖泊', 2: '莱克', 3: '湖泊'}

        # 3) 游戏更新导致组暂停后，原 sync 保留原名请求（无论带不带旧摘要）都必须 409 拒绝，绝不退化为单人修改
        chk_before_pause = check_group_rename_impact(db, 1)
        db._conn.execute("UPDATE characters SET display_name='Eve', cn_name='伊芙' WHERE id=3")
        db._conn.commit()
        with pytest.raises(ApiError) as exc_paused:
            asyncio.run(names_api.keep_original_all(
                names_api.KeepNamesIn(
                    enabled=True, untranslated_only=False, ids=[1],
                    group_action='sync', group_digest=chk_before_pause['digest'],
                ),
                st,
            ))
        assert exc_paused.value.status == 409 and exc_paused.value.code == 'GROUP_RENAME_CONFLICT'
        assert all(not c['keep_original'] for c in db.get_characters())
    finally:
        db.close()


def test_r7_p2_1_and_p2_2_http_requires_group_digest_and_keep_original_verifies_identity(tmp_path):
    """R7 P2-1 & P2-2：HTTP 组操作强制校验 group_digest；单人保留原名校验 expected_identities 防旧页误改新角色。"""
    import asyncio
    from types import SimpleNamespace
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api import names as names_api
    from server.errors import ApiError

    db = ProjectDatabase(str(tmp_path / 'r7_p2.db'))
    try:
        db.insert_characters([
            dict(variable='l1', display_name='Lake', cn_name='莱克'),
            dict(variable='l2', display_name='Lake', cn_name='莱克'),
            dict(variable='l3', display_name='Lake', cn_name='莱克'),
        ])
        pv1 = preview_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 3]}])
        apply_policy_changes(db, [{'op': 'set_identity_group', 'primary_id': 1, 'member_ids': [1, 3]}], pv1['digest'])

        async def _db_call(fn, *args, **kwargs):
            return fn(*args, **kwargs)

        st = SimpleNamespace(db=db, db_call=_db_call, logger=SimpleNamespace(info=lambda *a, **k: None))

        # P2-1：HTTP sync/ungroup 缺少 group_digest -> 一律 409 GROUP_DIGEST_REQUIRED，不可绕过预览一致性
        with pytest.raises(ApiError) as exc1:
            asyncio.run(names_api.update_name(
                'Lake',
                names_api.UpdateNameIn(cn_name='湖泊', variable='l1', character_id=1, group_action='sync'),
                st,
            ))
        assert exc1.value.status == 409 and exc1.value.code == 'GROUP_DIGEST_REQUIRED'

        with pytest.raises(ApiError) as exc2:
            asyncio.run(names_api.keep_original_all(
                names_api.KeepNamesIn(enabled=True, untranslated_only=False, ids=[1], group_action='sync'),
                st,
            ))
        assert exc2.value.status == 409 and exc2.value.code == 'GROUP_DIGEST_REQUIRED'
        assert {c['id']: c['cn_name'] for c in db.get_characters()} == {1: '莱克', 2: '莱克', 3: '莱克'}
        assert all(not c['keep_original'] for c in db.get_characters())

        # P2-2：游戏更新后 #3 从 Lake 变为 Eve（同名组暂停），旧页提交单人保留原名 + 旧身份快照 -> 400 拒绝，Eve 不受影响
        db._conn.execute("UPDATE characters SET display_name='Eve', cn_name='伊芙' WHERE id=3")
        db._conn.commit()
        with pytest.raises(ApiError) as exc3:
            asyncio.run(names_api.keep_original_all(
                names_api.KeepNamesIn(
                    enabled=True, untranslated_only=False, ids=[3],
                    expected_identities={'3': {'display_name': 'Lake', 'variable': 'l3'}},
                ),
                st,
            ))
        assert exc3.value.status == 400 and exc3.value.code == 'BAD_CHARACTER_TARGET'
        assert db.get_characters()[2]['keep_original'] is False

        # 携带最新身份快照 -> 允许正常更新 Eve 的保留原名开关
        res_ok = asyncio.run(names_api.keep_original_all(
            names_api.KeepNamesIn(
                enabled=True, untranslated_only=False, ids=[3],
                expected_identities={'3': {'display_name': 'Eve', 'variable': 'l3'}},
            ),
            st,
        ))
        assert res_ok['updated'] == 1
        assert db.get_characters()[2]['keep_original'] is True
    finally:
        db.close()


def test_keep_selected_requires_exact_complete_identities(tmp_path):
    from server.api.names import KeepNamesIn, _keep_original_atomic
    from server.errors import ApiError

    db = ProjectDatabase(str(tmp_path / 'identity-scope.db'))
    try:
        first = dict(display_name='Alice', variable='a')
        second = dict(display_name='Eve', variable='e')
        db.insert_characters([first, second])
        valid = {'1': first, '2': second}
        for snapshots in (
            None, {}, {'1': first}, {**valid, '3': second},
            {'1': first, '2': {'variable': 'e'}},
            {'1': first, '2': {'display_name': 'Eve'}},
            {'1': first, '2': dict(second, display_name='Lake')},
        ):
            with pytest.raises(ApiError) as err:
                _keep_original_atomic(db, KeepNamesIn(ids=[1, 2], expected_identities=snapshots))
            assert err.value.code == 'BAD_CHARACTER_TARGET'
            assert not any(c['keep_original'] for c in db.get_characters())
        assert _keep_original_atomic(db, KeepNamesIn(ids=[]))['updated'] == 0
        assert _keep_original_atomic(db, KeepNamesIn(ids=[2, 1], expected_identities=valid))['updated'] == 2
        assert _keep_original_atomic(db, KeepNamesIn(enabled=False))['updated'] == 2
    finally:
        db.close()
