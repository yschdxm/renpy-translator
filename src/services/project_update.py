"""项目版本更新服务（增量翻译）

游戏发布新版本后，就地升级项目：替换游戏文件、重建 SDK 模板，
把旧译文按原文内容匹配继承到新条目，只有新增/改动的文本需要翻译。

同层同原文先按翻译单元对齐，再恢复唯一可定位的历史译文。
其余现存条目按说话人和原文匹配，最后尝试微改，不依赖源码行号。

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
from services.transfer_progress import ByteProgress, subprogress, tracked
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
from services.translation_targets import from_db
from services.project_creation import (
    existing_target_files, remove_target_files,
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
    """每轮只索引尚未分配的旧行，同一优先级按新旧输入顺序一对一匹配。"""

    # 提前匹配须保留 {#...} 上下文，避免重排的同形词按位置互换译文。
    _STYLE_TAGS = re.compile(r'\{(?!#)[^}]*\}')

    def __init__(self, rows: list[dict], with_character: bool, *, allow_unlocated: bool):
        self.rows = {r['id']: r for r in rows}
        self.with_character = with_character
        self.allow_unlocated = allow_unlocated
        self._reserved_tags = {}
        self._tag_index = {}
        self._fuzzy_groups = None
        self._fuzzy_misses = set()

    def _compatible_langs(self, tl_language: str) -> tuple[str, ...]:
        """精确同层优先；仅在旧库无多层证据时允许空层回退，严禁跨非空层或在多层库中猜空层。"""
        if not self.allow_unlocated:
            return (tl_language,) if tl_language else ()
        return (tl_language, '') if tl_language else ('',)

    def _speaker(self, row: dict) -> str:
        return row.get('character', '') if self.with_character else ''

    def _unit_key(self, row: dict) -> tuple | None:
        key = row.get('tl_unit_key')
        if key:
            return key, self._speaker(row)

    def _unit(self, row: dict) -> tuple | None:
        identifier = row.get('tl_identifier')
        if identifier and identifier != 'strings':
            return (identifier, int(row.get('tl_block_occ') or 0),
                    int(row.get('tl_seq') or 0), self._speaker(row))

    def _physical_unit(self, row: dict) -> tuple | None:
        file = row.get('tl_file')
        if not file:
            return None
        if row.get('tl_identifier') == 'strings':
            return (file, 'strings', int(row.get('tl_block_occ') or 0),
                    int(row.get('tl_seq') or 0))
        unit = self._unit(row)
        if unit:
            return (file, *unit)

    def _match_pass(self, items, matches, locator, *, same_layer_only=False, tag_edits=None):
        """原文和层参与每个索引，重复键按队列消费，避免逐行回扫。"""
        index = {}
        rows = self.rows.values() if tag_edits is None else self.unconsumed_translated()
        for row in rows:
            location = locator(row)
            if location is not None:
                text = row['original_text']
                if tag_edits is not None:
                    text = self._STYLE_TAGS.sub('', text)
                    if not text or not row.get('translated_text'):
                        continue
                key = (row.get('tl_language') or '', text, location)
                index.setdefault(key, deque()).append(row['id'])
        if not index:
            return
        for i, item in enumerate(items):
            if matches[i] is not None:
                continue
            location = locator(item)
            if location is None:
                continue
            lang = item.get('tl_language') or ''
            text = item.get('original_text', '')
            if tag_edits is not None:
                text = self._STYLE_TAGS.sub('', text)
            for candidate in self._compatible_langs(lang):
                if same_layer_only and candidate != lang:
                    continue
                queue = index.get((candidate, text, location))
                if queue:
                    matches[i] = self.rows.pop(queue.popleft())
                    if tag_edits is not None:
                        tag_edits.append(i)
                    break

    def match_physical(self, items: list[dict]) -> list[dict | None]:
        """先为现存单元保留译文，结果按新版下标排列。"""
        matches = [None] * len(items)
        self._match_pass(items, matches, self._unit_key, same_layer_only=True)
        self._match_pass(items, matches, self._physical_unit)
        return matches

    def _tag_identity(self, item: dict) -> tuple:
        return (item.get('tl_language') or '', self._unit_key(item), self._physical_unit(item),
                item.get('original_text', ''))

    def match_remaining(self, items: list[dict], matches: list[dict | None]) -> None:
        """现存和归档的物理单元都优先于跨文件、同角色和原文回退。"""
        self._match_pass(items, matches, self._unit)
        # 精确单元全部分配后，为同层同单元的标签微改保留译文，防止原文回退抢占。
        tag_edits = []
        for locator in (self._unit_key, self._physical_unit):
            self._match_pass(items, matches, locator, same_layer_only=True, tag_edits=tag_edits)
        if self.with_character:
            self._match_pass(items, matches, self._speaker)
        self._match_pass(items, matches, lambda row: ())
        # 仍由微改分支计数和写回，不能沿用精确命中的原文绑定和人工决策。
        for i in tag_edits:
            key = self._tag_identity(items[i])
            self._reserved_tags.setdefault(key, deque()).append(matches[i])
            matches[i] = None

    def unconsumed_translated(self):
        return (r for r in self.rows.values() if r.get('is_translated'))

    def _group_fuzzy_rows(self) -> dict:
        """只给精确匹配后剩余的已译行分组。组内相似度相同，只需比较队首。"""
        groups = {}
        for pos, row in enumerate(self.unconsumed_translated()):
            key = (row.get('tl_language') or '', self._speaker(row), row['original_text'])
            groups.setdefault(key, deque()).append((pos, row))
            lang, speaker, text = key
            stripped = _strip_tags(text)
            for char in ((speaker, None) if speaker else (None,)):
                self._tag_index.setdefault((lang, char, stripped), deque()).append((pos, key))
        return groups

    def _tag_candidate(self, langs, char, stripped):
        """按旧行顺序取归一化满分项，跳过已被其他匹配或复核消费的队首。"""
        best = None
        for lang in langs:
            queue = self._tag_index.get((lang, char, stripped))
            while queue:
                pos, group = queue[0]
                remaining = self._fuzzy_groups.get(group)
                if remaining and remaining[0][0] == pos:
                    if best is None or pos < best[0]:
                        best = queue[0]
                    break
                queue.popleft()
        return best[1] if best else None

    def take_fuzzy(self, item: dict, fuzzy_auto: float, fuzzy_review: float) -> tuple:
        """同角色优先，再放宽角色。候选只减不增，重复插入的未命中无需重试。"""
        if self._reserved_tags:
            reserved = self._reserved_tags.get(self._tag_identity(item))
            if reserved:
                return 'auto', reserved.popleft(), 1.0
        if self._fuzzy_groups is None:
            self._fuzzy_groups = self._group_fuzzy_rows()
        langs = self._compatible_langs(item.get('tl_language') or '')
        text = item.get('original_text', '')
        speaker = self._speaker(item)
        for char in ((speaker, None) if speaker else (None,)):
            key = (langs, char, text)
            if not self._fuzzy_groups or not langs or key in self._fuzzy_misses:
                continue
            stripped = _strip_tags(text)
            best = self._tag_candidate(langs, char, stripped)
            best_ratio = 1.0 if best is not None else 0.0
            candidates = () if best is not None else self._fuzzy_groups.items()
            for group, queue in candidates:
                lang, old_char, old_text = group
                if lang not in langs or (char is not None and old_char != char):
                    continue
                ratio = _fuzzy_ratio(text, old_text, fuzzy_review)
                # 消费后组间的先后顺序会变化，同分仍取旧版中最早的剩余行。
                if ratio > best_ratio or (best is not None and ratio == best_ratio
                                          and queue[0][0] < self._fuzzy_groups[best][0][0]):
                    best, best_ratio = group, ratio
            if best is None:
                self._fuzzy_misses.add(key)
                continue
            queue = self._fuzzy_groups[best]
            _, old = queue.popleft()
            if not queue:
                del self._fuzzy_groups[best]
            action = 'auto' if best_ratio == 1.0 or best_ratio >= fuzzy_auto else 'review'
            # 待复核只是建议，不会写入新版。退出候选队列，但旧译文仍需归档。
            if action == 'auto':
                del self.rows[old['id']]
            return action, old, best_ratio
        return None, None, 0.0


def _fuzzy_ratio(new_text: str, old_text: str, fuzzy_review: float) -> float:
    """标签索引未命中时，沿用 difflib 的快速筛选和评分。"""
    sm = difflib.SequenceMatcher(None, new_text, old_text)
    if sm.real_quick_ratio() < fuzzy_review or sm.quick_ratio() < fuzzy_review:
        return 0.0
    ratio = sm.ratio()
    return ratio if ratio >= fuzzy_review else 0.0


def _restore_archived(archived, kind, items, matches) -> list[int]:
    """只恢复两端均唯一的同层同单元译文，不能靠原文猜测历史场景。"""
    def key(row):
        # screens.rpy 中的台词也可能归类到 UI，ui_texts 不存储说话人。
        speaker = row.get('character') if kind == 'dialogue' else ''
        return (row.get('tl_language'), row.get('tl_unit_key'),
                speaker or '', row.get('original_text'))

    candidates = {}
    for row in archived:
        # 旧版失效表不记录层和单元。仍保留可查，不自动套入当前语言。
        if (row['kind'] != kind or not row.get('tl_language')
                or not row.get('tl_unit_key') or not row.get('translated_text')):
            continue
        identity = key(row)
        candidates[identity] = None if identity in candidates else row
    if not candidates:
        return []

    positions = {}
    for index, item in enumerate(items):
        identity = key(item)
        if identity in candidates:
            positions[identity] = None if identity in positions else index

    restored = []
    for identity, index in positions.items():
        row = candidates[identity]
        if row is not None and index is not None and matches[index] is None:
            matches[index] = row
            restored.append(row['id'])
    return restored


def merge_translations(old_dialogues: list[dict], old_ui: list[dict],
                       new_tl_result: dict,
                       fuzzy_auto: float = _FUZZY_AUTO,
                       fuzzy_review: float = _FUZZY_REVIEW, *,
                       old_layer_languages=(), allow_unlocated: bool = True,
                       archived=(), progress=None) -> dict:
    """把旧译文合并进新解析结果。

    Returns: {
        'dialogues': [...],   # 新条目（已带入继承译文），供 replace_dialogues
        'ui_texts': [...],
        'review': [...],      # target_kind/target_index/new_original/old_original/
                              # old_translation/ratio/status
        'obsolete': [...],    # 本次新增的失效记录
        'restored_ids': [...],  # 从历史失效表取回的 ID，与业务行 ID 分离
        'stats': {'carried', 'edited', 'new', 'still_untranslated',
                  'obsolete', 'review'},
    }
    """
    layer_languages = set(old_layer_languages)
    layer_languages.update(new_tl_result.get('layers') or {})
    layer_languages.update(r['tl_language'] for r in archived if r.get('tl_language'))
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
    restored_ids = []

    def _merge_kind(new_items, pool, kind):
        matches = pool.match_physical(new_items)
        if archived:
            restored_ids.extend(_restore_archived(archived, kind, new_items, matches))
        pool.match_remaining(new_items, matches)

        # 分配按匹配强度分轮，写回和复核下标始终按新版顺序。
        out = []
        emit = subprogress(progress, 0., .65) if kind == 'dialogue' else subprogress(progress, .65, 1.)
        label = '正在继承对话翻译' if kind == 'dialogue' else '正在继承界面翻译'
        for idx, item in enumerate(tracked(new_items, emit, label)):
            item = dict(item)
            old = matches[idx]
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
                elif '_decision_stream' in old:
                    item['_restore_stream'] = old['_decision_stream']
                item['is_translated'] = bool(trans)
                if item['is_translated']:
                    stats['carried'] += 1
                else:
                    stats['still_untranslated'] += 1
                out.append(item)
                continue

            original = item.get('original_text', '')
            action, old, ratio = pool.take_fuzzy(item, fuzzy_auto, fuzzy_review)
            if action == 'auto':
                item['translated_text'] = old.get('translated_text', '')
                item['is_translated'] = True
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
                'tl_language': r.get('tl_language', ''),
                'tl_unit_key': r.get('tl_unit_key', ''),
                'character': r.get('character', ''),
                'original_text': r.get('original_text', ''),
                'translated_text': r.get('translated_text', ''),
                **{k: r[k] for k in ('_name_binding', '_decision_stream') if k in r},
            })
    stats['obsolete'] = len(archived) - len(restored_ids) + len(obsolete)

    return {
        'dialogues': new_dialogues, 'ui_texts': new_ui,
        'review': review, 'obsolete': obsolete, 'restored_ids': restored_ids, 'stats': stats,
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
        resolved_root = await _rie(resolve_game_root, new_game_dir)
        app_root = find_app_root(resolved_root)
        new_game_dir = str(resolved_root)

        project_dir = self.project_manager.project_dir(name)
        game_work_dir = project_dir / 'game'
        db_file = project_dir / 'project.db'
        ts = datetime.now().strftime('%Y%m%d-%H%M%S')
        game_bak = project_dir / f'game.bak-{ts}'
        backups_dir = project_dir / 'backups'
        backup_db = backups_dir / f'project-{ts}.db'
        backup_ready = False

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

        shell = project_dir / 'app-shell'
        old_shell = project_dir / f'.app-shell-{ts}.bak'
        shell_switched = False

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
            if not backup_ready:
                # 打开库、检查点或备份时中断，未切换任何数据，不碰原 WAL 和旧备份。
                return
            if shell_switched:
                if shell.exists():
                    _rename_with_retry(shell, project_dir / f'.app-shell.failed-{ts}')
                if old_shell.exists():
                    _rename_with_retry(old_shell, shell)
                shutil.rmtree(project_dir / f'.app-shell.failed-{ts}', ignore_errors=True)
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
            archived = await _rie(partial(db.get_obsolete, for_update=True))
            if hasattr(db, 'snapshot_templates'):
                await _rie(db.snapshot_templates, 'dialogues', old_dialogues)
                await _rie(db.snapshot_templates, 'ui_texts', old_ui)

            # 步骤2: 备份 db（保留最近 3 份）+ game/ 改名为 game.bak-<ts>
            def _backup():
                nonlocal backup_ready
                backups_dir.mkdir(exist_ok=True)
                # 进度回调可能中止复制。仅完整备份可参与恢复或轮换。
                partial_db = backup_db.with_suffix('.db.part')
                meter = ByteProgress(subprogress(progress, .02, .045),
                                     '正在备份当前项目', db_file.stat().st_size)
                try:
                    meter.copy_file(db_file, partial_db, lambda: None)
                    meter.finish()
                    partial_db.replace(backup_db)
                    backup_ready = True
                finally:
                    partial_db.unlink(missing_ok=True)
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
            target = await _rie(from_db, db)
            official_tl = await _rie(existing_target_files, game_work_dir, target)
            if official_tl:
                progress(0.50, '检测到新版本自带目标语言翻译...')
                if confirm_official_chinese is None:
                    raise RuntimeError('检测到目标语言译本但未提供确认回调')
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
                        '用户取消更新：新版本自带目标语言翻译', panel='projects')
                    return {'cancelled': True}
                if action == 'delete':
                    await _rie(remove_target_files, game_work_dir, target)
                elif action == 'keep':
                    await _rie(existing_target_files, game_work_dir, target, True)
                else:
                    raise ValueError('未知翻译处理方式')

            # 步骤6: （原"内嵌 _() 重标记"已删除——源码只读原则：标记不再
            # 改工作副本，wrap 包裹在导出时于导出副本应用，行号漂移由导出
            # 时同文件重定位兜底，无需更新期任何源码操作）

            # 步骤7: SDK 重新生成模板
            # SDK 加载 .rpy 时会就地重写同名 .rpyc：先备份新版本游戏的原始
            # 字节码，导出时还原（备份在 game/ 内，回滚时随 game.bak 一起恢复）
            await _rie(backup_original_rpyc, game_work_dir, self.logger,
                       subprogress(progress, .50, .51))
            sdk_path = await resolve_sdk_or_raise(
                _rie, self.get_sdk_path, game_work_dir, '更新',
                ensure_sdk=self.ensure_sdk,
                progress=lambda p, t: progress(0.51 + p * 0.04, t))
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
            await _rie(regen_embedded_table, db, game_work_dir, self.logger,
                       subprogress(progress, .6, .64))

            # 步骤8: 解析新模板
            tl_dir = game_work_dir / 'game' / 'tl' / target.directory
            tl_exists = await _rie(tl_dir.exists)
            if not tl_exists:
                raise RuntimeError('SDK 未生成翻译模板目录')
            progress(0.64, '正在解析新翻译模板...')
            import inspect
            from services.tl_layer_isolation import review_layer_scope

            def _old_layer_scope():
                with db._lock:
                    return review_layer_scope(db._conn)

            old_scope = await _rie(_old_layer_scope)
            target_lang = old_scope.target_language or target.layer
            if 'target_language' in inspect.signature(parse_tl_dir).parameters:
                tl_result = await _rie(
                    partial(parse_tl_dir, tl_dir, game_work_dir, self.logger, target_language=target_lang,
                            progress=subprogress(progress, .64, .7))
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
                archived=archived, progress=subprogress(progress, .7, .83),
                old_layer_languages=old_scope.languages | ({old_scope.target_language} - {''}),
                allow_unlocated=old_scope.allow_unlocated,
            ))
            stats = merged['stats']

            await _rie(db.replace_updated_content, merged, tl_result.get('tl_units'),
                       active_language, subprogress(progress, .83, .85))

            # 步骤10: 角色重解析（insert_characters 按变量名合并，
            # 保留 cn_name/profile；新版删除的角色保留不删；审查扫描由用户按需触发）
            progress(0.85, '正在更新角色信息...')
            import inspect as _inspect
            _rc_fn = (
                partial(refresh_characters, skip_template_refresh=True, phases=subprogress(progress, .85, .9))
                if 'skip_template_refresh' in _inspect.signature(refresh_characters).parameters
                else refresh_characters
            )
            await _rie(_rc_fn, game_work_dir, db, merged['dialogues'], True)

            # 步骤11: UI 上下文定位
            progress(0.90, '正在定位字符串上下文...')
            await locate_ui_hints(
                _rie, game_work_dir, db, self.logger, '更新', subprogress(progress, .9, .95))

            # 步骤12: 收尾
            progress(0.95, '正在清理...')
            await _rie(cleanup_conflicts, game_work_dir, self.logger)
            # 壳快照随新版本刷新（新包非 mac 来源则清除旧壳）
            if shell.exists():
                await _rie(_rename_with_retry, shell, old_shell)
            shell_switched = True
            await _rie(sync_app_shell, project_dir, app_root, self.logger,
                       subprogress(progress, .95, .98))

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
            await _rie(shutil.rmtree, old_shell, True)
        except OSError as e:
            self.logger.warning(f'旧版备份目录清理失败（不影响更新）: {e}',
                                panel='projects')
        return report
