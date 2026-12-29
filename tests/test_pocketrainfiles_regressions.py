"""PocketRainFiles 第 2.4 节与第 5.1 节全部确认缺陷及端到端回归测试（去标识化最小样例）。"""
import asyncio
from unittest.mock import Mock

import pytest

from database import ProjectDatabase
from prompt_match import match_entries
from renpy_parser import RenpyParser
from services.name_matching.language import LanguageConfig
from services.name_review import build_templates, classify, group
from services.name_template import NameTemplates


def _es_names():
    return NameTemplates(
        [
            dict(id=1, variable='jk', display_name='Jack', cn_name='杰克'),
            dict(id=2, variable='os', display_name='Oso', cn_name='奥索'),
            dict(id=3, variable='lu', display_name='Lula', cn_name='露拉'),
            dict(id=4, variable='hm', display_name='Hombre', cn_name='男人'),
            dict(id=5, variable='ch', display_name='Chicos', cn_name='孩子们'),
            dict(id=6, variable='ni', display_name='Niño', cn_name='男孩'),
            dict(id=7, variable='pe', display_name='Pedro', cn_name='佩德罗'),
            dict(id=8, variable='li', display_name='Lina', cn_name='莉娜'),
            dict(id=9, variable='to', display_name='Toki', cn_name='托基'),
            dict(id=10, variable='ct', display_name='Capitán Terror', cn_name='恐怖队长'),
            dict(id=11, variable='jo', display_name='José', cn_name='何塞'),
            dict(id=12, variable='an', display_name='Ansiedad', cn_name='焦虑'),
            dict(id=13, variable='my', display_name='May', cn_name='梅'),
            dict(id=14, variable='mo', display_name='Monti', cn_name='蒙蒂'),
            dict(id=15, variable='er', display_name='Erik', cn_name='埃里克',
                 is_dynamic=True, dynamic_source_var='Erik_name'),
            dict(id=16, variable='erg', display_name='Erik', cn_name='埃里克',
                 is_dynamic=True, dynamic_source_var='Erik_name'),
        ],
        language_config=LanguageConfig(mode='auto', project_language='es'),
    )


def test_lowercase_spelling_precedes_context_and_respects_explicit_policy():
    names = _es_names()
    result = names.analyze('Necesitamos chicos para el equipo de Jack.', lang='es')
    assert [s['text'] for s in result['excluded_spans']] == ['chicos']
    assert result['source_template'].endswith('@@RTN1@@.')
    for sentence in ('necesitamos chicos para el equipo', '«chicos»', 'Busco pedro.'):
        analysis = names.analyze(sentence, lang='es')
        assert analysis['excluded_spans'] and not analysis['unresolved_spans']
        assert not analysis['auto_links']
    for sentence in ('Chicos…', 'CHICOS'):
        assert names.analyze(sentence, lang='es')['unresolved_spans']
    assert names.analyze('Busco Pedro.', lang='es')['source_template'] == 'Busco @@RTN7@@.'
    for mode in ('proper', 'review'):
        manual = NameTemplates([dict(id=1, display_name='Chicos')], policies={1: mode})
        assert manual.analyze('Necesitamos chicos.', lang='es')['unresolved_spans']


def test_pending_samples_skip_excluded_lowercase(tmp_path):
    from services.name_policy import build_role_report
    db = ProjectDatabase(str(tmp_path / 'samples.db'))
    try:
        db.set_source_language_profile('project', '', mode='locked', override_lang='es')
        db.insert_characters([dict(variable='ch', display_name='Chicos')])
        db.insert_dialogues([dict(original_text=t) for t in
                             ('Necesitamos chicos para el equipo.', 'Los chicos corren.', 'Chicos…')])
        suggestion = build_role_report(db)['speaker_suggestions'][0]
        assert suggestion['pending_rows'] == 1
        assert [s['original'] for s in suggestion['samples']] == ['Chicos…']
    finally:
        db.close()


def test_pocketrainfiles_section_2_4_all_confirmed_defects():
    names = _es_names()

    # 1) #23679 "Hombre, pero si es Jack." -> Hombre 作为感叹语排除，Jack 在西语下直接精确绑定！
    an1 = names.analyze('Hombre, pero si es Jack.')
    assert an1['source_template'] == 'Hombre, pero si es @@RTN1@@.'
    assert any(e['text'] == 'Hombre' and e['reason_code'] == 'ordinary_word_context' for e in an1['excluded_spans'])
    assert not an1['unresolved_spans']

    # 2) #7404 "Chicos…" -> 群体称呼禁止自动绑定为角色标记，归入角色级建议 speaker_label_candidate
    an2 = names.analyze('Chicos…')
    assert an2['source_template'] == ''
    assert an2['unresolved_spans'][0]['reason_code'] == 'speaker_label_candidate'

    # 3) #48 "El niño estaba allí." -> 小写 niño 在冠词后本地排除
    an3 = names.analyze('El niño estaba allí.')
    assert an3['source_template'] == ''
    assert not an3['unresolved_spans']
    assert an3['excluded_spans'][0]['reason_code'] == 'ordinary_word_context'

    # 4) #17290 / #18665 "cariñoso" 禁止在 ñ 后命中 oso
    assert names.analyze('Es muy cariñoso contigo.')['occurrences'] == []

    # 5) #36354 / #38204 "libélula" 禁止在 é 后命中 lula
    assert names.analyze('Una libélula azul voló.')['occurrences'] == []

    # 6) #523 "Erik y Monti" -> 保留 Monti 自动关联，Erik 独立归入 shared_dynamic_name_ref
    an6 = names.analyze('Erik y Monti hablaron.')
    assert an6['source_template'] == 'Erik y @@RTN14@@ hablaron.'
    assert an6['unresolved_spans'][0]['text'] == 'Erik'
    assert an6['unresolved_spans'][0]['reason_code'] == 'shared_dynamic_name_ref'

    # 7) UI #473 字面量 \n 后紧跟 Pedro / Lina / Toki -> analyze 与 _replace 边界完全一致，无冲突！
    ui_text = 'Créditos:\\nPedro\\nLina\\nToki'
    an7 = names.analyze(ui_text, kind='ui')
    assert an7['source_template'] == 'Créditos:\\n@@RTN7@@\\n@@RTN8@@\\n@@RTN9@@'
    row7 = {
        'kind': 'ui', 'id': 473, 'file': 'screens.rpy', 'line': 10, 'label': '',
        'speaker': '', 'original': ui_text, 'raw': '', 'is_translated': 0,
        'src': '', 'dst': '', 'reviewed': 0,
    }
    cls7 = classify(names, [row7], {}, False)[0]
    assert group(cls7) == 'ready'
    assert not cls7.get('invalid_binding')
    src7, _ = build_templates(cls7, cls7['links'], names)
    assert src7 == an7['source_template']

    # 8) #22470 Capitán Terror 完整称谓姓名直接匹配
    assert names.source('Llegó Capitán Terror.') == 'Llegó @@RTN10@@.'

    # 9) José 与分解态 Jose + U+0301 等价匹配且保留原串；无重音 Jose 不自动视为同一人
    assert names.source('Hola Jose\u0301.') == 'Hola @@RTN11@@.'
    assert names.source('Hola Jose.') == ''

    # 10) 西语中的 "¿Has visto a May?" 与局部英文 "May I go?" 区分处理
    assert names.source('¿Has visto a May?') == '¿Has visto a @@RTN13@@?'
    an_en = names.analyze('May I go?')
    assert an_en['source_template'] == ''
    assert an_en['lang'] == 'en'
    assert an_en['excluded_spans'][0]['reason_code'] == 'ordinary_word_context'

    # 11) "ansiedad" 小写普通名词本地排除，"ANSIEDAD" 全大写保持待判断（不一律屏蔽）
    an_lower = names.analyze('Tengo mucha ansiedad hoy.')
    assert not an_lower['unresolved_spans']
    assert an_lower['excluded_spans'][0]['reason_code'] == 'ordinary_word_context'
    an_upper = names.analyze('ANSIEDAD me habla.')
    assert len(an_upper['unresolved_spans']) == 1


def test_section_5_1_all_9_synthetic_probes_and_prompt_match_sync():
    probes = [
        ('Ana', 'Anaïs', ''),
        ('José', 'Jose\u0301', '@@RTN1@@'),
        ('Иван', 'Иванов', ''),
        ('علي', 'علياء', ''),
        ('राम', 'आराम', ''),
        ('张三', '张三丰', ''),
        ('太郎', '太郎さん', '@@RTN1@@さん'),
        ('민수', '민수에게', '@@RTN1@@에게'),
        ('สม', 'สมชาย', ''),
    ]
    for name, text, expected in probes:
        t = NameTemplates([dict(id=1, display_name=name)])
        assert t.source(text) == expected, f'{name} in {text!r}'

    # 第 5.1 节特别指出：日语 太郎さん 与韩语 민수에게 必须同步命中 prompt_match.match_entries
    assert [h['en'] for h in match_entries(['太郎さん'], [{'key': 1, 'en': '太郎'}])] == ['太郎']
    assert [h['en'] for h in match_entries(['민수에게'], [{'key': 1, 'en': '민수'}])] == ['민수']
    # 同时词内误匹配在 prompt_match 中也必须被拦截
    assert match_entries(['Anaïs'], [{'key': 1, 'en': 'Ana'}]) == []
    assert match_entries(['Иванов'], [{'key': 1, 'en': 'Иван'}]) == []
    assert match_entries(['张三丰'], [{'key': 1, 'en': '张三'}]) == []
    assert match_entries(['สมชาย'], [{'key': 1, 'en': 'สม'}]) == []


def test_renpy_parser_non_ascii_tagged_text_not_placeholder():
    """第 3 节：{i}Привет{/i} 等非拉丁带标签台词不再被误判为占位符，纯标签/数字仍拦截。"""
    for valid in ('{i}Привет{/i}', '{b}مرحبا{/b}', '{b}こんにちは{/b}', '{i}안녕{/i}', '{b}राम{/b}'):
        assert RenpyParser._is_placeholder_text(valid) is False, valid
    for placeholder in ('{nw}', '{b}123{/b}', '{color=#fff}...{/color}', '[player_name]'):
        assert RenpyParser._is_placeholder_text(placeholder) is True, placeholder


def test_reverse_bind_cjk_single_char_and_keep_original_multilingual():
    """第 6.2 节第 5 点：中文单字“安”不自动绑入“安全”；保留原名俄文/阿文不截断长词。"""
    t = NameTemplates([
        dict(id=1, display_name='Ann', cn_name='安'),
        dict(id=2, display_name='Иван', keep_original=True),
        dict(id=3, display_name='علي', keep_original=True),
    ])
    assert t.bind('@@RTN1@@', '这很安全') == ''
    assert t.bind('@@RTN1@@', '安来了') == ''
    assert t.bind('@@RTN1@@', '你好，安！') == '你好，@@RTN1@@！'
    assert t.bind('@@RTN2@@', 'Иванов здесь') == ''
    assert t.bind('@@RTN2@@', 'Привет, Иван!') == 'Привет, @@RTN2@@!'
    assert t.bind('@@RTN3@@', 'علياء هنا') == ''
    assert t.bind('@@RTN3@@', 'مرحبا علي!') == 'مرحبا @@RTN3@@!'


def test_language_api_preview_and_apply_roundtrip(tmp_path):
    from server.api import names as names_api

    db = ProjectDatabase(str(tmp_path / 'lang_api.db'))
    try:
        db.connect()
        db.insert_characters([
            dict(variable='jk', display_name='Jack', cn_name='杰克'),
            dict(variable='hm', display_name='Hombre', cn_name='男人'),
        ])
        db.insert_dialogues([
            dict(file_path='game/Dia 1.rpy', label='d1', original_text='Hombre, pero si es Jack.'),
            dict(file_path='game/Dia 1.rpy', label='d1', original_text='¡Hola! ¿Cómo estás Jack?'),
        ])

        class _State:
            def __init__(self, d):
                from server.jobs.registry import JobRegistry
                self.jobs = JobRegistry(None, None)
                self.current_project = 'demo'
                self.db = d
                self.logger = Mock()

            async def db_call(self, fn, *a, **kw):
                return fn(*a, **kw)

            async def run_sync(self, fn, *a, **kw):
                return fn(*a, **kw)

        st = _State(db)
        det = asyncio.run(names_api.detect_language_api(names_api.LanguageDetectIn(save=True), st))
        assert det['project']['language'] == 'es'
        assert det['changed']
        writes = db._conn.total_changes
        repeated = asyncio.run(names_api.detect_language_api(names_api.LanguageDetectIn(save=True), st))
        assert not repeated['changed']
        assert db._conn.total_changes == writes

        # 自动检测保存为 es 后，Jack 模板立即生效且 Hombre 排除
        row1 = db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0]
        assert row1 == 'Hombre, pero si es @@RTN1@@.'

        # 切换到 und 预览与确认
        req = names_api.LanguageUpdateIn(scope_type='project', mode='und', language='und')
        pv = asyncio.run(names_api.preview_language_change(req, st))
        assert pv['affected_rows'] == 2
        req.digest = pv['digest']
        res = asyncio.run(names_api.apply_language_change(req, st))
        assert res['ok'] is True
        # 切回 und 后 Jack 不再无条件自动遮罩
        row1_und = db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0]
        assert '@@RTN1@@' not in row1_und

        # Round-2 P1-2：先锁定为 en，再切回 auto 必须恢复使用 detected_lang='es'（不能卡死在旧 locked='en'）
        req_en = names_api.LanguageUpdateIn(scope_type='project', mode='locked', language='en')
        pv_en = asyncio.run(names_api.preview_language_change(req_en, st))
        req_en.digest = pv_en['digest']
        asyncio.run(names_api.apply_language_change(req_en, st))
        assert db.build_language_config().project_language == 'en'

        req_auto = names_api.LanguageUpdateIn(scope_type='project', mode='auto', language='en')
        pv_auto = asyncio.run(names_api.preview_language_change(req_auto, st))
        assert pv_auto['affected_rows'] >= 1
        req_auto.digest = pv_auto['digest']
        asyncio.run(names_api.apply_language_change(req_auto, st))
        cfg_back = db.build_language_config()
        assert cfg_back.mode == 'auto' and cfg_back.project_language == 'es'
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0] == 'Hombre, pero si es @@RTN1@@.'

        # 空 digest 必须拒绝（409 LANGUAGE_CONFLICT）
        from server.errors import ApiError
        bad_req = names_api.LanguageUpdateIn(scope_type='project', mode='locked', language='es', digest='')
        with pytest.raises(ApiError):
            asyncio.run(names_api.apply_language_change(bad_req, st))
    finally:
        db.close()


def test_p0_regressions_bind_nfc_row_override_prompt_and_glossary(tmp_path):
    """集中回归审计发现的 P0-1/P0-3/P0-5/P0-6 与 P1-4/P1-5 关键路径。"""
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import Mock
    from db import ProjectDatabase
    from prompt_match import match_entries
    from services.name_matching.language import LanguageConfig
    from services.name_review import _reverse_candidates_outside_protected, classify
    from services.name_template import NameTemplates
    from translation_service import TranslationService

    # 1) P0-1 & P0-6：2 字中文译名在自然中文句中可正常反向绑定，NFC 分解外文原名也可绑定
    t = NameTemplates([
        dict(id=1, display_name='Jack', cn_name='杰克'),
        dict(id=2, display_name='José', cn_name='何塞'),
        dict(id=3, display_name='René', cn_name='René', keep_original=True),
        dict(id=4, display_name='Ann', cn_name='安'),
    ], language_config=LanguageConfig(mode='locked', project_language='es'))
    assert t.bind('@@RTN1@@', '杰克笑了。') == '@@RTN1@@笑了。'
    assert t.bind('@@RTN1@@', '我认识杰克。') == '我认识@@RTN1@@。'
    assert t.bind('@@RTN1@@', '再见杰克！') == '再见@@RTN1@@！'
    assert t.bind('@@RTN2@@', '你好何塞。') == '你好@@RTN2@@。'
    assert t.bind('@@RTN3@@', '你好 Rene\u0301！') == '你好 @@RTN3@@！'
    assert t.bind('@@RTN4@@', '这很安全。') == ''

    # 2) P0-6：_reverse_candidates_outside_protected 不在组合记号处误切 राम/रामा 或 Jose/Jose\u0301
    t_comb = NameTemplates([
        dict(id=1, display_name='Ram', cn_name='राम'),
        dict(id=2, display_name='Joe', cn_name='Jose'),
    ])
    rev = {'राम': ['1'], 'Jose': ['2']}
    assert _reverse_candidates_outside_protected('यह रामा है', rev, t_comb) == set()
    assert _reverse_candidates_outside_protected('Hola Jose\u0301', rev, t_comb) == set()
    assert _reverse_candidates_outside_protected('Hola Jose!', rev, t_comb) == {'2'}

    # 3) P1-5：prompt_match 在 und 下不启用英文复数模糊，土耳其语 I/i 隔离，越南语 Hà Nội 隔离
    assert match_entries(['Hola chicos!'], [{'en': 'chico'}], lang='und') == []
    assert match_entries(['Merhaba irem!'], [{'en': 'Irem'}], lang='tr') == []
    assert match_entries(['Tôi sống ở Hà Nội.'], [{'en': 'Hà'}], lang='vi') == []
    assert match_entries(['Xin chào Hà!'], [{'en': 'Hà'}], lang='vi') == [{'en': 'Hà'}]

    # 4) P0-3 & P0-5 & P1-4：Tier-1 row_override 在触发器/prepare/save_translation_if_unchanged 一致，
    #    且术语表 source_lang 隔离 + verify_review_rows_unchanged 多层上下文一致
    db = ProjectDatabase(str(tmp_path / 'p0_e2e.db'))
    try:
        db.insert_characters([
            dict(variable='j', display_name='Jack', cn_name='杰克'),
        ])
        db.set_source_language_profile('project', '', mode='locked', detected_lang='en', override_lang='en')
        db.set_source_language_profile('row', 'dialogue-1', mode='locked', detected_lang='es', override_lang='es')
        db.insert_dialogues([
            dict(file_path='d.rpy', line_number=1, label='l1', character='j',
                 original_text='Vi a Jack ayer.', translated_text='', is_translated=False, tl_language='chinese'),
            dict(file_path='d.rpy', line_number=2, label='l1', character='j',
                 original_text='Otro texto.', translated_text='', is_translated=False, tl_language='Chinese'),
            dict(file_path='d.rpy', line_number=3, label='l1', character='j',
                 original_text='Tercero.', translated_text='', is_translated=False, tl_language='chinese'),
        ])
        # DB 触发器已按 row_override='es' 生成 @@RTN1@@
        src_db = db._conn.execute('SELECT original_template FROM dialogues WHERE id=1').fetchone()[0]
        assert src_db == 'Vi a @@RTN1@@ ayer.'
        # prepare() 与 save_translation_if_unchanged() 逐字一致，不报“人名匹配已变化”
        tm = db.name_templates()
        masked, _ = tm.prepare([{'id': 1, 'original_text': 'Vi a Jack ayer.', 'file_path': 'd.rpy', 'label': 'l1'}], '')
        assert masked[0]['name_template'] == 'Vi a @@RTN1@@ ayer.'
        saved = db.save_translation_if_unchanged('dialogue', 1, '', '我昨天见到了杰克。',
                                                 source=masked[0]['name_template'],
                                                 target='我昨天见到了@@RTN1@@。')
        assert saved == '我昨天见到了杰克。'

        # P0-5：多层同文件下 verify_review_rows_unchanged 与 classify() 上下文一致
        assert not db._review_rows(True)  # 多层未指定活动层时禁止猜测
        db.set_meta('tl_target_language', 'chinese')
        rows = db._review_rows(True)
        items = classify(db.name_templates(), rows, {}, False)
        r1 = next(x for x in items if x['key'] == 'dialogue-1')
        # 还原未译测试 verify_review_rows_unchanged 不误跳过
        db.insert_dialogues([
            dict(file_path='d.rpy', line_number=4, label='l1', character='j',
                 original_text='Jack?', translated_text='', is_translated=False, tl_language='chinese'),
        ])
        items2 = classify(db.name_templates(), db._review_rows(True), {}, False)
        r4 = next(x for x in items2 if x['key'] == 'dialogue-4')
        safe_map, skipped = db.verify_review_rows_unchanged([(r4, {'status': 'bind'})])
        assert skipped == 0 and r4['ai_key'] in safe_map

        # P1-4：术语表 source_lang 作用域隔离（西语 pan 不污染英语批次）
        db.add_glossary_term('pan', '面包', term_type='other', source='manual', source_lang='es')
        db.add_glossary_term('sword', '长剑', term_type='other', source='manual', source_lang='en')
        svc = TranslationService(Mock(config=SimpleNamespace(context_lines=0)), db, Mock())
        _, gt_en = svc._matched_prompt_texts([
            {'id': 99, 'original_text': 'Take the pan and sword.', 'file_path': 'en.rpy', 'label': 'e1'},
        ])
        assert 'sword → 长剑' in gt_en
        assert 'pan → 面包' not in gt_en

        # Round-2 P1-1：应用无关策略变更（_write_policy_state）不得清空 Tier-1 row_override 的模板
        from services.name_policy import apply_policy_changes, build_role_report, preview_policy_changes
        db.insert_characters([dict(variable='o', display_name='Other', cn_name='其他')])
        db.insert_dialogues([
            dict(file_path='d.rpy', line_number=5, label='l1', character='j',
                 original_text='Vi a Jack ayer.', translated_text='', is_translated=False, tl_language='chinese'),
        ])
        db.set_source_language_profile('row', 'dialogue-5', mode='locked', detected_lang='es', override_lang='es')
        db.refresh_name_sources()
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=5').fetchone()[0] == 'Vi a @@RTN1@@ ayer.'
        pv_pol = preview_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}])
        apply_policy_changes(db, [{'op': 'set_policy', 'character_id': 2, 'mode': 'speaker_only'}], pv_pol['digest'])
        assert db._conn.execute('SELECT original_template FROM dialogues WHERE id=5').fetchone()[0] == 'Vi a @@RTN1@@ ayer.'
    finally:
        db.close()

    # Round-2 P1-4：土耳其语 İrem 在 build_role_report 中正确计入 mention_rows
    db_tr = ProjectDatabase(str(tmp_path / 'tr_stats.db'))
    try:
        db_tr.insert_characters([dict(variable='ir', display_name='İrem', cn_name='伊雷姆')])
        db_tr.set_source_language_profile('project', '', mode='locked', detected_lang='tr', override_lang='tr')
        db_tr.insert_dialogues([dict(original_text='Merhaba İrem!')])
        rep_tr = build_role_report(db_tr)
        irem = next(r for r in rep_tr['roles'] if r['display_name'] == 'İrem')
        assert irem['mention_rows'] == 1
    finally:
        db_tr.close()


def test_concurrent_review_scan_no_deadlock_and_fast_reads(tmp_path):
    """并发压测：review_index / build_role_report / apply_reviews / 快速读接口无 AB-BA 死锁，且 _review_rows 不长期持有 db._lock。"""
    import threading
    from services.name_policy import build_role_report
    from services.game_export import scan_markup_issues, scan_override_conflicts

    db = ProjectDatabase(str(tmp_path / 'conc.db'))
    try:
        db.connect()
        db.insert_characters([
            dict(variable='j', display_name='Jack', cn_name='杰克'),
            dict(variable='e', display_name='Erik', cn_name='埃里克'),
        ])
        db.set_source_language_profile('project', '', mode='locked', detected_lang='es', override_lang='es')
        db.insert_dialogues([
            dict(file_path='d.rpy', line_number=i + 1, label='s1', character='j',
                 original_text=f'Hola Jack {i}.' if i % 5 == 0 else f'Texto normal {i}.',
                 translated_text='', is_translated=False)
            for i in range(400)
        ])

        errors = []
        done_reads = []

        def _worker_review():
            try:
                for _ in range(3):
                    idx = db.review_index(True, True, rescan=True)
                    assert len(idx) == 400
            except Exception as exc:
                errors.append(exc)

        def _worker_report():
            try:
                for _ in range(3):
                    rep = build_role_report(db)
                    assert rep['roles']
            except Exception as exc:
                errors.append(exc)

        def _worker_fast_reads():
            try:
                for _ in range(10):
                    c = db.get_dialogue_count()
                    assert c['total'] == 400
                    assert scan_markup_issues(db)['count'] == 0
                    assert scan_override_conflicts(db)['count'] == 0
                    done_reads.append(1)
            except Exception as exc:
                errors.append(exc)

        def _worker_apply():
            try:
                idx = db.review_index(True, True)
                row = idx['dialogue-1']
                # apply_reviews 在持有 db._lock 与事务时内部调用 review_index，验证不会与并发 _review_build_lock 死锁
                db.apply_reviews(
                    [{'key': row['key'], 'fingerprint': row['fingerprint'], 'ignore': True}],
                    True, True,
                )
            except Exception as exc:
                errors.append(exc)

        threads = [
            threading.Thread(target=_worker_review),
            threading.Thread(target=_worker_report),
            threading.Thread(target=_worker_fast_reads),
            threading.Thread(target=_worker_apply),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=15.0)
            assert not t.is_alive(), '并发人名扫描/写入发生死锁或超时'
        assert not errors, f'并发执行报错: {errors}'
        assert len(done_reads) == 10
    finally:
        db.close()
