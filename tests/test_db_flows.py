"""DB 仓库真实业务流测试：覆盖图谱、版本更新、失败批次、术语、角色、内嵌候选、
内容翻译/多层迁移与冲突保护、模板快照/审查与旧库恢复等路径。
"""
import json
import sqlite3
import threading
from types import SimpleNamespace

import pytest

from db import ProjectDatabase


def _open_db(tmp_path, name='proj.db'):
    db = ProjectDatabase(tmp_path / name)
    db.connect()
    return db


def _make_cand(rel_file='game/ui.rpy', line=10, col_start=5, raw='"Start Game"',
               text='Start Game', kind='button', hint='Start screen', confidence=0.9,
               context_hash='ctx1'):
    return SimpleNamespace(
        rel_file=rel_file, line=line, col_start=col_start, raw=raw,
        text=text, kind=kind, hint=hint, confidence=confidence,
        context_hash=context_hash,
    )


# ---------------------------------------------------------------------------
# 1. GraphRepo：剧情图/场景/立绘/人物关系完整生命周期与事务回滚
# ---------------------------------------------------------------------------

def test_graph_repo_full_story_and_relation_lifecycle(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.insert_characters([
            dict(variable='a', display_name='Anna', cn_name='安娜'),
            dict(variable='', display_name='Narrator', cn_name='旁白'),
        ])
        db.insert_dialogues([
            dict(file_path='game/s1.rpy', label='intro', line_number=1,
                 character='a', original_text='Hello!', translated_text='你好！',
                 is_translated=True),
            dict(file_path='game/s1.rpy', label='intro', line_number=2,
                 character='a', original_text='Wait.'),
        ])

        nodes = [
            dict(label='intro', file='game/s1.rpy', line_start=1, line_end=10,
                 speakers_json='["a"]', dialogue_count=2, first_text='Hello!',
                 first_text_cn='你好！', is_entry=True, has_return=False, is_terminal=False,
                 thumb_file='thumbs/intro.png'),
            dict(label='ending', file='game/s1.rpy', line_start=11, line_end=20,
                 speakers_json='["a"]', dialogue_count=1, first_text='Bye!',
                 is_entry=False, has_return=True, is_terminal=True),
        ]
        edges = [
            dict(source='intro', target='ending', kind='jump', branch='',
                 text='Go', text_cn='前往', expr='', line=8),
            dict(source='ending', target=None, kind='jump', branch='',
                 text='Missing', expr='cond', line=18),
        ]
        scenes = [
            dict(scene_id='sc1', title='开场', summary='相遇', labels_json='["intro"]',
                 speakers_json='["a"]', first_text='Hello!', first_text_cn='你好！',
                 dialogue_count=2, translated_count=1, thumb_file='thumbs/sc1.png',
                 thumbs_json='["thumbs/sc1.png"]', is_entry=True, is_ending=False,
                 is_return=False, file_path='game/s1.rpy', line_start=1),
        ]
        scene_edges = [
            dict(source='sc1', target='sc2', texts_json='["Next"]',
                 texts_cn_json='["继续"]', branch='menu', has_call=False, unresolved=True),
        ]
        avatars = {'a': 'images/anna.png', 'empty': ''}
        candidates = {'a': ['images/anna.png', 'images/anna_happy.png']}

        db.save_story_build(nodes, edges, avatars, candidates, scenes, scene_edges)

        graph = db.get_story_graph()
        assert len(graph['nodes']) == 2
        assert len(graph['edges']) == 2
        stats = db.story_graph_stats()
        assert stats['nodes'] == 2
        assert stats['edges'] == 2
        assert stats['unresolved'] == 1
        assert stats['built_at']

        # 独立替换入口
        db.replace_story_graph(nodes[:1], edges[:1])
        assert len(db.get_story_graph()['nodes']) == 1
        db.replace_story_scenes(scenes, scene_edges)
        sc_data = db.get_story_scenes()
        assert len(sc_data['scenes']) == 1
        assert len(sc_data['edges']) == 1
        db.replace_char_avatars(avatars, candidates)
        assert db.get_char_avatars() == {'a': 'images/anna.png'}

        # 缩略图与头像偏好
        assert db.get_scene_thumb_pref('sc1') == ''
        db.set_scene_thumb_pref('sc1', 'thumbs/custom.png')
        assert db.get_scene_thumb_pref('sc1') == 'thumbs/custom.png'
        assert db.get_all_scene_thumb_prefs() == {'sc1': 'thumbs/custom.png'}

        assert db.get_char_avatar_pref('a') == ''
        db.set_char_avatar_pref('a', 'images/anna_alt.png')
        assert db.get_char_avatar_pref('a') == 'images/anna_alt.png'

        # 候选头像中包含坏 JSON 与偏好置顶逻辑
        db._conn.execute(
            "INSERT INTO char_avatars (variable, image_path, source, candidates_json) "
            "VALUES ('bad', 'images/bad.png', 'auto', '{not-json')"
        )
        db._conn.commit()
        cands = db.get_char_avatar_candidates()
        assert cands['a']['path'] == 'images/anna_alt.png'
        assert cands['a']['candidates'][0] == 'images/anna_alt.png'
        assert cands['bad'] == {'path': 'images/bad.png', 'candidates': ['images/bad.png']}

        # 场景台词与翻译统计
        assert db.get_scene_dialogue([]) == []
        dlgs = db.get_scene_dialogue(['intro'])
        assert len(dlgs) == 2
        assert dlgs[0]['translated_text'] == '你好！'
        assert db.get_label_translation_stats()['intro'] == {'total': 2, 'translated': 1}

        # 人工关系增改删 + AI 重建保留 manual
        manual_id = db.upsert_relation(dict(
            source_var='a', target_var='Narrator', relation='朋友',
            category='friend', polarity='positive', description='旧识',
        ))
        db.upsert_relation(dict(
            id=manual_id, source_var='a', target_var='Narrator', relation='挚友',
            category='friend', polarity='positive', description='更新后',
        ))
        db.save_relation_build(
            [dict(source_var='a', target_var='b', relation='同学', cooccurrence=3)],
            {'a': '学院', 'Narrator': '系统'},
        )
        rels = db.get_relations()
        assert len(rels) == 2
        assert any(r['id'] == manual_id and r['relation'] == '挚友' and r['source'] == 'manual' for r in rels)
        assert any(r['relation'] == '同学' and r['source'] == 'ai' for r in rels)

        chars = {c['display_name']: c for c in db.get_characters()}
        assert chars['Anna']['faction'] == '学院'
        assert chars['Narrator']['faction'] == '系统'

        db.replace_ai_relations([])
        db.set_character_factions({'a': '新阵营'})
        assert [r['id'] for r in db.get_relations()] == [manual_id]
        db.delete_relation(manual_id)
        assert db.get_relations() == []

        # 清空剧情图与场景
        db.clear_story_graph()
        assert db.get_story_graph() == {'nodes': [], 'edges': []}
        assert db.get_story_scenes() == {'scenes': [], 'edges': []}
        assert db.get_meta('graph_built_at') == ''
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. UpdateRepo：失效译文、模糊复核状态流转、JSON 导出
# ---------------------------------------------------------------------------

def test_update_repo_obsolete_review_and_json_export(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.set_meta_many({
            'name': 'Demo',
            'game_dir': 'game',
            'model_config_name': 'mock',
            'last_position': json.dumps({'tab': 'dialogue', 'page': 2}),
        })
        db.insert_characters([
            dict(variable='a', display_name='Anna', cn_name='安娜'),
            dict(variable='b', display_name='Bob', cn_name=''),
        ])
        db.insert_dialogues([
            dict(file_path='game/a.rpy', label='l1', line_number=1,
                 character='a', original_text='Hello Anna', translated_text='你好安娜',
                 is_translated=True),
        ])
        db.insert_ui_texts([
            dict(file_path='game/ui.rpy', label='', line_number=1,
                 original_text='Start', translated_text='开始', is_translated=True),
        ])
        db.add_glossary_term('Harbor', '港口', term_type='place', source='manual')

        db.save_obsolete([
            dict(kind='dialogue', file_path='game/old.rpy', character='a',
                 original_text='Old line', translated_text='旧句'),
        ])
        obs = db.get_obsolete()
        assert len(obs) == 1 and obs[0]['translated_text'] == '旧句'

        db.save_update_review([
            dict(target_kind='dialogue', target_id=1, new_original='Hello Anna!',
                 old_original='Hello Anna', old_translation='你好安娜', ratio=0.92),
            dict(target_kind='ui', target_id=1, new_original='Start!',
                 old_original='Start', old_translation='开始', ratio=0.80, status='applied'),
        ])
        assert len(db.get_update_review()) == 2
        pending = db.get_update_review(status='pending')
        assert len(pending) == 1
        db.set_review_status(pending[0]['id'], 'skipped')
        assert len(db.get_update_review(status='skipped')) == 1
        assert db.get_update_review(status='pending') == []

        exported = db.to_json_dict()
        assert exported['name'] == 'Demo'
        assert exported['char_dict'] == {'Anna': '安娜'}
        assert exported['last_position'] == {'tab': 'dialogue', 'page': 2}
        assert len(exported['dialogues']) == 1
        assert len(exported['ui_texts']) == 1
        assert len(exported['glossary']) == 1
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. FailedRepo：计数校验、批次查询/删除/清空、过滤与 replace_failures 原子回滚
# ---------------------------------------------------------------------------

def test_failed_repo_lifecycle_and_atomic_replace(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.insert_dialogues([
            dict(file_path='g.rpy', line_number=i, original_text=f'L{i}',
                 translated_text='已译' if i == 2 else '', is_translated=(i == 2))
            for i in range(1, 5)
        ])
        db.insert_ui_texts([
            dict(file_path='u.rpy', line_number=1, original_text='Play'),
        ])
        ids = [r['id'] for r in db.get_all_dialogues()]
        ui_id = db.get_all_ui_texts()[0]['id']

        with pytest.raises(ValueError, match='未知内容类型'):
            db.count_failed_items('invalid')

        b1 = db.add_failed_batch('dialogue', [
            dict(id=ids[0], original_text='L1', reason='count mismatch'),
            dict(id=ids[1], original_text='L2', reason='already done'),
        ], error='bad count')
        b2 = db.add_failed_batch('ui', [
            dict(id=ui_id, original_text='Play', reason='bad json'),
        ], error='json')

        assert db.count_failed_items('dialogue') == 1
        assert db.count_failed_items('ui') == 1
        assert db.count_failed_batches() == 2
        assert db.count_failed_batches('dialogue') == 1
        assert db.count_failed_batches('ui') == 1
        assert len(db.list_failed_batches()) == 2
        assert len(db.list_failed_batches('dialogue')) == 1
        assert db.get_failed_batch(b1)['error'] == 'bad count'
        assert db.get_failed_batch(999999) is None

        # filter_untranslated_items：空输入 + 已译剔除
        assert db.filter_untranslated_items('dialogue', []) == []
        remaining = db.filter_untranslated_items('dialogue', [
            dict(id=ids[0], original_text='L1'),
            dict(id=ids[1], original_text='L2'),
        ])
        assert [r['id'] for r in remaining] == [ids[0]]

        # update / delete / replace_failures 并发冲突回滚
        db.update_failed_batch_items(b1, [dict(id=ids[2], original_text='L3')])
        assert db.get_failed_batch(b1)['items'][0]['id'] == ids[2]

        with pytest.raises(RuntimeError, match='失败记录已变化'):
            db.replace_failures('dialogue', [b1, 999999], [([dict(id=ids[3])], 'retry')])
        assert db.get_failed_batch(b1) is not None  # 回滚后原记录仍在

        db.replace_failures('dialogue', [b1], [([dict(id=ids[3])], 'still failed'), ([], 'empty')])
        assert db.get_failed_batch(b1) is None
        assert db.count_failed_batches('dialogue') == 1

        db.clear_failed_batches('ui')
        assert db.count_failed_batches('ui') == 0
        rem_id = db.list_failed_batches('dialogue')[0]['id']
        db.delete_failed_batch(rem_id)
        assert db.count_failed_batches() == 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 4. GlossaryRepo：按类型过滤、空条目去重跳过、候选筛选、prompt 顺序
# ---------------------------------------------------------------------------

def test_glossary_repo_filtering_and_prompt_order(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.add_glossary_term('Mana', '魔力', term_type='system', source='manual')
        db.add_glossary_term('SaveSlot', '存档槽', term_type='ui', source='auto', user_confirmed=False)
        db.add_glossary_term('Unresolved', '', term_type='other', source='discovery', user_confirmed=False)
        db.add_glossary_batch([
            dict(en_term='  ', cn_term='空', term_type='other'),
            dict(en_term='mana', cn_term='重复忽略', term_type='other'),
            dict(en_term='Guild', cn_term='公会', term_type='place', source='auto'),
        ], default_source_lang='en')

        assert db.get_glossary(term_type='system') == {'Mana': '魔力'}
        assert 'Guild' in db.get_glossary()
        rows, total = db.get_glossary_page(source='candidate')
        assert total == 1 and rows[0]['en_term'] == 'Unresolved'
        rows_desc, _ = db.get_glossary_page(search='m', sort_by='invalid_col', sort_order='desc')
        assert any(r['en_term'] == 'Mana' for r in rows_desc)

        updated, inserted = db.upsert_glossary_batch([('Mana', '魔法值'), ('Quest', '任务')])
        assert (updated, inserted) == (1, 1)
        assert db.get_glossary_term('Mana')['cn_term'] == '魔法值'
        assert db.get_glossary_term('Mana')['source'] == 'manual'
        assert db.get_glossary_term('Missing') is None

        prompt = db.get_glossary_for_prompt()
        assert 'SaveSlot → 存档槽' in prompt
        assert 'Guild → 公会' in prompt
        assert 'Unresolved' not in prompt

        db.delete_glossary_term('Quest')
        assert db.get_glossary_term('Quest') is None
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 5. CharacterRepo：坏 aliases、同名/变量定位、profile 容错、空选区、缺表降级
# ---------------------------------------------------------------------------

def test_character_repo_edge_cases_and_profiles(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.insert_characters([
            dict(variable='', display_name='', cn_name=''),  # 跳过
            dict(variable='a', display_name='Anna', cn_name='Anna', aliases=['Annie', '  ', 123]),
            dict(variable='', display_name='Guard', cn_name=''),
        ])
        # 更新已有行：旧译名等于旧显示名时跟随新显示名
        db.insert_characters([
            dict(variable='a', display_name='Anna M.', aliases=['Ann']),
            dict(variable='', display_name='Guard', cn_name='守卫'),
        ])
        anna = db.get_character_by_name('a')
        assert anna['display_name'] == 'Anna M.'
        assert anna['cn_name'] == 'Anna M.'
        assert anna['aliases'] == ['Ann']
        assert db.get_character_by_name('no_such_char') is None

        # 直接写入非 JSON / 非列表 aliases 验证容错
        db._conn.execute("UPDATE characters SET aliases='{bad' WHERE variable='a'")
        db._conn.execute("UPDATE characters SET aliases='\"not-a-list\"' WHERE display_name='Guard'")
        db._conn.commit()
        assert db.get_character_by_name('a')['aliases'] == []
        assert db.get_character_by_name('Guard')['aliases'] == []

        # update_character_cn_name / update_character_profile 新增与按 variable 更新
        db.update_character_cn_name('Elena', '艾琳娜', variable='elena')
        db.update_character_cn_name('Elena', '埃琳娜', variable='elena')
        assert db.get_character_by_name('elena')['cn_name'] == '埃琳娜'
        db.update_character_profile('Elena', {'tone': 'gentle'}, variable='elena')
        db.update_character_profile('NewGuy', {'tone': 'rough'}, variable='ng')
        assert db.get_profile('elena') == {'tone': 'gentle'}
        assert db.get_profile('NewGuy') == {'tone': 'rough'}
        assert db.get_profile('missing') is None

        # 坏 profile_json 不影响 get_all_profiles
        db._conn.execute("UPDATE characters SET profile_json='{broken' WHERE variable='ng'")
        db._conn.commit()
        profiles = db.get_all_profiles()
        assert profiles['Elena'] == {'tone': 'gentle'}
        assert 'NewGuy' not in profiles

        # keep_original_names 空选区不退化全选
        assert db.keep_original_names(enabled=True, ids=[]) == 0
        db.update_cn_names_batch([(anna['id'], '安娜')])
        assert db.get_character_by_name('a')['cn_name'] == '安娜'
        db.update_character_lines_count('elena', 5)
        db.reset_character_lines_count()
        assert db.get_character_by_name('elena')['lines_count'] == 0

        # save_character_name_sources 边界：空 variable 跳过、replace_stale 清理旧记录
        db.save_character_name_sources([
            dict(variable='  '),
            dict(variable='elena', def_file='game/c.rpy', def_line=3,
                 name_kind='dynamic', name_source_var='elena_name',
                 candidates=['Elena', 'Elly'], player_input_state='invalid',
                 parse_completeness='invalid', has_player_input=True),
            dict(variable='old_var', def_file='game/old.rpy', def_line=1),
        ])
        srcs = db.get_character_name_sources()
        assert srcs['elena']['player_input_state'] == 'true'
        assert srcs['elena']['parse_completeness'] == 'complete'
        db.save_character_name_sources([
            dict(variable='elena', def_file='game/c.rpy', def_line=4, name_kind='static'),
        ], replace_stale=True)
        assert 'old_var' not in db.get_character_name_sources()

        # 损坏 candidates_json 读取容错
        db._conn.execute("UPDATE character_name_sources SET candidates_json='{oops' WHERE variable='elena'")
        db._conn.commit()
        assert db.get_character_name_sources()['elena']['candidates'] == []

        # 缺表时降级返回空字典
        db._conn.execute("DROP TABLE character_name_sources")
        db._conn.commit()
        assert db.get_character_name_sources() == {}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 6. EmbeddedRepo：合并重定位、翻转历史、过滤评审、decide/undo 保护
# ---------------------------------------------------------------------------

def test_embedded_repo_merge_review_and_undo_flows(tmp_path):
    db = _open_db(tmp_path)
    try:
        c1 = _make_cand(line=10, col_start=5, raw='"Start"', text='Start', context_hash='h1')
        c2 = _make_cand(line=20, col_start=5, raw='"Quit"', text='Quit', kind='label', context_hash='h2')
        merged = db.merge_embedded_candidates([c1, c2], full_scan=True)
        assert len(merged) == 2
        id1, id2 = merged[0]['id'], merged[1]['id']

        embedded_key = db._embedded_key({'rel_file': 'a.rpy', 'line': 3, 'raw': '"x"'})
        assert embedded_key == ('a.rpy', 3, '"x"')

        # 非法 ai_keep 抛错；记录翻转历史
        with pytest.raises(ValueError, match='无效的内嵌文本判定'):
            db.update_embedded_ai(id1, 2, 'bad')
        db.update_embedded_ai(id1, 1, 'ok', stage='screen')
        db.update_embedded_ai(id1, 0, 'actually skip', stage='refine')
        assert db.get_embedded_flip_history() == [id1]
        assert db.get_embedded_candidate(id1)['ai_keep'] == 0
        assert db.get_embedded_candidate(99999) is None

        # 空批量更新安全无副作用
        db.update_embedded_apply_paths({})
        db.set_embedded_status([], 'skipped')
        db.update_embedded_apply_paths({id1: 'table', id2: 'wrap'})

        # 评审视图筛选：processed / result_keys / kind / search / all_rows / selection
        rev_all = db.embedded_review(all_rows=True)
        assert len(rev_all) == 2
        rev_sel = db.embedded_review(tab='drop', result_keys=[id1], kind='button', search='sta', selection=True)
        assert rev_sel['chosen'] == [str(id1)]
        assert len(rev_sel['rows']) == 1

        # 标记已提取后 decide_embedded 必须拒绝
        db.set_embedded_status([id2], 'marked')
        with pytest.raises(ValueError, match='已提取条目需先撤销提取'):
            db.decide_embedded(lambda: [db.get_embedded_candidate(id2)], 'skipped')
        rev_done = db.embedded_review(tab='done', processed='marked', all_rows=True)
        assert [r['id'] for r in rev_done] == [id2]
        assert db.embedded_extra_columns('wrap') == {}
        assert len(db.get_marked_embedded('wrap')) == 1
        assert len(db.get_marked_embedded()) == 1
        assert len(db.get_all_marked_embedded()) == 1
        assert len(db.get_table_marked_embedded()) == 0

        # undo_embedded：未处理行拒绝，已提取行触发 rebuild
        rebuilt = []
        with pytest.raises(ValueError, match='请选择已处理的条目'):
            db.undo_embedded(lambda: [db.get_embedded_candidate(id1)], lambda: rebuilt.append(1))
        res = db.undo_embedded(lambda: [db.get_embedded_candidate(id2)], lambda: rebuilt.append(1))
        assert res == {'updated': 1, 'marked': 1} and rebuilt == [1]

        # 清理过期候选与重定位
        db.delete_embedded_stale([id1])
        assert db.get_embedded_candidate(id2) is None
        db.update_embedded_position(id1, 15, 8)
        assert db.get_embedded_candidate(id1)['line'] == 15
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 7. Base 锁与事务嵌套保护
# ---------------------------------------------------------------------------

def test_base_tracked_lock_and_exclusive_transaction_guards(tmp_path):
    db = _open_db(tmp_path)
    try:
        # 显式带 timeout 获取锁并查询归属
        assert db._lock.acquire(timeout=0.5)
        try:
            assert db._lock.owned_by_current_thread()
            other_owned = []
            t = threading.Thread(target=lambda: other_owned.append(db._lock.owned_by_current_thread()))
            t.start()
            t.join()
            assert other_owned == [False]
        finally:
            db._lock.release()
        assert not db._lock.owned_by_current_thread()

        # 活动事务内禁止嵌套 exclusive_transaction
        db._conn.execute('BEGIN')
        try:
            with pytest.raises(RuntimeError, match='禁止在活动事务内嵌套'):
                with db.exclusive_transaction():
                    pass
        finally:
            db._conn.rollback()

        # 未连接时 exclusive_transaction 自动连接；异常自动回滚
        db.close()
        with pytest.raises(RuntimeError, match='boom'):
            with db.exclusive_transaction() as conn:
                conn.execute("INSERT INTO project_meta (key, value) VALUES ('temp_k', 'v')")
                raise RuntimeError('boom')
        assert db.get_meta('temp_k') == ''
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 8. ContentRepo：冲突保护、替换、多层单元关联/碰撞、跨层迁移预览与提交、上下文/抽样
# ---------------------------------------------------------------------------

def test_content_repo_save_replace_and_filters(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.insert_characters([dict(variable='a', display_name='Anna', cn_name='安娜')])
        db.insert_dialogues([
            dict(file_path='game/s1.rpy', label='l1', line_number=1,
                 character='a', original_text='Hello Anna', translated_text='你好安娜',
                 is_translated=True),
            dict(file_path='game/s1.rpy', label='l1', line_number=2,
                 character='a', original_text='Bye Anna', translated_text='',
                 is_translated=False),
            dict(file_path='game/s2.rpy', label='', line_number=1,
                 character='b', original_text='No label line 1', translated_text='无标签1',
                 is_translated=True),
            dict(file_path='game/s2.rpy', label='', line_number=2,
                 character='b', original_text='No label line 2'),
            dict(file_path='', label='', line_number=0,
                 character='', original_text='Orphan line 1'),
            dict(file_path='', label='', line_number=0,
                 character='', original_text='Orphan line 2'),
        ])
        all_d = db.get_all_dialogues()
        by_orig = {r['original_text']: r['id'] for r in all_d}
        d1, d2 = by_orig['Hello Anna'], by_orig['Bye Anna']

        # save_translation_if_unchanged 边界
        with pytest.raises(ValueError, match='未知内容类型'):
            db.save_translation_if_unchanged('bad', d1, '', 'x')
        assert db.save_translation_if_unchanged('dialogue', 99999, '', 'x') == ''
        # 人工已改文 -> 返回现值不覆盖
        assert db.save_translation_if_unchanged('dialogue', d1, '旧译文', '新译文') == '你好安娜'
        # expected_source 不匹配 -> 拒写
        with pytest.raises(ValueError, match='人名匹配已变化'):
            db.save_translation_if_unchanged('dialogue', d2, '', '再见安娜', expected_source='mismatch')

        # replace_translations 校验、预览与摘要不匹配保护
        with pytest.raises(ValueError, match='查找文字'):
            db.replace_translations('dialogue', '', 'x')
        pv = db.replace_translations('dialogue', '你好', '您好', filter_mode='translated',
                                     search='Hello', character='a')
        assert pv['count'] == 1 and pv['occurrences'] == 1
        with pytest.raises(ValueError, match='重新预览'):
            db.replace_translations('dialogue', '你好', '您好', filter_mode='translated',
                                    search='Hello', character='a', expected_digest='wrong')
        res = db.replace_translations('dialogue', '你好', '您好', filter_mode='translated',
                                      search='Hello', character='a', expected_digest=pv['digest'])
        assert res['count'] == 1
        assert db.get_dialogue(d1)['translated_text'] == '您好安娜'

        # 筛选、排序、ID 列表与清空边界
        assert len(db.get_untranslated_dialogues(limit=2)) == 2
        assert len(db.get_dialogues_filtered(filter_mode='untranslated', character='a')) == 1
        assert len(db.get_dialogues_by_character('a')) == 2
        page, total = db.get_dialogues_page(filter_mode='translated', search='您好', sort_by='character', sort_order='desc')
        assert total == 1 and page[0]['id'] == d1
        assert db.get_ids_filtered('dialogue', filter_mode='translated') == sorted([d1, by_orig['No label line 1']])

        with pytest.raises(ValueError, match='未知内容类型'):
            db.clear_translations('other', [d1])
        assert db.clear_translations('dialogue', []) == 0
        assert db.clear_translations('dialogue', [d1]) == 1
        assert db.get_dialogue(d1)['is_translated'] is False

        # get_dialogue_context 全分支
        assert db.get_dialogue_context(d1, 'dialogue', count=0) == ([], [])
        assert db.get_dialogue_context(99999, 'dialogue', count=2) == ([], [])
        before, after = db.get_dialogue_context(d1, 'dialogue', count=2)
        assert before == [] and len(after) == 1
        no_lbl_b, no_lbl_a = db.get_dialogue_context(by_orig['No label line 2'], 'dialogue', count=2)
        assert len(no_lbl_b) == 1 and no_lbl_a == []
        orph_b, orph_a = db.get_dialogue_context(by_orig['Orphan line 2'], 'dialogue', count=2)
        assert len(orph_b) == 2 and orph_b[-1]['original_text'] == 'Orphan line 1' and orph_a == []

        # UI 过滤、insert_ui_texts_new_only、find_unique_by_original_conn
        db.insert_ui_texts([
            dict(file_path='u.rpy', line_number=1, original_text='Play', translated_text='开始', is_translated=True),
            dict(file_path='u.rpy', line_number=2, original_text='Play', translated_text='游玩', is_translated=True),
            dict(file_path='u.rpy', line_number=3, original_text='Quit', translated_text='', is_translated=False),
        ])
        assert db.insert_ui_texts_new_only([]) == 0
        assert db.insert_ui_texts_new_only([
            dict(original_text=''),
            dict(original_text='Play'),
            dict(original_text='Load'),
            dict(original_text='Load'),
        ]) == 1
        assert db.find_ui_text_by_original('Play') is None  # 同层多条异译
        assert db.find_ui_text_by_original('NotExist') is None
        assert db.find_dialogue_by_original('Bye Anna')['id'] == d2
        assert len(db.get_untranslated_ui_texts(limit=1)) == 1
        ui_ids = db.get_ids_filtered('ui', filter_mode='translated', search='Play')
        assert len(ui_ids) == 2
        assert len(db.get_ui_texts_filtered(filter_mode='untranslated')) == 2
        assert db.update_ui_hints({'Quit': 'Main menu button'}) == 1
        assert len(db.iter_translated_pairs()) == 3

        # sample_dialogue_texts 空库与截断
        assert db.sample_dialogue_texts(limit=25)
    finally:
        db.close()

    empty_db = _open_db(tmp_path, 'empty.db')
    try:
        assert empty_db.sample_dialogue_texts() == ''
    finally:
        empty_db.close()


def test_content_repo_tl_units_linking_and_layer_migration(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.set_meta('tl_target_language', 'chinese')

        # 重复物理键碰撞必须中止写入
        with pytest.raises(ValueError, match='重复物理单元键碰撞'):
            db.save_tl_units([
                dict(unit_key='dup1', tl_language='chinese', original_text='A'),
                dict(unit_key='dup1', tl_language='chinese', original_text='B'),
            ])
        db.save_tl_units([])
        assert db.get_tl_layer_summary()['layers'] == []

        # 插入活动层 chinese 与非目标层 Chinese
        db.insert_dialogues([
            dict(file_path='g.rpy', line_number=1, character='a', original_text='Hi',
                 tl_language='chinese', tl_identifier='l1', tl_seq=0, tl_file='tl/chinese/g.rpy',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key='u_t1'),
            dict(file_path='g.rpy', line_number=2, character='a', original_text='LegacyFile',
                 tl_language='chinese', tl_identifier='l2', tl_seq=0, tl_file='tl/chinese/g.rpy',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key=''),
            dict(file_path='g.rpy', line_number=3, character='a', original_text='LegacyNoFile',
                 tl_language='chinese', tl_identifier='l3', tl_seq=0, tl_file='',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key=''),
            dict(file_path='g.rpy', line_number=4, character='a', original_text='Ambig',
                 tl_language='chinese', tl_identifier='l4', tl_seq=0, tl_file='tl/chinese/g.rpy',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key='u_amb'),
            dict(file_path='g.rpy', line_number=5, character='a', original_text='Ambig',
                 tl_language='chinese', tl_identifier='l4', tl_seq=0, tl_file='tl/chinese/g.rpy',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key='u_amb'),
            dict(file_path='g.rpy', line_number=6, character='a', original_text='Already',
                 translated_text='已有译文', is_translated=True,
                 tl_language='chinese', tl_identifier='l5', tl_seq=0, tl_file='tl/chinese/g.rpy',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key='u_alr'),
        ])
        db.insert_ui_texts([
            dict(file_path='u.rpy', line_number=1, original_text='Start',
                 tl_language='chinese', tl_identifier='strings', tl_seq=0, tl_file='tl/chinese/u.rpy',
                 tl_block_occ=0, tl_block_type='strings', tl_unit_key='u_ui_str'),
            dict(file_path='u.rpy', line_number=2, original_text='NamedUI',
                 tl_language='chinese', tl_identifier='btn_ok', tl_seq=0, tl_file='tl/chinese/u.rpy',
                 tl_block_occ=0, tl_block_type='dialogue', tl_unit_key='u_ui_named'),
        ])

        db.save_tl_units([
            dict(unit_key='u_t1', tl_language='chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l1', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='Hi', row_kind='dialogue', is_active_layer=True),
            dict(unit_key='u_t3', tl_language='chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l2', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='LegacyFile', row_kind='dialogue', is_active_layer=True),
            dict(unit_key='u_t4', tl_language='chinese', tl_file='',
                 tl_identifier='l3', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='LegacyNoFile', row_kind='dialogue', is_active_layer=True),
            dict(unit_key='u_amb', tl_language='chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l4', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='Ambig', row_kind='dialogue', is_active_layer=True),
            dict(unit_key='u_unlinked', tl_language='chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='missing', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='Gone', row_kind='dialogue', is_active_layer=True),
            # 非目标层 Chinese：用于跨层迁移预览与提交
            dict(unit_key='src_hi', tl_language='Chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l1', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='Hi', translated_text='嗨', is_translated=True,
                 row_kind='dialogue', is_active_layer=False),
            dict(unit_key='src_alr', tl_language='Chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l5', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='Already', translated_text='不该覆盖', is_translated=True,
                 row_kind='dialogue', is_active_layer=False),
            dict(unit_key='src_amb', tl_language='Chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l4', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='Ambig', translated_text='冲突', is_translated=True,
                 row_kind='dialogue', is_active_layer=False),
            dict(unit_key='src_ui_str', tl_language='Chinese', tl_file='tl/chinese/u.rpy',
                 tl_identifier='strings', tl_block_occ=0, tl_seq=0, tl_block_type='strings',
                 speaker='', original_text='Start', translated_text='开始', is_translated=True,
                 row_kind='ui', is_active_layer=False),
            dict(unit_key='src_ui_named', tl_language='Chinese', tl_file='tl/chinese/u.rpy',
                 tl_identifier='btn_ok', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='', original_text='NamedUI', translated_text='确定', is_translated=True,
                 row_kind='ui', is_active_layer=False),
            dict(unit_key='src_untrans', tl_language='Chinese', tl_file='tl/chinese/g.rpy',
                 tl_identifier='l2', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='LegacyFile', translated_text='', is_translated=False,
                 row_kind='dialogue', is_active_layer=False),
            dict(unit_key='src_only', tl_language='Chinese', tl_file='tl/chinese/x.rpy',
                 tl_identifier='only', tl_block_occ=0, tl_seq=0, tl_block_type='dialogue',
                 speaker='a', original_text='OnlyInSrc', translated_text='独有', is_translated=True,
                 row_kind='dialogue', is_active_layer=False),
        ])

        summary = db.get_tl_layer_summary()
        assert summary['has_multiple_layers'] is True

        detail = db.link_tl_units_to_rows_detailed()
        assert detail['linked'] == 3
        assert 'u_amb' in detail['ambiguous_units']
        assert 'u_unlinked' in detail['unlinked_units']
        assert db.link_tl_units_to_rows() == 3

        # 无效迁移参数返回空预览
        bad_pv = db.preview_layer_migration('chinese', 'chinese')
        assert bad_pv['digest'] == ''
        with pytest.raises(ValueError, match='缺少迁移预览摘要'):
            db.apply_layer_migration('Chinese', '')

        pv = db.preview_layer_migration('Chinese', 'chinese')
        assert pv['migratable_translated'] == 3  # Hi + Start + NamedUI
        assert pv['skipped_already_translated'] == 1
        assert pv['ambiguous_conflicts'] == 1
        assert pv['unique_in_source_only'] == 1

        with pytest.raises(ValueError, match='已变化'):
            db.apply_layer_migration('Chinese', 'bad-digest', 'chinese')

        res = db.apply_layer_migration('Chinese', pv['digest'], 'chinese')
        assert res['migrated'] == 3
        assert db.find_dialogue_by_original('Hi')['translated_text'] == '嗨'
        assert db.find_dialogue_by_original('Already')['translated_text'] == '已有译文'
        assert db.find_ui_text_by_original('Start')['translated_text'] == '开始'
        assert db.find_ui_text_by_original('NamedUI')['translated_text'] == '确定'
        # 多层证据存在时 iter_translated_pairs 仅取活动层
        pairs = db.iter_translated_pairs('chinese')
        assert ('Hi', '嗨') in pairs
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 9. TemplateRepo：语言档案、表面形式、驳回发现词、模板差异与历史绑定
# ---------------------------------------------------------------------------

def test_template_repo_language_profiles_surface_forms_and_diffs(tmp_path):
    db = _open_db(tmp_path)
    try:
        db.insert_characters([
            dict(variable='a', display_name='Anna', cn_name=''),
        ])
        anna = db.get_character_by_name('a')
        db.insert_dialogues([
            dict(file_path='game/ch1.rpy', label='s1', line_number=1,
                 character='a', original_text='Anna', translated_text='安娜', is_translated=True),
            dict(file_path='game/ch1.rpy', label='s1', line_number=2,
                 character='a', original_text='Hello Anna!', translated_text='你好，安娜！', is_translated=True),
        ])

        # 多作用域语言档案
        db.set_source_language_profile('project', '', mode='auto', detected_lang='en')
        db.set_source_language_profile('bucket', 'ui', mode='locked', override_lang='en')
        db.set_source_language_profile('bucket', 'engine_ui', mode='und')
        db.set_source_language_profile('file', 'game/ch1.rpy', mode='locked', override_lang='fr')
        db.set_source_language_profile('file', 'game/ch2.rpy', mode='auto', detected_lang='de')
        db.set_source_language_profile('file', 'game/ch3.rpy', mode='und')
        db.set_source_language_profile('scene', 's1', mode='locked', override_lang='es')
        db.set_source_language_profile('scene', 's2', mode='auto', detected_lang='it')
        db.set_source_language_profile('scene', 's3', mode='und')
        db.set_source_language_profile('row', 'dialogue-1', mode='locked', override_lang='pt')
        db.set_source_language_profile('row', 'dialogue-2', mode='und')

        cfg = db.build_language_config()
        assert cfg.file_overrides['game/ch1.rpy'] == 'fr'
        assert cfg.auto_file_profiles['game/ch2.rpy'] == 'de'
        assert cfg.file_overrides['game/ch3.rpy'] == 'und'
        assert cfg.scene_overrides['s1'] == 'es'
        assert cfg.auto_scene_profiles['s2'] == 'it'
        assert cfg.scene_overrides['s3'] == 'und'
        assert cfg.row_overrides['dialogue-1'] == 'pt'
        assert cfg.row_overrides['dialogue-2'] == 'und'
        assert cfg.engine_ui_language == 'und'

        # 坏 JSON 档案读取容错与删除
        db._conn.execute(
            "UPDATE source_language_profiles SET candidates_json='{bad', evidence_json='{bad' "
            "WHERE scope_type='project'"
        )
        db._conn.commit()
        proj_p = [p for p in db.get_source_language_profiles() if p['scope_type'] == 'project'][0]
        assert proj_p['candidates'] == [] and proj_p['evidence'] == []
        assert db.delete_source_language_profile('row', 'dialogue-2', commit=False) is True
        db._conn.commit()

        # 表面形式增删
        db.set_name_surface_form(anna['id'], 'Annie', lang='en', form_type='nickname')
        forms = db.get_name_surface_forms()
        assert len(forms) == 1 and forms[0]['surface_form'] == 'Annie'
        assert db.delete_name_surface_form(forms[0]['id']) is True
        assert db.get_name_surface_forms() == []

        # 驳回发现词边界
        assert db.dismiss_discovery_word('  ') is False
        assert db.restore_discovery_word('  ') is False
        assert db.dismiss_discovery_word('Harbor', source_lang='en') is True
        assert [w['word'] for w in db.get_dismissed_discovery_words()] == ['Harbor']
        assert db.restore_discovery_word('harbor') is True
        assert db.get_dismissed_discovery_words() == []

        # 元数据/状态/组件损坏 JSON 降级
        db._conn.execute(
            "INSERT OR REPLACE INTO name_data_state (id, generation, status, coverage_json, issues_json, stats_json) "
            "VALUES (1, 2, 'ready', '{bad', '[]', '{}')"
        )
        db._conn.execute(
            "INSERT OR REPLACE INTO name_data_component (component, version, input_digest, status, coverage_json, issues_json, stats_json, generation) "
            "VALUES ('scan', '1', 'abc', 'ok', '{bad', '{bad', '{bad', 2)"
        )
        db._conn.commit()
        assert db.get_name_data_state()['coverage'] == {}
        comp = db.get_name_data_components()['scan']
        assert comp['coverage'] == {} and comp['issues'] == [] and comp['stats'] == {}

        # 历史绑定预览与 digest 校验
        pv = db.bind_history()
        assert pv['count'] >= 1
        with pytest.raises(ValueError, match='重新预览'):
            db.bind_history(digest='wrong')
        res = db.bind_history(digest=pv['digest'])
        assert res['count'] == pv['count']
        assert db.get_character_by_name('a')['cn_name'] == '安娜'
        db.check_name_templates()

        # 空 ID 与 snapshot_templates 非法表校验
        assert db.approved_names('dialogue', []) == {}
        with pytest.raises(ValueError):
            db.snapshot_templates('unknown_table', [])

        # _apply_template_diffs_conn 并发变更中止保护（在事务中验证整批回滚且释放写锁）
        with pytest.raises(ValueError, match='中止模板差异写入'):
            with db.exclusive_transaction() as conn:
                db._apply_template_diffs_conn(conn, [('dialogues', 99999, 'x', '', 'y')])

        # 另一连接写入触发外部变更检测
        other = sqlite3.connect(str(db.db_path))
        try:
            other.execute("INSERT OR REPLACE INTO project_meta (key, value) VALUES ('ext_k', '1')")
            other.commit()
        finally:
            other.close()
        assert db.get_name_policy_meta()['ruleset']
        assert db.get_name_ruleset_events() == []
        assert db.get_name_policy_history() == []
        db.invalidate_name_caches()
    finally:
        db.close()


def test_export_layer_summary_avoids_sqlite_sorter(tmp_path):
    db = _open_db(tmp_path)
    try:
        db._conn.executemany(
            'INSERT INTO tl_units(unit_key,tl_language,row_kind,is_active_layer,is_translated) VALUES(?,?,?,?,?)',
            [('a', 'en', 'ui', 0, 1), ('b', 'en', 'dialogue', 1, 0),
             ('c', 'EN', 'dialogue', 0, 1), ('d', 'en', 'ui', 0, 0)])
        queries = []
        db._conn.set_trace_callback(queries.append)
        layers = db.get_tl_layer_summary()['layers']
        db._conn.set_trace_callback(None)
        assert [r['tl_language'] for r in layers] == ['EN', 'en']
        assert layers[0]['dialogue_translated'] == 1 and not layers[0]['is_active_layer']
        assert layers[1] == dict(tl_language='en', is_active_layer=True, total=3, translated=1,
                                 dialogue_count=1, dialogue_translated=0, ui_count=2, ui_translated=1)
        sql, = [s for s in queries if 'FROM tl_units' in s]
        ops = {row[1] for row in db._conn.execute('EXPLAIN ' + sql)}
        assert 'SorterOpen' not in ops
    finally:
        db.close()
