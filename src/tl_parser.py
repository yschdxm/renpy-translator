"""SDK 生成的翻译文件（game/tl/<lang>/*.rpy）块级解析与来源层审计。

支持：
1. 严格区分大小写的 Ren'Py 翻译块语言标识（如 `Chinese` 与 `chinese` 独立追踪，绝不静默合并）。
2. 允许同一文件内对话块、strings 块、python 块、style 块交错出现，互不串块。
3. 保留完整翻译单元身份（tl_file, tl_language, tl_identifier, tl_block_type, tl_seq）
   与可读场景 label（剥除精确 8 位 hex 哈希后缀）。
4. 提供只读层审计 `inspect_tl_layers`：枚举各语言层条数、已译数、独有单元、跨层重叠与重复 old 冲突。
"""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import re
from pathlib import Path

_IMPORT_MARKER = '# rt:imported-tl'

# 顶层 translate 块头：
# - translate <lang> strings:
# - translate <lang> python:
# - translate <lang> style <style_name>:
# - translate <lang> <identifier>:
_TRANSLATE_STRINGS_RE = re.compile(r'^translate\s+(\S+)\s+strings\s*:\s*(?:#.*)?$')
_TRANSLATE_PYTHON_RE = re.compile(r'^translate\s+(\S+)\s+python\s*:\s*(?:#.*)?$')
_TRANSLATE_STYLE_RE = re.compile(r'^translate\s+(\S+)\s+style\s+\S+\s*:\s*(?:#.*)?$')
_TRANSLATE_DIALOGUE_RE = re.compile(r'^translate\s+(\S+)\s+(\w+)\s*:\s*(?:#.*)?$')

_GAME_LOC_RE = re.compile(r'^\s*#\s+game/.+:(\d+)\s*$')
_ANY_LOC_RE = re.compile(r'^\s*#\s+(.+):(\d+)\s*$')
_OLD_RE = re.compile(r'^\s+old\s+"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$')
_NEW_RE = re.compile(r'^\s+new\s+"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$')


def _rel_tl_file(tl_file: Path, tl_dir: Path) -> str:
    try:
        return tl_file.relative_to(tl_dir).as_posix()
    except ValueError:
        parts = tl_file.parts
        if 'tl' in parts:
            return '/'.join(parts[parts.index('tl') + 2:])
        return tl_file.name


def _source_rel_from_tl(tl_file: Path) -> str:
    parts = tl_file.parts
    if 'tl' in parts:
        return '/'.join(parts[parts.index('tl') + 2:])
    return str(tl_file).replace('\\', '/')


def _dialogue_source(tl_rel: str, lines: list[str], block: dict) -> str:
    """隔离目录只属于译本物理键。合并脚本优先采用该块安全的游戏内来源。"""
    if not lines or lines[0].strip() != _IMPORT_MARKER:
        return tl_rel
    relative = re.sub(r'^rt_import_\d+/', '', tl_rel, count=1)
    if relative != tl_rel and block['location_idx'] < block['start_idx']:
        location = _ANY_LOC_RE.match(lines[block['location_idx']])
        if location:
            source = location[1].removeprefix('game/').replace('\\', '/')
            if (source.endswith('.rpy') and ':' not in source
                    and not set(source.split('/')).intersection(('', '.', '..'))):
                return source
    return relative


UNIT_KEY_VERSION = 'v2'


def _escape_key_part(val: str) -> str:
    return (val or '').replace('%', '%25').replace('|', '%7C')


def make_physical_unit_key(
    tl_language: str,
    tl_file: str,
    tl_block_type: str,
    tl_identifier: str,
    tl_block_occ: int,
    tl_seq: int,
) -> str:
    """生成版本化、无碰撞的物理翻译单元键。"""
    return '|'.join((
        UNIT_KEY_VERSION,
        _escape_key_part(tl_language),
        _escape_key_part(tl_file),
        _escape_key_part(tl_block_type),
        _escape_key_part(tl_identifier),
        str(int(tl_block_occ or 0)),
        str(int(tl_seq or 0)),
    ))


def make_legacy_unit_key(
    tl_language: str,
    tl_file: str,
    tl_identifier: str,
    tl_seq: int,
) -> str:
    """生成兼容旧版的 unit_key（仅用于升级对照）。"""
    return f'{tl_language}:{tl_file}:{tl_identifier}:{int(tl_seq or 0)}'


def _unit_fingerprint(
    tl_language: str,
    tl_identifier: str,
    tl_seq: int,
    speaker: str,
    original_text: str,
    *,
    tl_file: str = '',
    tl_block_type: str = 'dialogue',
    tl_block_occ: int = 0,
    unit_key: str = '',
) -> str:
    key = unit_key or make_physical_unit_key(
        tl_language, tl_file, tl_block_type, tl_identifier, tl_block_occ, tl_seq
    )
    payload = (
        f'{UNIT_KEY_VERSION}\x1f{key}\x1f{tl_language}\x1f{tl_file}\x1f'
        f'{tl_block_type}\x1f{tl_identifier}\x1f{int(tl_block_occ or 0)}\x1f'
        f'{int(tl_seq or 0)}\x1f{speaker}\x1f{original_text}'
    )
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()[:24]


_SAY = re.compile(
    r'^(?:(?:"((?:[^"\\]|\\.)*)"|([\w.\[\]]+))'
    r'(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+)?"((?:[^"\\]|\\.)*)"')


def _parse_comment_anchor(comment_text: str):
    """注释文本 → (character, text) 锚点；不可解析返回 None。"""
    match = _SAY.match(comment_text)
    if not match:
        return None
    character = match[1] or ''
    if speaker := match[2]:
        # character.e 是命名空间前缀（定义侧身份键取 e），其余点分属性/
        # 下标取根变量（mc.name/the_group[0] -> mc/the_group）
        if speaker.startswith('character.'):
            speaker = speaker[len('character.'):]
        character = speaker.split('.')[0].split('[')[0]
    text = match[3].replace('\\"', '"')
    if not text or text == '""':
        return None
    return (character, text)


def _parse_stmt_trans(code_line: str) -> str:
    """语句行（重放行）→ 译文文本；解析不出返回空串"""
    match = _SAY.match(code_line.lstrip())
    return match[3].replace('\\"', '"') if match else ''


def _is_ui_file(file_name: str) -> bool:
    """判断文件名是否属于界面脚本（screens/gui/options/common）

    不能用子串匹配：guild.rpy、guidance.rpy 等含 'gui' 的对话脚本会被误判。
    要求整词匹配（去扩展名后完整相等，或以下划线为词边界的前后缀，
    如 screens.rpy 与 my_screens.rpy 都算 UI，guidance.rpy 不算）。
    """
    stem = file_name.rsplit('.', 1)[0].lower()
    return any(re.fullmatch(rf'(?:.*_)?{word}(?:_.*)?', stem)
               for word in ('screens', 'gui', 'options', 'common'))


def _location_before(lines, start, lower, *, top_level):
    """定位与声明之间允许空行及备注，绝不跨过上一条语句。"""
    for i in range(start - 1, lower - 1, -1):
        raw = lines[i]
        if not raw.strip():
            continue
        if not raw.lstrip().startswith('#'):
            break
        if top_level and not raw[0].isspace() and _GAME_LOC_RE.match(raw):
            return i
        if not top_level and raw[0].isspace() and _ANY_LOC_RE.match(raw):
            return i
    return start


def _split_top_level_blocks(lines: list[str]) -> list[dict]:
    """按顶层 translate 块切分文件，允许对话/strings/python/style 任意交错。

    紧贴在块头之前的 `# game/xxx.rpy:15` 位置注释归属该块。
    """
    blocks: list[dict] = []
    n = len(lines)
    i = 0

    while i < n:
        raw_line = lines[i].rstrip('\r\n')
        stripped = raw_line.strip()

        # 顶层位置注释（位于 translate 块头之前）
        if raw_line and not raw_line[0].isspace():
            block_type = ''
            tl_lang = ''
            tl_id = ''
            m_str = _TRANSLATE_STRINGS_RE.match(raw_line)
            m_py = _TRANSLATE_PYTHON_RE.match(raw_line)
            m_sty = _TRANSLATE_STYLE_RE.match(raw_line)
            m_dlg = _TRANSLATE_DIALOGUE_RE.match(raw_line)

            if m_str:
                block_type, tl_lang, tl_id = 'strings', m_str.group(1), 'strings'
            elif m_py:
                block_type, tl_lang, tl_id = 'python', m_py.group(1), 'python'
            elif m_sty:
                block_type, tl_lang, tl_id = 'style', m_sty.group(1), 'style'
            elif m_dlg:
                block_type, tl_lang, tl_id = 'dialogue', m_dlg.group(1), m_dlg.group(2)

            if block_type:
                start_idx = i
                location_idx = _location_before(lines, i, 0, top_level=True)
                header_line_no = int(_GAME_LOC_RE.match(lines[location_idx])[1]) if location_idx < i else 0
                j = i + 1
                while j < n:
                    nxt = lines[j].rstrip('\r\n')
                    if nxt and not nxt[0].isspace():
                        # 遇到新的顶层 translate 块头结束；
                        # 顶层 `# game/...:123` 若紧邻下一 translate 块头也结束当前块
                        if (nxt.startswith('translate ')
                                or _TRANSLATE_STRINGS_RE.match(nxt)
                                or _TRANSLATE_PYTHON_RE.match(nxt)
                                or _TRANSLATE_STYLE_RE.match(nxt)
                                or _TRANSLATE_DIALOGUE_RE.match(nxt)):
                            break
                        if not nxt.startswith('#'):
                            # 其他顶层非注释语句结束当前 translate 块
                            break
                        # 顶层位置注释：查看跳过空行/注释后是否是新的 translate 块头
                        if _GAME_LOC_RE.match(nxt):
                            look = j + 1
                            while look < n and (not lines[look].strip() or lines[look].lstrip().startswith('#')):
                                look += 1
                            if look < n and re.match(r'^translate\s', lines[look]):
                                break
                    j += 1
                blocks.append({
                    'block_type': block_type,
                    'tl_language': tl_lang,
                    'tl_identifier': tl_id,
                    'header_line_no': header_line_no,
                    'location_idx': location_idx,
                    'start_idx': start_idx,
                    'lines': lines[start_idx + 1:j],
                })
                i = j
                continue

        if not stripped:
            i += 1
            continue
        i += 1

    return blocks


def _dialogue_pairs(body_lines: list[str], header_line_no: int = 0):
    """仅配对可识别的原文和对白，译者备注及 SDK 非对白语句不占用对白位置。"""
    line_no = header_line_no
    i = 0
    while i < len(body_lines):
        line = body_lines[i].strip()
        i += 1
        if loc := _GAME_LOC_RE.match(line):
            line_no = int(loc[1])
            continue
        if not line or re.match(r'^#\s+game/', line) or line == '#':
            continue
        if not line.startswith('#'):
            if text := _parse_stmt_trans(line):
                yield line_no, None, text
            continue

        anchors = []
        i -= 1
        while i < len(body_lines):
            line = body_lines[i].strip()
            if not line.startswith('#') or re.match(r'^#\s+game/', line):
                break
            if anchor := _parse_comment_anchor(line[1:].strip()):
                anchors.append(anchor)
            i += 1
        statements = []
        while i < len(body_lines):
            statement = body_lines[i].strip()
            if not statement or statement.startswith('#') or re.match(r'^translate\s', statement):
                break
            if _SAY.match(statement):
                statements.append(_parse_stmt_trans(statement))
            i += 1
        # 缺一行时无法判断缺的是哪一句。保留原文和未定位的候选，不按顺序猜测。
        paired = len(anchors) == len(statements)
        for pos, anchor in enumerate(anchors):
            yield line_no, anchor, statements[pos] if paired else ''
        for text in (() if paired else statements):
            if text:
                yield line_no, None, text


def _parse_dialogue_block_body(
    body_lines: list[str],
    *,
    source_rel: str,
    tl_rel: str,
    game_path: Path,
    tl_language: str,
    tl_identifier: str,
    header_line_no: int,
    dialogues: list,
    ui_texts: list,
    units: list,
    tl_block_occ: int = 0,
):
    current_file = source_rel
    current_label = re.sub(r'_[0-9a-f]{8}$', '', tl_identifier)
    file_name = current_file.replace('\\', '/').rsplit('/', 1)[-1]
    is_ui = _is_ui_file(file_name)
    seq_counter = 0

    for current_line_no, anchor, trans_text in _dialogue_pairs(body_lines, header_line_no):
        if not anchor:
            continue
        character, text = anchor
        is_translated = bool(trans_text) and trans_text != text
        full_path = str(game_path / 'game' / current_file)
        seq = seq_counter
        seq_counter += 1
        unit_key = make_physical_unit_key(
            tl_language, tl_rel, 'dialogue', tl_identifier, tl_block_occ, seq
        )
        legacy_key = make_legacy_unit_key(tl_language, tl_rel, tl_identifier, seq)
        entry = {
            'file_path': full_path,
            'line_number': current_line_no,
            'label': current_label,
            'character': character,
            'original_text': text,
            'translated_text': trans_text if is_translated else '',
            'is_translated': is_translated,
            'tl_language': tl_language,
            'tl_identifier': tl_identifier,
            'tl_block_type': 'dialogue',
            'tl_block_occ': int(tl_block_occ),
            'tl_file': tl_rel,
            'tl_seq': seq,
            'tl_unit_key': unit_key,
        }
        if is_ui:
            ui_texts.append(entry)
            row_kind = 'ui'
        else:
            dialogues.append(entry)
            row_kind = 'dialogue'
        units.append({
            'unit_key': unit_key,
            'legacy_unit_key': legacy_key,
            'tl_file': tl_rel,
            'tl_language': tl_language,
            'tl_identifier': tl_identifier,
            'tl_block_type': 'dialogue',
            'tl_block_occ': int(tl_block_occ),
            'tl_seq': seq,
            'source_file': full_path,
            'source_line': current_line_no,
            'label': current_label,
            'speaker': character,
            'original_text': text,
            'translated_text': trans_text if is_translated else '',
            'is_translated': is_translated,
            'row_kind': row_kind,
            'source_fingerprint': _unit_fingerprint(
                tl_language,
                tl_identifier,
                seq,
                character,
                text,
                tl_file=tl_rel,
                tl_block_type='dialogue',
                tl_block_occ=tl_block_occ,
                unit_key=unit_key,
            ),
        })


def _parse_strings_block_body(
    body_lines: list[str],
    *,
    tl_rel: str,
    game_path: Path,
    tl_language: str,
    ui_texts: list,
    units: list,
    seq_state: dict,
    tl_block_occ: int = 0,
):
    from markup_check import normalize_interpolation_flags

    current_file = None
    current_line = None
    current_old = None

    for line in body_lines:
        line = line.rstrip()
        file_match = re.match(r'^\s+#\s+(.+):(\d+)\s*$', line)
        if file_match:
            current_file = file_match.group(1)
            current_line = int(file_match.group(2))
            continue
        old_match = _OLD_RE.match(line)
        if old_match:
            current_old = old_match.group(1).replace('\\"', '"')
            continue
        new_match = _NEW_RE.match(line)
        if new_match and current_old is not None:
            new_text = new_match.group(1).replace('\\"', '"')
            old_cmp = normalize_interpolation_flags(current_old)
            new_cmp = normalize_interpolation_flags(new_text)
            is_translated = bool(new_text) and new_cmp != old_cmp
            # SDK 的位置注释已带 game/ 前缀，避免建项时多拼一层 game。
            full_path = str(game_path / 'game' / current_file.removeprefix('game/')) if current_file else ''
            seq_key = (tl_language, tl_rel)
            seq = seq_state[seq_key]
            seq_state[seq_key] += 1
            unit_key = make_physical_unit_key(
                tl_language, tl_rel, 'strings', 'strings', tl_block_occ, seq
            )
            legacy_key = make_legacy_unit_key(tl_language, tl_rel, 'strings', seq)
            entry = {
                'file_path': full_path,
                'line_number': current_line or 0,
                'label': '',
                'character': '',
                'original_text': current_old,
                'translated_text': new_text if is_translated else '',
                'is_translated': is_translated,
                'tl_language': tl_language,
                'tl_identifier': 'strings',
                'tl_block_type': 'strings',
                'tl_block_occ': int(tl_block_occ),
                'tl_file': tl_rel,
                'tl_seq': seq,
                'tl_unit_key': unit_key,
            }
            ui_texts.append(entry)
            units.append({
                'unit_key': unit_key,
                'legacy_unit_key': legacy_key,
                'tl_file': tl_rel,
                'tl_language': tl_language,
                'tl_identifier': 'strings',
                'tl_block_type': 'strings',
                'tl_block_occ': int(tl_block_occ),
                'tl_seq': seq,
                'source_file': full_path,
                'source_line': current_line or 0,
                'label': '',
                'speaker': '',
                'original_text': current_old,
                'translated_text': new_text if is_translated else '',
                'is_translated': is_translated,
                'row_kind': 'ui',
                'source_fingerprint': _unit_fingerprint(
                    tl_language,
                    'strings',
                    seq,
                    '',
                    current_old,
                    tl_file=tl_rel,
                    tl_block_type='strings',
                    tl_block_occ=tl_block_occ,
                    unit_key=unit_key,
                ),
            })
            current_old = None


def parse_translation_files(
    tl_dir,
    game_dir: str,
    logger=None,
    target_language: str | None = None, progress=None,
) -> dict:
    """解析 SDK 生成的翻译文件，返回 {'dialogues': [...], 'ui_texts': [...], 'tl_units': [...], 'layers': {...}}。

    - target_language 为 None 时，dialogues 与 ui_texts 包含目录内全部块（保持兼容），
      同时每条均携带精确大小写的 tl_language / tl_identifier / tl_seq / tl_file。
    - target_language 指定（如 'chinese'）时，仅将精确匹配该语言标识的块放入 dialogues/ui_texts，
      非目标层单元完整保留在 tl_units（is_active_layer=False）中供只读预览与按需迁移。
    """
    tl_dir = Path(tl_dir)
    dialogues: list[dict] = []
    ui_texts: list[dict] = []
    all_units: list[dict] = []
    layer_counts: dict[str, dict] = {}
    collisions: list[dict] = []
    seen_unit_keys: dict[str, dict] = {}
    game_path = Path(game_dir)
    seq_state: dict[tuple[str, str], int] = defaultdict(int)

    from services.transfer_progress import tracked
    files = sorted(tl_dir.rglob('*.rpy'), key=lambda p: p.as_posix())
    for tl_file in tracked(files, progress, '正在解析翻译文件'):
        try:
            with open(tl_file, 'r', encoding='utf-8-sig') as f:
                lines = f.readlines()

            tl_rel = _rel_tl_file(tl_file, tl_dir)
            blocks = _split_top_level_blocks(lines)
            block_occ_counter: Counter[tuple[str, str, str]] = Counter()

            for blk in blocks:
                btype = blk['block_type']
                lang = blk['tl_language']
                if btype in ('python', 'style'):
                    # python / style 块不是对话或 strings，显式跳过防止误提取
                    continue

                occ_key = (lang, btype, blk['tl_identifier'])
                block_occ = block_occ_counter[occ_key]
                block_occ_counter[occ_key] += 1

                file_dlg: list[dict] = []
                file_ui: list[dict] = []
                file_units: list[dict] = []

                if btype == 'dialogue':
                    _parse_dialogue_block_body(
                        blk['lines'],
                        source_rel=_dialogue_source(tl_rel, lines, blk),
                        tl_rel=tl_rel,
                        game_path=game_path,
                        tl_language=lang,
                        tl_identifier=blk['tl_identifier'],
                        header_line_no=blk['header_line_no'],
                        dialogues=file_dlg,
                        ui_texts=file_ui,
                        units=file_units,
                        tl_block_occ=block_occ,
                    )
                elif btype == 'strings':
                    _parse_strings_block_body(
                        blk['lines'],
                        tl_rel=tl_rel,
                        game_path=game_path,
                        tl_language=lang,
                        ui_texts=file_ui,
                        units=file_units,
                        seq_state=seq_state,
                        tl_block_occ=block_occ,
                    )

                # 统计各层原始条数与已译数
                st = layer_counts.setdefault(lang, {
                    'dialogue_count': 0,
                    'dialogue_translated': 0,
                    'ui_count': 0,
                    'ui_translated': 0,
                })
                st['dialogue_count'] += len(file_dlg)
                st['dialogue_translated'] += sum(1 for r in file_dlg if r['is_translated'])
                st['ui_count'] += len(file_ui)
                st['ui_translated'] += sum(1 for r in file_ui if r['is_translated'])

                is_active = (target_language is None) or (lang == target_language)
                for u in file_units:
                    u['is_active_layer'] = is_active
                    uk = u['unit_key']
                    if uk in seen_unit_keys:
                        collisions.append({
                            'unit_key': uk,
                            'tl_language': lang,
                            'tl_file': tl_rel,
                            'tl_identifier': u['tl_identifier'],
                            'tl_block_occ': u['tl_block_occ'],
                            'tl_seq': u['tl_seq'],
                        })
                    else:
                        seen_unit_keys[uk] = u
                all_units.extend(file_units)

                if is_active:
                    dialogues.extend(file_dlg)
                    ui_texts.extend(file_ui)
        except Exception as e:
            if logger:
                logger.error(f"解析翻译文件失败 {tl_file}: {e}")

    return {
        'dialogues': dialogues,
        'ui_texts': ui_texts,
        'tl_units': all_units,
        'layers': layer_counts,
        'active_language': target_language or '',
        'collisions': collisions,
    }


def inspect_tl_layers(tl_dir, game_dir: str | Path | None = None) -> dict:
    """只读审计模板目录内的全部翻译语言层（区分大小写），统计层间重叠、独有项与重复 old 冲突。"""
    tl_path = Path(tl_dir)
    if not tl_path.is_dir():
        return {
            'exists': False,
            'layers': {},
            'has_multiple_layers': False,
            'shared_dialogue_units': 0,
            'shared_untranslated_pairs': 0,
            'unique_dialogue_by_layer': {},
            'duplicate_olds': {},
        }
    gdir = Path(game_dir) if game_dir is not None else tl_path.parents[2] if len(tl_path.parents) >= 3 else tl_path
    parsed = parse_translation_files(tl_path, str(gdir))
    units = parsed['tl_units']

    # 按 (tl_language) 收集对话物理单元键 (tl_file, tl_identifier, tl_block_occ, tl_seq) 与 strings old 频次
    dlg_by_lang: dict[str, dict[tuple[str, str, int, int], list[dict]]] = defaultdict(lambda: defaultdict(list))
    old_counts_by_lang: dict[str, Counter] = defaultdict(Counter)
    files_by_lang: dict[str, set[str]] = defaultdict(set)
    duplicate_blocks: dict[str, list[dict]] = defaultdict(list)

    for u in units:
        lang = u['tl_language']
        files_by_lang[lang].add(u['tl_file'])
        occ = int(u.get('tl_block_occ', 0) or 0)
        if u['tl_block_type'] == 'dialogue' and u['row_kind'] == 'dialogue':
            key = (u['tl_file'], u['tl_identifier'], occ, u['tl_seq'])
            dlg_by_lang[lang][key].append(u)
            if occ > 0 and u['tl_seq'] == 0:
                duplicate_blocks[lang].append({
                    'tl_file': u['tl_file'],
                    'tl_identifier': u['tl_identifier'],
                    'tl_block_occ': occ,
                })
        elif u['tl_block_type'] == 'strings':
            old_counts_by_lang[lang][u['original_text']] += 1

    layers_summary: dict[str, dict] = {}
    for lang, st in sorted(parsed['layers'].items()):
        layers_summary[lang] = {
            **st,
            'total': st['dialogue_count'] + st['ui_count'],
            'translated': st['dialogue_translated'] + st['ui_translated'],
            'files': len(files_by_lang[lang]),
        }

    lang_names = sorted(dlg_by_lang.keys())
    shared_units = 0
    shared_untranslated = 0
    unique_by_layer: dict[str, int] = {}
    if len(lang_names) >= 2:
        # 统计跨层共享与每层独有
        all_keys_counts = Counter(k for m in dlg_by_lang.values() for k in m.keys())
        for lang in lang_names:
            unique_by_layer[lang] = sum(1 for k in dlg_by_lang[lang] if all_keys_counts[k] == 1)
        # 若恰好两层（如 Chinese / chinese）或取前两主层计算完全一致的未译配对
        top_two = sorted(lang_names, key=lambda l: -len(dlg_by_lang[l]))[:2]
        left, right = dlg_by_lang[top_two[0]], dlg_by_lang[top_two[1]]
        common = left.keys() & right.keys()
        shared_units = len(common)
        for k in common:
            if len(left[k]) != 1 or len(right[k]) != 1:
                continue
            a, b = left[k][0], right[k][0]
            if (a['speaker'] == b['speaker']
                    and a['original_text'] == b['original_text']
                    and not a['is_translated']
                    and not b['is_translated']):
                shared_untranslated += 1
    elif len(lang_names) == 1:
        unique_by_layer[lang_names[0]] = len(dlg_by_lang[lang_names[0]])

    dup_olds = {
        lang: [(text, cnt) for text, cnt in ctr.most_common() if cnt > 1]
        for lang, ctr in old_counts_by_lang.items()
        if any(cnt > 1 for cnt in ctr.values())
    }

    return {
        'exists': True,
        'layers': layers_summary,
        'has_multiple_layers': len(layers_summary) > 1,
        'shared_dialogue_units': shared_units,
        'shared_untranslated_pairs': shared_untranslated,
        'unique_dialogue_by_layer': unique_by_layer,
        'duplicate_olds': dup_olds,
        'duplicate_blocks': dict(duplicate_blocks),
        'collisions': list(parsed.get('collisions') or []),
    }


# ---- 兼容旧内部入口（供基线脚本与既有测试直接调用） ----

def _parse_dialogue_blocks(lines, tl_file, game_path, dialogues, ui_texts):
    """兼容旧单块解析入口：按块解析传入的对话行列表。"""
    tl_file = Path(tl_file)
    game_path = Path(game_path)
    blocks = _split_top_level_blocks(lines)
    units: list[dict] = []
    if blocks:
        occ_counter: Counter[tuple[str, str]] = Counter()
        for blk in blocks:
            if blk['block_type'] != 'dialogue':
                continue
            occ = occ_counter[(blk['tl_language'], blk['tl_identifier'])]
            occ_counter[(blk['tl_language'], blk['tl_identifier'])] += 1
            _parse_dialogue_block_body(
                blk['lines'],
                source_rel=_source_rel_from_tl(tl_file),
                tl_rel=_source_rel_from_tl(tl_file),
                game_path=game_path,
                tl_language=blk['tl_language'],
                tl_identifier=blk['tl_identifier'],
                header_line_no=blk['header_line_no'],
                dialogues=dialogues,
                ui_texts=ui_texts,
                units=units,
                tl_block_occ=occ,
            )
    else:
        _parse_dialogue_block_body(
            lines,
            source_rel=_source_rel_from_tl(tl_file),
            tl_rel=_source_rel_from_tl(tl_file),
            game_path=game_path,
            tl_language='',
            tl_identifier='',
            header_line_no=0,
            dialogues=dialogues,
            ui_texts=ui_texts,
            units=units,
        )


def _parse_strings_block(lines, tl_file, game_path, ui_texts):
    """兼容旧 strings 解析入口。"""
    tl_file = Path(tl_file)
    game_path = Path(game_path)
    seq_state: dict[tuple[str, str], int] = defaultdict(int)
    units: list[dict] = []
    blocks = _split_top_level_blocks(lines)
    if blocks:
        occ_counter: Counter[str] = Counter()
        for blk in blocks:
            if blk['block_type'] != 'strings':
                continue
            occ = occ_counter[blk['tl_language']]
            occ_counter[blk['tl_language']] += 1
            _parse_strings_block_body(
                blk['lines'],
                tl_rel=_source_rel_from_tl(tl_file),
                game_path=game_path,
                tl_language=blk['tl_language'],
                ui_texts=ui_texts,
                units=units,
                seq_state=seq_state,
                tl_block_occ=occ,
            )
    else:
        _parse_strings_block_body(
            lines,
            tl_rel=_source_rel_from_tl(tl_file),
            game_path=game_path,
            tl_language='',
            ui_texts=ui_texts,
            units=units,
            seq_state=seq_state,
        )


def _dialogue_template(lines):
    """完整原文、说话人、语句结构必须一致。仅重放对白的引号内容可以替换。"""
    shape, slots = [], []
    for idx, line in enumerate(lines):
        raw = line.strip()
        if not raw or _GAME_LOC_RE.match(raw):
            continue
        if raw.startswith('#'):
            comment = raw[1:].strip()
            if _parse_comment_anchor(comment):
                shape.append(('original', comment))
        elif match := _SAY.match(raw):
            shape.append(('say', raw[:match.start(3)], raw[match.end(3):]))
            slots.append((idx, match[3]))
        else:
            shape.append(('code', raw))
    pairs = list(_dialogue_pairs(lines))
    if not slots or len(pairs) != len(slots) or any(not anchor for _, anchor, _ in pairs):
        return None
    return shape, slots, any(text and text != anchor[1] for _, anchor, text in pairs)


def translation_alias_edits(folder: Path, target: str, alias: str, *, mixed: bool, conflicts=None):
    """为同语异名的脚本生成改动。相同对话 ID 或 old 只能有一个活动译文。

    优先使用项目标识下已有的译文，仅用别名补空。冲突的另一份留在非活动层，
    不删除、不改正文。按 Ren'Py 的全局键跨文件判断，不能只比较文件内的块。
    """
    # 同时存在两个标识时先按声明建索引。发行版可能已移除原文注释，
    # 此时对话不产生数据库条目，但同一个标识仍不能声明两次。
    sources = defaultdict(dict)
    if mixed:
        for path in folder.rglob('*.rpy'):
            lines = path.read_text(encoding='utf-8-sig').splitlines()
            for block in _split_top_level_blocks(lines):
                lang = block['tl_language']
                if lang not in (target, alias):
                    continue
                if block['block_type'] == 'dialogue':
                    key = ('dialogue', block['tl_identifier'])
                    # 同层重复声明或缺少原文时，没有足够依据自动合并。
                    sources[key][lang] = None if lang in sources[key] else _dialogue_template(block['lines'])
                elif block['block_type'] == 'strings':
                    old = None
                    for line in block['lines']:
                        if match := _OLD_RE.match(line):
                            old = match[1]
                        elif old is not None and (match := _NEW_RE.match(line)):
                            sources['strings', old][lang] = bool(match[1]) and match[1] != old
                            old = None

    def destination(key, lang):
        pair = sources.get(key)
        if not pair or len(pair) < 2:
            return target
        if key[0] == 'strings' and pair[alias] and not pair[target]:
            return target if lang == alias else alias
        return lang

    for path in folder.rglob('*.rpy'):
        data = path.read_bytes()
        lines = data.decode('utf-8-sig').splitlines(keepends=True)
        for block in _split_top_level_blocks(lines):
            lang = block['tl_language']
            if lang not in (target, alias):
                continue
            start = block['start_idx']
            header = lines[start]
            # 短语言名（如 tr、te）也可能出现在 translate 关键字中。
            token = header.index(lang, len('translate'))
            def renamed(name):
                return header[:token] + name + header[token + len(lang):]

            active = target
            if block['block_type'] == 'dialogue':
                key = ('dialogue', block['tl_identifier'])
                active = destination(key, lang)
                pair = sources.get(key)
                if lang == target and pair and alias in pair:
                    original, incoming = pair[target], pair[alias]
                    if not original or not incoming or original[0] != incoming[0]:
                        if conflicts is not None:
                            conflicts.add(key)
                    elif not original[2] and incoming[2]:
                        # 目标层物理键、位置、原文及非对白语句原样保留，别名层仍可复核。
                        for (offset, _), (_, text) in zip(original[1], incoming[1], strict=True):
                            if not text:
                                continue
                            idx = start + 1 + offset
                            line = lines[idx]
                            indent = len(line) - len(line.lstrip())
                            lo, hi = _SAY.match(line.lstrip()).span(3)
                            lines[idx] = line[:indent + lo] + text + line[indent + hi:]
            elif mixed and block['block_type'] == 'strings':
                # 同一 strings 块内可能只有部分条目冲突，仅在标识变化处另起一块。
                current = None
                for idx, line in enumerate(block['lines'], start + 1):
                    match = _OLD_RE.match(line)
                    if not match:
                        continue
                    choice = destination(('strings', match[1]), lang)
                    if current is None:
                        active = choice
                    elif choice != current:
                        first = _location_before(lines, idx, start + 1, top_level=False)
                        lines[first] = renamed(choice) + lines[first]
                    current = choice
            lines[start] = renamed(active)
        encoding = 'utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8'
        updated = ''.join(lines).encode(encoding)
        if data != updated:
            yield path, updated
