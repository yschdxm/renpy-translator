"""rpyc 反编译器 - 调用 unrpyc 将 .rpyc 反编译为 .rpy

只发布编译版（.rpyc）的游戏没有 .rpy 源码，
解析对话/UI 字符串前需要先反编译。
unrpyc v2.x 要求 Python 3.9+，支持 Ren'Py 8 ~ 6.18。
"""

import subprocess
import sys
from pathlib import Path

from rt_home import find_resource as _find_resource
UNRPYC = _find_resource('tools/unrpyc/unrpyc.py')

UNRPYC_RELEASE_URL = 'https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4'

# tools/python-embed 的 ._pth 隔离模式下 sys.path 不含脚本所在目录
# （PYTHONPATH 等环境变量也被忽略），直接 `python unrpyc.py` 会因顶层
# `import decompiler` 找不到同目录的包而崩溃。改用 -c 引导：手动把
# unrpyc 目录插入 sys.path 后以 __main__ 运行。对普通解释器无害
# （脚本目录本来就在 sys.path[0]，重复插入等价）。
_BOOTSTRAP = (
    "import os, sys, runpy; "
    "sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1]))); "
    "sys.argv = sys.argv[1:]; "
    "runpy.run_path(sys.argv[0], run_name='__main__')"
)


class UnrpycMissingError(RuntimeError):
    """检测到 rpyc-only 脚本但未安装 unrpyc，中断项目创建"""


# 与 renpy_parser 一致的排除规则（只反编译游戏脚本，不碰引擎和翻译目录）
_EXCLUDE_DIRS = {'renpy', 'lib', 'saves', 'cache', 'tl'}


def find_undecompiled_rpyc(game_subdir) -> list:
    """找出没有对应 .rpy 或 _ren.py 源文件的 .rpyc 文件"""
    game_subdir = Path(game_subdir)
    if not game_subdir.exists():
        return []
    result = []
    for rpyc in game_subdir.rglob('*.rpyc'):
        if _EXCLUDE_DIRS & set(rpyc.parts):
            continue
        has_rpy = rpyc.with_suffix('.rpy').exists()
        has_ren_source = rpyc.with_name(rpyc.stem + '_ren.py').exists()
        if not has_rpy and not has_ren_source:
            result.append(rpyc)
    return result


def resolve_source_conflicts(game_subdir, generated_rpy: set) -> list:
    """清理我方反编译产物造成的 _ren.py/.rpy 同源冲突。

    generated_rpy 为相对 game_subdir 的 POSIX 路径，包含本次与历史产物。
    只删除清单内的文件；游戏原生冲突不得替用户二选一，抛出精确错误。
    返回实际删除的相对路径列表。
    """
    game_subdir = Path(game_subdir)
    generated = {str(p).replace('\\', '/') for p in generated_rpy}
    removed = []
    conflicts = []
    for rpy in sorted(game_subdir.rglob('*.rpy')):
        if _EXCLUDE_DIRS & set(rpy.parts):
            continue
        ren = rpy.with_name(rpy.stem + '_ren.py')
        if not ren.exists():
            continue
        rel = rpy.relative_to(game_subdir).as_posix()
        if rel in generated:
            rpy.unlink()
            removed.append(rel)
        else:
            conflicts.append((ren, rpy))
    if conflicts:
        detail = '；'.join(
            f'{ren.relative_to(game_subdir).as_posix()} 与 '
            f'{rpy.relative_to(game_subdir).as_posix()}'
            for ren, rpy in conflicts)
        raise RuntimeError(
            f"检测到 Ren'Py 源文件冲突: {detail}。"
            '同一脚本基名不能同时存在 .rpy 与 _ren.py，请保留其中一种源文件')
    return removed


def _unrpyc_python_exe() -> str:
    """仅在缺少源码时寻找独立解释器，冻结应用不能把自身当作 Python。"""
    if not getattr(sys, 'frozen', False):
        return sys.executable
    from rt_home import find_resource
    for rel in ('tools/python-embed/python.exe', 'tools/python-embed/bin/python3'):
        embed = find_resource(rel)
        if embed and embed.is_file():
            return str(embed)
    raise UnrpycMissingError('检测到只有 .rpyc 的脚本，缺少反编译解释器。请检查 tools/python-embed 目录。')


def decompile_game_rpyc(game_subdir, python_exe: str | None = None, log=print, chunk_size: int = 100, *, progress=None) -> dict:
    """反编译游戏目录下所有缺少 .rpy 的 .rpyc

    Args:
        game_subdir: Ren'Py 项目的 game/ 子目录
        python_exe: 运行 unrpyc 的 Python 解释器（要求 3.9+）
        log: 日志回调
        chunk_size: 每次子进程调用处理的文件数（避免 Windows 命令行长度限制）

    Returns:
        {'success': [Path...], 'failed': [Path...]}（以实际产出的 .rpy 为准）
    """
    candidates = find_undecompiled_rpyc(game_subdir)
    if not candidates:
        return {'success': [], 'failed': [], 'decompiled': []}

    log(f'检测到 {len(candidates)} 个只有 .rpyc 的脚本，开始反编译...')

    if UNRPYC is None:
        raise UnrpycMissingError(
            f'检测到 {len(candidates)} 个只有 .rpyc 的脚本，'
            '需要 unrpyc 反编译，但未安装（tools/unrpyc/unrpyc.py 不存在）'
        )

    python_exe = python_exe or _unrpyc_python_exe()
    from services.transfer_progress import counted
    counted(progress, '正在反编译脚本', 0, len(candidates))
    for i in range(0, len(candidates), chunk_size):
        chunk = candidates[i:i + chunk_size]
        cmd = [python_exe, '-c', _BOOTSTRAP, str(UNRPYC)] + [str(p) for p in chunk]
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True,
                encoding='utf-8', errors='replace', timeout=600,
            )
            # unrpyc 末尾输出汇总，提取关键行
            for line in (proc.stdout or '').splitlines():
                if 'summary' in line or 'decompiled' in line or 'fail' in line.lower():
                    log(line.strip())
            if proc.returncode != 0:
                tail = (proc.stderr or proc.stdout or '').strip().splitlines()[-3:]
                log(f'unrpyc 返回码 {proc.returncode}: ' + ' | '.join(tail))
        except subprocess.TimeoutExpired:
            log(f'反编译超时（第 {i // chunk_size + 1} 批），跳过该批')
        except Exception as e:
            log(f'反编译执行异常: {e}')
        counted(progress, '正在反编译脚本', i + len(chunk), len(candidates))

    # 以实际产出为准统计成功/失败；decompiled 记录 .rpy 产物路径（供导出时清理）
    success = [p for p in candidates if p.with_suffix('.rpy').exists()]
    failed = [p for p in candidates if not p.with_suffix('.rpy').exists()]
    decompiled = [p.with_suffix('.rpy') for p in success]
    log(f'反编译完成: {len(success)} 成功, {len(failed)} 失败')
    return {'success': success, 'failed': failed, 'decompiled': decompiled}
