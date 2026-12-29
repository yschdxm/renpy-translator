"""SDK 下载/安装：手动下载接口与建项/更新/导出的按需下载共用"""
import asyncio
import shutil
import urllib.error
from pathlib import Path


def find_dmg_sdk_root(mount: Path) -> Path | None:
    """定位 dmg 卷内的 SDK 根（含 renpy.sh/renpy.app 的目录）。

    官方 dmg（7.4.11 / 8.5.3 实测）卷根是同名**文件夹**
    （renpy-X.Y.Z-sdk/，.app 在其内一层），并非卷根直接一个 .app；
    也兼容「卷根即 SDK」与「卷根直接是 .app」布局。找不到返回 None，
    由调用方给出明确报错。
    """
    if (mount / 'renpy.sh').exists() or (mount / 'renpy.app').exists():
        return mount
    for child in sorted(mount.iterdir()):
        if child.name.startswith(('.', '[')):  # 跳过 .HFS+ / [HFS+] 卷级隐藏项
            continue
        if child.is_dir() and ((child / 'renpy.sh').exists()
                               or (child / 'renpy.app').exists()):
            return child
    return None


def sdk_package(version: str) -> tuple:
    """按平台/架构选择 SDK 包与解压方式（官网 dl 目录格式）"""
    import platform
    import sys
    if sys.platform == 'win32':
        return f'renpy-{version}-sdk.zip', 'zip'
    if sys.platform == 'darwin':
        return f'renpy-{version}-sdk.dmg', 'dmg'
    if platform.machine().lower() in ('aarch64', 'arm64'):
        return f'renpy-{version}-sdkarm.tar.bz2', 'tarbz2'
    return f'renpy-{version}-sdk.tar.bz2', 'tarbz2'


# 网络类下载失败的重试间隔（秒）：首次失败后最多再试 len 次
_RETRY_DELAYS = (2.0, 4.0, 8.0)

def _sdk_lock(version: str) -> asyncio.Lock:
    """按 (事件循环, 版本) 取锁：手动下载任务与建项/更新/导出里的内联下载
    同版本互斥。

    锁挂在当前事件循环对象上：循环关闭后锁随之释放，不会把绑在旧循环上
    的锁发给新循环（按 id 做键会在测试里撞），也不留全局字典。
    """
    loop = asyncio.get_running_loop()
    locks = getattr(loop, '_rt_sdk_locks', None)
    if locks is None:
        locks = loop._rt_sdk_locks = {}
    lock = locks.get(version)
    if lock is None:
        lock = locks[version] = asyncio.Lock()
    return lock


def _classify_download_error(exc) -> str:
    """下载失败分类：'missing'（官网没有这个版本）/ 'fatal'（确定性失败，
    重试无益）/ 'transient'（网络类，值得重试）。"""
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code == 404:
            return 'missing'
        if exc.code in (408, 425, 429) or exc.code >= 500:
            return 'transient'
        return 'fatal'
    if isinstance(exc, (urllib.error.URLError, OSError)):
        return 'transient'
    return 'fatal'


class ScopedJob:
    """把下载任务体的进度映射进调用方的进度区间。

    只暴露 make_download_body 实际用到的三个成员。
    """

    def __init__(self, job, progress=None):
        self._job = job
        self._progress = progress

    @property
    def cancel_event(self):
        return self._job.cancel_event

    def emit_log(self, text):
        self._job.emit_log(text)

    def emit_progress(self, value, text=''):
        if self._progress is not None:
            self._progress(value, text)
        else:
            self._job.emit_progress(value, text)


def make_download_body(state, version: str, *, locked: bool = False):
    """构造 SDK 下载任务体（下载 → 解压 → 校验），装到 tools/renpy-{version}-sdk。

    手动下载任务体（locked=False）自己获取版本锁；内联下载由
    _download_once 持锁后以 locked=True 调用，不重复加锁。
    """
    async def body(job):
        if locked:
            return await _download_impl(state, version, job)
        async with _sdk_lock(version):
            return await _download_impl(state, version, job)

    return body


async def _download_impl(state, version: str, job):
    import tarfile
    import urllib.request
    import uuid
    import zipfile
    from rt_home import home
    from .jobs import JobCancelled

    def log(msg):
        job.emit_log(msg)
        state.logger.info(msg, panel='settings')

    fname, kind = sdk_package(version)
    url = f'https://www.renpy.org/dl/{version}/{fname}'
    tools_dir = home() / 'tools'
    tools_dir.mkdir(parents=True, exist_ok=True)
    # 临时文件/目录名加 uuid：并发下载同版本不会写坏同一个临时文件
    uniq = uuid.uuid4().hex[:8]
    tmp_pkg = tools_dir / f'.{fname}.{uniq}.part'
    stage_dir = tools_dir / f'.{fname}.{uniq}.tmp'
    sdk_dir = tools_dir / f'renpy-{version}-sdk'
    bak_dir = tools_dir / f'{sdk_dir.name}.{uniq}.bak'

    # ---- 下载（可取消） ----
    job.emit_progress(0, f'正在连接 SDK 下载服务器... ({version})')
    try:
        def _download():
            with urllib.request.urlopen(url, timeout=60) as resp:
                total = int(resp.headers.get('Content-Length') or 0)
                if total <= 0:
                    raise RuntimeError('服务器未返回文件大小（下载链接可能失效）')
                if total >= 1 << 20:
                    unit, suffix = 1 << 20, 'MiB'
                elif total >= 1 << 10:
                    unit, suffix = 1 << 10, 'KiB'
                else:
                    unit, suffix = 1, 'B'
                units = f'{round(total / unit, 2):g}'
                job.emit_progress(0, f'正在下载 SDK... (0/{units} {suffix})')
                with open(tmp_pkg, 'wb') as f:
                    downloaded = 0
                    while True:
                        if job.cancel_event.is_set():
                            raise JobCancelled()
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        if downloaded + len(chunk) > total:
                            raise RuntimeError('SDK 下载大小不符，请重新下载')
                        f.write(chunk)
                        downloaded += len(chunk)
                        shown = f'{round(downloaded / unit, 2):g}'
                        job.emit_progress(
                            downloaded / total * 0.7,
                            f'正在下载 SDK... ({shown}/{units} {suffix})')
                if downloaded != total:
                    raise RuntimeError('SDK 下载大小不符，请重新下载')
                return downloaded

        downloaded = await state.run_sync(_download)
    except BaseException:
        tmp_pkg.unlink(missing_ok=True)
        raise
    log(f'SDK 下载完成，共 {downloaded} 字节')

    # ---- 解压到暂存目录（可取消，逐步进度） ----
    # 先解压+校验，全部成功后再替换旧目录，失败不会弄丢可用的旧 SDK
    def _extract_zip():
        with zipfile.ZipFile(tmp_pkg) as zf:
            infos = zf.infolist()
            total = len(infos)
            for i, info in enumerate(infos, 1):
                if i % 25 == 0 and job.cancel_event.is_set():
                    raise JobCancelled()
                zf.extract(info, stage_dir)
                job.emit_progress(0.7 + (i / total) * 0.24,
                                  f'正在解压 SDK... ({i}/{total})')
            return total

    def _extract_tarbz2():
        with tarfile.open(tmp_pkg, 'r:bz2') as tf:
            members = tf.getmembers()
            total = len(members)
            for i, m in enumerate(members, 1):
                if i % 25 == 0 and job.cancel_event.is_set():
                    raise JobCancelled()
                tf.extract(m, stage_dir, filter='data')
                job.emit_progress(0.7 + (i / total) * 0.24,
                                  f'正在解压 SDK... ({i}/{total})')
            return total

    def _extract_dmg():
        import subprocess
        import tempfile
        mp = Path(tempfile.mkdtemp())
        staged_sdk = stage_dir / sdk_dir.name
        job.emit_progress(.7, '正在挂载 SDK 镜像...')
        subprocess.run(
            ['hdiutil', 'attach', '-nobrowse', '-mountpoint', str(mp),
             str(tmp_pkg)], check=True, capture_output=True)
        try:
            from sdk_manager import unmangle_mac_binaries
            sdk_root = find_dmg_sdk_root(mp)
            if sdk_root is None:
                raise RuntimeError(
                    "安装镜像中未找到 Ren'Py SDK，"
                    "请重新下载或改用 zip 安装包")
            job.emit_progress(0.8, '正在复制 SDK 文件...')
            staged_sdk.mkdir(parents=True, exist_ok=True)
            # 复制 SDK 根的**内容**而非目录本身：staged_sdk 自身必须
            # 是工程根（renpy.sh/lib 顶层），get_renpy_exe 才能命中；
            # 跳过卷级隐藏项（.HFS+ 私有数据、[HFS+]）
            items = [p for p in sdk_root.iterdir() if not p.name.startswith(('.', '['))]
            for i, item in enumerate(items, 1):
                subprocess.run(['cp', '-a', str(item),
                                str(staged_sdk) + '/'], check=True)
                job.emit_progress(.8 + .14 * i / len(items),
                                  f'正在复制 SDK 文件... ({i}/{len(items)})')
            # dmg 为规避公证把平台二进制改名 *.macho +RENPY 头，
            # 不还原则 renpy.sh exec 缺文件（返回码 126）
            unmangle_mac_binaries(staged_sdk)
            # 去掉下载隔离属性，避免 Gatekeeper 拦截
            subprocess.run(['xattr', '-dr', 'com.apple.quarantine',
                            str(staged_sdk)], capture_output=True)
            return len(items)
        finally:
            subprocess.run(['hdiutil', 'detach', str(mp)],
                           capture_output=True)
            shutil.rmtree(mp, ignore_errors=True)

    if kind != 'dmg':
        job.emit_progress(.7, f'正在解压 SDK... ({kind})')
    try:
        count = await state.run_sync({'zip': _extract_zip, 'tarbz2': _extract_tarbz2,
                                      'dmg': _extract_dmg}[kind])
        tmp_pkg.unlink(missing_ok=True)
        log(f"SDK {'复制' if kind == 'dmg' else '解压'}完成，共 {count} 项")

        staged_sdk = stage_dir / sdk_dir.name
        job.emit_progress(.95, '正在校验 SDK...')
        if not state.sdk_manager.is_valid_sdk(staged_sdk):
            raise RuntimeError(
                "解压后未找到可用的 Ren'Py SDK，请重新下载")

        # ---- 校验通过，替换旧目录（先备份，失败则恢复） ----
        job.emit_progress(.98, '正在安装 SDK...')
        if sdk_dir.exists():
            sdk_dir.rename(bak_dir)
        try:
            shutil.move(str(staged_sdk), str(sdk_dir))
        except BaseException:
            if bak_dir.exists():
                bak_dir.rename(sdk_dir)
            raise
        shutil.rmtree(bak_dir, ignore_errors=True)
    except BaseException:
        tmp_pkg.unlink(missing_ok=True)
        shutil.rmtree(stage_dir, ignore_errors=True)
        raise
    shutil.rmtree(stage_dir, ignore_errors=True)

    state.logger.info(f'SDK {version} 就绪', panel='settings')
    job.emit_progress(1.0, 'SDK 就绪')
    return {'sdk_path': str(sdk_dir)}

async def _download_once(state, version: str, job, progress=None) -> None:
    """在版本锁内下载安装指定版本；已安装则直接返回。

    并发调用同一版本时，第二个在锁内复查发现已安装就不再重复下载。
    """
    import sdk_manager
    async with _sdk_lock(version):
        installed = await state.run_sync(sdk_manager.find_installed_sdks)
        if any('.'.join(map(str, v)) == version for v, _ in installed):
            return
        await make_download_body(state, version, locked=True)(
            ScopedJob(job, progress))


def _version_text(version) -> str:
    return '.'.join(map(str, version)) if version else '未知'


def _warn_not_exact(state, job, game_version, used) -> None:
    msg = (f'⚠ 未使用与游戏引擎完全一致的 SDK'
           f'（游戏 {_version_text(game_version)}，实际 {used}）：'
           '模板生成与编译校验可能有偏差；保留的源码将由游戏引擎首次启动时'
           '自行编译，旧引擎下的语法差异这里发现不了')
    job.emit_log(msg)
    state.logger.warning(msg, panel='projects')


def _no_sdk_message(action: str, game_version) -> str:
    need = f"Ren'Py {game_version[0]}.x 的 SDK" if game_version else "Ren'Py SDK"
    return (f'{action}需要 {need}，自动下载未能取得。'
            '请在路径配置页手动下载对应版本的 SDK 后重试')


async def ensure_sdk(state, game_dir, job, *, action: str = '创建',
                     progress=None, retry_delays=_RETRY_DELAYS) -> str:
    """返回可用于该游戏的 SDK 路径，永不返回 ''。

    优先用与游戏引擎版本完全一致的 SDK，没有就下载；下载失败或版本
    不可靠时退回同大版本最新已装（再没有就下载该大版本的常备版本），
    并在任务日志与项目日志里告警。progress 是把下载进度 0..1 映射到
    调用方进度区间的同步回调。retry_delays 是网络类失败的重试间隔。
    """
    import sdk_manager
    from .jobs import JobCancelled

    async def _plan(allow_exact_download):
        gv, exact = await state.run_sync(
            sdk_manager.detect_engine_version_info, Path(game_dir))
        installed = await state.run_sync(sdk_manager.find_installed_sdks)
        return gv, sdk_manager.plan_sdk(
            installed, gv, exact, allow_exact_download=allow_exact_download)

    failed = set()

    async def _try_download(version):
        """下载并返回安装后的路径；失败返回 None，取消原样上抛。

        网络类失败按 retry_delays 重试；版本不存在与确定性失败直接放弃。
        失败过的版本记下来：兜底决策若又指向它（游戏版本恰等于常备版本）
        不再重复下载。
        """
        if version in failed:
            return None
        for attempt in range(1 + len(retry_delays)):
            try:
                await _download_once(state, version, job, progress)
                break
            except JobCancelled:
                raise
            except Exception as e:
                kind = _classify_download_error(e)
                reason = f'HTTP {e.code}' if isinstance(e, urllib.error.HTTPError) else type(e).__name__
                if kind == 'transient' and attempt < len(retry_delays):
                    delay = retry_delays[attempt]
                    job.emit_log(
                        f'下载 SDK {version} 失败（{reason}），'
                        f'{delay:.0f} 秒后重试（{attempt + 1}/{len(retry_delays)}）')
                    if await asyncio.to_thread(job.cancel_event.wait, delay):
                        raise JobCancelled()
                    continue
                failed.add(version)
                if kind == 'missing':
                    job.emit_log(f'⚠ 官网没有 Ren\'Py SDK {version}，改用兜底')
                else:
                    job.emit_log(f'下载 SDK {version} 失败（{reason}）')
                return None
        installed = await state.run_sync(sdk_manager.find_installed_sdks)
        return next((str(p) for v, p in installed
                     if '.'.join(map(str, v)) == version), None)

    job.check_cancelled()
    job.emit_log('正在匹配游戏引擎与 SDK 版本...')
    gv, plan = await _plan(True)
    if plan['path']:
        job.emit_log(f"使用已安装的 SDK {_version_text(plan['version'])}")
        if not plan['exact']:
            _warn_not_exact(state, job, gv, _version_text(plan['version']))
        return plan['path']

    if plan['download']:
        path = await _try_download(plan['download'])
        if path:
            if plan['reason'] != 'exact-missing':
                _warn_not_exact(state, job, gv, plan['download'])
            return path
        if plan['reason'] != 'exact-missing':
            raise RuntimeError(_no_sdk_message(action, gv))

    # 精确版本取不到：不再建议下载它，重新决策（可能已有同大版本可用）
    job.check_cancelled()
    gv, plan = await _plan(False)
    if plan['path']:
        job.emit_log(f"使用已安装的 SDK {_version_text(plan['version'])}")
        if not plan['exact']:
            _warn_not_exact(state, job, gv, _version_text(plan['version']))
        return plan['path']
    if plan['download']:
        path = await _try_download(plan['download'])
        if path:
            _warn_not_exact(state, job, gv, plan['download'])
            return path

    raise RuntimeError(_no_sdk_message(action, gv))
