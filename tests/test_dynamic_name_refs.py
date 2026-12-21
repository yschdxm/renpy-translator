"""动态角色共享变量引用追踪、短称与全名冲突保护及项目级共用拼写确认测试。"""
import character_defs
from database import ProjectDatabase
from services.name_matching.language import LanguageConfig
from services.name_policy import (
    apply_policy_changes,
    apply_policy_undo,
    build_role_report,
    preview_policy_changes,
    preview_policy_undo,
)
from services.name_review import classify, evaluate_name_review_row
from services.name_template import NameTemplates


ERIK_ARCHIVAL_SCRIPT = '''\
default Erik_name = "???"
default Archival_name = "???"
default Hero_name = "Hero"

define er = Character("Erik_name", dynamic=True)
define erg = Character("Erik_name", dynamic=True)
define ar = Character("Archival_name", dynamic=True)
define arch = Character("Archival_name", dynamic=True)
define mc = Character("Hero_name", dynamic=True)

label day1:
    $ Erik_name = "Erik"
    $ Archival_name = "Archival"
    $ Archival_name = "Archival Prestor"
    $ Hero_name = renpy.input("Enter your name:")
    er "Hola."
'''


def test_character_defs_static_dynamic_evidence():
    defs, table = character_defs.extract_definitions(ERIK_ARCHIVAL_SCRIPT, 'Ch_ERIK.rpy')
    character_defs.resolve_definitions(defs, table)
    by_var = {d.variable: d for d in defs}

    # er / erg 共享动态变量 Erik_name 且记录隐藏状态 ???
    assert by_var['er'].dynamic is True
    assert by_var['er'].name == 'Erik'
    assert by_var['er'].name_source_var == 'Erik_name'
    assert by_var['er'].has_hidden_state is True
    assert by_var['er'].has_player_input is False
    assert by_var['erg'].name_source_var == 'Erik_name'

    # ar / arch 共享 Archival_name，且同时观测到短称 Archival 与全名 Archival Prestor
    assert by_var['ar'].name_source_var == 'Archival_name'
    assert 'Archival' in by_var['ar'].name_candidates
    assert 'Archival Prestor' in by_var['ar'].name_candidates

    # mc 的变量检测到 renpy.input（绝不执行脚本，仅静态读取）
    assert by_var['mc'].name_source_var == 'Hero_name'
    assert by_var['mc'].has_player_input is True


def test_shared_dynamic_erik_goes_to_role_scope_and_confirm_undo(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'erik.db'))
    try:
        db.connect()
        db.insert_characters([
            dict(variable='er', display_name='Erik', cn_name='埃里克', is_dynamic=True),
            dict(variable='erg', display_name='Erik', cn_name='埃里克', is_dynamic=True),
            dict(variable='m', display_name='Monti', cn_name='蒙蒂', is_dynamic=False),
        ])
        db.save_character_name_sources([
            dict(variable='er', def_file='Ch_ERIK.rpy', def_line=5, name_source_var='Erik_name',
                 candidates=['???', 'Erik'], has_hidden_state=True, has_player_input=False),
            dict(variable='erg', def_file='Personajes/Ch_ERIK_Garras.rpy', def_line=5, name_source_var='Erik_name',
                 candidates=['???', 'Erik'], has_hidden_state=True, has_player_input=False),
        ])
        db.set_source_language_profile('project', '', mode='locked', detected_lang='es', override_lang='es')
        db.insert_dialogues([
            dict(original_text='¿Dónde está Erik hoy?'),
            dict(original_text='Erik y Monti llegaron juntos.'),
        ])

        # 1) 未确认前：Erik 归类为 shared_dynamic_name_ref (action_scope='role')，绝不再误归为 duplicate_name_distinct！
        idx = db.review_index(True, True)
        r1 = idx['dialogue-1']
        assert 'shared_dynamic_name_ref' in r1['reason_codes']
        assert 'duplicate_name_distinct' not in r1['reason_codes']
        assert r1['action_scope'] == 'role'
        # 智能审查跳过纯角色级待确认项（不按几千行重复送审）
        should_send, bucket, _ = evaluate_name_review_row(r1, 'smart')
        assert should_send is False and bucket == 'role_pending'

        # 混合句 #2：Monti 保留自动关联，Erik 独立待确认
        r2 = idx['dialogue-2']
        assert r2['status'] == 'partial'
        assert any(l['source'] == 'Monti' for l in r2['fixed_links'])
        assert any(u['text'] == 'Erik' and u['reason_code'] == 'shared_dynamic_name_ref' for u in r2['unresolved_spans'])

        # 2) 角色报告列出 shared_dynamic_groups
        rep = build_role_report(db)
        assert len(rep['shared_dynamic_groups']) == 1
        dg = rep['shared_dynamic_groups'][0]
        assert dg['source_var'] == 'Erik_name'
        assert dg['status'] == 'suggested'
        assert dg['can_confirm_spelling'] is True
        assert dg['has_hidden_state'] is True

        # 3) 预览并确认“仅共用这一正文拼写”
        ops = [{'op': 'set_shared_dynamic_spelling', 'primary_id': dg['primary_id'], 'surface_form': 'Erik'}]
        pv = preview_policy_changes(db, ops)
        assert pv['can_apply'] is True
        assert pv['impact']['affected_rows'] == 2
        apply_policy_changes(db, ops, pv['digest'])

        # 确认后：Erik 与 Monti 均自动生成模板，且独立角色 ID、is_dynamic 与变量名均保持不变！
        names = db.name_templates()
        assert names.source('¿Dónde está Erik hoy?') == f"¿Dónde está @@RTN{dg['primary_id']}@@ hoy?"
        chars = {c['variable']: c for c in db.get_characters()}
        assert chars['er']['is_dynamic'] is True and chars['erg']['is_dynamic'] is True
        assert chars['er']['id'] != chars['erg']['id']

        # 4) 撤销后恢复为 shared_dynamic_name_ref
        upv = preview_policy_undo(db)
        assert upv['can_apply'] is True
        apply_policy_undo(db, upv['history_id'], upv['digest'])
        idx_after = db.review_index(True, True)
        assert 'shared_dynamic_name_ref' in idx_after['dialogue-1']['reason_codes']
    finally:
        db.close()


def test_player_input_dynamic_ref_stays_blocked_and_archival_short_full_conflict():
    # 玩家可改名变量保持待定，不可确认自动共用
    names_input = NameTemplates(
        [
            dict(id=1, variable='mc1', display_name='Hero', is_dynamic=True,
                 dynamic_source_var='Hero_name', has_player_input=True),
            dict(id=2, variable='mc2', display_name='Hero', is_dynamic=True,
                 dynamic_source_var='Hero_name', has_player_input=True),
        ],
        language_config=LanguageConfig(mode='locked', project_language='es'),
    )
    an_mc = names_input.analyze('Hola Hero.')
    assert an_mc['source_template'] == ''
    assert an_mc['unresolved_spans'][0]['reason_code'] != 'shared_dynamic_name_ref'

    # Archival vs Archival Prestor：短称禁止被全名角色 ID 无条件自动遮罩
    names_arch = NameTemplates(
        [
            dict(id=10, variable='ar', display_name='Archival Prestor', aliases=['Archival'],
                 is_dynamic=True, dynamic_source_var='Archival_name'),
        ],
        language_config=LanguageConfig(mode='locked', project_language='es'),
    )
    an_short = names_arch.analyze('Vi a Archival ayer.')
    assert an_short['source_template'] == ''
    assert an_short['unresolved_spans'][0]['reason_code'] == 'short_full_name_conflict'
    # 完整全名 Archival Prestor 仍可正常精确匹配
    assert names_arch.source('Vi a Archival Prestor ayer.') == 'Vi a @@RTN10@@ ayer.'


def test_variable_input_value_screen_and_multi_real_names_blocked(tmp_path):
    """P1-6：screen 中 VariableInputValue('Hero_name') 静态标记玩家输入；多真实交替名禁止一键确认。"""
    src = """
default Hero_name = "Hero"
define mc = Character("Hero_name", dynamic=True)

screen name_entry():
    input value VariableInputValue("Hero_name")
"""
    defs, table = character_defs.extract_definitions(src, 'screens.rpy')
    character_defs.resolve_definitions(defs, table)
    by_var = {d.variable: d for d in defs}
    assert by_var['mc'].has_player_input is True
    assert by_var['mc'].name_source_var == 'Hero_name'

    db = ProjectDatabase(str(tmp_path / 'multi_real.db'))
    try:
        db.insert_characters([
            dict(variable='ar', display_name='Archival', cn_name='阿卡瓦尔', is_dynamic=True),
            dict(variable='arch', display_name='Archival', cn_name='阿卡瓦尔', is_dynamic=True),
        ])
        db.save_character_name_sources([
            dict(variable='ar', name_source_var='Archival_name',
                 candidates=['???', 'Archival', 'Archival Prestor'],
                 has_hidden_state=True, has_player_input=False),
            dict(variable='arch', name_source_var='Archival_name',
                 candidates=['???', 'Archival', 'Archival Prestor'],
                 has_hidden_state=True, has_player_input=False),
        ])
        report = build_role_report(db)
        g = next(x for x in report['shared_dynamic_groups'] if x['source_var'] == 'Archival_name')
        assert g['can_confirm_spelling'] is False
        assert g['status'] == 'blocked'
        assert any('交替真实名称' in r for r in g['block_reasons'])
    finally:
        db.close()

    # Round-2 P1-3：已确认 shared_dynamic_spelling 在主角色身份快照变化后，运行时 NameTemplates 同步失效
    db2 = ProjectDatabase(str(tmp_path / 'stale_sf.db'))
    try:
        db2.insert_characters([
            dict(variable='er', display_name='Erik', cn_name='埃里克', is_dynamic=True),
            dict(variable='erg', display_name='Erik', cn_name='埃里克', is_dynamic=True),
        ])
        db2.save_character_name_sources([
            dict(variable='er', name_source_var='Erik_name', candidates=['???', 'Erik'], has_hidden_state=True),
            dict(variable='erg', name_source_var='Erik_name', candidates=['???', 'Erik'], has_hidden_state=True),
        ])
        db2.set_source_language_profile('project', '', mode='locked', detected_lang='es', override_lang='es')
        op = [{'op': 'set_shared_dynamic_spelling', 'source_var': 'Erik_name', 'surface_form': 'Erik', 'primary_id': 1}]
        pv = preview_policy_changes(db2, op)
        apply_policy_changes(db2, op, pv['digest'])
        assert db2.name_templates().source('Hola Erik.') == 'Hola @@RTN1@@.'
        # 模拟更新后角色 1 新增别名导致 identity_snapshot 失效
        db2._conn.execute("UPDATE characters SET aliases='[\"Erikson\"]' WHERE id=1")
        db2._conn.commit()
        db2._templates = None
        assert db2.name_templates().source('Hola Erik.') == ''
    finally:
        db2.close()


def test_r01_shared_dynamic_group_direct_api_rejects_all_unsafe_groups(tmp_path):
    """R01：报告、策略预览、直接 API 提交与 NameTemplates 共用统一 eligibility，危险组全部拒绝。"""
    # 1) 多真实交替名：直接调 set_shared_dynamic_spelling API 必须拒绝，且 NameTemplates 不归入安全组
    db1 = ProjectDatabase(str(tmp_path / 'r01_multi.db'))
    try:
        db1.insert_characters([
            dict(variable='ar', display_name='Archival', cn_name='阿卡瓦尔', is_dynamic=True),
            dict(variable='arch', display_name='Archival', cn_name='阿卡瓦尔', is_dynamic=True),
        ])
        db1.save_character_name_sources([
            dict(variable='ar', name_source_var='Archival_name',
                 candidates=['???', 'Archival', 'Archival Prestor'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
            dict(variable='arch', name_source_var='Archival_name',
                 candidates=['???', 'Archival', 'Archival Prestor'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
        ])
        op = [{'op': 'set_shared_dynamic_spelling', 'source_var': 'Archival_name', 'surface_form': 'Archival', 'primary_id': 1}]
        pv = preview_policy_changes(db1, op)
        assert pv['can_apply'] is False
        assert any('交替真实名称' in c for c in pv['conflicts'])
        assert 'Archival' not in db1.name_templates().shared_dynamic_var_by_spelling
    finally:
        db1.close()

    # 2) 玩家可输入 / 成员策略不一致 / 作用域冲突 / 显式标不同人：全部拒绝直接 API 提交
    db2 = ProjectDatabase(str(tmp_path / 'r01_inconsistent.db'))
    try:
        db2.insert_characters([
            dict(variable='er', display_name='Erik', cn_name='埃里克', is_dynamic=True),
            dict(variable='erg', display_name='Erik', cn_name='埃里克', is_dynamic=True),
        ])
        db2.save_character_name_sources([
            dict(variable='er', name_source_var='Erik_name', candidates=['???', 'Erik'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
            dict(variable='erg', name_source_var='Erik_name', candidates=['???', 'Erik'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
        ])
        # 给成员 1 设为 review（与成员 2 的 auto 不一致）
        pv_pol = preview_policy_changes(db2, [{'op': 'set_policy', 'character_id': 1, 'mode': 'review'}])
        apply_policy_changes(db2, [{'op': 'set_policy', 'character_id': 1, 'mode': 'review'}], pv_pol['digest'])
        op_dyn = [{'op': 'set_shared_dynamic_spelling', 'source_var': 'Erik_name', 'surface_form': 'Erik', 'primary_id': 1}]
        pv_bad = preview_policy_changes(db2, op_dyn)
        assert pv_bad['can_apply'] is False
        assert any('策略不一致' in c for c in pv_bad['conflicts'])
        assert 'Erik' not in db2.name_templates().shared_dynamic_var_by_spelling

        # 恢复一致后测试 scope_conflict（例如多处不一致定义或 kind 循环）阻止归组
        pv_rst = preview_policy_changes(db2, [{'op': 'set_policy', 'character_id': 1, 'mode': 'auto'}])
        apply_policy_changes(db2, [{'op': 'set_policy', 'character_id': 1, 'mode': 'auto'}], pv_rst['digest'])
        db2.save_character_name_sources([
            dict(variable='er', name_source_var='Erik_name', candidates=['???', 'Erik'],
                 has_hidden_state=True, has_player_input=False, player_input_state='unknown',
                 scope_conflict=True, conflict_reason='同一角色变量存在多处不一致定义，保持待定'),
            dict(variable='erg', name_source_var='Erik_name', candidates=['???', 'Erik'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
        ])
        pv_sc = preview_policy_changes(db2, op_dyn)
        assert pv_sc['can_apply'] is False
        assert any('不一致定义' in c for c in pv_sc['conflicts'])
        assert 'Erik' not in db2.name_templates().shared_dynamic_var_by_spelling
    finally:
        db2.close()

    # 3) 回归 #3：2 个 auto + 1 个 speaker_only 成员的动态组，以及被 mark_distinct 的动态组，
    #    在报告、策略预览、直接 API 与 NameTemplates 四处必须一致拒绝
    db3 = ProjectDatabase(str(tmp_path / 'r01_speaker_only_and_distinct.db'))
    try:
        db3.insert_characters([
            dict(variable='er1', display_name='Erik', cn_name='埃里克', is_dynamic=True),
            dict(variable='er2', display_name='Erik', cn_name='埃里克', is_dynamic=True),
            dict(variable='er3', display_name='Erik', cn_name='埃里克', is_dynamic=True),
        ])
        db3.save_character_name_sources([
            dict(variable='er1', name_source_var='Erik_name', candidates=['???', 'Erik'], has_hidden_state=True),
            dict(variable='er2', name_source_var='Erik_name', candidates=['???', 'Erik'], has_hidden_state=True),
            dict(variable='er3', name_source_var='Erik_name', candidates=['???', 'Erik'], has_hidden_state=True),
        ])
        # 给第 3 个成员设为 speaker_only：剩余 2 个虽同为 auto，但全组策略不一致，不得被过滤绕过
        pv_sp = preview_policy_changes(db3, [{'op': 'set_policy', 'character_id': 3, 'mode': 'speaker_only'}])
        apply_policy_changes(db3, [{'op': 'set_policy', 'character_id': 3, 'mode': 'speaker_only'}], pv_sp['digest'])

        rep = build_role_report(db3)
        grp = next(g for g in rep['shared_dynamic_groups'] if g['source_var'] == 'Erik_name')
        assert grp['can_confirm_spelling'] is False
        assert any('策略不一致' in r for r in grp['block_reasons'])

        op_confirm = [{'op': 'set_shared_dynamic_spelling', 'source_var': 'Erik_name', 'surface_form': 'Erik', 'primary_id': 1}]
        pv_api = preview_policy_changes(db3, op_confirm)
        assert pv_api['can_apply'] is False
        assert any('策略不一致' in c for c in pv_api['conflicts'])
        assert 'Erik' not in db3.name_templates().shared_dynamic_var_by_spelling

        # 恢复成员 3 为 auto 后，将动态组显式 mark_distinct → 四处必须全部拒绝确认拼写
        pv_reset = preview_policy_changes(db3, [{'op': 'set_policy', 'character_id': 3, 'mode': 'auto'}])
        apply_policy_changes(db3, [{'op': 'set_policy', 'character_id': 3, 'mode': 'auto'}], pv_reset['digest'])
        pv_dist = preview_policy_changes(db3, [{'op': 'mark_distinct', 'display_name': 'Erik', 'member_ids': [1, 2, 3]}])
        apply_policy_changes(db3, [{'op': 'mark_distinct', 'display_name': 'Erik', 'member_ids': [1, 2, 3]}], pv_dist['digest'])

        rep2 = build_role_report(db3)
        grp2 = next(g for g in rep2['shared_dynamic_groups'] if g['source_var'] == 'Erik_name')
        assert grp2['can_confirm_spelling'] is False
        assert any('标为不同人' in r for r in grp2['block_reasons'])

        pv_api2 = preview_policy_changes(db3, op_confirm)
        assert pv_api2['can_apply'] is False
        assert any('标为不同人' in c for c in pv_api2['conflicts'])
        assert 'Erik' not in db3.name_templates().shared_dynamic_var_by_spelling
    finally:
        db3.close()
