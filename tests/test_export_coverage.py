# -*- coding: utf-8 -*-
"""导出覆盖率核对：tl 导出包 vs 翻译库「库有译文必然落地」

背景：曾出现「翻译库有、导出 tl 缺」的多类形态缺口（图像属性 say、
行尾参数贪婪吞并、旁白锚定过紧、回写丢尾参）。本模块把全量核对
方法固化为两层：

1. **合成数据用例**（下方 test_*）：各条目形态填充后逐一断言落地，
   作为回归防护（不依赖任何真实项目数据，CI 可跑）；
2. **手动全量核对入口**：对真实导出包与 project.db 逐条核对——

       python tests/test_export_coverage.py <translated.zip 或 tl 目录> <project.db>

   输出未落地清单（exit code 1 = 有缺失）。

核对方法：以 tl 注释行为原文锚点（SDK 生成的注释恒为原文），
字符串字面量正确提取（到第一个未转义引号截止，不被行尾参数的
引号污染），与库中 (original → translated) 逐条比对。
"""
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

# 字符串字面量（处理 \\" 转义），到第一个未转义引号截止
STR_LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
# say 行形态：who（词/点分/下标/引号字面量）+ 图像属性 + 文本 + 行尾剩余
SAY_LINE = re.compile(
    r'^\s+(?:[\w.\[\]]+|"(?:[^"\\]|\\.)*")'
    r'(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+"((?:[^"\\]|\\.)*)"')
OLD_LINE = re.compile(r'^\s+old\s+"((?:[^"\\]|\\.)*)"\s*$')
NEW_LINE = re.compile(r'^\s+new\s+"((?:[^"\\]|\\.)*)"\s*$')
COMMENT_LINE = re.compile(r'^\s+#\s+(.*)')

unesc = lambda s: s.replace('\\"', '"')


# 注释行原文结构：who/attrs tokens + 可选引号说话人（含其后属性）+ 文本
# （到第一个未转义引号截止）——尾参里的引号（(color="#8c8")）不得污染
# 原文提取。与 export_healer._COMMENT_STR_RE 同构
COMMENT_ORIG = re.compile(
    r'^(?:(?:[\w.\[\]-]+|@\s*[\w.\[\]-]+)\s+)*'
    r'(?:"(?:[^"\\]|\\.)*"(?:\s+(?:[\w-]+|@\s*[\w-]+))*\s+)?'
    r'"((?:[^"\\]|\\.)*)"')


def _orig_from_comment(ct: str) -> str | None:
    """注释行原文：who/attrs 与引号说话人跳过不捕获，组 1 恒为原文"""
    m = COMMENT_ORIG.match(ct)
    return unesc(m.group(1)) if m else None


def parse_tl_entries(text: str) -> list:
    """解析 tl 文本为条目列表：[{orig, shown, form, filled, raw}]

    form: 'string' | 'say'；filled 表示内容行已非原文（已被译文替换）。
    以注释行（say）/old 行（strings）为原文锚点——填充后注释仍保留
    原文，锚点不随填充漂移。多语句块（注释序列+语句序列）按位置
    一一配对（Ren'Py SDK 排布），不产生扫描盲区。
    """
    entries = []
    lines = text.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]
        m_old = OLD_LINE.match(line)
        if m_old and i + 1 < len(lines):
            m_new = NEW_LINE.match(lines[i + 1])
            if m_new:
                orig = unesc(m_old.group(1))
                shown = unesc(m_new.group(1))
                entries.append({'orig': orig, 'shown': shown,
                                'form': 'string', 'filled': shown != orig,
                                'raw': lines[i + 1]})
                i += 2
                continue
        cm = COMMENT_LINE.match(line)
        if cm:
            ct = cm.group(1).strip()
            is_loc = (not ct or ct.startswith('game/')
                      or re.match(r'^[\w./-]+\.rpym?:\d+', ct))
            if not is_loc:
                # 收集连续注释序列 + 随后的连续语句序列，位置配对
                cmts = []
                j = i
                while j < len(lines):
                    m2 = COMMENT_LINE.match(lines[j])
                    if not m2:
                        break
                    ct2 = m2.group(1).strip()
                    if (not ct2 or ct2.startswith('game/')
                            or re.match(r'^[\w./-]+\.rpym?:\d+', ct2)):
                        break
                    cmts.append(ct2)
                    j += 1
                stmts = []
                k = j
                while k < len(lines):
                    st = lines[k].strip()
                    if (not st or st.startswith('#')
                            or st.startswith('translate ')):
                        break
                    stmts.append(lines[k])
                    k += 1
                for idx in range(min(len(cmts), len(stmts))):
                    orig = _orig_from_comment(cmts[idx])
                    m_say = SAY_LINE.match(stmts[idx])
                    m_narr = (None if m_say
                              else STR_LIT.match(stmts[idx].strip()))
                    if orig is None or not (m_say or m_narr):
                        continue
                    shown = unesc(m_say.group(1) if m_say else m_narr.group(1))
                    entries.append({'orig': orig, 'shown': shown,
                                    'form': 'say', 'filled': shown != orig,
                                    'raw': stmts[idx]})
                i = k
                continue
        i += 1
    return entries


def coverage_report(tl_texts: dict, pairs: dict) -> dict:
    """核对「库有译文」在 tl 中的落地情况。

    tl_texts: {文件名: tl 文本}；pairs: {原文: 译文}。
    返回 {'ok': [(orig, file)], 'missing': [(orig, cn, file, form)]}。
    同文翻译（译文 == 原文）视为已落地。
    """
    ok, missing = [], []
    for fname, text in tl_texts.items():
        for e in parse_tl_entries(text):
            if e['orig'] not in pairs:
                continue
            cn = pairs[e['orig']]
            if e['filled'] and e['shown'] == cn:
                ok.append((e['orig'], fname))
            elif e['shown'] == e['orig'] and cn != e['orig']:
                missing.append((e['orig'], cn, fname, e['form']))
            elif e['shown'] != cn:
                missing.append((e['orig'], cn, fname, e['form'] + ':mismatch'))
    return {'ok': ok, 'missing': missing}


# ---------------- 合成数据回归用例（CI 可跑） ----------------

import pytest  # noqa: E402
from services.game_export import GameExporter  # noqa: E402

COVERAGE_TL = '''translate chinese c_1:

    # Mc terrified "Actual axe."
    Mc terrified "Actual axe."

translate chinese c_2:

    # nvl_d_unknown "Took you long enough." (color="#487269")
    nvl_d_unknown "Took you long enough." (color="#487269")

translate chinese c_3:

    # "Narration with args." (what_color="#8c8")
    "Narration with args." (what_color="#8c8")

translate chinese c_4:

    # "Janitor" "They left with it." (color="#123")
    "Janitor" "They left with it." (color="#123")

translate chinese c_5:

    # e "She said \\"hi\\" loudly."
    e "She said \\"hi\\" loudly."

translate chinese strings:

    # game/s.rpy:1
    old "Settings"
    new "Settings"

    # game/s.rpy:2
    old "ACADEMY EVALUATION"
    new "ACADEMY EVALUATION"
'''

COVERAGE_PAIRS = {
    'Actual axe.': '真正的斧头。',
    'Took you long enough.': '你可算来了。',
    'Narration with args.': '带参数的旁白。',
    'They left with it.': '他们带着它走了。',
    'She said "hi" loudly.': '她大声说了"嗨"。',
    'Settings': '设置',
    'ACADEMY EVALUATION': '学院评价',
}


@pytest.fixture
def filled_tl(tmp_path):
    ex = object.__new__(GameExporter)
    ex._blocked = []
    ex._extract_miss = []
    ex._cancel_event = None
    ex.db = type('StubDB', (), {'get_characters': lambda self: []})()
    tl = tmp_path / 'tl'
    tl.mkdir()
    (tl / 'c.rpy').write_text(COVERAGE_TL, encoding='utf-8')
    return ex, tl


def test_all_translated_entries_land(filled_tl):
    """各形态「库有译文必然落地」完整性：属性 say / 尾参 say / 尾参
    旁白 / 引号说话人+尾参 / 转义引号 / strings old-new 全部命中"""
    ex, tl = filled_tl
    n = ex._fill_dialogue(tl, COVERAGE_PAIRS)
    n += ex._fill_strings(tl, COVERAGE_PAIRS)
    assert ex._blocked == []
    assert n == 7
    report = coverage_report(
        {'c.rpy': (tl / 'c.rpy').read_text(encoding='utf-8')},
        COVERAGE_PAIRS)
    assert report['missing'] == [], report['missing']
    assert len(report['ok']) == 7


def test_tail_args_survive_fill(filled_tl):
    """尾参原样保留（color/what_prefix 等是演出参数，不可丢）"""
    ex, tl = filled_tl
    ex._fill_dialogue(tl, COVERAGE_PAIRS)
    out = (tl / 'c.rpy').read_text(encoding='utf-8')
    assert 'nvl_d_unknown "你可算来了。" (color="#487269")' in out
    assert '"带参数的旁白。" (what_color="#8c8")' in out
    assert '"Janitor" "他们带着它走了。" (color="#123")' in out


# ---------------- 手动全量核对入口（真实项目） ----------------

def _load_pairs(db_path: Path) -> dict:
    con = sqlite3.connect(str(db_path))
    try:
        rows = con.execute(
            "SELECT original_text, translated_text FROM dialogues "
            "WHERE is_translated=1 AND translated_text IS NOT NULL "
            "AND TRIM(translated_text)<>''").fetchall()
    finally:
        con.close()
    return dict(rows)


def _load_tl_texts(src: Path) -> dict:
    if src.suffix == '.zip':
        z = zipfile.ZipFile(str(src))
        return {n.split('/')[-1]: z.read(n).decode('utf-8', errors='ignore')
                for n in z.namelist()
                if n.startswith('game/tl/chinese/') and n.endswith('.rpy')}
    return {p.name: p.read_text(encoding='utf-8', errors='ignore')
            for p in Path(src).rglob('*.rpy')}


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    tl_texts = _load_tl_texts(Path(sys.argv[1]))
    pairs = _load_pairs(Path(sys.argv[2]))
    rep = coverage_report(tl_texts, pairs)
    print(f"tl 文件: {len(tl_texts)}，库已译原文: {len(pairs)}")
    print(f"落地: {len(rep['ok'])}，缺失: {len(rep['missing'])}")
    for orig, cn, fname, form in rep['missing'][:30]:
        print(f'  [{form}] {fname}: {orig[:70]!r} -> {cn[:50]!r}')
    sys.exit(1 if rep['missing'] else 0)


def test_parse_multi_statement_block():
    """多语句块（注释序列+语句序列位置配对）不得从核对视野里消失。

    旧逐对解析只认「注释紧贴下一行」，这类块条目既不进 ok 也不进
    missing——「缺失 0」的假阴性即此盲区。"""
    text = ('translate chinese m_1:\n'
            '\n'
            '    # nvl clear\n'
            '    # nvl_d "If someone looked at the town."\n'
            '    nvl clear\n'
            '    nvl_d "If someone looked at the town."\n')
    entries = parse_tl_entries(text)
    origs = {e['orig'] for e in entries}
    assert 'If someone looked at the town.' in origs
    report = coverage_report(
        {'m.rpy': text}, {'If someone looked at the town.': '假如有人眺望小镇。'})
    assert len(report['ok']) + len(report['missing']) == 1
