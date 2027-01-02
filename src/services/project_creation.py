"""项目创建服务（从 project_panel 抽取，无 UI 依赖）

管线：建库 → 复制游戏文件 → 解包 rpa/反编译 rpyc → 官中检测(需用户确认)
→ SDK 生成模板 → 解析 tl → 解析角色 → 定位 UI 上下文 → 清理冲突。
与更新管线共用的编排步骤在 services/game_pipeline.py。

用法:
    creator = ProjectCreator(project_manager, logger, get_sdk_path)
    result = await creator.create(
        name, game_dir,
        progress=lambda pct, text: ...,                    # 同步回调
        confirm_official_chinese=async def (file_count) -> str,
            返回 'delete'（删除官中重译）/ 'keep'（保留官中续译）/
            'cancel'（取消创建）；旧布尔契约 True/False 等价 delete/cancel,
    )
返回 {'success': True, 'dialogues': n, 'ui_texts': m} 或 {'cancelled': True}。
异常：抛出前已关闭 db（否则 Windows 上清理目录 WinError 32）。
UnrpycMissingError 原样上抛（调用方负责提示安装方法并清理项目目录）。
"""
import asyncio
import json as _json
import re
import shutil
from services.game_sources import extract_game_zip  # noqa: F401
from datetime import datetime
from functools import partial
from services.transfer_progress import subprogress, timed_check, tracked
from pathlib import Path

from logger import TranslationLogger
from project_manager import ProjectManager
from server.version import app_version, parse_version
from services.game_pipeline import (  # noqa: F401（_unrpyc_python_exe/copy_game_files 为兼容旧导入再导出）
    _unrpyc_python_exe, copy_game_files, copy_with_progress,
    find_app_root, locate_ui_hints, refresh_characters, resolve_game_root,
    record_sdk_usage, resolve_sdk_or_raise, sync_app_shell,
    unpack_and_decompile,
)
from services.original_rpyc import backup_original_rpyc
from services.translation_targets import Target, classify_identifier, from_db, infer_locale, resolve, save_target
from services.translation_import import prepare_target_files
from services.translation_anchors import restore_dialogue_anchors

# 中文相关语言目录名（小写匹配）
CHINESE_LANG_NAMES = {
    'chinese', 'zh', 'ch', 'chs', 'cht', 'zhs', 'zht',
    'schinese', 'tchinese', 'cn', 'zh-cn', 'zh-tw', 'zh-hans', 'zh-hant',
    'simplified_chinese', 'traditional_chinese',
}


def _inspect_target(game_work_dir: Path, target: Target) -> tuple[Path | None, int, set[str]]:
    """只读检测。目录名与脚本层名独立，大小写不同的层不能合并。"""
    root = game_work_dir / 'game' / 'tl'
    if not root.is_dir():
        return None, 0, set()
    candidates = [p for p in root.iterdir() if p.is_dir() and
                  (p.name == target.directory or infer_locale(p.name) == target.locale)
                  and (any(p.rglob('*.rpy')) or any(p.rglob('*.rpyc')))]
    if not candidates:
        return None, 0, set()
    if len(candidates) != 1:
        raise ValueError('存在多个目标语言目录，请核对后重试')
    folder = candidates[0]
    files = list(folder.rglob('*.rpy'))
    layers = set()
    for path in files:
        layers.update(re.findall(r'(?m)^[ \t]*translate[ \t]+(?!None[ \t]+python[ \t]*:)(\w+)[ \t]+',
                                 path.read_text(encoding='utf-8-sig', errors='replace')))
    dest = root / target.directory
    if folder.name != dest.name and (not files or (dest.exists() and not dest.samefile(folder))):
        raise ValueError('目标目录归属不明，请核对后重试')
    return folder, len(files) + sum(1 for _ in folder.rglob('*.rpyc')), layers


def existing_target_files(game_work_dir: Path, target: Target, normalize=False) -> int:
    """仅允许同一目标语言的译本。检测本身不修改文件。"""
    folder, count, layers = _inspect_target(game_work_dir, target)
    if any(classify_identifier(layer, target) not in ('exact', 'alias') for layer in layers):
        raise ValueError(f'tl/{target.directory} 中有其他翻译层，请核对后重试')
    if normalize and folder and folder.name != target.directory:
        folder.rename(folder.with_name(target.directory))
    return count


def remove_target_files(game_work_dir: Path, target: Target) -> None:
    """仅在确认后移除工作副本内的指定目标目录。"""
    if existing_target_files(game_work_dir, target, normalize=True):
        shutil.rmtree(game_work_dir / 'game' / 'tl' / target.directory)


def detect_official_chinese(game_work_dir: Path) -> int:
    """检测游戏 tl 目录下是否已有中文相关翻译目录

    解压后、SDK 生成前调用。tl 下若存在中文相关目录（Chinese/zh/ch/zhs 等）
    且其中有 .rpy/.rpyc，即判定存在官中/第三方汉化（.rpyc 为编译版汉化）。
    返回中文目录中的翻译文件数，0 表示无官中。
    """
    tl_root = game_work_dir / 'game' / 'tl'
    if not tl_root.exists():
        return 0
    count = 0
    for lang_dir in tl_root.iterdir():
        if not lang_dir.is_dir():
            continue
        if lang_dir.name.lower() in CHINESE_LANG_NAMES:
            count += sum(1 for _ in lang_dir.rglob('*.rpy'))
            count += sum(1 for _ in lang_dir.rglob('*.rpyc'))
    return count


def remove_official_chinese(game_work_dir: Path, logger: TranslationLogger = None):
    """删除 tl 下的中文相关翻译目录（含 .rpy/.rpyc/图片等）

    SDK 之后会重建干净的模板目录。
    """
    tl_root = game_work_dir / 'game' / 'tl'
    if not tl_root.exists():
        return
    for lang_dir in tl_root.iterdir():
        if not lang_dir.is_dir():
            continue
        if lang_dir.name.lower() in CHINESE_LANG_NAMES:
            try:
                shutil.rmtree(lang_dir)
                if logger:
                    logger.info(f'已删除中文翻译目录: tl/{lang_dir.name}', panel='projects')
            except OSError as e:
                if logger:
                    logger.warning(f'删除中文目录失败 {lang_dir.name}: {e}', panel='projects')


def normalize_official_chinese(game_work_dir: Path,
                               logger: TranslationLogger = None) -> str | None:
    """保留官中时归一语言目录：非 chinese 的中文目录改名为 chinese。

    SDK 只生成 tl/chinese、导出与运行时也只认 chinese——官方译文若在
    schinese/zh 等目录，改名归并后才能被 SDK 追加与解析入库。
    已存在 chinese 时不改名（避免覆盖），返回 None；改名成功返回原目录名。
    """
    tl_root = game_work_dir / 'game' / 'tl'
    if not tl_root.exists():
        return None
    chinese = tl_root / 'chinese'
    for lang_dir in sorted(tl_root.iterdir()):
        if not lang_dir.is_dir() or lang_dir.name == 'chinese':
            continue
        if lang_dir.name.lower() not in CHINESE_LANG_NAMES:
            continue
        if chinese.exists():
            if logger:
                logger.warning(
                    f'同时存在多个中文翻译目录（chinese 与 {lang_dir.name}），'
                    f'保留官中仅使用 chinese，{lang_dir.name} 保持原样',
                    panel='projects')
            continue
        lang_dir.rename(chinese)
        if logger:
            logger.info(f'保留官中：tl/{lang_dir.name} 归并为 tl/chinese',
                        panel='projects')
        return lang_dir.name
    return None


def dedupe_translations(result: dict) -> dict:
    """去掉「同 (语言层, file, 原文) 已有已译行」的未译重复块。

    Ren'Py 以 identifier 决定是否重生成：保留官中重跑 SDK 时若
    identifier 与官方失配（反编译源码摘要差异），会给已译块追加一条
    空译副本——同语言层同文件同原文存在已译行时丢弃未译行。
    严格区分大小写语言标识（tl_language）：`Chinese` 层的已译行绝不静默删掉
    `chinese` 层的未译行，避免跨层混用。两侧都已译或都未译则都保留。
    """
    def _dedupe(rows: list, *, with_char: bool = False) -> list:
        def _k(r):
            return (
                r.get('tl_language', ''),
                r.get('file_path', ''),
                r.get('character', '') if with_char else '',
                r.get('original_text', ''),
            )
        translated_keys = {_k(r) for r in rows if r.get('translated_text')}
        return [
            r for r in rows
            if not (r.get('translated_text') == '' and _k(r) in translated_keys)
        ]

    return {
        **result,
        'dialogues': _dedupe(result.get('dialogues', []), with_char=True),
        'ui_texts': _dedupe(result.get('ui_texts', []), with_char=False),
    }


def cleanup_conflicts(game_dir: Path, logger: TranslationLogger = None):
    """清理冲突文件：含脚本的 .rpa 存档与自动提取的 .rpy

    纯资源 rpa 必须保留：解包时资源留在包里，导出包的资源布局与原游戏一致
    （有的游戏启动时会删除"旧版遗留"的散目录，资源散着放会被误删）。
    含脚本的 rpa 已解出脚本，留着会让引擎把同一脚本加载两遍。
    """
    from rpa_extractor import RPAExtractor, classify_rpa

    game_sub = Path(game_dir) / 'game'
    extractor = RPAExtractor()
    for rpa_file in game_sub.glob('*.rpa'):
        try:
            entries = extractor.list_files(str(rpa_file))
            kind = classify_rpa(entries) if entries else 'scripts'
        except Exception as e:
            if logger:
                logger.warning(
                    f'读取 {rpa_file.name} 索引失败，按含脚本处理并删除: {e}',
                    panel='projects')
            kind = 'scripts'
        if kind == 'assets':
            continue
        rpa_file.unlink()
    scripts_dir = game_sub / 'scripts'
    if scripts_dir.exists():
        for rpy_file in scripts_dir.glob('*.rpy'):
            py_file = rpy_file.with_suffix('.py')
            if py_file.exists():
                try:
                    with open(rpy_file, 'r', encoding='utf-8') as f:
                        content = f.read(100)
                    if '从.rpyc文件自动提取' in content or '\x00' in content:
                        rpy_file.unlink()
                except Exception as e:
                    if logger:
                        logger.warning(f'清理冲突文件 {rpy_file.name}: {e}')
                    rpy_file.unlink()


# SDK 的精简标准库可能缺游戏脚本 init 阶段 import 的模块：这类模块作者
# 通常直接塞进发行包 lib/pythonX.Y（如 Lab Rats 2 在脚本里 import unittest，
# 其依赖 pprint 就是作者手动放进自带 lib 的），SDK 里没有 → translate 跑
# init 即 ImportError。玩家正常玩没事（用的是游戏自带 lib），只有 SDK 生成
# 模板时中招。按报错从游戏自带运行库把该模块复制进项目副本 game/ 下
# （loader 会从 game/ 找到它）后重试。
# py2: No module named pprint；py3: No module named 'pprint'
_MISSING_MOD_RE = re.compile(
    r"(?:ImportError|ModuleNotFoundError): No module named (?:'([^']+)'|(\S+))")


def heal_missing_module(game_work_dir: Path, output: str):
    """按 SDK 输出补齐 init 缺失的标准库模块，返回模块名（未补则 None）

    源只认游戏自带的 lib/pythonX.Y（作者补丁所在），找不到源、或 game/ 下
    已有同名模块仍报错（注入无效）时返回 None，走原有报错路径。
    """
    m = _MISSING_MOD_RE.search(output or '')
    if not m:
        return None
    name = (m.group(1) or m.group(2)).split('.')[0]
    game_sub = game_work_dir / 'game'
    if (game_sub / (name + '.py')).exists() or (game_sub / name).is_dir():
        return None
    for lib in sorted((game_work_dir / 'lib').glob('python*')):
        src = lib / (name + '.py')
        if src.is_file():
            shutil.copyfile(src, game_sub / (name + '.py'))
            return name
        pkg = lib / name
        if (pkg / '__init__.py').is_file():
            shutil.copytree(pkg, game_sub / name,
                            copy_function=shutil.copyfile)
            return name
    return None


def _align_screen_assignment(lines, pos, indent):
    """恢复原脚本缩进比反编译后的 screen 还浅的多行赋值。只处理一条完整语句。"""
    import ast
    import tokenize
    from itertools import islice

    if not re.match(rb' *[a-zA-Z_]\w*\s*=\s*[\[({]', lines[pos]):
        return False
    # 由 Python 分词器确定括号闭合处，不把后续 screen 语句纳入 Python 块。
    it = islice(lines, pos, None)
    try:
        tokens = tokenize.generate_tokens(lambda: next(it, b'').decode('utf-8'))
        for token in tokens:
            if token.type == tokenize.STRING and token.start[0] != token.end[0]:
                return False
            if token.type == tokenize.NEWLINE:
                end = pos + token.end[0]
                break
        else:
            return False
        # 分词能定位行尾，但不能证明括号配对或只有一条赋值语句。
        body = ast.parse(b''.join(lines[pos:end]).lstrip(b' ').decode('utf-8')).body
        if len(body) != 1 or not isinstance(body[0], ast.Assign) or len(body[0].targets) != 1:
            return False
    except (tokenize.TokenError, SyntaxError, UnicodeError, RecursionError):
        return False
    following = next((line for line in lines[end:] if line.strip()), None)
    if following and len(following) - len(following.lstrip()) > len(indent):
        return False
    extra = len(indent) + 4 - (len(lines[pos]) - len(lines[pos].lstrip(b' ')))
    if extra <= 0:
        return False
    for index in range(pos, end):
        if lines[index].strip():
            lines[index] = b' ' * extra + lines[index]
    return True


def _repair_screen_blocks(work, errors, generated):
    """仅修复 SDK 报错行之前的空 $。新版 SL Python 块已经携带缩进。"""
    repairs = {}
    for error in errors:
        rel = error[1].replace('\\', '/')
        if (rel not in generated or not rel.startswith('game/') or '..' in Path(rel).parts
                or ('one-line python statement does not expect a block' not in error[3]
                    and 'Indentation mismatch.' not in error[3])):
            continue
        repairs.setdefault(rel, set()).add(int(error[2]) - 1)
    count = 0
    for rel, positions in repairs.items():
        path = work / rel
        if not path.is_file() or not path.resolve().is_relative_to((work / 'game').resolve()):
            continue
        lines = path.read_bytes().splitlines(keepends=True)
        changed = False
        for pos in positions:
            if not 0 < pos < len(lines):
                continue
            prev = pos - 1
            while prev >= 0 and not lines[prev].strip():
                prev -= 1
            if prev < 0:
                continue
            match = re.fullmatch(rb'( +)\$[ \t]*(\r?\n)', lines[prev])
            if not match or not lines[pos].strip():
                continue
            if not lines[pos].startswith(match[1] + b' ') and not _align_screen_assignment(
                    lines, pos, match[1]):
                continue
            lines[prev] = match[1] + b'python:' + match[2]
            changed = True
            count += 1
        if changed:
            path.write_bytes(b''.join(lines))
    return count


async def generate_tl_templates(sdk_path: str, game_work_dir: Path,
                                decompiled_rel: list, db,
                                logger: TranslationLogger,
                                progress, run_in_executor,
                                cancel_event=None) -> list:
    """SDK 生成翻译模板（自愈重试：隔离损坏的反编译文件后重试）。

    阻塞调用通过 run_in_executor(fn, *args) 调度（调用方传入绑定 loop 与
    None executor 的偏函数）。db 用于回写 decompiled_rpy_files meta；
    progress(pct, text)。返回隔离的 .broken 相对路径列表。
    cancel_event: 可选 threading.Event，置位时终止 SDK 子进程并抛异常。
    失败时仅报告错误类型，避免回显游戏脚本。
    """
    from sdk_manager import SDKManager
    sdk = SDKManager()
    sdk.sdk_path = Path(sdk_path)

    target = await run_in_executor(from_db, db)
    tl_out = game_work_dir / 'game' / 'tl' / target.directory
    existing = await run_in_executor(lambda: any(tl_out.rglob('*.rpy')))

    def _sdk():
        return sdk.generate_translations(str(game_work_dir), target.layer,
                                         cancel_event=cancel_event)

    # 反编译产物可能有语法瑕疵（unrpyc 对部分语句还原不完美，
    # 如空 scene 块），translate 解析到就整体失败。把报错的
    # 反编译文件隔离（改名 .rpy.broken）后重试：损失该文件的
    # 模板，但保住整项目创建。游戏自带源文件报错则不降级，原样抛。
    err_re = re.compile(r'File "([^"\r\n]+\.rpy)", line (\d{1,9})\b([^\r\n]*)')
    decompiled_set = set(decompiled_rel)
    quarantined = []
    # SDK 可能每次只报告一个文件。无损修正不应耗掉缺模块、隔离重试的机会。
    recovery_attempts = 0
    repair_rounds = 0
    while recovery_attempts < 5:
        # CLI 不报告总工作量。每次尝试单独计时，取消后仍等执行器收回进程再回滚。
        tick = timed_check(lambda: None, progress, .55, '正在生成 SDK 翻译模板')
        attempt = asyncio.ensure_future(run_in_executor(_sdk))
        try:
            while not attempt.done():
                _, pending = await asyncio.wait({attempt}, timeout=1)
                if pending:
                    tick()
        finally:
            sdk_result = await attempt
        if sdk_result['success']:
            break
        if sdk_result.get('cancelled'):
            raise Exception('已取消：SDK 生成翻译模板被中止')
        output = sdk_result.get('output') or ''
        errors = list(err_re.finditer(output))
        if errors:
            repaired = await run_in_executor(_repair_screen_blocks, game_work_dir, errors, decompiled_set)
            if repaired:
                repair_rounds += 1
                if repair_rounds > 32:
                    raise Exception('反编译脚本缩进修复重试次数过多，已中止生成翻译文件')
                message = f'已修复 {repaired} 处反编译脚本的 Python 块缩进，正在重新生成翻译文件'
                logger.info(message, panel='projects')
                progress(0.55, message)
                continue
        recovery_attempts += 1
        bad = None
        for m in errors:
            rel = m.group(1).replace('\\', '/')
            if rel in decompiled_set:
                bad = rel
                break
        if bad is None:
            healed = heal_missing_module(
                game_work_dir, sdk_result.get('output') or '')
            if healed:
                logger.warning(
                    f'游戏 init 引用了 SDK 标准库缺失的模块 {healed}，'
                    '已从游戏自带运行库复制到项目副本，重试生成...',
                    panel='projects')
                progress(0.55, f'已补齐缺失模块 {healed}，重试生成...')
                continue
            # 不在日志中回显 SDK 输出里的脚本正文、绝对路径。
            if re.search(r'Could not load file [^\r\n]+\.rpyc\b', output):
                reason = 'SDK 无法读取编译脚本（.rpyc）。请核对游戏运行库版本和原包完整性。'
            elif errors:
                reason = f'游戏脚本解析失败（第 {errors[0][2]} 行），请检查脚本及 SDK 兼容性。'
            else:
                reason = '请检查原包完整性、游戏依赖和 SDK 兼容性。'
            logger.error(reason, panel='projects')
            raise Exception(f'生成翻译文件失败：{sdk_result["message"]}。{reason}')
        src = game_work_dir / bad
        src.rename(src.with_name(src.name + '.broken'))
        quarantined.append(bad + '.broken')
        logger.warning(
            f'反编译文件语法错误，已隔离（该文件的对话将缺失）: {bad}',
            panel='projects')
        progress(0.55, '已隔离损坏的反编译文件，重试生成...')
    else:
        raise Exception(
            'SDK 生成翻译文件失败：损坏的反编译文件过多'
            f'（已隔离 {len(quarantined)} 个仍有报错）')
    if quarantined:
        # 隔离文件加入导出清理清单，并给用户一条汇总
        await run_in_executor(
            db.set_meta, 'decompiled_rpy_files',
            _json.dumps(decompiled_rel + quarantined))
        logger.warning(
            f'共隔离 {len(quarantined)} 个损坏的反编译文件，'
            '对应对话不会出现在翻译列表中', panel='projects')

    # 只有 common.rpy = 游戏脚本一条都没进模板（典型原因：
    # 游戏引擎与 SDK 大版本不匹配，SDK 读不了游戏的 .rpyc），
    # 继续走只会得到一个没有任何对话的空项目。
    # 注意模板目录镜像游戏脚本的子目录结构（脚本在 game/scripts/ 下时
    # 模板落在 tl/chinese/scripts/），必须递归查找。
    has_templates = tl_out.exists() and any(
        p.name != 'common.rpy' for p in tl_out.rglob('*.rpy'))
    if not has_templates:
        raise Exception(
            "SDK 未为游戏脚本生成任何翻译模板（只有 common.rpy）。\n"
            "通常是游戏引擎版本与 SDK 不匹配——请检查游戏的 Ren'Py "
            "版本，在路径配置页下载对应版本的 SDK 后重新创建项目")
    if existing:
        progress(.59, '正在核对已有译文与游戏原文...')
        restored = await run_in_executor(restore_dialogue_anchors, sdk, game_work_dir, target, cancel_event)
        if restored:
            logger.info(f'已按对话编号补回 {restored} 条原文注释', panel='projects')
    return quarantined


def _source_game_dir(manager: ProjectManager, project_dir: Path) -> Path:
    """普通建项和独立调用直接使用项目路径。只有暂存管理器指定发布根。"""
    root = getattr(manager, 'published_projects_dir', None)
    return (root / project_dir.name if root else project_dir) / 'game'


def parse_tl_dir(tl_dir: Path, game_work_dir: Path,
                 logger: TranslationLogger, *,
                 target_language: str = 'chinese', progress=None) -> dict:
    """解析 SDK 生成的 tl 目录（同步，调用方放 executor）。

    当目录内同时存在多个大小写不同的翻译层（如 PocketRainFiles 的 `Chinese` 与 `chinese`）时：
    - 仅将精确匹配 `target_language` 的活动层入库到 dialogues / ui_texts；
    - 非目标层单元完整保留在 `tl_units`（is_active_layer=False），绝不静默丢弃已有译文；
    - 仅有一层时采用该层。多层无法确定目标时，只入库保留单元，业务表保持为空。
    """
    from tl_parser import parse_translation_files
    from services.tl_layer_isolation import determine_target_language
    probe = parse_translation_files(tl_dir, str(game_work_dir), logger=logger, progress=progress)
    layers = probe.get('layers') or {}
    sel = determine_target_language(layers, target_language)
    if sel['ambiguous']:
        if logger:
            logger.warning(
                f"检测到多个翻译层（{'、'.join(sel['candidates'])}）且均不匹配配置目标层 "
                f"'{target_language}'，已列出候选并保留全部层单元供人工确认，不静默择一",
                panel='projects',
            )
    elif sel['target_language'] and len(layers) > 1:
        eff_target = sel['target_language']
        if logger:
            other_desc = '、'.join(
                f"{lang}({st['dialogue_count'] + st['ui_count']}条/已译{st['dialogue_translated'] + st['ui_translated']}条)"
                for lang, st in sorted(layers.items()) if lang != eff_target
            )
            logger.warning(
                f'检测到多个翻译语言层，当前活动目标层为 {eff_target}，'
                f'非目标层已只读保留供对照迁移：{other_desc}',
                panel='projects',
            )
    active_language = sel['target_language'] if sel['candidates'] else ''
    result = {
        **probe,
        'active_language': active_language,
        'dialogues': [row for row in probe['dialogues'] if row['tl_language'] == active_language],
        'ui_texts': [row for row in probe['ui_texts'] if row['tl_language'] == active_language],
    }
    for unit in result['tl_units']:
        unit['is_active_layer'] = bool(active_language and unit['tl_language'] == active_language)
    result['layer_selection'] = sel
    # 保留官中重跑时同层 identifier 失配会追加未译副本，按 (语言层, file, speaker, 原文) 去重
    return dedupe_translations(result)


def _auto_detect_and_save_language_profiles(db, *, logger=None) -> dict | None:
    """离线自动检测项目源语言与文件例外分桶（零模型调用、不覆盖人工锁定、区分无语料/低置信/失败）。"""
    from services.name_matching.language import plan_language_profile_updates
    try:
        rows = db._review_rows(True) if hasattr(db, '_review_rows') else []
        known = [c['display_name'] for c in db.get_characters() if c.get('display_name')]
        existing = db.get_source_language_profiles() if hasattr(db, 'get_source_language_profiles') else []
        plan = plan_language_profile_updates(rows, known_names=known, existing_profiles=existing)
        if plan['status'] == 'no_corpus':
            return None
        if not hasattr(db, 'set_source_language_profile'):
            return plan['detected']
        if plan['changed']:
            with db.exclusive_transaction() as conn:
                for st, sk in plan['deletes']:
                    db._delete_source_language_profile_conn(conn, st, sk)
                for u in plan['upserts']:
                    db._write_source_language_profile_conn(
                        conn,
                        u['scope_type'],
                        u['scope_key'],
                        mode=u['mode'],
                        detected_lang=u['detected_lang'],
                        override_lang=u['override_lang'],
                        candidates=u.get('candidates'),
                        evidence=u.get('evidence'),
                        detector_version=u.get('detector_version', ''),
                    )
            if hasattr(db, 'invalidate_name_caches'):
                db.invalidate_name_caches()
            if hasattr(db, 'refresh_name_sources'):
                db.refresh_name_sources()
        return plan['detected']
    except Exception as exc:
        if logger:
            logger.warning(f'自动识别原文语言失败: {exc}', panel='projects')
        return None


async def _prepare_local_reviews(db, project_dir, logger, progress, cancel_event, run_sync):
    """在新项目的同一连接上完成两项本地扫描，不调用模型或注册子任务。"""
    from services.embedded_pipeline import EmbeddedPipeline
    from services.name_readiness import ensure_name_data
    from services.name_snapshot import save_scan

    pipe = EmbeddedPipeline(db, None, str(project_dir), None, logger)
    rows = await pipe.scan_and_merge(
        on_stage=lambda step, label: progress(.72 + .01 * step, label))
    progress(.76, f'正在筛选内嵌文本（共 {len(rows)} 条）')
    await pipe.screen_undecided(
        rows, skip_ai_prescreen=True, cancel_event=cancel_event,
        on_progress=lambda phase, n, total: progress(
            .76 + .05 * n / max(total, 1), f'内嵌文本 · {phase}... ({int(n)}/{total})'),
        on_saved=lambda n, total: progress(
            .81 + .03 * n / total, f'内嵌文本 · 保存判定... ({n}/{total})'))
    del rows
    progress(.85, '正在准备人名关联…')

    def prepare_names():
        result = ensure_name_data(
            db, 'create', game_work_dir=project_dir / 'game', cancel=cancel_event,
            progress=lambda value, text: progress(.85 + .05 * value, text))
        if result['state'] not in ('ready', 'partial'):
            raise RuntimeError('项目内容正在变化，无法完成人名关联扫描')
        progress(.91, '正在扫描人名关联…')
        save_scan(db, force=True, cancel=cancel_event,
                  progress=lambda value, text: progress(.91 + .08 * value, text))

    await run_sync(prepare_names)
    progress(.99, '人名关联扫描完成')


class ProjectCreator:
    """创建项目（异步编排；阻塞操作全部 run_in_executor）"""

    def __init__(self, project_manager: ProjectManager,
                 logger: TranslationLogger, get_sdk_path=None,
                 ensure_sdk=None):
        self.project_manager = project_manager
        self.logger = logger
        # get_sdk_path(game_dir)：按游戏引擎大版本解析匹配的 SDK 路径
        self.get_sdk_path = get_sdk_path
        # ensure_sdk(game_work_dir, action, progress)：server 注入的异步
        # 保证器（精确版本取用/下载 + 兜底告警）；未注入时走 get_sdk_path
        self.ensure_sdk = ensure_sdk

    async def create(self, name: str, game_dir: str,
                     progress, confirm_official_chinese=None,
                     cancel_event=None, initialize=None,
                     target_locale: str | None = None) -> dict:
        """执行创建。progress(pct, text) 同步回调；confirm_official_chinese
        为 async (file_count) -> str：'delete' 删除官中重译、'keep' 保留
        官中续译、'cancel' 取消创建（旧布尔 True/False 等价 delete/cancel）。
        cancel_event: 可选 threading.Event，传给 SDK 子进程以便中止。

        用户取消：关闭 db、删除项目目录，返回 {'cancelled': True}。
        """
        loop = asyncio.get_event_loop()
        _rie = partial(loop.run_in_executor, None)
        db = None
        # macOS .app 发行包顶层不是工程根（game/ 在 Contents/Resources/
        # autorun 下），先定位真根再建库/复制——否则下游全程找不到 game/
        # 顺带记录 .app 壳位置：导出时把骨架快照套回，产出可双击的 .app
        resolved_root = await _rie(resolve_game_root, game_dir)
        app_root = find_app_root(resolved_root)
        game_dir = str(resolved_root)
        try:
            # 步骤1: 创建项目数据库
            progress(0.05, '正在初始化项目...')

            db = await _rie(
                self.project_manager.create_project, name, game_dir
            )
            target = resolve(target_locale or 'zh-Hans')
            if target_locale:
                await _rie(save_target, db, target)
            project_dir = self.project_manager.project_dir(name)
            if app_root:
                progress(0.055, '正在保留 macOS 应用壳...')
                await _rie(sync_app_shell, project_dir, app_root,
                           self.logger, subprogress(progress, .055, .06))
            game_work_dir = project_dir / 'game'

            # 步骤2: 复制游戏文件（逐文件复制，带进度）
            progress(0.06, '正在复制游戏文件...')
            await copy_with_progress(_rie, game_dir, game_work_dir, progress,
                                     0.06, 0.30)
            progress(0.30, '游戏文件复制完成')

            # 步骤3: 解包 rpa & 反编译 rpyc
            rel_files = await unpack_and_decompile(
                _rie, game_work_dir, db, self.logger, progress)

            # 步骤3.5: 检测官方中文翻译，确认后处理（删除重译 / 保留续译）
            # 必须在解包后（官中可能在 rpa 里）、SDK 生成前检测
            selected = await prepare_target_files(
                _rie, game_work_dir, target, confirm_official_chinese, progress,
                '检测到游戏自带目标语言翻译...', db=db, creating=True)
            if not selected:
                progress(0.50, '已取消创建')
                await _rie(db.close)
                db = None
                await _rie(self.project_manager.delete_project, name)
                self.logger.info('用户取消创建：检测到游戏自带目标语言翻译', panel='projects')
                return {'cancelled': True}

            if selected != target:
                target = selected
                await _rie(save_target, db, target)

            # 步骤4: SDK 生成翻译文件（自愈重试）
            # SDK 加载 .rpy 时会就地重写同名 .rpyc（反编译产物、游戏自带源码
            # 都会被重编），原始字节码被覆盖后不可再生：先备份，导出时还原
            await _rie(backup_original_rpyc, game_work_dir, self.logger,
                       subprogress(progress, .50, .51))
            sdk_path = await resolve_sdk_or_raise(
                _rie, self.get_sdk_path, game_work_dir, '创建',
                ensure_sdk=self.ensure_sdk,
                progress=lambda p, t: progress(0.51 + p * 0.04, t))
            await _rie(record_sdk_usage, db, game_work_dir, sdk_path)
            if sdk_path:
                progress(0.55, '正在使用 SDK 生成翻译文件...')
                await generate_tl_templates(
                    sdk_path, game_work_dir, rel_files, db,
                    self.logger, progress, _rie, cancel_event=cancel_event)

            progress(0.60, 'SDK 模板就绪')

            # 步骤5: 解析翻译文件
            tl_dir = game_work_dir / 'game' / 'tl' / target.directory
            tl_exists = await _rie(tl_dir.exists)
            tl_result = {}
            if tl_exists:
                progress(0.62, '正在解析翻译文件...')
                import inspect
                parse = parse_tl_dir
                if 'progress' in inspect.signature(parse).parameters:
                    parse = partial(parse, progress=subprogress(progress, .62, .645))
                if target.layer != 'chinese':
                    parse = partial(parse, target_language=target.layer)
                source_root = _source_game_dir(self.project_manager, project_dir)
                tl_result = await _rie(parse, tl_dir, source_root, self.logger)
                if target_locale and tl_result.get('layers') and tl_result.get('active_language') != target.layer:
                    raise ValueError('未找到指定目标翻译层，请检查游戏的翻译文件')

                def _save_tl():
                    db.insert_dialogues(tl_result.get('dialogues', []))
                    db.insert_ui_texts(tl_result.get('ui_texts', []))
                    if hasattr(db, 'save_tl_units') and tl_result.get('tl_units'):
                        db.save_tl_units(tl_result['tl_units'])
                        if hasattr(db, 'link_tl_units_to_rows'):
                            db.link_tl_units_to_rows()
                    if tl_result.get('active_language'):
                        db.set_meta('tl_target_language', tl_result['active_language'])

                await _rie(_save_tl)

            # 步骤6: 解析角色 + 统计台词数（无模板时也保留角色清单）
            progress(0.65, '正在解析角色信息...')
            import inspect as _inspect
            _rc_fn = (
                partial(refresh_characters, skip_template_refresh=True, phases=subprogress(progress, .65, .68))
                if 'skip_template_refresh' in _inspect.signature(refresh_characters).parameters
                else refresh_characters
            )
            await _rie(_rc_fn, game_work_dir, db, tl_result.get('dialogues', []))

            # 步骤6.5: 回扫源码定位 UI 字符串出处
            if tl_exists:
                progress(0.68, '正在定位字符串上下文...')
                await locate_ui_hints(
                    _rie, game_work_dir, db, self.logger, '建项', subprogress(progress, .68, .7))

            progress(0.70, '正在清理冲突文件...')

            # 步骤7: 清理冲突文件
            await _rie(cleanup_conflicts, game_work_dir, self.logger)

            # 先应用项目偏好和人名设置，再构建首次打开时可直接读取的审查列表。
            if initialize:
                await _rie(initialize, db)
            await _prepare_local_reviews(db, project_dir, self.logger, progress, cancel_event, _rie)

            # 更新时间戳和统计
            def _finalize():
                db.set_meta("updated_at", datetime.now().isoformat())
                current_version = app_version()
                if parse_version(current_version) is not None:
                    db.set_meta("app_version", current_version)
                d_count = db.get_dialogue_count()
                u_count = db.get_ui_text_count()
                db.close()
                return d_count, u_count

            d_count, u_count = await _rie(_finalize)
            db = None

            progress(1.0, f'✅ 创建成功，已提取 {d_count["total"]} 条对话与 {u_count["total"]} 条界面文本')
            result = {'success': True,
                      'dialogues': d_count['total'], 'ui_texts': u_count['total']}
            if tl_result.get('layer_selection', {}).get('ambiguous'):
                result['layer_selection'] = tl_result['layer_selection']
            return result

        except Exception:
            if db is not None:
                try:
                    await _rie(db.close)
                except Exception:
                    pass
            raise
