"""动态批次预算、请求准备、条件提交与术语/人名匹配流程测试。

覆盖：
- src/services/translation_budget.py
- src/services/translation_request.py
- src/services/translation_commit.py
- src/services/translation_terms.py
"""
from types import SimpleNamespace

import pytest

from database import ProjectDatabase
from logger import TranslationLogger
from services.translation_budget import estimate_fixed_tokens, plan_next_batch
from services.translation_commit import commit_partial
from services.translation_request import prepare_request
from services.translation_terms import matched_prompt_texts
from token_budget import BatchRuntimeTracker, SingleItemOverflowError
from translate_options import TranslateOptions
from translation_service import TranslationService
from translator import AITranslator, TranslationConfig


@pytest.fixture
def project_db(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'budget.db'))
    db.connect()
    db.set_meta('tl_target_language', 'chinese')
    db.set_meta('style_guide', '保持口语自然，避免翻译腔。')
    db.insert_characters([
        dict(variable='a', display_name='Anna', cn_name='安娜', aliases=['Ann']),
        dict(variable='b', display_name='Bob', cn_name='鲍勃'),
        dict(variable='p', display_name='', cn_name='无显示名'),
        dict(variable='ph', display_name='Placeholder', cn_name='占位', is_placeholder=1),
    ])
    db.save_profile('a', {'说话风格': '活泼', '翻译建议': '使用轻松的语气'})
    db.save_profile('b', {'说话风格': '沉稳'})
    db.add_glossary_term('Harbor', '港口', source='manual')
    db.insert_dialogues([
        dict(file_path='game/ch1.rpy', label='start', line_number=i,
             character='a' if i % 2 == 0 else 'b',
             original_text=f'Welcome to Harbor, friend #{i}!')
        for i in range(1, 9)
    ])
    db.insert_ui_texts([
        dict(file_path='game/ui.rpy', label='', line_number=1, original_text='Save Game'),
        dict(file_path='game/ui.rpy', label='', line_number=2, original_text='Harbor Map'),
    ])
    yield db
    db.close()


@pytest.fixture
def service(project_db, tmp_path):
    translator = AITranslator(TranslationConfig(
        api_base='http://127.0.0.1:9/v1',
        api_key='offline-test-key',
        model='mock-model',
        max_context=8192,
        max_tokens=2048,
        config_name='test-cfg',
    ))
    logger = TranslationLogger(root=tmp_path / 'logs')
    svc = TranslationService(
        translator=translator,
        db=project_db,
        logger=logger,
        max_context_tokens=8192,
        max_tokens=2048,
    )
    yield svc
    svc.close()


def test_estimate_fixed_tokens_dialogue_vs_ui_and_options(service):
    all_on = TranslateOptions(style_guide=True, glossary=True, names=True,
                              context=True, context_lines=4)
    all_off = TranslateOptions(style_guide=False, glossary=False, names=False,
                               context=False, context_lines=0)

    dlg_on = estimate_fixed_tokens(service, 'dialogue', all_on)
    dlg_off = estimate_fixed_tokens(service, 'dialogue', all_off)
    ui_on = estimate_fixed_tokens(service, 'ui', all_on)
    ui_off = estimate_fixed_tokens(service, 'ui', all_off)

    assert dlg_on > dlg_off > 0
    assert ui_on > ui_off > 0
    # 关闭术语/人名/上下文时固定开销显著低于全开
    assert dlg_on - dlg_off > 100
    assert ui_on - ui_off > 100


def test_estimate_fixed_tokens_caps_large_glossary_and_context(service):
    # 大术语表 + 超多上下文行时应受窗口比例上限约束
    service.max_context_tokens = 2048
    big_glossary = ' '.join(f'Term{i}' for i in range(500))
    service.db.add_glossary_term(big_glossary, '大术语表')
    opts = TranslateOptions(style_guide=False, glossary=True, names=False,
                            context=True, context_lines=50)
    est = estimate_fixed_tokens(service, 'dialogue', opts)
    base = estimate_fixed_tokens(service, 'dialogue', TranslateOptions(
        style_guide=False, glossary=False, names=False, context=False, context_lines=0))
    # glossary 上限 max(256, int(2048*0.15))=307, context 上限 max(160, int(2048*0.1))=204
    assert 0 < est - base <= 307 + 204


async def test_plan_next_batch_empty_and_normal_dialogue_ui(service, project_db):
    tracker = BatchRuntimeTracker()
    assert await plan_next_batch(service, [], 'dialogue', tracker=tracker) == []

    rows = project_db.get_dialogues_filtered('all', '', '')
    # full profile mode (含重复角色，覆盖 profile seen/cache)
    batch_full = await plan_next_batch(
        service, rows, 'dialogue',
        opts=TranslateOptions(character_profile='full'),
        hard_item_cap=4, tracker=tracker,
    )
    assert 1 <= len(batch_full) <= 4
    assert batch_full[0]['id'] == rows[0]['id']

    # advice_only mode
    batch_advice = await plan_next_batch(
        service, rows, 'dialogue',
        opts=TranslateOptions(character_profile='advice_only'),
        hard_item_cap=3, tracker=tracker,
    )
    assert 1 <= len(batch_advice) <= 3

    # off mode（不计入角色资料开销）
    batch_off = await plan_next_batch(
        service, rows, 'dialogue',
        opts=TranslateOptions(character_profile='off'),
        hard_item_cap=3, tracker=tracker,
    )
    assert 1 <= len(batch_off) <= 3

    # UI 阶段（走 file_path 边界与无角色资料分支）
    ui_rows = project_db.get_ui_texts_filtered('all', '')
    ui_batch = await plan_next_batch(
        service, ui_rows, 'ui',
        opts=TranslateOptions(character_profile='full'),
        tracker=tracker,
    )
    assert len(ui_batch) == len(ui_rows)


async def test_plan_next_batch_single_item_overflow_strips_optional_context(service):
    tracker = BatchRuntimeTracker()
    # 造一个极长但剥离风格指南/术语/上下文后刚好放得下的单条
    # 通过收窄窗口到「带可选预算放不下，剥离可选预算后放得下」区间
    opts = TranslateOptions(style_guide=True, glossary=True, names=True,
                            context=True, context_lines=20)
    service.db.set_meta('style_guide', '风格要求。' * 180)
    service.max_context_tokens = 1800
    service.max_tokens = 512
    items = [dict(id=99, file_path='game/a.rpy', label='start',
                  character='a', original_text='Short line for fallback test.')]
    batch = await plan_next_batch(service, items, 'dialogue', opts=opts, tracker=tracker)
    assert batch == items

    # 同样验证 UI 分支的剥离回退
    ui_items = [dict(id=100, file_path='game/ui.rpy', label='', original_text='Start')]
    ui_batch = await plan_next_batch(service, ui_items, 'ui', opts=opts, tracker=tracker)
    assert ui_batch == ui_items

    # 剥离全部可选预算后仍超限时必须抛出 SingleItemOverflowError
    huge = [dict(id=101, file_path='game/a.rpy', label='start',
                 character='', original_text='word ' * 1200)]
    with pytest.raises(SingleItemOverflowError):
        await plan_next_batch(service, huge, 'dialogue', opts=opts, tracker=tracker)


async def test_prepare_request_without_name_templates_and_zero_context_window(service, project_db):
    class LegacyDb:
        """模拟不带 name_templates 的旧版数据库接口"""
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            if name == 'name_templates':
                raise AttributeError(name)
            return getattr(self._inner, name)

    legacy_db = LegacyDb(project_db)
    svc = SimpleNamespace(
        db=legacy_db,
        max_context_tokens=0,  # 跳过 _fit_context
        max_tokens=1024,
        _format_character_profiles=service._format_character_profiles,
        _get_style_guide=service._get_style_guide,
        _matched_prompt_texts=lambda items, extra, content_type='dialogue': matched_prompt_texts(
            legacy_db, items, extra, content_type=content_type),
        _is_independent_output=service._is_independent_output,
    )
    items = project_db.get_dialogues_filtered('all', '', '')[:2]
    req_items, names_text, glossary_text, char_prof, style, ctx = await prepare_request(
        svc, items, 'dialogue',
        TranslateOptions(style_guide=True, glossary=True, names=True,
                         context=True, context_lines=3, character_profile='full'),
    )
    assert req_items is items
    assert 'Anna' in names_text
    assert 'Harbor' in glossary_text
    assert '活泼' in char_prof
    assert '自然' in style
    assert isinstance(ctx, list)


def test_commit_partial_legacy_db_reserved_and_empty_terms(project_db):
    class LegacyDb:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            if name == 'name_templates':
                raise AttributeError(name)
            return getattr(self._inner, name)

    items = project_db.get_dialogues_filtered('all', '', '')[:3]
    req_items = [
        dict(items[0], name_template=''),
        dict(items[1], name_template=''),
        dict(items[2], name_template=''),
    ]
    t_map = {0: '第一句译文'}
    # 第二条没有译文但 rejected 含保留标记，必须被脱敏清空后才写入 failed_batches
    r_map = {1: 'bad @@RTN0@@ output', 2: 'normal rejected'}
    f_reasons = {1: '保留标记泄漏', 2: '长度异常'}
    opts = TranslateOptions(term_extract=True)

    # filter_terms 返回空列表时不应调用 add_glossary_batch
    saved, n_failed = commit_partial(
        LegacyDb(project_db), lambda ts: [], items, req_items,
        'dialogue', opts, t_map, [{'en_term': 'X', 'cn_term': 'Y'}],
        f_reasons, r_map, stash_missing=True,
    )
    assert saved == {items[0]['id']: '第一句译文'}
    assert n_failed == 2
    assert project_db.get_dialogue(items[0]['id'])['translated_text'] == '第一句译文'

    batches = project_db.list_failed_batches('dialogue')
    assert len(batches) == 1
    by_id = {it['id']: it for it in batches[0]['items']}
    assert by_id[items[1]['id']]['rejected'] == ''
    assert by_id[items[2]['id']]['rejected'] == 'normal rejected'


def test_commit_partial_validation_error_isolates_bad_item(project_db):
    items = project_db.get_ui_texts_filtered('all', '')[:1]
    req_items = [dict(items[0], name_template='Anna', name_tokens={'@@RTN0@@': 'Anna'})]
    t_map = {0: '缺少占位符的译文'}
    f_reasons = {}
    saved, n_failed = commit_partial(
        project_db, lambda ts: ts, items, req_items,
        'ui', TranslateOptions(term_extract=False), t_map, [], f_reasons, {}, stash_missing=True,
    )
    assert saved == {}
    assert n_failed == 1
    assert 0 not in t_map
    assert 0 in f_reasons
    assert project_db.get_ui_text(items[0]['id'])['translated_text'] == ''


def test_matched_prompt_texts_filters_empty_and_legacy_matching(project_db):
    class LegacyDb:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            if name == 'name_templates':
                raise AttributeError(name)
            return getattr(self._inner, name)

    # 含有空白 extra_texts、空 original_text、以及无 display_name 角色
    items = [dict(id=1, original_text='', character='a', file_path='game/a.rpy', label='start'),
             dict(id=2, original_text='Hello Anna, welcome to Harbor.', character='b',
                  file_path='game/a.rpy', label='start')]
    names_text, glossary_text = matched_prompt_texts(
        LegacyDb(project_db), items, extra_texts=['', None, 'Save Game'], content_type='dialogue'
    )
    assert 'Anna' in names_text
    assert 'Bob' in names_text  # 说话人直通
    assert 'Harbor' in glossary_text
    assert 'Save Game' in glossary_text


def test_matched_prompt_texts_ui_conflict_extra_text_and_empty_original(tmp_path):
    db = ProjectDatabase(str(tmp_path / 'conflict.db'))
    db.connect()
    try:
        db.set_meta('tl_target_language', 'chinese')
        db.insert_characters([
            dict(variable='m', display_name='Menu', cn_name='梅努'),
            dict(variable='o', display_name='Other', cn_name='奥瑟'),
        ])
        db.insert_ui_texts([
            dict(file_path='game/ui.rpy', label='', line_number=1, original_text='Menu'),
            dict(file_path='game/ui.rpy', label='', line_number=2, original_text=''),
        ])
        db.add_glossary_term('Menu', '菜单', source='ai')
        # 构造带 ui_speaker_conflict_ids 返回冲突的模板视图检查纯冲突 UI 过滤逻辑
        orig_tpl = db.name_templates

        class ConflictTpl:
            def __init__(self, real):
                self._real = real
                self.speaker_only_ids = set()
                self.anonymous_ids = set()
                self.language_config = real.language_config

            def ui_speaker_conflict_ids(self, text):
                if text.strip().casefold() == 'menu':
                    return ({'1'}, {'99'})
                return (set(), set())

            def analyze(self, *args, **kwargs):
                return self._real.analyze(*args, **kwargs)

            def resolve_id(self, cid):
                return self._real.resolve_id(cid)

        db.name_templates = lambda: ConflictTpl(orig_tpl())
        items = [dict(id=1, original_text='Menu', file_path='game/ui.rpy', label='')]
        # extra_texts 包含空串与冲突词 'Menu'，不应把冲突 AI 术语注入
        names_text, glossary_text = matched_prompt_texts(
            db, items, extra_texts=['', 'Menu'], content_type='ui'
        )
        assert '梅努' not in names_text
        assert '菜单' not in glossary_text
    finally:
        db.close()


async def test_prepare_request_dedups_context_and_trims_to_budget(service, project_db):
    all_rows = project_db.get_dialogues_filtered('all', '', '')
    target_items = all_rows[4:6]
    # 构造包含重复行与批内同 id 行的上下文
    raw_ctx = [
        all_rows[0],
        all_rows[1],
        all_rows[1],          # 重复上下文 id
        all_rows[2],
        all_rows[3],
        target_items[0],      # 与批内条目同 id，应剔除
    ]
    orig_get_ctx = project_db.get_dialogue_context
    try:
        project_db.get_dialogue_context = lambda first_id, ct, count=0: (list(raw_ctx), [])
        service.max_context_tokens = 12000
        service.max_tokens = 2048
        _, _, _, _, _, ctx_wide = await prepare_request(
            service, target_items, 'dialogue',
            TranslateOptions(style_guide=False, glossary=False, names=False,
                             context=True, context_lines=10, character_profile='off'),
        )
        assert [r['id'] for r in ctx_wide] == [
            all_rows[0]['id'], all_rows[1]['id'], all_rows[2]['id'], all_rows[3]['id']
        ]

        # 独立输出窗口相比同尺寸共享窗口保留不少于后者的上下文
        service.max_context_tokens = 1900
        service.max_tokens = 1024
        service.translator.config.provider = 'openai'
        service.translator.config.api_base = 'https://api.openai.com/v1'
        _, _, _, _, _, ctx_shared = await prepare_request(
            service, target_items, 'dialogue',
            TranslateOptions(style_guide=False, glossary=False, names=False,
                             context=True, context_lines=10, character_profile='off'),
        )
        service.translator.config.provider = 'anthropic'
        service.translator.config.api_base = 'https://api.anthropic.com'
        _, _, _, _, _, ctx_indep = await prepare_request(
            service, target_items, 'dialogue',
            TranslateOptions(style_guide=False, glossary=False, names=False,
                             context=True, context_lines=10, character_profile='off'),
        )
        assert len(ctx_indep) >= len(ctx_shared)
        if ctx_shared:
            # 优先保留离批首最近的参考行
            assert ctx_shared[-1]['id'] == all_rows[3]['id']
    finally:
        project_db.get_dialogue_context = orig_get_ctx


def test_group_into_batches_respects_independent_output_budget(service, monkeypatch):
    import translation_service as mod

    items = [
        dict(id=i, original_text='Long dialogue sentence for budget check. ' * 8, character='a')
        for i in range(12)
    ]
    service.max_context_tokens = 2500
    service.max_tokens = 0
    service.batch_lines = 100

    monkeypatch.setattr(mod, 'is_independent_output_limit', lambda p, b: p == 'indep-mock')
    service.translator.config.provider = 'openai'
    service.translator.config.api_base = 'https://api.openai.com/v1'
    shared_batches = service.group_into_batches(items)

    service.translator.config.provider = 'indep-mock'
    service.translator.config.api_base = 'https://example.test/v1'
    indep_batches = service.group_into_batches(items)

    # 独立输出窗口不从输入预算中扣除输出预留，批数应少于共享窗口
    assert len(indep_batches) < len(shared_batches)
