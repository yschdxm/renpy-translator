"""翻译模板多语言层隔离、交错块解析、单元身份追踪与导出非目标层字节保护测试。"""
from pathlib import Path
from unittest.mock import Mock

from database import ProjectDatabase
from services.embedded_table import existing_tl_olds
from services.game_export import GameExporter
from services.project_creation import dedupe_translations, parse_tl_dir
from tl_parser import inspect_tl_layers, parse_translation_files


DUAL_LAYER_RPY = '''\
# game/Dia 10.rpy:21
translate Chinese Day10_114a8af9:

    # er "Hola mundo."
    er "你好世界（大写层译文）。"

# game/Dia 10.rpy:22
translate chinese Day10_114a8af9:

    # er "Hola mundo."
    er "Hola mundo."

# game/Dia 10.rpy:25
translate Chinese Day10_onlyupper:

    # er "Solo en Chinese."
    er "仅大写层。"

# game/Dia 10.rpy:26
translate chinese Day10_onlylower:

    # er "Solo en chinese."
    er "Solo en chinese."

translate Chinese strings:

    # game/screens.rpy:10
    old "Aceptar"
    new "同意"

translate chinese strings:

    # game/screens.rpy:10
    old "Aceptar"
    new ""

translate chinese python:
    # python 块内字符串不得被误提取成台词
    x = "Not a dialogue"

translate chinese style default:
    font "DejaVuSans.ttf"

# 交错回到对话块（旧版 in_strings 永不复位会丢失此块！）
# game/Dia 10.rpy:40
translate chinese Day10_after_strings:

    # er "Despues de strings."
    er "Despues de strings."
'''


def test_interleaved_blocks_and_case_sensitive_layers(tmp_path):
    game = tmp_path / 'game_proj'
    tl_dir = game / 'game' / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'Dia 10.rpy').write_text(DUAL_LAYER_RPY, encoding='utf-8-sig')

    # 1) 审计枚举：严格区分 Chinese / chinese，忽略 python / style 块，不丢交错对话块
    audit = inspect_tl_layers(tl_dir, game)
    assert audit['exists'] is True
    assert audit['has_multiple_layers'] is True
    assert set(audit['layers'].keys()) == {'Chinese', 'chinese'}
    assert audit['layers']['Chinese']['dialogue_count'] == 2
    assert audit['layers']['Chinese']['dialogue_translated'] == 2
    assert audit['layers']['chinese']['dialogue_count'] == 3  # 含 strings 之后的交错对话块！
    assert audit['layers']['chinese']['dialogue_translated'] == 0
    assert audit['layers']['Chinese']['ui_count'] == 1
    assert audit['layers']['chinese']['ui_count'] == 1
    assert audit['unique_dialogue_by_layer']['Chinese'] == 1
    assert audit['unique_dialogue_by_layer']['chinese'] == 2

    # 2) parse_tl_dir：活动层仅入库 chinese，非目标层 Chinese 完整保留在 tl_units(is_active_layer=False)
    res = parse_tl_dir(tl_dir, game, logger=Mock(), target_language='chinese')
    assert len(res['dialogues']) == 3
    assert all(d['tl_language'] == 'chinese' for d in res['dialogues'])
    assert any(d['original_text'] == 'Despues de strings.' for d in res['dialogues'])
    assert not any('Not a dialogue' in d['original_text'] for d in res['dialogues'])

    inactive_units = [u for u in res['tl_units'] if not u['is_active_layer']]
    assert len(inactive_units) == 3  # 2 dialogues + 1 string in Chinese
    assert all(u['tl_language'] == 'Chinese' for u in inactive_units)
    assert sum(1 for u in inactive_units if u['is_translated']) == 3


def test_dedupe_translations_respects_tl_language_case():
    rows = [
        {'tl_language': 'Chinese', 'file_path': 'a.rpy', 'original_text': 'Hola', 'translated_text': '你好', 'is_translated': True},
        {'tl_language': 'chinese', 'file_path': 'a.rpy', 'original_text': 'Hola', 'translated_text': '', 'is_translated': False},
    ]
    out = dedupe_translations({'dialogues': rows, 'ui_texts': []})
    # Chinese 层的译文绝不静默删除 chinese 层的未译记录
    assert len(out['dialogues']) == 2


def test_existing_tl_olds_isolates_target_language(tmp_path):
    tl_dir = tmp_path / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'a.rpy').write_text(
        'translate Chinese strings:\n'
        '    old "UpperOnly"\n'
        '    new "仅大写"\n\n'
        'translate chinese strings:\n'
        '    old "LowerOnly"\n'
        '    new ""\n',
        encoding='utf-8',
    )
    olds = existing_tl_olds(tl_dir, target_language='chinese')
    assert olds == {'LowerOnly'}
    assert 'UpperOnly' not in olds


def test_export_preserves_nontarget_layer_byte_for_byte_and_uses_exact_unit(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'proj.db'))
    try:
        db.connect()
        db.set_meta('tl_target_language', 'chinese')
        # 库内写入两条同原文但不同单元的译文（精确单元查找不互相覆盖），以及一条非目标层 Chinese 译文
        db.insert_dialogues([
            dict(
                file_path='game/script.rpy', line_number=10, label='scene1', character='e',
                original_text='Yes.', translated_text='是的（场景一）。', is_translated=True,
                tl_language='chinese', tl_identifier='scene1_11111111', tl_seq=0, tl_file='script.rpy',
            ),
            dict(
                file_path='game/script.rpy', line_number=20, label='scene2', character='e',
                original_text='Yes.', translated_text='没错（场景二）。', is_translated=True,
                tl_language='chinese', tl_identifier='scene2_22222222', tl_seq=0, tl_file='script.rpy',
            ),
            dict(
                file_path='game/script.rpy', line_number=30, label='other', character='e',
                original_text='OnlyUpper.', translated_text='大写层泄露测试', is_translated=True,
                tl_language='Chinese', tl_identifier='other_33333333', tl_seq=0, tl_file='script.rpy',
            ),
        ])
        db.insert_ui_texts([
            dict(
                file_path='game/screens.rpy', line_number=1, label='',
                original_text='Start', translated_text='开始游戏', is_translated=True,
                tl_language='chinese', tl_identifier='strings', tl_seq=0, tl_file='screens.rpy',
            ),
        ])

        tl_dir = tmp_path / 'export' / 'game' / 'tl' / 'chinese'
        tl_dir.mkdir(parents=True)
        upper_block = (
            'translate Chinese scene1_11111111:\n\n'
            '    # e "Yes."\n'
            '    e "保留原样不被改写"\n\n'
            'translate Chinese strings:\n\n'
            '    old "Start"\n'
            '    new "旧版开始"\n'
        )
        lower_block = (
            '\ntranslate chinese scene1_11111111:\n\n'
            '    # e "Yes."\n'
            '    e "Yes."\n\n'
            'translate chinese scene2_22222222:\n\n'
            '    # e "Yes."\n'
            '    e "Yes."\n\n'
            'translate chinese other_33333333:\n\n'
            '    # e "OnlyUpper."\n'
            '    e "OnlyUpper."\n\n'
            'translate chinese strings:\n\n'
            '    old "Start"\n'
            '    new ""\n'
        )
        f = tl_dir / 'script.rpy'
        f.write_text(upper_block + lower_block, encoding='utf-8')

        exporter = GameExporter(None, db, Mock())
        tdict = exporter.build_translation_dict()
        # Chinese 非目标层译文绝不进入活动层全局原文字典
        assert 'OnlyUpper.' not in tdict

        exporter._fill_dialogue(tl_dir, tdict)
        exporter._fill_strings(tl_dir, tdict)
        out_text = f.read_text(encoding='utf-8')

        # 1) 非目标层 Chinese 字节级原样保留
        assert out_text.startswith(upper_block)
        # 2) 精确单元查找：同原文两条对白各自写入不同译文
        assert '    e "是的（场景一）。"' in out_text
        assert '    e "没错（场景二）。"' in out_text
        # 3) Chinese 译文未泄漏到 chinese
        assert '    e "OnlyUpper."' in out_text
        assert '大写层泄露测试' not in out_text
        # 4) chinese strings 正常填充，Chinese strings 保持原样
        assert '    new "旧版开始"' in out_text
        assert '    new "开始游戏"' in out_text
    finally:
        db.close()


def test_sweep_ttag_dedupe_and_project_update_preserve_non_target_layer(tmp_path):
    """P0-4 & P1-1：_sweep_ttag、dedupe_string_tables、merge_translations 与迁移 API 严格隔离非目标层。"""
    from unittest.mock import Mock
    from db import ProjectDatabase
    from services.game_export import GameExporter, dedupe_string_tables
    from services.project_update import merge_translations

    game_root = tmp_path / 'export' / 'game'
    tl_dir = game_root / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    upper_strings = (
        'translate Chinese strings:\n\n'
        '    old "Hello [player]"\n'
        '    new "旧版你好 [player]"\n\n'
        '    old "Dup"\n'
        '    new "大写重复1"\n\n'
        '    old "Dup"\n'
        '    new "大写重复2"\n\n'
    )
    lower_strings = (
        'translate chinese strings:\n\n'
        '    old "Hello [player]"\n'
        '    new ""\n\n'
        '    old "Dup"\n'
        '    new "小写重复1"\n\n'
        '    old "Dup"\n'
        '    new ""\n'
    )
    f = tl_dir / 's.rpy'
    f.write_text(upper_strings + lower_strings, encoding='utf-8')

    # 1) _sweep_ttag 只改写 chinese 层的 old，绝不触碰 Chinese 层
    ex = object.__new__(GameExporter)
    ex.db = None
    ex._sweep_ttag(tmp_path / 'export', lambda _m: None)
    after_sweep = f.read_text(encoding='utf-8')
    assert after_sweep.startswith(upper_strings)
    assert '    old "Hello [player!t]"' in after_sweep[len(upper_strings):]

    # 2) dedupe_string_tables 只清理 chinese 层，Chinese 层字节级不变
    cleaned = dedupe_string_tables(tmp_path / 'export', lambda _m: None, target_language='chinese')
    assert cleaned == 1
    after_dedupe = f.read_text(encoding='utf-8')
    assert after_dedupe.startswith(upper_strings)

    # 3) project_update.merge_translations 绝不让 Chinese 译文跨层流入 chinese，且精确单元优先防重排互换
    old_dlgs = [
        {'id': 1, 'character': 'e', 'original_text': 'Yes.', 'translated_text': '大写层译文', 'is_translated': 1,
         'tl_language': 'Chinese', 'tl_identifier': 'scene1_11111111', 'tl_seq': 0},
        {'id': 2, 'character': 'e', 'original_text': 'Yes.', 'translated_text': '场景一译文', 'is_translated': 1,
         'tl_language': 'chinese', 'tl_identifier': 'scene1_11111111', 'tl_seq': 0},
        {'id': 3, 'character': 'e', 'original_text': 'Yes.', 'translated_text': '场景二译文', 'is_translated': 1,
         'tl_language': 'chinese', 'tl_identifier': 'scene2_22222222', 'tl_seq': 0},
    ]
    # 新包中 scene2 排在 scene1 之前，且另有一条仅 Chinese 有译文的句子
    new_tl = {
        'dialogues': [
            {'character': 'e', 'original_text': 'Yes.', 'translated_text': '', 'is_translated': False,
             'tl_language': 'chinese', 'tl_identifier': 'scene2_22222222', 'tl_seq': 0},
            {'character': 'e', 'original_text': 'Yes.', 'translated_text': '', 'is_translated': False,
             'tl_language': 'chinese', 'tl_identifier': 'scene1_11111111', 'tl_seq': 0},
            {'character': 'e', 'original_text': 'OnlyUpper', 'translated_text': '', 'is_translated': False,
             'tl_language': 'chinese', 'tl_identifier': 'scene3_33333333', 'tl_seq': 0},
        ],
        'ui_texts': [],
    }
    old_dlgs.append({
        'id': 4, 'character': 'e', 'original_text': 'OnlyUpper', 'translated_text': '严禁泄露', 'is_translated': 1,
        'tl_language': 'Chinese', 'tl_identifier': 'scene3_33333333', 'tl_seq': 0,
    })
    merged = merge_translations(old_dlgs, [], new_tl)
    assert merged['dialogues'][0]['translated_text'] == '场景二译文'
    assert merged['dialogues'][1]['translated_text'] == '场景一译文'
    assert merged['dialogues'][2]['translated_text'] == ''

    # 4) link_tl_units_to_rows + preview/apply_layer_migration 安全迁移测试
    db = ProjectDatabase(str(tmp_path / 'mig.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            {'file_path': 's.rpy', 'line_number': 1, 'label': 's1', 'character': 'e',
             'original_text': 'Line 1', 'translated_text': '', 'is_translated': False,
             'tl_language': 'chinese', 'tl_identifier': 's1_aaa', 'tl_seq': 0, 'tl_file': 's.rpy'},
            {'file_path': 's.rpy', 'line_number': 2, 'label': 's2', 'character': 'e',
             'original_text': 'Line 2', 'translated_text': '已有新译文', 'is_translated': True,
             'tl_language': 'chinese', 'tl_identifier': 's2_bbb', 'tl_seq': 0, 'tl_file': 's.rpy'},
        ])
        db.save_tl_units([
            {'unit_key': 'chinese:s.rpy:s1_aaa:0', 'tl_file': 's.rpy', 'tl_language': 'chinese',
             'tl_identifier': 's1_aaa', 'tl_block_type': 'dialogue', 'tl_seq': 0, 'source_file': 's.rpy',
             'speaker': 'e', 'original_text': 'Line 1', 'translated_text': '', 'is_translated': False,
             'row_kind': 'dialogue', 'is_active_layer': True},
            {'unit_key': 'Chinese:s.rpy:s1_aaa:0', 'tl_file': 's.rpy', 'tl_language': 'Chinese',
             'tl_identifier': 's1_aaa', 'tl_block_type': 'dialogue', 'tl_seq': 0, 'source_file': 's.rpy',
             'speaker': 'e', 'original_text': 'Line 1', 'translated_text': '官中旧译1', 'is_translated': True,
             'row_kind': 'dialogue', 'is_active_layer': False},
            {'unit_key': 'Chinese:s.rpy:s2_bbb:0', 'tl_file': 's.rpy', 'tl_language': 'Chinese',
             'tl_identifier': 's2_bbb', 'tl_block_type': 'dialogue', 'tl_seq': 0, 'source_file': 's.rpy',
             'speaker': 'e', 'original_text': 'Line 2', 'translated_text': '官中旧译2', 'is_translated': True,
             'row_kind': 'dialogue', 'is_active_layer': False},
        ])
        linked = db.link_tl_units_to_rows()
        assert linked == 1
        row_id_val = db._conn.execute("SELECT row_id FROM tl_units WHERE unit_key='chinese:s.rpy:s1_aaa:0'").fetchone()[0]
        assert row_id_val == 1

        pv = db.preview_layer_migration('Chinese')
        assert pv['migratable_translated'] == 1
        assert pv['skipped_already_translated'] == 1
        applied = db.apply_layer_migration('Chinese', pv['digest'])
        assert applied['migrated'] == 1
        d1 = db.get_dialogue(1)
        d2 = db.get_dialogue(2)
        assert d1['translated_text'] == '官中旧译1'
        assert d2['translated_text'] == '已有新译文'  # 不覆盖活动层已有译文
    finally:
        db.close()


def test_l01_physical_keys_duplicate_blocks_same_text_diff_speakers_and_collision_abort(tmp_path):
    """L01：同文件 Chinese/chinese、重复块、同块多句、同原文不同说话人、UI 重复、碰撞中止与多候选不取首条。"""
    import pytest
    from services.tl_layer_isolation import determine_target_language

    game = tmp_path / 'game_l01'
    tl_dir = game / 'game' / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'ch1.rpy').write_text(
        '# game/ch1.rpy:10\n'
        'translate Chinese dup_blk_11111111:\n'
        '    # a "Yes."\n'
        '    a "大写层是。"\n\n'
        '# game/ch1.rpy:11\n'
        'translate chinese dup_blk_11111111:\n'
        '    # a "Yes."\n'
        '    # b "Yes."\n'
        '    a "Yes."\n'
        '    b "Yes."\n\n'
        '# 同文件同层同 identifier 重复块（block_occ=1），旧版会撞键覆盖！\n'
        '# game/ch1.rpy:20\n'
        'translate chinese dup_blk_11111111:\n'
        '    # a "Yes."\n'
        '    a "第二块是的。"\n\n'
        'translate chinese strings:\n'
        '    # game/screens.rpy:5\n'
        '    old "Back"\n'
        '    new "返回1"\n\n'
        'translate chinese strings:\n'
        '    # game/screens.rpy:50\n'
        '    old "Back"\n'
        '    new "返回2"\n',
        encoding='utf-8',
    )

    parsed = parse_translation_files(tl_dir, str(game), target_language='chinese')
    assert parsed['collisions'] == []
    # 3 条 chinese 对话（块0的a、块0的b、块1的a）+ 1 条 Chinese 对话 + 2 条 chinese strings = 6 个唯一物理单元
    assert len(parsed['tl_units']) == 6
    keys = [u['unit_key'] for u in parsed['tl_units']]
    assert len(set(keys)) == 6
    assert all(k.startswith('v2|') for k in keys)
    fps = [u['source_fingerprint'] for u in parsed['tl_units']]
    assert len(set(fps)) == 6

    # 重复块的 block_occ 严格递增（0 与 1）
    chinese_dlgs = [u for u in parsed['tl_units'] if u['tl_language'] == 'chinese' and u['tl_block_type'] == 'dialogue']
    assert sorted((u['tl_block_occ'], u['tl_seq'], u['speaker']) for u in chinese_dlgs) == [
        (0, 0, 'a'), (0, 1, 'b'), (1, 0, 'a'),
    ]

    # save_tl_units 遇到重复物理键立即抛错中止，绝不 INSERT OR REPLACE 静默覆盖
    db = ProjectDatabase(str(tmp_path / 'l01.db'))
    try:
        db.save_tl_units(parsed['tl_units'])
        assert db._conn.execute("SELECT COUNT(*) FROM tl_units").fetchone()[0] == 6

        dup_units = list(parsed['tl_units']) + [dict(parsed['tl_units'][0])]
        with pytest.raises(ValueError, match='重复物理单元键碰撞'):
            db.save_tl_units(dup_units)
        # 中止后原表 6 条完整保留
        assert db._conn.execute("SELECT COUNT(*) FROM tl_units").fetchone()[0] == 6

        # link_tl_units_to_rows_detailed：面对多候选重复行拒绝取首条
        db.insert_dialogues([
            dict(file_path='game/ch1.rpy', line_number=11, label='dup_blk', character='a',
                 original_text='Yes.', translated_text='译文1', is_translated=True,
                 tl_language='chinese', tl_identifier='dup_blk_11111111', tl_seq=0, tl_file='ch1.rpy', tl_block_occ=0),
            dict(file_path='game/ch1.rpy', line_number=11, label='dup_blk', character='a',
                 original_text='Yes.', translated_text='译文2', is_translated=True,
                 tl_language='chinese', tl_identifier='dup_blk_11111111', tl_seq=0, tl_file='ch1.rpy', tl_block_occ=0),
        ])
        link_rep = db.link_tl_units_to_rows_detailed()
        assert len(link_rep['ambiguous_units']) >= 1
        # 发生歧义的单元 row_id 保持 0，不静默绑到首条
        u0_key = next(u['unit_key'] for u in chinese_dlgs if u['tl_block_occ'] == 0 and u['tl_seq'] == 0)
        assert db._conn.execute("SELECT row_id FROM tl_units WHERE unit_key=?", (u0_key,)).fetchone()[0] == 0
    finally:
        db.close()

    # dedupe_translations 区分不同说话人，不误删同文件同原文另一说话人的未译台词
    deduped = dedupe_translations({
        'dialogues': [
            {'tl_language': 'chinese', 'file_path': 'a.rpy', 'character': 'a', 'original_text': 'Yes.', 'translated_text': '好的'},
            {'tl_language': 'chinese', 'file_path': 'a.rpy', 'character': 'b', 'original_text': 'Yes.', 'translated_text': ''},
        ],
        'ui_texts': [],
    })
    assert len(deduped['dialogues']) == 2

    # 多层且配置目标缺失时返回候选清单，绝不静默取第一层
    sel = determine_target_language({'Chinese': {}, 'jp': {}}, configured_target='chinese')
    assert sel['ambiguous'] is True
    assert sel['target_language'] == ''
    assert sel['candidates'] == ['Chinese', 'jp']


def test_l02_legacy_no_key_mapping_migration_expiry_and_no_auto_copy(tmp_path):
    """L02：旧库无标识映射不猜层、源层独有保留、重扫不搬译文、预览后修改目标拒绝提交。"""
    import pytest
    from services.name_readiness import ensure_name_data
    from services.tl_layer_isolation import analyze_legacy_row_mapping

    proj = tmp_path / 'proj_l02'
    tl_dir = proj / 'game' / 'game' / 'tl' / 'chinese'
    tl_dir.mkdir(parents=True)
    (tl_dir / 'story.rpy').write_text(
        '# game/story.rpy:10\n'
        'translate Chinese s1_aaaaaaaa:\n'
        '    # e "Shared line."\n'
        '    e "大写层共享译文。"\n\n'
        '# game/story.rpy:10\n'
        'translate chinese s1_aaaaaaaa:\n'
        '    # e "Shared line."\n'
        '    e "Shared line."\n\n'
        '# game/story.rpy:20\n'
        'translate Chinese s2_bbbbbbbb:\n'
        '    # e "Only in Chinese."\n'
        '    e "仅大写层独有译文。"\n\n'
        '# game/story.rpy:30\n'
        'translate chinese s3_cccccccc:\n'
        '    # e "Unique lower line."\n'
        '    e "Unique lower line."\n',
        encoding='utf-8',
    )
    parsed = parse_translation_files(tl_dir, str(proj / 'game'), target_language='chinese')

    db = ProjectDatabase(str(proj / 'project.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.save_tl_units(parsed['tl_units'])
        # 插入无 tl_language/tl_identifier 的旧库行：
        # 1) 跨层同原文（Chinese & chinese 均有）→ 必须进 pending_review 保留双候选，绝不猜层
        # 2) 单层唯一旧行 → 可自动唯一映射候选
        # 3) 显式 chinese 活动层未译行（用于迁移测试）
        # 4) 显式 chinese 活动层已译行（迁移跳过）
        # 5) 无锚点 UI 旧行 → pending_review (ui_missing_anchor)
        db.insert_dialogues([
            dict(file_path=str(proj / 'game' / 'game' / 'story.rpy'), line_number=10, label='s1', character='e',
                 original_text='Shared line.', translated_text='', is_translated=False),
            dict(file_path=str(proj / 'game' / 'game' / 'story.rpy'), line_number=30, label='s3', character='e',
                 original_text='Unique lower line.', translated_text='', is_translated=False),
            dict(file_path=str(proj / 'game' / 'game' / 'story.rpy'), line_number=10, label='s1', character='e',
                 original_text='Shared line.', translated_text='', is_translated=False,
                 tl_language='chinese', tl_identifier='s1_aaaaaaaa', tl_seq=0, tl_file='story.rpy', tl_block_occ=0),
        ])
        db.insert_ui_texts([
            dict(file_path='', line_number=0, label='', original_text='Mystery UI', translated_text='', is_translated=False),
        ])

        report = analyze_legacy_row_mapping(db, parsed['tl_units'], target_language='chinese')
        # 跨层无键行 #1 进入 pending_review，且记录两个候选层
        p_dlg = next(x for x in report['pending_review'] if x['kind'] == 'dialogue' and x['row_id'] == 1)
        assert p_dlg['reason'] == 'cross_layer_ambiguous'
        assert set(p_dlg['candidate_languages']) == {'Chinese', 'chinese'}
        assert len(p_dlg['candidate_unit_keys']) == 2
        # 无锚点 UI 行 #1 进入 ui_missing_anchor
        p_ui = next(x for x in report['pending_review'] if x['kind'] == 'ui' and x['row_id'] == 1)
        assert p_ui['reason'] == 'ui_missing_anchor'
        # 单层唯一旧行 #2 进入 auto_backfill
        assert any(x['kind'] == 'dialogue' and x['row_id'] == 2 and x['tl_language'] == 'chinese' for x in report['auto_backfill'])

        # 普通重扫绝不搬运译文、绝不删行
        res = ensure_name_data(db, 'rescan', game_work_dir=proj / 'game', force_verify=True)
        assert res['state'] in ('ready', 'partial')
        assert db.get_dialogue(3)['translated_text'] == ''
        assert db._conn.execute("SELECT COUNT(*) FROM dialogues").fetchone()[0] == 3

        # 迁移预览：空层行 #1 不被当成目标层，仅精确匹配活动层 #3；源独有 s2_bbbbbbbb 计入 unique_in_source_only
        pv = db.preview_layer_migration('Chinese', 'chinese')
        assert pv['migratable_translated'] == 1
        assert pv['unique_in_source_only'] == 1
        assert pv['samples'][0]['target_id'] == 3

        # 预览后目标行被修改 → 提交必须以摘要过期拒绝，绝不覆盖新修改
        db.update_dialogue(3, '人工刚写的新译文')
        with pytest.raises(ValueError, match='重新预览'):
            db.apply_layer_migration('Chinese', pv['digest'], 'chinese')
        assert db.get_dialogue(3)['translated_text'] == '人工刚写的新译文'
    finally:
        db.close()


def test_l02_reversible_layer_archive_restore_conservation_and_id_conflict_guard(tmp_path):
    """Batch D 归档/恢复：保留原 ID/模板/绑定/忽略/引用、守恒校验、阻塞引用拦截、恢复 ID 冲突拒绝。"""
    import hashlib
    import json
    import pytest
    from services.tl_layer_isolation import (
        DIALOGUE_FULL_COLS,
        UI_FULL_COLS,
        apply_layer_archive,
        apply_layer_restore,
        preview_layer_archive,
        preview_layer_restore,
    )

    db = ProjectDatabase(str(tmp_path / 'archive_restore.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_characters([dict(variable='jk', display_name='Jack', cn_name='杰克')])
        db.insert_dialogues([
            # #1 活动层 chinese
            dict(file_path='game/s.rpy', line_number=1, label='l1', character='jk',
                 original_text='Hello Jack.', translated_text='你好杰克。', is_translated=True,
                 tl_language='chinese', tl_identifier='l1_11111111', tl_seq=0, tl_file='s.rpy'),
            # #2 已确认非活动层 Chinese（含模板、人工审查与忽略标记）
            dict(file_path='game/s.rpy', line_number=2, label='l2', character='jk',
                 original_text='Bye Jack.', translated_text='再见杰克。', is_translated=True,
                 tl_language='Chinese', tl_identifier='l2_22222222', tl_seq=0, tl_file='s.rpy'),
            # #3 未定位旧行（tl_language=''，整理时必须保留在主表！）
            dict(file_path='game/s.rpy', line_number=3, label='l3', character='jk',
                 original_text='Legacy line.', translated_text='旧行译文。', is_translated=True),
        ])
        db.insert_ui_texts([
            dict(file_path='game/screens.rpy', line_number=10, label='',
                 original_text='Save', translated_text='保存', is_translated=True,
                 tl_language='Chinese', tl_identifier='strings', tl_seq=0, tl_file='screens.rpy'),
        ])
        # 给 #2 写入模板、人工已审、忽略标记、update_review 与行级语言覆盖
        db._conn.execute(
            "UPDATE dialogues SET original_template='Bye @@RTN1@@.', translated_template='再见@@RTN1@@。', "
            "name_reviewed=1, ignored_binding='fp-keep' WHERE id=2"
        )
        db._conn.execute(
            "INSERT INTO update_review (target_kind, target_id, new_original, old_original, old_translation, ratio, status) "
            "VALUES ('dialogue', 2, 'Bye Jack.', 'Bye Jack!', '再见杰克！', 0.92, 'pending')"
        )
        db.set_source_language_profile('row', 'dialogue-2', mode='locked', detected_lang='en', override_lang='en')
        # 注入一条引用 #2 的 failed_batches 阻塞归档
        db._conn.execute(
            "INSERT INTO failed_batches (content_type, items_json, error, created_at) VALUES ('dialogue', ?, 'err', '')",
            (json.dumps([{'id': 2, 'original_text': 'Bye Jack.'}]),),
        )
        db._conn.commit()

        def _full_state_digest() -> str:
            d_rows = [
                [r[c] for c in DIALOGUE_FULL_COLS]
                for r in db._conn.execute("SELECT * FROM dialogues ORDER BY id").fetchall()
            ]
            u_rows = [
                [r[c] for c in UI_FULL_COLS]
                for r in db._conn.execute("SELECT * FROM ui_texts ORDER BY id").fetchall()
            ]
            ur = [tuple(r) for r in db._conn.execute("SELECT * FROM update_review ORDER BY id").fetchall()]
            lp = [
                tuple(r) for r in db._conn.execute(
                    "SELECT scope_type, scope_key, mode, detected_lang, override_lang FROM source_language_profiles ORDER BY scope_type, scope_key"
                ).fetchall()
            ]
            return hashlib.sha256(json.dumps([d_rows, u_rows, ur, lp], ensure_ascii=False).encode()).hexdigest()

        before_digest = _full_state_digest()

        # 1) 存在不可迁移引用 failed_batches → 预览拒绝、提交拒绝、原库零变动
        pv_blocked = preview_layer_archive(db)
        assert pv_blocked['can_apply'] is False
        assert len(pv_blocked['blocking_refs']) == 1
        with pytest.raises(ValueError, match='failed_batches'):
            apply_layer_archive(db, pv_blocked['digest'])

        # 清理 failed_batches 后再预览与归档
        db._conn.execute("DELETE FROM failed_batches")
        db._conn.commit()
        pv = preview_layer_archive(db)
        assert pv['can_apply'] is True
        assert pv['archive_count'] == 2  # dialogue #2 + ui #1
        assert pv['archive_translated'] == 2
        assert pv['unlocated_rows'] == 1  # dialogue #3 保留在主表

        applied = apply_layer_archive(db, pv['digest'])
        assert applied['archived_count'] == 2
        assert applied['remaining_rows'] == 2  # dialogue #1 + dialogue #3
        assert [r[0] for r in db._conn.execute("SELECT id FROM dialogues ORDER BY id").fetchall()] == [1, 3]
        assert db._conn.execute("SELECT COUNT(*) FROM ui_texts").fetchone()[0] == 0
        assert db._conn.execute("SELECT COUNT(*) FROM update_review").fetchone()[0] == 0

        # 2) 若后续新数据占用了原 ID #2，恢复必须拒绝，严禁覆盖新数据
        db._conn.execute(
            "INSERT INTO dialogues (id, file_path, original_text, translated_text, is_translated, tl_language) "
            "VALUES (2, 'game/new.rpy', 'New row', '新数据', 1, 'chinese')"
        )
        db._conn.commit()
        rpv_conflict = preview_layer_restore(db, applied['batch_id'])
        assert rpv_conflict['can_apply'] is False
        assert any(c['id'] == 2 for c in rpv_conflict['id_conflicts'])
        with pytest.raises(ValueError, match='占用'):
            apply_layer_restore(db, applied['batch_id'], rpv_conflict['digest'])
        # 新数据完好无损
        assert db.get_dialogue(2)['original_text'] == 'New row'

        # 3) 移除冲突新行后正常恢复 → 逐行逐字段与归档前摘要 100% 一致
        db._conn.execute("DELETE FROM dialogues WHERE id=2")
        db._conn.commit()
        rpv = preview_layer_restore(db, applied['batch_id'])
        assert rpv['can_apply'] is True
        restored = apply_layer_restore(db, applied['batch_id'], rpv['digest'])
        assert restored['restored_count'] == 2
        assert _full_state_digest() == before_digest
    finally:
        db.close()


def test_l03_export_roundtrip_duplicate_blocks_moved_files_line_drift_and_ui_strings(tmp_path):
    """L03：改行号、移动文件、重复块、同原文不同说话人、同名不同目录 UI、空层隔离 → 导出重读完整往返。"""
    from tl_parser import make_physical_unit_key

    db = ProjectDatabase(str(tmp_path / 'l03.db'))
    try:
        db.connect()
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            # 1) 同文件重复块（block_occ=0 与 block_occ=1），同原文不同译法
            dict(
                file_path='game/dup.rpy', line_number=10, label='dup_scene', character='e',
                original_text='Hello.', translated_text='第一块你好。', is_translated=True,
                tl_language='chinese', tl_identifier='dup_scene_12345678', tl_seq=0,
                tl_file='dup.rpy', tl_block_occ=0, tl_block_type='dialogue',
                tl_unit_key=make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'dup_scene_12345678', 0, 0),
            ),
            dict(
                file_path='game/dup.rpy', line_number=50, label='dup_scene', character='e',
                original_text='Hello.', translated_text='第二块你好。', is_translated=True,
                tl_language='chinese', tl_identifier='dup_scene_12345678', tl_seq=0,
                tl_file='dup.rpy', tl_block_occ=1, tl_block_type='dialogue',
                tl_unit_key=make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'dup_scene_12345678', 1, 0),
            ),
            # 2) 同原文不同说话人（alice vs bob），且 carol 未译绝不能被 dict['OK.'] 误填
            dict(
                file_path='game/dup.rpy', line_number=60, label='spk_a', character='alice',
                original_text='OK.', translated_text='好吧（爱丽丝）。', is_translated=True,
                tl_language='chinese', tl_identifier='spk_a_11111111', tl_seq=0,
                tl_file='dup.rpy', tl_block_occ=0, tl_block_type='dialogue',
            ),
            dict(
                file_path='game/dup.rpy', line_number=70, label='spk_b', character='bob',
                original_text='OK.', translated_text='行（鲍勃）。', is_translated=True,
                tl_language='chinese', tl_identifier='spk_b_22222222', tl_seq=0,
                tl_file='dup.rpy', tl_block_occ=0, tl_block_type='dialogue',
            ),
            # 3) 文件移动 & 行号漂移：库中在 old_dir/ch.rpy:5，导出模板在 new_dir/ch.rpy:999
            dict(
                file_path='game/old_dir/ch.rpy', line_number=5, label='moved', character='e',
                original_text='Moved line.', translated_text='已移动译文。', is_translated=True,
                tl_language='chinese', tl_identifier='moved_99999999', tl_seq=0,
                tl_file='old_dir/ch.rpy', tl_block_occ=0, tl_block_type='dialogue',
            ),
            # 4) 非目标层 Chinese 译文（严禁流入 chinese）
            dict(
                file_path='game/dup.rpy', line_number=80, label='upper_only', character='e',
                original_text='Upper secret.', translated_text='大写层禁止泄漏。', is_translated=True,
                tl_language='Chinese', tl_identifier='upper_only_aaaaaaaa', tl_seq=0,
                tl_file='dup.rpy', tl_block_occ=0, tl_block_type='dialogue',
            ),
            # 5) 多层项目中的空层旧行（严禁猜成 chinese 写入）
            dict(
                file_path='game/dup.rpy', line_number=90, label='unloc', character='e',
                original_text='Unlocated legacy.', translated_text='未定位空层译文。', is_translated=True,
                tl_language='', tl_identifier='', tl_seq=0, tl_file='',
            ),
        ])
        # 6) 同名文件不同目录（sub_a/menu.rpy vs sub_b/menu.rpy）的同 UI 原文不同译法 + 同文件双 strings 块
        db.insert_ui_texts([
            dict(
                file_path='game/sub_a/menu.rpy', line_number=10, label='',
                original_text='Back', translated_text='返回A', is_translated=True,
                tl_language='chinese', tl_identifier='strings', tl_seq=0,
                tl_file='sub_a/menu.rpy', tl_block_occ=0, tl_block_type='strings',
            ),
            dict(
                file_path='game/sub_b/menu.rpy', line_number=10, label='',
                original_text='Back', translated_text='返回B', is_translated=True,
                tl_language='chinese', tl_identifier='strings', tl_seq=0,
                tl_file='sub_b/menu.rpy', tl_block_occ=0, tl_block_type='strings',
            ),
            dict(
                file_path='game/sub_a/menu.rpy', line_number=20, label='',
                original_text='Retry', translated_text='重试一', is_translated=True,
                tl_language='chinese', tl_identifier='strings', tl_seq=1,
                tl_file='sub_a/menu.rpy', tl_block_occ=0, tl_block_type='strings',
            ),
            dict(
                file_path='game/sub_a/menu.rpy', line_number=40, label='',
                original_text='Retry', translated_text='重试二', is_translated=True,
                tl_language='chinese', tl_identifier='strings', tl_seq=2,
                tl_file='sub_a/menu.rpy', tl_block_occ=1, tl_block_type='strings',
            ),
        ])

        export_root = tmp_path / 'export'
        tl_dir = export_root / 'game' / 'tl' / 'chinese'
        (tl_dir / 'new_dir').mkdir(parents=True)
        (tl_dir / 'sub_a').mkdir(parents=True)
        (tl_dir / 'sub_b').mkdir(parents=True)

        upper_chunk = (
            '# game/dup.rpy:1\n'
            'translate Chinese dup_scene_12345678:\n\n'
            '    # e "Hello."\n'
            '    e "大写层独有保留。"\n\n'
            'translate Chinese strings:\n\n'
            '    old "Back"\n'
            '    new "大写层返回"\n\n'
        )
        (tl_dir / 'dup.rpy').write_text(
            upper_chunk
            + '# game/dup.rpy:10\n'
            + 'translate chinese dup_scene_12345678:\n\n'
            + '    # e "Hello."\n'
            + '    e "Hello."\n\n'
            + '# game/dup.rpy:50\n'
            + 'translate chinese dup_scene_12345678:\n\n'
            + '    # e "Hello."\n'
            + '    e "Hello."\n\n'
            + '# game/dup.rpy:60\n'
            + 'translate chinese spk_a_11111111:\n\n'
            + '    # alice "OK."\n'
            + '    alice "OK."\n\n'
            + '# game/dup.rpy:70\n'
            + 'translate chinese spk_b_22222222:\n\n'
            + '    # bob "OK."\n'
            + '    bob "OK."\n\n'
            + '# game/dup.rpy:75\n'
            + 'translate chinese spk_c_33333333:\n\n'
            + '    # carol "OK."\n'
            + '    carol "OK."\n\n'
            + '# game/dup.rpy:80\n'
            + 'translate chinese upper_only_aaaaaaaa:\n\n'
            + '    # e "Upper secret."\n'
            + '    e "Upper secret."\n\n'
            + '# game/dup.rpy:90\n'
            + 'translate chinese unloc_bbbbbbbb:\n\n'
            + '    # e "Unlocated legacy."\n'
            + '    e "Unlocated legacy."\n',
            encoding='utf-8',
        )
        (tl_dir / 'new_dir' / 'ch.rpy').write_text(
            '# game/new_dir/ch.rpy:999\n'
            'translate chinese moved_99999999:\n\n'
            '    # e "Moved line."\n'
            '    e "Moved line."\n',
            encoding='utf-8',
        )
        (tl_dir / 'sub_a' / 'menu.rpy').write_text(
            'translate chinese strings:\n\n'
            '    old "Back"\n'
            '    new ""\n\n'
            '    old "Retry"\n'
            '    new ""\n\n'
            'translate chinese strings:\n\n'
            '    old "Retry"\n'
            '    new ""\n',
            encoding='utf-8',
        )
        (tl_dir / 'sub_b' / 'menu.rpy').write_text(
            'translate chinese strings:\n\n'
            '    old "Back"\n'
            '    new ""\n',
            encoding='utf-8',
        )

        exporter = GameExporter(None, db, Mock())
        tdict = exporter.build_translation_dict()
        assert exporter._unlocated_layer_rows == 1
        assert 'Upper secret.' not in tdict
        assert 'Unlocated legacy.' not in tdict

        exporter._fill_dialogue(tl_dir, tdict)
        exporter._fill_strings(tl_dir, tdict)

        # 1) 非目标层 Chinese 字节级原样保留
        assert (tl_dir / 'dup.rpy').read_text(encoding='utf-8').startswith(upper_chunk)

        # 2) 重读导出产物验证每一个物理单元均精确落位
        re_parsed = parse_translation_files(tl_dir, str(export_root))
        by_key = {u['unit_key']: u for u in re_parsed['tl_units']}

        assert by_key[make_physical_unit_key('Chinese', 'dup.rpy', 'dialogue', 'dup_scene_12345678', 0, 0)]['translated_text'] == '大写层独有保留。'
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'dup_scene_12345678', 0, 0)]['translated_text'] == '第一块你好。'
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'dup_scene_12345678', 1, 0)]['translated_text'] == '第二块你好。'
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'spk_a_11111111', 0, 0)]['translated_text'] == '好吧（爱丽丝）。'
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'spk_b_22222222', 0, 0)]['translated_text'] == '行（鲍勃）。'
        # carol 未译，不被 alice/bob 的 OK. 译文覆盖
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'spk_c_33333333', 0, 0)]['translated_text'] == ''
        # 非目标层与未定位空层均未写入
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'upper_only_aaaaaaaa', 0, 0)]['translated_text'] == ''
        assert by_key[make_physical_unit_key('chinese', 'dup.rpy', 'dialogue', 'unloc_bbbbbbbb', 0, 0)]['translated_text'] == ''
        # 文件移动 + 行号漂移正确定位
        assert by_key[make_physical_unit_key('chinese', 'new_dir/ch.rpy', 'dialogue', 'moved_99999999', 0, 0)]['translated_text'] == '已移动译文。'
        # 同名不同目录 UI 与同文件双 strings 块分别精确落位
        assert by_key[make_physical_unit_key('chinese', 'sub_a/menu.rpy', 'strings', 'strings', 0, 0)]['translated_text'] == '返回A'
        assert by_key[make_physical_unit_key('chinese', 'sub_b/menu.rpy', 'strings', 'strings', 0, 0)]['translated_text'] == '返回B'
        assert by_key[make_physical_unit_key('chinese', 'sub_a/menu.rpy', 'strings', 'strings', 0, 1)]['translated_text'] == '重试一'
        assert by_key[make_physical_unit_key('chinese', 'sub_a/menu.rpy', 'strings', 'strings', 1, 2)]['translated_text'] == '重试二'
    finally:
        db.close()


def test_h1_utf8_bom_preserves_first_nontarget_block_in_export_and_healer(tmp_path):
    """回归 H1：带 UTF-8 BOM 的双层模板，首个非目标层块在导出、清扫、去重与自愈中全部字节级保护。"""
    from services.export_healer import ExportHealer
    from services.game_export import dedupe_string_tables

    db = ProjectDatabase(str(tmp_path / 'bom.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            dict(file_path='game/a.rpy', line_number=1, label='s1', character='e',
                 original_text='Hello.', translated_text='小写你好。', is_translated=True,
                 tl_language='chinese', tl_identifier='s1_11111111', tl_seq=0, tl_file='a.rpy'),
        ])
        db.insert_ui_texts([
            dict(file_path='game/a.rpy', line_number=2, label='',
                 original_text='Hi [p]', translated_text='嗨 [p]', is_translated=True,
                 tl_language='chinese', tl_identifier='strings', tl_seq=0, tl_file='a.rpy'),
        ])

        export_root = tmp_path / 'exp_bom'
        tl_dir = export_root / 'game' / 'tl' / 'chinese'
        tl_dir.mkdir(parents=True)
        upper_dlg = (
            'translate Chinese s1_11111111:\n\n'
            '    # e "Hello."\n'
            '    e "大写层保留。"\n\n'
            'translate Chinese strings:\n\n'
            '    old "Hi [p]"\n'
            '    new "大写层嗨 [p]"\n\n'
        )
        lower_part = (
            'translate chinese s1_11111111:\n\n'
            '    # e "Hello."\n'
            '    e "Hello."\n\n'
            'translate chinese strings:\n\n'
            '    old "Hi [p]"\n'
            '    new ""\n'
        )
        f = tl_dir / 'a.rpy'
        # 显式以 utf-8-sig 写出 BOM
        f.write_text(upper_dlg + lower_part, encoding='utf-8-sig')
        raw_upper_bytes = ('\ufeff' + upper_dlg).encode('utf-8')

        ex = GameExporter(None, db, Mock())
        tdict = ex.build_translation_dict()
        ex._sweep_ttag(export_root, lambda _m: None)
        ex._fill_dialogue(tl_dir, tdict)
        ex._fill_strings(tl_dir, tdict)
        dedupe_string_tables(export_root, lambda _m: None, target_language='chinese')

        after_raw_text = f.read_text(encoding='utf-8')
        assert after_raw_text.startswith('\ufeff' + upper_dlg)
        after_text = f.read_text(encoding='utf-8-sig')
        assert '    e "小写你好。"' in after_text
        assert '    old "Hi [p!t]"' in after_text[len(upper_dlg):]
        assert '    new "嗨 [p!t]"' in after_text[len(upper_dlg):]

        # ExportHealer 在 BOM 首行的 Chinese 块上也必须识别出 blk_lang == 'Chinese' 并拒绝写回
        lines = f.read_text(encoding='utf-8').split('\n')
        assert ExportHealer._block_language_at(lines, 3) == 'Chinese'
        assert ExportHealer._write_entry_text(f, 4, 'dialogue', '禁止改写', target_language='chinese') is False
    finally:
        db.close()


def test_h2_export_text_mismatch_no_wrong_write_and_narration_speaker_isolation(tmp_path):
    """回归 H2：物理槽位原文变更不强写旧译；旁白与具名说话人不经全局字典互相覆盖。"""
    db = ProjectDatabase(str(tmp_path / 'h2.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_dialogues([
            dict(file_path='game/s.rpy', line_number=1, label='b1', character='e',
                 original_text='Old line.', translated_text='旧句译文。', is_translated=True,
                 tl_language='chinese', tl_identifier='b1_11111111', tl_seq=0, tl_file='s.rpy'),
            dict(file_path='game/s.rpy', line_number=2, label='b2', character='alice',
                 original_text='Sure.', translated_text='当然（爱丽丝）。', is_translated=True,
                 tl_language='chinese', tl_identifier='b2_22222222', tl_seq=0, tl_file='s.rpy'),
            dict(file_path='game/s.rpy', line_number=3, label='b3', character='',
                 original_text='Silence.', translated_text='一片寂静。', is_translated=True,
                 tl_language='chinese', tl_identifier='b3_33333333', tl_seq=0, tl_file='s.rpy'),
        ])
        tl_dir = tmp_path / 'exp' / 'game' / 'tl' / 'chinese'
        tl_dir.mkdir(parents=True)
        f = tl_dir / 's.rpy'
        f.write_text(
            # 1) 同槽位 b1_11111111 原文已改为 Brand new line. → 绝不能把 "旧句译文。" 错写进去
            'translate chinese b1_11111111:\n\n'
            '    # e "Brand new line."\n'
            '    e "Brand new line."\n\n'
            # 2) 旁白 "Sure."（未译）→ 绝不能被 alice 的 "当然（爱丽丝）。" 覆盖
            'translate chinese b4_44444444:\n\n'
            '    # "Sure."\n'
            '    "Sure."\n\n'
            # 3) bob "Silence."（未译）→ 绝不能被旁白的 "一片寂静。" 覆盖
            'translate chinese b5_55555555:\n\n'
            '    # bob "Silence."\n'
            '    bob "Silence."\n',
            encoding='utf-8',
        )
        ex = GameExporter(None, db, Mock())
        tdict = ex.build_translation_dict()
        ex._fill_dialogue(tl_dir, tdict)
        out = f.read_text(encoding='utf-8')
        assert '    e "Brand new line."' in out
        assert '旧句译文' not in out
        assert '    "Sure."' in out
        assert '当然（爱丽丝）' not in out
        assert '    bob "Silence."' in out
        assert '一片寂静' not in out
    finally:
        db.close()


def test_h3_h4_update_fuzzy_blocks_empty_layer_and_embedded_ui_preserves_tl_cols(tmp_path):
    """回归 H3 & H4：多层更新模糊匹配不纳空层旧行；insert_ui_texts_new_only 保留 tl_* 且不被非目标层阻断。"""
    from services.project_update import merge_translations
    from tl_parser import make_physical_unit_key

    # H3：旧库含 Chinese + chinese + tl_language='' 的相似/相同原文译文 → 模糊匹配不得把空层旧行迁入 chinese
    old_dlgs = [
        {'id': 1, 'character': 'e', 'original_text': 'Alpha', 'translated_text': '大写A', 'is_translated': 1, 'tl_language': 'Chinese'},
        {'id': 2, 'character': 'e', 'original_text': 'Beta', 'translated_text': '小写B', 'is_translated': 1, 'tl_language': 'chinese'},
        {'id': 3, 'character': 'e', 'original_text': 'Gamma line.', 'translated_text': '未定位空层译文', 'is_translated': 1, 'tl_language': ''},
    ]
    new_tl = {
        'dialogues': [
            {'character': 'e', 'original_text': 'Gamma line.', 'translated_text': '', 'is_translated': False,
             'tl_language': 'chinese', 'tl_identifier': 'g_11111111', 'tl_seq': 0, 'tl_file': 'g.rpy'},
        ],
        'ui_texts': [],
    }
    merged = merge_translations(old_dlgs, [], new_tl)
    assert merged['dialogues'][0]['translated_text'] == ''

    # H4：多层库中 insert_ui_texts_new_only 保留全部 tl_* 列，且 Chinese 层同名原文不阻断 chinese 入库，并能正常导出
    db = ProjectDatabase(str(tmp_path / 'h4.db'))
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_ui_texts([
            dict(file_path='game/s.rpy', line_number=1, label='',
                 original_text='Inventory', translated_text='大写背包', is_translated=True,
                 tl_language='Chinese', tl_identifier='strings', tl_seq=0, tl_file='s.rpy'),
        ])
        uk = make_physical_unit_key('chinese', 'zz_embedded.rpy', 'strings', 'strings', 0, 0)
        added = db.insert_ui_texts_new_only([
            dict(file_path='game/ui.rpy', line_number=10, label='',
                 original_text='Inventory', translated_text='物品栏', is_translated=True,
                 context_hint='内嵌', tl_language='chinese', tl_identifier='strings',
                 tl_seq=0, tl_file='zz_embedded.rpy', tl_block_occ=0, tl_block_type='strings',
                 tl_unit_key=uk),
        ])
        assert added == 1
        row = db.get_all_ui_texts()[-1]
        assert row['tl_language'] == 'chinese'
        assert row['tl_file'] == 'zz_embedded.rpy'
        assert row['tl_unit_key'] == uk

        ex = GameExporter(None, db, Mock())
        tdict = ex.build_translation_dict()
        assert tdict.get('Inventory') == '物品栏'
        assert ex._unlocated_layer_rows == 0
    finally:
        db.close()


def test_m2_m4_keyed_plus_unkeyed_conflict_empty_target_archive_guard_and_restore_ref_conflict(tmp_path):
    """回归 M2/M4/L2：物理键转义、已键+无键同单元冲突、空目标层阻断全量归档、损坏 failed_batches 阻断、恢复引用冲突。"""
    import pytest
    from services.tl_layer_isolation import (
        analyze_legacy_row_mapping,
        apply_layer_archive,
        apply_layer_restore,
        preview_layer_archive,
        preview_layer_restore,
    )
    from tl_parser import make_physical_unit_key

    # 1) 含 | 与 % 的路径单射无碰撞
    k1 = make_physical_unit_key('chinese', 'a|b.rpy', 'dialogue', 'c', 0, 0)
    k2 = make_physical_unit_key('chinese', 'a', 'b.rpy|dialogue', 'c', 0, 0)
    assert k1 != k2
    k3 = make_physical_unit_key('chinese', 'a%7Cb.rpy', 'dialogue', 'c', 0, 0)
    assert k1 != k3

    db = ProjectDatabase(str(tmp_path / 'm2_m4.db'))
    try:
        # 2) M2：已键行 #1 与无键旧行 #2 同时指向唯一模板单元 u → #2 不得再进入 auto_backfill
        u_key = make_physical_unit_key('chinese', 'story.rpy', 'dialogue', 'u1_11111111', 0, 0)
        units = [{
            'unit_key': u_key, 'tl_file': 'story.rpy', 'tl_language': 'chinese',
            'tl_identifier': 'u1_11111111', 'tl_block_type': 'dialogue', 'tl_block_occ': 0,
            'tl_seq': 0, 'source_file': 'game/story.rpy', 'source_line': 10,
            'label': 'u1', 'speaker': 'e', 'original_text': 'Only once.',
            'translated_text': '', 'is_translated': False, 'row_kind': 'dialogue',
        }]
        db.insert_dialogues([
            dict(file_path='game/story.rpy', line_number=10, label='u1', character='e',
                 original_text='Only once.', translated_text='', is_translated=False,
                 tl_language='chinese', tl_identifier='u1_11111111', tl_seq=0,
                 tl_file='story.rpy', tl_block_occ=0, tl_block_type='dialogue', tl_unit_key=u_key),
            dict(file_path='game/story.rpy', line_number=10, label='u1', character='e',
                 original_text='Only once.', translated_text='', is_translated=False),
        ])
        rep = analyze_legacy_row_mapping(db, units, target_language='chinese')
        assert rep['exact_matched'] == 1
        assert rep['auto_backfill_candidates'] == 0
        p2 = next(x for x in rep['pending_review'] if x['row_id'] == 2)
        assert p2['reason'] == 'duplicate_with_keyed_row'

        # 3) M4：目标层不存在（仅存在 Chinese/jp，而配置 target='chinese' 无任何记录）→ 阻断全量归档
        db2 = ProjectDatabase(str(tmp_path / 'm4_empty_tgt.db'))
        try:
            db2.insert_dialogues([
                dict(file_path='game/a.rpy', line_number=1, label='l1', character='e',
                     original_text='A', translated_text='甲', is_translated=True, tl_language='Chinese'),
            ])
            pv_empty = preview_layer_archive(db2, target_language='chinese')
            assert pv_empty['can_apply'] is False
            assert any('不存在任何属于目标层' in c for c in pv_empty['conflicts'])
            with pytest.raises(ValueError, match='不存在任何属于目标层'):
                apply_layer_archive(db2, pv_empty['digest'], target_language='chinese')

            # 补入活动层行后，注入损坏的 failed_batches JSON → 同样阻断归档
            db2.insert_dialogues([
                dict(file_path='game/a.rpy', line_number=2, label='l2', character='e',
                     original_text='B', translated_text='乙', is_translated=True, tl_language='chinese'),
            ])
            db2._conn.execute(
                "INSERT INTO failed_batches (content_type, items_json, error, created_at) VALUES ('dialogue', '{bad json', 'e', '')"
            )
            db2._conn.commit()
            pv_bad_fb = preview_layer_archive(db2, target_language='chinese')
            assert pv_bad_fb['can_apply'] is False
            assert any('损坏' in c for c in pv_bad_fb['conflicts'])

            # 清理损坏批次并归档 row #1（带行级语言覆盖）后，在恢复前占用该行级语言覆盖键 → 恢复必须报 ref_conflicts 并拒绝
            db2._conn.execute("DELETE FROM failed_batches")
            db2.set_source_language_profile('row', 'dialogue-1', mode='locked', detected_lang='es', override_lang='es')
            db2._conn.commit()
            pv_ok = preview_layer_archive(db2, target_language='chinese')
            assert pv_ok['can_apply'] is True
            arch = apply_layer_archive(db2, pv_ok['digest'], target_language='chinese')

            db2.set_source_language_profile('row', 'dialogue-1', mode='locked', detected_lang='fr', override_lang='fr')
            rpv_bad = preview_layer_restore(db2, arch['batch_id'])
            assert rpv_bad['can_apply'] is False
            assert len(rpv_bad['ref_conflicts']) == 1
            with pytest.raises(ValueError, match='冲突'):
                apply_layer_restore(db2, arch['batch_id'], rpv_bad['digest'])
        finally:
            db2.close()
    finally:
        db.close()


def test_alias_headers_without_dialogue_comments_keep_unique_ids(tmp_path):
    """有的发行包去掉了原文注释。这些块不入库，但 Ren'Py 仍会检查 ID 冲突。"""
    from tl_parser import translation_alias_edits

    folder = tmp_path / 'game/tl/chinese'
    folder.mkdir(parents=True)
    path = folder / 'existing.rpy'
    path.write_bytes(('\ufefftranslate schinese duplicate:\r\n    "已有"\r\n'
                      'translate schinese other:\r\n    "补充"\r\n'
                      'translate schinese python:\r\n    pass\r\n'
                      'translate None python:\r\n    pass\r\n').encode())
    (folder / 'other.rpy').write_text('translate chinese duplicate:\n    "目标"\n', encoding='utf8')
    edits = dict(translation_alias_edits(folder, 'chinese', 'schinese', mixed=True))
    assert edits == {path: path.read_bytes().replace(b'schinese other', b'chinese other')
                    .replace(b'schinese python', b'chinese python')}
