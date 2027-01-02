"""Ren'Py SDK 管理器 - 负责调用 Ren'Py SDK 功能"""

import ast
import os
import re
import sys
import subprocess
import tempfile
import time
from pathlib import Path

from proc_registry import track, untrack

# __init__.py 里 version_tuple = (7, 4, 9, vc_version) 字面量（可能多支）
# 行首锚定：排除注释/字符串里的 version_tuple 示例误命中
_VER_TUPLE_RE = re.compile(
    r'^\s*version_tuple\s*=\s*\((\d+),\s*(\d+),\s*(\d+)', re.MULTILINE)
# 8.x 的 __init__.py 版本是动态计算的，改从 SDK 目录名解析
_DIR_NAME_RE = re.compile(r'renpy-(\d+)\.(\d+)\.(\d+)-sdk')
# 8.x 的 vc_version.py：version = '8.5.3.26051504'（行首锚定，version_name
# 不是版本号）。7.x 的 vc_version.py 只有 vc_version = 2266，匹配不到
_VC_VERSION_RE = re.compile(
    r"^version\s*=\s*['\"](\d+)\.(\d+)\.(\d+)", re.MULTILINE)
# 发行包 .sh 启动器的运行时标记：PYTHON="py3"
_PY_LAUNCHER_RE = re.compile(r'PYTHON="py(\d)"')
# lib/ 下的 Python 运行时目录：py2-*/py3-*（8.x）、python2.x/python3.x、
# 7.3.x 发行包的 pythonlib2.x
_PY_LIB_DIR_RE = re.compile(r'^(?:py([23])-|python(?:lib)?([23]))')


def _script_version(base: Path) -> tuple | None:
    """游戏构建时写入的 game/script_version.txt → (major, minor, patch)。

    distribute.rpy 打包时写 repr(renpy.version_tuple[:-1])，是「游戏用
    哪个引擎构建」的最直接证据。读不出返回 None。
    """
    try:
        text = (base / 'game' / 'script_version.txt').read_text(
            encoding='utf-8', errors='ignore')
        v = ast.literal_eval(text.strip())
    except (OSError, ValueError, SyntaxError):
        return None
    if (isinstance(v, tuple) and len(v) >= 3
            and all(isinstance(i, int) for i in v[:3])):
        return tuple(v[:3])
    return None


def _version_from_match(m) -> tuple | None:
    """正则分组 → 版本元组；数字串超长（int() 的位数上限）等畸形输入
    返回 None——探测读的是不可信的游戏包内容，不得抛异常。"""
    try:
        return tuple(int(g) for g in m.groups())
    except ValueError:
        return None


def _vc_version(base: Path) -> tuple | None:
    """renpy/vc_version.py 的 version = 'X.Y.Z.BUILD' → (X, Y, Z)。

    8.x 的 renpy/__init__.py 版本是动态计算的，没有 version_tuple 字面量，
    构建时生成的 vc_version.py 是 8.x 发行包里最直接的版本证据。读不出
    或匹配不到（7.x 形态）返回 None。
    """
    try:
        text = (base / 'renpy' / 'vc_version.py').read_text(
            encoding='utf-8', errors='ignore')
    except OSError:
        return None
    m = _VC_VERSION_RE.search(text)
    if not m:
        return None
    return _version_from_match(m)


def _runtime_python_major(base: Path) -> int | None:
    """发行包/SDK 自带运行时的 Python 大版本，认不出返回 None。

    lib/ 目录命名：8.x 是 py3-*/python3.x，7.x 是 py2-*/python2.7
    （更老布局的裸平台目录 windows-x86_64 等必配 python2.7）；认不出
    再看根目录 .sh 启动器的 PYTHON="pyN" 标记。
    """
    try:
        names = [(p.name or '').lower() for p in (base / 'lib').iterdir()]
    except OSError:
        names = []
    for n in names:
        m = _PY_LIB_DIR_RE.match(n)
        if m:
            return int(m.group(1) or m.group(2))
    try:
        shs = list(base.glob('*.sh'))
    except OSError:
        shs = []
    for sh in shs:
        try:
            m = _PY_LAUNCHER_RE.search(
                sh.read_text(encoding='utf-8', errors='ignore'))
        except OSError:
            continue
        if m:
            return int(m.group(1))
    return None


def detect_engine_version_info(base) -> tuple[tuple | None, bool]:
    """探测 Ren'Py 引擎版本，返回 (版本元组或 None, 是否精确)。

    base: 游戏目录或 SDK 目录。判定顺序：
    1. SDK 目录名 renpy-X.Y.Z-sdk——安装器命名契约，SDK 目录最可靠
       （8.x 新版 __init__.py 版本动态计算没有字面量，更早的双分支
       字面量对 SDK 目录反而有误判风险）
    2. Android 发行包内的运行库版本（移植包可能保留旧版脚本标记）
       其次是 game/script_version.txt——游戏构建时 distribute.rpy 写入的
       版本元组，比引擎源码更早可得（源码可被剥离）
    3. renpy/vc_version.py 的 version = 'X.Y.Z.BUILD'——8.x 发行包的
       版本证据（8.x 的 __init__.py 没有字面量）
    4. renpy/__init__.py 的 version_tuple 字面量。7.5/8.0 共用源码是
       if PY2:（7.x）/ else:（8.x）双分支两支字面量，按发行包自带
       运行时取对应分支——误取 PY2 支会把 8.x 游戏判成 7.x，拿 7.x
       SDK（Python 2.7）去 parse f-string/nearrect 等 8.x 语法直接
       解析失败（Motherless-0.26.1 实测）
    5. 仅 lib/ 运行时可判（源码与版本元组都被剥离）→ 按大版本合成
       (7, 0, 0)/(8, 0, 0)，minor/patch 无意义、仅供 SDK 大版本路由

    前四种是精确版本（True）；合成值与 None 不是精确版本（False）——
    调用方不得拿合成值去下载"精确版本"的 SDK。
    """
    base = Path(base)
    m = _DIR_NAME_RE.fullmatch(base.name)
    if m:
        ver = _version_from_match(m)
        if ver is not None:
            return ver, True
    from services.android_runtime import detected_runtime
    runtime = detected_runtime(base)
    if runtime:
        return runtime, True
    sv = _script_version(base)
    if sv:
        return sv, True
    vc = _vc_version(base)
    if vc:
        return vc, True
    text = ''
    try:
        text = (base / 'renpy' / '__init__.py').read_text(
            encoding='utf-8', errors='ignore')
    except OSError:
        pass
    matches = list(_VER_TUPLE_RE.finditer(text))
    literals = [_version_from_match(m) for m in matches]
    if len(matches) == 1 and literals[0] is not None:
        return literals[0], True
    if matches:
        # 双分支共用源码：PY2 支在前（7.x）、else 支在后（8.x），
        # 取哪支由发行包自带的 Python 运行时决定
        py = _runtime_python_major(base)
        chosen = literals[-1] if py == 3 else literals[0]
        if chosen is not None:
            return chosen, True
    # 版本信息全无（引擎源码被剥离的快照）：仅按运行时给大版本合成值，
    # 让 SDK 选择走对大版本——比 None（调用方默认 8.x）稳：7.x 游戏
    # 剥壳后误用 8.x SDK 会重蹈 Motherless 式解析失败
    py = _runtime_python_major(base)
    if py:
        return (7 if py == 2 else 8, 0, 0), False
    return None, False


def detect_engine_version(base) -> tuple | None:
    """探测 Ren'Py 引擎版本 (major, minor, patch)；判定顺序见
    detect_engine_version_info。"""
    return detect_engine_version_info(base)[0]


# 常备 SDK 默认版本：8.x 跟随当前稳定版；7.x 为 7.4 系列最终维护版
# （Ren'Py 7 已停更，读 7.x 游戏的 .rpyc 必须用它）
DEFAULT_SDK_8 = '8.5.3'
DEFAULT_SDK_7 = '7.4.11'


def unmangle_mac_binaries(sdk_path) -> int:
    """还原 dmg 分发的 .macho 平台二进制，返回还原个数（幂等）。

    Ren'Py 打 macOS dmg 时为规避公证，把未签名二进制改名为 *.macho
    并加 5 字节 "RENPY" 头（见 launcher/game/distribute.rpy）；官方靠
    renpy.app 启动时 launcher（mac.rpy）剥头改回。我们 headless 直接
    跑 renpy.sh，不经 GUI——不还原则 `lib/<平台>/renpy` 缺失，
    renpy.sh line61 exec 直接 ENOENT（用户报错：生成失败 返回码 126）。

    找不到 *.macho（zip/Windows 布局）时零副作用；无 RENPY 头的
    .macho 只改名不剥数据（避免误伤）。
    """
    sdk_path = Path(sdk_path)
    count = 0
    for macho in sdk_path.rglob('*.macho'):
        try:
            data = macho.read_bytes()
        except OSError:
            continue
        # mac.rpy 无条件跳过 5 字节；此处仅在头存在时剥，更稳
        body = data[5:] if data.startswith(b'RENPY') else data
        target = macho.with_suffix('')  # renpy.macho → renpy
        try:
            target.write_bytes(body)
            target.chmod(0o755)
            macho.unlink()
            count += 1
        except OSError:
            continue
    return count


def find_installed_sdks() -> list:
    """扫描默认目录下已安装的 SDK，返回 [(version_tuple, path)]。

    覆盖：数据根与 exe 目录下的 tools/renpy-*-sdk、exe 目录下的
    renpy-*-sdk（开发态仓库根）。不支持自定义目录。
    """
    from rt_home import resources
    mgr = SDKManager()
    found, seen = [], set()

    def _add(path):
        path = Path(path)
        key = str(path.resolve())
        if key in seen or not mgr.is_valid_sdk(path):
            return
        v = detect_engine_version(path)
        if v:
            seen.add(key)
            found.append((v, path))

    for base in resources():
        tools = base / 'tools'
        if tools.is_dir():
            for cand in sorted(tools.glob('renpy-*-sdk')):
                _add(cand)
        for cand in sorted(base.glob('renpy-*-sdk')):
            _add(cand)
    return found


def pick_sdk(installed: list, game_version=None) -> str:
    """按游戏版本挑 SDK：精确 x.y.z → 同大版本最新 → ''。

    installed: [(version_tuple, path)]，find_installed_sdks 的形状。
    game_version: (x, y, z) 或 None。None（无游戏上下文/探测失败）时
    8.x 最新优先，再任意最新——与旧版 sdk_paths 语义一致。
    同大版本多装时精确匹配优先：游戏 8.3.2 就该用 8.3.2，
    不能因为装了 8.5.3 就永远轮不到它（用户按游戏装 SDK 的场景）。
    """
    if not installed:
        return ''
    if game_version:
        gv = tuple(game_version)
        exact = [p for v, p in installed if tuple(v) == gv]
        if exact:
            return str(exact[0])
        same_major = [(v, p) for v, p in installed if v[0] == gv[0]]
        if same_major:
            return str(max(same_major, key=lambda t: t[0])[1])
        return ''
    eight = [(v, p) for v, p in installed if v[0] == 8]
    if eight:
        return str(max(eight, key=lambda t: t[0])[1])
    return str(max(installed, key=lambda t: t[0])[1])


def default_sdk_for(major: int) -> str:
    """大版本常备 SDK 版本号：8 → DEFAULT_SDK_8，7 → DEFAULT_SDK_7，
    其余大版本没有常备 SDK，返回 ''。"""
    if major == 8:
        return DEFAULT_SDK_8
    if major == 7:
        return DEFAULT_SDK_7
    return ''


def _installed_version(installed: list, path: str) -> tuple | None:
    return next((tuple(v) for v, p in installed if str(p) == path), None)


def plan_sdk(installed: list, game_version=None, exact: bool = True,
             allow_exact_download: bool = True) -> dict:
    """按游戏版本规划 SDK 取用（纯函数，无 IO）。

    installed: [(version_tuple, path)]，find_installed_sdks 的形状。
    game_version: (x, y, z) 或 None。exact: 版本是否精确（合成值不算）。
    allow_exact_download: 精确版本未装时是否建议下载它。

    返回 {'path', 'version', 'exact', 'download', 'reason'}：
    - path 非空：直接用这个已安装 SDK，exact 表示它是否与游戏版本一致
    - download 非空：需要先下载这个版本号，reason 说明原因
      （exact-missing / major-missing / unknown-version）
    - 两者都为空：该大版本没有常备 SDK，无路可走
    """
    gv = tuple(game_version) if game_version else None

    if gv is not None:
        if exact:
            hit = [p for v, p in installed if tuple(v) == gv]
            if hit:
                return {'path': str(hit[0]), 'version': gv, 'exact': True,
                        'download': '', 'reason': 'exact'}
            # 只对有常备 SDK 的大版本（7/8）建议下载精确版本；其余大版本
            # 不在支持范围，不给出下载建议
            if allow_exact_download and default_sdk_for(gv[0]):
                return {'path': '', 'version': None, 'exact': False,
                        'download': '.'.join(map(str, gv)),
                        'reason': 'exact-missing'}
        path = pick_sdk(installed, gv)
        if path:
            ver = _installed_version(installed, path)
            return {'path': path, 'version': ver,
                    'exact': bool(exact and ver == gv),
                    'download': '', 'reason': 'same-major'}
        return {'path': '', 'version': None, 'exact': False,
                'download': default_sdk_for(gv[0]), 'reason': 'major-missing'}

    path = pick_sdk(installed, None)
    if path:
        return {'path': path, 'version': _installed_version(installed, path),
                'exact': False, 'download': '', 'reason': 'unknown-version'}
    return {'path': '', 'version': None, 'exact': False,
            'download': DEFAULT_SDK_8, 'reason': 'unknown-version'}


def _win_process_table() -> list:
    """当前进程表 [(pid, ppid, 镜像路径或 None, 创建时间 Unix 秒或 0)]。

    只读：Toolhelp 快照 + 进程句柄查询。快照失败返回 []。
    """
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ('dwSize', wintypes.DWORD),
            ('cntUsage', wintypes.DWORD),
            ('th32ProcessID', wintypes.DWORD),
            ('th32DefaultHeapID', ctypes.c_size_t),
            ('th32ModuleID', wintypes.DWORD),
            ('cntThreads', wintypes.DWORD),
            ('th32ParentProcessID', wintypes.DWORD),
            ('pcPriClassBase', ctypes.c_long),
            ('dwFlags', wintypes.DWORD),
            ('szExeFile', wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.Process32FirstW.argtypes = [wintypes.HANDLE,
                                         ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.Process32NextW.argtypes = [wintypes.HANDLE,
                                        ctypes.POINTER(PROCESSENTRY32W)]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL,
                                     wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [
        ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def _image_and_start(handle):
        size = wintypes.DWORD(32768)
        buf = ctypes.create_unicode_buffer(32768)
        created = wintypes.FILETIME()
        if not (kernel32.QueryFullProcessImageNameW(handle, 0, buf,
                                                    ctypes.byref(size))
                and kernel32.GetProcessTimes(
                    handle, ctypes.byref(created),
                    ctypes.byref(wintypes.FILETIME()),
                    ctypes.byref(wintypes.FILETIME()),
                    ctypes.byref(wintypes.FILETIME()))):
            return None, 0.0
        ticks = (created.dwHighDateTime << 32) | created.dwLowDateTime
        return buf.value, ticks / 10_000_000 - 11644473600

    table = []
    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return []
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            pid = entry.th32ProcessID
            ppid = entry.th32ParentProcessID
            name = entry.szExeFile
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
            image, started = None, 0.0
            if name.lower().endswith('.exe'):
                handle = kernel32.OpenProcess(0x1000, False, pid)
                if handle:
                    try:
                        image, started = _image_and_start(handle)
                    finally:
                        kernel32.CloseHandle(handle)
            table.append((pid, ppid, image, started))
    finally:
        kernel32.CloseHandle(snapshot)
    return table


def _win_sdk_pids(sdk_root: Path, since: float) -> list:
    """镜像位于 sdk_root 下、且创建时间不早于 since（Unix 秒）的进程 PID。"""
    root = os.path.normcase(os.path.abspath(str(sdk_root))) + os.sep
    return [pid for pid, _ppid, image, started in _win_process_table()
            if image and started >= since
            and os.path.normcase(os.path.abspath(image)).startswith(root)]


def _win_stray_pids(sdk_root: Path, since: float, root_pid: int) -> list:
    """这次 SDK 运行留下的后续进程 PID（Windows）。

    游戏脚本 renpy.quit(relaunch=True) 自我重启时，重启出的进程由已退出的
    中间进程派生，按父子链从 launcher 找不到；这里按"镜像在 SDK 目录下、
    启动之后创建、父进程已退出（孤儿）或父进程就是 launcher"认领，再带上
    它们的后代。同一个 SDK 上别的运行（父进程还活着）不算。
    """
    table = _win_process_table()
    alive = {pid for pid, _ppid, _image, _started in table}
    children = {}
    for pid, ppid, _image, _started in table:
        children.setdefault(ppid, []).append(pid)
    root = os.path.normcase(os.path.abspath(str(sdk_root))) + os.sep

    pids, stack = [], []
    for pid, ppid, image, started in table:
        if pid == root_pid or not image or started < since:
            continue
        if not os.path.normcase(os.path.abspath(image)).startswith(root):
            continue
        if ppid == root_pid or ppid not in alive:
            stack.append(pid)
    while stack:
        pid = stack.pop()
        if pid in pids:
            continue
        pids.append(pid)
        stack.extend(children.get(pid, ()))
    return pids


def _posix_group_alive(pgid: int) -> bool:
    """进程组里是否还有存活进程（POSIX）。"""
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _kill_descendants(root_pid: int, sdk_root: Path, since: float) -> None:
    """杀掉 SDK 留下的后续进程（取消/超时兜底）。"""
    if sys.platform == 'win32':
        for pid in _win_stray_pids(sdk_root, since, root_pid):
            try:
                subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'],
                               capture_output=True, timeout=10)
            except Exception:
                pass
        return

    import signal
    for sig, grace in ((signal.SIGTERM, 3.0), (signal.SIGKILL, 0.0)):
        try:
            os.killpg(root_pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline and _posix_group_alive(root_pid):
            time.sleep(0.2)


class SDKManager:
    """Ren'Py SDK 管理器"""

    def __init__(self, sdk_path: str = ""):
        self.sdk_path = Path(sdk_path) if sdk_path else None

    def is_valid_sdk(self, path: Path) -> bool:
        """检查是否是有效的 Ren'Py SDK"""
        # 检查必要的文件是否存在
        renpy_exe = self.get_renpy_exe(path)
        return renpy_exe.exists()

    def get_renpy_exe(self, sdk_path: Path = None) -> Path:
        """获取 renpy 可执行文件路径（多候选：Linux SDK 根的 renpy.sh、
        macOS .app 内脚本/二进制等）"""
        if sdk_path is None:
            sdk_path = self.sdk_path

        if sys.platform == 'win32':
            return sdk_path / 'renpy.exe'

        for rel in ('renpy.sh',
                    'renpy.app/Contents/MacOS/renpy.sh',
                    'renpy.app/Contents/MacOS/renpy'):
            p = sdk_path / rel
            if p.exists():
                return p
        # 都不存在时返回默认路径（is_valid_sdk 判定失败，错误信息含路径）
        return sdk_path / 'renpy.sh'

    # 仅对已识别的 SDK 内部故障重启子进程，共用同一尝试上限。
    _CRASH_RETRIES = 3
    _ACCESS_VIOLATION = 0xC0000005  # 3221225477（有符号为 -1073741819）

    @staticmethod
    def _lexer_crash(output: str) -> bool:
        # 8.3.4 解析 translate 时曾在行号与块长度的整数比较中拿到 Lexer 和 bool。
        # 只匹配这条内部调用链，不吞掉任何带脚本位置的错误。
        return ("TypeError: '>=' not supported between instances of 'Lexer' and 'bool'" in output
                and not re.search(r'File "[^"\n]+\.rpym?", line \d+', output)
                and bool(re.search(
                    r'renpy/parser\.py", line \d+, in translate_statement\s+l\.advance\(\)\s+'
                    r'File "[^"\n]*renpy/lexer\.py", line \d+, in advance\s+'
                    r'if self\.line >= len\(self\.block\):\s+TypeError:',
                    output.replace('\\', '/'))))

    def generate_translations(self, game_dir: str, language: str = "chinese",
                              cancel_event=None) -> dict:
        """调用 Ren'Py 生成翻译文件

        Args:
            game_dir: 游戏目录路径
            language: 目标语言
            cancel_event: 可选 threading.Event，置位时终止子进程并返回
                {'success': False, 'cancelled': True, ...}

        Returns:
            {'success': bool, 'message': str, 'output': str}
            取消时额外含 'cancelled': True
        """
        if not self.sdk_path:
            return {'success': False, 'message': '未配置 Ren\'Py SDK 路径', 'output': ''}

        # 自愈：dmg 副本（含用户手动放入的存量安装）里 *.macho 未还原
        # 会让 renpy.sh exec 缺文件（返回码 126）——幂等，正常 SDK 零开销
        unmangle_mac_binaries(self.sdk_path)

        renpy_exe = self.get_renpy_exe()
        if not renpy_exe.exists():
            return {'success': False, 'message': f'找不到 {renpy_exe}', 'output': ''}

        # 构建命令 - 使用正确的 translate 命令
        cmd = [str(renpy_exe), str(game_dir), "translate", language]

        for attempt in range(1, self._CRASH_RETRIES + 1):
            result = self._run_once(cmd, language, cancel_event)
            rc = result.pop('returncode', 0)
            if result['success'] or result.get('cancelled'):
                return result
            if rc & 0xFFFFFFFF == self._ACCESS_VIOLATION:
                reason = '访问冲突崩溃（0xC0000005）'
            elif rc == 1 and self._lexer_crash(result['output']):
                reason = '翻译脚本解析器内部异常'
            else:
                return result
            if attempt < self._CRASH_RETRIES:
                print(f'[SDK] Ren’Py {reason}，'
                      f'第 {attempt}/{self._CRASH_RETRIES} 次，2s 后重试')
                # 重试间隔也可被取消
                if cancel_event is not None and cancel_event.wait(2):
                    return {'success': False, 'cancelled': True,
                            'message': '已取消', 'output': ''}
            else:
                result['message'] += f'（{reason}，已重试仍失败）'
                result['crash'] = reason
                return result
        return result  # 理论不可达

    def _wait_descendants(self, root_pid: int, since: float, deadline: float,
                          cancel_event=None):
        """launcher 退出后等 SDK 的后续进程全部退出。

        返回 None（已清空）/ 'cancelled' / 'timeout'；后两者会杀掉残留进程。
        游戏脚本可能 renpy.quit(relaunch=True) 自我重启：launcher 先退出，
        重启出的进程继续干活（输出也落在同一个文件里），只看 launcher 的
        退出时刻会把"还没写出来"误判成"什么都没生成"。
        """
        while True:
            alive = (bool(_win_stray_pids(self.sdk_path, since, root_pid))
                     if sys.platform == 'win32'
                     else _posix_group_alive(root_pid))
            if not alive:
                return None
            if cancel_event is not None and cancel_event.is_set():
                _kill_descendants(root_pid, self.sdk_path, since)
                return 'cancelled'
            if time.monotonic() > deadline:
                _kill_descendants(root_pid, self.sdk_path, since)
                return 'timeout'
            time.sleep(0.5)

    def _run_once(self, cmd: list, language: str, cancel_event=None) -> dict:
        """执行一次 translate 命令（Popen + 轮询，支持取消/超时）"""
        proc = None
        try:
            # cwd 必须用 SDK 目录而非游戏目录：游戏发行目录自带 renpy/
            # 引擎包，cwd 在游戏目录时它会抢占 sys.path——Python 代码用
            # 游戏的、原生模块（librenpython.dll 里的 render）用 SDK 的，
            # 大版本不一致即崩溃（如 'Cache' object has no attribute
            # 'get_renders'）。cwd 在 SDK 目录时两处都来自同一 SDK，自洽。
            #
            # Popen + 轮询而非 subprocess.run(timeout=...)：run 阻塞期间
            # 任务无法取消（最长 1 小时），轮询让 cancel_event 能及时生效。
            #
            # stdout 落临时文件而非 PIPE：管道 +「先等退出、退出后才读」
            # 在子进程输出超过管道缓冲（Windows 匿名管道默认 4KB）时互锁
            # ——子进程阻塞在写、父进程阻塞在等退出，直到 deadline 才报
            # 「执行超时」。工程根错误时 renpy 会倒出海量 duplicate label
            # 错误（实测 10KB+），必踩；临时文件无缓冲上限，取消/超时
            # 路径也不需要和读线程抢关闭时序。输出按 Ren'Py 实际编码
            # UTF-8 读（会回显脚本内容/报错，日文游戏的文本对 GBK 是
            # 非法序列——用系统区域编码读会 UnicodeDecodeError，真实
            # SDK 输出丢失、翻译实际成功也会被误报成失败）。
            with tempfile.TemporaryFile(
                    mode='w+', encoding='utf-8', errors='replace') as out_f:
                # 认"我们的 SDK 进程"用：启动时刻之后创建、镜像在 SDK 目录下
                started_at = time.time()
                proc = subprocess.Popen(
                    cmd,
                    stdout=out_f,
                    stderr=subprocess.STDOUT,
                    cwd=str(self.sdk_path),
                    # POSIX：新会话让自我重启出来的进程留在同一个进程组里，
                    # launcher 退出后还能等它、取消时还能整组杀掉
                    **({} if sys.platform == 'win32'
                       else {'start_new_session': True})
                )
                # 注册到全局表：服务关停时兜底杀树（取消/超时路径之外，
                # os._exit 抢在轮询循环响应前执行的话进程会变孤儿）
                track(proc)

                deadline = time.monotonic() + 3600
                while proc.poll() is None:
                    if cancel_event is not None and cancel_event.is_set():
                        # 取消：先 terminate 给子进程退出机会，不行再强杀
                        proc.terminate()
                        try:
                            proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
                        return {'success': False, 'cancelled': True,
                                'message': '已取消', 'output': '',
                                'returncode': -1}
                    if time.monotonic() > deadline:
                        proc.kill()
                        proc.wait()
                        return {'success': False, 'message': '执行超时',
                                'output': '', 'returncode': -1}
                    time.sleep(0.5)

                pending = self._wait_descendants(
                    proc.pid, started_at, deadline, cancel_event)
                if pending is not None:
                    out_f.seek(0)
                    if pending == 'cancelled':
                        return {'success': False, 'cancelled': True,
                                'message': '已取消', 'output': out_f.read(),
                                'returncode': -1}
                    return {'success': False, 'message': '执行超时',
                            'output': out_f.read(), 'returncode': -1}

                out_f.seek(0)
                output = out_f.read()
            # 输出可能含游戏正文，只交给调用方解析，避免写入控制台日志。

            if proc.returncode == 0:
                return {
                    'success': True,
                    'message': f'成功生成 {language} 翻译文件',
                    'output': output, 'returncode': 0,
                }
            else:
                return {
                    'success': False,
                    'message': f'生成失败 (返回码: {proc.returncode})',
                    'output': output, 'returncode': proc.returncode,
                }

        except Exception as e:
            if proc is not None and proc.poll() is None:
                proc.kill()
            return {'success': False, 'message': str(e), 'output': '',
                    'returncode': -1}
        finally:
            untrack(proc)
            if proc is not None and proc.stdout:
                proc.stdout.close()

    def list_languages(self, game_dir: str) -> list:
        """列出已有的翻译语言"""
        tl_dir = Path(game_dir) / 'game' / 'tl'
        if not tl_dir.exists():
            return []

        languages = []
        for item in tl_dir.iterdir():
            if item.is_dir() and not item.name.startswith('_'):
                languages.append(item.name)

        return languages
