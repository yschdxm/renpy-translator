"""第三轮回归测试：R02 片段级混合行、R03 语义缓存与预览执行一致性、G1 短称只读诊断。"""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from server.api.names import get_short_name_diagnostics
from server.api.review import Request as ReviewRequest, ai_review, plan as review_plan
from server.errors import ApiError
from services.name_matching.analyzer import ANALYZER_VERSION
from services.name_matching.resources import RESOURCE_VERSION
from services.name_policy import apply_policy_changes, build_role_report, preview_policy_changes
from services.name_review import (
    ALGO_VERSION,
    CACHE_SCHEMA_VERSION,
    build_short_name_diagnostics,
    current_prompt_version,
    group,
    is_cache_reusable,
    model_cache_id,
    review_targets,
)


def _dummy_job():
    job = Mock()
    job.check_cancelled = Mock()
    job.emit_progress = Mock()
    return job


class _RecordingTranslator:
    """记录每次请求发送的 JSON 条目并按回调返回响应。"""

    def __init__(self, responder, *, config_name='cfg1', provider='deepseek', model='m1', thinking='default'):
        self.responder = responder
        self.calls: list[list[dict]] = []
        self.config = SimpleNamespace(
            config_name=config_name,
            provider=provider,
            model=model,
            thinking=thinking,
            max_context=65536,
            max_tokens=8192,
        )
        self.last_response_meta = {'usage': {'prompt_tokens': 10, 'completion_tokens': 10}, 'finish_reason': 'stop'}

    def analyze_text(self, prompt, temperature=0, task_type='name_review'):
        # 从提示词末尾提取外层 items JSON 数组
        marker = '\n['
        start = prompt.rfind(marker)
        if start >= 0:
            start += 1
        else:
            start = prompt.find('[{"key":')
        end = prompt.rfind(']')
        items = json.loads(prompt[start:end + 1])
        self.calls.append(items)
        out = self.responder(items)
        return json.dumps(out, ensure_ascii=False)


def _seed_shared_dynamic_erik(db: ProjectDatabase):
    """写入共用动态变量 erik_name 的两个 Erik 角色定义及来源证据。"""
    db.insert_characters([
        dict(
            variable='e1', display_name='Erik', cn_name='埃里克',
            is_dynamic=1, dynamic_source_var='erik_name',
        ),
        dict(
            variable='e2', display_name='Erik', cn_name='埃里克',
            is_dynamic=1, dynamic_source_var='erik_name',
        ),
    ])
    db.save_character_name_sources([
        dict(
            variable='e1', name_source_var='erik_name', candidates=['???', 'Erik'],
            has_hidden_state=True, has_player_input=False, player_input_state='false',
        ),
        dict(
            variable='e2', name_source_var='erik_name', candidates=['???', 'Erik'],
            has_hidden_state=True, has_player_input=False, player_input_state='false',
        ),
    ])


def _find_char_id(db: ProjectDatabase, variable: str) -> int:
    for c in db.get_characters():
        if c['variable'] == variable:
            return int(c['id'])
    raise KeyError(variable)


# ---------------------------------------------------------------------------
# R02: 片段级混合行审查
# ---------------------------------------------------------------------------

def test_r02_mixed_row_protected_auto_ordinary_role_occurrence(tmp_path):
    """R02：单句混有保护区 [Jack]、自动链接 Jack(source_n=2)、普通词 Hombre、
    角色级 Erik 与逐句歧义 May。位置序号不漂移，锁定片段不送审也不被篡改。
    """
    db = ProjectDatabase(str(tmp_path / 'r02.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='es', override_lang='es')
        db.insert_characters([
            dict(variable='j', display_name='Jack', cn_name='杰克'),
            dict(variable='h', display_name='Hombre', cn_name='汉布雷'),
            dict(variable='s', display_name='Sol', cn_name='索尔'),
        ])
        _seed_shared_dynamic_erik(db)
        jack_id = _find_char_id(db, 'j')
        sol_id = _find_char_id(db, 's')

        db.insert_dialogues([dict(
            file_path='script.rpy', line_number=10, label='ch1', speaker='nar',
            original_text='Hombre, [Jack] vio a Jack, Erik y Sol.',
            translated_text='天哪，[Jack]见到了杰克、埃里克和索尔。',
            is_translated=True, tl_language='chinese',
        )])

        idx = db.review_index(True, True)
        row = idx['dialogue-1']

        # 1) 规则拆分正确：Hombre 排除，Jack 固定且 source_n=2（不因 [Jack] 漂移），
        #    Erik 归入 role_unresolved_spans，Sol 归入 occurrence_unresolved_spans
        assert any(e['text'] == 'Hombre' for e in row['excluded_spans'])
        assert len(row['fixed_links']) == 1
        assert row['fixed_links'][0]['id'] == jack_id
        assert row['fixed_links'][0]['source'] == 'Jack'
        assert row['fixed_links'][0]['source_n'] == 2
        assert [u['text'] for u in row['role_unresolved_spans']] == ['Erik']
        assert [u['text'] for u in row['occurrence_unresolved_spans']] == ['Sol']
        assert row['has_locked_role_spans'] is True
        assert row['role_blocks_occurrence'] is False
        assert row['task_type'] == 'fragment'
        assert row['pending_fragment_count'] == 1
        assert row['action_scope'] == 'occurrence'

        # 2) 预览统计含片段与锁定数
        def _responder(items):
            assert len(items) == 1
            rec = items[0]
            # 仅发送逐句未决片段 Sol，Erik 放入 locked_role_spans
            assert [u['source'] for u in rec['unresolved_spans']] == ['Sol']
            assert [u['source'] for u in rec['locked_role_spans']] == ['Erik']
            assert [(fl['id'], fl['source'], fl['source_n']) for fl in rec['fixed_links']] == [
                (jack_id, 'Jack', 2),
            ]
            return [{
                'key': rec['key'],
                'status': 'bind',
                'confidence': 'high',
                'links': [{'id': sol_id, 'source': 'Sol', 'source_n': 1, 'target': '索尔', 'target_n': 1}],
                'reason': 'Sol 指代角色索尔',
            }]

        tr = _RecordingTranslator(_responder)
        req = ReviewRequest(domain='names', mode='smart', scope='all')
        preview, targets = review_plan(db, req, translator=tr)
        assert preview['count'] == 1
        assert preview['affected_count'] == 1
        assert preview['pending_fragments'] == 1
        assert preview['unique_fragments'] == 1
        assert preview['locked_role_spans'] == 1

        # 3) 执行 AI 审查：合并固定链接 Jack(n=2) + 新链接 Sol(n=1)，保留 Erik 未动 -> partial + occurrence_resolved
        res = review_targets(db, tr, targets, _dummy_job(), mode='smart')
        assert res['reviewed'] == 1
        assert res['decided'] == 1
        assert len(tr.calls) == 1

        idx2 = db.review_index(True, True)
        row2 = idx2['dialogue-1']
        assert row2['status'] == 'partial'
        assert row2.get('occurrence_resolved') is True
        assert row2['cache_tier'] == 'high'
        assert sorted((l['id'], l['source'], l['source_n'], l['target']) for l in row2['links']) == sorted([
            (jack_id, 'Jack', 2, '杰克'),
            (sol_id, 'Sol', 1, '索尔'),
        ])
        # 角色级未决仍存在，不进入 ready 批量套用，但再次预览命中语义缓存不重复送审
        assert group(row2) == 'check'
        preview2, targets2 = review_plan(db, req, translator=tr)
        assert preview2['cached'] == 1
        assert preview2['count'] == 0
        assert targets2 == []

        # 4) 应用角色级策略确认 Erik 后，重算不再有 role_unresolved_spans
        rep = build_role_report(db)
        grp = next(g for g in rep['shared_dynamic_groups'] if g['source_var'] == 'erik_name')
        ops = [{'op': 'set_shared_dynamic_spelling', 'source_var': 'erik_name', 'surface_form': 'Erik', 'primary_id': grp['primary_id']}]
        pv = preview_policy_changes(db, ops)
        assert pv['can_apply'] is True
        apply_policy_changes(db, ops, pv['digest'])
        idx3 = db.review_index(True, True)
        row3 = idx3['dialogue-1']
        assert row3['role_unresolved_spans'] == []
        assert row3['has_locked_role_spans'] is False
        assert any(fl['source'] == 'Erik' for fl in row3['fixed_links'])
        assert any(fl['source'] == 'Jack' and fl['source_n'] == 2 for fl in row3['fixed_links'])
    finally:
        db.close()


def test_r02_rejects_ai_tampering_locked_role_excluded_or_fixed(tmp_path):
    """R02 安全边界：AI 试图修改锁定角色位、排除普通词位或篡改固定链接均被拒收降级。"""
    db = ProjectDatabase(str(tmp_path / 'r02_guard.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='es', override_lang='es')
        db.insert_characters([
            dict(variable='j', display_name='Jack', cn_name='杰克'),
            dict(variable='h', display_name='Hombre', cn_name='汉布雷'),
            dict(variable='s', display_name='Sol', cn_name='索尔'),
        ])
        _seed_shared_dynamic_erik(db)
        jack_id = _find_char_id(db, 'j')
        hombre_id = _find_char_id(db, 'h')
        sol_id = _find_char_id(db, 's')
        erik1_id = _find_char_id(db, 'e1')

        db.insert_dialogues([dict(
            file_path='script.rpy', line_number=10, label='ch1', speaker='nar',
            original_text='Hombre, Jack vio a Erik y Sol.',
            translated_text='天哪，杰克见到了埃里克和索尔。',
            is_translated=True, tl_language='chinese',
        )])

        bad_payloads = [
            # 1) 试图绑定角色级锁定位置 Erik
            [{
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': 'bad erik',
                'links': [
                    {'id': erik1_id, 'source': 'Erik', 'source_n': 1, 'target': '埃里克', 'target_n': 1},
                    {'id': sol_id, 'source': 'Sol', 'source_n': 1, 'target': '索尔', 'target_n': 1},
                ],
            }],
            # 2) 试图把角色级锁定位置 Erik 标为 ordinary_spans
            [{
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': 'bad ord erik',
                'links': [{'id': sol_id, 'source': 'Sol', 'source_n': 1, 'target': '索尔', 'target_n': 1}],
                'ordinary_spans': [{'source': 'Erik', 'source_n': 1}],
            }],
            # 3) 试图绑定已排除的普通词 Hombre
            [{
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': 'bad hombre',
                'links': [
                    {'id': hombre_id, 'source': 'Hombre', 'source_n': 1, 'target': '天哪', 'target_n': 1},
                    {'id': sol_id, 'source': 'Sol', 'source_n': 1, 'target': '索尔', 'target_n': 1},
                ],
            }],
            # 4) 试图篡改固定链接 Jack 的目标译文
            [{
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': 'tamper jack',
                'links': [
                    {'id': jack_id, 'source': 'Jack', 'source_n': 1, 'target': '天哪', 'target_n': 1},
                    {'id': sol_id, 'source': 'Sol', 'source_n': 1, 'target': '索尔', 'target_n': 1},
                ],
            }],
        ]

        for payload in bad_payloads:
            row = db.review_index(True, True)['dialogue-1']
            tr = _RecordingTranslator(lambda items, p=payload: p)
            review_targets(db, tr, [row], _dummy_job(), mode='one', single=True)
            after = db.review_index(True, True)['dialogue-1']
            assert after['status'] == 'uncertain'
            assert after['links'] == []
            assert not after.get('occurrence_resolved')
    finally:
        db.close()


def test_r02_partial_ordinary_spans_and_locked_role_without_fixed(tmp_path):
    """R02：混合行中部分逐句片段为普通词（ordinary_spans），或无固定链接但含锁定角色位。"""
    db = ProjectDatabase(str(tmp_path / 'r02_ord.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='m', display_name='May', cn_name='梅丽'),
            dict(variable='w', display_name='Will', cn_name='威尔'),
        ])
        _seed_shared_dynamic_erik(db)
        alice_id = _find_char_id(db, 'a')
        may_id = _find_char_id(db, 'm')

        db.insert_dialogues([
            # 行 1：固定 Alice + 锁定 Erik + 两个逐句歧义 May / Will
            dict(
                file_path='s.rpy', line_number=1, label='l1', speaker='nar',
                original_text='Alice met Erik, May and Will.',
                translated_text='爱丽丝见到了埃里克、梅丽和遗嘱。',
                is_translated=True, tl_language='chinese',
            ),
            # 行 2：无固定链接，仅锁定 Erik + 逐句歧义 May
            dict(
                file_path='s.rpy', line_number=2, label='l2', speaker='nar',
                original_text='Erik visited in May.',
                translated_text='埃里克在五月拜访。',
                is_translated=True, tl_language='chinese',
            ),
        ])

        def _responder(items):
            out = []
            for rec in items:
                if rec['key'] == 'dialogue-1':
                    out.append({
                        'key': 'dialogue-1',
                        'status': 'bind',
                        'confidence': 'high',
                        'links': [{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅丽', 'target_n': 1}],
                        'ordinary_spans': [{'source': 'Will', 'source_n': 1}],
                        'reason': 'May 是人名，Will 是普通词遗嘱',
                    })
                else:
                    out.append({
                        'key': 'dialogue-2',
                        'status': 'ordinary',
                        'confidence': 'high',
                        'links': [],
                        'reason': 'May 指月份五月',
                    })
            return out

        tr = _RecordingTranslator(_responder)
        req = ReviewRequest(domain='names', mode='smart', scope='all')
        preview, targets = review_plan(db, req, translator=tr)
        assert preview['count'] == 2
        assert preview['pending_fragments'] == 3  # 2 + 1
        assert preview['locked_role_spans'] == 2

        review_targets(db, tr, targets, _dummy_job(), mode='smart')
        idx = db.review_index(True, True)

        r1 = idx['dialogue-1']
        assert r1['status'] == 'partial'
        assert r1.get('occurrence_resolved') is True
        assert r1['cache_tier'] == 'high'
        assert sorted((l['id'], l['source']) for l in r1['links']) == sorted([(alice_id, 'Alice'), (may_id, 'May')])
        assert r1.get('ordinary_spans') == [{'source': 'Will', 'source_n': 1}]

        # 行 2 绝不能把整句标为 ordinary 而藏进 ignore 导致 Erik 丢失
        r2 = idx['dialogue-2']
        assert r2['status'] == 'partial'
        assert r2.get('occurrence_resolved') is True
        assert r2['cache_tier'] == 'high'
        assert r2['links'] == []
        assert group(r2) == 'check'

        # 再次预览全部命中缓存
        preview2, _ = review_plan(db, req, translator=tr)
        assert preview2['cached'] == 2
        assert preview2['count'] == 0
    finally:
        db.close()


def test_r02_role_dependency_blocks_unstable_occurrence(tmp_path):
    """Section 6.1：角色级未决片段与逐句片段共享候选身份时，先走角色级策略，不提前送审不稳定问题。"""
    db = ProjectDatabase(str(tmp_path / 'r02_dep.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([
            dict(variable='e1', display_name='Erik', cn_name='埃里克', aliases=['Eri']),
            dict(variable='e2', display_name='Erik', cn_name='埃里克'),
        ])
        db.insert_dialogues([dict(
            file_path='s.rpy', line_number=1, label='l1', speaker='nar',
            original_text='Erik called Eri.',
            translated_text='埃里克叫了埃里。',
            is_translated=True, tl_language='chinese',
        )])

        idx = db.review_index(True, True)
        row = idx['dialogue-1']
        assert row['role_blocks_occurrence'] is True
        assert row['action_scope'] == 'role'
        assert row['task_type'] == 'role'

        preview, targets = review_plan(db, ReviewRequest(domain='names', mode='smart', scope='all'))
        assert preview['count'] == 0
        assert preview['role_pending'] == 1
        assert targets == []
    finally:
        db.close()


# ---------------------------------------------------------------------------
# R03: 语义缓存与预览执行一致性
# ---------------------------------------------------------------------------

def test_r03_semantic_cache_context_isolation_and_invalidation(tmp_path):
    """R03：同原文不同语境不复用；同语义精确去重复用；无关角色变更保留缓存；候选/规则变更失效。"""
    db = ProjectDatabase(str(tmp_path / 'r03.db'))
    try:
        from services.name_review import classify

        db.set_meta('tl_target_language', 'chinese')
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([
            dict(variable='m', display_name='May', cn_name='梅丽'),
        ])
        may_id = _find_char_id(db, 'm')

        # 场景 A：两行完全同语义（相同上下文/说话人/label/层/原文/译文）
        # 场景 B：不同说话人 / 不同 label（虽然原文译文完全相同，但语境不同）
        db.insert_dialogues([
            dict(
                file_path='a.rpy', line_number=1, label='scene_a', speaker='alice',
                original_text='May left.', translated_text='梅丽离开了。',
                is_translated=True, tl_language='chinese',
            ),
            dict(
                file_path='a.rpy', line_number=2, label='scene_a', speaker='alice',
                original_text='May left.', translated_text='梅丽离开了。',
                is_translated=True, tl_language='chinese',
            ),
            dict(
                file_path='b.rpy', line_number=1, label='scene_b', speaker='bob',
                original_text='May left.', translated_text='梅丽离开了。',
                is_translated=True, tl_language='chinese',
            ),
        ])

        idx = db.review_index(True, True)
        # 注意相邻行上下文不同：让前两行处于各自相同文件中独立上下文（用不同文件但相同 context 会因 file 不同而不同）；
        # 验证不同语境（scene_a vs scene_b）的 ai_key 必然不同！
        assert idx['dialogue-1']['ai_key'] != idx['dialogue-3']['ai_key']

        # 再建两行完全相同文件/label/speaker/相邻上下文（均在独立 label 且前后无其他行：使用 ui_texts 同一文件）
        db.insert_ui_texts([
            dict(file_path='ui.rpy', line_number=10, original_text='May left.', translated_text='梅丽离开了。',
                 is_translated=True, tl_language='chinese'),
            dict(file_path='ui.rpy', line_number=20, original_text='May left.', translated_text='梅丽离开了。',
                 is_translated=True, tl_language='chinese'),
            dict(file_path='ui.rpy', line_number=30, original_text='May left.', translated_text='梅丽离开了。',
                 is_translated=True, tl_language='english'),
        ])
        idx = db.review_index(True, True)
        # 相同可写层语义复用。英语保留层仅参与这里的纯函数诊断。
        assert idx['ui-1']['ai_key'] == idx['ui-2']['ai_key']
        assert 'ui-3' not in idx
        raw = db._review_rows(True, [{'kind': 'ui', 'id': 1}])[0]
        diagnostic = classify(
            db.name_templates(), [dict(raw, id=3, tl_language='english')], {}, True,
            contexts={'ui-3': idx['ui-1']['context']},
        )[0]
        assert idx['ui-1']['ai_key'] != diagnostic['ai_key']

        tr = _RecordingTranslator(lambda items: [
            {
                'key': rec['key'], 'status': 'bind', 'confidence': 'high',
                'links': [{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅丽', 'target_n': 1}],
                'reason': '人名梅丽',
            }
            for rec in items
        ])

        req = ReviewRequest(domain='names', mode='smart', scope='selected', keys=['ui-1', 'ui-2', 'ui-3'])
        preview, targets = review_plan(db, req, translator=tr)
        # ui-1 与 ui-2 共享 ai_key。保留层 ui-3 不参与送审。
        assert preview['affected_count'] == 2
        assert preview['count'] == 1
        assert preview['dedup_reused'] == 1

        res = review_targets(db, tr, targets, _dummy_job(), mode='smart')
        assert res['reviewed'] == 2
        assert len(tr.calls) == 1
        assert len(tr.calls[0]) == 1

        # 再次预览：2 条活动行全部命中缓存，0 送审
        preview_cached, targets_cached = review_plan(db, req, translator=tr)
        assert preview_cached['cached'] == 2
        assert preview_cached['count'] == 0
        assert targets_cached == []

        # 1) 新增完全无关角色 Bob：不改变 May 行的 ai_key，缓存完整保留！
        old_key = db.review_index(True, True)['ui-1']['ai_key']
        db.insert_characters([dict(variable='bob', display_name='Bob', cn_name='鲍勃')])
        assert db.review_index(True, True)['ui-1']['ai_key'] == old_key
        preview_after_bob, _ = review_plan(db, req, translator=tr)
        assert preview_after_bob['cached'] == 2
        assert preview_after_bob['count'] == 0

        # 2) 切换不同模型：缓存立即失效
        tr_other_model = _RecordingTranslator(lambda items: [], model='m2')
        preview_other_model, _ = review_plan(db, req, translator=tr_other_model)
        assert preview_other_model['cached'] == 0
        assert preview_other_model['count'] == 1

        # 3) 修改相关候选角色 May 的译名或表面形式：ai_key 变化，缓存失效
        with db._transaction():
            db._conn.execute('UPDATE characters SET cn_name=? WHERE id=?', ('美莉', may_id))
        assert db.review_index(True, True)['ui-1']['ai_key'] != old_key
        preview_after_may, _ = review_plan(db, req, translator=tr)
        assert preview_after_may['cached'] == 0
        assert preview_after_may['count'] == 1

        # 4) 规则集版本变化（v3 -> v2）：ai_key 变化，缓存失效
        key_v3 = db.review_index(True, True)['ui-1']['ai_key']
        pv_v2 = preview_policy_changes(db, [{'op': 'set_ruleset', 'ruleset': 'v2'}])
        apply_policy_changes(db, [{'op': 'set_ruleset', 'ruleset': 'v2'}], pv_v2['digest'])
        assert db.review_index(True, True)['ui-1']['ai_key'] != key_v3
    finally:
        db.close()


def test_r03_legacy_cache_missing_fields_not_reused_but_preserved(tmp_path):
    """R03 & Section 6.2.3：旧键或缺少必需字段的缓存一律不可复用（即使 skip_all），但历史保留。"""
    db = ProjectDatabase(str(tmp_path / 'r03_legacy.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        may_id = _find_char_id(db, 'm')
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=1, original_text='May came.', translated_text='梅来了。', is_translated=True),
            dict(file_path='a.rpy', line_number=2, original_text='May ran.', translated_text='梅跑了。', is_translated=True),
        ])
        idx = db.review_index(True, True)
        r1 = idx['dialogue-1']
        r2 = idx['dialogue-2']

        # 1) 旧版仅按 fingerprint (sig) 写入的历史记录：不直接套用为当前结果，但保留在 historical_ai
        db.cache_reviews({
            r1['fingerprint']: dict(
                status='bind', confidence='high', reason='legacy sig',
                links=[{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅', 'target_n': 1}],
                cache_tier='high', cache_algo_version='7',
            ),
        })
        idx_after = db.review_index(True, True)
        assert idx_after['dialogue-1']['confidence'] == 'rule'
        assert idx_after['dialogue-1']['historical_ai']['reason'] == 'legacy sig'

        # 2) 按当前 ai_key 写入但逐一缺失必需字段的记录：在 skip_high 与 skip_all 下均不可复用
        full_record = dict(
            status='bind', confidence='high', reason='full',
            links=[{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅', 'target_n': 1}],
            cache_schema_version=CACHE_SCHEMA_VERSION,
            cache_tier='high',
            cache_algo_version=ALGO_VERSION,
            cache_analyzer_version=ANALYZER_VERSION,
            cache_resource_version=RESOURCE_VERSION,
            cache_prompt_version=current_prompt_version(),
            cache_model_id='cfg1|deepseek|m1|default',
            cache_review_stage='smart',
            cache_task_type=r2['task_type'],
        )
        required_fields = (
            'cache_schema_version', 'cache_algo_version', 'cache_analyzer_version',
            'cache_resource_version', 'cache_prompt_version', 'cache_model_id',
            'cache_review_stage', 'cache_task_type',
        )
        assert is_cache_reusable(
            full_record, policy='skip_high', mode='smart',
            model_id='cfg1|deepseek|m1|default', prompt_ver=current_prompt_version(),
            expected_task_type=r2['task_type'],
        ) is True

        for missing in required_fields:
            broken = dict(full_record)
            broken.pop(missing)
            assert is_cache_reusable(
                broken, policy='skip_high', mode='smart',
                model_id='cfg1|deepseek|m1|default', prompt_ver=current_prompt_version(),
                expected_task_type=r2['task_type'],
            ) is False, f'missing {missing} should not be reusable under skip_high'
            assert is_cache_reusable(
                broken, policy='skip_all', mode='smart',
                model_id='cfg1|deepseek|m1|default', prompt_ver=current_prompt_version(),
                expected_task_type=r2['task_type'],
            ) is False, f'missing {missing} should not be reusable under skip_all'

        # 验证写入库后该历史缓存不会被悄悄删除
        broken_db = dict(full_record)
        broken_db.pop('cache_schema_version')
        db.cache_reviews({r2['ai_key']: broken_db})
        req = ReviewRequest(domain='names', mode='smart', scope='selected', keys=['dialogue-2'], cache_policy='skip_all')
        prev, _ = review_plan(db, req)
        assert prev['cached'] == 0
        assert prev['count'] == 1
        row_cache = db._conn.execute(
            'SELECT fingerprint FROM name_review_cache WHERE fingerprint=?',
            (r2['ai_key'],),
        ).fetchone()
        assert row_cache is not None
    finally:
        db.close()


def test_r03_stale_preview_and_commit_guard(tmp_path):
    """R03：预览后目标行被修改 -> 执行入口拒收 STALE_SCOPE，且提交前核验跳过过期行。"""
    db = ProjectDatabase(str(tmp_path / 'r03_stale.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([dict(variable='m', display_name='May', cn_name='梅')])
        may_id = _find_char_id(db, 'm')
        db.insert_dialogues([
            dict(file_path='a.rpy', line_number=1, original_text='May smiled.', translated_text='梅笑了。', is_translated=True),
        ])
        tr = _RecordingTranslator(lambda items: [
            {
                'key': rec['key'], 'status': 'bind', 'confidence': 'high',
                'links': [{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅', 'target_n': 1}],
                'reason': '人名梅',
            }
            for rec in items
        ])

        req = ReviewRequest(domain='names', mode='smart', scope='all')
        preview, targets = review_plan(db, req, translator=tr)
        req.digest = preview['digest']

        # 修改译文使预览过期
        db.update_dialogue(1, translated_text='五月笑了。')
        async def _run_sync(fn, *args):
            return fn(*args)

        state = Mock(db=db, run_sync=_run_sync, translator=tr, name_prep=None)
        with pytest.raises(ApiError) as exc_info:
            asyncio.run(ai_review(req, state))
        assert exc_info.value.code == 'STALE_SCOPE'

        # 直接调用 review_targets 提交旧快照也会被写回校验跳过
        res = review_targets(db, tr, targets, _dummy_job(), mode='smart')
        assert res['skipped_stale'] == 1
        assert res['reviewed'] == 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# G1: 短称只读诊断（绝不生成 @@RTNF，绝不写入任何绑定）
# ---------------------------------------------------------------------------

def test_g1_short_name_diagnostics_readonly_and_endpoint(tmp_path):
    """G1：检测 Archival vs Archival Prestor 冲突、多场景样例、风险标记，严格只读且零新标记。"""
    db = ProjectDatabase(str(tmp_path / 'g1.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([
            dict(
                variable='ar', display_name='Archival Prestor', cn_name='阿奇瓦尔·普雷斯托',
                aliases=['Archival'], is_dynamic=1, dynamic_source_var='arch_name',
            ),
            dict(
                variable='arch', display_name='Archival Prestor', cn_name='阿奇瓦尔·普雷斯托',
                aliases=['Archival'], is_dynamic=1, dynamic_source_var='arch_name',
            ),
        ])
        db.save_character_name_sources([
            dict(variable='ar', name_source_var='arch_name', candidates=['???', 'Archival Prestor'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
            dict(variable='arch', name_source_var='arch_name', candidates=['???', 'Archival Prestor'],
                 has_hidden_state=True, has_player_input=False, player_input_state='false'),
        ])
        db.insert_dialogues([
            dict(file_path='ch1.rpy', line_number=10, label='scene1', speaker='mc',
                 original_text='Archival told me the secret.', translated_text='阿奇瓦尔告诉了我秘密。', is_translated=True),
            dict(file_path='ch2.rpy', line_number=25, label='scene2', speaker='npc',
                 original_text='Where is Archival now?', translated_text='阿奇瓦尔现在在哪？', is_translated=True),
        ])

        before_dlgs = list(db._conn.execute('SELECT id, original_template, translated_template, name_reviewed FROM dialogues').fetchall())
        before_sf = list(db._conn.execute('SELECT * FROM name_surface_forms').fetchall())

        rows = list(db.review_index(True, True).values())
        diag = build_short_name_diagnostics(rows, db.name_templates())

        assert diag['mode'] == 'diagnostic_only'
        assert diag['group_count'] == 1
        assert diag['row_count'] == 2
        assert diag['occurrence_count'] == 2
        item = diag['items'][0]
        assert item['spelling'] == 'Archival'
        assert item['conflict_kind'] == 'short_full_name_conflict'
        assert 'would_expand_short_to_full' in item['risk_flags']
        assert 'dynamic_shared_var' in item['risk_flags']
        assert item['dynamic_source_vars'] == ['arch_name']
        assert item['allowed_actions'] == ['inspect_rows', 'manual_per_row']
        assert item['distinct_scenes'] == 2
        assert len(item['samples']) == 2
        assert all(c['is_short_of_display_name'] for c in item['candidates'])

        # 走 HTTP 路由包装器验证
        async def _run_sync(fn, *args):
            return fn(*args)

        state = Mock(db=db, run_sync=_run_sync)
        api_resp = asyncio.run(get_short_name_diagnostics(search='Archival', source_lang='en', state=state))
        assert api_resp['mode'] == 'diagnostic_only'
        assert api_resp['group_count'] == 1
        assert api_resp['items'][0]['spelling'] == 'Archival'

        # 严格只读：数据库零变更、零 @@RTNF 标记
        after_dlgs = list(db._conn.execute('SELECT id, original_template, translated_template, name_reviewed FROM dialogues').fetchall())
        after_sf = list(db._conn.execute('SELECT * FROM name_surface_forms').fetchall())
        assert after_dlgs == before_dlgs
        assert after_sf == before_sf
        assert all('@@RTNF' not in (d[1] or '') and '@@RTNF' not in (d[2] or '') for d in after_dlgs)

        # 跨角色短称冲突（另一角色全名正是 Archival）：conflict_kind 升级为 cross_character_short_conflict
        db.insert_characters([dict(variable='arch_other', display_name='Archival', cn_name='阿奇瓦尔')])
        rows2 = list(db.review_index(True, True).values())
        diag2 = build_short_name_diagnostics(rows2, db.name_templates())
        assert diag2['group_count'] == 1
        assert diag2['items'][0]['conflict_kind'] == 'cross_character_short_conflict'
        assert 'multi_character_identity_conflict' in diag2['items'][0]['risk_flags']

        # M3：search 过滤后顶层统计与 items 一致；支持多词/连字符短称
        diag_miss = build_short_name_diagnostics(rows2, db.name_templates(), search='NonExistentName')
        assert diag_miss['group_count'] == 0
        assert diag_miss['row_count'] == 0
        assert diag_miss['occurrence_count'] == 0
        assert diag_miss['by_conflict_kind'] == {}

        from services.name_review import _is_proper_short_form
        assert _is_proper_short_form('Jean-Luc', 'Jean-Luc Picard') is True
        assert _is_proper_short_form('Mary Ann', 'Mary Ann Smith') is True
        assert _is_proper_short_form('Picard', 'Jean-Luc Picard') is True
        assert _is_proper_short_form('Jean-Luc Picard', 'Jean-Luc Picard') is False
    finally:
        db.close()


def test_h1_h2_m1_m2_round3_review_fixes(tmp_path):
    """回归覆盖 H1（不完整缓存不得污染 status/ready）、H2（撤销忽略保留 ai_key 缓存）、
    M1（role_blocks_occurrence 在 deep/one 仍锁定角色位）与 M2（脏 ordinary_spans 不崩批）。
    """
    db = ProjectDatabase(str(tmp_path / 'fixes.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.insert_characters([
            dict(variable='a', display_name='Alice', cn_name='爱丽丝'),
            dict(variable='m', display_name='May', cn_name='梅丽'),
            dict(variable='e1', display_name='Erik', cn_name='埃里克', aliases=['Eri']),
            dict(variable='e2', display_name='Erik', cn_name='埃里克'),
        ])
        alice_id = _find_char_id(db, 'a')
        may_id = _find_char_id(db, 'm')
        db.insert_dialogues([
            # 行 1：简单逐句 May
            dict(file_path='f.rpy', line_number=1, original_text='May left.', translated_text='梅丽离开了。', is_translated=True),
            # 行 2：role_blocks_occurrence（Erik 重名 + Eri 别名共享 e1）
            dict(file_path='f.rpy', line_number=2, original_text='Erik called Eri.', translated_text='埃里克叫了埃里。', is_translated=True),
            # 行 3：固定 Alice + 逐句 May（测试 M2 脏 ordinary_spans）
            dict(file_path='f.rpy', line_number=3, original_text='Alice visited in May.', translated_text='爱丽丝在五月来访。', is_translated=True),
        ])

        idx0 = db.review_index(True, True)
        # H1：写入缺少 cache_schema_version 的旧记录到 ai_key，不得篡改 status/group，仅留 historical_ai
        db.cache_reviews({
            idx0['dialogue-1']['ai_key']: dict(
                status='bind', confidence='high', reason='legacy partial',
                links=[{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅丽', 'target_n': 1}],
                cache_tier='high', cache_algo_version=ALGO_VERSION,
            ),
        })
        idx1 = db.review_index(True, True)
        assert idx1['dialogue-1']['confidence'] == 'rule'
        assert group(idx1['dialogue-1']) == 'check'
        assert idx1['dialogue-1']['historical_ai']['reason'] == 'legacy partial'

        # H2：先生成完整 schema v2 缓存 -> 人工忽略 -> 撤销忽略 -> 缓存仍有效，不退化为 historical_ai
        tr_ok = _RecordingTranslator(lambda items: [
            {
                'key': 'dialogue-1', 'status': 'bind', 'confidence': 'high', 'reason': '人名梅丽',
                'links': [{'id': may_id, 'source': 'May', 'source_n': 1, 'target': '梅丽', 'target_n': 1}],
            }
        ])
        review_targets(db, tr_ok, [idx1['dialogue-1']], _dummy_job(), mode='smart')
        idx2 = db.review_index(True, True)
        assert idx2['dialogue-1']['status'] == 'bind'
        assert group(idx2['dialogue-1']) == 'ready'
        db.apply_reviews([dict(idx2['dialogue-1'], ignore=True)], True, True)
        idx_ign = db.review_index(True, True)
        assert idx_ign['dialogue-1']['status'] == 'ignored'
        db.apply_reviews([dict(idx_ign['dialogue-1'], undo_ignore=True)], True, True)
        idx_undone = db.review_index(True, True)
        assert idx_undone['dialogue-1']['status'] == 'bind'
        assert group(idx_undone['dialogue-1']) == 'ready'

        # M1：role_blocks_occurrence 行在 one 模式下仍锁定角色位，返回 ordinary 不得吞掉 Erik 进入 ignore
        r_dep = idx_undone['dialogue-2']
        assert r_dep['role_blocks_occurrence'] is True
        assert r_dep['has_locked_role_spans'] is True
        tr_dep = _RecordingTranslator(lambda items: [
            {'key': 'dialogue-2', 'status': 'ordinary', 'confidence': 'high', 'links': [], 'reason': '误判普通词'}
        ])
        review_targets(db, tr_dep, [r_dep], _dummy_job(), mode='one', single=True)
        r_dep_after = db.review_index(True, True)['dialogue-2']
        assert r_dep_after['status'] == 'partial'
        assert group(r_dep_after) == 'check'

        # M2：status='ordinary' + fixed_links 且模型返回畸形 ordinary_spans（source_n: None），不崩批且由服务端规整
        r_fix = db.review_index(True, True)['dialogue-3']
        tr_dirty = _RecordingTranslator(lambda items: [
            {
                'key': 'dialogue-3', 'status': 'ordinary', 'confidence': 'high', 'links': [],
                'ordinary_spans': [{'source': 'Alice', 'source_n': None}],
                'reason': 'May 指五月',
            }
        ])
        review_targets(db, tr_dirty, [r_fix], _dummy_job(), mode='one', single=True)
        r_fix_after = db.review_index(True, True)['dialogue-3']
        assert r_fix_after['status'] == 'bind'
        assert [(l['id'], l['source']) for l in r_fix_after['links']] == [(alice_id, 'Alice')]
        assert r_fix_after['ordinary_spans'] == [{'source': 'May', 'source_n': 1}]
    finally:
        db.close()
