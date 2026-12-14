"""SDK 生成的翻译文件（game/tl/chinese/*.rpy）解析

从 project_panel 迁出的共享实现，供项目创建流程与
内嵌文本提取后的合并入库流程共同使用。
"""

import re
from pathlib import Path


def parse_translation_files(tl_dir, game_dir: str, logger=None) -> dict:
    """解析 SDK 生成的翻译文件，返回 {'dialogues': [...], 'ui_texts': [...]}"""
    tl_dir = Path(tl_dir)
    dialogues = []
    ui_texts = []
    game_path = Path(game_dir)

    for tl_file in tl_dir.rglob('*.rpy'):
        try:
            with open(tl_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            dialogue_lines = []
            strings_lines = []
            in_strings = False

            for line in lines:
                if 'translate chinese strings:' in line:
                    in_strings = True
                if in_strings:
                    strings_lines.append(line)
                else:
                    dialogue_lines.append(line)

            if dialogue_lines:
                _parse_dialogue_blocks(dialogue_lines, tl_file, game_path,
                                       dialogues, ui_texts)
            if strings_lines:
                _parse_strings_block(strings_lines, tl_file, game_path, ui_texts)
        except Exception as e:
            if logger:
                logger.error(f"解析翻译文件失败 {tl_file}: {e}")

    return {'dialogues': dialogues, 'ui_texts': ui_texts}


def _parse_comment_anchor(comment_text: str):
    """注释文本 → (character, text) 锚点；不可解析返回 None（占位用）"""
    char_match = re.match(
        r'^(?:"((?:[^"\\]|\\.)*)"|([\w.\[\]]+))'
        r'(?:\s+(?:[\w-]+|@\s*[\w-]+))*'
        r'\s+"((?:[^"\\]|\\.)*)"', comment_text)
    narration_match = re.match(r'^"((?:[^"\\]|\\.)*)"', comment_text)
    if char_match:
        speaker = char_match.group(2) or ''
        # character.e 是命名空间前缀（定义侧身份键取 e），其余点分属性/
        # 下标取根变量（mc.name/the_group[0] -> mc/the_group）
        if speaker.startswith('character.'):
            speaker = speaker[len('character.'):]
        character = char_match.group(1) or speaker.split('.')[0].split('[')[0]
        text = char_match.group(3).replace('\\"', '"')
    elif narration_match:
        character = ''
        text = narration_match.group(1).replace('\\"', '"')
    else:
        return None
    if not text or text == '""':
        return None
    return (character, text)


def _parse_stmt_trans(code_line: str) -> str:
    """语句行（重放行）→ 译文文本；解析不出返回空串"""
    code_char = re.match(
        r'^\s*(?:"((?:[^"\\]|\\.)*)"|([\w.\[\]]+))'
        r'(?:\s+(?:[\w-]+|@\s*[\w-]+))*'
        r'\s+"((?:[^"\\]|\\.)*)', code_line)
    code_narr = re.match(r'^\s*"((?:[^"\\]|\\.)*)"', code_line)
    if code_char:
        return code_char.group(3).replace('\\"', '"')
    if code_narr:
        return code_narr.group(1).replace('\\"', '"')
    return ''


def _parse_dialogue_blocks(lines, tl_file, game_path, dialogues, ui_texts):
    """解析对话格式的翻译块，提取 label 归属"""
    # tl 目录镜像源脚本结构：tl/<语言>/<源脚本相对路径>。从路径里的
    # 'tl' 段起剥两段还原源脚本相对路径（语言名不写死）。不能按固定
    # 三级父 relative_to：根级文件（tl/chinese/x.rpy）三级父是 game，
    # 而子目录文件（tl/chinese/scripts/x.rpy）三级父是 tl 目录本身，
    # 会漏剥语言段——file_path 就多一层 <语言>/ 指向不存在的文件。
    parts = tl_file.parts
    if 'tl' in parts:
        current_file = '/'.join(parts[parts.index('tl') + 2:])
    else:
        current_file = str(tl_file).replace('\\', '/')

    current_label = ""
    current_line_no = 0
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        i += 1
        if not line:
            continue

        # 提取 label：translate chinese label_hash:
        translate_match = re.match(r'^translate\s+\w+\s+(\w+)\s*:', line)
        if translate_match:
            raw_label = translate_match.group(1)
            # 去掉末尾的 hex hash 段（如 luna_gallery_intro_71d6afad → luna_gallery_intro）
            # Ren'Py 生成的 translate id 哈希固定为 8 位 hex；
            # 必须恰好 8 位，否则 scene_facade、act_decade 等全 a-f 结尾的合法 label 会被误截
            current_label = re.sub(r'_[0-9a-f]{8}$', '', raw_label)
            continue

        # 提取行号注释：# game/xxx.rpy:15（在 translate 行之前，作为后续 block 的行号）
        game_line_match = re.match(r'^\s*#\s+game/.+:(\d+)\s*$', line)
        if game_line_match:
            current_line_no = int(game_line_match.group(1))
            continue

        if re.match(r'^\s*#\s+game/', line):
            continue

        comment_match = re.match(r'^\s*#\s*(.*)', line)
        if comment_match:
            comment_text = comment_match.group(1).strip()
            if not comment_text:
                continue
            # 多语句 translate 块：注释序列在前、语句序列在后，第 N 条
            # 注释对应第 N 条语句（Ren'Py SDK 排布），位置配对入库。
            # 旧逻辑假设「注释的代码行是紧随下一行」——多语句块丢条目
            # （2 语句块丢第二条），3+ 语句块把首句英文错配成尾句译文
            # （is_translated=1 的错误内容直接进游戏）
            cmts = []   # [(character, text) | None]，None 为占位保持对齐
            j = i - 1   # 当前注释行
            while j < len(lines):
                l2 = lines[j].rstrip()
                m2 = re.match(r'^\s*#\s*(.*)', l2)
                if not m2:
                    break
                if re.match(r'^\s*#\s+game/', l2):
                    break   # 位置注释留给主循环更新行号
                cmts.append(_parse_comment_anchor(m2.group(1).strip()))
                j += 1
            stmts = []   # [trans_text | None]
            k = j
            while k < len(lines):
                st = lines[k].strip()
                if (not st or st.startswith('#')
                        or re.match(r'^translate\s', st)):
                    break
                stmts.append(_parse_stmt_trans(lines[k]) or None)
                k += 1
            for idx, anchor in enumerate(cmts):
                if anchor is None:
                    continue
                character, text = anchor
                trans_text = stmts[idx] if idx < len(stmts) and stmts[idx] else ''
                is_translated = bool(trans_text) and trans_text != text

                full_path = str(game_path / 'game' / current_file)
                entry = {
                    'file_path': full_path, 'line_number': current_line_no,
                    'label': current_label,
                    'character': character, 'original_text': text,
                    'translated_text': trans_text if is_translated else '',
                    'is_translated': is_translated,
                }
                # 只按文件名判断是否为界面文本文件，避免目录名（如 *_screens/）误判
                file_name = current_file.replace('\\', '/').rsplit('/', 1)[-1]
                if _is_ui_file(file_name):
                    ui_texts.append(entry)
                else:
                    dialogues.append(entry)
            i = k
            continue


def _is_ui_file(file_name: str) -> bool:
    """判断文件名是否属于界面脚本（screens/gui/options/common）

    不能用子串匹配：guild.rpy、guidance.rpy 等含 'gui' 的对话脚本会被误判。
    要求整词匹配（去扩展名后完整相等，或以下划线为词边界的前后缀，
    如 screens.rpy 与 my_screens.rpy 都算 UI，guidance.rpy 不算）。
    """
    stem = file_name.rsplit('.', 1)[0].lower()
    return any(re.fullmatch(rf'(?:.*_)?{word}(?:_.*)?', stem)
               for word in ('screens', 'gui', 'options', 'common'))


def _parse_strings_block(lines, tl_file, game_path, ui_texts):
    """解析 strings 格式的翻译块"""
    current_file = None
    current_line = None
    current_old = None

    for line in lines:
        line = line.rstrip()
        file_match = re.match(r'^\s+#\s+(.+):(\d+)', line)
        if file_match:
            current_file = file_match.group(1)
            current_line = int(file_match.group(2))
            continue
        old_match = re.match(r'^\s+old\s+"(.*)"', line)
        if old_match:
            current_old = old_match.group(1).replace('\\"', '"')
            continue
        new_match = re.match(r'^\s+new\s+"(.*)"', line)
        if new_match and current_old is not None:
            # new 行是译文。SDK 模板有两种占位形态：空串，或把原文原样
            # 回填进 new（translate 默认 null_filter 不带 --empty）——
            # 与原文相同即未翻译（与对话块同一规则）；官方中文保留的
            # 译文才会与原文不同
            new_text = new_match.group(1).replace('\\"', '"')
            # 导出副本的 old 会被值通道清扫补 !t，而未译 new 保持源码形态。
            # 比较前归一旗标，避免重导入把仅差 !t 的英文回填误判为已译。
            from markup_check import normalize_interpolation_flags
            old_cmp = normalize_interpolation_flags(current_old)
            new_cmp = normalize_interpolation_flags(new_text)
            is_translated = bool(new_text) and new_cmp != old_cmp
            full_path = str(game_path / 'game' / current_file) if current_file else ''
            entry = {
                'file_path': full_path, 'line_number': current_line or 0,
                'label': '',
                'character': '', 'original_text': current_old,
                'translated_text': new_text if is_translated else '',
                'is_translated': is_translated,
            }
            ui_texts.append(entry)
            current_old = None
