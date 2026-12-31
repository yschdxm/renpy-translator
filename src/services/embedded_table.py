r"""内嵌文本的 strings 表应用路径（apply_path='table'）

把选中的显示类内嵌字符串直接写进 `game/tl/chinese/zz_embedded.rpy` 的
`translate chinese strings:` 块（old "..." / new ""），不改动游戏源码。

为什么表路径是默认（与 _() 包裹的对比）：
- 零源码修改：游戏更新无需重包（rewrap），反编译游戏也不受影响
- 双重用途字符串天然安全：Ren'Py 渲染任何 Text displayable 前都会
  translate_string 查表（substitutions.substitute, translate=True），
  逻辑代码里变量仍持有原文值，== 比较/键查找不受影响；只有显示层
  看到译文。_() 包裹则把逻辑值也译了，比较失效。

文本形态（最易踩的坑，已配闭环测试）：
- 文件形态：old 行里 `\` 写 `\\`、`"` 写 `\"`、真实换行写字面 `\n`
  （escape_tl_old）
- 入库形态（ui_texts.original_text）：`_fill_strings` 与
  `_parse_strings_block` 读 old 行时只反转义 `\"`——所以入库形态 =
  文件形态仅去掉引号转义（to_db_form：`\` 仍双写、换行仍是字面 \n）。
  导出的 translation_dict 以入库形态为 key，两边必须严格一致，
  否则译文永远填不进。
- 重复 old 是 Ren'Py 硬错误（Duplicate translation）：写前必须
  收集其余 tl 文件的 old 集合去重（existing_tl_olds）。
"""
import re
from pathlib import Path

from embedded_strings import resolve_source_root
from services.transfer_progress import subprogress, tracked

ZZ_NAME = 'zz_embedded.rpy'

_OLD_LINE_RE = re.compile(r'^\s+old\s+"(.*)"')


def to_db_form(text: str) -> str:
    r"""候选原文（真实形态）→ 入库形态（`\` 双写、换行字面 \n）"""
    return (text.replace('\\', '\\\\').replace('\n', '\\n')
            .replace('\v', '\\v').replace('\f', '\\f').replace('\r', '\\r')
            .replace('\b', '\\b').replace('\a', '\\a').replace('\t', '\\t'))


def escape_tl_old(text: str) -> str:
    """候选原文（真实形态）→ tl old 行的文件形态（再补引号转义）"""
    return to_db_form(text).replace('"', '\\"')


_STRINGS_HEAD_RE = re.compile(r'^translate\s+(\S+)\s+strings\s*:')
_TRANSLATE_HEAD_RE = re.compile(r'^translate\s+\S+\s+\S+')


def existing_tl_olds(tl_dir: Path, *, target_language: str = 'chinese', progress=None) -> set:
    """其余 tl 文件中属于活动目标层（精确区分大小写）的全部 old 文本（排除 ZZ 自身）。"""
    olds = set()
    tl_dir = Path(tl_dir)
    if not tl_dir.is_dir():
        return olds
    for rpy in tracked(sorted(tl_dir.rglob('*.rpy')), progress, '正在扫描翻译模板'):
        if rpy.name == ZZ_NAME:
            continue
        try:
            lines = rpy.read_text(encoding='utf-8-sig', errors='ignore').split('\n')
        except OSError:
            continue
        in_target_strings = False
        has_any_header = False
        for line in lines:
            if _TRANSLATE_HEAD_RE.match(line):
                has_any_header = True
                hm = _STRINGS_HEAD_RE.match(line)
                in_target_strings = bool(hm and hm.group(1) == target_language)
                continue
            if has_any_header and not in_target_strings:
                continue
            m = _OLD_LINE_RE.match(line)
            if m:
                olds.add(m.group(1).replace('\\"', '"'))
    return olds


def collect_table_entries(rows: list, source_root: Path,
                          existing_olds: set, progress=None) -> tuple:
    """从 marked 行收集可写条目：
    - 源码仍存在（raw 字面量 verbatim 仍在原文件里；消失的不写——
      文本回归后下次 regen 自动恢复）
    - 不在现有 old 集合（重复 old 是 Ren'Py 硬错误；已存在的不写——
      现有条目提供同一译文）
    - 按入库形态去重（表是全局精确查找，同一文本一条即可）

    返回 (entries, vanished, duped)：vanish/duped 仅用于日志区分
    """
    entries = []
    seen = set(existing_olds)
    vanished = duped = 0
    for r in tracked(rows, progress, '正在核对内嵌文本'):
        path = Path(source_root) / r['rel_file']
        try:
            content = path.read_text(encoding='utf-8', errors='ignore')
        except OSError:
            vanished += 1
            continue
        if r['raw'] not in content:
            vanished += 1
            continue
        db_form = to_db_form(r['text'])
        if db_form in seen:
            duped += 1
            continue
        seen.add(db_form)
        entries.append({'text': r['text'], 'db_form': db_form,
                        'file': r['rel_file'], 'line': r['line'],
                        'hint': r.get('hint', '')})
    return entries, vanished, duped


def write_strings_table(tl_dir: Path, entries: list, target_language: str = 'chinese', progress=None) -> Path:
    """全量重写 ZZ 文件（格式与 SDK 模板一致，_fill_strings/_parse_strings_block
    已验证可读）；entries 为空时删除文件（无条目不留空壳）。返回文件路径。"""
    tl_dir = Path(tl_dir)
    out = tl_dir / ZZ_NAME
    if not entries:
        out.unlink(missing_ok=True)
        return out
    tl_dir.mkdir(parents=True, exist_ok=True)
    from services.translation_targets import checked_identifier
    parts = [f'translate {checked_identifier(target_language)} strings:\n']
    for e in tracked(entries, progress, '正在写入内嵌翻译表'):
        parts.append(f'\n    # {e["file"]}:{e["line"]}\n'
                     f'    old "{escape_tl_old(e["text"])}"\n'
                     f'    new ""\n')
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=out.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        path.write_text('\n'.join(parts), encoding='utf-8')
        path.replace(out)
    finally:
        path.unlink(missing_ok=True)
    return out


def regen_embedded_table(db, game_root: Path, logger=None, progress=None) -> int:
    """按库里全部 marked 行重生成 ZZ 翻译表并入库新条目

    apply_selection 与项目更新共用：全量重写（消失文本自然淘汰，
    行保持 marked 不写文件；文本回归后下次自动恢复）。
    table 与 wrap 两条路径的译文条目统一在此合成——strings 表与
    _() 共用 old/new 存储，wrap 行（片段类必须 _() 的）经导出时
    包裹消费这些条目。返回新入库的 ui_texts 条数。
    """
    from tl_parser import parse_translation_files
    game_root = Path(game_root)
    source_root = resolve_source_root(game_root)
    from services.translation_targets import from_db
    target = from_db(db)
    tl_dir = game_root / 'game' / 'tl' / target.directory

    rows = db.get_all_marked_embedded()
    entries, vanished, duped = collect_table_entries(
        rows, source_root, existing_tl_olds(
            tl_dir, target_language=target.layer, progress=subprogress(progress, 0., .3)),
        subprogress(progress, .3, .5))
    if duped and logger:
        logger.info(
            f'内嵌翻译表: {duped} 条文本已有现有 old 条目（译文由其提供，'
            '不写重复条目）', panel='ui')
    if vanished > 0 and logger:
        logger.warning(
            f'内嵌翻译表: {vanished} 条已标记文本在新源码中未找到'
            '（本次不写入；文本回归后自动恢复）', panel='ui')
    out = tl_dir / ZZ_NAME
    previous = out.read_bytes() if out.exists() else None
    try:
        out = write_strings_table(tl_dir, entries, target.layer, subprogress(progress, .5, .6))
        if not entries:
            return 0

        # 解析回读（入库形态由解析器决定，与导出填充的 key 形态严格一致），
        # 仅回读活动层 'chinese'，避免同目录内非目标层（如 Chinese）混入
        tl_result = parse_translation_files(
            tl_dir, str(game_root), logger, target.layer, subprogress(progress, .6, .9)
        )
        hint_map = {e['db_form']: e['hint'] for e in entries}
        new_items = []
        for it in tracked(tl_result.get('ui_texts', []), subprogress(progress, .9, 1.),
                          '正在核对翻译表条目'):
            if it['original_text'] in hint_map:
                it['context_hint'] = hint_map[it['original_text']]
                new_items.append(it)
        missing = hint_map.keys() - {item['original_text'] for item in new_items}
        if missing:
            raise ValueError(f'内嵌翻译表有 {len(missing)} 条无法回读，请检查原文转义')
        return db.insert_ui_texts_new_only(new_items)
    except Exception:
        if previous is not None:
            out.write_bytes(previous)
        else:
            out.unlink(missing_ok=True)
        raise
