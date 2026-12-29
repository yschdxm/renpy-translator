"""项目 API：列表/编辑/删除/项目包 + 创建/导入/导出 zip（任务系统）"""
import asyncio
import shutil
import tempfile
import uuid
import zipfile
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import local_picker, originals
from ..access import require_local
from .preferences import preferences
from ..deps import get_state
from ..errors import ApiError
from ..game_upload import GameUploadRoute, StagedFile
from ..state import AppState

from ..tasks.projects import (
    _exports_dir,
    start_export_zip,
)

router = APIRouter(prefix='/projects', tags=['projects'])
_game_routes = APIRouter(route_class=GameUploadRoute)


class PickRequest(BaseModel):
    project: bool = False


@router.post('/pick-files', include_in_schema=False)
async def pick_files(request: Request, req: PickRequest, state: AppState = Depends(get_state)):
    require_local(request)
    if not request.headers.get('origin') or request.headers.get('sec-fetch-site') != 'same-origin':
        raise ApiError(403, 'LOCAL_ONLY', '请在服务所在电脑上操作')
    return {'paths': await state.run_sync(local_picker.choose, req.project)}


def _migrate_flat_packages(state: AppState, name: str):
    """旧版平铺在 exports/ 下的包迁移到 exports/{name}/（项目包补 -project 后缀）"""
    base = Path(state.root) / 'exports'
    target_dir = _exports_dir(state, name)
    for zf in list(base.glob(f'{name}.zip')) + list(base.glob(f'{name}-*.zip')):
        new_name = zf.name if zf.name != f'{name}.zip' else f'{name}-project.zip'
        try:
            zf.rename(target_dir / new_name)
        except OSError:
            pass  # 占用/冲突时跳过，下次再迁


def _uploads_dir(state: AppState) -> Path:
    """上传暂存目录（应用临时根下，服务启动时自动清空，见 AppState.startup）"""
    d = state.temp_dir / 'uploads'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _sdk_path_getter(state: AppState):
    """按游戏目录解析匹配引擎大版本的 SDK（7/8 双槽位，含旧配置回退）"""
    def _get(game_dir=None):
        return state.resolve_sdk_path(game_dir)
    return _get


def _sdk_ensurer(state: AppState, job):
    """任务内的 SDK 保证器：按游戏引擎版本精确取用或下载，缺失自动补。

    闭包持有 state 与 job，下载进度经 progress 回调映射进任务进度。
    """
    async def _ensure(game_dir, action, progress):
        from ..sdk_download import ensure_sdk
        return await ensure_sdk(state, game_dir, job, action=action,
                                progress=progress)
    return _ensure


class GameSource(BaseModel):
    game_files: list[str] | None = None
    game_dir: str = ''
    backup_id: str = ''
    backup: bool | None = None
    version: str = ''


def _game_input(request: Request, req: GameSource) -> dict:
    if sum(map(bool, (req.game_files, req.game_dir, req.backup_id))) != 1:
        raise ApiError(400, 'BAD_DIR', '请选择一种游戏来源')
    result = dict(backup=req.backup, version=req.version, backup_id=req.backup_id)
    if req.backup_id:
        return result
    if request.scope.get('rt_lan'):
        raise ApiError(403, 'LOCAL_ONLY', '局域网请使用上传或原游戏备份')
    if not req.game_files and not Path(req.game_dir).is_file():
        return dict(result, dir=req.game_dir)
    require_local(request)
    from services.game_sources import safe_path
    paths = [Path(p) for p in (req.game_files or [req.game_dir])]
    names = set()
    try:
        for path in paths:
            if (not path.is_absolute() or path.is_symlink() or not path.is_file()
                    or path.suffix.lower() not in ('.zip', '.apk', '.apks', '.xapk', '.obb', '.rpa')
                    or len(safe_path(path.name)) != 1 or path.name.casefold() in names):
                raise ValueError
            names.add(path.name.casefold())
    except (OSError, ValueError) as exc:
        raise ApiError(400, 'BAD_SOURCE', '请选择存在且文件名不重复的游戏包') from exc
    return dict(result, zip_path=paths[0], parts=paths, local=True,
                version=req.version or paths[0].stem)


class CreateRequest(GameSource):
    name: str
    target_locale: str = 'zh-Hans'


def _check_target(locale: str) -> str:
    from services.translation_targets import TARGETS
    if locale not in TARGETS:
        raise ApiError(400, 'BAD_TARGET', '请选择有效的翻译目标语言')
    return locale


@router.get('/translation-targets')
async def translation_targets() -> dict:
    """列出建项可选的译入语言，无需已打开的项目。"""
    from services.translation_targets import TARGETS
    return {'targets': [target.public() for target in TARGETS.values()]}


def _cleanup_sources(paths):
    # 还原出的游戏可能有数万个文件，删除时仍需响应健康检查和任务事件。
    for path in paths:
        try:
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
        except OSError:
            pass


async def _prepare_original(state, job, name, source, cleanup):
    from services.game_sources import extract_game_zip
    prefs = preferences(state)
    key = source.get('backup_id', '')
    if key:
        job.emit_progress(0.01, '正在读取原游戏备份...')
        dest = state.temp_dir / f'restore-{uuid.uuid4().hex}'
        cleanup.append(dest)
        source['dir'] = await state.run_sync(originals.verify, state, key, job, dest)
        if Path(source['dir']).name == 'android-originals':
            parts = sorted(Path(source['dir']).iterdir())
            source['parts'] = parts
            target = dest / 'normalized'
            job.emit_progress(0.04, '正在还原 Android 资源...')
            source['dir'] = await state.run_sync(
                extract_game_zip, parts, target,
                lambda i, n: job.emit_progress(0.04, f'正在还原 Android 资源... ({i}/{n})'),
                job.check_cancelled, source_info=source)
    else:
        parts = source.get('parts', [])
        mobile = source.get('android', False)
        if parts:
            job.emit_progress(0.04, f'正在识别游戏包... ({len(parts)} 个文件)')
            from services.game_pipeline import resolve_game_root
            candidate = await state.run_sync(resolve_game_root, source['dir'])
            if not (candidate / 'game').is_dir():
                raise ValueError('未找到唯一游戏工程，请提供一个包含 game 目录的完整发行包')
        else:
            job.emit_progress(0.005, '正在检查游戏目录...')
        if mobile:
            job.emit_log('已还原 Android 资源。无法核实未声明的缺件及发行签名，请确认来源可信。')
        enabled = source.get('backup')
        if enabled is None:
            enabled = prefs.backup
        if enabled:
            if mobile:
                key = await state.run_sync(originals.archive, state, parts[0].parent, name,
                                           prefs.directory, job, source.get('version', ''), True, parts)
            else:
                key = await state.run_sync(originals.archive, state, source['dir'], name,
                                           prefs.directory, job, source.get('version', ''))
        else:
            job.emit_log('本次不备份原游戏')
    if source.get('android'):
        from services.android_runtime import detected_runtime
        runtime = await state.run_sync(detected_runtime, Path(source['dir']))
        if runtime:
            version = '.'.join(map(str, runtime))
            job.emit_log(f'已识别 APK 内的 Ren’Py {version} 运行库，优先按此版本匹配 SDK。')
    return prefs, key


def _translation_choice(job, answer: dict) -> str:
    action = answer.get('action')
    if action not in ('delete', 'keep', 'cancel'):
        # 兼容旧布尔答案：True=删除继续，False=取消
        action = 'delete' if answer.get('ok') else 'cancel'
    if action != 'cancel':
        job.emit_log('已选择保留译本' if action == 'keep' else '已选择移除工作副本中的译本')
    return action


def _project_stage(text: str) -> str:
    # 模块名来自 SDK 输出，可能包含游戏脚本中的自由文本。
    if text.startswith('已补齐缺失模块 '):
        return '已补齐缺失模块，正在重新生成翻译文件...'
    return text.removeprefix('✅ ')


def _record_game_source(db, source):
    from services.game_pipeline import find_app_root, resolve_game_root
    from sdk_manager import detect_engine_version_info
    root = resolve_game_root(source['dir'])
    kind = 'mac' if find_app_root(root) else 'pc'
    if source.get('android'):
        kind = 'android'
    version, exact = detect_engine_version_info(root)
    db.set_meta_many({'source_schema': '1', 'source_platform': kind,
                      'source_engine': '.'.join(map(str, version)) if exact else ''})


def _initialize(db, prefs, key):
    db.set_meta('translate_options', prefs.options().to_json())
    db.set_meta('style_guide', prefs.style)
    db.set_meta('keep_new_names', '1' if prefs.keep_names else '0')
    if prefs.keep_names:
        db.keep_original_names()
    originals.link(db, key)


def _make_create_body(state: AppState, name: str,
                      game_dir_holder: dict, cleanup_paths: list):
    """建项目任务体：game_dir_holder['dir'] 在任务内解析（可能先解压 zip）"""
    async def body(job):
        from services.project_creation import ProjectCreator, extract_game_zip
        # 进场时记录项目是否已存在：except 清理只删本任务创建的项目，
        # 避免并发同名建项时误删对方正在创建的项目目录
        pre_existing = state.project_manager.project_exists(name)
        started = False

        try:
            # zip 来源：先解压（逐项计数进度）
            if 'zip_path' in game_dir_holder:
                job.emit_progress(0.01, '正在解压游戏文件...')
                # 解压目录名带 uuid：并发任务共用固定目录会互相 rmtree
                extract_dir = _uploads_dir(state) / f'extracted-{uuid.uuid4().hex}'
                cleanup_paths.append(extract_dir)  # 交给 finally 统一清理

                def _extract():
                    return extract_game_zip(
                        game_dir_holder.get('parts', game_dir_holder['zip_path']), extract_dir,
                        lambda c, t: job.emit_progress(
                            0.01 + (c / max(t, 1)) * 0.04,
                            f'正在解压游戏文件... ({c}/{t})'), job.check_cancelled,
                        source_info=game_dir_holder)
                game_dir_holder['dir'] = await state.run_sync(_extract)
                job.emit_progress(0.05, '解压完成')

            job.check_cancelled()
            prefs, key = await _prepare_original(state, job, name, game_dir_holder, cleanup_paths)
            game_dir = game_dir_holder['dir']
            if not Path(game_dir).exists():
                raise RuntimeError(f'游戏目录不存在: {game_dir}')

            creator = ProjectCreator(state.project_manager, state.logger,
                                     _sdk_path_getter(state),
                                     ensure_sdk=_sdk_ensurer(state, job))

            async def _confirm(count: int) -> str:
                job.emit_progress(0.50, f'检测到目标语言译本 {count} 个文件')
                ans = await job.ask('confirm', {
                    'title': '检测到游戏自带目标语言翻译',
                    'body': f'该游戏的 tl 目录下已存在所选语言的翻译（{count} 个文件），'
                            '可能是官方或第三方译本。\n\n'
                            '删除译本：仅移除工作副本中的目标目录，用 SDK 模板重新翻译。\n'
                            '保留译本：把已有译文导入为已翻译条目，在此基础上继续翻译。',
                    'keep_label': '保留译本继续翻译',
                })
                return _translation_choice(job, ans)

            # 进度回调即取消检查点：复制完成、SDK 生成模板、解析入库等
            # 各阶段之间都会经过这里，取消后不会继续把项目建完
            def _progress(p, t):
                job.check_cancelled()
                job.emit_progress(p, _project_stage(t))

            def _created(db):
                _initialize(db, prefs, key)
                _record_game_source(db, game_dir_holder)
                if 'zip_path' in game_dir_holder or game_dir_holder.get('backup_id'):
                    db.set_meta('game_dir', '')

            job.check_cancelled()
            # 建库后同名旧计划就能找到新项目。解绑失败时尚未开始创建，不清理目标目录。
            await state.run_sync(_prepare_new_schedules, state, name, job)
            started = True
            result = await creator.create(
                name, game_dir,
                progress=_progress,
                confirm_official_chinese=_confirm,
                cancel_event=job.cancel_event,
                initialize=_created,
                target_locale=game_dir_holder.get('target_locale', 'zh-Hans'),
            )
            if result.get('cancelled'):
                from ..jobs import JobCancelled
                raise JobCancelled()
            return result
        except Exception as e:
            # 失败/取消（JobCancelled 也是 Exception）都清掉半成品项目目录，
            # 但只清本任务创建的：进场前项目已存在，或失败原因正是"项目已存在"
            # （create_project 抛 ValueError），说明目录属于并发任务，不能删
            name_taken = isinstance(e, ValueError) and '已存在' in str(e)
            if started and not pre_existing and not name_taken:
                await state.run_sync(state.project_manager.delete_project, name)
            # 下游取消表现为普通异常时由 registry 统一归一化为 cancelled
            raise
        finally:
            await state.run_sync(_cleanup_sources, cleanup_paths)
    return body


@router.post('/create')
async def create_project(request: Request, req: CreateRequest,
                         state: AppState = Depends(get_state)):
    name = req.name.strip()
    if not name:
        raise ApiError(400, 'BAD_NAME', '请填写项目名称')
    source = await state.run_sync(_game_input, request, req)
    if state.project_manager.project_exists(name):
        raise ApiError(409, 'NAME_EXISTS', f'项目已存在: {name}')

    job = state.jobs.create(
        'project.create', f'创建项目 {name}',
        {'name': name, 'game_dir': req.game_dir},
        _make_create_body(state, name, dict(source, target_locale=_check_target(req.target_locale)), []))
    return {'job_id': job.id}


async def _save_upload(file: UploadFile, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, 'wb') as out:
        while chunk := await file.read(1 << 20):
            out.write(chunk)


async def _game_upload(state, files):
    from services.game_sources import safe_path
    folder = _uploads_dir(state) / uuid.uuid4().hex
    paths = []
    folder.mkdir()
    try:
        for upload in files:
            name = upload.filename or 'game.zip'
            try:
                parts = safe_path(name)
            except ValueError as exc:
                raise ApiError(400, 'BAD_NAME', '游戏文件名无效') from exc
            if len(parts) != 1 or parts[0] != name or (folder / name).exists():
                raise ApiError(400, 'BAD_NAME', '游戏文件名无效或重复')
            paths.append(folder / name)
            if isinstance(upload, StagedFile):
                await upload.transfer(paths[-1])
            else:
                await _save_upload(upload, paths[-1])
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder, paths


@_game_routes.post('/create-zip')
async def create_project_zip(request: Request, file: UploadFile = File(...),
                             companions: list[UploadFile] | None = File(None),
                             name: str = Form(...),
                             backup: bool | None = Form(None), version: str = Form(''),
                             state: AppState = Depends(get_state),
                             target_locale: str = Form('zh-Hans')):
    # FastAPI 把空表单字段折叠为默认值。只有省略字段的旧客户端可使用默认值。
    supplied = (await request.form()).getlist('target_locale')
    if supplied and supplied != [target_locale]:
        raise ApiError(400, 'BAD_TARGET', '请指定一个有效的翻译目标语言')
    _check_target(target_locale)
    name = name.strip()
    if not name:
        raise ApiError(400, 'BAD_NAME', '请填写项目名称')
    if state.project_manager.project_exists(name):
        raise ApiError(409, 'NAME_EXISTS', f'项目已存在: {name}')

    folder, paths = await _game_upload(state, [file, *(companions or [])])
    try:
        job = state.jobs.create(
            'project.create', f'创建项目 {name}',
            {'name': name, 'zip': file.filename},
            _make_create_body(state, name,
                              {'zip_path': paths[0], 'parts': paths, 'backup': backup, 'target_locale': target_locale,
                               'version': version or Path(file.filename or 'ZIP').stem},
                              [folder]))  # 解压目录由任务体生成（带 uuid）并自行登记清理
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {'job_id': job.id}


@_game_routes.post('/import')
async def import_project(request: Request, file: UploadFile | None = File(None),
                         name: str = Form(''), local_file: str = Form(''),
                         state: AppState = Depends(get_state)):
    import re
    # 自动命名去掉导出后缀：Foo-project.zip / Foo-translated.zip → Foo
    name = re.sub(r'-(project|translated)$', '', name.strip())
    if bool(file) == bool(local_file):
        raise ApiError(400, 'BAD_SOURCE', '请选择一个项目 ZIP')
    if local_file:
        require_local(request)
        zip_path = Path(local_file)
        if not zip_path.is_absolute() or zip_path.suffix.lower() != '.zip' or not zip_path.is_file():
            raise ApiError(400, 'BAD_SOURCE', '请选择有效的本机项目 ZIP')
    else:
        zip_path = _uploads_dir(state) / f'{uuid.uuid4().hex}.zip'
        if isinstance(file, StagedFile):
            await file.transfer(zip_path)
        else:
            try:
                await _save_upload(file, zip_path)
            except BaseException:
                zip_path.unlink(missing_ok=True)
                raise

    async def body(job):
        job.emit_progress(0.05, '正在解压项目包...')

        def _do_import():
            with tempfile.TemporaryDirectory() as temp_dir:
                with zipfile.ZipFile(zip_path, 'r') as zf:
                    # 逐项解压计数（与游戏 zip 解压同策略，大包不再无进度干等）
                    infos = zf.infolist()
                    total = len(infos)
                    for i, info in enumerate(infos, 1):
                        job.check_cancelled()
                        zf.extract(info, temp_dir)
                        if i % 10 == 0 or i == total:
                            job.emit_progress(
                                0.05 + (i / total) * 0.65,
                                f'正在解压项目包... ({i}/{total})')
                job.emit_progress(0.7, f'项目包已解压 {total} 项')
                job.emit_progress(0.7, '正在导入项目...')
                return state.project_manager.import_from_zip(
                    temp_dir, name or None,
                    before_publish=lambda actual: _prepare_new_schedules(state, actual, job))

        try:
            result = await state.run_sync(_do_import)
        finally:
            if not local_file:
                zip_path.unlink(missing_ok=True)
        if not result['success']:
            raise RuntimeError(result['message'])
        job.emit_progress(1.0, '项目已导入')
        return result

    try:
        label = f'导入项目 {name}' if name else '导入项目包'
        job = state.jobs.create('project.import', label, {'_project': name}, body)
    except BaseException:
        if not local_file:
            zip_path.unlink(missing_ok=True)
        raise
    return {'job_id': job.id}


class UpdateRequest(GameSource):
    pass


def _check_project_name(state: AppState, name: str) -> None:
    """破坏性操作不得把无效名称清洗成另一个有效的项目目录。"""
    path = state.project_manager.project_dir(name)
    if (not name or name in ('.', '..') or path.name != name or path.is_symlink()
            or path.is_junction() or (name.endswith('.') and path.drive)):
        raise ApiError(400, 'BAD_NAME', '项目目录名称无效，请刷新项目列表后重试')


def _is_current(state: AppState, name: str) -> bool:
    return bool(state.current_project and state.project_manager.project_dir(name)
                == state.project_manager.project_dir(state.current_project))


def _check_update_allowed(state: AppState, name: str):
    """更新前置校验：项目存在 + 无活动任务占用（翻译/导出中更新会丢数据）

    更新可能关闭前台连接、替换项目文件并调用共享工具。
    提交前先提示当前长任务，登记时再由注册表检查长任务和短操作。
    （本校验在创建更新任务之前执行，不会把更新任务自己误判为占用。）
    """
    _check_project_name(state, name)
    if not state.project_manager.project_exists(name):
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    active = state.app_db.list_jobs(active_only=True)
    if active:
        rec = active[0]
        raise ApiError(
            409, 'PROJECT_BUSY',
            f'有正在进行的任务（{rec.get("label") or rec["kind"]}），'
            '请等待完成或取消后再更新')


def _make_update_body(state: AppState, name: str,
                      game_dir_holder: dict, cleanup_paths: list):
    """版本更新任务体：game_dir_holder['dir'] 在任务内解析（可能先解压 zip）

    失败/取消由 ProjectUpdater 内部回滚——这里绝不 delete_project。
    """
    async def body(job):
        from services.project_creation import extract_game_zip
        from services.project_update import ProjectUpdater
        from ..jobs import JobCancelled

        was_current = _is_current(state, name)
        closed = False
        try:
            # zip 来源：先解压（逐项计数进度）
            if 'zip_path' in game_dir_holder:
                job.emit_progress(0.005, '正在解压游戏文件...')
                # 解压目录名带 uuid：并发任务共用固定目录会互相 rmtree
                extract_dir = _uploads_dir(state) / f'extracted-{uuid.uuid4().hex}'
                cleanup_paths.append(extract_dir)  # 交给 finally 统一清理

                def _extract():
                    return extract_game_zip(
                        game_dir_holder.get('parts', game_dir_holder['zip_path']), extract_dir,
                        lambda c, t: job.emit_progress(
                            0.005 + (c / max(t, 1)) * 0.035,
                            f'正在解压游戏文件... ({c}/{t})'), job.check_cancelled,
                        source_info=game_dir_holder)
                game_dir_holder['dir'] = await state.run_sync(_extract)
                job.emit_progress(0.04, '解压完成')

            _, key = await _prepare_original(state, job, name, game_dir_holder, cleanup_paths)
            game_dir = game_dir_holder['dir']
            if not Path(game_dir).exists():
                raise RuntimeError(f'游戏目录不存在: {game_dir}')

            # 更新会替换 game/ 与重建 db——当前打开的项目先关库并排空后台准备任务（Windows 文件锁）
            if was_current:
                job.emit_progress(0.05, '正在关闭当前项目...')
                await state.close_project()
                closed = True


            async def _confirm(count: int) -> str:
                job.emit_progress(0.52, f'检测到新版本目标语言译本 {count} 个文件')
                ans = await job.ask('confirm', {
                    'title': '新版本自带目标语言翻译',
                    'body': f'新版本的 tl 目录下已存在所选语言的翻译（{count} 个文件），'
                            '可能是官方或第三方译本。\n\n'
                            '删除译本：仅移除工作副本中的目标目录，继续使用现有翻译。\n'
                            '保留译本：把新包已有译文导入，在此基础上继续翻译。',
                    'keep_label': '保留译本继续翻译',
                })
                return _translation_choice(job, ans)

            updater = ProjectUpdater(state.project_manager, state.logger,
                                     _sdk_path_getter(state),
                                     ensure_sdk=_sdk_ensurer(state, job))

            def _progress(p, t):
                job.check_cancelled()
                job.emit_progress(0.04 + p * 0.96, _project_stage(t))

            def _updated(db):
                _record_game_source(db, game_dir_holder)
                originals.link(db, key)
                if not game_dir_holder.get('backup_id'):
                    db.set_meta('game_dir', '' if 'zip_path' in game_dir_holder else game_dir)

            async with state.pause_name_preparation(name):
                result = await updater.update(
                    name, game_dir,
                    progress=_progress,
                    confirm_official_chinese=_confirm,
                    cancel_event=job.cancel_event,
                    on_updated=_updated,
                )
            if result.get('cancelled'):
                raise JobCancelled()
            if 'review' in result and 'obsolete' in result:
                job.emit_log(f"待复核 {result['review']} 条，失效 {result['obsolete']} 条")
            from .embedded import schedule_local_scan
            schedule_local_scan(state, name, job)
            return result
        finally:
            # 更新前是当前项目的，无论成败都重新打开（失败时回滚已恢复原状）
            if closed and state.project_manager.project_exists(name):
                try:
                    await state.open_project(name)
                except Exception:
                    job.emit_log('未能重新打开项目，请在项目列表手动打开')
            await state.run_sync(_cleanup_sources, cleanup_paths)
    return body


@router.post('/{name}/update')
async def update_project(request: Request, name: str, req: UpdateRequest,
                         state: AppState = Depends(get_state)):
    _check_update_allowed(state, name)
    source = await state.run_sync(_game_input, request, req)

    job = state.jobs.create(
        'project.update', f'更新项目 {name}',
        {'name': name, 'game_dir': req.game_dir},
        _make_update_body(state, name, source, []))
    return {'job_id': job.id}


@_game_routes.post('/{name}/update-zip')
async def update_project_zip(name: str, file: UploadFile = File(...),
                             companions: list[UploadFile] | None = File(None),
                             backup: bool | None = Form(None), version: str = Form(''),
                             state: AppState = Depends(get_state)):
    _check_update_allowed(state, name)

    folder, paths = await _game_upload(state, [file, *(companions or [])])
    try:
        job = state.jobs.create(
            'project.update', f'更新项目 {name}',
            {'name': name, 'zip': file.filename},
            _make_update_body(state, name,
                              {'zip_path': paths[0], 'parts': paths, 'backup': backup,
                               'version': version or Path(file.filename or 'ZIP').stem},
                              [folder]))  # 解压目录由任务体生成（带 uuid）并自行登记清理
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {'job_id': job.id}


router.include_router(_game_routes)


@router.get('/{name}/update-report')
async def update_report(name: str, state: AppState = Depends(get_state)):
    """最近一次版本更新的报告 + 失效译文 + 复核列表"""
    if not state.project_manager.project_exists(name):
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')

    def _load():
        import json as _json
        db = state.project_manager.open_project(name)
        if not db:
            return None
        try:
            raw = db.get_meta('last_update_report', '')
            report = _json.loads(raw) if raw else None
            obsolete = db.get_obsolete()
            if report:
                # 旧项目升级或恢复语言层时，部分历史建议会补入失效表。
                report['obsolete'] = len(obsolete)
            return report, obsolete, db.get_update_review()
        finally:
            db.close()

    loaded = await state.db_call(_load)
    if loaded is None:
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    report, obsolete, review = loaded
    return {'report': report, 'obsolete': obsolete, 'review': review}


class ReviewActionRequest(BaseModel):
    action: str  # 'apply' | 'dismiss'


@router.post('/{name}/update-review/{row_id}')
async def update_review_action(name: str, row_id: int, req: ReviewActionRequest,
                               state: AppState = Depends(get_state)):
    """复核行操作：apply 把旧译文写入目标条目并标记已译；dismiss 忽略"""
    if not state.project_manager.project_exists(name):
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    if req.action not in ('apply', 'dismiss'):
        raise ApiError(400, 'BAD_ACTION', '操作类型无效，仅支持：应用、忽略')

    def _apply():
        # 新版本可能已读完旧库、正等待用户确认。此时写回即使成功也会被替换或回滚。
        with state.reserve_project_mutation(name):
            db = state.project_manager.open_project(name)
            if not db:
                return None
            try:
                return db.resolve_update_review(row_id, apply=req.action == 'apply')
            finally:
                db.close()

    with state.jobs.reserve('import.texts', '复核更新译文', name):
        result = await state.db_call(_apply)
    if result is None:
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    if result == 'not_found':
        raise ApiError(404, 'REVIEW_NOT_FOUND', f'复核条目不存在: {row_id}')
    if result == 'stale':
        raise ApiError(409, 'STALE_PREVIEW', '译文或复核状态已变化，未覆盖当前译文。请重新打开更新报告。')
    return {'ok': True}


@router.post('/{name}/export-zip')
async def export_zip(name: str, state: AppState = Depends(get_state)):
    return await start_export_zip(state, name)


class EditRequest(BaseModel):
    new_name: str = ''


@router.get('')
async def list_projects(state: AppState = Depends(get_state)):
    projects = await state.run_sync(state.project_manager.list_projects)
    return [{
        **asdict(p),
        'progress_percent': p.progress_percent,
        'progress_text': p.progress_text,
        'is_current': _is_current(state, p.name),
    } for p in projects]


@router.get('/{name}/meta')
async def project_meta(name: str, state: AppState = Depends(get_state)):
    def _load():
        db = state.project_manager.open_project(name)
        if not db:
            return None
        meta = db.get_all_meta()
        db.close()
        return meta

    meta = await state.run_sync(_load)
    if not meta:
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    return {
        'name': meta.get('name', name),
        'backup_id': meta.get('original_backup', ''),
        'sdk_version': meta.get('sdk_version', ''),
        'sdk_exact': {'1': True, '0': False}.get(meta.get('sdk_exact', '')),
    }


@router.patch('/{name}')
async def edit_project(name: str, req: EditRequest,
                       state: AppState = Depends(get_state)):
    new_name = (req.new_name or name).strip()
    if not new_name:
        raise ApiError(400, 'BAD_NAME', '项目名称不能为空')
    _check_project_name(state, name)
    _check_project_name(state, new_name)

    with state.jobs.reserve('project.rename', '修改项目名称'):
        return await _rename_project(state, name, new_name)


def _detach_schedules(state: AppState, name: str) -> list[str]:
    """在目录变更前停用并解绑计划，防止同名新项目继承付费请求。"""
    directory = state.project_manager.project_dir
    target = directory(name)
    ids = [row['id'] for row in state.app_db.list_scheduled_tasks()
           if row['project'] and directory(row['project']) == target]
    state.app_db.pause_project_schedules(ids, '', f'已与项目「{name}」解除关联，需重新创建计划')
    return ids


def _prepare_new_schedules(state: AppState, name: str, job) -> None:
    """仅解绑待建项目最终名称下的遗留计划，已有项目不得受影响。"""
    job.check_cancelled()
    if state.project_manager.project_exists(name):
        raise ValueError(f'项目已存在: {name}')
    ids = _detach_schedules(state, name)
    if ids:
        job.emit_log(f'已停用并解除关联的同名旧计划 {len(ids)} 项')


async def _rename_project(state: AppState, name: str, new_name: str) -> dict:
    manager = state.project_manager
    old_dir = manager.project_dir(name)
    new_dir = manager.project_dir(new_name)

    def check_names():
        if not manager.project_exists(name):
            raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
        if name != new_name and new_dir.exists():
            raise ApiError(409, 'NAME_EXISTS', f'项目名称已存在: {new_name}')

    # 已知冲突直接拒绝，保留当前连接和两个项目的计划。
    await state.run_sync(check_names)
    # 重命名当前打开的项目：先关库并排空后台准备任务（Windows 目录改名要求无占用）
    was_current = _is_current(state, name)
    reopen = state.current_project

    def _rename():
        nonlocal reopen
        check_names()
        # 目标名称遗留的计划始终保持解绑，只迁移原项目的计划。
        _detach_schedules(state, new_name)
        ids = _detach_schedules(state, name)
        try:
            old_dir.rename(new_dir)
        except OSError:
            state.app_db.pause_project_schedules(ids, name, '更名失败，计划已暂停，请核对后启用')
            raise
        reopen = new_name
        state.app_db.pause_project_schedules(ids, new_name, '项目已更名，计划已暂停，请核对后启用')

    def _update_meta():
        db = manager.open_project(new_name)
        if db:
            try:
                db.set_meta('name', new_name)
                db.set_meta('updated_at', datetime.now().isoformat())
                if name != new_name:
                    state.app_db.rename_usage_project(db.get_meta('translation_project_id'), new_name)
            finally:
                db.close()

    if was_current:
        await state.close_project()
    try:
        async with state.pause_name_preparation(name):
            if name != new_name:
                await state.run_sync(_rename)
            await state.run_sync(_update_meta)
    finally:
        if was_current and await state.run_sync(manager.project_exists, reopen):
            await state.open_project(reopen)

    state.logger.info(f'项目已更新: {name} -> {new_name}', panel='projects')
    return {'ok': True, 'name': new_name}


@router.delete('/{name}')
async def delete_project(name: str, state: AppState = Depends(get_state)):
    """删除项目（任务：逐文件进度 + 失败响亮报错）"""
    _check_project_name(state, name)
    if not state.project_manager.project_exists(name):
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')

    async def body(job):
        # 若删除的是当前打开的项目，先关闭其数据库连接，并排空所有后台准备任务（释放 Windows 句柄）
        if _is_current(state, name):
            job.emit_progress(0, '正在关闭当前项目...')
            await state.close_project()


        async with state.pause_name_preparation(name):
            project_dir = state.project_manager.project_dir(name)

            def _delete():
                job.emit_progress(0, '正在统计项目文件...')
                all_files = [f for f in project_dir.rglob('*') if f.is_file()]
                ids = _detach_schedules(state, name)
                if ids:
                    job.emit_log(f'已停用并解除关联的定时计划 {len(ids)} 项')
                total = len(all_files)
                job.emit_progress(0.05, f'正在删除项目文件... (0/{total})')
                for i, f in enumerate(all_files, 1):
                    try:
                        f.unlink()
                    except OSError:
                        pass
                    if i % 20 == 0 or i == total:
                        job.emit_progress(0.05 + (i / total) * 0.85,
                                          f'正在删除项目文件... ({i}/{total})')
                job.emit_progress(0.95, '正在清理项目目录...')
                shutil.rmtree(project_dir, ignore_errors=True)
                return total

            total = await state.run_sync(_delete)
            if project_dir.exists():
                raise RuntimeError(
                    f'项目目录删除失败，文件正被其他程序占用：{project_dir}。'
                    '请关闭占用该目录的程序后重试')
        state.logger.info(f'项目已删除: {name}', panel='projects')
        job.emit_progress(1.0, f'删除完成，共 {total} 个文件')
        return {'deleted': name}

    job = state.jobs.create('project.delete', f'删除项目 {name}',
                            {'name': name}, body)
    return {'job_id': job.id}


@router.get('/{name}/packages')
async def list_packages(name: str, state: AppState = Depends(get_state)):
    _migrate_flat_packages(state, name)
    exports_dir = _exports_dir(state, name)
    packages = []
    for zf in sorted((*exports_dir.glob('*.zip'), *exports_dir.glob('*.apk')),
                     key=lambda p: p.stat().st_mtime, reverse=True):
        st = zf.stat()
        packages.append({'file': zf.name, 'size': st.st_size,
                         'mtime': datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds')})
    return packages


@router.get('/{name}/packages/{file}')
async def download_package(name: str, file: str,
                           state: AppState = Depends(get_state)):
    exports_dir = _exports_dir(state, name).resolve()
    target = (exports_dir / file).resolve()
    # is_relative_to 按路径段比较，避免 startswith 误命中同前缀兄弟目录
    if not target.is_relative_to(exports_dir) or not target.is_file():
        raise ApiError(404, 'NOT_FOUND', '项目包不存在')
    return FileResponse(target, filename=file)


@router.post('/{name}/packages/reveal')
async def reveal_package(name: str, file: str = '',
                         state: AppState = Depends(get_state)):
    """在系统文件管理器中打开该项目的导出目录（传 file 时选中该文件）"""
    import subprocess
    import sys
    exports_dir = _exports_dir(state, name).resolve()
    target = exports_dir
    if file:
        target = (exports_dir / file).resolve()
        if not target.is_relative_to(exports_dir) or not target.is_file():
            raise ApiError(404, 'NOT_FOUND', '项目包不存在')

    if sys.platform.startswith('win'):
        # /select 选中文件；目录则直接打开
        if file:
            subprocess.Popen(['explorer', '/select,', str(target)])
        else:
            subprocess.Popen(['explorer', str(target)])
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', '-R', str(target)] if file
                         else ['open', str(target)])
    else:
        subprocess.Popen(['xdg-open', str(exports_dir)])
    return {'ok': True}
