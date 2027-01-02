"""Persist validated exports for local, model-free retries of failed targets."""
import errno
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from types import SimpleNamespace
from zipfile import BadZipFile

from services import platform_export as build
from services.transfer_progress import ByteProgress, subprogress
from .platform_inputs import _Group, _stamp, capture_inputs
from .projects import _exports_dir

TARGETS = {'pc', 'mac', 'android'}


# 下层异常可能拼接文件名、工具输出或签名信息。前缀仅用于分类，展示内容全部来自常量。
_PACKAGE_ERRORS = (
    (('当前批次已有成品',), '当前批次已有成品，已停止覆盖，请重新发起导出'),
    (('项目或导出快照已改变',), '项目或导出快照已改变，请重新导出'),
    (('缺少原游戏确切版本',), '无法匹配运行库，请核对原游戏引擎版本并安装对应 SDK'),
    (('SDK 缺少 macOS',), 'SDK 缺少 macOS 应用壳或启动器，请安装完整的对应版本 SDK'),
    (('SDK 缺少 Windows',), 'SDK 缺少 Windows 或 Linux x86_64 运行库，请安装完整的对应版本 SDK'),
    (('无法定位 SDK 发行模板', 'SDK 未生成'), '未找到平台发行模板，请检查对应版本 SDK 的平台支持'),
    (('更改脚本没有对应编译结果', '缺少校验后的 Android 脚本字节码', '脚本改写后缺少编译产物'),
     '脚本缺少编译产物，请重新校验并导出游戏'),
    (('请提供对应平台', '原包目标平台', '目标原包的同名脚本', '缺少可核实的共同脚本'),
     '原包缺失或不匹配，请提供同一游戏版本、对应平台的完整原包'),
    (('游戏包路径无效', '游戏文件冲突', '游戏包包含重复', '导出目录中不能有链接'),
     '游戏包路径无效或存在冲突，请检查重复文件、加密文件和链接'),
    (('游戏包超出解压限额', '资源包超出解压限额'), '解压限额或磁盘空间不足，请检查原包大小与可用空间'),
    (('请补充', '安装包缺少', 'APK 分包', 'APK 包名', 'OBB '), '请提供同版本的主 APK 和完整配套资源包'),
    (('签名身份缺失',), '签名身份缺失或包名不符，请恢复原身份或更换签名 ID'),
    (('签名 ID 仅支持',), '签名 ID 仅支持英文、数字、下划线和短横线'),
    (('external 需要',), '外部签名配置不完整，请检查包名、密钥库、别名和口令文件'),
    (('Android 包名无效', 'Android 版本号'), '请检查 Android 包名和版本号'),
    (('下载 Android SDK 前',), '下载 Android SDK 前请阅读并同意 Android SDK 许可协议'),
    (('缺少 Android SDK 组件', '找不到已授权的 Android SDK', 'Android SDK 下载地址'),
     'Android SDK 组件不可用，请检查组件安装和许可授权'),
    (('当前主机没有匹配的 JDK', '受管 JDK', 'JDK 清单'), 'JDK 不可用，请检查主机架构和所需 JDK 版本'),
    (('当前 Linux ARM64',), '当前 Linux ARM64 主机缺少兼容的 AAPT2，请更换构建主机'),
    (('RAPT ', '此版本 RAPT', '未找到此版本 RAPT', '不支持此 Ren’Py 版本'),
     'RAPT 工具不可用，请检查与 Ren’Py 版本的兼容性'),
    (('工具下载', '工具 ZIP', '工具清单', '下载不完整', '服务器未返回请求的区段'),
     '构建工具下载或校验失败，请检查网络后重试'),
    (('启动 APK 超出容量',), '启动 APK 超出容量上限，请减少启动包资源'),
    (('APK ',), 'APK 产物校验失败，请核对应用标识、版本和资源完整性'),
    (('没有可打包的游戏内容', '没有离线资源'), '缺少游戏内容，请检查游戏资源后重新导出'),
    (('构建工具执行超时',), '构建工具执行超时，请检查依赖下载和系统负载后重试'),
    (('构建工具 ',), '构建工具执行失败，请检查对应平台的 SDK 和构建依赖后重试'),
)


def _package_error(exc: Exception) -> str:
    """平台失败在任务结果、错误栏和回放中共用同一条安全提示。"""
    if isinstance(exc, PermissionError):
        return '文件访问被拒绝，请检查目录权限和文件占用后重试'
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return '连接中断或超时，请检查网络和构建依赖后重试'
    if isinstance(exc, BadZipFile):
        return '压缩包损坏或格式无效，请检查平台原包和 SDK 发行模板'
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return '磁盘空间不足，请清理临时目录和导出目录所在磁盘后重试'
    if exc.args and type(exc.args[0]) is str:
        for prefixes, summary in _PACKAGE_ERRORS:
            if exc.args[0].startswith(prefixes):
                return summary
    if isinstance(exc, OSError):
        return '文件读写失败，请检查原包、构建工具和导出目录是否可访问'
    return '平台打包失败，请检查原包、SDK 版本和导出选项后重试'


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


def tree_version(root, check, progress=None, label='正在核对游戏目录', manifests=None):
    result = hashlib.sha256()
    files = []
    total = 0
    stamps = []
    def scan(path):
        check()
        if path.is_symlink() or path.is_junction():
            raise ValueError('项目快照不允许链接')
        if manifests is not None:
            stamps.append((path, _stamp(path)))
        if path.is_dir():
            for child in path.iterdir():
                scan(child)
        elif path.is_file():
            files.append(path)

    scan(root)
    files.sort()
    for path in files:
        check()
        total += path.stat().st_size
    meter = ByteProgress(progress, label, total)
    for path in files:
        check()
        if path.is_symlink() or path.is_junction():
            raise ValueError('项目快照不允许链接')
        result.update(path.relative_to(root).as_posix().encode())
        result.update(build.digest(path, check, meter).encode())
    meter.finish()
    if manifests is not None:
        # 快照包含全部游戏及编辑文件，不能套用 SDK 缓存文件的排除规则。
        content = _Group((), tuple(stamps))
        if not content.unchanged(check):
            raise ValueError('项目或导出快照已改变，请重新导出')
        for target, inputs in manifests.items():
            manifests[target] = replace(inputs, content=content)
    return result.hexdigest()


def _versions(manifests):
    return {target: _fingerprint((inputs.version, inputs.references,
                                  [group.files for group in inputs.groups]))
            for target, inputs in manifests.items()}


def build_inputs(info: dict, check) -> dict[str, str]:
    """同步计算待发布平台的内容指纹，不包含临时缓存和签名秘密。"""
    return _versions(capture_inputs(info, set(info.get('pending', TARGETS)), check))


def _fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def cache_path(state, job_id):
    if not re.fullmatch('[a-f0-9]{12}', job_id):
        raise ValueError('原任务 ID 无效')
    return Path(state.root) / 'cache' / 'platforms' / job_id


def save_state(folder, info):
    staged = folder / 'next.json'
    staged.write_text(json.dumps(info), encoding='utf8')
    staged.replace(folder / 'state.json')


def snapshot(folder, work, edits, source, check, info, progress=None):
    folder.mkdir(parents=True, mode=0o700)
    try:
        content = folder / 'content'
        content.mkdir()
        (work / 'game').rename(content / 'game')
        if edits.exists():
            edits.rename(content / 'edits')
        check()
        manifests = capture_inputs(info, set(info['pending']), check)
        info.update(
            inputs=_versions(manifests),
            source=tree_version(source, check, subprogress(progress, .91, .93), '正在记录游戏目录校验值'),
            snapshot=tree_version(content, check, subprogress(progress, .93, .95), '正在记录导出快照校验值',
                                  manifests),
        )
        save_state(folder, info)
        return manifests
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def package(folder, info, target, output, root, job):
    check = job.check_cancelled
    check()
    name = info['project']
    game = folder / 'content/game'
    sdk = Path(info['sdk'])
    if target == 'android':
        from services.android_build import identity
        identity(info['android'])
    version = build.verify_sdk(info['source_root'], sdk)
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        temp = Path(tmp)
        suffix = 'apk' if target == 'android' else 'zip'
        dest = temp / f'{name}-translated-{info["batch"]}-{target}.{suffix}'
        supplement = info['supplements'].get(target)
        emit = job.emit_progress
        if supplement:
            emit = subprogress(job.emit_progress, .2, 1.)
            from services.target_package import enrich
            game, prefix, count = enrich(supplement, target, temp, Path(info['source_root']),
                                         game, sdk, check, subprogress(job.emit_progress, 0., .2))
            job.emit_log(f'{target} 补充原包独有文件 {count} 个，新增内容保留原文')
        if target == 'android':
            from services.android_build import android
            if info.get('compile_error'):
                raise ValueError('更改脚本没有对应编译结果，请重新校验')
            dest = android(temp, sdk, version, game, folder / 'content/edits', name,
                           dest, root, info['android'], job, progress=emit)
        elif supplement:
            build.repack(supplement, dest, game, target, check, prefix=prefix, progress=emit)
        else:
            build.desktop(temp, sdk, game, name, dest, target, check, progress=emit)
        check()
        if 'inputs' in info:
            manifest = getattr(job, 'manifest', None)
            content = manifest.content if manifest else None
            # 缓存只在本次构建期间生效。目录增删、同长覆盖或缺少清单时按本平台重新核验。
            if manifest is None or not manifest.unchanged(info, target, check):
                manifest = capture_inputs(info, {target}, check)[target]
            if manifest.error or _versions({target: manifest})[target] != info['inputs'].get(target):
                raise ValueError('项目或导出快照已改变，请重新导出')
            if 'snapshot' in info:
                # 同批次即使文件随后被改回也不能证明构建时读到的内容一致。
                if content is None or not content.unchanged(check):
                    raise ValueError('项目或导出快照已改变，请重新导出')
            check()
        final = output / dest.name
        if final.exists():
            raise ValueError('当前批次已有成品，已停止覆盖')
        dest.rename(final)
        return final.name


async def publish(state, job, folder, info, *, start=.95, manifests=None):
    name = info['project']
    out = _exports_dir(state, name)
    failed = {}
    todo = list(info['pending'])
    # 桌面端直接组包，Android 还需准备工具、下载依赖、构建和签名。
    weights = [4 if target == 'android' else 1 for target in todo]
    unit = (.99 - start) / sum(weights) if weights else 0
    for idx, (target, weight) in enumerate(zip(todo, weights)):
        job.check_cancelled()
        span = unit * weight
        base = start + unit * sum(weights[:idx])
        display = {'pc': 'PC', 'mac': 'macOS', 'android': 'Android'}[target]
        job.emit_progress(base, f'正在打包 {display}... ({idx + 1}/{len(todo)})')
        def report(value, text, base=base, span=span):
            job.emit_progress(base + span * value, text)

        scoped = SimpleNamespace(check_cancelled=job.check_cancelled, emit_log=job.emit_log,
                                 emit_progress=report, manifest=(manifests or {}).get(target))
        try:
            if scoped.manifest and scoped.manifest.error:
                raise scoped.manifest.error
            result = await state.run_sync(package, folder, info, target, out, state.root, scoped)
        except Exception as exc:
            job.check_cancelled()
            failed[target] = _package_error(exc)
            job.emit_log(f'{target} 导出失败，{failed[target]}')
            continue
        info['published'][target] = result
        info['pending'].remove(target)
        info['revision'] = info.get('revision', 0) + 1
        await state.run_sync(save_state, folder, info)
        job.emit_log(f'{target} 已生成平台包')
    if not failed:
        await state.run_sync(shutil.rmtree, folder, True)
    job.emit_progress(1., f'本次生成 {len(todo) - len(failed)}/{len(todo)} 个平台包，'
                          f'失败 {len(failed)} 个，累计 {len(info["published"])} 个成品')
    return dict(success=not failed, packages=info['published'], platform_errors=failed,
                failed=len(failed), batch=info['batch'], project=name,
                snapshot_version=_fingerprint(info), revision=info.get('revision', 0))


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
    if (not isinstance(info, dict) or result.get('snapshot_version') != _fingerprint(info)
            or not info.get('project_id')
            or info.get('project_id') != await state.db_call(state.db.get_meta, 'translation_project_id')
            or info.get('generation') != int(await state.db_call(state.db.get_meta, 'workspace_generation') or 1)
            or info.get('revision') != result.get('revision')):
        raise ApiError(409, 'NOT_RESUMABLE', '项目或未完成范围已改变，请重新导出')
    pending = set(info.get('pending', []))
    source = state.project_manager.project_dir(state.current_project) / 'game'
    if (not pending or not pending <= TARGETS or pending != set(result['platform_errors'])
            or pending.intersection(info['published']) or info['project'] != state.current_project
            or info['source_root'] != str(source) or info['batch'] != result['batch']
            or info['db'] != await state.db_call(content_version, state.db)):
        raise ApiError(409, 'NOT_RESUMABLE', '项目或未完成范围已改变，请重新导出')

    async def body(job):
        job.emit_log(f"仅重试 {len(pending)} 个失败平台（{'、'.join(sorted(pending))}），复用已校验的导出快照")
        job.emit_progress(0, '正在核对项目内容...')
        from services.game_fonts import font_manifest
        def checked_manifests():
            raw = json.loads((folder / 'state.json').read_text('utf8'))
            if (_fingerprint(raw) != result['snapshot_version']
                    or list(font_manifest(job.check_cancelled).items()) != list(info['fonts'].items())):
                return None
            manifests = capture_inputs(info, pending, job.check_cancelled)
            if _versions(manifests) != {t: info['inputs'].get(t) for t in pending}:
                return None
            return manifests

        manifests = await state.run_sync(checked_manifests)
        if (state.current_project != info['project']
                or not manifests
                or await state.db_call(content_version, state.db) != info['db']
                or await state.run_sync(tree_version, source, job.check_cancelled,
                                        subprogress(job.emit_progress, .05, .25), '正在核对游戏目录') != info['source']
                or await state.run_sync(tree_version, folder / 'content', job.check_cancelled,
                                        subprogress(job.emit_progress, .25, .45), '正在核对导出快照',
                                        manifests) != info['snapshot']):
            raise ValueError('项目或导出快照已改变，请重新导出')
        return await publish(state, job, folder, info, start=.45, manifests=manifests)

    job = state.jobs.create('export.game', f'重试导出（{state.current_project}）',
                            {'platforms': sorted(pending)}, body, exclusive=True)
    return {'job_id': job.id}
