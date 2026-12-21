"""项目版本更新服务（增量翻译）

游戏发布新版本后，就地升级项目：替换游戏文件、重建 SDK 模板，
把旧译文按原文内容匹配继承到新条目，只有新增/改动的文本需要翻译。

匹配键是 original_text 内容（与导出时 game_export.build_translation_dict
的查找键一致），不使用行号（新版会漂移）与 translate 块 identifier。

微改句子三档处理：
- 剥离 Ren'Py 标签后相等 → 自动继承
- difflib ratio ≥ 0.95 → 自动继承并写入 update_review(status='applied') 留痕
- 0.85 ≤ ratio < 0.95 → 不预填，写入 update_review(status='pending') 待人工

旧译文中新版已不存在的 → obsolete_translations 表（可查阅，不丢数据）。

失败/取消自动回滚：db 从备份恢复，game.bak-<ts> 改回 game/。

用法:
    updater = ProjectUpdater(project_manager, logger, get_sdk_path)
    result = await updater.update(
        name, new_game_dir,
        progress=lambda pct, text: ...,
        confirm_official_chinese=async def (file_count) -> str,
            返回 'delete'（删除官中重译）/ 'keep'（保留官中续译）/
            'cancel'（取消更新）；旧布尔契约 True/False 等价 delete/cancel,
    )
返回 {'success': True, 'carried': n, 'edited': n, 'new': n,
      'still_untranslated': n, 'obsolete': n, 'review': n,
      'embedded_rewrapped': 0, 'embedded_lost': 0} 或 {'cancelled': True}。
（源码只读化后更新不再重包裹内嵌标记——wrap 推迟到导出副本应用，
这两个字段恒 0，仅为兼容旧报告结构保留。）
"""
import asyncio
import difflib
import json as _json
import re
import shutil
from collections import deque
from datetime import datetime
from functools import partial
from pathlib import Path

from logger import TranslationLogger
from project_manager import ProjectManager
from server.version import app_version, parse_version
from services.game_pipeline import (
    copy_with_progress, find_app_root, locate_ui_hints, refresh_characters,
    record_sdk_usage, resolve_game_root, resolve_sdk_or_raise,
    sync_app_shell, unpack_and_decompile,
)
from services.original_rpyc import backup_original_rpyc
from services.project_creation import (
    cleanup_conflicts, detect_official_chinese, generate_tl_templates,
    normalize_official_chinese, parse_tl_dir, remove_official_chinese,
)

_FUZZY_AUTO = 0.95    # ≥ 自动继承（留痕）
_FUZZY_REVIEW = 0.85  # ≥ 进复核表（不预填）

_TAG_RE = re.compile(r'\{[^}]*\}')


def finalize_update_metadata(db, report: dict) -> None:
    """更新成功收尾：版本、报告与派生数据失效必须在同一成功路径。"""
    db.set_meta('updated_at', report['updated_at'])
    current_version = app_version()
    if parse_version(current_version) is not None:
        db.set_meta('app_version', current_version)
    db.set_meta('last_update_report', _json.dumps(
        report, ensure_ascii=False))
    # 剧情图/共现关系是旧版源码的派生数据，随版本更新失效
    db.clear_story_graph()
    db.close()


def _strip_tags(text: str) -> str:
    """剥离 Ren'Py 文本标签（{i}{/i}{b} 等），用于微改判定"""
    return _TAG_RE.sub('', text or '')


# ========== 继承合并（纯函数，便于脚本验证） ==========

class _OldPool:
    """旧条目索引：层隔离 + 单元主键优先 + 双键（character+原文 / 仅原文）+ 消费标记。

    严格遵守第 4.1 节来源层隔离：
    1. 优先按 (tl_language, tl_identifier, tl_seq, character, original_text) 精确单元对齐，
       防止同原文多处台词在模板重排时互换译文。
    2. 同层或兼容空层（旧库无 tl_language）内按 (character, 原文) / 原文按出现顺序对位。
    3. 严禁跨非空语言层静默继承（如 `Chinese` 的译文绝不自动流入 `chinese`）。
    """

    def __init__(self, rows: list[dict], with_character: bool, *, allow_unlocated: bool):
        self.by_unit_key: dict[str, deque] = {}
        self.by_phys_unit: dict[tuple, deque] = {}
        self.by_unit: dict[tuple, deque] = {}
        self.by_lang_char_text: dict[tuple, deque] = {}
        self.by_lang_text: dict[tuple, deque] = {}
        self.consumed: set[int] = set()
        self.rows = {r['id']: r for r in rows}
        self.with_character = with_character
        self.allow_unlocated = allow_unlocated
        for r in rows:
            tl_lang = r.get('tl_language') or ''
            tl_file = r.get('tl_file') or ''
            tl_id = r.get('tl_identifier') or ''
            tl_occ = int(r.get('tl_block_occ') or 0)
            tl_seq = int(r.get('tl_seq') or 0)
            tl_uk = r.get('tl_unit_key') or ''
            char = r.get('character', '') if with_character else ''
            orig = r['original_text']
            if tl_uk:
                self.by_unit_key.setdefault(tl_uk, deque()).append(r['id'])
            if tl_id and tl_id != 'strings':
                if tl_file:
                    self.by_phys_unit.setdefault((tl_lang, tl_file, tl_id, tl_occ, tl_seq, char, orig), deque()).append(r['id'])
                self.by_unit.setdefault((tl_lang, tl_id, tl_occ, tl_seq, char, orig), deque()).append(r['id'])
            elif tl_id == 'strings' and tl_file:
                self.by_phys_unit.setdefault((tl_lang, tl_file, 'strings', tl_occ, tl_seq, '', orig), deque()).append(r['id'])
            self.by_lang_text.setdefault((tl_lang, orig), deque()).append(r['id'])
            if with_character:
                self.by_lang_char_text.setdefault((tl_lang, char, orig), deque()).append(r['id'])

    def _pop(self, dq: deque | None) -> dict | None:
        if not dq:
            return None
        while dq:
            rid = dq.popleft()
            if rid not in self.consumed:
                self.consumed.add(rid)
                return self.rows[rid]
        return None

    def _compatible_langs(self, tl_language: str) -> tuple[str, ...]:
        """精确同层优先；仅在旧库无多层证据时允许空层回退，严禁跨非空层或在多层库中猜空层。"""
        if not self.allow_unlocated:
            return (tl_language,) if tl_language else ()
        return (tl_language, '') if tl_language else ('',)

    def take(self, character: str, original: str,
             tl_language: str = '', tl_identifier: str = '', tl_seq: int = 0,
             tl_file: str = '', tl_block_occ: int = 0, tl_unit_key: str = '') -> dict | None:
        """精确匹配：物理键 → 物理单元(含文件与重复块) → 跨文件单元 → 同层 (character, 原文) → 同层原文。"""
        char = character if self.with_character else ''
        compat = self._compatible_langs(tl_language)
        if tl_unit_key:
            dq = self.by_unit_key.get(tl_unit_key)
            if dq:
                # 校验说话人与原文一致
                for rid in list(dq):
                    if rid in self.consumed:
                        continue
                    r0 = self.rows[rid]
                    if ((r0.get('tl_language') or '') == tl_language and tl_language in compat
                            and r0['original_text'] == original
                            and (not self.with_character or r0.get('character', '') == char)):
                        self.consumed.add(rid)
                        return r0
        occ = int(tl_block_occ or 0)
        seq = int(tl_seq or 0)
        if tl_identifier and tl_identifier != 'strings':
            if tl_file:
                for lang in compat:
                    row = self._pop(self.by_phys_unit.get((lang, tl_file, tl_identifier, occ, seq, char, original)))
                    if row is not None:
                        return row
            for lang in compat:
                row = self._pop(self.by_unit.get((lang, tl_identifier, occ, seq, char, original)))
                if row is not None:
                    return row
        elif tl_identifier == 'strings' and tl_file:
            for lang in compat:
                row = self._pop(self.by_phys_unit.get((lang, tl_file, 'strings', occ, seq, '', original)))
                if row is not None:
                    return row
        if self.with_character:
            for lang in compat:
                row = self._pop(self.by_lang_char_text.get((lang, char, original)))
                if row is not None:
                    return row
        for lang in compat:
            row = self._pop(self.by_lang_text.get((lang, original)))
            if row is not None:
                return row
        return None

    def consume(self, row_id: int):
        self.consumed.add(row_id)

    def unconsumed_translated(self, character: str = None, tl_language: str | None = None) -> list[dict]:
        """未消费的已翻译旧行（模糊匹配池）；传 tl_language 时严禁跨层或在多层库中猜空层。"""
        allowed_langs = set(self._compatible_langs(tl_language)) if tl_language is not None else None
        out = []
        for rid, r in self.rows.items():
            if rid in self.consumed or not r.get('is_translated'):
                continue
            if allowed_langs is not None:
                old_lang = r.get('tl_language') or ''
                if old_lang not in allowed_langs:
                    continue
            if character is not None and r.get('character', '') != character:
                continue
            out.append(r)
        return out


def _fuzzy_match(new_text: str, pool: list[dict],
                 fuzzy_auto: float, fuzzy_review: float) -> tuple:
    """在未消费的旧行池里找最佳匹配。

    Returns: (action, old_row, ratio)
        action: 'auto'（tag 归一化相等或 ratio≥fuzzy_auto）
                'review'（fuzzy_review ≤ ratio < fuzzy_auto）
                None（低于阈值）
    """
    new_stripped = _strip_tags(new_text)
    best, best_ratio = None, 0.0
    for old in pool:
        old_text = old['original_text']
        # 档1：剥离标签后相等（{i} 标签类改动，确定性命中）
        if _strip_tags(old_text) == new_stripped:
            return ('auto', old, 1.0)
        sm = difflib.SequenceMatcher(None, new_text, old_text)
        if sm.real_quick_ratio() < fuzzy_review:
            continue
        if sm.quick_ratio() < fuzzy_review:
            continue
        ratio = sm.ratio()
        if ratio > best_ratio:
            best, best_ratio = old, ratio
    if best is None:
        return (None, None, 0.0)
    if best_ratio >= fuzzy_auto:
        return ('auto', best, best_ratio)
    return ('review', best, best_ratio)


def merge_translations(old_dialogues: list[dict], old_ui: list[dict],
                       new_tl_result: dict,
                       fuzzy_auto: float = _FUZZY_AUTO,
                       fuzzy_review: float = _FUZZY_REVIEW, *,
                       old_layer_languages=(), allow_unlocated: bool = True) -> dict:
    """把旧译文合并进新解析结果。

    Returns: {
        'dialogues': [...],   # 新条目（已带入继承译文），供 replace_dialogues
        'ui_texts': [...],
        'review': [...],      # target_kind/target_index/new_original/old_original/
                              # old_translation/ratio/status
        'obsolete': [...],    # kind/file_path/character/original_text/translated_text
        'stats': {'carried', 'edited', 'new', 'still_untranslated',
                  'obsolete', 'review'},
    }
    """
    layer_languages = set(old_layer_languages)
    layer_languages.update(new_tl_result.get('layers') or {})
    for rows in (old_dialogues, old_ui, new_tl_result.get('dialogues', []),
                 new_tl_result.get('ui_texts', [])):
        layer_languages.update(r['tl_language'] for r in rows if r.get('tl_language'))
    layer_languages.discard('')
    allow_unlocated = allow_unlocated and len(layer_languages) <= 1
    dlg_pool = _OldPool(old_dialogues, with_character=True, allow_unlocated=allow_unlocated)
    ui_pool = _OldPool(old_ui, with_character=False, allow_unlocated=allow_unlocated)

    stats = {'carried': 0, 'edited': 0, 'new': 0,
             'still_untranslated': 0, 'obsolete': 0, 'review': 0}
    review = []

    def _merge_kind(new_items, pool, kind):
        out = []
        for idx, item in enumerate(new_items):
            item = dict(item)
            character = item.get('character', '') if kind == 'dialogue' else ''
            original = item.get('original_text', '')
            tl_lang = item.get('tl_language', '') or ''
            tl_id = item.get('tl_identifier', '') or ''
            tl_seq = int(item.get('tl_seq', 0) or 0)
            tl_file = item.get('tl_file', '') or ''
            tl_occ = int(item.get('tl_block_occ', 0) or 0)
            tl_uk = item.get('tl_unit_key', '') or ''
            old = pool.take(
                character, original,
                tl_language=tl_lang, tl_identifier=tl_id, tl_seq=tl_seq,
                tl_file=tl_file, tl_block_occ=tl_occ, tl_unit_key=tl_uk,
            )
            if old is not None:
                # 精确命中：优先旧译（用户译文 > 新包官中）；旧行未译而
                # 新条目自带官中译文时继承官中（不算新增待译）
                trans = (old.get('translated_text', '')
                         or item.get('translated_text', ''))
                item['translated_text'] = trans
                if '_name_binding' in old:
                    item['_name_binding'] = old['_name_binding']
                if '_decision_row' in old:
                    item['_decision_row'] = old['_decision_row']
                item['is_translated'] = bool(trans)
                if item['is_translated']:
                    stats['carried'] += 1
                else:
                    stats['still_untranslated'] += 1
                out.append(item)
                continue

            # 模糊：对话先在同角色同层池找，找不到再同层全池（绝不跨非空语言层）
            if kind == 'dialogue' and character:
                pool_rows = pool.unconsumed_translated(character, tl_language=tl_lang)
                action, old, ratio = _fuzzy_match(
                    original, pool_rows, fuzzy_auto, fuzzy_review)
                if action is None:
                    action, old, ratio = _fuzzy_match(
                        original, pool.unconsumed_translated(tl_language=tl_lang),
                        fuzzy_auto, fuzzy_review)
            else:
                action, old, ratio = _fuzzy_match(
                    original, pool.unconsumed_translated(tl_language=tl_lang),
                    fuzzy_auto, fuzzy_review)

            if action == 'auto':
                item['translated_text'] = old.get('translated_text', '')
                item['is_translated'] = True
                pool.consume(old['id'])
                stats['edited'] += 1
                if ratio < 1.0:
                    # tag 归一化相等是确定性命中，不留痕；difflib 自动继承需可审计
                    review.append({
                        'target_kind': kind, 'target_index': idx,
                        'new_original': original,
                        'old_original': old['original_text'],
                        'old_translation': old.get('translated_text', ''),
                        'ratio': ratio, 'status': 'applied',
                    })
            elif action == 'review':
                pool.consume(old['id'])
                stats['new'] += 1
                stats['review'] += 1
                review.append({
                    'target_kind': kind, 'target_index': idx,
                    'new_original': original,
                    'old_original': old['original_text'],
                    'old_translation': old.get('translated_text', ''),
                    'ratio': ratio, 'status': 'pending',
                })
            else:
                # 无旧匹配：新条目自带官中译文（保留官中更新）计已继承，
                # 否则才是新增待译
                if item.get('translated_text'):
                    stats['carried'] += 1
                else:
                    stats['new'] += 1
            out.append(item)
        return out

    new_dialogues = _merge_kind(
        new_tl_result.get('dialogues', []), dlg_pool, 'dialogue')
    new_ui = _merge_kind(new_tl_result.get('ui_texts', []), ui_pool, 'ui')

    # 失效：未消费的已翻译旧行
    obsolete = []
    for pool, kind in ((dlg_pool, 'dialogue'), (ui_pool, 'ui')):
        for r in pool.unconsumed_translated():
            obsolete.append({
                'kind': kind,
                'file_path': r.get('file_path', ''),
                'character': r.get('character', ''),
                'original_text': r.get('original_text', ''),
                'translated_text': r.get('translated_text', ''),
            })
    stats['obsolete'] = len(obsolete)

    return {
        'dialogues': new_dialogues, 'ui_texts': new_ui,
        'review': review, 'obsolete': obsolete, 'stats': stats,
    }


# ========== 项目更新编排 ==========

class ProjectUpdater:
    """就地升级项目到新游戏版本（异步编排；阻塞操作全部 run_in_executor）"""

    def __init__(self, project_manager: ProjectManager,
                 logger: TranslationLogger, get_sdk_path=None,
                 ensure_sdk=None):
        self.project_manager = project_manager
        self.logger = logger
        self.get_sdk_path = get_sdk_path
        # ensure_sdk(game_work_dir, action, progress)：server 注入的异步
        # 保证器（精确版本取用/下载 + 兜底告警）；未注入时走 get_sdk_path
        self.ensure_sdk = ensure_sdk

    async def update(self, name: str, new_game_dir: str,
                     progress, confirm_official_chinese=None,
                     cancel_event=None, on_updated=None) -> dict:
        """执行更新。progress(pct, text) 同步回调。

        confirm_official_chinese 为 async (file_count) -> str：
        'delete' 删除官中重译、'keep' 保留官中续译、'cancel' 取消更新
        （旧布尔 True/False 等价 delete/cancel）。
        任何异常（含取消）都会回滚到更新前状态后重抛。
        用户取消官中处理时回滚并返回 {'cancelled': True}。
        cancel_event: 可选 threading.Event，传给 SDK 子进程以便中止。
        """
        loop = asyncio.get_event_loop()
        _rie = partial(loop.run_in_executor, None)
        # 与建项一致：mac .app 发行包先定位到含 game/ 的工程根再复制，
        # 并记录 .app 壳位置（成功收尾时刷新 app-shell 快照）
        resolved_root = resolve_game_root(new_game_dir)
        app_root = find_app_root(resolved_root)
        new_game_dir = str(resolved_root)

        project_dir = self.project_manager.project_dir(name)
        game_work_dir = project_dir / 'game'
        db_file = project_dir / 'project.db'
        ts = datetime.now().strftime('%Y%m%d-%H%M%S')
        game_bak = project_dir / f'game.bak-{ts}'
        backups_dir = project_dir / 'backups'
        backup_db = backups_dir / f'project-{ts}.db'

        db = None

        def _rename_with_retry(src: Path, dst: Path, attempts: int = 8,
                               interval: float = 2.0):
            """目录改名带重试：杀软/索引/资源管理器的瞬时句柄通常几秒内释放。
            重试耗尽后原样抛出最后一次异常"""
            import time
            for i in range(attempts):
                try:
                    src.rename(dst)
                    return
                except OSError:
                    if i == attempts - 1:
                        raise
                    time.sleep(interval)

        def _restore():
            """回滚：db 从备份恢复，game.bak 改回 game/

            铁律：只有 game.bak 存在（备份改名成功过）才动 game/ ——
            否则 game/ 从未被更新流程触碰，绝不能删。
            半成品 game/ 先改名挪走（瞬时）再改回备份——先 rmtree 几万文件
            再 rename 在 Windows 上容易被杀软/索引占用打断（WinError 5）。
            """
            nonlocal db
            if db is not None:
                try:
                    db.close()
                except Exception:
                    pass
                db = None
            if backup_db.exists():
                shutil.copy2(backup_db, db_file)
            # 备份在 checkpoint(TRUNCATE) 之后制作，无 wal 副本；
            # 当前 wal 里是更新期间的写入，必须删掉，否则 SQLite 会把
            # 它重放到恢复后的库文件上
            for suffix in ('-wal', '-shm'):
                Path(str(db_file) + suffix).unlink(missing_ok=True)
            if game_bak.exists():
                fail_dir = project_dir / f'game.failed-{ts}'
                if game_work_dir.exists():
                    try:
                        _rename_with_retry(game_work_dir, fail_dir)
                    except OSError:
                        shutil.rmtree(game_work_dir, ignore_errors=True)
                _rename_with_retry(game_bak, game_work_dir)
                # 失败残留尽力清理（清不掉不阻断回滚）
                if fail_dir.exists():
                    shutil.rmtree(fail_dir, ignore_errors=True)

        try:
            # 步骤1: 快照旧数据（WAL 先并入库文件，备份才完整）
            progress(0.02, '正在备份当前项目...')
            db = await _rie(self.project_manager.open_project, name)
            if db is None:
                raise RuntimeError('项目数据库不存在')
            await _rie(db.checkpoint_wal)
            old_dialogues = await _rie(db.get_all_dialogues)
            old_ui = await _rie(db.get_all_ui_texts)
            if hasattr(db, 'snapshot_templates'):
                await _rie(db.snapshot_templates, 'dialogues', old_dialogues)
                await _rie(db.snapshot_templates, 'ui_texts', old_ui)

            # 步骤2: 备份 db（保留最近 3 份）+ game/ 改名为 game.bak-<ts>
            def _backup():
                backups_dir.mkdir(exist_ok=True)
                shutil.copy2(db_file, backup_db)
                old = sorted(backups_dir.glob('project-*.db'),
                             key=lambda p: p.stat().st_mtime)
                for f in old[:-3]:
                    f.unlink(missing_ok=True)
                if game_work_dir.exists():
                    try:
                        _rename_with_retry(game_work_dir, game_bak)
                    except PermissionError:
                        raise RuntimeError(
                            '游戏目录被其他程序占用，无法备份。\n'
                            '请关闭正在运行的游戏、资源管理器/编辑器中'
                            '打开的项目目录窗口后重试') from None
            await _rie(_backup)

            # 步骤3: 复制新版本游戏文件
            progress(0.05, '正在复制新版本游戏文件...')
            await copy_with_progress(_rie, new_game_dir, game_work_dir,
                                     progress, 0.05, 0.30,
                                     label='正在复制新版本游戏文件...')
            progress(0.30, '新版本文件复制完成')

            # 步骤4: 解包 rpa & 反编译 rpyc（参数与建项一致）
            rel_files = await unpack_and_decompile(
                _rie, game_work_dir, db, self.logger, progress)

            # 步骤5: 新版本官中重检（删除重译 / 保留续译 / 取消）
            official_tl = await _rie(detect_official_chinese, game_work_dir)
            if official_tl:
                progress(0.50, '检测到新版本自带中文翻译...')
                if confirm_official_chinese is None:
                    raise RuntimeError('检测到官方中文翻译但未提供确认回调')
                action = await confirm_official_chinese(official_tl)
                # 兼容旧布尔契约：True=删除继续，False=取消
                if action is True:
                    action = 'delete'
                elif action is False:
                    action = 'cancel'
                if action == 'cancel':
                    progress(0.50, '已取消更新')
                    await _rie(_restore)
                    self.logger.info(
                        '用户取消更新：新版本自带中文翻译', panel='projects')
                    return {'cancelled': True}
                if action == 'delete':
                    await _rie(remove_official_chinese, game_work_dir,
                               self.logger)
                    self.logger.info(
                        f'已删除新版本自带中文翻译（{official_tl} 个文件）',
                        panel='projects')
                else:
                    # 保留官中：归一语言目录，官方译文经解析/merge 入库
                    renamed = await _rie(normalize_official_chinese,
                                          game_work_dir, self.logger)
                    msg = f'保留新版本官方中文翻译（{official_tl} 个文件）'
                    if renamed:
                        msg += f'，tl/{renamed} 归并为 tl/chinese'
                    self.logger.info(msg, panel='projects')

            # 步骤6: （原"内嵌 _() 重标记"已删除——源码只读原则：标记不再
            # 改工作副本，wrap 包裹在导出时于导出副本应用，行号漂移由导出
            # 时同文件重定位兜底，无需更新期任何源码操作）

            # 步骤7: SDK 重新生成模板
            # SDK 加载 .rpy 时会就地重写同名 .rpyc：先备份新版本游戏的原始
            # 字节码，导出时还原（备份在 game/ 内，回滚时随 game.bak 一起恢复）
            await _rie(backup_original_rpyc, game_work_dir, self.logger)
            sdk_path = await resolve_sdk_or_raise(
                _rie, self.get_sdk_path, game_work_dir, '更新',
                ensure_sdk=self.ensure_sdk,
                progress=lambda p, t: progress(0.50 + p * 0.05, t))
            await _rie(record_sdk_usage, db, game_work_dir, sdk_path)
            progress(0.55, '正在使用 SDK 重新生成翻译文件...')
            await generate_tl_templates(
                sdk_path, game_work_dir, rel_files, db,
                self.logger, progress, _rie,
                cancel_event=cancel_event)
            progress(0.60, 'SDK 模板就绪')

            # 步骤7b: 内嵌 strings 表重生成——必须在 SDK 模板生成之后：
            # zz 写条目前要按"全部现有模板"去重（重复 old 是 Ren'Py 硬
            # 错误），模板未生成时去重集合缺项会写出重复条目。
            # table/wrap 全部 marked 行（源码只读后两条路径都靠 zz 表
            # 合成条目）；新源码中消失的文本不写文件，行保持 marked，
            # 文本回归后下次自动恢复；译文在步骤9按 original_text 从旧
            # ui_texts 池继承）
            from services.embedded_table import regen_embedded_table
            await _rie(regen_embedded_table, db, game_work_dir, self.logger)

            # 步骤8: 解析新模板
            tl_dir = game_work_dir / 'game' / 'tl' / 'chinese'
            tl_exists = await _rie(tl_dir.exists)
            if not tl_exists:
                raise RuntimeError('SDK 未生成翻译模板目录')
            progress(0.60, '正在解析新翻译模板...')
            import inspect
            from services.tl_layer_isolation import review_layer_scope

            def _old_layer_scope():
                with db._lock:
                    return review_layer_scope(db._conn)

            old_scope = await _rie(_old_layer_scope)
            target_lang = old_scope.target_language or 'chinese'
            if 'target_language' in inspect.signature(parse_tl_dir).parameters:
                tl_result = await _rie(
                    partial(parse_tl_dir, tl_dir, game_work_dir, self.logger, target_language=target_lang)
                )
            else:
                tl_result = await _rie(parse_tl_dir, tl_dir, game_work_dir, self.logger)
            layer_selection = tl_result.get('layer_selection', {})
            if layer_selection.get('ambiguous'):
                candidates = '、'.join(layer_selection['candidates'])
                raise ValueError(f'无法确定新版活动翻译层（{candidates}），更新已停止')
            if not old_scope.target_language and not old_scope.allow_unlocated:
                raise ValueError('旧项目的活动翻译层未确定，请先确认翻译层后再更新')
            active_language = tl_result.get('active_language')
            if layer_selection and not active_language and (old_dialogues or old_ui):
                raise ValueError('新版模板中没有可用的活动翻译层，更新已停止')
            if old_scope.target_language and active_language and active_language != target_lang:
                raise ValueError(f'新版缺少当前活动翻译层「{target_lang}」，更新已停止')

            # 步骤9: 继承合并 + 重建表
            progress(0.70, '正在继承已有翻译...')
            merged = await _rie(partial(
                merge_translations, old_dialogues, old_ui, tl_result,
                old_layer_languages=old_scope.languages | ({old_scope.target_language} - {''}),
                allow_unlocated=old_scope.allow_unlocated,
            ))
            stats = merged['stats']

            def _save_merged():
                dlg_ids = db.replace_dialogues(merged['dialogues'])
                ui_ids = db.replace_ui_texts(merged['ui_texts'])
                if hasattr(db, 'save_tl_units') and 'tl_units' in tl_result:
                    db.save_tl_units(tl_result['tl_units'])
                    if hasattr(db, 'link_tl_units_to_rows'):
                        db.link_tl_units_to_rows()
                if active_language:
                    db.set_meta('tl_target_language', active_language)
                # target_index → 新条目 id
                id_map = {'dialogue': dlg_ids, 'ui': ui_ids}
                review_rows = []
                for r in merged['review']:
                    review_rows.append({
                        **{k: v for k, v in r.items() if k != 'target_index'},
                        'target_id': id_map[r['target_kind']][r['target_index']],
                    })
                db.save_update_review(review_rows)
                db.save_obsolete(merged['obsolete'])
            await _rie(_save_merged)

            # 步骤10: 角色重解析（insert_characters 按变量名合并，
            # 保留 cn_name/profile；新版删除的角色保留不删；审查扫描由用户按需触发）
            progress(0.85, '正在更新角色信息...')
            import inspect as _inspect
            _rc_fn = (
                partial(refresh_characters, skip_template_refresh=True)
                if 'skip_template_refresh' in _inspect.signature(refresh_characters).parameters
                else refresh_characters
            )
            await _rie(_rc_fn, game_work_dir, db, merged['dialogues'], True)

            # 步骤11: UI 上下文定位
            progress(0.90, '正在定位字符串上下文...')
            await locate_ui_hints(
                _rie, game_work_dir, db, self.logger, '更新')

            # 步骤12: 收尾
            progress(0.95, '正在清理...')
            await _rie(cleanup_conflicts, game_work_dir, self.logger)
            # 壳快照随新版本刷新（新包非 mac 来源则清除旧壳）
            await _rie(sync_app_shell, project_dir, app_root, self.logger)

            report = {
                'success': True,
                'carried': stats['carried'],
                'edited': stats['edited'],
                'new': stats['new'],
                'still_untranslated': stats['still_untranslated'],
                'obsolete': stats['obsolete'],
                'review': stats['review'],
                # 源码只读化后更新不再重包裹（wrap 推迟到导出副本应用）
                'embedded_rewrapped': 0,
                'embedded_lost': 0,
                'updated_at': datetime.now().isoformat(),
            }

            if on_updated:
                await _rie(on_updated, db)
            await _rie(finalize_update_metadata, db, report)
            db = None

            progress(1.0, f'✅ 更新完成！继承 {stats["carried"]} 条，'
                          f'微改继承 {stats["edited"]} 条，'
                          f'新增 {stats["new"]} 条待翻译')

        except Exception:
            # 失败/取消统一回滚（JobCancelled 也走这里；_restore 内部已关库）
            await _rie(_restore)
            raise

        # 成功之后才删除旧版备份：放在 try 外，任何后置步骤异常都不会
        # 再触发回滚（否则 db 已回滚而旧版游戏文件已删，两头落空）
        try:
            await _rie(shutil.rmtree, game_bak, True)
        except OSError as e:
            self.logger.warning(f'旧版备份目录清理失败（不影响更新）: {e}',
                                panel='projects')
        return report
