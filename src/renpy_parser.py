"""Ren'Py脚本解析器 - 负责解析和提取游戏文本"""

import re
import os
import sys
import struct
import unicodedata
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class ParseCancelled(Exception):
    """解析被取消（调用方传入的 cancel 事件被置位）"""


@dataclass
class DialogueLine:
    """对话行数据结构"""
    file_path: str
    line_number: int
    character: str  # 角色名（空字符串表示旁白）
    original_text: str
    translated_text: str = ""
    is_translated: bool = False
    label: str = ""  # 所属 label 名


@dataclass
class CharacterInfo:
    """角色信息"""
    variable: str  # 身份键（变量名），如 "e"；character.e 也取 "e"
    name: str      # 角色名，如 "Eileen"；运行时才定或没有名字时为空
    chinese_name: str = ""  # 中文名
    lhs: str = ""           # 导出目标（原始左值：e / store.e / character.e）
    wrapped: bool = False   # 名字被 _() 等翻译函数包裹（走 translate strings）
    dynamic: bool = False   # dynamic=True，或由 kind 继承
    aliases: list = field(default_factory=list)  # 动态名变量的其他取值
    name_expr: str = ""     # 非字面量名字参数（仅记录）
    kind_ref: str = ""      # kind= 指向的角色变量
    name_source_var: str = ""
    name_candidates: list = field(default_factory=list)
    has_hidden_state: bool = False
    has_player_input: bool = False
    player_input_state: str = "unknown"
    parse_completeness: str = "complete"
    scope_conflict: bool = False
    conflict_reason: str = ""
    def_file: str = ""
    def_line: int = 0
    name_kind: str = ""
    _def: object = field(default=None, repr=False, compare=False)


class RenpyParser:
    """Ren'Py脚本解析器"""

    # Ren'Py对话模式
    # 说话人形态：普通名字 e、点分属性 mc.name、字符串字面量 "Janitor"
    # （动态角色名）、下标 the_group[0]——不能只认 \w+，
    # 否则引号说话人会被旁白模式误吞、整句台词丢失。
    # 说话人后可挂数个图像属性词（Ren'Py 6.12.1+ say 属性：
    # e happy / e @ vhappy / e -annoyed / Mikko serious arms-sides，
    # Dawn Chorus 三成台词是该形态）。属性段必须非捕获——
    # extract_dialogue 按 len(groups())==2 区分角色/旁白，
    # 捕获组会让属性行误判成旁白、text 拿到说话人名产生垃圾条目；
    # 属性段不写 -? 前缀：[\w-] 已含连字符，重叠会造成 2^n 回溯（ReDoS）
    DIALOGUE_PATTERNS = [
        # 角色对话: e "Hello" / e happy "Hello" / mc.name "Hello" / "Janitor" "Hello"
        r'^([\w.\[\]]+|"(?:[^"\\]|\\.)*?")(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+"((?:[^"\\]|\\.)*?)"',
        # 旁白对话: "Hello"
        r'^"((?:[^"\\]|\\.)*?)"',
        # nvl模式对话: e "Hello" nvl_narrator
        r'^(\w+)(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+"((?:[^"\\]|\\.)*?)"\s+nvl_narrator',
    ]

    # 代码关键字（这些不是角色名）
    CODE_KEYWORDS = {
        'textbutton', 'text', 'label', 'hbox', 'vbox', 'frame', 'bar', 'button',
        'image', 'show', 'hide', 'scene', 'play', 'stop', 'queue', 'voice',
        'with', 'pause', 'jump', 'call', 'return', 'menu', 'if', 'elif', 'else',
        'while', 'for', 'pass', 'init', 'default', 'define', 'transform',
        'screen', 'style', 'python', 'call', 'jump', 'return', 'menu',
        'nvl', 'nvl_clear', 'nvl_narrator', 'nvl_mode', 'nvl_function',
        # screen 属性名当说话人（BH-AM 等 text_style "..." 形态，
        # 审计 14 TP 的说话人正是它；说话人级兜底，内容侧 style_
        # 门控管不到 speaker）
        'text_style',
    }

    # 占位符判定已从 VARIABLE_PATTERNS 正则列表改为
    # _is_placeholder_text 谓词（见其 docstring 的审计数据）

    # 角色定义模式（Character 构造由 character_defs 语句级提取，不在这里）
    # 组约定：1=变量名 2=工厂名 3=引号 4=名字
    CHARACTER_PATTERNS = [
        # 动态构造游戏（Lab Rats 2 等，角色全在运行时由工厂函数创建，
        # 无静态 Character 定义）：lily = create_random_person(name = "Lily", ...)
        # / x = Person("Lily", ...) —— 显示名在构造调用的字面量里。
        # 函数名以 person 紧贴 ( 收尾（Personality、xx_person 之类不是工厂）
        r'^(\w+)\s*=\s*(\w*[Pp]erson)\(\s*(?:name\s*=\s*)?(["\'])(.*?)\3',
    ]

    # 无名字面量的角色构造（主角名由玩家在游戏开头输入）：
    # mc = MainCharacter(bedroom, character_name, ...) —— 仍是真角色，
    # display_name 以变量名占位（静态无值）。只认大写驼峰的类构造，
    # get_premade_character(...) 之类的函数调用不认。台词里的泛指
    # 变量（the_person 等任意 NPC 形参）没有构造证据，不入角色表
    CHARACTER_NAMELESS_PATTERNS = [
        r'^(\w+)\s*=\s*[A-Z]\w*[Cc]haracter\w*\(',
    ]

    # 界面文字模式（screens.rpy中的字符串）
    UI_TEXT_PATTERNS = [
        # text "Start Game"
        r'text\s+"((?:[^"\\]|\\.)*?)"',
        # label "Start Game"
        r'label\s+"((?:[^"\\]|\\.)*?)"',
        # tooltip "Click here"
        r'tooltip\s+"((?:[^"\\]|\\.)*?)"',
        # 其他UI字符串
        r'"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)"',
    ]

    def __init__(self):
        self.characters: dict[str, CharacterInfo] = {}
        self.dialogue_lines: List[DialogueLine] = []
        self.ui_texts: List[DialogueLine] = []
        # 引号说话人（"Ricardo" "..." 匿名角色）字面量集合：名字原样
        # 显示在游戏对话框上，是可翻译的静态显示名——与 the_person 之类
        # 泛指运行时变量区分。extract_dialogue 收集，parse_directory 返回
        self._quoted_speakers: set = set()
        # 角色定义与赋值表：单文件解析先用本文件赋值表，parse_directory
        # 扫完后再用全局赋值表统一解析（含跨文件 kind 继承）
        self._defs: list = []
        self._tables: list = []
        self._file_counter = 0

    def _apply_def(self, info: CharacterInfo, d):
        """把解析后的定义写回 CharacterInfo"""
        info.name = d.name
        info.lhs = d.lhs
        info.wrapped = d.wrapped
        info.dynamic = d.dynamic
        info.aliases = list(d.aliases)
        info.name_expr = d.name_value if d.name_kind == 'ident' else ''
        info.kind_ref = d.kind_ref
        info.name_source_var = getattr(d, 'name_source_var', '') or ''
        info.name_candidates = list(getattr(d, 'name_candidates', None) or [])
        info.has_hidden_state = bool(getattr(d, 'has_hidden_state', False))
        info.has_player_input = bool(getattr(d, 'has_player_input', False))
        info.player_input_state = getattr(d, 'player_input_state', 'unknown') or 'unknown'
        info.parse_completeness = getattr(d, 'parse_completeness', 'complete') or 'complete'
        info.scope_conflict = bool(getattr(d, 'scope_conflict', False))
        info.conflict_reason = getattr(d, 'conflict_reason', '') or ''
        info.def_file = getattr(d, 'file', '') or ''
        info.def_line = int(getattr(d, 'lineno', 0) or 0)
        info.name_kind = getattr(d, 'name_kind', '') or ''

    def _register_def(self, d) -> CharacterInfo:
        """按身份键登记定义；同一身份键既有 define e 又有 define character.e
        时以 character.e 为准（引擎的 say 语句先查 store.character）"""
        existing = self.characters.get(d.variable)
        if existing is not None:
            prev = existing._def
            if not (d.in_character_store
                    and (prev is None or not prev.in_character_store)):
                return existing
        info = CharacterInfo(variable=d.variable, name=d.name, _def=d)
        self._apply_def(info, d)
        self.characters[d.variable] = info
        return info

    def extract_characters(self, content: str, file_path: str) -> List[CharacterInfo]:
        """从脚本中提取角色定义"""
        # 单元/集成测试文件里的构造（new_main_character = MainCharacter 等）
        # 是测试代码，不是游戏角色
        norm_path = file_path.replace('\\', '/').lower()
        if 'unit_test' in norm_path or 'integration_test' in norm_path:
            return []
        import character_defs
        self._file_counter += 1
        defs, table = character_defs.extract_definitions(
            content, file_path, self._file_counter)
        self._defs.extend(defs)
        self._tables.append(table)
        # 单文件调用（现有测试、导出外的零散使用）先用本文件的赋值表解析
        character_defs.resolve_definitions(defs, table)
        # 明确没有名字的构造（Character(None) / 不给名字且 kind 也给不出名字）
        # 是叙述样式而不是角色，不建行——与旧行为一致，避免人名页堆满
        # nvl_red 这类无意义行。名字运行时才定的（动态名解析不出）仍建无名行。
        characters = []
        seen = set()
        for d in defs:
            if (d.name_kind == 'none'
                    or (d.name_kind == 'missing' and d.pending_name)):
                continue
            info = self._register_def(d)
            if id(info) not in seen:      # 同一变量重复定义只返回一次
                seen.add(id(info))
                characters.append(info)
        # 动态构造游戏（Lab Rats 2 等，角色全在运行时由工厂函数创建，
        # 无静态 Character 定义）：lily = create_random_person(name = "Lily", ...)
        # / x = Person("Lily", ...) —— 显示名在构造调用的字面量里。
        # 函数名以 person 紧贴 ( 收尾（Personality、xx_person 之类不是工厂）
        for line in content.split('\n'):
            line = line.strip()
            for pattern in self.CHARACTER_PATTERNS:
                match = re.match(pattern, line)
                if match:
                    var_name = match.group(1)
                    if var_name not in self.characters:
                        info = CharacterInfo(variable=var_name, name=match.group(4))
                        self.characters[var_name] = info
                        characters.append(info)
        # 无名字面量的构造（玩家命名主角）：名字运行时才有，静态无值，
        # display_name 留空——AI 人名翻译跳过空名角色（不译人名只分析），
        # 显示层兜底显示变量名
        for pattern in self.CHARACTER_NAMELESS_PATTERNS:
            for line in content.split('\n'):
                match = re.match(pattern, line.strip())
                if match and match.group(1) not in self.characters:
                    info = CharacterInfo(variable=match.group(1), name="")
                    self.characters[match.group(1)] = info
                    characters.append(info)
        return characters

    @staticmethod
    def _is_placeholder_text(text: str) -> bool:
        """整条文本是否为不可译占位符（变量/标签壳）

        旧 VARIABLE_PATTERNS 用 ^\\{.*\\}$ 整条拦：11 游戏审计
        163 TP / 1532 FP——{i}...{/i}、{color=...}...{/color} 整句
        标签包裹的正常台词全被误杀。改为剥 {...} 标签与 [...] 插值后
        仍无字母才算占位：纯 {nw}/{image=...}/[var] 仍拦，带正文放行。
        ^\\[.*\\]$ 保持整条拦（审计 TP 98/FP 2，最健康；收紧会让
        [a] and [b] 从拦变放行，收益仅 2 FP 不值语义回退）；
        ^\\$.* 已删——$ 行进不了 DIALOGUE_PATTERNS（组1 不认 $ 开头），
        该条不可达，审计 11 条全是价格对白误杀。
        """
        t = text.strip()
        if re.match(r'^\[.*\]$', t):
            return True
        if re.match(r'^\{.*\}$', t):
            rem = re.sub(r'\{[^{}]*\}', '', t)
            rem = re.sub(r'\[[^\[\]]*\]', '', rem)
            # 任意 Unicode 字母（西里尔/阿拉伯/日韩/南亚/拉丁/汉字等）均视为可译正文；
            # 仅剩数字/标点/空白（如 {b}123{/b}、{nw}）视为占位拦下。
            return not any(unicodedata.category(ch).startswith('L') for ch in rem)
        return False

    def extract_dialogue(self, content: str, file_path: str) -> List[DialogueLine]:
        """从脚本中提取对话文本，记录每条对话所属的 label"""
        lines = content.split('\n')
        dialogues = []
        current_label = ""

        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()

            # 跳过注释和空行
            if stripped.startswith('#') or not stripped:
                continue

            # 检测 label 定义：label xxx:
            label_match = re.match(r'^label\s+(\w+)\s*:', stripped)
            if label_match:
                current_label = label_match.group(1)
                continue

            # 检查角色对话模式
            for pattern in self.DIALOGUE_PATTERNS[:2]:  # 前两个模式
                match = re.match(pattern, stripped)
                if match:
                    if len(match.groups()) == 2:
                        # 角色对话
                        char_var = match.group(1)
                        text = match.group(2)

                        # 归一：引号说话人去引号（"Janitor" -> Janitor），
                        # 点分属性/下标取根变量（mc.name/the_group[0] ->
                        # mc/the_group），与角色表对齐
                        if char_var.startswith('"'):
                            # 引号说话人（匿名角色）：字面量即游戏内显示名，
                            # 收集供 refresh_characters 识别为可翻译角色
                            self._quoted_speakers.add(
                                char_var[1:-1].replace('\\"', '"'))
                            char_var = char_var[1:-1]
                        elif '.' in char_var or '[' in char_var:
                            # character.e 是命名空间前缀（定义侧身份键取 e），
                            # 其余点分属性/下标取根变量
                            if char_var.startswith('character.'):
                                char_var = char_var[len('character.'):]
                            char_var = char_var.split('.')[0].split('[')[0]

                        # 过滤掉代码关键字
                        if char_var.lower() in self.CODE_KEYWORDS:
                            break

                        char_name = self.characters.get(char_var, CharacterInfo(char_var, char_var)).name
                    else:
                        # 旁白
                        char_var = ""
                        text = match.group(1)
                        char_name = ""

                    # 跳过空文本
                    if not text.strip():
                        break

                    # 过滤掉变量占位符（谓词：剥标签后无字母才拦，
                    # 审计数据见 _is_placeholder_text 注释）
                    if self._is_placeholder_text(text):
                        break

                    # 过滤掉包含代码的文本（两段式）
                    # Function(/Preference(：精确 token、11 游戏 0 FP，
                    #   恒拦
                    # style_：仅整条无空白时拦——screen 标识符
                    #   （style_normal 等 14 TP）不含空白；散文里的
                    #   style_（3 FP）必带上下文空白
                    # action /config./gui. 已删：审计 258/29/0 条全 FP
                    #   或零命中，如 Dawn Chorus "best course of action
                    #   was..." 被 action  误杀
                    if any(c in text for c in ('Function(', 'Preference(')):
                        break
                    if not re.search(r'\s', text) and 'style_' in text:
                        break

                    dialogue = DialogueLine(
                        file_path=file_path,
                        line_number=line_num,
                        character=char_name,
                        original_text=text,
                        label=current_label
                    )
                    dialogues.append(dialogue)
                    break

        return dialogues

    def extract_ui_text(self, content: str, file_path: str) -> List[DialogueLine]:
        """从界面文件中提取UI文字"""
        lines = content.split('\n')
        ui_texts = []

        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()

            # 跳过注释
            if stripped.startswith('#'):
                continue

            # 提取UI字符串
            for pattern in self.UI_TEXT_PATTERNS:
                matches = re.finditer(pattern, stripped)
                for match in matches:
                    text = match.group(1)
                    # 过滤掉太短的或纯代码的字符串
                    if len(text) > 1 and not text.startswith('$'):
                        ui_text = DialogueLine(
                            file_path=file_path,
                            line_number=line_num,
                            character="[UI]",
                            original_text=text
                        )
                        ui_texts.append(ui_text)

        return ui_texts

    def parse_file(self, file_path: str, extract_ui: bool = False) -> dict:
        """解析单个.rpy文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            # 尝试其他编码
            with open(file_path, 'r', encoding='gbk', errors='ignore') as f:
                content = f.read()

        # 判断是否是配置文件（screens.rpy, gui.rpy, options.rpy等）
        file_name = Path(file_path).name.lower()
        is_config_file = file_name in ['screens.rpy', 'gui.rpy', 'options.rpy', 'common.rpy']

        # 提取角色（所有文件都需要）
        characters = self.extract_characters(content, file_path)

        # 提取对话（配置文件不提取对话）
        dialogues = []
        if not is_config_file:
            dialogues = self.extract_dialogue(content, file_path)

        # 提取UI文字（配置文件或用户要求时提取）
        ui_texts = []
        if extract_ui or is_config_file:
            ui_texts = self.extract_ui_text(content, file_path)

        return {
            'file_path': file_path,
            'characters': characters,
            'dialogues': dialogues,
            'ui_texts': ui_texts
        }

    def parse_directory(self, game_dir: str,
                       include_ui: bool = False,
                       extract_rpa: bool = True,
                       work_dir: str = None,
                       decompile_rpyc: bool = False,
                       python_exe: str = None,
                       progress_cb=None,
                       cancel=None, *, phases=None) -> dict:
        """解析整个游戏目录

        Args:
            game_dir: 游戏目录路径
            include_ui: 是否包含UI文字
            extract_rpa: 是否解包rpa文件
            work_dir: 工作目录（用于存放临时文件，不修改原游戏）
            decompile_rpyc: 是否反编译只有 .rpyc 的脚本（解包后、解析前执行）
            python_exe: 运行 unrpyc 的 Python 解释器路径（默认在发现缺源码脚本后选择）
            progress_cb: 可选回调 progress_cb(已解析文件数, 总文件数, 文件路径)，
                每解析完一个文件调用一次（可在工作线程里调用）
            cancel: 可选的 threading.Event；置位后在下一个文件前抛 ParseCancelled
        """
        from rpa_extractor import RPAExtractor, classify_rpa, is_script_entry

        game_path = Path(game_dir)

        # 如果指定了工作目录，使用工作目录；否则使用游戏目录
        if work_dir:
            work_path = Path(work_dir)
            work_path.mkdir(parents=True, exist_ok=True)
        else:
            work_path = game_path

        all_characters = []
        all_dialogues = []
        all_ui_texts = []
        extracted_files = 0
        # 引号说话人集合随目录扫描重置（实例可能被多次 parse_directory 复用）
        self._quoted_speakers = set()
        self.characters = {}
        self._defs = []
        self._tables = []
        self._file_counter = 0

        # 需要排除的目录（通用规则）
        # 1. Ren'Py 引擎目录
        # 2. 资源目录（音频、图片、视频、字体）
        # 3. 缓存和临时目录
        # 4. 翻译目录
        exclude_dirs = {
            'renpy',           # Ren'Py 引擎
            'lib',             # 库文件
            'saves',           # 存档
            'cache',           # 缓存
            'tl',              # 翻译目录
            'audio', 'sound',  # 音频
            'images', 'image', # 图片
            'fonts', 'font',   # 字体
            'video', 'movies', # 视频
        }

        # 自动解包.rpa文件（解包到 game/ 目录）
        from services.transfer_progress import tracked, subprogress
        if extract_rpa:
            rpa_files = list(game_path.glob('*.rpa')) + list((game_path / 'game').glob('*.rpa'))
            if rpa_files:
                print(f"找到 {len(rpa_files)} 个.rpa文件，正在解包...")
                extractor = RPAExtractor()
                packs = tracked(rpa_files, subprogress(phases, 0., .35), '正在解包游戏资源')
                for i, rpa_file in enumerate(packs):
                    try:
                        # 解包到 game/ 目录（rpa 内部已有目录结构）。
                        # 资源留在包里：纯资源包不解，脚本包只解脚本，导出包的
                        # 资源布局与原游戏一致；脚本与资源混在一起的包整包解出。
                        output_dir = game_path / 'game'
                        kind = 'mixed'
                        try:
                            entries = extractor.list_files(str(rpa_file))
                            kind = classify_rpa(entries) if entries else 'mixed'
                        except Exception as e:
                            print(f"读取 {rpa_file.name} 索引失败，按整包解包处理: {e}")
                        if kind == 'assets':
                            print(f"跳过纯资源包 {rpa_file.name}（保持原样）")
                            continue
                        print(f"解包 {rpa_file.name} 到: {output_dir}")
                        extracted = extractor.extract_rpa(
                            str(rpa_file), str(output_dir),
                            only=is_script_entry if kind == 'scripts' else None,
                            progress=subprogress(phases, .35 * i / len(rpa_files),
                                                 .35 * (i + 1) / len(rpa_files)))
                        if extracted:
                            print(f"成功解包 {len(extracted)} 个文件")
                            extracted_files += 1
                        else:
                            print(f"解包失败: 没有文件被提取")
                    except Exception as e:
                        print(f"解包 {rpa_file.name} 失败: {e}")

        # 反编译只有 .rpyc 的脚本（游戏只发布编译版时）
        decompiled = {'success': [], 'failed': [], 'decompiled': []}
        if decompile_rpyc:
            from rpyc_decompiler import decompile_game_rpyc
            decompiled = decompile_game_rpyc(game_path / 'game', python_exe,
                                             progress=subprogress(phases, .35, .7))

        # 查找所有.rpy文件（优先使用工作目录中的文件）
        rpy_files = []

        # 先搜索工作目录
        work_game_subdir = work_path / 'game'
        if work_game_subdir.exists():
            for rpy_file in work_game_subdir.rglob('*.rpy'):
                parts = rpy_file.relative_to(work_path).parts
                if any(part in exclude_dirs for part in parts):
                    continue
                rpy_files.append(rpy_file)

        # 再搜索原游戏目录（排除已在工作目录中找到的文件）。
        # 工作目录就是游戏目录时两者是同一批文件，不扫第二遍
        game_subdir = game_path / 'game'
        if work_path != game_path and game_subdir.exists():
            for rpy_file in game_subdir.rglob('*.rpy'):
                # 检查是否已存在于工作目录
                try:
                    relative = rpy_file.relative_to(game_path)
                    if (work_path / relative).exists():
                        continue
                except ValueError:
                    pass

                parts = rpy_file.relative_to(game_path).parts
                if any(part in exclude_dirs for part in parts):
                    continue
                rpy_files.append(rpy_file)

        rpy_files.sort(key=lambda p: p.as_posix())
        print(f"找到 {len(rpy_files)} 个.rpy文件")

        # Ren'Py 8 的 _ren.py 纯 Python 模块（Lab Rats 2 Reformulate 等变体
        # 把角色定义全部搬进这类文件）。只做角色提取、不进对话解析：
        # python 字符串字面量会被旁白模式误提取成假台词
        ren_py_files = []
        for base, from_work in ((work_path, True), (game_path, False)):
            game_sub = base / 'game'
            if not game_sub.exists():
                continue
            if not from_work and base == work_path:
                continue   # 工作目录就是游戏目录：同一批文件，不扫第二遍
            for py_file in game_sub.rglob('*_ren.py'):
                if not from_work:
                    try:
                        if (work_path / py_file.relative_to(base)).exists():
                            continue
                    except ValueError:
                        pass
                parts = py_file.relative_to(base).parts
                if any(part in exclude_dirs for part in parts):
                    continue
                ren_py_files.append(py_file)
        ren_py_files.sort(key=lambda p: p.as_posix())
        total_files = len(ren_py_files) + len(rpy_files)
        done_files = 0

        def _tick(path):
            nonlocal done_files
            done_files += 1
            if cancel is not None and cancel.is_set():
                raise ParseCancelled()
            if progress_cb is not None:
                progress_cb(done_files, total_files, str(path))

        for py_file in ren_py_files:
            try:
                content = py_file.read_text(encoding='utf-8', errors='ignore')
                all_characters.extend(
                    self.extract_characters(content, str(py_file)))
            except OSError as e:
                print(f"读取 _ren.py 失败 {py_file}: {e}")
            _tick(py_file)

        for rpy_file in rpy_files:
            file_str = str(rpy_file)
            result = self.parse_file(file_str, extract_ui=include_ui)
            all_characters.extend(result['characters'])
            all_dialogues.extend(result['dialogues'])
            all_ui_texts.extend(result['ui_texts'])
            _tick(rpy_file)

        import character_defs
        merged = character_defs.AssignmentTable()
        for table in self._tables:
            merged.merge(table)
        character_defs.resolve_definitions(self._defs, merged)
        for info in self.characters.values():
            if info._def is not None:
                self._apply_def(info, info._def)

        return {
            'game_dir': game_dir,
            'characters': list(self.characters.values()),
            'dialogues': all_dialogues,
            'ui_texts': all_ui_texts,
            # 引号说话人字面量（匿名角色的游戏内显示名），
            # refresh_characters 用它把引号角色与泛指变量区分开
            'quoted_speakers': sorted(self._quoted_speakers),
            'total_files': len(rpy_files),
            'extracted_rpa': extracted_files,
            'decompiled_rpyc_ok': len(decompiled['success']),
            'decompiled_rpyc_fail': len(decompiled['failed']),
            'decompiled_files': [str(p) for p in decompiled['decompiled']],
        }

    # ---- UI 字符串出处定位 ----

    # 行类型识别（优先级从上到下）
    _SCOPE_PATTERNS = [
        (re.compile(r'^screen\s+(\w+)'), 'screen'),
        (re.compile(r'^label\s+(\w+)\s*:'), 'label'),
        (re.compile(r'^menu\s*:'), 'menu'),
        (re.compile(r'^menu\s+"((?:[^"\\]|\\.)*?)"\s*:'), 'menu'),
    ]
    _KIND_PATTERNS = [
        (re.compile(r'\btextbutton\s+_\(\s*"((?:[^"\\]|\\.)*?)"\s*\)'), '按钮'),
        (re.compile(r'\btextbutton\s+"((?:[^"\\]|\\.)*?)"'), '按钮'),
        (re.compile(r'\btext\s+_\(\s*"((?:[^"\\]|\\.)*?)"\s*\)'), '界面文本'),
        (re.compile(r'\btooltip\s+"((?:[^"\\]|\\.)*?)"'), '提示'),
        (re.compile(r'\blabel\s+_\(\s*"((?:[^"\\]|\\.)*?)"\s*\)'), '标题'),
        (re.compile(r'^"((?:[^"\\]|\\.)*?)"\s*:'), 'menu选项'),
        (re.compile(r'_\(\s*"((?:[^"\\]|\\.)*?)"\s*\)'), '文本'),
    ]

    @staticmethod
    def _unescape_renpy(s: str) -> str:
        """Ren'Py 字符串反转义（与 SDK old/new 块中的原文对齐）

        单遍扫描实现：顺序 replace 会把字面量 \\n（反斜杠+n）错误转成换行。
        支持的转义：\\" \\" \\' \\' \\n \\t \\\\；未知转义保持原样（含反斜杠）。
        """
        escape_map = {'"': '"', "'": "'", 'n': '\n', 't': '\t', '\\': '\\'}
        out = []
        i = 0
        n = len(s)
        while i < n:
            ch = s[i]
            if ch == '\\' and i + 1 < n:
                nxt = s[i + 1]
                if nxt in escape_map:
                    out.append(escape_map[nxt])
                    i += 2
                    continue
                # 未知转义序列：保留反斜杠，下一字符按普通字符处理
                out.append(ch)
                i += 1
            else:
                out.append(ch)
                i += 1
        return ''.join(out)

    def locate_ui_string_contexts(self, game_dir: str, progress=None) -> dict:
        """回扫游戏源码，定位 UI 字符串的出处

        逐行跟踪封闭作用域（screen/label/menu）与行类型（按钮/界面文本/menu选项等），
        提取行内带引号字符串，返回 {反转义后的原文: 出处描述}。
        出处描述格式："screen名·按钮" / "label名·menu选项" / "label名·文本" 等。
        """
        hints = {}
        game_path = Path(game_dir)
        search_roots = [p for p in (game_path / 'game', game_path) if p.exists()]
        exclude_dirs = {'renpy', 'lib', 'saves', 'cache', 'tl', 'audio', 'sound',
                        'images', 'image', 'fonts', 'font', 'video', 'movies'}

        from services.transfer_progress import tracked
        files = dict.fromkeys(p for root in search_roots for p in root.rglob('*.rpy')
                              if not exclude_dirs.intersection(p.parts))
        for rpy_file in tracked(files, progress, '正在定位字符串上下文'):
            try:
                content = rpy_file.read_text(encoding='utf-8', errors='ignore')
            except OSError:
                continue
            self._scan_file_for_hints(content, hints)
        return hints

    def _scan_file_for_hints(self, content: str, hints: dict):
        """扫描单个文件，把字符串出处写入 hints（已有出处的不覆盖）"""
        scope_stack = []  # [(indent, kind, name)]

        def current_scope():
            return scope_stack[-1] if scope_stack else (0, '', '')

        for raw_line in content.split('\n'):
            stripped = raw_line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            indent = len(raw_line) - len(raw_line.lstrip())

            # 弹出缩进不小于当前行的作用域
            while scope_stack and indent <= scope_stack[-1][0]:
                scope_stack.pop()

            # 作用域定义行（screen/label 行本身无可提取字符串，menu "标题" 已在上面记录）
            for pattern, kind in self._SCOPE_PATTERNS:
                m = re.match(pattern, stripped)
                if m:
                    name = m.group(1) if kind != 'menu' or m.lastindex else 'menu'
                    scope_stack.append((indent, kind, name))
                    # menu "标题" 的标题本身也是可翻译字符串
                    if kind == 'menu' and m.lastindex:
                        text = self._unescape_renpy(m.group(1))
                        hints.setdefault(text, f'场景菜单·菜单标题')
                    break

            # 字符串行：识别行类型并提取
            _, scope_kind, scope_name = current_scope()
            for pattern, kind in self._KIND_PATTERNS:
                m = pattern.search(stripped)
                if m:
                    text = self._unescape_renpy(m.group(1))
                    if len(text) > 1 and not text.startswith('$'):
                        if scope_kind == 'screen':
                            hint = f'{scope_name}界面·{kind}'
                        elif scope_kind == 'label':
                            hint = f'{scope_name}场景·{kind}'
                        elif scope_kind == 'menu':
                            hint = f'{scope_name}·{kind}' if kind != 'menu选项' else 'menu选项'
                        else:
                            hint = kind
                        hints.setdefault(text, hint)
                    break
