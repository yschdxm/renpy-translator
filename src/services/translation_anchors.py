"""为删掉原文注释的发行版译本恢复 Ren'Py 对话锚点，仅操作游戏工作副本。"""
from codecs import BOM_UTF8
from collections import Counter
from io import StringIO
from pathlib import Path
import shutil
import tempfile

from services.game_export import dialogue_statement_text
from services.translation_targets import Target, checked_identifier
from tl_parser import _GAME_LOC_RE, _is_ui_file, _parse_comment_anchor, _split_top_level_blocks


def _check_cancelled(event):
    if event is not None and event.is_set():
        raise RuntimeError('已取消恢复对话原文')


def _read(path, layer):
    if path.resolve() != path:
        raise ValueError('翻译文件包含链接，请使用完整的游戏工作副本')
    data = path.read_bytes()
    encoding = 'utf-8-sig' if data.startswith(BOM_UTF8) else 'utf-8'
    lines = StringIO(data.decode(encoding), newline='').readlines()
    blocks = [b for b in _split_top_level_blocks(lines)
              if b['block_type'] == 'dialogue' and b['tl_language'] == layer]
    return encoding, lines, blocks


def _originals(lines, block):
    """保留 SDK 给出的原始转义和说话人写法，不从译文推算原文。"""
    location = ''
    if block['location_idx'] < block['start_idx']:
        location = lines[block['location_idx']].strip()
    for line in block['lines']:
        text = line.strip()
        if _GAME_LOC_RE.match(text):
            location = text
        elif text.startswith('#') and _parse_comment_anchor(text[1:].strip()):
            yield location, text


def _statements(block):
    return [i for i, line in enumerate(block['lines'])
            if dialogue_statement_text(line) is not None]


def _templates(sdk, work_dir, wanted, cancel_event):
    # mkdtemp 原子占用全新目录，生成名只含小写字母、数字和下划线。
    folder = Path(tempfile.mkdtemp(prefix='rt_anchors_', dir=work_dir.resolve() / 'game/tl'))
    try:
        result = sdk.generate_translations(str(work_dir), folder.name, cancel_event=cancel_event)
        _check_cancelled(cancel_event)
        if result.get('cancelled'):
            raise RuntimeError('已取消恢复对话原文')
        if not result['success']:
            raise RuntimeError('SDK 生成对话原文模板失败，请检查游戏与 SDK 版本是否匹配后重试')
        originals = {}
        for path in folder.rglob('*.rpy'):
            _check_cancelled(cancel_event)
            _, lines, blocks = _read(path, folder.name)
            for block in blocks:
                key = block['tl_identifier']
                if key in wanted:
                    # 标识在脚本间全局有效。重复声明时没有可靠依据选择其中一份。
                    originals[key] = [] if key in originals else list(_originals(lines, block))
        return originals
    finally:
        if folder.exists():
            shutil.rmtree(folder)


def _insert(lines, block, anchors):
    # 仅在同一唯一标识内按 SDK 的多语句配对规则处理，不跨块按出现次序猜测。
    body = block['lines']
    indices = _statements(block)
    if len(indices) != len(anchors):
        return 0
    if len(indices) > 1:
        for i, (_, comment) in zip(indices, anchors):
            source = _parse_comment_anchor(comment[1:].strip())
            replay = _parse_comment_anchor(body[i].strip())
            if not replay or replay[0] != source[0]:
                return 0
    start = block['start_idx']
    header = lines[start]
    newline = header[len(header.rstrip('\r\n')):]
    previous_location = ''
    offset = 0
    for i, (location, comment) in zip(indices, anchors):
        line = body[i]
        indent = line[:len(line) - len(line.lstrip())]
        previous = body[i - 1] if i else ''
        note = previous.lstrip().startswith('#') and not _GAME_LOC_RE.match(previous)
        located = (not offset and block['header_line_no']) or any(
            _GAME_LOC_RE.match(s) for s in body[offset:i])
        prefix = ''
        if not located and location and location != previous_location:
            if not offset and not note:
                lines[start] = location + newline + header
            else:
                prefix = indent + location + newline
        # 解析器把相邻注释与其后语句一一配对，不能让译者备注占掉第一句。
        if note and not prefix:
            prefix = newline
        lines[start + 1 + i] = prefix + indent + comment + newline + line
        previous_location = location
        offset = i + 1
    return len(indices)


def restore_dialogue_anchors(sdk, game_work_dir: Path, target: Target, cancel_event=None) -> int:
    """在 SDK 正常生成目标层后调用，返回补入的原文条数。已有锚点的块整块保留。"""
    folder = game_work_dir.resolve() / 'game/tl' / checked_identifier(target.directory)
    _check_cancelled(cancel_event)
    if folder.resolve() != folder:
        raise ValueError('翻译目录包含链接，请使用完整的游戏工作副本')
    counts = Counter()
    missing = set()
    pending = []
    has_dialogue = False
    for path in folder.rglob('*.rpy'):
        _check_cancelled(cancel_event)
        _, lines, blocks = _read(path, target.layer)
        needs_repair = False
        for block in blocks:
            key = block['tl_identifier']
            counts[key] += 1
            if any(_originals(lines, block)):
                if not _is_ui_file(path.name):
                    has_dialogue = True
            elif _statements(block):
                missing.add(key)
                needs_repair = True
        if needs_repair:
            pending.append(path)
    if not missing:
        return 0

    wanted = {key for key in missing if counts[key] == 1}
    _check_cancelled(cancel_event)
    originals = _templates(sdk, game_work_dir, wanted, cancel_event) if wanted else {}
    restored = 0
    for path in pending:
        _check_cancelled(cancel_event)
        encoding, lines, blocks = _read(path, target.layer)
        added = 0
        for block in blocks:
            anchors = originals.get(block['tl_identifier'])
            if anchors and not any(_originals(lines, block)):
                added += _insert(lines, block, anchors)
        if added:
            _check_cancelled(cancel_event)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete_on_close=False) as tmp:
                tmp.write(''.join(lines).encode(encoding))
                tmp.close()
                Path(tmp.name).replace(path)
            restored += added
            if not _is_ui_file(path.name):
                has_dialogue = True

    if not has_dialogue and any(not _is_ui_file(path.name) for path in pending):
        raise RuntimeError('已有译本缺少对话原文注释，无法与游戏脚本匹配。'
                           '请使用同版本的完整游戏和译本，或在新建项目时选择重新翻译。')
    return restored
