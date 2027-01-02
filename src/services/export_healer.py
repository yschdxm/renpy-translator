"""导出后编译校验与自愈

校验：对导出目录跑 SDK translate（等价于全量解析所有 .rpy，含 tl 模板），
解析报错中的 File/line 定位出错点。

源码只读化后内嵌 wrap 只存在于导出副本（每轮导出重新应用），工作副本
从未被包裹——内嵌修复不需要拆源码/SDK 重生成，标 skipped + 重导出即可。

错误分类（报错文件位置 + 内嵌标记库对照，均为机械判定）：
- game/tl/ 下：定位出错条目原文，对照内嵌标记库——
  · 条目原文命中已标记候选 → 内嵌标记问题，命中行标 skipped
    （重生成 zz 表）→ 重新导出
  · 未命中 → 译文问题：AI 修译文（fix/blank）→ 更新库 → 重填 tl → 再校验
- game/ 其他 → 内嵌标记问题：按报错位置 ±3 行找已标记候选，同上
- 其他位置   → 不可修复，响亮失败

每轮至少修复一处才继续，最多 MAX_ROUNDS 轮。
"""
import prompt_store
import asyncio
import json
import re
import threading
from pathlib import Path

import markup_check
from services.translation_quality import safety_problems
from database import ProjectDatabase
from logger import TranslationLogger
from services.game_export import (build_identity_index, dialogue_statement_text,
                                  resolve_statement_identity,
                                  rewrite_dialogue_statement,
                                  rewrite_string_new_statement)
from services.translation_targets import Target, from_db as target_from_db

# Ren'Py 报错中的文件/行号（traceback 与 parser 错误都含此格式）
_ERR_RE = re.compile(r'File "([^"]+\.rpy)", line (\d+)[,:]?\s*(.*)')

# tl 模板中的条目定位
_OLD_RE = re.compile(r'^\s*old\s+"(.*)"\s*$')
_NEW_RE = re.compile(r'^\s*new\s+"(.*)"\s*$')
# 对话注释行：说话人可为 0..N 个 token（普通词/带点/下标/连字符属性/
# @ 临时属性——图像属性 say 如 `# Mc terrified "..."`，Ren'Py 6.12.1+），
# 只跳过不捕获；引号说话人（`# "Janitor" "text"`）及其后属性词
# （`# "Janitor" happy "text"`）同样跳过不捕获，组 1 恒为原文。
# 文本到第一个未转义引号截止（对齐 tl_parser 627ee82）：贪婪 `"(.*)"`
# 会把行尾 say 参数（`"..." (color="#487269")`）里的引号吞进原文、也会
# 把引号说话人的 who 并进文本；不锚定行尾，尾参天然留在匹配之外
# （定位只要原文正确，无需保留尾参）
_COMMENT_STR_RE = re.compile(
    r'^\s*#\s+(?:(?:[\w.\[\]-]+|@\s*[\w.\[\]-]+)\s+)*'
    r'(?:"(?:[^"\\]|\\.)*"(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+)?'
    r'"((?:[^"\\]|\\.)*)"')
_PATH_COMMENT_RE = re.compile(r'^\s*#\s*(game/|[\w./-]+\.rpym?:\d+)')

# 提示词模板在 prompt_store（export.fix，可自定义）



class ExportHealer:
    """导出后校验与自愈（异步，在导出任务线程中调用）"""

    MAX_ROUNDS = 3      # 校验-修复循环上限
    LINE_TOLERANCE = 3  # 内嵌候选行号与报错行号的容差

    def __init__(self, db: ProjectDatabase, translator, project_dir: str,
                 sdk_path: str, logger: TranslationLogger, exporter):
        self.db = db
        self.translator = translator
        self.project_dir = Path(project_dir)
        self.game_root = self.project_dir / 'game'
        self.sdk_path = sdk_path
        self.logger = logger
        self.exporter = exporter  # GameExporter（重填 tl 用）
        self._cancel_check = None
        # 内部取消事件：包装 cancel_check 时置位；_sdk_cancel_event 为实际
        # 传给 SDK 子进程的事件（外部传入时指向外部事件）
        self._cancel_event = threading.Event()
        self._sdk_cancel_event = self._cancel_event

    def _check_cancel(self):
        if self._cancel_check is not None:
            self._cancel_check()

    # ========== 总入口 ==========

    async def validate_and_heal(self, export_dir: Path, log,
                                cancel_check=None, cancel_event=None) -> str:
        """校验导出目录并按需自愈，返回 'ok' | 'reexport' | 'fail'

        cancel_check: 可调用对象，抛异常即中止（任务取消用）。
        cancel_event: 可选 threading.Event（任务取消信号），传入后 SDK
            子进程在取消时被立即终止；不传则退化为包装 cancel_check
            （只有检查点触发后才置位，在飞的 SDK 调用不能及时中止）。
        """
        if cancel_event is not None:
            # 外部事件（如 job.cancel_event），直接使用，绝不清除
            self._sdk_cancel_event = cancel_event
        else:
            self._cancel_event.clear()
            self._sdk_cancel_event = self._cancel_event
            if cancel_check is not None:
                # 包装一层：取消异常触发时同步置位 _cancel_event，
                # 让正在跑的 SDK 子进程（_validate/_regen）随之终止
                raw_check = cancel_check

                def cancel_check():
                    try:
                        raw_check()
                    except Exception:
                        self._cancel_event.set()
                        raise
        self._cancel_check = cancel_check
        # 与本次校验同寿命。下一次导出（包括重导出）重新读取项目里的人工修订。
        self._rejected = {}
        try:
            return await self._validate_rounds(export_dir, log)
        finally:
            self._rejected = None

    async def _validate_rounds(self, export_dir: Path, log) -> str:
        loop = asyncio.get_event_loop()
        for round_no in range(1, self.MAX_ROUNDS + 1):
            self._check_cancel()
            log(f'编译校验（第 {round_no}/{self.MAX_ROUNDS} 轮）...')
            errors = await loop.run_in_executor(
                None, self._validate, export_dir)
            if not errors:
                # SDK 校验会重新生成模板：源码中任何 _()（导出时包的 wrap、
                # 游戏原生 _()、游戏补丁引入的 _()）此刻都被提取成 old 条目，
                # 与 zz 表/其他模板里的同名条目构成"重复 old"（Ren'Py 加载
                # 硬错误）。必须在打包前清扫——这是最后一道也是唯一一道
                # 能覆盖"校验时才生成的模板"的防线。
                from services.game_export import dedupe_string_tables
                target = self._target()
                await loop.run_in_executor(
                    None, lambda: dedupe_string_tables(
                        export_dir, log, target.layer,
                        target_dir=target.directory))
                log('编译校验通过')
                return 'ok'
            log(f'发现 {len(errors)} 处报错，开始自动修复:')
            action = await self._heal_round(errors, export_dir, log)
            if action == 'reexport':
                return 'reexport'
            if action == 'fail':
                return 'fail'
        log('自动修复已达最大轮数，编译仍未通过。'
            '请打开任务日志查看报错译文，修订后重新导出')
        return 'fail'

    # ========== 校验 ==========

    def _validate(self, export_dir: Path) -> list:
        """SDK translate 校验（会重新生成模板但保留已填译文），返回错误列表"""
        from sdk_manager import SDKManager
        sdk = SDKManager()
        sdk.sdk_path = Path(self.sdk_path)
        result = sdk.generate_translations(
            str(export_dir), self._target().layer,
            cancel_event=self._sdk_cancel_event)
        if result.get('cancelled'):
            # 子进程因取消被终止：有 cancel_check 时抛取消异常，否则响亮失败
            self._check_cancel()
            raise RuntimeError('编译校验已取消')
        if result['success']:
            return []
        if result.get('crash'):
            raise RuntimeError(f"Ren’Py {result['crash']}，重试后仍无法完成编译校验。"
                               '请检查对应版本的 SDK 是否完整后重新导出。')

        output = result.get('output', '') or result.get('message', '')
        errors = []
        seen = set()
        for m in _ERR_RE.finditer(output):
            rel = m.group(1).replace('\\', '/')
            key = (rel, int(m.group(2)))
            if key in seen:
                continue
            seen.add(key)
            errors.append({'file': rel, 'line': key[1],
                           'msg': m.group(3).strip()[:200]})
        if not errors:
            # 引擎输出可能包含游戏正文和本机路径，不能直接写入应用日志。
            self.logger.error('SDK 编译校验失败，未返回可定位的脚本行号', panel='export')
            raise RuntimeError(
                '编译校验失败，且无法定位出错位置。'
                '请检查游戏引擎版本与 SDK 是否匹配。')
        return errors

    # ========== 单轮修复 ==========

    async def _heal_round(self, errors: list, export_dir: Path, log) -> str:
        """返回 'fixed'（译文已修，可再校验）| 'reexport' | 'fail'"""
        loop = asyncio.get_event_loop()
        tl_errors, game_errors, other_errors = [], [], []
        for e in errors:
            f = e['file']
            if '/tl/' in f or f.startswith('game/tl/'):
                tl_errors.append(e)
            elif f.startswith('game/'):
                game_errors.append(e)
            else:
                other_errors.append(e)

        if other_errors:
            for e in other_errors:
                log(f"  无法修复的报错，且不在翻译文件内：{e['file']}:{e['line']} {e['msg']}。"
                    "请将该信息提供给开发者")
            return 'fail'

        # 保留的反编译文件（语言按钮/内嵌译文载体）编译报错：不是内嵌
        # 反编译文件编译报错（保留的与未保留的）——按文件放弃（记入
        # dropped_decompiled_files）并重新导出，该文件回退原始 rpyc
        kept_meta = await loop.run_in_executor(
            None, self.db.get_meta, 'kept_decompiled_files')
        kept = set(json.loads(kept_meta or '[]'))
        decompiled_meta = await loop.run_in_executor(
            None, self.db.get_meta, 'decompiled_rpy_files')
        decompiled = set(json.loads(decompiled_meta or '[]'))
        broken = sorted({e['file'] for e in game_errors} & (kept | decompiled))
        if broken:
            dropped_meta = await loop.run_in_executor(
                None, self.db.get_meta, 'dropped_decompiled_files')
            dropped = sorted(set(json.loads(dropped_meta or '[]'))
                             | set(broken))
            await loop.run_in_executor(
                None, self.db.set_meta, 'dropped_decompiled_files',
                json.dumps(dropped))
            for f in broken:
                log(f'  反编译文件 {f} 编译报错，放弃该文件'
                    '（回退原始 rpyc）并重新导出')
            return 'reexport'

        # tl 报错不等于译文问题：内嵌标记的字符串导出后也会在 tl 中生成
        # old/new 条目，需对照内嵌标记库区分根因
        embedded_rows = []
        trans_errors = []
        if tl_errors:
            marked = await loop.run_in_executor(
                None, self.db.get_marked_embedded)
            identity = await loop.run_in_executor(
                None, self._build_identity_index)
            target_lang = self._active_target_language()
            for e in tl_errors:
                tl_path = export_dir / e['file']
                try:
                    tl_lines = tl_path.read_text(encoding='utf-8', errors='ignore').split('\n')
                    blk_lang = self._block_language_at(tl_lines, int(e['line']) - 1)
                except OSError:
                    blk_lang = ''
                if blk_lang and blk_lang != target_lang:
                    log(f"  {e['file']}:{e['line']} 位于非目标层 ({blk_lang})，跳过不影响活动层")
                    continue
                entry = self._locate_entry(tl_path, e['line'], identity)
                hit = self._match_embedded(entry[1] if entry else None, marked)
                if hit:
                    embedded_rows.append(hit)
                else:
                    trans_errors.append(e)

        if game_errors or embedded_rows:
            # 内嵌标记问题：命中行标 skipped + 重生成 zz 表 → 重新导出
            # （优先于译文修复，因为重导出会重建整个 tl，
            # 译文修复等重新导出后再做）
            ok = await self._heal_embedded(game_errors, embedded_rows, log)
            return 'reexport' if ok else 'fail'

        if trans_errors:
            if not self.translator:
                log('  译文存在编译错误需要自动修复，但尚未配置模型。'
                    '请先在模型配置页配置模型，再重新导出')
                return 'fail'
            fixed = await self._heal_translations(
                trans_errors, export_dir, log, identity=identity)
            return 'fixed' if fixed else 'fail'

        return 'fail'

    @staticmethod
    def _match_embedded(original, marked: list):
        """tl 条目原文是否对应某个已标记的内嵌候选（考虑转义差异）"""
        if not original:
            return None
        variants = {original, original.replace('\\n', '\n')}
        for r in marked:
            if r['text'] in variants:
                return r
        return None

    # ========== 译文修复（tl 模板内的错误） ==========

    def _build_identity_index(self):
        """真实库包含全部活动层原文；轻量测试/旧调用以真实 pairs 原文回退。"""
        target_lang = self._active_target_language()
        disk_has_other = getattr(self.exporter, '_disk_has_other_layer', False) is True
        pairs = (self.db.iter_translated_pairs(strict_layer=True) if disk_has_other
                 else self.db.iter_translated_pairs())
        if callable(getattr(self.db, 'get_all_dialogues', None)) \
                and callable(getattr(self.db, 'get_all_ui_texts', None)):
            all_dlgs = self.db.get_all_dialogues()
            all_uis = self.db.get_all_ui_texts()
            has_other = disk_has_other or any(
                (r.get('tl_language') or '') not in ('', target_lang)
                for rows in (all_dlgs, all_uis) for r in rows
            )
            if not has_other and callable(getattr(self.db, 'get_tl_layer_summary', None)):
                try:
                    ls = self.db.get_tl_layer_summary()
                    has_other = bool(
                        ls.get('has_multiple_layers')
                        or any((l.get('tl_language') or '') not in ('', target_lang) for l in (ls.get('layers') or ()))
                    )
                except Exception:
                    pass
            originals = [
                r['original_text']
                for rows in (all_dlgs, all_uis)
                for r in rows
                if r.get('tl_language') == target_lang or (not has_other and not r.get('tl_language'))
            ]
        else:
            originals = [original for original, _text in pairs]
        return build_identity_index(originals, pairs)

    def _target(self) -> Target:
        return target_from_db(getattr(self, 'db', None))

    def _active_target_language(self) -> str:
        return self._target().layer

    @staticmethod
    def _block_language_at(lines: list[str], idx: int) -> str:
        """向上查找 idx 所属的 translate 块语言标识（区分大小写，兼容首行 UTF-8 BOM），无块头返回 ''。"""
        head_re = re.compile(r'^translate\s+(\S+)\s+\S+')
        for j in range(min(idx, len(lines) - 1), -1, -1):
            line = lines[j].lstrip('\ufeff') if j == 0 else lines[j]
            if line and not line[0].isspace():
                m = head_re.match(line)
                if m:
                    return m.group(1)
        return ''

    @staticmethod
    def _write_entry_text(tl_file: Path, err_line: int, kind: str,
                          text: str, target_language: str | None = None) -> bool:
        """按已定位报错行定向写入 fix/blank 结果，严格遵守活动目标层约束，绝不改写非目标层。"""
        try:
            lines = tl_file.read_text(encoding='utf-8', errors='ignore').split('\n')
        except OSError:
            return False
        idx = err_line - 1
        if not 0 <= idx < len(lines):
            return False
        blk_lang = ExportHealer._block_language_at(lines, idx)
        expected_lang = (target_language or 'chinese').strip() or 'chinese'
        if blk_lang and blk_lang != expected_lang:
            return False
        if kind == 'dialogue':
            new_line = rewrite_dialogue_statement(lines[idx], text)
        else:
            new_line = rewrite_string_new_statement(lines[idx], text)
        if new_line is None:
            return False
        lines[idx] = new_line
        try:
            tl_file.write_text('\n'.join(lines), encoding='utf-8')
        except OSError:
            return False
        return True

    async def _heal_translations(self, errors: list, export_dir: Path,
                                 log, identity=None) -> bool:
        """逐条修复。被拒的建议只在导出副本恢复原文，明确的 blank 才清空库内译文。"""
        loop = asyncio.get_event_loop()
        fixed_any = False
        rejected = getattr(self, '_rejected', None)
        if rejected is None:
            rejected = {}  # 独立调用单轮修复时不跨调用保留
        restore = {}
        if identity is None:
            identity = await loop.run_in_executor(None, self._build_identity_index)
        for e in errors:
            self._check_cancel()
            tl_file = export_dir / e['file']
            target_lang = self._active_target_language()
            try:
                tl_lines = tl_file.read_text(encoding='utf-8', errors='ignore').split('\n')
                blk_lang = self._block_language_at(tl_lines, int(e['line']) - 1)
            except OSError:
                blk_lang = ''
            if blk_lang and blk_lang != target_lang:
                log(f"  {e['file']}:{e['line']} 位于非目标层 ({blk_lang})，保持只读不改写")
                continue
            entry = self._locate_entry(tl_file, e['line'], identity)
            if not entry:
                log(f"  {e['file']}:{e['line']} 无法定位出错条目，跳过")
                continue
            kind, original = entry
            file_original = original
            location = (tl_file, e['line'])
            if location in rejected or location in restore:
                log(f"  {e['file']}:{e['line']} 已回退原文，跳过重复修复")
                continue
            finder = (self.db.find_dialogue_by_original if kind == 'dialogue'
                      else self.db.find_ui_text_by_original)
            def _find_scoped(orig_txt: str):
                if getattr(self.exporter, '_disk_has_other_layer', False) is True:
                    return finder(orig_txt, tl_language=target_lang, strict_layer=True)
                try:
                    return finder(orig_txt, tl_language=target_lang)
                except TypeError:
                    return finder(orig_txt)
            row = await loop.run_in_executor(None, _find_scoped, original)
            if not row and kind == 'ui':
                normalized = markup_check.normalize_interpolation_flags(original)
                if normalized != original:
                    row = await loop.run_in_executor(None, _find_scoped, normalized)
            if not row or not row.get('translated_text'):
                log(f"  {e['file']}:{e['line']} 库中未找到对应译文，跳过")
                continue
            # 校验和 AI 使用库内规范原文；blank 写回仍用文件 old 形态。
            original = row.get('original_text') or original

            from llm_client import run_in_executor_with_context
            action, new_text = await run_in_executor_with_context(
                loop, None, self._ai_fix, e, original, row['translated_text'],
                tl_file, extra_ctx={'stage': 'export_healer'})
            if action == 'fix' and new_text and safety_problems(original, new_text):
                log(f"  {e['file']}:{e['line']} 自愈译文仍未通过标记校验，保留库内译文")
                restore[location] = (kind, file_original, target_lang)
                continue
            if (action == 'fix' and new_text) or action == 'blank':
                replacement = new_text if action == 'fix' else file_original
                written = await loop.run_in_executor(
                    None, self._write_entry_text, tl_file, e['line'], kind,
                    replacement, self._active_target_language())
                if not written:
                    log(f"  {e['file']}:{e['line']} 无法定向写回条目，跳过")
                    continue
                if hasattr(type(self.db), 'save_translation_if_unchanged'):
                    saved = await loop.run_in_executor(
                        None, self.db.save_translation_if_unchanged, kind, row['id'],
                        row['translated_text'], new_text)
                    if saved != new_text:
                        raise RuntimeError('校验期间译文已修改，已保留人工编辑，请重新导出')
                else:
                    update = self.db.update_dialogue if kind == 'dialogue' else self.db.update_ui_text
                    await loop.run_in_executor(None, update, row['id'], new_text)
                if action == 'fix':
                    log(f"  修复译文: {original[:30]!r} → {new_text[:30]!r}")
                else:
                    log(f"  放弃该条翻译（回退原文）: {original[:40]!r}")
                fixed_any = True
            else:
                log(f"  AI 无法修复该句，已保留英文原文。"
                    f"请在翻译界面手动修订该句后重新导出: {original[:40]!r}")

        if fixed_any:
            # 重新填充导出的 tl（填充按原文键查找，幂等）
            log('重新填充导出的翻译文件...')
            translation_dict = await loop.run_in_executor(
                None, self.exporter.build_translation_dict)
            tl_dir = export_dir / 'game' / 'tl' / self._target().directory
            await loop.run_in_executor(
                None, self.exporter._fill_dialogue, tl_dir,
                translation_dict, None)
            await loop.run_in_executor(
                None, self.exporter._fill_strings, tl_dir,
                translation_dict, None)
            # 重填路径的解析异常同样必须报告（否则静默落进最终包）
            await loop.run_in_executor(
                None, self.exporter._report_extract_miss, log)
            # 同名冲突同理：重填后清单必须清空并报给用户
            await loop.run_in_executor(
                None, self.exporter._report_override_conflicts, log)
            # 只有重填会带回前几轮被拒的译文。无新修复时，旧记录不能算作进展。
            restore.update(rejected)

        for (tl_file, line), (kind, original, language) in restore.items():
            self._check_cancel()
            # SDK 可能重新生成模板，不能仅凭旧行号覆盖另一个条目。
            if (tl_file, line) in rejected:
                current = await loop.run_in_executor(None, self._locate_entry, tl_file, line, identity)
                if current != (kind, original):
                    log(f"  {tl_file.name}:{line} 回退条目已变化，停止自动修复")
                    return False
            if not await loop.run_in_executor(
                    None, self._write_entry_text, tl_file, line, kind, original, language):
                log(f"  {tl_file.name}:{line} 无法定向写回原文，已保留库内译文")
                return False
        rejected.update(restore)
        return fixed_any or bool(restore)

    def _locate_entry(self, tl_file: Path, err_line: int, identity=None):
        """从报错行定位出错条目，返回 ('dialogue'|'ui', 原文) 或 None

        多语句块（注释序列在前、语句序列在后）按位置映射到对应注释——
        向上找最近注释会把任何语句的报错都映射到最后一条注释的原文，
        自愈会修/清空无辜条目；单条目形态即 1:1 特例。块外退化为向上
        找最近注释/old。
        """
        try:
            lines = tl_file.read_text(encoding='utf-8', errors='ignore').split('\n')
        except OSError:
            return None
        start = min(err_line - 1, len(lines) - 1)

        # old/new 是 strings 的明确结构，说明注释不参与对话位置配对。
        if 0 <= start < len(lines) and (
                _OLD_RE.match(lines[start]) or _NEW_RE.match(lines[start])):
            for i in range(start, max(start - 15, -1), -1):
                m = _OLD_RE.match(lines[i])
                if m:
                    return 'ui', m.group(1).replace('\\"', '"')
            return None

        # 报错行在语句序列内（非空非注释行）→ 位置配对
        if 0 <= start < len(lines) and lines[start].strip() \
                and not lines[start].lstrip().startswith('#'):
            # 当前语句自身可识别时优先于注释位置：原文直接命中，当前
            # 译文通过唯一反查命中。乱序/重复注释不会误导数据库更新。
            statement_text = dialogue_statement_text(lines[start])
            if statement_text and identity is not None:
                status, original = resolve_statement_identity(
                    statement_text, None, False, identity)
                if status == 'ambiguous':
                    return None
                if status == 'ok':
                    return 'dialogue', original
            s_start = start
            while s_start - 1 >= 0:
                prev = lines[s_start - 1]
                if prev.strip() and not prev.lstrip().startswith('#'):
                    s_start -= 1
                else:
                    break
            s_end = s_start
            while s_end < len(lines) and lines[s_end].strip() \
                    and not lines[s_end].lstrip().startswith('#') \
                    and not lines[s_end].lstrip().startswith('translate '):
                s_end += 1
            n_stmts = s_end - s_start
            cmts = []
            j = s_start - 1
            while j >= 0:
                lj = lines[j]
                if not lj.strip():
                    break   # 空行打断：不得跨块收集
                if _PATH_COMMENT_RE.match(lj):
                    break   # 位置注释打断
                if re.match(r'^\s*#', lj):
                    # 非台词语句注释（# show e happy / # nvl clear）留
                    # 占位保持位置对齐，与 game_export._handle、tl_parser
                    # 的收集纪律一致——遇非台词注释即停会让后续注释漏收、
                    # 位置错位（报错在首句却定位到末句）
                    m = _COMMENT_STR_RE.match(lj)
                    cmts.append(m.group(1).replace('\\"', '"') if m else None)
                    j -= 1
                    continue
                break   # 非注释行（translate 行等）打断
            cmts.reverse()
            n_dialogue = sum(
                dialogue_statement_text(lines[idx]) is not None
                for idx in range(s_start, s_end))
            if identity is not None and n_dialogue > 1:
                # 多台词块没有语句级命中时不使用位置猜测；乱序块即使
                # 数量相等也可能把修复写到另一条数据库原文。
                return None
            if identity is not None and cmts and len(cmts) != n_stmts:
                # 数量不配对且语句无法反查时无法安全消歧，宁可跳过也
                # 不得按位置更新另一条原文的数据库记录。
                return None
            idx = start - s_start
            if idx < len(cmts) and cmts[idx] is not None:
                return 'dialogue', cmts[idx]

        for i in range(start, max(start - 15, -1), -1):
            line = lines[i]
            m = _OLD_RE.match(line)
            if m:
                return 'ui', m.group(1).replace('\\"', '"')
            if _PATH_COMMENT_RE.match(line):
                continue
            m = _COMMENT_STR_RE.match(line)
            if m:
                return 'dialogue', m.group(1).replace('\\"', '"')
        return None

    def _ai_fix(self, error: dict, original: str, current: str,
                tl_file: Path) -> tuple:
        """AI 审查并修复译文，返回 ('fix', 新译文) | ('blank', '') | ('', '')"""
        context = ''
        try:
            lines = tl_file.read_text(encoding='utf-8', errors='ignore').split('\n')
            s = max(0, error['line'] - 6)
            e = min(len(lines), error['line'] + 5)
            context = '\n'.join(f'{i + 1:>5}│{lines[i]}' for i in range(s, e))
        except OSError:
            pass
        prompt = prompt_store.render(
            'export.fix', err_file=error['file'], err_line=error['line'],
            err_msg=error['msg'], original=original,
            current=current, context=context)
        try:
            result = self.translator.analyze_text(prompt, task_type='export_fix')
            m = re.search(r'\{.*\}', result, re.S)
            if not m:
                return '', ''
            parsed = json.loads(m.group(0))
            action = parsed.get('action', '')
            return action, str(parsed.get('text', '')).strip()
        except Exception as e:
            self.logger.error(f'AI 修复译文失败: {e}', panel='export')
            return '', ''

    # ========== 内嵌标记修复（导出副本编译错误） ==========

    async def _heal_embedded(self, errors: list, direct_rows: list, log) -> bool:
        """命中行标 skipped 并重生成 zz 表，触发重导出

        源码只读原则：工作副本从未被包裹，无需拆包；wrap 包裹只存在于
        导出副本（每轮导出重新生成），把出问题的行标 skipped 后重导出
        即不再包裹该处。修复回路从"改源码+SDK 重生成+重导出"变为
        "改 DB+重导出"，无 SDK 往返。

        errors: game 源码报错（按位置 ±3 行匹配候选）
        direct_rows: tl 报错中按条目原文已命中的候选行（直接使用）
        """
        loop = asyncio.get_event_loop()

        marked = await loop.run_in_executor(None, self.db.get_marked_embedded)
        rows = list(direct_rows)
        seen_ids = {r['id'] for r in rows}
        for e in errors:
            # 报错路径相对导出目录（game/xxx.rpy），候选 rel_file 相对 game/game/
            rel = e['file']
            if rel.startswith('game/'):
                rel = rel[len('game/'):]
            hits = [r for r in marked
                    if r['rel_file'] == rel
                    and abs(r['line'] - e['line']) <= self.LINE_TOLERANCE]
            if not hits:
                log(f"  {e['file']}:{e['line']} 此处译文无法自动修复，已保留英文原文。"
                    f"请在翻译界面找到该句并手动修订后重新导出")
                return False
            for r in hits:
                if r['id'] not in seen_ids:
                    seen_ids.add(r['id'])
                    rows.append(r)

        for r in rows:
            log(f"  放弃该处翻译（标 skipped）: {r['text'][:40]!r} "
                f"({r['rel_file']}:{r['line']})")

        # 标 skipped + 重生成 zz 表（条目移除）；wrap 位置坐标保持，
        # skipped 行不再出现在 get_marked_embedded，导出时不再包裹
        ids = [r['id'] for r in rows]
        await loop.run_in_executor(
            None, self.db.set_embedded_status, ids, 'skipped')
        from services.embedded_table import regen_embedded_table
        await loop.run_in_executor(
            None, regen_embedded_table, self.db, self.game_root, self.logger)
        return True
