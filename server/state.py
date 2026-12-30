"""Application resources shared by explicitly scoped project runtimes."""
import asyncio
import logging
import os
import shutil
import sys
import tempfile
import threading
from collections import deque
from collections.abc import Callable
from contextlib import asynccontextmanager, contextmanager
from contextvars import copy_context
from functools import partial
from pathlib import Path

from .diagnostics import safe_value as _api_json_safe, record_call
from .scheduler import ProjectRuntime


class _RingBufferHandler(logging.Handler):
    """把 TranslationLogger 的日志写入内存环形缓冲（供 /api/logs 读取）"""

    def __init__(self, buffer: deque):
        super().__init__(level=logging.INFO)
        self._buffer = buffer

    def emit(self, record: logging.LogRecord):
        from datetime import datetime
        from uuid import uuid4

        from logger import redact

        try:
            name = record.name  # renpy_translator.<panel>
            panel = name.split('.', 1)[1] if '.' in name else ''
            stamp = datetime.fromtimestamp(record.created).astimezone()
            self._buffer.append({
                # 同一调用链、同一毫秒也可能重复写入，不能用 trace_id 或消息作为事件标识。
                'id': uuid4().hex,
                'ts': stamp.isoformat(timespec='milliseconds'),
                'time': stamp.strftime('%H:%M:%S'),
                'level': record.levelname,
                'panel': panel,
                'message': redact(record.getMessage()),
            })
        except Exception:
            pass


def _identical_files(src: Path, dst: Path) -> bool:
    """不依赖时间戳或缓存，逐块确认副本内容。"""
    if src.stat().st_size != dst.stat().st_size:
        return False
    with src.open('rb') as left, dst.open('rb') as right:
        while True:
            chunk = left.read(1024 * 1024)
            if chunk != right.read(1024 * 1024):
                return False
            if not chunk:
                return True


def _copy_tree(src: Path, dst: Path) -> None:
    """迁移提交前保留所有源文件，复制不完整时中止切换。"""
    def copy_checked(source, target):
        shutil.copy2(source, target)
        if not _identical_files(Path(source), Path(target)):
            raise OSError('迁移文件校验失败')
        return target

    if src.is_symlink() or src.is_junction():
        raise OSError('不能迁移指向其他目录的数据子目录')
    shutil.copytree(src, dst, symlinks=True, copy_function=copy_checked)


def _remove_copy(src: Path, dst: Path) -> bool:
    """仅删除拥有独立、相同副本的文件。无法确认时保留原件。"""
    if src.is_symlink() or dst.is_symlink() or not src.is_file() or not dst.is_file():
        return False
    if src.resolve() != src or dst.resolve() != dst or src.samefile(dst) or not _identical_files(src, dst):
        return False
    src.unlink()
    return True


def _prune_tree(src: Path, dst: Path) -> list[str]:
    """切换成功后逐个核对并清理旧文件，留下占用或有变化的文件。"""
    leftover = []
    for root, _, files in os.walk(src, topdown=False):
        directory = Path(root)
        for name in files:
            file = directory / name
            rel = file.relative_to(src)
            try:
                if _remove_copy(file, dst / rel):
                    continue
            except OSError:
                pass
            leftover.append(str(rel))
        try:
            directory.rmdir()
        except OSError:
            pass
    return leftover


class _ScheduledProject(ProjectRuntime):
    """冻结后台请求时也使用调度项目，避免委托给前台会话而记错项目。"""

    def require_model_ready(self):
        """按定时任务项目校验旧版关联配置，保留全局激活配置优先级。"""
        return self._base.require_model_ready(self.db)

    def build_frozen_translator(self, cfg=None):
        return self._base.build_frozen_translator(cfg, project=self.current_project, db=self.db)


class AppState:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.move_service_port = None
        src = self.root / 'src'
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))

        from .appdb import AppDatabase
        from .jobs import EventBus, JobRegistry
        # 核心模块（src/ 在 sys.path 上）
        from config_manager import ConfigManager
        from logger import TranslationLogger
        from project_manager import ProjectManager
        from sdk_manager import SDKManager

        db_path = self.root / 'data' / 'app.db'
        existing = db_path.exists() or any((self.root / 'projects').glob('*/project.db')) or any(
            (self.root / 'config').glob('*.json'))
        from .quota import QuotaService
        self.quota = QuotaService(self.root)
        self.app_db = AppDatabase(db_path)
        if not self.app_db.get_setting('setup_origin'):
            self.app_db.set_setting('setup_origin', 'existing' if existing else 'new')
        self.bus = EventBus()
        self.jobs = JobRegistry(self.app_db, self.bus, lambda: '',
                                lambda name: os.path.normcase(self.project_manager.project_dir(name)))
        self.config_manager = ConfigManager(str(self.root / 'config'))
        self._config_lock = threading.RLock()
        self._price_generations: dict[str, int] = {}
        self._load_global_prompts()
        from .workspaces import Workspaces
        self.workspaces = Workspaces(self)
        self.project_manager = ProjectManager()
        self.sdk_manager = SDKManager()
        days = self.app_db.get_setting('log_retention_days', '30')
        self.logger = TranslationLogger(root=self.root, retention_days=(
            int(days) if days.isdecimal() and len(days) <= 4 and 1 <= int(days) <= 3650 else 30))
        self.log_buffer = deque(maxlen=500)
        handler = _RingBufferHandler(self.log_buffer)
        handler.setFormatter(logging.Formatter())
        self.logger._logger.addHandler(handler)
        # LLM 调用轨迹（结构化）：轨迹面板数据源，与 log_buffer（文本日志）分开
        self.api_log_error = ''

        # Serializes application settings only. Project locks belong to Workspaces.
        self._settings_lock = asyncio.Lock()
        self._relocation_lock = asyncio.Lock()
        self.interrupted_count = 0    # 启动时标记的中断任务数（前端汇总提示用）
        self._sched_task = None       # 定时任务调度循环（startup 创建）
        self._scheduled_runtimes = {}  # 定时任务项目运行时（job_id → ProjectRuntime，终态释放）
        from services.name_readiness import NamePreparationCoordinator
        self.name_prep = NamePreparationCoordinator()

        # 临时文件统一进数据根/temp（系统 TEMP 删除失败会撑爆），
        # 并通过 tempfile.tempdir 覆盖所有 stdlib 临时文件落点
        self.temp_dir = Path(self.root) / 'temp'
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        tempfile.tempdir = str(self.temp_dir)

    # ---- 生命周期 ----

    async def startup(self):
        loop = asyncio.get_event_loop()
        # 清空上次会话残留的临时文件（崩溃/强杀时删除失败的兜底）
        await loop.run_in_executor(None, self._clean_temp)
        # 上次迁移时被占用而留下的旧目录文件（迁移后自动重启时走到这里）
        await loop.run_in_executor(None, self._run_pending_cleanup)
        # 上次退出时未结束的任务 → interrupted（终态，仅作历史记录；
        # 计数透给前端做一次性汇总提示，不逐条弹窗）
        from .project_delete import recover_project_deletions
        await self.run_sync(recover_project_deletions, self.app_db, self.project_manager)
        n = await loop.run_in_executor(None, self.app_db.mark_interrupted)
        self.interrupted_count = n
        if n:
            self.logger.info(f'检测到 {n} 个被中断的任务（上次服务退出时未结束）')
        # 轨迹迁移：一次性把旧 jsonl 侧车导入 app.db（历史不丢）
        await loop.run_in_executor(None, self._import_legacy_api_jsonl)
        # SDK 不在启动时预装：创建/更新/导出项目时按游戏引擎版本精确取用，
        # 缺失的版本在任务内自动下载（见 server/sdk_download.ensure_sdk）

        # 定时任务调度循环（30s 一扫；取消即停）
        async def _schedule_loop():
            while True:
                await asyncio.sleep(30)
                try:
                    from .scheduler import schedule_tick
                    await schedule_tick(self)
                except Exception as e:  # noqa: BLE001 — 单次扫描失败不退出循环
                    self.logger.error(f'定时任务扫描失败: {e}')

        self._sched_task = asyncio.get_event_loop().create_task(_schedule_loop())

    def retire_config_prices(self, name: str):
        """配置写锁内调用。旧任务即使在同名配置重建后才发送，也不能借用新价。"""
        self.app_db.retire_usage_prices(name)
        self._price_generations[name] = self._price_generations.get(name, 0) + 1

    def price_reader(self, name: str, provider: str, api_base: str, *, config_id=None, api_key=None):
        """发送时重读原配置的价格。凭据或配置身份变化时返回空，禁止旧快照借用新价。"""
        generation = self._price_generations.get(name, 0)

        def snapshot(config: str, model: str):
            with self._config_lock:
                if config != name or self._price_generations.get(name, 0) != generation:
                    return {}
                current = self.config_manager.get_config_by_name(name)
                if (not current or (current.provider, current.api_base) != (provider, api_base)
                        or (config_id is not None and current.config_id != config_id)
                        or (api_key is not None and current.api_key != api_key)):
                    return {}
                return self.app_db.usage_snapshot(config, model)

        return snapshot

    def _build_translation_config(self, cfg, project=None, db=None):
        from .errors import ApiError
        from translator import TranslationConfig
        if db is None:
            db = getattr(self, 'db', None)
        identity = 'none'
        generation = None
        bound = ''
        binding_revision = 0
        if db is not None:
            identity = db.get_meta('translation_project_id')
            generation = int(db.get_meta('workspace_generation') or 0)
            bound = db.get_meta('model_config_id')
            binding_revision = int(db.get_meta('model_binding_revision') or 0)
            local = db is getattr(self, 'db', None) and getattr(self, 'workspace_id', '')
            if (not identity or generation < 1 or
                    (local and (identity, generation) != (self.workspace_id, self.generation))):
                raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请重新打开')
        with self._config_lock:
            # 先固定持久撤销代次，再核对磁盘配置。并发撤销只会令快照过期。
            revision = self.quota.revision(cfg.name)
            current = self.config_manager.get_config_by_name(cfg.name)
            if current != cfg or (bound and current.config_id != bound):
                raise ApiError(409, 'SCOPE_CHANGED', '模型配置已变化，请刷新后重新选择')
            return TranslationConfig(
                api_base=current.api_base, api_key=current.api_key,
                model=current.model, provider=current.provider,
                temperature=current.temperature, max_tokens=current.max_tokens,
                max_context=current.max_context, thinking=current.thinking,
                explicit_cache=current.explicit_cache, config_name=current.name,
                config_id=current.config_id, binding_revision=binding_revision,
                usage_project_id=identity, usage_generation=generation,
                quota=self.quota, quota_revision=revision,
                usage_snapshot=self.price_reader(current.name, current.provider, current.api_base,
                                                 config_id=current.config_id, api_key=current.api_key),
                cache_project=project if project is not None else getattr(self, 'current_project', ''),
            )

    def require_model_ready(self, db=None):
        """校验当前模型配置是否具备合法的上下文窗口与最大输出长度。"""
        from config_manager import check_model_config_ready
        from .errors import ApiError
        cfg = self._current_model_config(db)
        if cfg is None:
            raise ApiError(409, 'NO_TRANSLATOR', '请先配置并激活模型')
        ok, err = check_model_config_ready(cfg)
        if not ok:
            raise ApiError(400, 'MODEL_CONFIG_INCOMPLETE', err)
        return cfg

    def build_frozen_translator(self, cfg=None, *, project=None, db=None):
        """为即将启动的后台任务冻结独立的翻译器快照，任务运行期间切换模型配置不影响在途请求。"""
        from translator import AITranslator
        from .model_admission import check_selection
        check_selection(self)
        cfg = cfg or self.require_model_ready(db)
        frozen = self._build_translation_config(cfg, project, db)
        check_selection(self, frozen)
        translator = AITranslator(frozen)
        translator.api_log_callback = self._on_api_log
        return translator, cfg

    def project_runtime(self, name: str):
        """为指定项目构建独立执行上下文（定时任务用）。

        打开项目库 + 按全局激活配置新建翻译器/翻译服务；返回可鸭子
        替代 AppState 的 ProjectRuntime，用完 close() 释放资源。
        无该项目 / 无模型配置时 translator 为 None（任务体自查报错）。
        """
        db = self.project_manager.open_project(name)
        if db is None:
            return None
        runtime = _ScheduledProject(self, name, db, None, None)
        try:
            cfg = self._current_model_config(db)
            self._migrate_project_context_lines(db, cfg)
            if cfg:
                from translator import AITranslator
                runtime.translator = AITranslator(self._build_translation_config(cfg, name, db))
                runtime.translator.api_log_callback = self._on_api_log
                from translation_service import TranslationService
                runtime.translation_service = TranslationService(
                    translator=runtime.translator, db=db, logger=self.logger,
                    max_context_tokens=getattr(cfg, 'max_context', None),
                    max_tokens=getattr(cfg, 'max_tokens', None))
                runtime.translation_service.config_provider = self._make_config_provider(db)
            return runtime
        except BaseException:
            runtime.close()
            raise

    def _clean_temp(self):
        """清空临时目录内容（保留目录本身；占用中的文件跳过）"""
        for item in self.temp_dir.iterdir():
            try:
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
            except OSError:
                pass

    async def shutdown(self):
        loop = asyncio.get_event_loop()
        # 先停调度循环（不再触发新任务）
        sched = getattr(self, '_sched_task', None)
        if sched is not None:
            sched.cancel()
        # 先取消所有未完成任务并等其退出，再关库（否则任务收尾写库撞关库）
        for rec in self.app_db.list_jobs(active_only=True):
            self.jobs.cancel(rec['id'], immediate=True)
        # 长命引擎子进程（渲染沙盒 / SDK translate 的 renpy.exe）不随
        # 服务退出：detached 模式收尾走 os._exit，Windows 下不连带杀子
        # 进程——主动杀进程树，顺带让卡在 communicate(timeout)/轮询里的
        # 任务立即返回，下面的等待才收得拢
        from proc_registry import kill_all as kill_child_procs
        try:
            await loop.run_in_executor(None, kill_child_procs)
        except Exception as e:
            self.logger.warning(f'关停清理子进程失败: {e}')
        for _ in range(100):  # 最多等 10s
            active = [self.jobs.get(r['id'])
                      for r in self.app_db.list_jobs(active_only=True)]
            if all(j is None or j.done for j in active):
                break
            await asyncio.sleep(0.1)
        # 超时兜底：仍未退出的任务直接标终态，不留 running 僵尸
        # （任务收尾写库已被 registry._finalize 防御，这里覆盖其失败窗口）
        leftover = self.app_db.list_jobs(active_only=True)
        for rec in leftover:
            try:
                self.app_db.update_job(rec['id'], status='interrupted')
            except Exception as e:
                self.logger.warning(f'关停兜底标记任务失败: {rec["id"]} - {e}')
        if leftover:
            self.logger.warning(
                f'关停等待超时，{len(leftover)} 个任务被标记为 interrupted')
        if hasattr(self, 'workspaces'):
            await self.workspaces.stop()
        if hasattr(self, 'name_prep') and self.name_prep is not None:
            try:
                await loop.run_in_executor(None, self.name_prep.shutdown)
            except Exception as e:
                self.logger.warning(f'关停人名准备协调器失败: {e}')
        await loop.run_in_executor(None, self.quota.close)
        await loop.run_in_executor(None, self.app_db.close)

    @staticmethod
    def _prompts_config_path() -> Path:
        from rt_home import home
        return home() / 'config' / 'prompts.json'

    def _load_global_prompts(self):
        """启动/保存后载入全局提示词覆盖（home()/config/prompts.json）"""
        import prompt_store
        prompt_store.load_global(self._prompts_config_path())

    def save_global_prompts(self, overrides: dict):
        """写全局提示词覆盖并热生效（阻塞，调用方 run_sync）"""
        import prompt_store
        from prompt_history import save_file
        save_file(self._prompts_config_path(), overrides)
        prompt_store.set_global_overrides(overrides)

    def _close_session_services(self):
        """关闭项目会话内持有线程池的服务（翻译服务 + 人名服务缓存）"""
        if self.name_service is not None:
            self.name_service.close()
            self.name_service = None
            self._name_service_key = None
        if self.translation_service is not None:
            self.translation_service.close()
            self.translation_service = None

    def get_name_service(self, max_context_k: int = None,
                         max_context_tokens: int = None):
        """人名翻译服务（随项目会话缓存复用，hooks 由调用方接）

        服务内部持有 ThreadPoolExecutor，每次新建而不 shutdown 会泄漏线程，
        因此按 (db, translator, translation_service, max_context_tokens) 缓存复用；
        项目切换/模型配置变化导致任一依赖变更时，关闭旧实例线程池后重建。
        """
        from .errors import ApiError
        if not self.translation_service or not self.translator:
            raise ApiError(409, 'NO_TRANSLATOR', '请先配置翻译器（模型配置）')
        tokens = (
            int(max_context_tokens) if max_context_tokens is not None
            else (int(max_context_k) * 1024 if max_context_k is not None
                  else getattr(getattr(self.translator, 'config', None), 'max_context', None) or 8192)
        )
        key = (id(self.db), id(self.translator),
               id(self.translation_service), tokens)
        if self.name_service is not None and self._name_service_key == key:
            return self.name_service
        # 依赖变化：释放旧实例线程池后重建
        if self.name_service is not None:
            self.name_service.close()
        from services.name_translation import NameTranslationService
        self.name_service = NameTranslationService(
            db=self.db, translator=self.translator,
            translation_service=self.translation_service,
            logger=self.logger, max_context_tokens=tokens)
        self._name_service_key = key
        return self.name_service

    # ---- SDK 路径（固定默认目录 tools/，不支持自定义） ----

    def sdk_paths(self) -> dict:
        """{8: path, 7: path}：默认目录下已安装的 SDK，每个大版本取最新。

        仅供设置页展示；按游戏取用 SDK 走 server/sdk_download.ensure_sdk
        （精确版本优先、缺失自动下载），或 resolve_sdk_path（只读解析）。
        """
        from sdk_manager import find_installed_sdks
        best = {}
        for v, p in find_installed_sdks():
            if v[0] not in best or v > best[v[0]][0]:
                best[v[0]] = (v, str(p))
        return {m: p for m, (v, p) in best.items()}

    def list_all_sdks(self) -> list:
        """全部已安装 SDK：[{version, version_tuple, path, major}]，版本降序。"""
        from sdk_manager import find_installed_sdks
        entries = [{'version': '.'.join(map(str, v)), 'version_tuple': list(v),
                    'path': str(p), 'major': v[0]}
                   for v, p in find_installed_sdks()]
        entries.sort(key=lambda e: e['version_tuple'], reverse=True)
        return entries

    def resolve_sdk_path(self, game_dir=None) -> str:
        """按游戏目录的引擎版本选 SDK；无游戏目录时返回主 SDK（8.x 优先）。

        三级匹配（sdk_manager.pick_sdk）：精确 x.y.z → 同大版本最新 → ''。
        游戏版本可探测但同大版本无安装时返回 ''（调用方给出指引）。
        """
        from sdk_manager import detect_engine_version, find_installed_sdks, pick_sdk
        gv = detect_engine_version(Path(game_dir)) if game_dir is not None else None
        return pick_sdk(find_installed_sdks(), gv)

    def _notify_name_data_committed(self, project_key: str, _result: dict):
        """人名准备任务提交后，通知指向同一数据库的存活连接立即失效内存缓存。"""
        from services.name_readiness import normalize_project_key
        db = getattr(self, 'db', None)
        if db is not None and getattr(db, 'db_path', None) and str(db.db_path) != ':memory:':
            try:
                if normalize_project_key(db.db_path) == project_key:
                    db.invalidate_name_caches()
            except Exception:
                pass
        workspace = getattr(self, 'workspaces', None)
        interactive = list(workspace.runtimes.values()) if workspace else []
        for rt in [*self._scheduled_runtimes.values(), *interactive]:
            if rt is self:
                continue
            rdb = getattr(rt, 'db', None)
            if rdb is not None and getattr(rdb, 'db_path', None) and str(rdb.db_path) != ':memory:':
                try:
                    if normalize_project_key(rdb.db_path) == project_key:
                        rdb.invalidate_name_caches()
                except Exception:
                    pass

    def _adopt_name_index(self, project_key, source):
        """只接收刚提交且仍属于当前项目的索引，不跨线程转移连接。"""
        from services.name_readiness import normalize_project_key
        db = getattr(self, 'db', None)
        if db is None or normalize_project_key(db.db_path) != project_key:
            return
        with db._lock:
            if self.db is not db or db._conn is None or not source._review_index:
                return
            # 先取接收端版本，再验证构建端未观察到额外提交。之后的写入按正常版本机制失效。
            stamp = db._review_stamp(True, True)
            old, index, _ = source._review_index
            if source._review_stamp(True, True) != old:
                return
            db._review_index = stamp, index, None
            report = source._role_report_cache
            if report and report[0][:2] == old[:2]:
                db._role_report_cache = (stamp[:2] + report[0][2:], report[1])

    def schedule_name_preparation(
        self,
        db_path: str | Path,
        *,
        game_work_dir: str | Path | None = None,
        trigger: str = 'open',
        force_verify: bool = False,
        subscriber: str = 'ui',
        start_generation: int = 0,
        project_label: str = '',
    ) -> dict:
        """为指定项目登记或复用人名数据后台准备任务（独占连接、按路径单飞、跨项目不冲突）。"""
        return self.name_prep.request(
            db_path,
            game_work_dir=game_work_dir,
            trigger=trigger,
            force_verify=force_verify,
            subscriber=subscriber,
            start_generation=start_generation,
            jobs=self.jobs,
            on_committed=self._notify_name_data_committed,
            on_index_ready=self._adopt_name_index,
            project_label=project_label,
        )

    async def drain_project_preparation(self, name: str):
        """项目删除/改名/更新/覆盖恢复前排空该项目的人名准备任务，释放 Windows 文件句柄。"""
        if not hasattr(self, 'name_prep') or self.name_prep is None:
            return
        from .errors import ApiError
        db_path = Path(self.project_manager.project_dir(name)) / 'project.db'
        if not await self.name_prep.drain_project_async(db_path):
            raise ApiError(409, 'NAME_PREP_BUSY', '人名准备任务尚未退出，请稍后重试')

    @contextmanager
    def reserve_project_mutation(self, name: str | None):
        """让短写入与项目替换互斥。仅替换目录时需要额外排空人名准备任务。"""
        from .errors import ApiError
        prep = getattr(self, 'name_prep', None)
        if prep is None:
            yield
            return
        path = Path(self.project_manager.project_dir(name)) / 'project.db' if name is not None else None
        try:
            key = prep.reserve_mutation(path)
        except RuntimeError as exc:
            raise ApiError(409, 'NAME_PREP_BUSY', str(exc)) from exc
        try:
            yield prep
        finally:
            prep.release_mutation(key)

    @asynccontextmanager
    async def pause_name_preparation(self, name: str | None):
        """目录变更期间禁止在同一路径上创建新准备任务。"""
        from .errors import ApiError
        with self.reserve_project_mutation(name) as prep:
            if name is not None:
                await self.drain_project_preparation(name)
            elif prep is not None and not await prep.drain_all_async():
                raise ApiError(409, 'NAME_PREP_BUSY', '人名准备任务尚未退出，请稍后重试')
            yield

    # ---- 项目会话 ----

    def _migrate_project_context_lines(self, db, cfg=None):
        """旧项目首次打开时，从关联模型配置一次性迁移参考条数到 project_meta['translate_options']。

        - 若项目 translate_options 已包含显式 context_lines，优先保留已有项目值；
        - 否则优先取项目旧关联模型（model_config_name），再退回当前激活模型的旧 context_lines
          （保留显式 0）；无可用来源时取默认 3。
        """
        if not db:
            return
        try:
            raw = db.get_meta('translate_options')
            from translate_options import (
                DEFAULT_CONTEXT_LINES, has_explicit_context_lines, parse_options)
            if has_explicit_context_lines(raw):
                return
            source_cl = None
            legacy_name = db.get_meta('model_config_name')
            if legacy_name:
                legacy_cfg = self.config_manager.get_config_by_name(legacy_name)
                if legacy_cfg is not None and type(getattr(legacy_cfg, 'context_lines', None)) is int:
                    source_cl = legacy_cfg.context_lines
            if source_cl is None and cfg is not None and type(getattr(cfg, 'context_lines', None)) is int:
                source_cl = cfg.context_lines
            if source_cl is None or source_cl < 0:
                source_cl = DEFAULT_CONTEXT_LINES
            opts = parse_options(raw)
            opts.context_lines = source_cl
            db.set_meta('translate_options', opts.to_json())
        except Exception:
            pass

    def _current_model_config(self, db=None):
        """显式绑定失效即停用。未绑定仍按全局激活、旧项目名称的顺序解析。"""
        db = db if db is not None else getattr(self, 'db', None)
        if db and (ident := db.get_meta('model_config_id')):
            return self.config_manager.get_config_by_id(ident)
        cfg = self.config_manager.get_active_config()
        if cfg or not db or db.get_meta('model_binding_revision'):
            return cfg
        legacy = db.get_meta('model_config_name')
        return (self.config_manager.get_config_by_name(legacy)
                if legacy else None)

    def _make_config_provider(self, db=None):
        """每次批量翻译前重读模型配置，返回 (max_context_tokens, max_tokens)"""
        def config_provider():
            mc = self._current_model_config(db)
            if not mc:
                return None
            return (getattr(mc, 'max_context', None),
                    getattr(mc, 'max_tokens', None))
        return config_provider

    def refresh_translator(self, *, migrate_context=False):
        """模型配置保存/激活/删除后刷新当前会话的翻译器（同步方法，经 run_sync 调用）"""
        if not getattr(self, 'db', None):
            return
        self.binding_revision = int(self.db.get_meta('model_binding_revision') or 0)
        cfg = self._current_model_config()
        if migrate_context:
            self._migrate_project_context_lines(self.db, cfg)
        if not cfg:
            self._close_session_services()
            self.translator = None
            return

        from translator import AITranslator
        tconf = self._build_translation_config(cfg)
        max_context_tokens = getattr(cfg, 'max_context', None)
        max_tokens = getattr(cfg, 'max_tokens', None)

        if self.translator is not None:
            self.translator.update_config(tconf)
            if self.translation_service is not None:
                self.translation_service.set_model_config(
                    max_context_tokens=max_context_tokens,
                    max_tokens=max_tokens)
            return

        # 打开项目时未配置模型（或配置当时无效）：现在补齐翻译器与服务
        from translation_service import TranslationService
        translator = AITranslator(tconf)
        translator.api_log_callback = self._on_api_log
        service = TranslationService(
            translator=translator, db=self.db, logger=self.logger,
            max_context_tokens=max_context_tokens, max_tokens=max_tokens,
        )
        service.config_provider = self._make_config_provider()
        self.translator = translator
        self.translation_service = service
        self.logger.info('模型配置已生效，翻译器已就绪')

    async def run_sync(self, fn, *args, **kwargs):
        """阻塞函数放默认 executor 执行的通用桥（不持 db_lock，显式透传请求上下文）"""
        from llm_client import get_request_context, run_with_request_context
        loop = asyncio.get_running_loop()
        ctx = get_request_context()
        call = (partial(run_with_request_context, ctx, fn, *args, **kwargs)
                if ctx else partial(fn, *args, **kwargs))
        work = loop.run_in_executor(None, copy_context().run, call)
        # 协程被取消不会停止工作线程。退出 db_lock 和资源占用之前，确保写入已经结束。
        try:
            return await asyncio.shield(work)
        except asyncio.CancelledError:
            while not work.done():
                try:
                    await asyncio.shield(work)
                except asyncio.CancelledError:
                    continue
                except Exception:
                    break
            if not work.cancelled():
                work.exception()
            raise

    async def config_call[T](self, operation: Callable[[], T]) -> T:
        """串行执行配置文件与单价的联合操作。工作线程持锁，避免请求取消时提前解锁。"""
        def run_locked() -> T:
            with self._config_lock:
                return operation()

        return await self.run_sync(run_locked)

    async def db_call(self, fn, *args, **kwargs):
        """项目库调用：executor + 锁，避免并发写"""
        async with getattr(self, 'db_lock', None) or self._settings_lock:
            return await self.run_sync(fn, *args, **kwargs)

    # ---- 数据目录迁移 ----

    MIGRATABLE_DIRS = ('projects', 'config', 'logs', 'data',
                       'exports', 'fonts', 'tools', 'backups', 'android-identities')

    async def relocate_home(self, new_home: Path) -> dict:
        """串行迁移。客户端断线时仍等待后台文件操作及数据库切换完成。"""
        from .errors import ApiError

        if hasattr(self, 'workspaces') and (self.workspaces.runtimes or self.workspaces.uploads):
            raise ApiError(409, 'PROJECT_BUSY', '请先关闭项目标签并等待上传完成')
        if self._relocation_lock.locked():
            raise ApiError(409, 'RELOCATION_BUSY', '数据目录正在迁移，请等待完成')
        async with self._relocation_lock:
            with self.jobs.reserve('home.move', '迁移数据目录', code='JOBS_RUNNING'):
                task = asyncio.create_task(self._relocate_home(new_home))
                try:
                    return await asyncio.shield(task)
                except asyncio.CancelledError:
                    await task
                    raise

    async def _relocate_home(self, new_home: Path) -> dict:
        """迁移用户数据到新目录并切换。预检失败不打断运行状态。

        流程：预检（活跃任务/路径合法性/目标冲突）→ 关应用库 →
        复制校验 → 写指针 → 清理旧副本 → 重建管理器。
        """
        from .errors import ApiError
        from rt_home import set_home

        old_home = Path(self.root).resolve()
        new_home = Path(new_home).expanduser().resolve()

        # 活跃任务禁止迁移
        active = self.app_db.list_jobs(active_only=True)
        if active:
            raise ApiError(409, 'JOBS_RUNNING',
                           f'有 {len(active)} 个任务正在进行，请完成或取消后再迁移')

        if new_home == old_home:
            raise ApiError(400, 'SAME_DIR', '新目录与当前数据目录相同')
        if new_home.is_relative_to(old_home) or old_home.is_relative_to(new_home):
            raise ApiError(400, 'NESTED_DIR',
                           '新旧数据目录不能互为子目录')

        # 目标冲突预检（不动手）
        conflicts = []
        for name in self.MIGRATABLE_DIRS:
            dst = new_home / name
            if (dst.is_symlink() or dst.is_junction()
                    or dst.exists() and (not dst.is_dir() or any(dst.iterdir()))):
                conflicts.append(name)
        if conflicts:
            raise ApiError(409, 'DEST_CONFLICT',
                           '目标目录已存在同名数据：' + '、'.join(conflicts)
                           + '。请先清空这些文件夹或改选空目录后再迁移')

        loop = asyncio.get_event_loop()

        # 关库前先排空所有人名后台准备任务，避免 Windows 文件句柄占用导致目录迁移失败
        from .appdb import AppDatabase
        app_db_closed = False
        try:
            async with self.pause_name_preparation(None):
                await loop.run_in_executor(None, self.app_db.close)
                app_db_closed = True
                await loop.run_in_executor(None, self.quota.close)

                def _migrate():
                    # 在目标盘创建独立的临时目录。准备或提交失败时源目录始终完整。
                    new_home.mkdir(parents=True, exist_ok=True)
                    prepared = []
                    published = []
                    try:
                        with tempfile.TemporaryDirectory(dir=new_home, prefix='.rt-migrate-') as tmp:
                            for name in self.MIGRATABLE_DIRS:
                                src = old_home / name
                                if src.exists():
                                    _copy_tree(src, Path(tmp) / name)
                                    prepared.append(name)
                            for name in prepared:
                                dst = new_home / name
                                if dst.exists():
                                    dst.rmdir()  # 只允许替换空目录
                                (Path(tmp) / name).rename(dst)
                                published.append(name)
                        # Open the copied databases before publishing the root. A corrupt
                        # copy must never consume the only usable original.
                        from contextlib import closing
                        import sqlite3
                        for path in [new_home / 'data/app.db', new_home / 'data/drafts.db',
                                     *(new_home / 'projects').glob('*/project.db')]:
                            if path.is_file():
                                with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
                                    if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
                                        raise sqlite3.DatabaseError('数据目录校验失败')
                        if self.move_service_port:
                            self.move_service_port(new_home, set_home)
                        else:
                            set_home(new_home)
                    except Exception:
                        # 只回收本次发布且仍与源一致的副本，保留并发修改。
                        for name in published:
                            _prune_tree(new_home / name, old_home / name)
                        raise
                    return published

                moved = await loop.run_in_executor(None, _migrate)
        except Exception:
            if not app_db_closed:
                raise
            # 迁移中途失败（权限/杀软占用等）：重开旧应用库恢复可用状态，
            # 否则 self.app_db 指向已关闭的库，后续接口全部 500
            from .quota import QuotaService
            self.quota = QuotaService(old_home)
            self.app_db = AppDatabase(old_home / 'data' / 'app.db')
            self.jobs.app_db = self.app_db
            from .project_delete import recover_project_deletions
            await self.run_sync(recover_project_deletions, self.app_db, self.project_manager)
            raise
        # 新目录管理器和索引重建后，才允许按一致性检查逐项清理。
        def _cleanup():
            return [(f'{name}/{rel}', str(old_home / name / rel))
                    for name in moved
                    for rel in _prune_tree(old_home / name, new_home / name)]

        # 重建管理器与状态
        from config_manager import ConfigManager
        from project_manager import ProjectManager
        self.root = new_home
        self.logger.relocate(new_home)
        from .quota import QuotaService
        self.quota = QuotaService(new_home)
        self.app_db = AppDatabase(new_home / 'data' / 'app.db')
        # JobRegistry 内部缓存了 app_db 引用，重建后需同步刷新
        self.jobs.app_db = self.app_db
        self.config_manager = ConfigManager(str(self.root / 'config'))
        self._load_global_prompts()
        self.project_manager = ProjectManager(str(new_home / 'projects'))
        from .project_delete import recover_project_deletions
        await self.run_sync(recover_project_deletions, self.app_db, self.project_manager)
        leftover = await loop.run_in_executor(None, _cleanup)
        # 临时目录随数据根迁移
        self.temp_dir = new_home / 'temp'
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        tempfile.tempdir = str(self.temp_dir)

        self.logger.info(f'数据目录已迁移: {old_home} -> {new_home}（{len(moved)} 项）')
        result = {'home': str(new_home), 'moved': moved}
        if leftover:
            # 占用或在迁移时发生变化的文件留在旧目录，
            # 记录待清理清单，由「自动重启 → 启动时清理」流程收尾
            names = [n for n, _ in leftover]
            self.logger.warning(
                f'{len(names)} 个文件留在旧目录，重启时将核对副本: '
                + '、'.join(names[:5]))
            result['leftover'] = names
            result['leftover_dir'] = str(old_home)
            import json
            self.app_db.set_setting('pending_cleanup', json.dumps(
                {'old_home': str(old_home),
                 'files': [a for _, a in leftover]}))
        return result

    # ---- 迁移残留清理（重启后启动时执行） ----

    def _run_pending_cleanup(self):
        """旧版会把复制失败的文件也列为残留。重新确认路径与副本，无法验证时保留。"""
        import json
        raw = self.app_db.get_setting('pending_cleanup', '')
        if not raw:
            return
        try:
            rec = json.loads(raw)
            old_home = Path(rec['old_home'])
            files = rec['files']
            if not old_home.is_absolute() or not isinstance(files, list):
                raise ValueError
            old_home = old_home.resolve()
        except (ValueError, KeyError, TypeError, OSError, RuntimeError):
            self.app_db.set_setting('pending_cleanup', '')
            return

        current = self.root.resolve()
        remaining = []
        for f in files:
            try:
                src = Path(f)
                rel = src.relative_to(old_home)
                if len(rel.parts) < 2 or rel.parts[0] not in self.MIGRATABLE_DIRS or '..' in rel.parts:
                    continue
                dst = current / rel
                if src.is_relative_to(current) or current.is_relative_to(old_home):
                    continue
                if not src.exists():
                    continue
                if not _remove_copy(src, dst):
                    self.logger.warning('迁移副本缺失或已变更，保留旧文件')
                    continue
            except (TypeError, ValueError, RuntimeError):
                continue
            except OSError:
                remaining.append(f)
                continue
            # 仅尝试移除本次实际清理文件的空父目录，不扫描其他目录。
            for parent in src.parents:
                try:
                    parent.rmdir()
                except OSError:
                    break
                if parent == old_home:
                    break

        if remaining:
            self.app_db.set_setting('pending_cleanup', json.dumps(
                {'old_home': str(old_home), 'files': remaining}))
            self.logger.warning(f'迁移残留清理：仍有 {len(remaining)} 个文件被占用，下次启动重试')
        else:
            self.app_db.set_setting('pending_cleanup', '')

    def _on_api_log(self, request_body, response_body, task_type, meta=None):
        try:
            record_call(self.app_db, request_body, response_body, task_type, meta)
            self.api_log_error = ''
        except Exception as exc:
            self.api_log_error = type(exc).__name__
            self.logger.exception('AI 诊断记录保存失败', panel='diagnostics')

    def _import_legacy_api_jsonl(self):
        """一次性把旧 jsonl 侧车导入 app.db（settings 打标防重）。

        旧条目的 duration_ms 是迁移产物（文本日志无法恢复），一律置
        NULL——前端显示为「—」，不冒充真实耗时。
        """
        import hashlib
        import json
        try:
            if self.app_db.get_setting('api_log_imported', '0') == '1':
                return
            path = self.root / 'logs' / 'api.log.jsonl'
            if not path.exists():
                self.app_db.set_setting('api_log_imported', '1')
                return
            with open(path, 'r', encoding='utf-8') as f:
                for number, line in enumerate(f):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(rec, dict) or not isinstance(rec.get('ts'), str):
                        continue
                    if not isinstance(rec.get('attempt'), int):
                        rec['attempt'] = 1
                    for key in ('model', 'task_type', 'error'):
                        if not isinstance(rec.get(key), str):
                            rec[key] = ''
                    meta = rec.get('meta')
                    provider = meta.get('provider') if isinstance(meta, dict) else None
                    rec['duration_ms'] = None
                    # 标记写入前崩溃可逐条续传，同一文件中内容相同的两行仍分别计数。
                    digest = hashlib.sha256(line.encode()).hexdigest()
                    rec['meta'] = {'provider': provider if isinstance(provider, str) else 'unknown',
                                   'project_id': 'legacy', 'send_id': f'legacy:{number}:{digest}'}
                    self.app_db.insert_api_log_entry(_api_json_safe(rec))
            self.app_db.set_setting('api_log_imported', '1')
            self.logger.info('已导入历史 API 轨迹（api.log.jsonl → app.db）')
        except Exception as e:
            self.logger.warning(f'历史 API 轨迹导入失败: {e}')
