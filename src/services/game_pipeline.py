"""创建/更新管线的公共编排（creation 与 update 的重复骨架收敛于此）

两条管线只在数据落库策略上有差异（建库全新插入 vs 快照回滚 + merge
继承），其余步骤（复制、解包反编译、SDK 解析、角色统计、UI 定位）
完全一致，统一抽到本模块。

所有 async helper 接收 _rie（绑定 loop 与 None executor 的
run_in_executor 偏函数）调度阻塞调用，不自己拿事件循环。
"""
from services.transfer_progress import ByteProgress, counted, subprogress, tracked
import json as _json
import os
import re
import shutil
from pathlib import Path

from rpyc_decompiler import _unrpyc_python_exe  # noqa: F401 兼容旧导入


def _real_directory(path):
    return path.is_dir() and not path.is_symlink() and not path.is_junction()


def resolve_game_root(game_dir) -> Path:
    """查找唯一工程，忽略附带的说明目录，避免遍历游戏资源或跟随目录链接。"""
    origin = Path(game_dir)
    if not origin.is_dir():
        return origin
    # 只在有明确引擎或应用壳佐证时接受直接选中内容目录。
    if (origin.name == 'game' and _real_directory(origin)
            and (_real_directory(origin.parent / 'renpy') or find_app_root(origin.parent))):
        return origin.parent
    pending = [(origin, 0)]
    found = None
    fallback = []
    visited = 0
    while pending:
        root, depth = pending.pop()
        game = root / 'game'
        if _real_directory(game):
            # Windows 上名为 Game 的外层目录也会匹配 game，需验证实际布局。
            if (_real_directory(root / 'renpy') or find_app_root(root)
                    or any(p.suffix.lower() in ('.rpy', '.rpyc', '.rpa', '.rpym', '.rpymc')
                           and p.is_file() for p in game.iterdir())):
                if found is not None:
                    raise ValueError('检测到多个游戏工程，请直接选择其中一个游戏目录或 .app')
                found = root
                continue
            fallback.append(root)
        for child in root.iterdir():
            if child.name.startswith('.') or child.name == '__MACOSX' or not _real_directory(child):
                continue
            visited += 1
            if visited > 4096 or depth >= 16:
                raise ValueError('目录过深或子目录过多，请选择更靠近游戏的目录')
            pending.append((child, depth + 1))
    if found:
        return found
    if len(fallback) > 1:
        raise ValueError('检测到多个 game 目录，请直接选择游戏目录或 .app')
    return fallback[0] if fallback else origin


def find_app_root(resolved: Path) -> Path | None:
    """resolve_game_root 的产出是 .app 内 Contents/Resources/autorun 时，
    返回该 .app 根（供导出套壳快照骨架）；PC 工程等其余布局返回 None。

    只认规范布局：.app/Contents/Resources/autorun——resolve_game_root
    的产出必满足（同名 autorun 但父链不是 .app 的不误判）。
    """
    resolved = Path(resolved)
    if resolved.name != 'autorun' or len(resolved.parents) < 3:
        return None
    app = resolved.parents[2]  # autorun → Resources → Contents → Xxx.app
    if app.name.endswith('.app') and (app / 'Contents').is_dir():
        return app
    return None


def sync_app_shell(project_dir: Path, app_root: Path | None,
                   logger: 'TranslationLogger' = None, progress=None) -> bool:
    """快照/清除 macOS 应用壳 app-shell/，返回是否留下壳。

    壳 = .app 中除工程根外的骨架（Info.plist、MacOS 启动器、Resources/
    python 运行时、图标）——导出时套回，产出解压即可双击的 .app。
    app_root 为 None（非 mac 来源）时清除旧壳，避免过时骨架被套进导出包。
    先建 .app-shell.tmp 再整体替换：更新流程中途失败不影响已有壳。
    """
    shell = project_dir / 'app-shell'
    if app_root is None:
        if shell.exists():
            shutil.rmtree(shell)
        if logger:
            logger.info('来源不是 macOS 应用包，已移除旧应用壳', panel='projects')
        return False

    tmp_shell = project_dir / '.app-shell.tmp'
    shutil.rmtree(tmp_shell, ignore_errors=True)
    skip = ('Contents', 'Resources', 'autorun')  # 工程根随 game/ 走
    count = 0
    try:
        paths = [p for p in app_root.rglob('*') if p.relative_to(app_root).parts[:3] != skip]
        meter = ByteProgress(progress, '正在保留 macOS 应用壳',
                             sum(p.stat().st_size for p in paths if p.is_file()))
        for src in paths:
            rel = src.relative_to(app_root)
            dst = tmp_shell / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                meter.copy_file(src, dst, lambda: None)
                count += 1
        meter.finish()
    except BaseException:
        shutil.rmtree(tmp_shell, ignore_errors=True)
        raise
    old = project_dir / '.app-shell.previous'
    if shell.exists():
        shell.rename(old)
    try:
        tmp_shell.rename(shell)
    except BaseException:
        if old.exists():
            old.rename(shell)
        raise
    shutil.rmtree(old, ignore_errors=True)
    if logger:
        logger.info(f'已保留 macOS 应用壳（{count} 个文件，app-shell/）',
                    panel='projects')
    return True


# tl 模板注释行里的引号说话人：# "Ricardo" "..."（旁白注释只有一个
# 字符串，要求两个串才不误吞）
_TL_QUOTED_SPEAKER_RE = re.compile(
    r'^\s*#\s+"((?:[^"\\]|\\.)*)"\s+"')


def _scan_quoted_speakers_from_tl(game_work_dir: Path, emit=None) -> set:
    """从 tl 模板注释行捞引号说话人（补集）。

    纯 rpyc 且反编译失败的游戏源码扫描为空，quoted_speakers 只能靠
    SDK 生成的 tl 模板反推。
    """
    tl_root = game_work_dir / 'game' / 'tl'
    if not tl_root.exists():
        return set()
    out = set()
    for rpy in tracked(list(tl_root.rglob('*.rpy')), emit, '正在扫描翻译模板'):
        try:
            content = rpy.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            continue
        for line in content.split('\n'):
            m = _TL_QUOTED_SPEAKER_RE.match(line)
            if m:
                out.add(m.group(1).replace('\\"', '"'))
    return out


def copy_game_files(src: Path, dst: Path, progress_state: dict, progress=None,
                    label='正在复制游戏文件', check=lambda: None):
    """复制到新建的工作目录，保留空目录和文件元数据。"""
    try:
        if dst.exists():
            shutil.rmtree(dst)
        src = Path(src)
        size = total = 0
        for path in src.rglob('*'):
            check()
            if path.is_file():
                total += 1
                size += path.stat().st_size
        progress_state['total'] = total or 1
        meter = ByteProgress(progress, label, size)
        dst.mkdir(parents=True, exist_ok=True)
        for root, dirs, files in os.walk(src):
            rel_root = Path(root).relative_to(src)
            dst_root = dst / rel_root
            dst_root.mkdir(parents=True, exist_ok=True)
            for f in files:
                meter.copy_file(Path(root) / f, dst_root / f, check)
                progress_state['current'] += 1
        meter.finish()
    finally:
        progress_state['done'] = True


async def copy_with_progress(_rie, src_dir, game_work_dir: Path, progress,
                             start_pct: float, end_pct: float,
                             label: str = '正在复制游戏文件...'):
    await _rie(copy_game_files, Path(src_dir), game_work_dir, {'current': 0},
               subprogress(progress, start_pct, end_pct), label.rstrip('.…'))


async def unpack_and_decompile(_rie, game_work_dir: Path, db, logger,
                               progress) -> list:
    """解包 rpa + 反编译 rpyc，反编译产物清单写 meta（供导出时清理）。

    反编译必须在 SDK 生成前：translate 只能从 .rpy 源生成模板
    （实测：同一脚本编译成 .rpyc 删掉 .rpy 后就不再产出模板），
    纯 .rpyc 游戏的反编译产物是模板生成的唯一来源。

    产物清单覆盖写：更新管线里旧版本/旧 .broken 条目已不存在，
    追加/保留会留垃圾；创建管线此时 meta 本来就为空，覆盖写等价。
    返回反编译产物的相对路径列表（供 SDK 自愈隔离判断）。
    """
    from renpy_parser import RenpyParser
    from rpyc_decompiler import resolve_source_conflicts
    previous_rel = set(_json.loads(
        db.get_meta('decompiled_rpy_files') or '[]'))
    progress(0.30, '正在解包游戏资源...')
    parser = RenpyParser()

    def _parse():
        return parser.parse_directory(
            str(game_work_dir), extract_rpa=True,
            work_dir=str(game_work_dir),
            decompile_rpyc=True, phases=subprogress(progress, .30, .49),
            progress_cb=lambda done, total, _: counted(
                subprogress(progress, .433, .49), '正在解析源码', done, total),
        )

    result = await _rie(_parse)

    # rpyc 反编译结果：记录日志，产出清单存 meta 供导出时清理
    if result.get('decompiled_rpyc_ok') or result.get('decompiled_rpyc_fail'):
        logger.info(
            f'rpyc 反编译: {result["decompiled_rpyc_ok"]} 成功, '
            f'{result["decompiled_rpyc_fail"]} 失败', panel='projects')
    rel_files = [
        Path(p).relative_to(game_work_dir).as_posix()
        for p in result.get('decompiled_files', [])
    ]
    # 反编译前筛选已避免 _ren.py/.rpy 冲突；这里再清理旧版本
    # 已生成的冲突产物。游戏原生冲突会抛出带文件名的明确错误。
    removed = await _rie(
        resolve_source_conflicts, game_work_dir,
        previous_rel | set(rel_files))
    if removed:
        logger.warning(
            f'已清理 {len(removed)} 个与 _ren.py 冲突的反编译产物',
            panel='projects')
        removed_set = set(removed)
        rel_files = [p for p in rel_files if p not in removed_set]
    await _rie(db.set_meta, 'decompiled_rpy_files', _json.dumps(rel_files))
    progress(0.50, '解包完成')
    return rel_files


def record_sdk_usage(db, game_work_dir: Path, sdk_path: str) -> None:
    """把本次实际使用的 SDK 版本写进项目库（项目管理页/概览展示用）。

    sdk_exact：'1' 与游戏引擎版本一致；'0' 不一致；'' 引擎版本不可靠或
    没有 SDK，不下结论。
    """
    from sdk_manager import detect_engine_version, detect_engine_version_info

    sdk_ver = detect_engine_version(Path(sdk_path)) if sdk_path else None
    engine, engine_exact = detect_engine_version_info(Path(game_work_dir))
    if not sdk_ver or not engine_exact:
        exact = ''
    elif tuple(sdk_ver) == tuple(engine):
        exact = '1'
    else:
        exact = '0'
    db.set_meta('sdk_version', '.'.join(map(str, sdk_ver)) if sdk_ver else '')
    db.set_meta('sdk_exact', exact)


async def resolve_sdk_or_raise(_rie, get_sdk_path, game_work_dir: Path,
                               action: str, ensure_sdk=None,
                               progress=None) -> str:
    """解析 SDK 路径。

    传了 ensure_sdk（server 侧注入的异步保证器）就 await ensure_sdk(
    game_work_dir, action, progress) 并返回——它按游戏引擎版本精确取用
    或下载 SDK，失败时兜底并告警，永不返回 ''。

    未传 ensure_sdk 时按游戏引擎大版本解析已安装的 SDK：游戏版本可探测
    但没有匹配大版本的 SDK（Ren'Py 7 与 8 的 .rpyc 互不兼容）时直接报错，
    继续走只会得到没有对话的空项目。action: '创建' 或 '更新'，仅用于报错
    文案。返回 '' 表示无 SDK 但允许继续（仅创建管线：版本都探测不到时按
    纯源码游戏处理，可以没有 SDK 模板）。
    """
    if ensure_sdk is not None:
        return await ensure_sdk(game_work_dir, action, progress)
    sdk_path = get_sdk_path(str(game_work_dir)) if get_sdk_path else ''
    if sdk_path:
        return sdk_path
    from sdk_manager import detect_engine_version
    gv = await _rie(detect_engine_version, game_work_dir)
    if not gv:
        if action == '更新':
            raise Exception("未配置 Ren'Py SDK 路径")
        return ''
    hint = '（7.x 建议 7.4.11）' if gv[0] == 7 else ''
    raise Exception(
        f"游戏引擎为 Ren'Py {'.'.join(map(str, gv))}，"
        f'但未安装 {gv[0]}.x 的 SDK。\n'
        '请在路径配置页下载对应版本的 SDK'
        f'{hint}后重新{action}')


def _build_source_record(c, game_work_dir: Path, *, parse_completeness: str = 'complete') -> dict:
    def_rel = getattr(c, 'def_file', '') or getattr(c, 'file', '') or ''
    try:
        if def_rel:
            def_rel = Path(def_rel).relative_to(game_work_dir).as_posix()
    except ValueError:
        def_rel = def_rel.replace('\\', '/')
    has_pi = bool(getattr(c, 'has_player_input', False))
    p_state = getattr(c, 'player_input_state', '') or ('true' if has_pi else 'false')
    p_comp = getattr(c, 'parse_completeness', '') or parse_completeness
    if p_comp == 'partial' and p_state == 'false':
        p_state = 'unknown'
    return {
        'variable': c.variable,
        'def_file': def_rel,
        'def_line': int(getattr(c, 'def_line', 0) or getattr(c, 'lineno', 0) or 0),
        'name_kind': getattr(c, 'name_kind', '') or '',
        'name_source_var': getattr(c, 'name_source_var', '') or '',
        'kind_ref': getattr(c, 'kind_ref', '') or '',
        'candidates': list(getattr(c, 'name_candidates', None) or []),
        'has_hidden_state': bool(getattr(c, 'has_hidden_state', False)),
        'has_player_input': has_pi or p_state == 'true',
        'player_input_state': p_state,
        'parse_completeness': p_comp,
        'scope_conflict': bool(getattr(c, 'scope_conflict', False)),
        'conflict_reason': getattr(c, 'conflict_reason', '') or '',
    }


def extract_character_name_sources(
    game_work_dir: Path,
    *,
    cancel=None,
    progress=None,
) -> dict:
    """纯静态提取角色定义与动态名引用证据（零数据库写入，不重建角色清单、不改台词数）。"""
    from character_defs import scan_directory_with_report
    root = Path(game_work_dir)
    if not root.is_dir():
        return {
            'status': 'missing',
            'parse_completeness': 'missing',
            'sources': [],
            'scanned_files': [],
            'failed_files': [],
            'issues': [{'code': 'source_dir_missing', 'message': '项目游戏源码目录不存在'}],
        }
    report = scan_directory_with_report(root, cancel=cancel, progress_cb=progress)
    completeness = report['parse_completeness']
    # 与 resolve_definitions 保持一致：同名变量以最终解析代表为主，同时保留冲突标记
    by_var: dict[str, dict] = {}
    for d in report['defs']:
        if not d.variable:
            continue
        if not (d.name_source_var or d.file or d.kind_ref or d.dynamic or d.scope_conflict):
            continue
        rec = _build_source_record(d, root, parse_completeness=completeness)
        prev = by_var.get(d.variable)
        if prev is None or getattr(d, 'in_character_store', False):
            by_var[d.variable] = rec
        elif rec['scope_conflict'] and not prev['scope_conflict']:
            prev['scope_conflict'] = True
            prev['conflict_reason'] = rec['conflict_reason']
            if prev['player_input_state'] == 'false':
                prev['player_input_state'] = 'unknown'

    issues = [
        {'code': 'source_file_unreadable', 'file': f['file'], 'message': f['error']}
        for f in report['failed_files']
    ]
    status = 'partial' if report['failed_files'] else 'ready'
    return {
        'status': status,
        'parse_completeness': completeness,
        'sources': [by_var[k] for k in sorted(by_var)],
        'scanned_files': report['scanned_files'],
        'failed_files': report['failed_files'],
        'issues': issues,
    }


def refresh_characters(game_work_dir: Path, db, dialogues: list,
                       reset_counts: bool = False, progress=None,
                       cancel=None, *, skip_template_refresh: bool = False, phases=None):
    """解析角色 + 统计各角色台词数（同步，调用方放 executor）。

    reset_counts: 更新管线重算前先清零（update_character_lines_count
    只 set 不清零）；创建管线全新插入无需清零。
    insert_characters 按变量名合并，保留 cn_name/profile；
    新版删除的角色保留不删。
    progress: 可选回调 progress(已解析文件数, 总文件数, 文件路径)，
        解析阶段逐文件回报（大游戏上解析是耗时大头）。
    cancel: 可选的 threading.Event；置位后在解析阶段中止，不写库。
    """
    from renpy_parser import ParseCancelled, RenpyParser
    def scanned(done, total, path):
        if progress:
            progress(done, total, path)
        counted(subprogress(phases, 0., .55), '正在解析源码', done, total)

    char_result = RenpyParser().parse_directory(
        str(game_work_dir), extract_rpa=False,
        progress_cb=scanned, cancel=cancel)
    if cancel is not None and cancel.is_set():
        raise ParseCancelled()
    # 引号说话人（"Ricardo" "..." 匿名角色）：字面量即游戏内显示名，
    # 可翻译；与 the_person 式泛指运行时变量（没有可译的静态名字）
    # 区分。比较前两侧统一转义还原（tl 注释与源码的转义形态可能不同）。
    # tl 模板扫描作补集：纯 rpyc 反编译失败时源码扫描为空
    quoted = {q.replace('\\"', '"')
              for q in char_result.get('quoted_speakers') or []}
    quoted |= _scan_quoted_speakers_from_tl(game_work_dir, subprogress(phases, .55, .68))
    # 具名角色：源码构造证据（Character/工厂函数），display_name 取
    # 名字字面量；动态名占位（[mc] 之类，玩家命名主角）标 is_placeholder
    characters = []
    name_sources = []
    for c in tracked(char_result['characters'], subprogress(phases, .68, .75), '正在整理角色'):
        row = {"variable": c.variable, "display_name": c.name,
               # dynamic=True（或由 kind 继承）：导出侧不写名字覆盖
               "is_dynamic": bool(getattr(c, 'dynamic', False)),
               # 动态名变量的其他取值（spencerName 的 Apollo / Solomon）
               "aliases": list(getattr(c, 'aliases', None) or [])}
        if c.name.startswith('[') and c.name.endswith(']'):
            row["is_placeholder"] = True
        characters.append(row)
        if (getattr(c, 'name_source_var', '') or getattr(c, 'def_file', '')
                or getattr(c, 'kind_ref', '') or getattr(c, 'dynamic', False)
                or getattr(c, 'scope_conflict', False)):
            name_sources.append(_build_source_record(c, game_work_dir))
    # 其余说话人也全部入表。引号说话人（匿名角色）的字面量就是游戏内
    # 显示名，display_name 取字面量（可翻译）；泛指变量（动态游戏的
    # the_person、路人临时变量等运行时才绑定到具体人物）没有静态显示名，
    # display_name 留空（显示层兜底变量名）。is_placeholder 是
    # [动态名] 角色的专用标记，此处不用
    named = {c['variable'] for c in characters}
    for d in tracked(dialogues, subprogress(phases, .75, .82), '正在匹配说话人'):
        var = d.get('character', '')
        if var and var not in named:
            named.add(var)
            var_norm = var.replace('\\"', '"')
            characters.append({
                "variable": var,
                "display_name": var_norm if var_norm in quoted else "",
            })
    if reset_counts:
        db.reset_character_lines_count()
    db.insert_characters(characters)
    if name_sources and hasattr(db, 'save_character_name_sources'):
        db.save_character_name_sources(name_sources)
    if not skip_template_refresh and hasattr(db, 'refresh_name_sources'):
        db.refresh_name_sources()

    # 统计每个角色的台词数并更新 characters 表
    line_counts = {}
    for d in tracked(dialogues, subprogress(phases, .82, .9), '正在统计角色台词'):
        char = d.get('character', '')
        if char:
            line_counts[char] = line_counts.get(char, 0) + 1
    # variable_map: variable -> display_name
    var_map = db.get_variable_map()
    for var_name, count in tracked(line_counts.items(), subprogress(phases, .9, 1.), '正在更新角色台词数'):
        db.update_character_lines_count(var_map.get(var_name, var_name), count)


async def locate_ui_hints(_rie, game_work_dir: Path, db, logger,
                          action: str, progress=None):
    """回扫源码定位 UI 字符串出处并写回 context_hint；失败仅告警不阻断。

    action: '建项' 或 '更新'，仅用于告警文案。
    """
    from renpy_parser import RenpyParser
    try:
        hints = await _rie(
            RenpyParser().locate_ui_string_contexts, str(game_work_dir), subprogress(progress, 0., .8))
        matched = await _rie(db.update_ui_hints, hints, subprogress(progress, .8, 1.))
        logger.info(f'UI 上下文定位: {matched} 条命中', panel='projects')
    except Exception as e:
        logger.warning(f'UI 上下文定位失败（不影响{action}）: {e}',
                       panel='projects')
