"""数据库基类：连接管理、锁纪律、schema 建表与迁移、项目元数据"""

import sqlite3
import threading
from pathlib import Path
from typing import Optional
from contextlib import contextmanager
from functools import wraps


class _TrackedRLock:
    """可查询当前线程是否已持有锁的 RLock，避免单飞构建锁与 DB 锁交叉形成 AB-BA 死锁。"""

    def __init__(self):
        self._lock = threading.RLock()
        self._depth = threading.local()

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        ok = self._lock.acquire(blocking, timeout) if timeout != -1 else self._lock.acquire(blocking)
        if ok:
            self._depth.n = getattr(self._depth, 'n', 0) + 1
        return ok

    def release(self):
        self._depth.n = max(0, getattr(self._depth, 'n', 1) - 1)
        self._lock.release()

    def owned_by_current_thread(self) -> bool:
        return getattr(self._depth, 'n', 0) > 0

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()


def _auto_reconnect(method):
    """装饰器：方法执行前确保数据库连接有效，并全程持有实例锁

    全库共享一条 sqlite 连接（check_same_thread=False），多线程并发
    execute/commit 会互相破坏事务（别的线程的 commit 会把本线程未完成的
    事务提前提交），跨线程同时 execute 还可能抛递归游标 ProgrammingError。
    因此把锁纪律收敛到本层：所有公共读写方法都经此装饰器串行化，
    绕过 HTTP 层 db_lock 的调用方（如 TranslationService._save_all）也安全。
    RLock 允许方法内重入调用其他带锁方法（如 to_json_dict → get_all_meta）。
    """
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            if self._conn is None:
                self.connect()
            return method(self, *args, **kwargs)
    return wrapper


# 建表 SQL
_SCHEMA_SQL = """
-- 项目元数据
CREATE TABLE IF NOT EXISTS project_meta (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS name_review_cache (
    fingerprint TEXT PRIMARY KEY,
    result TEXT NOT NULL
);

-- 统计与明细分开，概览只读一行，不加载或重建审查索引。
CREATE TABLE IF NOT EXISTS name_scan_summary (
    id INTEGER PRIMARY KEY CHECK(id=1),
    version TEXT NOT NULL,
    dirty INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS name_scan_edits (
    row_key TEXT PRIMARY KEY,
    payload BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS name_scan_pages (
    seq INTEGER PRIMARY KEY,
    payload BLOB NOT NULL
);

-- 项目内人名提及策略（空行表示 auto；重新提取角色时不覆盖）
CREATE TABLE IF NOT EXISTS name_mention_policy (
    character_id INTEGER PRIMARY KEY,
    mode TEXT NOT NULL DEFAULT 'auto',
    identity_snapshot TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT ''
);

-- 项目内用户确认的同名角色组（主角色同样写一条 character_id = primary_id 的自指记录）
CREATE TABLE IF NOT EXISTS name_identity_member (
    character_id INTEGER PRIMARY KEY,
    primary_id INTEGER NOT NULL,
    identity_snapshot TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_name_identity_primary ON name_identity_member(primary_id);

-- 用户明确标记为“不同人”的同名组集合签名（成员集合变化时重新提示）
CREATE TABLE IF NOT EXISTS name_identity_distinct (
    display_name TEXT PRIMARY KEY,
    member_signature TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

-- 策略元信息（单行：并发修订号与规则版本开关 v3 / v2 / legacy）
CREATE TABLE IF NOT EXISTS name_policy_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    revision INTEGER NOT NULL DEFAULT 1,
    ruleset TEXT NOT NULL DEFAULT 'v3',
    ruleset_origin TEXT NOT NULL DEFAULT 'default',
    ruleset_revision INTEGER NOT NULL DEFAULT 1,
    lang_resource_version TEXT NOT NULL DEFAULT '',
    analyzer_version TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
INSERT OR IGNORE INTO name_policy_meta (id, revision, ruleset, updated_at) VALUES (1, 1, 'v3', '');

-- 人名数据准备主状态（单行：仅完整提交递增 generation，历史成功版本独立保留）
CREATE TABLE IF NOT EXISTS name_data_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    generation INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'unchecked',
    last_success_generation INTEGER NOT NULL DEFAULT 0,
    last_success_at TEXT NOT NULL DEFAULT '',
    last_error TEXT NOT NULL DEFAULT '',
    project_instance TEXT NOT NULL DEFAULT '',
    coverage_json TEXT NOT NULL DEFAULT '{}',
    issues_json TEXT NOT NULL DEFAULT '[]',
    stats_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT ''
);
INSERT OR IGNORE INTO name_data_state (id) VALUES (1);

-- 人名数据各组件就绪与输入摘要（characters / language / analysis / layers / review）
CREATE TABLE IF NOT EXISTS name_data_component (
    component TEXT PRIMARY KEY,
    version TEXT NOT NULL DEFAULT '',
    input_digest TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'unchecked',
    coverage_json TEXT NOT NULL DEFAULT '{}',
    issues_json TEXT NOT NULL DEFAULT '[]',
    stats_json TEXT NOT NULL DEFAULT '{}',
    generation INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT ''
);

-- 规则版本变更与系统升级独立事件表（与角色策略历史 name_policy_history 彻底解耦）
CREATE TABLE IF NOT EXISTS name_ruleset_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    before_ruleset TEXT NOT NULL DEFAULT '',
    after_ruleset TEXT NOT NULL DEFAULT '',
    before_origin TEXT NOT NULL DEFAULT '',
    after_origin TEXT NOT NULL DEFAULT '',
    ruleset_revision INTEGER NOT NULL DEFAULT 1,
    trigger TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    reverted_event_id INTEGER DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT ''
);

-- 翻译来源单元与多语言层映射（严格区分块语言标识大小写，保留非目标层只读数据）
CREATE TABLE IF NOT EXISTS tl_units (
    unit_key TEXT PRIMARY KEY,
    legacy_unit_key TEXT NOT NULL DEFAULT '',
    tl_file TEXT NOT NULL DEFAULT '',
    tl_language TEXT NOT NULL DEFAULT '',
    tl_identifier TEXT NOT NULL DEFAULT '',
    tl_block_type TEXT NOT NULL DEFAULT 'dialogue',
    tl_block_occ INTEGER NOT NULL DEFAULT 0,
    tl_seq INTEGER NOT NULL DEFAULT 0,
    source_file TEXT NOT NULL DEFAULT '',
    source_line INTEGER NOT NULL DEFAULT 0,
    label TEXT NOT NULL DEFAULT '',
    speaker TEXT NOT NULL DEFAULT '',
    original_text TEXT NOT NULL DEFAULT '',
    translated_text TEXT NOT NULL DEFAULT '',
    is_translated INTEGER NOT NULL DEFAULT 0,
    row_kind TEXT NOT NULL DEFAULT 'dialogue',
    row_id INTEGER DEFAULT 0,
    is_active_layer INTEGER NOT NULL DEFAULT 1,
    source_fingerprint TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tl_units_lang ON tl_units(tl_language);
CREATE INDEX IF NOT EXISTS idx_tl_units_ident ON tl_units(tl_language, tl_identifier, tl_seq);
CREATE INDEX IF NOT EXISTS idx_tl_units_active ON tl_units(is_active_layer);

-- 旧库行与模板物理单元的一对多来源关系与冲突状态（不覆盖原行）
CREATE TABLE IF NOT EXISTS tl_row_unit_links (
    row_kind TEXT NOT NULL,
    row_id INTEGER NOT NULL,
    unit_key TEXT NOT NULL,
    match_type TEXT NOT NULL DEFAULT 'exact',
    conflict_status TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (row_kind, row_id, unit_key)
);
CREATE INDEX IF NOT EXISTS idx_tl_row_links_unit ON tl_row_unit_links(unit_key);

-- 旧库混层整理归档批次（可逆恢复，普通重扫绝不写入）
CREATE TABLE IF NOT EXISTS tl_layer_archive_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_language TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'archived',
    digest TEXT NOT NULL DEFAULT '',
    summary_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT '',
    restored_at TEXT NOT NULL DEFAULT ''
);

-- 已归档的非活动层旧行完整快照（保留原 ID、模板、人工状态、忽略与关联引用）
CREATE TABLE IF NOT EXISTS tl_layer_archive (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    row_kind TEXT NOT NULL,
    original_row_id INTEGER NOT NULL,
    tl_language TEXT NOT NULL DEFAULT '',
    tl_unit_key TEXT NOT NULL DEFAULT '',
    row_json TEXT NOT NULL,
    refs_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tl_archive_batch ON tl_layer_archive(batch_id);
CREATE INDEX IF NOT EXISTS idx_tl_archive_orig ON tl_layer_archive(row_kind, original_row_id);

-- 源语言配置与自动识别快照（project / file / scene / row 作用域，按相对路径与稳定单元定位）
CREATE TABLE IF NOT EXISTS source_language_profiles (
    scope_type TEXT NOT NULL,
    scope_key TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'auto',
    detected_lang TEXT NOT NULL DEFAULT 'und',
    override_lang TEXT NOT NULL DEFAULT '',
    candidates_json TEXT NOT NULL DEFAULT '[]',
    evidence_json TEXT NOT NULL DEFAULT '[]',
    detector_version TEXT NOT NULL DEFAULT '',
    revision INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (scope_type, scope_key)
);

-- 角色定义与动态名引用来源（静态解析结果，不覆盖 characters 既有列）
CREATE TABLE IF NOT EXISTS character_name_sources (
    variable TEXT PRIMARY KEY,
    character_id INTEGER DEFAULT 0,
    def_file TEXT NOT NULL DEFAULT '',
    def_line INTEGER NOT NULL DEFAULT 0,
    name_kind TEXT NOT NULL DEFAULT '',
    name_source_var TEXT NOT NULL DEFAULT '',
    kind_ref TEXT NOT NULL DEFAULT '',
    candidates_json TEXT NOT NULL DEFAULT '[]',
    has_hidden_state INTEGER NOT NULL DEFAULT 0,
    has_player_input INTEGER NOT NULL DEFAULT 0,
    parse_completeness TEXT NOT NULL DEFAULT 'complete',
    player_input_state TEXT NOT NULL DEFAULT 'unknown',
    scope_conflict INTEGER NOT NULL DEFAULT 0,
    conflict_reason TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_char_name_src_var ON character_name_sources(name_source_var);

-- 按语种与词形维护的表面形式规则（共用动态拼写确认、独立短称译法、跨语种别名等）
CREATE TABLE IF NOT EXISTS name_surface_forms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    character_id INTEGER NOT NULL,
    lang TEXT NOT NULL DEFAULT 'und',
    surface_form TEXT NOT NULL,
    form_type TEXT NOT NULL DEFAULT 'alias',
    auto_link INTEGER NOT NULL DEFAULT 0,
    confirmed_source TEXT NOT NULL DEFAULT '',
    custom_cn_name TEXT NOT NULL DEFAULT '',
    identity_snapshot TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL DEFAULT '',
    UNIQUE (character_id, lang, surface_form, form_type)
);
CREATE INDEX IF NOT EXISTS idx_name_surface_form ON name_surface_forms(surface_form);

-- 策略变更快照历史（供带校验的安全撤销）
CREATE TABLE IF NOT EXISTS name_policy_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    revision INTEGER NOT NULL,
    action TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    before_snapshot TEXT NOT NULL DEFAULT '{}',
    after_snapshot TEXT NOT NULL DEFAULT '{}',
    char_snapshot TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT ''
);

-- 未知专名发现中被标为“非人名”的词（仅抑制发现提示，不影响后续正式录入的角色）
CREATE TABLE IF NOT EXISTS name_discovery_dismissed (
    norm_word TEXT PRIMARY KEY,
    word TEXT NOT NULL DEFAULT '',
    source_lang TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ''
);

-- 疑似新名的可撤销操作。仅记录本次创建的对象，已有术语不归此操作所有。
CREATE TABLE IF NOT EXISTS name_discovery_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    norm_word TEXT NOT NULL UNIQUE,
    word TEXT NOT NULL,
    kind TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    snapshot TEXT NOT NULL DEFAULT ''
);

-- 对话翻译
CREATE TABLE IF NOT EXISTS dialogues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT NOT NULL DEFAULT '',
    line_number INTEGER DEFAULT 0,
    label TEXT DEFAULT '',
    character TEXT DEFAULT '',
    original_text TEXT NOT NULL,
    translated_text TEXT DEFAULT '',
    is_translated INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_dialogues_label ON dialogues(label);
CREATE INDEX IF NOT EXISTS idx_dialogues_translated ON dialogues(is_translated);
CREATE INDEX IF NOT EXISTS idx_dialogues_character ON dialogues(character);
CREATE INDEX IF NOT EXISTS idx_dialogues_file ON dialogues(file_path);

-- UI 字符串翻译
CREATE TABLE IF NOT EXISTS ui_texts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT NOT NULL DEFAULT '',
    line_number INTEGER DEFAULT 0,
    label TEXT DEFAULT '',
    original_text TEXT NOT NULL,
    translated_text TEXT DEFAULT '',
    is_translated INTEGER DEFAULT 0,
    context_hint TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_ui_label ON ui_texts(label);
CREATE INDEX IF NOT EXISTS idx_ui_translated ON ui_texts(is_translated);
CREATE INDEX IF NOT EXISTS idx_ui_file ON ui_texts(file_path);

-- 角色表（合并 characters + char_dict + char_profiles）
-- 主键身份是 variable（Character() 变量名）；display_name 允许重复
-- （不同角色可故意同名，如两个 "Unknown"）
CREATE TABLE IF NOT EXISTS characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    variable TEXT DEFAULT '',
    display_name TEXT NOT NULL,
    cn_name TEXT DEFAULT '',
    lines_count INTEGER DEFAULT 0,
    profile_json TEXT DEFAULT '',
    is_placeholder INTEGER DEFAULT 0,
    created_at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_characters_display ON characters(display_name);
CREATE INDEX IF NOT EXISTS idx_characters_cn ON characters(cn_name);

-- 术语表
CREATE TABLE IF NOT EXISTS glossary (
    en_term TEXT PRIMARY KEY,
    cn_term TEXT DEFAULT '',
    term_type TEXT DEFAULT 'other',
    source TEXT DEFAULT '',
    created_at TEXT DEFAULT '',
    user_confirmed INTEGER NOT NULL DEFAULT 0,
    source_lang TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_glossary_type ON glossary(term_type);

-- 内嵌文本候选（AI 判断持久化：重开不丢，支持重判）
CREATE TABLE IF NOT EXISTS embedded_candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rel_file TEXT DEFAULT '',
    line INTEGER DEFAULT 0,
    col_start INTEGER DEFAULT 0,
    raw TEXT DEFAULT '',
    text TEXT DEFAULT '',
    kind TEXT DEFAULT '',
    hint TEXT DEFAULT '',
    confidence TEXT DEFAULT '',
    ai_keep INTEGER DEFAULT -1,
    ai_reason TEXT DEFAULT '',
    ai_danger INTEGER DEFAULT 0,
    ai_evidence TEXT DEFAULT '',
    apply_path TEXT DEFAULT '',
    table_only INTEGER NOT NULL DEFAULT 0,
    status TEXT DEFAULT 'pending',
    updated_at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_embedded_status ON embedded_candidates(status);

-- 判定历史（翻转审计链：灰区复核目标来源）
CREATE TABLE IF NOT EXISTS embedded_verdict_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    row_id INTEGER DEFAULT 0,
    ai_keep INTEGER DEFAULT -1,
    ai_reason TEXT DEFAULT '',
    stage TEXT DEFAULT '',
    created_at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_verdict_log_row ON embedded_verdict_log(row_id);

-- 版本更新后失效的旧译文（新版游戏中已不存在的原文）
CREATE TABLE IF NOT EXISTS obsolete_translations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT DEFAULT '',
    file_path TEXT DEFAULT '',
    character TEXT DEFAULT '',
    original_text TEXT NOT NULL,
    translated_text TEXT DEFAULT '',
    created_at TEXT DEFAULT ''
);

-- 批次解析失败（句数不匹配）的暂存批次，供翻译页分批人工核验
CREATE TABLE IF NOT EXISTS failed_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_type TEXT NOT NULL,
    items_json TEXT NOT NULL,
    error TEXT DEFAULT '',
    created_at TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_failed_batches_type ON failed_batches(content_type);

-- 版本更新时的模糊匹配复核（微改句子的旧译文待人工确认/审计）
CREATE TABLE IF NOT EXISTS update_review (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_kind TEXT DEFAULT '',
    target_id INTEGER DEFAULT 0,
    new_original TEXT DEFAULT '',
    old_original TEXT DEFAULT '',
    old_translation TEXT DEFAULT '',
    ratio REAL DEFAULT 0,
    status TEXT DEFAULT 'pending'
);
CREATE INDEX IF NOT EXISTS idx_update_review_status ON update_review(status);

-- 剧情图节点（派生数据，构建时全量重算）
CREATE TABLE IF NOT EXISTS story_nodes (
    label TEXT PRIMARY KEY,
    file_path TEXT DEFAULT '',
    line_start INTEGER DEFAULT 0,
    line_end INTEGER DEFAULT 0,
    speakers_json TEXT DEFAULT '[]',
    dialogue_count INTEGER DEFAULT 0,
    first_text TEXT DEFAULT '',
    first_text_cn TEXT DEFAULT '',
    is_entry INTEGER DEFAULT 0,
    has_return INTEGER DEFAULT 0,
    is_terminal INTEGER DEFAULT 0,
    thumb_file TEXT DEFAULT ''
);

-- 剧情图边（target 为 NULL 表示动态跳转未决）
CREATE TABLE IF NOT EXISTS story_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT DEFAULT '',
    target TEXT,
    kind TEXT DEFAULT 'jump',
    branch TEXT DEFAULT '',
    text TEXT DEFAULT '',
    text_cn TEXT DEFAULT '',
    expr TEXT DEFAULT '',
    line INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_story_edges_source ON story_edges(source);
CREATE INDEX IF NOT EXISTS idx_story_edges_target ON story_edges(target);

-- 人物关系（source=ai 随重算替换；source=manual 人工编辑保留）
CREATE TABLE IF NOT EXISTS char_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_var TEXT DEFAULT '',
    target_var TEXT DEFAULT '',
    relation TEXT DEFAULT '',
    category TEXT DEFAULT 'other',
    polarity TEXT DEFAULT '',
    description TEXT DEFAULT '',
    cooccurrence INTEGER DEFAULT 0,
    source TEXT DEFAULT 'ai',
    updated_at TEXT DEFAULT ''
);

-- 角色立绘（派生数据，随剧情图构建重算）
CREATE TABLE IF NOT EXISTS char_avatars (
    variable TEXT PRIMARY KEY,
    image_path TEXT DEFAULT '',
    source TEXT DEFAULT 'auto'
);

-- 剧情场景（label 链聚合的故事段落，派生数据，构建时全量重算）
CREATE TABLE IF NOT EXISTS story_scenes (
    scene_id TEXT PRIMARY KEY,
    title TEXT DEFAULT '',
    summary TEXT DEFAULT '',
    labels_json TEXT DEFAULT '[]',
    speakers_json TEXT DEFAULT '[]',
    first_text TEXT DEFAULT '',
    first_text_cn TEXT DEFAULT '',
    dialogue_count INTEGER DEFAULT 0,
    translated_count INTEGER DEFAULT 0,
    thumb_file TEXT DEFAULT '',
    thumbs_json TEXT DEFAULT '[]',
    is_entry INTEGER DEFAULT 0,
    is_ending INTEGER DEFAULT 0,
    is_return INTEGER DEFAULT 0,
    file_path TEXT DEFAULT '',
    line_start INTEGER DEFAULT 0
);

-- 用户手动选择的缩略图/头像（重建不清除；未选择的场景无行）
CREATE TABLE IF NOT EXISTS scene_thumbs_pref (
    scene_id TEXT PRIMARY KEY,
    thumb_file TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS char_avatar_pref (
    variable TEXT PRIMARY KEY,
    image_path TEXT DEFAULT ''
);

-- 剧情场景间边（texts_json/texts_cn_json 为选项文本列表）
CREATE TABLE IF NOT EXISTS story_scene_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT DEFAULT '',
    target TEXT DEFAULT '',
    texts_json TEXT DEFAULT '[]',
    texts_cn_json TEXT DEFAULT '[]',
    branch TEXT DEFAULT '',
    has_call INTEGER DEFAULT 0,
    unresolved INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_scene_edges_source ON story_scene_edges(source);
"""


class Base:
    """连接管理、schema 与迁移、项目元数据"""

    def __init__(self, db_path: str):
        import uuid
        self.db_path = Path(db_path)
        # 未配置模型的旧项目可能没有持久 ID。修订票据只在本次打开的库实例中有效。
        self.quality_session = uuid.uuid4().hex
        self._conn: Optional[sqlite3.Connection] = None
        # 实例级可重入锁：串行化对共享连接的一切读写（含事务），
        # 所有经 @_auto_reconnect 的公共方法、connect/close/_transaction 都持有它
        self._lock = _TrackedRLock()
        # 单飞构建锁：避免多并发页面请求重复全表扫描（不持有 DB 连接锁，不阻塞读写）
        self._review_build_lock = threading.Lock()
        self._review_save_lock = threading.Lock()
        self._role_report_lock = threading.Lock()
        self._role_report_cache = None
        self._detected_lang_cache = None

    def connect(self):
        """连接数据库，启用 WAL 模式，创建表结构"""
        with self._lock:
            if self._conn is not None:
                return
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            try:
                self._conn.row_factory = sqlite3.Row
                self._conn.execute("PRAGMA journal_mode=WAL")
                self._conn.execute("PRAGMA synchronous=NORMAL")
                self._conn.execute("PRAGMA cache_size=-64000")
                # executescript 隐式提交已有事务，因此 BEGIN 必须在脚本内。
                self._conn.executescript("BEGIN IMMEDIATE;\n" + _SCHEMA_SQL)
                self._recover_characters_migration()
                self._migrate_characters_unique()
                self._migrate_columns()
                self._install_name_templates()
                self._migrate_embedded_apply_path()
                self._conn.commit()
            except BaseException:
                # 关闭连接会回滚仍未提交的 DDL 和数据写入。
                self.close()
                raise

    def _migrate_columns(self):
        """给已有表补上缺失的列（兼容旧数据库）"""
        for table, col, col_def in [
            ('dialogues', 'ignored_binding', "TEXT NOT NULL DEFAULT ''"),
            ('ui_texts', 'ignored_binding', "TEXT NOT NULL DEFAULT ''"),
            ('dialogues', 'name_reviewed', 'INTEGER NOT NULL DEFAULT 0'),
            ('ui_texts', 'name_reviewed', 'INTEGER NOT NULL DEFAULT 0'),
            ('characters', 'keep_original', "INTEGER NOT NULL DEFAULT 0"),
            ('dialogues', 'original_template', "TEXT DEFAULT ''"),
            ('dialogues', 'translated_template', "TEXT DEFAULT ''"),
            ('ui_texts', 'original_template', "TEXT DEFAULT ''"),
            ('ui_texts', 'translated_template', "TEXT DEFAULT ''"),
            ('dialogues', 'label', "TEXT DEFAULT ''"),
            ('ui_texts', 'label', "TEXT DEFAULT ''"),
            ('glossary', 'user_confirmed', 'INTEGER NOT NULL DEFAULT 0'),
            ('ui_texts', 'context_hint', "TEXT DEFAULT ''"),
            ('embedded_candidates', 'only_nondisplay', 'INTEGER NOT NULL DEFAULT 0'),
            ('embedded_candidates', 'context_hash', "TEXT NOT NULL DEFAULT ''"),
            ('embedded_candidates', 'present', 'INTEGER NOT NULL DEFAULT 1'),
            ('embedded_candidates', 'extra_columns', "TEXT DEFAULT '[]'"),
            ('embedded_candidates', 'ai_danger', "INTEGER DEFAULT 0"),
            ('embedded_candidates', 'ai_evidence', "TEXT DEFAULT ''"),
            ('embedded_candidates', 'apply_path', "TEXT DEFAULT ''"),
            ('embedded_candidates', 'table_only', 'INTEGER NOT NULL DEFAULT 0'),
            ('embedded_candidates', 'ai_cache_tier', "TEXT NOT NULL DEFAULT ''"),
            ('embedded_candidates', 'ai_model_id', "TEXT NOT NULL DEFAULT ''"),
            ('embedded_candidates', 'ai_prompt_version', "TEXT NOT NULL DEFAULT ''"),
            ('embedded_candidates', 'ai_algo_version', "TEXT NOT NULL DEFAULT ''"),
            ('embedded_candidates', 'ai_review_stage', "TEXT NOT NULL DEFAULT ''"),
            ('embedded_candidates', 'ai_reviewed_at', "TEXT NOT NULL DEFAULT ''"),
            ('story_nodes', 'first_text_cn', "TEXT DEFAULT ''"),
            ('story_edges', 'text_cn', "TEXT DEFAULT ''"),
            ('char_relations', 'category', "TEXT DEFAULT 'other'"),
            ('char_relations', 'polarity', "TEXT DEFAULT ''"),
            ('characters', 'faction', "TEXT DEFAULT ''"),
            ('characters', 'is_dynamic', "INTEGER DEFAULT 0"),
            ('characters', 'aliases', "TEXT DEFAULT '[]'"),
            ('story_scenes', 'thumbs_json', "TEXT DEFAULT '[]'"),
            ('char_avatars', 'candidates_json', "TEXT DEFAULT '[]'"),
            ('dialogues', 'tl_language', "TEXT NOT NULL DEFAULT ''"),
            ('dialogues', 'tl_identifier', "TEXT NOT NULL DEFAULT ''"),
            ('dialogues', 'tl_seq', 'INTEGER NOT NULL DEFAULT 0'),
            ('dialogues', 'tl_file', "TEXT NOT NULL DEFAULT ''"),
            ('dialogues', 'tl_block_occ', 'INTEGER NOT NULL DEFAULT 0'),
            ('dialogues', 'tl_block_type', "TEXT NOT NULL DEFAULT ''"),
            ('dialogues', 'tl_unit_key', "TEXT NOT NULL DEFAULT ''"),
            ('ui_texts', 'tl_language', "TEXT NOT NULL DEFAULT ''"),
            ('ui_texts', 'tl_identifier', "TEXT NOT NULL DEFAULT ''"),
            ('ui_texts', 'tl_seq', 'INTEGER NOT NULL DEFAULT 0'),
            ('ui_texts', 'tl_file', "TEXT NOT NULL DEFAULT ''"),
            ('ui_texts', 'tl_block_occ', 'INTEGER NOT NULL DEFAULT 0'),
            ('ui_texts', 'tl_block_type', "TEXT NOT NULL DEFAULT ''"),
            ('ui_texts', 'tl_unit_key', "TEXT NOT NULL DEFAULT ''"),
            ('obsolete_translations', 'tl_language', "TEXT NOT NULL DEFAULT ''"),
            ('obsolete_translations', 'name_binding', "TEXT NOT NULL DEFAULT ''"),
            ('obsolete_translations', 'tl_unit_key', "TEXT NOT NULL DEFAULT ''"),
            ('update_review', 'expected_translation', "TEXT NOT NULL DEFAULT ''"),
            ('update_review', 'expected_binding', "TEXT NOT NULL DEFAULT ''"),
            ('tl_units', 'legacy_unit_key', "TEXT NOT NULL DEFAULT ''"),
            ('tl_units', 'tl_block_occ', 'INTEGER NOT NULL DEFAULT 0'),
            ('name_policy_meta', 'ruleset_origin', "TEXT NOT NULL DEFAULT ''"),
            ('name_policy_meta', 'ruleset_revision', 'INTEGER NOT NULL DEFAULT 1'),
            ('name_policy_meta', 'lang_resource_version', "TEXT NOT NULL DEFAULT ''"),
            ('name_policy_meta', 'analyzer_version', "TEXT NOT NULL DEFAULT ''"),
            ('character_name_sources', 'parse_completeness', "TEXT NOT NULL DEFAULT 'complete'"),
            ('character_name_sources', 'player_input_state', "TEXT NOT NULL DEFAULT 'unknown'"),
            ('character_name_sources', 'scope_conflict', 'INTEGER NOT NULL DEFAULT 0'),
            ('character_name_sources', 'conflict_reason', "TEXT NOT NULL DEFAULT ''"),
            ('glossary', 'source_lang', "TEXT NOT NULL DEFAULT ''"),
            ('name_discovery_dismissed', 'source_lang', "TEXT NOT NULL DEFAULT ''"),
        ]:
            existing = {r[1] for r in self._conn.execute(f"PRAGMA table_info({table})").fetchall()}
            if col not in existing:
                self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")
                if (table, col) == ('update_review', 'expected_translation'):
                    # 旧版只把这些译文存入复核表。以首次加列为界，与 DDL 同事务迁移一次。
                    self._archive_legacy_reviews_conn(self._conn)

    @staticmethod
    def _archive_legacy_reviews_conn(conn, review_id: int | None = None) -> None:
        """旧建议没有可靠的原单元，保留空定位供查阅。恢复旧层时仅迁移刚还原的建议。"""
        sql = """
            INSERT INTO obsolete_translations (kind, original_text, translated_text, created_at)
            SELECT target_kind, COALESCE(old_original, ''), old_translation,
                   strftime('%Y-%m-%dT%H:%M:%f', 'now', 'localtime')
            FROM update_review
            WHERE status='pending' AND target_kind IN ('dialogue', 'ui')
              AND trim(old_translation)<>''
        """
        if review_id is None:
            conn.execute(sql + ' ORDER BY id')
        else:
            conn.execute(sql + ' AND id=?', (review_id,))

    def _migrate_embedded_apply_path(self):
        """旧库 marked 行的 apply_path='' 归一为 'table'

        apply_selection 的 _path_of 本就默认 '' → table，但
        get_table_marked_embedded 只查 apply_path='table'，'' 行
        的译文条目因此从未生成。归一后 get_marked_embedded
        （apply_path != 'table'）即 wrap-only。"""
        self._conn.execute(
            "UPDATE embedded_candidates SET apply_path='table' "
            "WHERE status='marked' AND (apply_path IS NULL OR apply_path='')"
        )

    def _recover_characters_migration(self):
        """恢复旧版留下的迁移表，遇到冲突时保留两张表。"""
        conn = self._conn
        staging = conn.execute("PRAGMA table_info(characters_mig)").fetchall()
        if not staging:
            return
        if not conn.execute("SELECT 1 FROM characters_mig LIMIT 1").fetchone():
            conn.execute("DROP TABLE characters_mig")
            return

        main_columns = {row['name'] for row in conn.execute("PRAGMA table_info(characters)")}
        staging_columns = {row['name'] for row in staging}
        if not {'id', 'variable', 'display_name', 'cn_name'} <= staging_columns:
            raise sqlite3.DatabaseError("无法恢复角色表：characters_mig 缺少必要字段")
        if not conn.execute("SELECT 1 FROM characters LIMIT 1").fetchone():
            conn.execute("DROP TABLE characters")
            self._promote_characters_migration()
            return
        if staging_columns <= main_columns:
            columns = ', '.join(
                self._quote_identifier(row['name']) + ' COLLATE BINARY' for row in staging
            )
            # 原表含有迁移表的每一行时，原表还可能保存额外字段或更新后的新增行。
            if not conn.execute(
                f"SELECT {columns} FROM characters_mig "
                f"EXCEPT SELECT {columns} FROM characters LIMIT 1"
            ).fetchone():
                conn.execute("DROP TABLE characters_mig")
                return
        raise sqlite3.DatabaseError("无法恢复角色表：characters 与 characters_mig 数据冲突")

    @staticmethod
    def _quote_identifier(name: str) -> str:
        return '"' + name.replace('"', '""') + '"'

    def _promote_characters_migration(self):
        conn = self._conn
        conn.execute("ALTER TABLE characters_mig RENAME TO characters")
        conn.execute("CREATE INDEX idx_characters_display ON characters(display_name)")
        conn.execute("CREATE INDEX idx_characters_cn ON characters(cn_name)")

    def _migrate_characters_unique(self):
        """拆除旧库 characters.display_name 的 UNIQUE 约束

        同名不同角色（如两个 "Unknown"）需要并存，旧约束会导致
        按变量名插入同名角色时报错。SQLite 不能直接删约束，重建表。
        """
        conn = self._conn
        for index in conn.execute("PRAGMA index_list(characters)"):
            if index['origin'] != 'u':
                continue
            index_name = self._quote_identifier(index['name'])
            columns = [row['name'] for row in conn.execute(f"PRAGMA index_info({index_name})")]
            if columns == ['display_name']:
                break
        else:
            return
        names, definitions = [], []
        for column in conn.execute("PRAGMA table_info(characters)"):
            name = self._quote_identifier(column['name'])
            names.append(name)
            if column['name'] == 'id':
                definitions.append(f"{name} INTEGER PRIMARY KEY AUTOINCREMENT")
                continue
            parts = [name]
            if column['type']:
                parts.append(self._quote_identifier(column['type']))
            if column['notnull']:
                parts.append("NOT NULL")
            if column['dflt_value'] is not None:
                parts.append(f"DEFAULT ({column['dflt_value']})")
            definitions.append(' '.join(parts))

        conn.execute(f"CREATE TABLE characters_mig ({', '.join(definitions)})")
        columns = ', '.join(names)
        conn.execute(f"INSERT INTO characters_mig ({columns}) SELECT {columns} FROM characters")
        # 保留自增上限，避免重新使用仍可能被旧人工关联引用的 ID。
        conn.execute("DELETE FROM sqlite_sequence WHERE name='characters_mig'")
        conn.execute(
            "INSERT INTO sqlite_sequence(name, seq) "
            "SELECT 'characters_mig', seq FROM sqlite_sequence WHERE name='characters'"
        )
        conn.execute("DROP TABLE characters")
        self._promote_characters_migration()

    def close(self):
        with self._lock:
            if self._conn:
                self._conn.close()
                self._review_index = None
                self._role_report_cache = None
                self._detected_lang_cache = None
                self._conn = None

    @_auto_reconnect
    def checkpoint_wal(self):
        """备份 db 文件前调用：把 WAL 内容并入库文件并截断"""
        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    @property
    def connected(self) -> bool:
        return self._conn is not None

    @contextmanager
    def _transaction(self):
        assert self._conn, "数据库未连接"
        # 事务全程持锁（RLock，调用方方法已持锁时可重入）：
        # 防止其他线程的 execute+commit 穿插进来把未完成的事务提前提交
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    @contextmanager
    def exclusive_transaction(self):
        """单库独占写事务入口：统一负责 BEGIN IMMEDIATE、一次 commit 与失败 rollback。

        禁止在已有活动事务内嵌套调用，内层辅助函数必须仅接收 conn 且禁止自行 commit/rollback。
        """
        with self._lock:
            if self._conn is None:
                self.connect()
            if self._conn.in_transaction:
                raise RuntimeError('禁止在活动事务内嵌套启动 exclusive_transaction')
            self._conn.execute('BEGIN IMMEDIATE')
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                if self._conn is not None and self._conn.in_transaction:
                    self._conn.rollback()
                raise

    @staticmethod
    def _set_meta_conn(conn, key: str, value: str):
        """无提交的事务内元数据写入辅助函数。"""
        conn.execute(
            "INSERT OR REPLACE INTO project_meta (key, value) VALUES (?, ?)",
            (key, value),
        )

    # ========== 项目元数据 ==========

    @_auto_reconnect
    def get_meta(self, key: str, default: str = "") -> str:
        row = self._conn.execute(
            "SELECT value FROM project_meta WHERE key=?", (key,)
        ).fetchone()
        return row["value"] if row else default

    @_auto_reconnect
    def set_meta(self, key: str, value: str):
        self._conn.execute(
            "INSERT OR REPLACE INTO project_meta (key, value) VALUES (?, ?)",
            (key, value)
        )
        self._conn.commit()

    @_auto_reconnect
    def set_meta_many(self, values: dict[str, str]):
        """关联的多个键一并提交，避免当前版本与历史记录不一致。"""
        with self._transaction() as conn:
            conn.executemany("INSERT OR REPLACE INTO project_meta (key, value) VALUES (?, ?)",
                             values.items())

    @_auto_reconnect
    def style_guide_snapshot(self) -> dict:
        rows = dict(self._conn.execute(
            "SELECT key, value FROM project_meta WHERE key IN ('style_guide', 'style_revision')"))
        return {'style_guide': rows.get('style_guide', ''), 'revision': int(rows.get('style_revision', 0))}

    def save_style_guide(self, text: str, expected: int) -> int | None:
        with self.exclusive_transaction() as conn:
            if self.style_guide_snapshot()['revision'] != expected:
                return None
            self._set_meta_conn(conn, 'style_guide', text)
            self._set_meta_conn(conn, 'style_revision', str(expected + 1))
        return expected + 1

    @_auto_reconnect
    def get_all_meta(self) -> dict:
        rows = self._conn.execute("SELECT key, value FROM project_meta").fetchall()
        return {row["key"]: row["value"] for row in rows}
