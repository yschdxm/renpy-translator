"""游戏原始 .rpyc 字节码的备份与导出还原。

Ren'Py SDK 在项目副本上加载 .rpy 时会就地重写同名 .rpyc（反编译产物和
游戏自带源码都会被重编），原始字节码被覆盖后不可再生。因此在第一次跑
SDK 之前把它们备份为同目录的 .rpyc.orig 旁路文件，导出打包前覆盖回去，
让导出包运行游戏自带的编译代码。

旁路文件放在游戏目录内而不是工程根的独立目录：更新回滚（game.bak-<ts>）
与项目包导出/导入都是整目录复制 game/，备份随之回滚、随之迁移。
"""
import shutil
from pathlib import Path

SIDECAR_SUFFIX = '.rpyc.orig'

_LEGACY_WARNING = (
    '⚠ 该项目创建时未备份游戏原始脚本字节码，导出包将携带 SDK 重编的字节码；'
    '建议用原始游戏重新建项或更新项目'
)


def _sidecar(rpyc: Path) -> Path:
    return rpyc.with_name(rpyc.stem + SIDECAR_SUFFIX)


def _raise_copy_failure(action: str, failed: list):
    listed = '、'.join(str(p) for p in failed[:5])
    more = f'（共 {len(failed)} 个）' if len(failed) > 5 else ''
    raise RuntimeError(f'{action}失败：{listed}{more}')


def backup_original_rpyc(game_work_dir: Path, logger=None) -> int:
    """把 game_work_dir/game 下每个尚无旁路文件的 .rpyc 备份为 .rpyc.orig。

    已存在旁路文件的不覆盖。返回新建备份数；复制失败抛 RuntimeError，
    消息列出前 5 个失败路径——备份失败意味着原始字节码即将被不可逆覆盖，
    必须让调用方失败而不是静默继续。
    """
    game_dir = Path(game_work_dir) / 'game'
    if not game_dir.is_dir():
        return 0

    created = 0
    failed = []
    for rpyc in sorted(game_dir.rglob('*.rpyc')):
        sidecar = _sidecar(rpyc)
        if sidecar.exists():
            continue
        try:
            shutil.copy2(rpyc, sidecar)
        except OSError:
            failed.append(rpyc)
            continue
        created += 1

    if failed:
        _raise_copy_failure('备份游戏原始 .rpyc ', failed)
    if created and logger is not None:
        logger.info(f'已备份 {created} 个游戏原始 .rpyc（导出时还原）',
                    panel='projects')
    return created


def has_original_backup(game_work_dir: Path) -> bool:
    """项目副本里是否留有原始字节码备份（.rpyc.orig）。"""
    game_dir = Path(game_work_dir) / 'game'
    return game_dir.is_dir() and any(game_dir.rglob('*' + SIDECAR_SUFFIX))


def restore_original_rpyc(export_dir: Path, log, decompiled_count: int = 0) -> dict:
    """导出收尾：把旁路文件覆盖回同名 .rpyc，然后删除旁路文件。

    没有同名 .rpyc 的旁路文件直接删除（不得进包）。复制失败抛 RuntimeError。
    返回 {'restored': n, 'orphans': n, 'kept': n}，kept 是没有旁路文件、
    保持原样的 .rpyc 个数。还原数为 0 而项目有反编译脚本时（旧版本应用
    创建的项目）输出一条告警。
    """
    game_dir = Path(export_dir) / 'game'
    stats = {'restored': 0, 'orphans': 0, 'kept': 0}
    if not game_dir.is_dir():
        return stats

    restored = set()
    failed = []
    for sidecar in sorted(game_dir.rglob('*' + SIDECAR_SUFFIX)):
        rpyc = sidecar.with_name(sidecar.stem)
        if not rpyc.exists():
            sidecar.unlink()
            stats['orphans'] += 1
            continue
        try:
            shutil.copy2(sidecar, rpyc)
        except OSError:
            failed.append(rpyc)
            continue
        sidecar.unlink()
        restored.add(rpyc)
        stats['restored'] += 1

    if failed:
        _raise_copy_failure('还原游戏原始 .rpyc ', failed)

    stats['kept'] = sum(1 for p in game_dir.rglob('*.rpyc') if p not in restored)
    if stats['restored'] == 0 and decompiled_count > 0:
        log(_LEGACY_WARNING)
    return stats
