"""项目 API：列表/编辑/删除/项目包 + 创建/导入/导出 zip（任务系统）"""
import asyncio
import json
import shutil
import tempfile
import uuid
from services.transfer_progress import ExtractionZip, subprogress
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .. import local_picker, originals
from ..access import require_local
from .preferences import preferences
from ..deps import get_state
from ..errors import ApiError
from ..game_upload import GameUploadRoute, StagedFile
from ..project_publish_new import NewProject
from ..project_delete import check_pending_deletion, delete_project_files
from ..project_publication import UpdatePublication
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
                check=job.check_cancelled, source_info=source,
                byte_progress=subprogress(job.emit_progress, .04, .05), label='正在还原 Android 资源')
    else:
        parts = source.get('parts', [])
        mobile = source.get('android', False)
        if parts:
            job.emit_progress(.025, f'正在识别游戏包... ({len(parts)} 个文件)')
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
            start = .025 if parts else .01
            if mobile:
                key = await state.run_sync(originals.archive, state, parts[0].parent, name,
                                           prefs.directory, job, source.get('version', ''), True, parts, start=start)
            else:
                key = await state.run_sync(originals.archive, state, source['dir'], name,
                                           prefs.directory, job, source.get('version', ''), start=start)
        else:
            job.emit_log('本次不备份原游戏')
    if source.get('android'):
        from services.android_runtime import detected_runtime
        runtime = await state.run_sync(detected_runtime, Path(source['dir']))
        if runtime:
            version = '.'.join(map(str, runtime))
            job.emit_log(f'已识别 APK 内的 Ren’Py {version} 运行库，优先按此版本匹配 SDK。')
    return prefs, key


async def _confirm_translation(job, *, updating: bool, target_layer='', other_layers=None,
                               has_target=False, candidates=None, target_name='', can_delete=False):
    body = ('新版本中已有目标语言的译文。您可以导入这些译文，或删除游戏副本中的译本，重新翻译。项目中已保存的人工译文和原游戏不受影响。'
            if updating else '游戏中已有目标语言的译文。您可以导入这些译文，继续翻译剩余内容，也可以删除游戏副本中的译本，从头翻译。原游戏不受影响。')
    payload = dict(title='发现已有译文', body=body, translation_choice='update' if updating else 'create',
                   keep_label='导入已有译文')
    if candidates is not None:
        payload.update(candidates=candidates, can_delete=can_delete, target_layer=target_layer,
                       target_name=target_name, body='请核对并选择需要导入的译文。')
        if other_layers:
            body = ('部分译文需要核对。' if has_target else '请核对已有译文的语言。')
            payload.update(other_layers=other_layers, has_target=has_target,
                           body=body + '未选中的译文不会导入本项目。' + '、'.join(other_layers))
    answer = await job.ask('confirm', payload)
    action = answer.get('action')
    if action == 'keep':
        job.emit_log('已选择保留译本并导入已有译文')
        return answer if candidates is not None else 'keep'
    if action == 'delete' and (candidates is None or can_delete):
        job.emit_log('已选择移除工作副本中的译本')
        return answer if candidates is not None else 'delete'
    if action == 'skip' and candidates is not None:
        job.emit_log('已选择跳过导入')
        return 'skip'
    return 'cancel'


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
        publication = None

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
                        check=job.check_cancelled, label='正在解压游戏文件',
                        byte_progress=subprogress(job.emit_progress, .01, .025),
                        source_info=game_dir_holder)
                game_dir_holder['dir'] = await state.run_sync(_extract)
                job.emit_progress(.025, '解压完成')

            job.check_cancelled()
            prefs, key = await _prepare_original(state, job, name, game_dir_holder, cleanup_paths)
            game_dir = game_dir_holder['dir']
            if not Path(game_dir).exists():
                raise RuntimeError(f'游戏目录不存在: {game_dir}')

            creator = ProjectCreator(state.project_manager, state.logger,
                                     _sdk_path_getter(state),
                                     ensure_sdk=_sdk_ensurer(state, job))

            async def _confirm(count: int, **options):
                job.emit_progress(0.50, f'检测到目标语言译本 {count} 个文件')
                return await _confirm_translation(job, updating=False, **options)

            # 完成提示延至回执落库后，避免发布校验期间先显示成功。
            completion = ''

            def _progress(p, t):
                nonlocal completion
                job.check_cancelled()
                if p >= 1:
                    completion = _project_stage(t)
                else:
                    job.emit_progress(p, _project_stage(t))

            def _created(db):
                _initialize(db, prefs, key)
                _record_game_source(db, game_dir_holder)
                if 'zip_path' in game_dir_holder or game_dir_holder.get('backup_id'):
                    db.set_meta('game_dir', '')

            job.check_cancelled()
            # 建库后同名旧计划就能找到新项目。解绑失败时尚未开始创建，不清理目标目录。
            await state.run_sync(_prepare_new_schedules, state, name, job)
            if state.project_manager.catalog:
                publication = NewProject(state.project_manager.catalog, name, job)
                await state.run_sync(publication.reserve)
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
            if publication:
                await state.run_sync(publication.commit, result)
            job.emit_progress(1.0, completion or '创建成功')
            return result
        except Exception:
            if publication:
                await state.run_sync(publication.finish)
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
    _check_project_name(state, name)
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
    _check_project_name(state, name)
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

        def _publish(staged, result):
            publication = NewProject(state.project_manager.catalog, result['project_name'], job)
            try:
                publication.reserve(staged)
                publication.commit(result, staged)
            except Exception:
                publication.finish()
                raise

        def _do_import():
            with tempfile.TemporaryDirectory() as temp_dir:
                with ExtractionZip(zip_path, subprogress(job.emit_progress, .05, .7),
                                   '正在解压项目包', job.check_cancelled) as zf:
                    total = zf.unpack(temp_dir)
                job.emit_progress(0.7, f'项目包已解压 {total} 项')
                job.emit_progress(0.7, '正在导入项目...')
                return state.project_manager.import_from_zip(
                    temp_dir, name or None, progress=subprogress(job.emit_progress, .7, .99),
                    check=job.check_cancelled,
                    publish=_publish if state.project_manager.catalog else None,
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
    if not state.project_manager.valid_directory(name):
        raise ApiError(400, 'BAD_NAME', '项目目录名称无效，请刷新项目列表后重试')


def _target(state: AppState, name: str, project_id: str = '',
            generation: int | None = None) -> tuple[str, int]:
    """兼容旧名称入口。显式前置条件必须成对提供，排队后再次校验捕获的身份。"""
    _check_project_name(state, name)
    manager = state.project_manager
    if not manager.project_exists(name):
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    pair = manager.catalog.check(name) if manager.catalog else None
    if not pair or not all(pair):
        from contextlib import closing
        with closing(manager.open_project(name)) as db:
            pair = db.get_meta('translation_project_id'), int(db.get_meta('workspace_generation') or 1)
    if (project_id or generation is not None) and pair != (project_id, generation):
        raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
    return pair


async def _resolve(state: AppState, value: str, project_id: str, *, write: bool = True) -> tuple[str, str]:
    catalog = state.project_manager.catalog
    if not catalog:
        raise ApiError(409, 'PROJECT_BUSY', '项目目录尚未就绪，请重启服务')
    return await state.run_sync(catalog.resolve, value, project_id, write=write)


def _require_idle(state: AppState, name: str) -> None:
    # ID 路径经目录解析后再次核对真实项目的运行时，不能依赖中间件的原始路径。
    ws = state.workspaces
    if ws.key(name) in ws.runtimes:
        raise ApiError(409, 'PROJECT_BUSY', '项目仍在使用，请先关闭对应标签')


def _is_current(state: AppState, name: str) -> bool:
    return bool(getattr(state, 'current_project', '') and state.project_manager.project_dir(name)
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
    for rec in active:
        if (rec.get('project') and state.project_manager.project_dir(rec['project'])
                != state.project_manager.project_dir(name)):
            continue
        raise ApiError(
            409, 'PROJECT_BUSY',
            f'有正在进行的任务（{rec.get("label") or rec["kind"]}），'
            '请等待完成或取消后再更新')


def _make_update_body(state: AppState, name: str,
                      game_dir_holder: dict, cleanup_paths: list,
                      target: tuple[str, int] | None = None):
    """版本更新任务体：game_dir_holder['dir'] 在任务内解析（可能先解压 zip）

    ProjectUpdater 在同卷暂存副本工作，完成后再切换正式项目。
    """
    async def body(job):
        from services.project_creation import extract_game_zip
        from services.project_update import ProjectUpdater
        from ..jobs import JobCancelled

        try:
            if target:
                await state.run_sync(_target, state, name, *target)
            # zip 来源：先解压（逐项计数进度）
            if 'zip_path' in game_dir_holder:
                job.emit_progress(0.005, '正在解压游戏文件...')
                # 解压目录名带 uuid：并发任务共用固定目录会互相 rmtree
                extract_dir = _uploads_dir(state) / f'extracted-{uuid.uuid4().hex}'
                cleanup_paths.append(extract_dir)  # 交给 finally 统一清理

                def _extract():
                    return extract_game_zip(
                        game_dir_holder.get('parts', game_dir_holder['zip_path']), extract_dir,
                        check=job.check_cancelled, label='正在解压游戏文件',
                        byte_progress=subprogress(job.emit_progress, .005, .025),
                        source_info=game_dir_holder)
                game_dir_holder['dir'] = await state.run_sync(_extract)
                job.emit_progress(.025, '解压完成')

            _, key = await _prepare_original(state, job, name, game_dir_holder, cleanup_paths)
            game_dir = game_dir_holder['dir']
            if not Path(game_dir).exists():
                raise RuntimeError(f'游戏目录不存在: {game_dir}')

            async def _confirm(count: int, **options):
                job.emit_progress(0.52, f'检测到新版本目标语言译本 {count} 个文件')
                return await _confirm_translation(job, updating=True, **options)

            def _progress(p, t):
                job.check_cancelled()
                if p < 1:
                    job.emit_progress(0.04 + p * 0.94, _project_stage(t))

            def _updated(db):
                _record_game_source(db, game_dir_holder)
                originals.link(db, key)
                if not game_dir_holder.get('backup_id'):
                    db.set_meta('game_dir', '' if 'zip_path' in game_dir_holder else game_dir)

            async with state.pause_name_preparation(name):
                manager = state.project_manager
                publication = UpdatePublication(manager.catalog, name, job) if manager.catalog else None
                try:
                    if publication:
                        manager = await state.run_sync(publication.prepare)
                    updater = ProjectUpdater(manager, state.logger, _sdk_path_getter(state),
                                             ensure_sdk=_sdk_ensurer(state, job))
                    result = await updater.update(
                        name, game_dir, progress=_progress,
                        confirm_official_chinese=_confirm,
                        cancel_event=job.cancel_event, on_updated=_updated)
                    if result.get('cancelled'):
                        raise JobCancelled()
                    if publication:
                        job.emit_progress(.99, '正在校验并发布更新...')
                        await state.run_sync(publication.begin_commit, result)
                        await state.run_sync(publication.switch)
                        await state.run_sync(publication.confirm)
                finally:
                    if publication:
                        await state.run_sync(publication.finish)
            job.emit_progress(1., '更新完成')
            if 'review' in result and 'obsolete' in result:
                job.emit_log(f"待复核 {result['review']} 条，失效 {result['obsolete']} 条")
            from .embedded import schedule_local_scan
            schedule_local_scan(state, name, job)
            return result
        finally:
            await state.run_sync(_cleanup_sources, cleanup_paths)
    return body


@router.post('/{name}/update')
async def update_project(request: Request, name: str, req: UpdateRequest,
                         state: AppState = Depends(get_state),
                         project_id: str = '', generation: int | None = None):
    name, project_id = await _resolve(state, name, project_id)
    _check_update_allowed(state, name)
    target = await state.run_sync(_target, state, name, project_id, generation)
    source = await state.run_sync(_game_input, request, req)

    _require_idle(state, name)
    job = state.jobs.create(
        'project.update', f'更新项目 {name}',
        {'name': name, 'game_dir': req.game_dir},
        _make_update_body(state, name, source, [], target))
    return {'job_id': job.id}


@_game_routes.post('/{name}/update-zip')
async def update_project_zip(name: str, file: UploadFile = File(...),
                             companions: list[UploadFile] | None = File(None),
                             backup: bool | None = Form(None), version: str = Form(''),
                             state: AppState = Depends(get_state),
                             project_id: str = '', generation: int | None = None):
    name, project_id = await _resolve(state, name, project_id)
    _check_update_allowed(state, name)
    target = await state.run_sync(_target, state, name, project_id, generation)

    folder, paths = await _game_upload(state, [file, *(companions or [])])
    try:
        _require_idle(state, name)
        job = state.jobs.create(
            'project.update', f'更新项目 {name}',
            {'name': name, 'zip': file.filename},
            _make_update_body(state, name,
                              {'zip_path': paths[0], 'parts': paths, 'backup': backup,
                               'version': version or Path(file.filename or 'ZIP').stem},
                              [folder], target))  # 解压目录由任务体生成（带 uuid）并自行登记清理
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return {'job_id': job.id}


router.include_router(_game_routes)


@router.get('/{name}/update-report')
async def update_report(name: str, state: AppState = Depends(get_state),
                        project_id: str = '', generation: int | None = None):
    """最近一次版本更新的报告 + 失效译文 + 复核列表"""
    name, project_id = await _resolve(state, name, project_id, write=False)

    def _load():
        db = state.project_manager.open_project(name)
        if not db:
            return None
        try:
            raw = db.get_meta('last_update_report', '')
            report = json.loads(raw) if raw else None
            identity = db.get_meta('translation_project_id')
            version = int(db.get_meta('workspace_generation'))
            if (project_id and project_id != identity) or (generation is not None and generation != version):
                raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
            obsolete = db.get_obsolete()
            if report:
                # 旧项目升级或恢复语言层时，部分历史建议会补入失效表。
                report['obsolete'] = len(obsolete)
            return dict(project_id=identity, generation=version, report=report,
                        obsolete=obsolete, review=db.update_review_preview())
        finally:
            db.close()

    with state.jobs.reserve('project.report', '读取更新报告', name):
        loaded = await state.db_call(_load)
    if loaded is None:
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    return loaded


class ReviewActionRequest(BaseModel):
    action: str  # 'apply' | 'dismiss'
    review_token: str = ''


@router.post('/{name}/update-review/{row_id}')
async def update_review_action(name: str, row_id: int, req: ReviewActionRequest,
                               state: AppState = Depends(get_state),
                               project_id: str = '', generation: int | None = None):
    """复核行操作：apply 把旧译文写入目标条目并标记已译；dismiss 忽略"""
    name, project_id = await _resolve(state, name, project_id)
    if req.action not in ('apply', 'dismiss'):
        raise ApiError(400, 'BAD_ACTION', '操作类型无效，仅支持：应用、忽略')

    def _apply():
        # 新版本可能已读完旧库、正等待用户确认。此时写回即使成功也会被替换或回滚。
        with state.reserve_project_mutation(name):
            _target(state, name, project_id, generation)
            db = state.project_manager.open_project(name)
            if not db:
                return None
            try:
                return db.resolve_update_review(row_id, apply=req.action == 'apply',
                                                expected_token=req.review_token)
            finally:
                db.close()

    with state.jobs.reserve('import.texts', '复核更新译文', name):
        async with state.workspaces.lock_for(name):
            result = await state.run_sync(_apply)
    if result is None:
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    if result == 'not_found':
        raise ApiError(404, 'REVIEW_NOT_FOUND', f'复核条目不存在: {row_id}')
    if result == 'stale':
        raise ApiError(409, 'STALE_PREVIEW', '译文或复核状态已变化，未覆盖当前译文。请重新打开更新报告。')
    return {'ok': True}


@router.post('/{name}/export-zip')
async def export_zip(name: str, state: AppState = Depends(get_state),
                     project_id: str = '', generation: int | None = None):
    name, project_id = await _resolve(state, name, project_id)
    with state.jobs.reserve('project.snapshot', '核对导出项目', name):
        await state.run_sync(_target, state, name, project_id, generation)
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


@router.get('/conflicts', include_in_schema=False)
async def project_conflicts(state: AppState = Depends(get_state)) -> dict:
    """显示最近一次项目目录检查的冲突，无需再次打开项目库。"""
    catalog = state.project_manager.catalog
    return {'duplicates': catalog.conflict_names() if catalog else []}


@router.get('/{identity}/maintenance', include_in_schema=False)
async def project_maintenance(identity: str, response: Response, generation: int = Query(ge=1, le=2**63-1),
                              state: AppState = Depends(get_state)) -> dict:
    """选包和提交前查询稳定身份的即时占用。提交仍须独立获取维护锁。"""
    response.headers['Cache-Control'] = 'no-store'
    reason = await state.workspaces.maintenance_reason(identity, generation)
    return {'available': False, 'reason': reason} if reason else {'available': True}


@router.get('/{name}/meta')
async def project_meta(name: str, state: AppState = Depends(get_state)):
    name, expected = await _resolve(state, name, '', write=False)

    def _load():
        db = state.project_manager.open_project(name)
        if not db:
            return None
        try:
            return db.get_all_meta()
        finally:
            db.close()

    meta = await state.run_sync(_load)
    if not meta:
        raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
    if expected and meta.get('translation_project_id') != expected:
        raise ApiError(409, 'SCOPE_CHANGED', '项目身份或版本已变化，请刷新项目列表')
    return {
        'name': name,
        'project_id': meta.get('translation_project_id', ''),
        'generation': int(meta.get('workspace_generation') or 1),
        'backup_id': meta.get('original_backup', ''),
        'sdk_version': meta.get('sdk_version', ''),
        'sdk_exact': {'1': True, '0': False}.get(meta.get('sdk_exact', '')),
    }


@router.patch('/{name}')
async def edit_project(name: str, req: EditRequest,
                       state: AppState = Depends(get_state),
                       project_id: str = '', generation: int | None = None):
    name, project_id = await _resolve(state, name, project_id)
    new_name = (req.new_name or name).strip()
    if not new_name:
        raise ApiError(400, 'BAD_NAME', '项目名称不能为空')
    _check_project_name(state, name)
    _check_project_name(state, new_name)

    from contextlib import ExitStack
    with ExitStack() as locks:
        _require_idle(state, name)
        # 同时保留两个名字，避免新建或另一次重命名占用目标目录。
        locks.enter_context(state.jobs.reserve('project.rename', '修改项目名称', name))
        if state.project_manager.project_dir(name) != state.project_manager.project_dir(new_name):
            locks.enter_context(state.jobs.reserve('project.rename', '修改项目名称', new_name))
        await state.run_sync(_target, state, name, project_id, generation)
        return await _rename_project(state, name, new_name, pause=not project_id)


def _detach_schedules(state: AppState, name: str) -> list[str]:
    """在目录变更前停用并解绑计划，防止同名新项目继承付费请求。"""
    check_pending_deletion(state.app_db, state.project_manager, name)
    directory = state.project_manager.project_dir
    target = directory(name)
    ids = [row['id'] for row in state.app_db.list_scheduled_tasks()
           if row['project'] and directory(row['project']) == target]
    state.app_db.pause_project_schedules(ids, '', f'已与项目「{name}」解除关联，需重新创建计划')
    return ids


def _prepare_new_schedules(state: AppState, name: str, job) -> None:
    """仅解绑待建项目最终名称下的遗留计划，已有项目不得受影响。"""
    job.check_cancelled()
    _check_project_name(state, name)
    if state.project_manager.project_dir(name).exists():
        raise ValueError(f'项目已存在: {name}')
    ids = _detach_schedules(state, name)
    if ids:
        job.emit_log(f'已停用并解除关联的同名旧计划 {len(ids)} 项')


async def _rename_project(state: AppState, name: str, new_name: str, *, pause: bool) -> dict:
    manager = state.project_manager
    new_dir = manager.project_dir(new_name)

    def check_names():
        if not manager.project_exists(name):
            raise ApiError(404, 'PROJECT_NOT_FOUND', f'项目不存在: {name}')
        if name != new_name and new_dir.exists():
            raise ApiError(409, 'NAME_EXISTS', f'项目名称已存在: {new_name}')

    def _rename():
        check_names()
        # 目标名称遗留的计划始终保持解绑，只迁移原项目的计划。
        _detach_schedules(state, new_name)
        manager.catalog.rename(name, new_name, pause=pause)

    async with state.pause_name_preparation(name):
        if name != new_name:
            await state.run_sync(_rename)

    state.logger.info(f'项目已更新: {name} -> {new_name}', panel='projects')
    return {'ok': True, 'name': new_name}


@router.delete('/{name}')
async def delete_project(name: str, state: AppState = Depends(get_state),
                         project_id: str = '', generation: int | None = None, retain_drafts: str = ''):
    """提交前可取消，提交后仅清理已隔离的目录。"""
    name, project_id = await _resolve(state, name, project_id)
    target = await state.run_sync(_target, state, name, project_id, generation)
    _require_idle(state, name)
    from ..private_drafts import check_retention
    await state.run_sync(check_retention, state.root, target[0], retain_drafts)

    async def body(job):
        job.check_cancelled()
        await state.run_sync(_target, state, name, *target)
        _require_idle(state, name)
        await state.run_sync(check_retention, state.root, target[0], retain_drafts)
        async with state.pause_name_preparation(name):
            job.check_cancelled()
            result = await state.run_sync(delete_project_files, state.app_db, state.project_manager, name, job)
        state.logger.info(f'项目已删除: {name}', panel='projects')
        return result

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
