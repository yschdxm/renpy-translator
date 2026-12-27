"""Persist validated exports for local, model-free retries of failed targets."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from services import platform_export as build
from .projects import _exports_dir

TARGETS = {'pc', 'mac', 'android'}


def content_version(db):
    data = [db.get_all_meta(), db.get_all_dialogues(), db.get_all_ui_texts(),
            db.get_characters(), db.get_marked_embedded(), db.get_table_marked_embedded()]
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def scope_version(db):
    # Exclude bookkeeping that the exporter itself writes while assembling the files.
    values = [db.get_meta('translation_target_locale'), db.get_meta('tl_target_language'),
              db.get_meta('font_default'), db.get_meta('font_replacements'),
              db.get_all_dialogues(), db.get_all_ui_texts(), db.get_characters()]
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def tree_version(root, check):
    result = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        check()
        if path.is_symlink() or path.is_junction():
            raise ValueError('项目快照不允许链接')
        if path.is_file():
            result.update(path.relative_to(root).as_posix().encode())
            result.update(build.digest(path).encode())
    return result.hexdigest()


def cache_path(state, job_id):
    if not re.fullmatch('[a-f0-9]{12}', job_id):
        raise ValueError('原任务 ID 无效')
    return Path(state.root) / 'cache' / 'platforms' / job_id


def save_state(folder, info):
    staged = folder / 'next.json'
    staged.write_text(json.dumps(info), encoding='utf8')
    staged.replace(folder / 'state.json')


def snapshot(folder, work, edits, source, check, info):
    folder.mkdir(parents=True, mode=0o700)
    try:
        content = folder / 'content'
        content.mkdir()
        (work / 'game').rename(content / 'game')
        if edits.exists():
            edits.rename(content / 'edits')
        info.update(source=tree_version(source, check), snapshot=tree_version(content, check))
        save_state(folder, info)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def package(folder, info, target, output, root, job):
    check = job.check_cancelled
    check()
    name = info['project']
    game = folder / 'content/game'
    sdk = Path(info['sdk'])
    version = build.verify_sdk(info['source_root'], sdk)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        temp = Path(tmp)
        suffix = 'apk' if target == 'android' else 'zip'
        dest = temp / f'{name}-translated-{info["batch"]}-{target}.{suffix}'
        supplement = info['supplements'].get(target)
        if supplement:
            from services.target_package import enrich
            game, prefix, count = enrich(supplement, target, temp, Path(info['source_root']),
                                         game, sdk, check)
            job.emit_log(f'{target} 补充原包独有文件 {count} 个，新增内容保留原文')
        if target == 'android':
            from services.android_build import android
            if info.get('compile_error'):
                raise ValueError('更改脚本没有对应编译结果，请重新校验')
            dest = android(temp, sdk, version, game, folder / 'content/edits', name,
                           dest, root, info['android'], job)
        elif supplement:
            build.repack(supplement, dest, game, target, check, prefix=prefix)
        else:
            build.desktop(temp, sdk, game, name, dest, target, check)
        check()
        final = output / dest.name
        if final.exists():
            raise ValueError('当前批次已有成品，已停止覆盖')
        dest.rename(final)
        return final.name


async def publish(state, job, folder, info):
    name = info['project']
    out = _exports_dir(state, name)
    failed = {}
    todo = list(info['pending'])
    for idx, target in enumerate(todo):
        job.check_cancelled()
        job.emit_progress(.91 + .08 * idx / len(todo), f'正在打包 {target}…')
        try:
            result = await state.run_sync(package, folder, info, target, out, state.root, job)
        except Exception as exc:
            job.check_cancelled()
            reason = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else type(exc).__name__
            failed[target] = reason
            job.emit_log(f'{target} 导出失败，{reason}')
            continue
        info['published'][target] = result
        info['pending'].remove(target)
        await state.run_sync(save_state, folder, info)
        job.emit_log(f'{target} 已生成 {result}')
    if not failed:
        await state.run_sync(shutil.rmtree, folder, True)
    job.emit_progress(1., f'已生成 {len(info["published"])} 个平台包，失败 {len(failed)} 个')
    return dict(success=not failed, packages=info['published'], platform_errors=failed,
                failed=len(failed), batch=info['batch'], project=name)


async def retry(state, original):
    from ..errors import ApiError
    record = state.app_db.get_job(original)
    result = (record or {}).get('result') or {}
    if (not record or record['kind'] != 'export.game' or record['status'] != 'failed'
            or result.get('project') != state.current_project or not result.get('platform_errors')):
        raise ApiError(409, 'NOT_RESUMABLE', '未找到此项目的失败平台')
    folder = cache_path(state, result['batch'])
    try:
        info = json.loads((folder / 'state.json').read_text('utf8'))
    except (OSError, ValueError):
        raise ApiError(409, 'NOT_RESUMABLE', '导出快照已不可用')
    pending = set(info.get('pending', []))
    source = state.project_manager.project_dir(state.current_project) / 'game'
    if (not pending or not pending <= TARGETS or pending != set(result['platform_errors'])
            or pending.intersection(info['published']) or info['project'] != state.current_project
            or info['source_root'] != str(source) or info['batch'] != result['batch']
            or info['db'] != await state.db_call(content_version, state.db)):
        raise ApiError(409, 'NOT_RESUMABLE', '项目或未完成范围已改变，请重新导出')

    async def body(job):
        if (state.current_project != info['project']
                or await state.db_call(content_version, state.db) != info['db']
                or await state.run_sync(tree_version, source, job.check_cancelled) != info['source']
                or await state.run_sync(tree_version, folder / 'content', job.check_cancelled) != info['snapshot']):
            raise ValueError('项目或导出快照已改变，请重新导出')
        return await publish(state, job, folder, info)

    job = state.jobs.create('export.game', f'重试导出（{state.current_project}）',
                            {'platforms': sorted(pending)}, body, exclusive=True)
    return {'job_id': job.id}
