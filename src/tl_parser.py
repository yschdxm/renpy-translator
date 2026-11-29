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
            # 说话人可以是带点表达式（如 mc.name "..."，Lab Rats 2 主角
            # 台词全用这种形式，占其台词量两成）、字符串字面量
            # （"Janitor" "..."，动态角色名）或下标（the_group[0]），
            # 不能只认 \w+；说话人后可挂数个图像属性词（Ren'Py 6.12.1+
            # 的 say 属性：e happy / e @ vhappy / e -annoyed /
            # Mikko serious arms-sides——Dawn Chorus 三成台词是该形态，
            # 漏则整条跳过），属性段非捕获以保持组号、且不写 -? 前缀
            # （[\w-] 已含连字符，重叠会造成 2^n 回溯 ReDoS）；台词串到
            # 第一个未转义引号截止——行尾参数
            # （say 变体如 "..." (what_color="#8c8")）里的引号不能混进
            # 译文原文
            char_match = re.match(
                r'^(?:"((?:[^"\\]|\\.)*)"|([\w.\[\]]+))'
                r'(?:\s+(?:[\w-]+|@\s*[\w-]+))*'
                r'\s+"((?:[^"\\]|\\.)*)"', comment_text)
            narration_match = re.match(r'^"((?:[^"\\]|\\.)*)"', comment_text)
            if char_match:
                # 归一：mc.name / the_person.title（属性求值为说话名）与
                # the_group[0]（下标）的说话人本体都是根变量；引号说话人
                # 去掉引号。角色表与头像、中文名映射都按纯标识符匹配
                character = (char_match.group(1)
                             or char_match.group(2).split('.')[0].split('[')[0])
                text = char_match.group(3).replace('\\"', '"')
            elif narration_match:
                character = ''
                text = narration_match.group(1).replace('\\"', '"')
            else:
                continue
            if not text or text == '""':
                if i < len(lines):
                    i += 1
                continue
            # 下一行是代码行：SDK 生成的未翻译模板里它与注释原文一致，
            # 官方中文（保留官中）文件里它是译文——两种都解析，按与原文
            # 是否相同判定已译（说话人/引号形式与注释同一套正则）
            trans_text = ''
            if i < len(lines):
                code_line = lines[i]
                i += 1
                code_char = re.match(
                    r'^\s*(?:"((?:[^"\\]|\\.)*)"|([\w.\[\]]+))'
                    r'(?:\s+(?:[\w-]+|@\s*[\w-]+))*'
                    r'\s+"((?:[^"\\]|\\.)*)', code_line)
                code_narr = re.match(r'^\s*"((?:[^"\\]|\\.)*)"', code_line)
                if code_char:
                    trans_text = code_char.group(3).replace('\\"', '"')
                elif code_narr:
                    trans_text = code_narr.group(1).replace('\\"', '"')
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
            is_translated = bool(new_text) and new_text != current_old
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
