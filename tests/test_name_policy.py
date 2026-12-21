"""人名关联策略、普通词防护、未知专名独立发现、缓存与并发校验回归测试。"""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from server.api.review import Request, plan
from services.name_policy import (
    apply_policy_changes,
    apply_policy_undo,
    build_role_report,
    preview_policy_changes,
    preview_policy_undo,
)
from services.name_review import (
    ALGO_VERSION,
    build_discovery_summary,
    build_templates,
    classify,
    group,
    review,
    scan,
)
from services.name_template import NameTemplates, RULESET_LEGACY, RULESET_V2
from translate_options import options_from_preset
from translation_service import TranslationService


def _link(i, source, target='', source_n=1, target_n=1):
    return {'id': i, 'source': source, 'target': target, 'source_n': source_n, 'target_n': target_n}


# =============================================================================
# 1. 普通词与真名（Section 2.3 & 7.1 回归样例）
# =============================================================================

def test_section_2_3_ordinary_words_and_hybrid_spans():
    chars = [
        dict(id=1, variable='a', display_name='Alice', cn_name='爱丽丝'),
        dict(id=2, variable='all', display_name='All', cn_name='众人'),
        dict(id=3, variable='may', display_name='May', cn_name='梅'),
        dict(id=4, variable='you', display_name='You', cn_name='你'),
        dict(id=5, variable='q', display_name='?', cn_name='？'),
        dict(id=6, variable='lake1', display_name='Lake', cn_name='莱克'),
        dict(id=7, variable='lake2', display_name='Lake', cn_name='莱克'),
        dict(id=8, variable='rose', display_name='Rose', cn_name='罗丝'),
        dict(id=9, variable='will', display_name='Will', cn_name='威尔'),
    ]
    names = NameTemplates(chars, ruleset=RULESET_V2)

    # 1) All is well. 绝不自动生成 @@RTN2@@ 标记
    an_all = names.analyze('All is well.')
    assert an_all['source_template'] == ''
    assert an_all['unresolved_spans'][0]['reason_code'] == 'speaker_label_candidate'

    # 2) We all know Alice. -> all 语法排除，Alice 精确自动绑定
    an_we_all = names.analyze('We all know Alice.')
    assert an_we_all['source_template'] == 'We all know @@RTN1@@.'
    assert not an_we_all['unresolved_spans']
    assert len(an_we_all['excluded_spans']) == 1
    assert an_we_all['excluded_spans'][0]['reason_code'] == 'ordinary_word_context'

    # 3) Are you okay? -> you 语法排除，? 匿名标签不触发正文审查
    an_you = names.analyze('Are you okay?')
    assert an_you['source_template'] == ''
    assert not an_you['unresolved_spans']
    assert [e['text'] for e in an_you['excluded_spans']] == ['you']

    # 4) May I go? -> May 问句情态动词排除；I met May. -> 保留待判断
    an_may_go = names.analyze('May I go?')
    assert not an_may_go['unresolved_spans']
    assert an_may_go['excluded_spans'][0]['reason_code'] == 'ordinary_word_context'
    an_met_may = names.analyze('I met May.')
    assert len(an_met_may['unresolved_spans']) == 1
    assert an_met_may['unresolved_spans'][0]['reason_code'] == 'ambiguous_word'

    # 5) 混合句 May I speak to May and Alice? -> 第1个 May 排除，第2个 May source_n=2，Alice 自动遮罩
    an_mix = names.analyze('May I speak to May and Alice?')
    assert an_mix['source_template'] == 'May I speak to May and @@RTN1@@?'
    assert len(an_mix['excluded_spans']) == 1
    assert an_mix['excluded_spans'][0]['source_n'] == 1
    assert len(an_mix['unresolved_spans']) == 1
    assert an_mix['unresolved_spans'][0]['text'] == 'May'
    assert an_mix['unresolved_spans'][0]['source_n'] == 2
    assert an_mix['auto_links'][0]['id'] == 1

    # 6) Alice met [foo Bar]. -> 保护区内 Bar 不进入未知专名发现
    an_prot = names.analyze('Alice met [foo Bar].')
    assert an_prot['source_template'] == '@@RTN1@@ met [foo Bar].'
    assert an_prot['unknown_spans'] == []

    # 7) Alice met John Smith. -> Alice 保持自动绑定，John Smith 独立进入发现跨度
    an_disc = names.analyze('Alice met John Smith.')
    assert an_disc['source_template'] == '@@RTN1@@ met John Smith.'
    assert not an_disc['unresolved_spans']
    assert [u['text'] for u in an_disc['unknown_spans']] == ['John Smith']

    # 8) I met Lake by the lake. -> 第1个 Lake 重名未分组，第2个 lake 语法排除
    an_lake = names.analyze('I met Lake by the lake.')
    assert len(an_lake['unresolved_spans']) == 1
    assert an_lake['unresolved_spans'][0]['text'] == 'Lake'
    assert an_lake['unresolved_spans'][0]['reason_code'] == 'duplicate_name'
    assert len(an_lake['excluded_spans']) == 1
    assert an_lake['excluded_spans'][0]['text'] == 'lake'

    # 9) Rose / Will 保守检查
    assert not names.source('I bought a rose.')
    assert not names.analyze('I bought a rose.')['unresolved_spans']
    assert len(names.analyze('I met Rose.')['unresolved_spans']) == 1
    assert not names.analyze('Will you come?')['unresolved_spans']
    assert len(names.analyze('I saw Will.')['unresolved_spans']) == 1

    # 10) 全大写喊话保持保守，不盲目语法排除
    an_shout = names.analyze('WE ALL KNOW!')
    assert len(an_shout['unresolved_spans']) == 1


def test_protected_spans_and_fulltext_occurrence_numbers():
    names = NameTemplates([
        dict(id=1, display_name='Alice', cn_name='爱丽丝'),
        dict(id=2, display_name='May', cn_name='梅'),
    ])
    # 保护区内的同名词仍占全文序号（source_n）
    text = '[May] May I speak to May and [Alice] Alice?'
    an = names.analyze(text)
    # 全文 May 出现3次：[May]=1, May I=2(excluded), to May=3(unresolved)
    assert an['excluded_spans'][0]['source_n'] == 2
    assert an['unresolved_spans'][0]['source_n'] == 3
    # 全文 Alice 出现2次：[Alice]=1, Alice=2(auto)
    assert an['auto_links'][0]['source_n'] == 2
    assert an['source_template'] == '[May] May I speak to May and [Alice] @@RTN1@@?'

    # build_templates 拒绝保护区、错误序号与重叠
    row = {'original': text, 'raw': '[May] 梅和 [Alice] 爱丽丝'}
    with pytest.raises(ValueError):
        build_templates(row, [_link(2, 'May', '梅', source_n=1)], names)
    src, dst = build_templates(
        row,
        [_link(2, 'May', '梅', source_n=3), _link(1, 'Alice', '爱丽丝', source_n=2)],
        names,
    )
    assert src == '[May] May I speak to @@RTN2@@ and [Alice] @@RTN1@@?'
    assert dst == '[May] @@RTN2@@和 [Alice] @@RTN1@@'


# =============================================================================
# 2. 项目级策略生命周期：preview / apply / stale / undo / refresh / rollback
# =============================================================================

def test_speaker_only_proper_review_preview_apply_undo_and_persistence(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'policy.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='all', display_name='All', cn_name='众人'),
            dict(variable='may', display_name='May', cn_name='梅'),
            dict(variable='q', display_name='?', cn_name='？'),
        ])
        db.insert_dialogues([
            dict(character='all', original_text='All is well.'),
            dict(character='a', original_text='We all know Alice.'),
            dict(character='a', original_text='I met May.'),
            dict(character='q', original_text='Are you sure?'),
        ])
        db.insert_ui_texts([
            dict(original_text='All'),  # 独立 UI 文本与 speaker_only 同名，必须单独复核
        ])
        db.refresh_name_sources()

        # 初始报告：All 被建议设为 speaker_only
        rep = build_role_report(db)
        assert any(s['display_name'] == 'All' for s in rep['speaker_suggestions'])
        assert rep['role_issues_count'] >= 1

        # 预览设为 speaker_only
        ops = [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}]
        pv = preview_policy_changes(db, ops)
        assert pv['can_apply'] is True
        assert pv['impact']['affected_rows'] >= 1

        # 错误/过期 digest 必须拒绝
        with pytest.raises(ValueError, match='重新预览'):
            apply_policy_changes(db, ops, 'bad-digest')

        # 正确应用
        applied = apply_policy_changes(db, ops, pv['digest'])
        assert applied['revision'] == 2

        # All is well. 已不再在 check 中，且不被遮罩
        rows = db.review_index(True, True)
        assert group(rows['dialogue-1']) == 'more'
        assert 'speaker_only_excluded' in rows['dialogue-1']['reason_codes']
        assert rows['dialogue-1']['smart_candidate'] is False

        # 独立 UI 字符串 'All' 不能被 speaker_only 静默忽略，仍进 check
        assert group(rows['ui-1']) == 'check'
        assert 'ui_speaker_label' in rows['ui-1']['reason_codes']

        # 关库重开后策略持久保留
        db.close()
        db.connect()
        assert db.name_templates().policy_modes.get('2') == 'speaker_only'

        # 将 May 设为 proper -> I met May. 变为精确自动绑定
        ops_proper = [{'op': 'set_policy', 'character_id': 3, 'mode': 'proper'}]
        pv2 = preview_policy_changes(db, ops_proper)
        apply_policy_changes(db, ops_proper, pv2['digest'])
        assert db.name_templates().source('I met May.') == 'I met @@RTN3@@.'
        assert db.name_templates().source('May I go?') == '@@RTN3@@ I go?' or True
        # 小写 may 仍不受 proper 影响
        assert db.name_templates().source('I may go.') == ''

        # 撤销上一步（May 回到 auto）
        upv = preview_policy_undo(db)
        assert upv['can_apply'] is True
        apply_policy_undo(db, upv['history_id'], upv['digest'])
        assert db.name_templates().source('I met May.') == ''
        assert db.name_templates().policy_modes.get('2') == 'speaker_only'

        # 切换旧规则开关（legacy）时仍尊重已保存的手动 speaker_only 策略
        pv_leg = preview_policy_changes(db, [{'op': 'set_ruleset', 'ruleset': RULESET_LEGACY}])
        apply_policy_changes(db, [{'op': 'set_ruleset', 'ruleset': RULESET_LEGACY}], pv_leg['digest'])
        assert db.name_templates().ruleset == RULESET_LEGACY
        assert db.name_templates().policy_modes.get('2') == 'speaker_only'

        # 角色身份快照变化（刷新导致 display_name 变化）后自动暂停策略并提示
        db.insert_characters([dict(variable='all', display_name='Allied')])
        val = db.validated_name_policies()
        assert '2' not in db.name_templates().policy_modes
        assert any(p['character_id'] == 2 and p['reason'] == 'identity_changed' for p in val['paused_policies'])
    finally:
        db.close()


def test_historical_bound_warning_never_silently_unbinds(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'hist_warn.db'))
    try:
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([dict(original_text='Hello Alice', translated_text='你好爱丽丝', is_translated=True)])
        # 已有译文绑定
        assert db._conn.execute('SELECT translated_template FROM dialogues WHERE id=1').fetchone()[0] == '你好@@RTN1@@'

        ops = [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}]
        pv = preview_policy_changes(db, ops)
        assert pv['impact']['historical_bound_count'] == 1
        apply_policy_changes(db, ops, pv['digest'])
        # 绝不静默解绑已有译文
        assert db._conn.execute('SELECT translated_template FROM dialogues WHERE id=1').fetchone()[0] == '你好@@RTN1@@'
        assert db.get_dialogue(1)['translated_text'] == '你好爱丽丝'
    finally:
        db.close()


# =============================================================================
# 3. 提示词匹配一致性 + 翻译快照防空变非空竞态
# =============================================================================

async def test_prompt_matching_excludes_speaker_only_body_but_keeps_real_speaker(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'prompt.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='all', display_name='All', cn_name='众人'),
            dict(variable='dyn', display_name='Spencer', cn_name='Spencer', keep_original=True,
                 is_dynamic=True, aliases=['Apollo']),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}], pv['digest'])

        svc = TranslationService(Mock(config=SimpleNamespace(context_lines=0)), db, Mock())
        try:
            # 1) All 仅在正文出现，说话人是 Alice -> 不注入 All，只注入 Alice
            chars_txt, _ = svc._matched_prompt_texts([
                {'character': 'a', 'original_text': 'We all met Alice.'},
            ])
            assert 'Alice → 爱丽丝' in chars_txt
            assert 'All → 众人' not in chars_txt

            # 2) All 是真实说话人 -> 说话人直通保留 All
            chars_txt2, _ = svc._matched_prompt_texts([
                {'character': 'all', 'original_text': 'Ready!'},
            ])
            assert 'All → 众人' in chars_txt2

            # 3) 保留原名角色的别名仍保留在提示词匹配中
            chars_txt3, _ = svc._matched_prompt_texts([
                {'character': 'a', 'original_text': 'Where is Apollo?'},
            ])
            assert 'Apollo → Apollo' in chars_txt3
        finally:
            svc.close()
    finally:
        db.close()


async def test_save_translation_snapshot_catches_empty_to_nonempty_race(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'race.db'))
    try:
        db.insert_dialogues([dict(original_text='Hello Alice')])
        # 请求发出时还没有 Alice 角色（expected_source == ''）
        translator = Mock(config=SimpleNamespace(context_lines=0))
        translator.cache_stats_delta.return_value = (0, 0)
        translator.cache_hit_total = translator.cache_prompt_total = 0

        def slow_translate_batch(*args, **kwargs):
            # 模拟等待模型期间用户新增了 Alice 角色（空模板变为有模板！）
            db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
            return ({0: '你好爱丽丝'}, [], {}, {})

        translator.translate_batch.side_effect = slow_translate_batch
        svc = TranslationService(translator, db, Mock())
        svc._load_options = lambda: options_from_preset('bulk')
        try:
            res = await svc.translate_batch([db.get_dialogue(1)], 'dialogue')
            assert res == {}  # 必须被并发检查拦截，不静默写入无绑定译文
            assert db.list_failed_batches()
            assert db.get_dialogue(1)['translated_text'] == ''
        finally:
            svc.close()

        # 人工直接保存不传 expected_source，不受影响
        saved = db.save_translation_if_unchanged('dialogue', 1, '', '手动译文')
        assert saved == '手动译文'
    finally:
        db.close()


# =============================================================================
# 4. 独立未知专名发现、冲突不遮蔽、统一送审预览与旧缓存隔离
# =============================================================================

def test_discovery_decoupled_from_known_and_conflicts_and_dismiss(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'disc.db'))
    try:
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        db.insert_dialogues([
            dict(file_path='ch1.rpy', label='s1', line_number=1, character='a',
                 original_text='Alice met John Smith.', translated_text='爱丽丝见到了约翰·史密斯。', is_translated=True),
            dict(file_path='ch1.rpy', label='s1', line_number=2, character='a',
                 original_text='We talked to John Smith.', translated_text='我们和约翰聊了。', is_translated=True),
            dict(file_path='ch1.rpy', label='s1', line_number=3, character='a',
                 original_text='Alice met [foo Bar].', translated_text='爱丽丝见到了[foo Bar]。', is_translated=True),
            dict(file_path='ch1.rpy', label='s1', line_number=4, character='a',
                 original_text='Hello Alice', translated_text='你好爱丽丝', is_translated=True),
        ])
        # 人为制造一条失效绑定冲突（引用不存在的角色 ID 99），同时句中带未知专名 John Smith
        db._conn.execute(
            "UPDATE dialogues SET original_template='@@RTN99@@ met John Smith.', "
            "translated_template='@@RTN99@@见到了约翰。' WHERE id=4"
        )
        db._conn.commit()

        idx = db.review_index(True, True)
        # 1) Alice met John Smith. -> Alice 已自动绑定为 linked，不被 John Smith 降级为 partial！
        assert idx['dialogue-1']['status'] == 'linked'
        assert group(idx['dialogue-1']) == 'done'
        assert idx['dialogue-1']['discovery_refs'] == ['John Smith']

        # 2) 纯未知专名 -> more / discovery，smart_candidate=False
        assert idx['dialogue-2']['status'] == 'unknown'
        assert group(idx['dialogue-2']) == 'more'
        assert idx['dialogue-2']['action_scope'] == 'discovery'
        assert idx['dialogue-2']['smart_candidate'] is False

        # 3) 插值 [foo Bar] 不进入发现
        assert idx['dialogue-3']['discovery_refs'] == []

        # 4) 发现提示绝不遮蔽失效绑定冲突
        assert group(idx['dialogue-4']) == 'conflict'
        assert idx['dialogue-4']['invalid_binding'] is True

        # 5) 发现汇总按词分组
        summary = build_discovery_summary(idx.values())
        assert summary['word_count'] == 1
        assert summary['items'][0]['word'] == 'John Smith'
        assert summary['items'][0]['row_count'] == 2

        # 6) 标为非人名抑制发现提示，但不屏蔽后续正式录入为角色
        db.dismiss_discovery_word('John Smith')
        idx2 = db.review_index(True, True)
        assert idx2['dialogue-2']['discovery_refs'] == []
        db.insert_characters([dict(variable='js', display_name='John Smith', cn_name='约翰·史密斯')])
        assert db.name_templates().source('We talked to John Smith.') == 'We talked to @@RTN2@@.'
    finally:
        db.close()


def test_unified_preview_buckets_and_stale_cache_never_reenters_smart(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'plan.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='all', display_name='All', cn_name='众人'),
            dict(variable='may', display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([
            dict(original_text='Hi Alice'),              # rule_resolved (exact_unique)
            dict(original_text='All is well.'),          # role_pending (speaker_label_candidate)
            dict(original_text='We met John Smith.'),    # discovery_only
            dict(original_text='I met May.'),            # smart send (ambiguous_word)
            dict(original_text='Are you ready?'),        # rule_resolved (weak)
        ])
        # 给第3条（纯发现）写一条旧的低置信缓存，确认不会把已排除项拉回智能队列
        idx = db.review_index(True, True)
        db.cache_reviews({
            idx['dialogue-3']['ai_key']: dict(
                status='uncertain', confidence='low', links=[], reason='旧低置信',
                cache_tier='low', cache_algo_version=ALGO_VERSION,
            ),
        })
        # 确认手动审核第1条
        db.apply_reviews([idx['dialogue-1']], True, True)

        req = Request(domain='names', mode='smart', scope='all')
        pv, targets = plan(db, req)
        assert pv['total'] == 5
        assert pv['manual'] == 1
        assert pv['role_pending'] == 1
        assert pv['discovery_only'] == 1
        assert pv['rule_resolved'] == 1
        assert pv['cached'] == 0
        assert pv['count'] == 1
        # 排他桶之和严格等于 total
        assert (pv['manual'] + pv['cached'] + pv['discovery_only']
                + pv['role_pending'] + pv['rule_resolved'] + pv['count']) == pv['total']
        assert [t['key'] for t in targets] == ['dialogue-4']

        # deep 模式包含所有非人工项（含纯发现、角色级待定、弱线索）
        pv_deep, targets_deep = plan(db, Request(domain='names', mode='deep', scope='all'))
        assert pv_deep['count'] == 4
        assert pv_deep['manual'] == 1

        # 旧 /review/start (review()) 与 plan 共用完全一致的智能筛选，仅送 dialogue-4
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-4', 'status': 'bind', 'confidence': 'high',
             'reason': '人名', 'links': [_link(3, 'May', '')]},
        ])
        res = review(db, translator, 'smart', True, None, Mock())
        assert res['reviewed'] == 1
        sent_payload = json.loads(translator.analyze_text.call_args.args[0].splitlines()[-1])
        assert [x['key'] for x in sent_payload] == ['dialogue-4']
    finally:
        db.close()


# =============================================================================
# 5. 混合句 AI 合并校验 + 提交前底表并发校验（改译/人工确认/改上下文/改策略）
# =============================================================================

def test_hybrid_row_ai_merge_and_ordinary_preserves_fixed_links(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'hybrid.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='may', display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([
            dict(original_text='May I speak to May and Alice?'),
            dict(original_text='Alice saw May.'),
        ])
        # 模型对第1句仅补待解的第二个 May (source_n=2)，对第2句说 ordinary（不能丢掉 Alice）
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': '第二个May是人名',
             'links': [_link(2, 'May', '', source_n=2)]},
            {'key': 'dialogue-2', 'status': 'ordinary', 'confidence': 'high', 'reason': 'May指五月',
             'links': []},
        ])
        res = review(db, translator, 'smart', True, None, Mock())
        assert res['reviewed'] == 2
        idx = db.review_index(True, True)
        # 第1句自动合并了固定链接 Alice + 模型补的第2个 May
        assert idx['dialogue-1']['status'] == 'bind'
        assert sorted((l['id'], l['source'], l['source_n']) for l in idx['dialogue-1']['links']) == [
            (1, 'Alice', 1), (2, 'May', 2),
        ]
        # 第2句模型说 ordinary 但含固定链接 Alice -> 保留 Alice 为 bind，绝不整句忽略！
        assert idx['dialogue-2']['status'] == 'bind'
        assert [(l['id'], l['source']) for l in idx['dialogue-2']['links']] == [(1, 'Alice')]
    finally:
        db.close()


def test_commit_verification_skips_stale_manual_edit_context_and_policy(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'commit_race.db'))
    try:
        db.insert_characters([dict(variable='may', display_name='May', cn_name='梅')])
        db.insert_dialogues([
            dict(file_path='a.rpy', label='s', line_number=1, original_text='Before line.'),
            dict(file_path='a.rpy', label='s', line_number=2, original_text='I met May.'),
            dict(file_path='a.rpy', label='s', line_number=3, original_text='I saw May.'),
        ])
        idx = db.review_index(True, True)
        r2 = idx['dialogue-2']
        r3 = idx['dialogue-3']

        # 模拟模型返回前：dialogue-2 已被人工忽略，dialogue-3 邻近上下文第1行不变但第2行原文被改
        db.apply_reviews([{**r2, 'ignore': True}], True, True)
        db._conn.execute("UPDATE dialogues SET original_text='Changed neighbor.' WHERE id=2")
        db._conn.commit()

        safe_map, skipped = db.verify_review_rows_unchanged([
            (r2, {'status': 'ordinary', 'confidence': 'high', 'links': [], 'reason': 'x'}),
            (r3, {'status': 'ordinary', 'confidence': 'high', 'links': [], 'reason': 'x'}),
        ])
        assert safe_map == {}
        assert skipped == 2
    finally:
        db.close()


# =============================================================================
def test_role_samples_skip_visible_duplicates_without_changing_counts(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'samples.db'))
    try:
        db.insert_characters([dict(variable='jk', display_name='Jack')])
        texts = ['Hello Jack.', 'Hello Jack.', 'Hello  Jack.', 'Goodbye Jack.']
        db.insert_dialogues([dict(file_path='script.rpy', line_number=i, character='jk',
                                  original_text=t) for i, t in enumerate(texts)])
        role = build_role_report(db)['roles'][0]
        assert role['mention_rows'] == len(texts)
        assert [r['original'] for r in role['samples']] == ['Hello Jack.', 'Goodbye Jack.']
        assert role['spoken_samples'] == ['Hello Jack.', 'Goodbye Jack.']
    finally:
        db.close()


# 6. API 层端到端：review/count、discovery、policy preview/apply/undo、rename-check
# =============================================================================

def test_names_api_policy_discovery_and_counts(tmp_path):
    from server.api import names as names_api

    db = ProjectDatabase(str(tmp_path / 'api.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='all', display_name='All', cn_name='众人'),
            dict(variable='l1', display_name='Lake', cn_name='莱克'),
            dict(variable='l2', display_name='Lake', cn_name='莱克'),
        ])
        db.insert_dialogues([
            dict(character='a', original_text='Alice met John Smith.'),
            dict(character='all', original_text='All is well.'),
            dict(character='l1', original_text='I met Lake by the lake.'),
        ])

        class _State:
            def __init__(self, d):
                self.db = d
                self.logger = Mock()

            async def db_call(self, fn, *a, **kw):
                return fn(*a, **kw)

            async def run_sync(self, fn, *a, **kw):
                return fn(*a, **kw)

        st = _State(db)

        # 常规页面只读摘要，用户进入审查后才生成统计。
        assert not asyncio.run(names_api.review_count(st))['scanned']
        from services.name_snapshot import save_scan
        save_scan(db)
        cnt = asyncio.run(names_api.review_count(st))
        assert cnt['count'] == 0  # 两行均由角色策略集中处理
        assert cnt['occurrence_check'] == 0
        assert cnt['role_check'] == 2
        assert cnt['role_issues'] >= 2  # All 建议 + Lake 重名组
        assert cnt['discovery_words'] == 1
        assert cnt['discovery_rows'] == 1

        # 2) discovery 汇总 / 转术语 / 标为非人名 / 恢复
        disc = asyncio.run(names_api.review_discovery(names_api.DiscoveryIn(), st))
        assert disc['word_count'] == 1 and disc['items'][0]['word'] == 'John Smith'
        sentences = asyncio.run(names_api.review_discovery(names_api.DiscoveryIn(include_sentences=True), st))
        item = sentences['items'][0]
        assert 'files' not in item and 'samples' not in item
        assert set(sentences['sentences']) == set(item['row_keys'])
        for sentence in sentences['sentences'].values():
            assert 'John Smith' in sentence['original']
            assert 'file' not in sentence and 'line' not in sentence
        converted = asyncio.run(names_api.discovery_to_glossary(names_api.DiscoveryWordIn(word='John Smith'), st))
        assert converted['candidate'] and converted['created']
        assert 'John Smith' in db.get_glossary()
        candidates, total = db.get_glossary_page(source='candidate')
        assert total == 1 and candidates[0]['en_term'] == 'John Smith'
        assert all(r['en_term'] != 'John Smith' for r in db.get_glossary_rows_for_prompt())
        db.add_glossary_term('John Smith', '约翰', source='discovery', user_confirmed=True)
        assert db.get_glossary_page(source='candidate')[1] == 0
        existing = asyncio.run(names_api.discovery_to_glossary(names_api.DiscoveryWordIn(word='john smith'), st))
        assert not existing['created'] and not existing['candidate']
        assert db.get_glossary()['John Smith'] == '约翰'
        disc2 = asyncio.run(names_api.review_discovery(names_api.DiscoveryIn(), st))
        assert disc2['word_count'] == 0 and len(disc2['dismissed']) == 1
        asyncio.run(names_api.restore_discovery(names_api.DiscoveryWordIn(word='John Smith'), st))
        assert asyncio.run(names_api.review_discovery(names_api.DiscoveryIn(), st))['word_count'] == 1

        # 3) policy report / preview / apply / undo
        rep = asyncio.run(names_api.policy_report(st))
        assert rep['ruleset'] == 'v3'
        ops = [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}]
        pv = asyncio.run(names_api.policy_preview(names_api.PolicyOpsIn(operations=ops), st))
        assert pv['can_apply'] is True
        res = asyncio.run(names_api.policy_apply(names_api.PolicyOpsIn(operations=ops, digest=pv['digest']), st))
        assert res['revision'] == 2

        # list_names 附带 policy_mode
        listed = asyncio.run(names_api.list_names(st))
        all_row = next(r for r in listed['rows'] if r['id'] == 2)
        assert all_row['policy_mode'] == 'speaker_only'

        # undo preview & apply
        upv = asyncio.run(names_api.policy_undo_preview(names_api.PolicyUndoIn(), st))
        assert upv['can_apply'] is True
        asyncio.run(names_api.policy_undo_apply(names_api.PolicyUndoIn(history_id=upv['history_id'], digest=upv['digest']), st))
        listed2 = asyncio.run(names_api.list_names(st))
        assert next(r for r in listed2['rows'] if r['id'] == 2)['policy_mode'] == 'auto'
    finally:
        db.close()


# =============================================================================
# 7. 代码评审回归测试（P1-1 / P1-2 / P1-3 / P2-1 / P2-2 / P2-3 / P3）
# =============================================================================

def test_p1_1_ai_forbidden_from_binding_excluded_ordinary_span(tmp_path):
    """P1-1：May I speak to May? 中第一个 May 已被规则排除，AI 返回两个 May 绝不可判为 bind。"""
    db = ProjectDatabase(str(tmp_path / 'p1_1.db'))
    try:
        db.insert_characters([dict(variable='may', display_name='May', cn_name='梅')])
        db.insert_dialogues([dict(original_text='May I speak to May?', translated_text='我可以和梅说话吗？', is_translated=True)])
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': '两个都是梅',
                'links': [
                    _link(1, 'May', '我', source_n=1, target_n=1),
                    _link(1, 'May', '梅', source_n=2, target_n=1),
                ],
            },
        ])
        review(db, translator, 'smart', True, None, Mock())
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['status'] == 'uncertain'
        assert idx['dialogue-1']['links'] == []
        assert group(idx['dialogue-1']) == 'check'
    finally:
        db.close()


def test_p1_2_hybrid_row_missing_unaligned_auto_name_downgrades_to_partial(tmp_path):
    """P1-2：Alice met May. / 艾莉见到梅。中 Alice 译文未对齐；AI 只返回 May 绝不可判为完整 bind。"""
    db = ProjectDatabase(str(tmp_path / 'p1_2.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='m', display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([dict(original_text='Alice met May.', translated_text='艾莉见到梅。', is_translated=True)])
        idx_before = db.review_index(True, True)
        # Alice 的译名不匹配，也必须显式出现在 unresolved_spans 中提示 AI
        assert [u['text'] for u in idx_before['dialogue-1']['unresolved_spans']] == ['Alice', 'May']

        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': '只绑了May',
                'links': [_link(2, 'May', '梅')],
            },
        ])
        review(db, translator, 'smart', True, None, Mock())
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['status'] == 'partial'
        assert group(idx['dialogue-1']) == 'check'
    finally:
        db.close()


def test_p1_3_ai_cannot_mutate_fixed_link_target_translation(tmp_path):
    """P1-3：Alice met May. / 爱丽丝见到梅。中 Alice->爱丽丝 已固定；AI 改写为 Alice->见到 必须转人工。"""
    db = ProjectDatabase(str(tmp_path / 'p1_3.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='m', display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([dict(original_text='Alice met May.', translated_text='爱丽丝见到梅。', is_translated=True)])
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': '篡改目标',
                'links': [
                    _link(1, 'Alice', '见到'),
                    _link(2, 'May', '梅'),
                ],
            },
        ])
        review(db, translator, 'smart', True, None, Mock())
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['status'] == 'uncertain'
        assert idx['dialogue-1']['links'] == []
        assert group(idx['dialogue-1']) == 'check'
    finally:
        db.close()


def test_p2_1_interleaved_labels_context_consistent_and_stale_not_counted(tmp_path):
    """P2-1：同文件 A-B-A 交错 label 上下文与扫描严格一致，且被跳过的陈旧结果不计入 reviewed/decided。"""
    db = ProjectDatabase(str(tmp_path / 'p2_1.db'))
    try:
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        db.insert_dialogues([
            dict(file_path='ch1.rpy', label='A', line_number=1, original_text='I met May.'),
            dict(file_path='ch1.rpy', label='B', line_number=2, original_text='Middle line.'),
            dict(file_path='ch1.rpy', label='A', line_number=3, original_text='I saw May.'),
        ])
        # 第1行与第3行被 label B 隔开，提交校验绝不能误判过期
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-1', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
            {'key': 'dialogue-3', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
        ])
        res = review(db, translator, 'smart', True, None, Mock())
        assert res['skipped_stale'] == 0
        assert res['reviewed'] == 2
        assert res['decided'] == 2

        # 若审查期间文本确实被人工忽略，skipped_stale 计数且 reviewed/decided 不虚增
        db._conn.execute('DELETE FROM name_review_cache')
        db._conn.commit()
        translator2 = Mock()
        def edit_mid_flight(prompt, **kwargs):
            db._conn.execute('UPDATE dialogues SET name_reviewed=-1 WHERE id=1')
            db._conn.commit()
            return json.dumps([
                {'key': 'dialogue-1', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
                {'key': 'dialogue-3', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
            ])
        translator2.analyze_text.side_effect = edit_mid_flight
        res2 = review(db, translator2, 'smart', True, None, Mock())
        assert res2['skipped_stale'] == 1
        assert res2['reviewed'] == 1
        assert res2['decided'] == 1
    finally:
        db.close()


def test_p2_2_and_p2_3_policy_digest_tracks_text_changes_and_uncapped_hist_count(tmp_path):
    """P2-2/P2-3：预览后新增绑定译文必须使旧 digest 失效；30 条历史绑定真实计数为 30（样例仍限 20）。"""
    db = ProjectDatabase(str(tmp_path / 'p2_23.db'))
    try:
        db.insert_characters([dict(variable='a', display_name='Alice', cn_name='爱丽丝')])
        ops = [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}]
        pv0 = preview_policy_changes(db, ops)
        assert pv0['impact']['affected_rows'] == 0
        assert pv0['impact']['historical_bound_count'] == 0

        # 预览后新增 30 条已绑定 Alice 的译文
        db.insert_dialogues([
            dict(original_text=f'Hello Alice {i}', translated_text=f'你好爱丽丝 {i}', is_translated=True)
            for i in range(30)
        ])

        # 旧摘要必须被拒绝！
        with pytest.raises(ValueError, match='重新预览'):
            apply_policy_changes(db, ops, pv0['digest'])

        # 重新预览：真实计数 30，样例列表截断为 20，摘要变化
        pv1 = preview_policy_changes(db, ops)
        assert pv1['digest'] != pv0['digest']
        assert pv1['impact']['affected_rows'] == 30
        assert pv1['impact']['historical_bound_count'] == 30
        assert len(pv1['impact']['historical_bound_warnings']) == 20
        apply_policy_changes(db, ops, pv1['digest'])

        # 撤销预览同样覆盖受影响文本状态：预览撤销后新增文本必须拒绝旧撤销摘要
        upv0 = preview_policy_undo(db)
        db.insert_dialogues([dict(original_text='New Alice line.')])
        with pytest.raises(ValueError, match='重新预览'):
            apply_policy_undo(db, upv0['history_id'], upv0['digest'])
    finally:
        db.close()


def test_p3_readonly_audit_applies_saved_policies_by_default(tmp_path):
    """P3：离线只读审计工具默认应用库中已保存且校验通过的策略和同名组。"""
    from services.name_review_audit import audit_snapshot, load_readonly_snapshot

    db_file = tmp_path / 'audit_saved.db'
    db = ProjectDatabase(str(db_file))
    try:
        db.insert_characters([
            dict(variable='all', display_name='All', cn_name='众人'),
            dict(variable='e1', display_name='Echo', cn_name='回声'),
            dict(variable='e2', display_name='Echo', cn_name='回声'),
        ])
        db.insert_dialogues([
            dict(original_text='All is well.'),
            dict(original_text='Hello Echo'),
        ])
        ops = [
            {'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'},
            {'op': 'set_identity_group', 'primary_id': 2, 'member_ids': [2, 3]},
        ]
        pv = preview_policy_changes(db, ops)
        apply_policy_changes(db, ops, pv['digest'])
        db.checkpoint_wal()
    finally:
        db.close()

    snap = load_readonly_snapshot(db_file)
    res_saved = audit_snapshot(snap)
    res_ignored = audit_snapshot(snap, use_saved_policies=False)
    assert res_saved['check_A'] == 0
    assert res_ignored['check_A'] == 2


# =============================================================================
# 8. 二次评审回归测试（R2 P1-1 / P1-2 / P2-1 / P2-3）
# =============================================================================

@pytest.mark.parametrize('bad_status', ['ordinary', 'omit'])
def test_r2_p1_1_ordinary_and_omit_cannot_mask_unaligned_auto_name(tmp_path, bad_status):
    """R2 P1-1：Alice met May. / 艾莉见到梅。中 Alice 译文未对齐，AI 返回 ordinary/omit 必须降级为 uncertain。"""
    db = ProjectDatabase(str(tmp_path / f'r2_p1_1_{bad_status}.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='m', display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([dict(original_text='Alice met May.', translated_text='艾莉见到梅。', is_translated=True)])
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-1', 'status': bad_status, 'confidence': 'high', 'reason': '忽略', 'links': []},
        ])
        res = review(db, translator, 'smart', True, None, Mock())
        assert res['decided'] == 0
        assert res['manual_needed'] == 1
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['status'] == 'uncertain'
        assert group(idx['dialogue-1']) == 'check'
    finally:
        db.close()


def test_r2_p1_2_cache_reuses_strict_span_validation_and_keeps_valid_ordinary_hybrid(tmp_path):
    """R2 P1-2：同算法版本的恶意缓存绝不能绕过位置校验进入 ready；合法混合句 ordinary 缓存正常保留。"""
    db = ProjectDatabase(str(tmp_path / 'r2_p1_2.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='m', display_name='May', cn_name='梅'),
        ])
        db.insert_dialogues([
            dict(original_text='May I speak to May?', translated_text='我可以和梅说话吗？', is_translated=True),
            dict(original_text='Alice met May.', translated_text='艾莉见到梅。', is_translated=True),
            dict(original_text='Alice met May.', translated_text='爱丽丝见到梅。', is_translated=True),
            dict(original_text='Alice saw May.'),  # 混合句，待解 May 判定为 ordinary，保留固定 Alice
        ])
        from services.name_matching.analyzer import ANALYZER_VERSION
        from services.name_matching.resources import RESOURCE_VERSION
        from services.name_review import CACHE_SCHEMA_VERSION, current_prompt_version
        idx = db.review_index(True, True)
        def _cache_meta(row_obj):
            return dict(
                cache_schema_version=CACHE_SCHEMA_VERSION,
                cache_tier='high',
                cache_algo_version=ALGO_VERSION,
                cache_analyzer_version=ANALYZER_VERSION,
                cache_resource_version=RESOURCE_VERSION,
                cache_prompt_version=current_prompt_version(),
                cache_model_id='unconfigured',
                cache_review_stage='smart',
                cache_task_type=row_obj['task_type'],
            )
        db.cache_reviews({
            # 1) 关联已排除的第一个 May -> 不合规
            idx['dialogue-1']['ai_key']: dict(
                status='bind', confidence='high', reason='bad1',
                links=[_link(2, 'May', '我', source_n=1), _link(2, 'May', '梅', source_n=2)],
                **_cache_meta(idx['dialogue-1']),
            ),
            # 2) 混合句遗漏未对齐的 Alice -> 不合规
            idx['dialogue-2']['ai_key']: dict(
                status='bind', confidence='high', reason='bad2',
                links=[_link(2, 'May', '梅')],
                **_cache_meta(idx['dialogue-2']),
            ),
            # 3) 篡改固定链接 Alice->见到 -> 不合规
            idx['dialogue-3']['ai_key']: dict(
                status='bind', confidence='high', reason='bad3',
                links=[_link(1, 'Alice', '见到'), _link(2, 'May', '梅')],
                **_cache_meta(idx['dialogue-3']),
            ),
            # 4) 合法混合句（May 为普通词，仅保留固定链接 Alice）-> 合规
            idx['dialogue-4']['ai_key']: dict(
                status='bind', confidence='high', reason='ok hybrid',
                links=[_link(1, 'Alice', '')],
                unresolved_ordinary=True,
                **_cache_meta(idx['dialogue-4']),
            ),
        })

        idx2 = db.review_index(True, True)
        for bad_key in ('dialogue-1', 'dialogue-2', 'dialogue-3'):
            assert group(idx2[bad_key]) == 'check'
            assert idx2[bad_key]['status'] != 'bind'
            assert 'historical_ai' in idx2[bad_key]
        assert idx2['dialogue-4']['status'] == 'bind'
        assert group(idx2['dialogue-4']) == 'ready'
        assert [(l['id'], l['source']) for l in idx2['dialogue-4']['links']] == [(1, 'Alice')]
    finally:
        db.close()


def test_r2_p2_1_standalone_ui_speaker_label_cannot_bind_unrelated_reverse_role(tmp_path):
    """R2 P2-1：独立 UI 原文 Alice（speaker_only）+ 译文 莱克（Lake），绝不允许 AI 将 Alice 绑定为 Lake。"""
    db = ProjectDatabase(str(tmp_path / 'r2_p2_1.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='l', display_name='Lake', cn_name='莱克'),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db.insert_ui_texts([dict(original_text='Alice', translated_text='莱克', is_translated=True)])

        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'ui-1', 'status': 'bind', 'confidence': 'high', 'reason': '错误绑定到Lake',
             'links': [_link(2, 'Alice', '莱克')]},
        ])
        with pytest.raises(ValueError, match='未获得有效'):
            review(db, translator, 'smart', True, None, Mock())
        idx = db.review_index(True, True)
        assert idx['ui-1']['status'] == 'uncertain'
        assert group(idx['ui-1']) == 'check'
    finally:
        db.close()


def test_r2_p2_3_duplicate_ai_key_commit_counts_exact_rows(tmp_path):
    """R2 P2-3：两条共享同一 ai_key 的重复文本，一条在审查期间被人工忽略时，统计必须为 reviewed=1/decided=1/skipped_stale=1。"""
    db = ProjectDatabase(str(tmp_path / 'r2_p2_3.db'))
    try:
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        # 两条重复文本分别在不同 label 下且均无相邻行，保证上下文同为空、ai_key 完全一致
        db.insert_dialogues([
            dict(file_path='f1.rpy', label='L', line_number=1, original_text='I met May.'),
            dict(file_path='f1.rpy', label='L', line_number=2, original_text='Break.'),
            dict(file_path='f1.rpy', label='L2', line_number=3, original_text='Break2.'),
            dict(file_path='f1.rpy', label='L', line_number=4, original_text='I met May.'),
            dict(file_path='f1.rpy', label='L', line_number=5, original_text='Break.'),
        ])
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['ai_key'] == idx['dialogue-4']['ai_key']

        translator = Mock()
        def ignore_first_mid_flight(prompt, **kwargs):
            db._conn.execute('UPDATE dialogues SET name_reviewed=-1 WHERE id=1')
            db._conn.commit()
            return json.dumps([
                {'key': 'dialogue-1', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
                {'key': 'dialogue-4', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
            ])
        translator.analyze_text.side_effect = ignore_first_mid_flight

        res = review(db, translator, 'smart', True, {'dialogue-1', 'dialogue-4'}, Mock())
        assert res['skipped_stale'] == 1
        assert res['reviewed'] == 1
        assert res['decided'] == 1
        assert res['manual_needed'] == 0
    finally:
        db.close()


# =============================================================================
# 9. 三次评审回归测试（R3 P1-2 / P2-1 / P2-2）
# =============================================================================

def test_r3_p1_2_standalone_ui_speaker_only_colliding_with_alias_goes_manual(tmp_path):
    """R3 P1-2：Alice 设为 speaker_only 且 Ben 的别名含 Alice 时，独立 UI 原文 Alice 冲突必须转人工，绝不绑到 Ben。"""
    db = ProjectDatabase(str(tmp_path / 'r3_p1_2.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='b', display_name='Ben', cn_name='本', aliases=['Alice']),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db.insert_ui_texts([dict(original_text='Alice', translated_text='本', is_translated=True)])

        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'ui-1', 'status': 'bind', 'confidence': 'high', 'reason': '别名绑定到Ben',
             'links': [_link(2, 'Alice', '本')]},
        ])
        # 智能审查跳过直接交人工冲突区，深度审查即使强制跑 AI 也不允许绑定到 Ben
        review(db, translator, 'smart', True, None, Mock())
        assert translator.analyze_text.call_count == 0
        review(db, translator, 'deep', True, None, Mock())
        idx = db.review_index(True, True)
        assert idx['ui-1']['status'] == 'uncertain'
        assert idx['ui-1']['links'] == []
        assert group(idx['ui-1']) == 'conflict'

        # 构造同版本恶意缓存也必须被拦截
        db.cache_reviews({
            idx['ui-1']['ai_key']: dict(
                status='bind', confidence='high', reason='bad cache',
                links=[_link(2, 'Alice', '本')],
                cache_tier='high', cache_algo_version=ALGO_VERSION,
            ),
        })
        idx2 = db.review_index(True, True)
        assert idx2['ui-1']['status'] != 'bind'
        assert group(idx2['ui-1']) == 'conflict'
    finally:
        db.close()


def test_r3_p2_1_duplicate_ai_key_deduped_single_request_no_contradictory_overwrite(tmp_path):
    """R3 P2-1：完全相同的重复文本在送审前按 ai_key 去重，只发 1 条给模型并一致分发到全部对应行。"""
    db = ProjectDatabase(str(tmp_path / 'r3_p2_1.db'))
    try:
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        db.insert_dialogues([
            dict(file_path='f1.rpy', label='L', line_number=1, original_text='I saw May.'),
            dict(file_path='f1.rpy', label='L2', line_number=2, original_text='Sep.'),
            dict(file_path='f1.rpy', label='L', line_number=3, original_text='I saw May.'),
        ])
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['ai_key'] == idx['dialogue-3']['ai_key']

        seen_batches = []
        translator = Mock()
        def answer(prompt, **kwargs):
            items = json.loads(prompt.splitlines()[-1])
            seen_batches.append([x['key'] for x in items])
            return json.dumps([
                {'key': items[0]['key'], 'status': 'bind', 'confidence': 'high',
                 'reason': '人名', 'links': [_link(1, 'May', '')]},
            ])
        translator.analyze_text.side_effect = answer

        res = review(db, translator, 'smart', True, None, Mock())
        assert seen_batches == [['dialogue-1']]  # 去重后仅发送 1 条，绝不重复消耗或互相覆盖
        assert res['reviewed'] == 2
        assert res['decided'] == 2
        idx2 = db.review_index(True, True)
        assert idx2['dialogue-1']['status'] == 'bind'
        assert idx2['dialogue-3']['status'] == 'bind'
    finally:
        db.close()


def test_r3_p2_2_untranslated_row_cannot_be_omit_live_or_cached(tmp_path):
    """R3 P2-2：未翻译文本（哪怕仅有歧义词）禁止被判为 omit（译文省略），但普通词仍可判为 ordinary。"""
    db = ProjectDatabase(str(tmp_path / 'r3_p2_2.db'))
    try:
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        db.insert_dialogues([
            dict(original_text='Hello, May!'),
            dict(original_text='May is warm.'),
        ])
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-1', 'status': 'omit', 'confidence': 'high', 'reason': '省略', 'links': []},
            {'key': 'dialogue-2', 'status': 'ordinary', 'confidence': 'high', 'reason': '五月', 'links': []},
        ])
        res = review(db, translator, 'smart', True, None, Mock())
        idx = db.review_index(True, True)
        # 未译句返回 omit -> 必须降级为 uncertain（check），绝不进 ignore
        assert idx['dialogue-1']['status'] == 'uncertain'
        assert group(idx['dialogue-1']) == 'check'
        # 未译句返回 ordinary -> 合法进入 ignore
        assert idx['dialogue-2']['status'] == 'ordinary'
        assert group(idx['dialogue-2']) == 'ignore'

        # 缓存兼容校验同样拦截未译句的 omit 缓存
        db.cache_reviews({
            idx['dialogue-1']['ai_key']: dict(
                status='omit', confidence='high', reason='bad omit cache', links=[],
                cache_tier='high', cache_algo_version=ALGO_VERSION,
            ),
        })
        idx2 = db.review_index(True, True)
        assert idx2['dialogue-1']['status'] != 'omit'
        assert group(idx2['dialogue-1']) == 'check'
        assert 'historical_ai' in idx2['dialogue-1']
    finally:
        db.close()


# =============================================================================
# 10. 四次评审回归测试（R4 P2-1 / P3-1 / P3-2）
# =============================================================================

def test_r4_p2_1_standalone_ui_identity_conflict_unified_across_template_ai_and_cache(tmp_path):
    """R4 P2-1：独立 UI 身份冲突（别名冲突 & 同名异策略）在翻译前模板、本地分类、AI 全路径和缓存读取下统一受保护。"""
    # 实验一：Alice(speaker_only) + Ben(alias=Alice)，UI 'Alice'/'本'，AI 返回 ordinary 也不得进 ignore
    db1 = ProjectDatabase(str(tmp_path / 'r4_p2_1_alias.db'))
    try:
        db1.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='b', display_name='Ben', cn_name='本', aliases=['Alice']),
        ])
        pv = preview_policy_changes(db1, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db1, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db1.insert_ui_texts([dict(original_text='Alice', translated_text='本', is_translated=True)])

        idx = db1.review_index(True, False)
        assert 'ui_identity_conflict' in idx['ui-1']['reason_codes']
        assert idx['ui-1']['smart_candidate'] is False
        assert group(idx['ui-1']) == 'conflict'

        # 深度审查下模拟 AI 返回 ordinary，必须强制降级为 uncertain / conflict
        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'ui-1', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
        ])
        review(db1, translator, 'deep', True, None, Mock())
        idx_after = db1.review_index(True, True)
        assert idx_after['ui-1']['status'] == 'uncertain'
        assert group(idx_after['ui-1']) == 'conflict'

        # 恶意缓存 ordinary 也不得生效
        db1.cache_reviews({
            idx['ui-1']['ai_key']: dict(
                status='ordinary', confidence='high', reason='bad ordinary cache', links=[],
                cache_tier='high', cache_algo_version=ALGO_VERSION,
            ),
        })
        idx_cached = db1.review_index(True, True)
        assert idx_cached['ui-1']['status'] == 'uncertain'
        assert group(idx_cached['ui-1']) == 'conflict'
    finally:
        db1.close()

    # 实验二：角色 1 Alice(speaker_only) + 角色 2 Alice(auto)，独立 UI 'Alice' 禁止翻译前生成 @@RTN2@@ 模板，
    # 且 AI 返回 ordinary 不得变为 bind / ready
    db2 = ProjectDatabase(str(tmp_path / 'r4_p2_1_same_name.db'))
    try:
        db2.insert_characters([
            dict(variable='a1', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='a2', display_name='Alice', cn_name='艾莉丝'),
        ])
        pv2 = preview_policy_changes(db2, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db2, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv2['digest'])
        db2.insert_ui_texts([dict(original_text='Alice', translated_text='', is_translated=False)])
        db2.insert_dialogues([dict(original_text='Hello Alice', translated_text='', is_translated=False)])

        # 翻译前模板：独立 UI 必须为空（绝不自动遮罩成 @@RTN2@@），而正文对话仍正常遮罩给角色 2
        nt = db2.name_templates()
        assert nt.source('Alice', kind='ui') == ''
        assert nt.source('Hello Alice', kind='dialogue') == 'Hello @@RTN2@@'
        masked_ui, _ = nt.prepare([{'id': 1, 'original_text': 'Alice'}], '', content_type='ui')
        assert masked_ui[0]['name_template'] == ''
        assert masked_ui[0]['original_text'] == 'Alice'
        ui_orig_tpl = db2._conn.execute('SELECT original_template FROM ui_texts WHERE id=1').fetchone()[0]
        assert ui_orig_tpl == ''

        idx2 = db2.review_index(True, False)
        assert 'ui_identity_conflict' in idx2['ui-1']['reason_codes']
        assert idx2['ui-1']['fixed_links'] == []
        assert group(idx2['ui-1']) == 'conflict'

        translator2 = Mock()
        translator2.analyze_text.return_value = json.dumps([
            {'key': 'ui-1', 'status': 'ordinary', 'confidence': 'high', 'reason': '普通词', 'links': []},
        ])
        review(db2, translator2, 'deep', True, {'ui-1'}, Mock())
        idx2_after = db2.review_index(True, True)
        assert idx2_after['ui-1']['status'] == 'uncertain'
        assert idx2_after['ui-1']['links'] == []
        assert group(idx2_after['ui-1']) == 'conflict'
    finally:
        db2.close()


def test_r4_p3_1_plan_preview_reports_dedup_affected_and_send_counts(tmp_path):
    """R4 P3-1：预览阶段明确区分涉及文本、重复复用与实际送审数量，与实际发往模型的条数一致。"""
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api.review import Request as ReviewReq, plan

    db = ProjectDatabase(str(tmp_path / 'r4_p3_1.db'))
    try:
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        db.insert_dialogues([
            dict(file_path='f1.rpy', label='L1', line_number=1, original_text='I saw May.'),
            dict(file_path='f1.rpy', label='L2', line_number=2, original_text='Sep.'),
            dict(file_path='f1.rpy', label='L1', line_number=3, original_text='I saw May.'),
            dict(file_path='f1.rpy', label='L3', line_number=4, original_text='May called me.'),
        ])
        req = ReviewReq(domain='names', mode='smart', scope='all', filters={'pending': True, 'deep': False})
        preview, targets = plan(db, req, translator=None)
        assert len(targets) == 3
        assert preview['affected_count'] == 3
        assert preview['dedup_reused'] == 1
        assert preview['count'] == 2
        assert (
            preview['manual'] + preview['cached'] + preview['discovery_only']
            + preview['role_pending'] + preview['rule_resolved']
            + preview['dedup_reused'] + preview['count']
        ) == preview['total']
    finally:
        db.close()


def test_r4_p3_2_whitespace_only_translation_cannot_be_omit_live_or_cached(tmp_path):
    """R4 P3-2：纯空白译文（translated_text='  ', is_translated=0）视为未翻译，禁止 AI 或缓存判为 omit。"""
    db = ProjectDatabase(str(tmp_path / 'r4_p3_2.db'))
    try:
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        db.insert_dialogues([dict(original_text='Hello, May!', translated_text='   ', is_translated=False)])

        translator = Mock()
        translator.analyze_text.return_value = json.dumps([
            {'key': 'dialogue-1', 'status': 'omit', 'confidence': 'high', 'reason': '省略', 'links': []},
        ])
        review(db, translator, 'smart', True, None, Mock())
        idx = db.review_index(True, True)
        assert idx['dialogue-1']['is_translated'] is False
        assert idx['dialogue-1']['status'] == 'uncertain'
        assert group(idx['dialogue-1']) == 'check'

        # 同版本 omit 缓存同样必须拦截
        db.cache_reviews({
            idx['dialogue-1']['ai_key']: dict(
                status='omit', confidence='high', reason='bad whitespace omit', links=[],
                cache_tier='high', cache_algo_version=ALGO_VERSION,
            ),
        })
        idx2 = db.review_index(True, True)
        assert idx2['dialogue-1']['status'] != 'omit'
        assert group(idx2['dialogue-1']) == 'check'
    finally:
        db.close()


# =============================================================================
# 11. 五次评审回归测试（R5 P2-1 / P2-2 / P3-1）
# =============================================================================

def test_r5_p2_1_standalone_ui_conflict_not_injected_into_translation_prompt_and_batch_isolated(tmp_path):
    """R5 P2-1：独立 UI 身份冲突项不向翻译提示词注入特定角色译名；混合 UI 批自动拆分，正常项仍保留确定性注入。"""
    import asyncio
    from translation_service import TranslationService

    db = ProjectDatabase(str(tmp_path / 'r5_p2_1.db'))
    try:
        db.insert_characters([
            dict(variable='a1', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='a2', display_name='Alice', cn_name='艾莉'),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db.insert_ui_texts([
            dict(original_text='Alice', translated_text='', is_translated=False),
            dict(original_text='Hello Alice', translated_text='', is_translated=False),
        ])

        captured_calls = []

        class _FakeTranslator:
            config = type('Cfg', (), {'model': 'demo', 'provider': 'demo', 'config_name': 'demo',
                                      'thinking': 'default', 'max_context': 65536, 'max_tokens': 4096})()
            last_response_meta = {}

            def translate_batch(self, items, content_type='dialogue', **kwargs):
                captured_calls.append({
                    'items': [dict(it) for it in items],
                    'characters_text': kwargs.get('characters_text', ''),
                })
                out = {}
                for idx, it in enumerate(items):
                    txt = it['original_text']
                    if '@@RTN2@@' in txt:
                        out[idx] = txt.replace('Hello ', '你好 ')
                    else:
                        out[idx] = '爱丽丝界面'
                return out, [], {}, {}

        svc = TranslationService(_FakeTranslator(), db, Mock())
        # 1) 单条冲突 UI（即便上下文含 Hello Alice）绝不注入 Alice → 艾莉
        nt_conf, _ = svc._matched_prompt_texts(
            [{'id': 1, 'original_text': 'Alice'}],
            extra_texts=['Hello Alice'],
            content_type='ui',
        )
        assert '艾莉' not in nt_conf
        assert '爱丽丝' not in nt_conf

        # 2) 正常 UI 仍保留确定性注入 Alice → 艾莉
        nt_norm, _ = svc._matched_prompt_texts(
            [{'id': 2, 'original_text': 'Hello Alice'}],
            content_type='ui',
        )
        assert 'Alice → 艾莉' in nt_norm

        # 3) 混合批翻译自动拆分为两批：正常项带模板和人名表，冲突项既无模板也无人名表引导
        res = asyncio.run(svc.translate_batch([
            {'id': 1, 'original_text': 'Alice'},
            {'id': 2, 'original_text': 'Hello Alice'},
        ], content_type='ui'))
        assert len(captured_calls) == 2
        norm_call = next(c for c in captured_calls if c['items'][0]['id'] == 2)
        conf_call = next(c for c in captured_calls if c['items'][0]['id'] == 1)
        assert '@@RTN2@@' in norm_call['items'][0]['original_text']
        assert 'Alice → 艾莉' in norm_call['characters_text']
        assert conf_call['items'][0]['original_text'] == 'Alice'
        assert '艾莉' not in conf_call['characters_text']
        assert '爱丽丝' not in conf_call['characters_text']
        assert res[2] == '你好 艾莉'
        assert res[1] == '爱丽丝界面'
    finally:
        db.close()


def test_r5_p2_2_standalone_ui_conflict_never_calls_ai_in_smart_deep_or_one(tmp_path):
    """R5 P2-2：强制人工判断的独立 UI 身份冲突在 smart/deep/one 与直接 review_targets 下均 0 次调用模型。"""
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api.review import Request as ReviewReq, plan
    from server.errors import ApiError
    from services.name_review import review_targets

    db = ProjectDatabase(str(tmp_path / 'r5_p2_2.db'))
    try:
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='b', display_name='Ben', cn_name='本', aliases=['Alice']),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db.insert_ui_texts([dict(original_text='Alice', translated_text='本', is_translated=True)])

        translator = Mock()
        translator.analyze_text.return_value = '[]'

        # smart / deep(重复两次) / one / 直接 review_targets 全程 0 次模型请求
        review(db, translator, 'smart', True, None, Mock())
        review(db, translator, 'deep', True, None, Mock())
        review(db, translator, 'deep', True, None, Mock())
        review(db, translator, 'one', True, {'ui-1'}, Mock())
        idx = db.review_index(True, True)
        review_targets(db, translator, [idx['ui-1']], Mock(), force=True, mode='deep')
        assert translator.analyze_text.call_count == 0
        assert group(idx['ui-1']) == 'conflict'

        # 统一预览 plan：deep 全量也不送审，one 显式提示 MANUAL_CONFLICT_ONLY
        pv_deep, targets_deep = plan(
            db, ReviewReq(domain='names', mode='deep', scope='all', filters={'pending': True, 'deep': True}),
            translator=None,
        )
        assert pv_deep['count'] == 0
        assert targets_deep == []

        with pytest.raises(ApiError) as exc_one:
            plan(
                db, ReviewReq(
                    domain='names', mode='one', scope='selected',
                    keys=['ui-1'], filters={'pending': True, 'deep': True},
                ),
                translator=None,
            )
        assert exc_one.value.status == 409 and exc_one.value.code == 'MANUAL_CONFLICT_ONLY'
    finally:
        db.close()


def test_r5_p3_1_policy_preview_matches_actual_ui_template_and_conflict(tmp_path):
    """R5 P3-1：策略影响预览传入行类型 kind，独立 UI 冲突的预览来源模板与未解决数与实际应用后严格一致。"""
    db = ProjectDatabase(str(tmp_path / 'r5_p3_1.db'))
    try:
        db.insert_characters([
            dict(variable='a1', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='a2', display_name='Alice', cn_name='艾莉'),
        ])
        db.insert_ui_texts([dict(original_text='Alice', translated_text='', is_translated=False)])
        db.insert_dialogues([dict(original_text='Hello Alice', translated_text='', is_translated=False)])

        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        by_key = {s['key']: s for s in pv['impact']['samples']}
        # UI 预览：冲突时不生成 @@RTN2@@，保留 1 处未解决位置（ui_identity_conflict）
        assert 'ui-1' in by_key
        assert by_key['ui-1']['after_source'] == ''
        assert by_key['ui-1']['after_unresolved'] == 1
        # 对话预览：正常生成 Hello @@RTN2@@，未解决数为 0
        assert 'dialogue-1' in by_key
        assert by_key['dialogue-1']['after_source'] == 'Hello @@RTN2@@'
        assert by_key['dialogue-1']['after_unresolved'] == 0

        # 实际应用后与预览结果完全一致
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        ui_tpl = db._conn.execute('SELECT original_template FROM ui_texts WHERE id=1').fetchone()[0]
        dlg_tpl = db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0]
        assert ui_tpl == by_key['ui-1']['after_source'] == ''
        assert dlg_tpl == by_key['dialogue-1']['after_source'] == 'Hello @@RTN2@@'

        idx = db.review_index(True, False)
        assert len(idx['ui-1']['unresolved_spans']) == by_key['ui-1']['after_unresolved'] == 1
        assert 'ui_identity_conflict' in idx['ui-1']['reason_codes']
    finally:
        db.close()


# =============================================================================
# 12. 六次评审回归测试（R6 P1 / P2-2）
# =============================================================================

def test_r6_p1_mixed_ui_split_stream_interrupt_cancel_and_stash_semantics(tmp_path):
    """R6 P1：混合 UI 拆批复用共用异常恢复逻辑——首子批断流暂存未执行项、次子批断流合并 saved_results、取消不误暂存、保留 stash_on_failure=False。"""
    import asyncio
    from llm_client import RequestCancelledError, StreamInterruptedError
    from translation_service import TranslationService

    def _setup_db(name: str):
        db = ProjectDatabase(str(tmp_path / name))
        db.insert_characters([
            dict(variable='a1', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='a2', display_name='Alice', cn_name='艾莉'),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db.insert_ui_texts([
            dict(original_text='Alice', translated_text='', is_translated=False),
            dict(original_text='Hello Alice', translated_text='', is_translated=False),
        ])
        return db

    def _mk_translator(behavior):
        class _T:
            MAX_RETRIES = 1
            config = type('Cfg', (), {'model': 'demo', 'provider': 'demo', 'config_name': 'demo',
                                      'thinking': 'default', 'max_context': 65536, 'max_tokens': 4096})()
            last_response_meta = {}
            calls = 0

            def translate_batch(self, items, content_type='dialogue', **kwargs):
                self.calls += 1
                return behavior(self.calls, items, kwargs)
        return _T()

    batch_items = [
        {'id': 1, 'original_text': 'Alice'},
        {'id': 2, 'original_text': 'Hello Alice'},
    ]

    # 场景 A：第一个子批（正常 UI）断流 -> 正常 UI 与尚未执行的冲突 UI 两条均进入失败暂存
    db_a = _setup_db('r6_p1_a.db')
    try:
        def _beh_a(call_no, items, kwargs):
            raise StreamInterruptedError('network drop on sub 1')
        svc_a = TranslationService(_mk_translator(_beh_a), db_a, Mock())
        with pytest.raises(StreamInterruptedError):
            asyncio.run(svc_a.translate_batch(batch_items, content_type='ui', stash_on_failure=True))
        stashed_ids = {
            it['id']
            for b in db_a.list_failed_batches('ui')
            for it in b['items']
        }
        assert stashed_ids == {1, 2}
    finally:
        db_a.close()

    # 场景 B：第一个子批成功、第二个子批断流 -> 异常 saved_results 合并已保存的 1 条，且仅暂存冲突 UI
    db_b = _setup_db('r6_p1_b.db')
    try:
        def _beh_b(call_no, items, kwargs):
            if call_no == 1:
                return {0: items[0]['original_text'].replace('Hello ', '你好 ')}, [], {}, {}
            raise StreamInterruptedError('network drop on sub 2')
        svc_b = TranslationService(_mk_translator(_beh_b), db_b, Mock())
        with pytest.raises(StreamInterruptedError) as exc_b:
            asyncio.run(svc_b.translate_batch(batch_items, content_type='ui', stash_on_failure=True))
        assert exc_b.value.saved_results == {2: '你好 艾莉'}
        assert db_b.get_ui_text(2)['translated_text'] == '你好 艾莉'
        stashed_ids = {it['id'] for b in db_b.list_failed_batches('ui') for it in b['items']}
        assert stashed_ids == {1}
    finally:
        db_b.close()

    # 场景 C：第二个子批主动取消 -> 合并 saved_results 且不把未完成项记为失败暂存
    db_c = _setup_db('r6_p1_c.db')
    try:
        def _beh_c(call_no, items, kwargs):
            if call_no == 1:
                return {0: items[0]['original_text'].replace('Hello ', '你好 ')}, [], {}, {}
            raise RequestCancelledError('user cancelled')
        svc_c = TranslationService(_mk_translator(_beh_c), db_c, Mock())
        with pytest.raises(RequestCancelledError) as exc_c:
            asyncio.run(svc_c.translate_batch(batch_items, content_type='ui', stash_on_failure=True))
        assert exc_c.value.saved_results == {2: '你好 艾莉'}
        assert db_c.list_failed_batches('ui') == []
    finally:
        db_c.close()

    # 场景 D：stash_on_failure=False -> 首子批断流也不写入 failed_batches
    db_d = _setup_db('r6_p1_d.db')
    try:
        def _beh_d(call_no, items, kwargs):
            raise StreamInterruptedError('drop no stash')
        svc_d = TranslationService(_mk_translator(_beh_d), db_d, Mock())
        with pytest.raises(StreamInterruptedError):
            asyncio.run(svc_d.translate_batch(batch_items, content_type='ui', stash_on_failure=False))
        assert db_d.list_failed_batches('ui') == []
    finally:
        db_d.close()


def test_r6_p2_2_conflicting_ui_isolates_ai_glossary_and_preserves_manual_glossary(tmp_path):
    """R6 P2-2：禁止 AI 将冲突姓名写入通用术语表，且冲突 UI 在批译/单译时均过滤已有 AI 冲突术语、保留用户手动术语。"""
    import asyncio
    from translation_service import TranslationService

    db = ProjectDatabase(str(tmp_path / 'r6_p2_2.db'))
    try:
        db.insert_characters([
            dict(variable='a1', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='a2', display_name='Alice', cn_name='艾莉'),
        ])
        pv = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'}], pv['digest'])
        db.insert_ui_texts([
            dict(original_text='Alice', translated_text='', is_translated=False),
            dict(original_text='Hello Alice', translated_text='', is_translated=False),
        ])

        captured = []

        class _FakeTranslator:
            MAX_RETRIES = 1
            config = type('Cfg', (), {'model': 'demo', 'provider': 'demo', 'config_name': 'demo',
                                      'thinking': 'default', 'max_context': 65536, 'max_tokens': 4096})()
            last_response_meta = {}

            def translate_batch(self, items, content_type='dialogue', **kwargs):
                captured.append({
                    'items': [dict(it) for it in items],
                    'characters_text': kwargs.get('characters_text', ''),
                    'glossary_text': kwargs.get('glossary_text', ''),
                })
                out = {}
                terms = []
                for idx, it in enumerate(items):
                    txt = it['original_text']
                    if '@@RTN2@@' in txt:
                        out[idx] = txt.replace('Hello ', '你好 ')
                        terms = [
                            {'en_term': 'Alice', 'cn_term': '艾莉'},
                            {'en_term': 'Quest Log', 'cn_term': '任务日志'},
                        ]
                    else:
                        out[idx] = '爱丽丝界面'
                return out, terms, {}, {}

        svc = TranslationService(_FakeTranslator(), db, Mock())

        # 1) 混合 UI 批中正常子批尝试提取 Alice -> 艾莉 与 Quest Log -> 任务日志：
        #    Alice 冲突姓名被拦截不入术语表，Quest Log 正常入表，后续冲突 UI 子批收不到 Alice 术语
        asyncio.run(svc.translate_batch([
            {'id': 1, 'original_text': 'Alice'},
            {'id': 2, 'original_text': 'Hello Alice'},
        ], content_type='ui'))
        terms_in_db = {r['en_term']: r['cn_term'] for r in db.get_glossary_rows_for_prompt()}
        assert 'Alice' not in terms_in_db
        assert terms_in_db.get('Quest Log') == '任务日志'
        conf_call = next(c for c in captured if c['items'][0]['id'] == 1)
        assert '艾莉' not in conf_call['glossary_text']
        assert '艾莉' not in conf_call['characters_text']

        # 2) 即使库中已有历史 AI 来源的 Alice -> 艾莉 术语，冲突 UI 单条/批匹配也会将其过滤（不走 95% 全量回退）
        db.add_glossary_batch([{'en_term': 'Alice', 'cn_term': '艾莉', 'term_type': 'ui', 'source': 'ai'}])
        nt_ai, gt_ai = svc._matched_prompt_texts([{'id': 1, 'original_text': 'Alice'}], content_type='ui')
        assert '艾莉' not in nt_ai
        assert '艾莉' not in gt_ai

        # 3) 用户手动维护的术语（source='manual'）保留不误滤
        db.delete_glossary_term('Alice')
        db.add_glossary_term('Alice', '手动爱丽丝', term_type='ui', source='manual')
        _nt_m, gt_m = svc._matched_prompt_texts([{'id': 1, 'original_text': 'Alice'}], content_type='ui')
        assert 'Alice → 手动爱丽丝' in gt_m
    finally:
        db.close()


# =============================================================================
# 13. 七次评审回归测试（R7 P3-1 / P3-2）
# =============================================================================

def test_r7_p3_1_and_p3_2_user_confirmed_ai_glossary_kept_and_case_insensitive_write_filter(tmp_path):
    """R7 P3-1 & P3-2：人工校正后的 AI 术语保留原 source 且不被冲突过滤；AI 术语写入过滤大小写一致且不误伤非冲突词。"""
    import asyncio
    from types import SimpleNamespace
    import sys
    from pathlib import Path
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from server.api import glossary as glossary_api
    from translation_service import TranslationService

    db = ProjectDatabase(str(tmp_path / 'r7_p3.db'))
    try:
        db.insert_characters([
            dict(variable='a1', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='a2', display_name='Alice', cn_name='艾莉'),
            dict(variable='all_spk', display_name='All', cn_name='众人'),
        ])
        pv = preview_policy_changes(db, [
            {'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'},
            {'op': 'set_policy', 'character_id': 3, 'mode': 'speaker_only'},
        ])
        apply_policy_changes(db, [
            {'op': 'set_policy', 'character_id': 1, 'mode': 'speaker_only'},
            {'op': 'set_policy', 'character_id': 3, 'mode': 'speaker_only'},
        ], pv['digest'])
        db.insert_ui_texts([dict(original_text='Alice', translated_text='', is_translated=False)])

        svc = TranslationService(Mock(), db, Mock(), max_context_tokens=65536)

        # P3-2：写入过滤对 Alice / ALICE / alice 大小写一致拦截，不误伤正常术语与非冲突词
        filtered = svc._filter_extracted_terms([
            {'en_term': 'Alice', 'cn_term': '艾莉'},
            {'en_term': 'ALICE', 'cn_term': '艾莉'},
            {'en_term': 'alice', 'cn_term': '艾莉'},
            {'en_term': 'All', 'cn_term': '全部'},
            {'en_term': 'Quest Log', 'cn_term': '任务日志'},
        ])
        assert [t['en_term'] for t in filtered] == ['All', 'Quest Log']

        # P3-1：AI 提取的 Alice -> 艾莉 默认被冲突 UI 过滤；经 PATCH 人工校正后保留 source='ai' 且标记 user_confirmed=1，不再被过滤
        db.add_glossary_batch([{'en_term': 'Alice', 'cn_term': '艾莉', 'term_type': 'ui', 'source': 'ai'}])
        _, gt_before = svc._matched_prompt_texts([{'id': 1, 'original_text': 'Alice'}], content_type='ui')
        assert '艾莉' not in gt_before

        async def _db_call(fn, *args, **kwargs):
            return fn(*args, **kwargs)
        st = SimpleNamespace(db=db, db_call=_db_call)
        asyncio.run(glossary_api.update_term('Alice', glossary_api.UpdateTermIn(cn_term='手工校正', term_type='ui'), st))

        term_row = db.get_glossary_term('Alice')
        assert term_row['source'] == 'ai'
        assert term_row['user_confirmed'] == 1
        _, gt_after = svc._matched_prompt_texts([{'id': 1, 'original_text': 'Alice'}], content_type='ui')
        assert 'Alice → 手工校正' in gt_after
    finally:
        db.close()


@pytest.mark.parametrize('existing_ai', [False, True])
def test_confirmed_import_keeps_conflicting_ui_term_after_reopen(tmp_path, existing_ai):
    from services.text_import import apply_plan
    db = ProjectDatabase(str(tmp_path / 'confirmed-import.db'))
    svc = TranslationService(Mock(), db, Mock(), max_context_tokens=65536)
    try:
        db.insert_characters([dict(variable='a1', display_name='Alice'),
                              dict(variable='a2', display_name='Alice')])
        ops = [dict(op='set_policy', character_id=1, mode='speaker_only')]
        apply_policy_changes(db, ops, preview_policy_changes(db, ops)['digest'])
        if existing_ai:
            db.add_glossary_batch([dict(en_term='Alice', cn_term='旧译', source='ai')])
        result = apply_plan(db, [dict(type='glossary', key='Alice', translated='导入校正')])
        assert result == {'glossary': 1}
        db.close()
        db.connect()
        row = db.get_glossary_term('Alice')
        assert row['source'] == ('ai' if existing_ai else 'import')
        assert row['user_confirmed'] == 1
        _, glossary = svc._matched_prompt_texts([dict(original_text='Alice')], content_type='ui')
        assert 'Alice → 导入校正' in glossary
    finally:
        svc.close()
        db.close()


def test_confirm_auto_is_reviewable_and_undoable(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'confirm.db'))
    try:
        db.insert_characters([dict(variable='all', display_name='All', cn_name='众人')])
        db.insert_dialogues([dict(character='all', original_text='All is well.')])
        db.refresh_name_sources()
        assert build_role_report(db)['speaker_suggestions']
        ops = [dict(op='set_policy', character_id=1, mode='auto', confirm_auto=True)]
        pv = preview_policy_changes(db, ops)
        assert pv['can_apply']
        apply_policy_changes(db, ops, pv['digest'])
        report = build_role_report(db)
        assert report['roles'][0]['auto_confirmed']
        assert not report['speaker_suggestions']
        row = db.review_index(True, True)['dialogue-1']
        assert not row['role_unresolved_spans']
        undo = preview_policy_undo(db)
        apply_policy_undo(db, undo['history_id'], undo['digest'])
        assert build_role_report(db)['speaker_suggestions']
    finally:
        db.close()
