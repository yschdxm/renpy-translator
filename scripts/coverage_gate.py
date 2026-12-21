"""按原始计数验收行、分支、关键模块和变更行，缺报告或缺源码直接失败。"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CORE = {
    'backend': {
        'src/services/project_creation.py', 'src/services/project_update.py',
        'src/services/translation_commit.py', 'src/services/translation_request.py',
        'server/jobs/scope.py', 'server/tasks/texts.py', 'server/tasks/export.py',
        'src/services/game_export.py',
    },
    'frontend': {
        'web/src/pages/TextsPage.vue', 'web/src/pages/ProjectsPage.vue',
        'web/src/pages/ExportPage.vue', 'web/src/lib/jobMeta.ts',
        'web/src/composables/useInlineEdit.ts',
    },
}
TARGETS = {
    'backend': (90, 85, 90, 90),
    'frontend': (80, 75, 90, 90),
}


@dataclass
class FileStats:
    lines: set[int]
    hits: set[int]
    covered_branches: int
    branches: int


def normalize(name: str) -> str:
    path = Path(name)
    if path.is_absolute():
        path = path.resolve().relative_to(ROOT)
    return path.as_posix()


def load_report(kind, data):
    records = {}
    if kind == 'backend':
        if not data['meta']['branch_coverage']:
            raise ValueError('后端缺少分支数据')
        for name, item in data['files'].items():
            hits = set(item['executed_lines'])
            summary = item['summary']
            misses = set(item['missing_lines'])
            if (hits & misses or len(hits) != summary['covered_lines']
                    or len(hits | misses) != summary['num_statements']
                    or len(item['executed_branches']) != summary['covered_branches']
                    or len(item['missing_branches']) + summary['covered_branches'] != summary['num_branches']):
                raise ValueError('后端覆盖率计数不一致 ' + name)
            records[normalize(name)] = FileStats(
                hits | misses, hits,
                summary['covered_branches'], summary['num_branches'])
    else:
        for name, item in data.items():
            # Istanbul 的行计数使用本行开始的所有语句的最大命中值。
            if (item['statementMap'].keys() != item['s'].keys()
                    or item['branchMap'].keys() != item['b'].keys()
                    or any(len(item['branchMap'][key]['locations']) != len(values)
                           for key, values in item['b'].items())):
                raise ValueError('前端覆盖率映射不一致 ' + name)
            rows = {}
            for key, loc in item['statementMap'].items():
                line = loc['start']['line']
                rows[line] = max(item['s'][key], rows.get(line, 0))
            counts = [x for arms in item['b'].values() for x in arms]
            if any(count < 0 for count in (*item['s'].values(), *counts)):
                raise ValueError('前端命中次数无效 ' + name)
            records[normalize(name)] = FileStats(
                set(rows), {n for n, count in rows.items() if count},
                sum(x > 0 for x in counts), len(counts))
    return records


def git(*args):
    return subprocess.check_output(['git', '-c', 'core.quotepath=false', *args],
                                   cwd=ROOT, encoding='utf-8')


def tracked(kind):
    folders = ('src', 'server') if kind == 'backend' else ('web/src',)
    suffixes = ('.py',) if kind == 'backend' else ('.ts', '.vue')
    return {name for name in git('ls-files', '-z', '--', *folders).split('\0')
            if name.endswith(suffixes) and not name.endswith('.d.ts')}


def added_lines(patch):
    """只计新版本行号。删除块的数量为零。"""
    found = {}
    file = None
    for line in patch.splitlines():
        if line.startswith('diff --git '):
            file = None
        elif file is None and line.startswith('+++ b/'):
            file = line[6:].removesuffix('\t')
        elif file and (match := re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@', line)):
            start, length = int(match[1]), int(match[2] or 1)
            found.setdefault(file, set()).update(range(start, start + length))
    return found


def measure(records, required, core, changes):
    if missing := (required | core) - records.keys():
        raise ValueError('覆盖率报告缺少文件 ' + ', '.join(sorted(missing)))
    for name, rec in records.items():
        if not 0 <= rec.covered_branches <= rec.branches or not rec.hits <= rec.lines:
            raise ValueError('覆盖率计数无效 ' + name)
    for name in core:
        if not records[name].lines:
            raise ValueError('核心模块没有可执行行 ' + name)
    full = list(records.values())
    keys = [records[name] for name in core]
    new = {name: rows & records[name].lines for name, rows in changes.items() if name in records}
    uncovered = {name: sorted(rows - records[name].hits) for name, rows in new.items()
                 if rows - records[name].hits}
    result = [
        (sum(len(rec.hits) for rec in full), sum(len(rec.lines) for rec in full)),
        (sum(rec.covered_branches for rec in full), sum(rec.branches for rec in full)),
        (sum(rec.covered_branches for rec in keys), sum(rec.branches for rec in keys)),
        (sum(len(rows & records[name].hits) for name, rows in new.items()), sum(map(len, new.values()))),
    ]
    if any(not total or hit < 0 or hit > total for hit, total in result[:3]):
        raise ValueError('覆盖率分母为空或数值无效')
    return result, uncovered


def check(kind, report, base):
    records = load_report(kind, json.loads(Path(report).read_text(encoding='utf-8')))
    required = tracked(kind)
    if unexpected := records.keys() - required:
        raise ValueError('覆盖率报告包含未跟踪源码 ' + ', '.join(sorted(unexpected)))
    changes = {}
    if base:
        if not re.fullmatch('[0-9a-fA-F]{7,64}', base):
            raise ValueError('请使用基准提交哈希')
        changes = added_lines(git('diff', '--no-ext-diff', '--no-color', '--unified=0',
                                  '--src-prefix=a/', '--dst-prefix=b/', '--diff-filter=ACMR', base, 'HEAD', '--', 'src', 'server', 'web/src'))
    metrics, uncovered = measure(records, required, CORE[kind], changes)
    ok = True
    for label, (hit, total), goal in zip(('全量行', '全量分支', '核心分支', '新增行'),
                                        metrics, TARGETS[kind], strict=True):
        if not total:
            print(f'{label} 无可计量变更' if base else f'{label} 未提供基准')
            continue
        passed = hit * 100 >= total * goal
        ok &= passed
        print(f'{label} {hit}/{total} = {100 * hit / total:.2f}%  目标 {goal}%  '
              + ('通过' if passed else '未通过'))
    for path, lines in uncovered.items():
        print('缺失变更行', path, lines[:40])
    for name in sorted(CORE[kind]):
        rec = records[name]
        print(f'{name}  未覆盖分支 {rec.branches - rec.covered_branches}/{rec.branches}')
    return ok


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=TARGETS)
    parser.add_argument('report', type=Path)
    parser.add_argument('--base', help='与 HEAD 比较的 Git 基准哈希')
    args = parser.parse_args()
    raise SystemExit(0 if check(args.kind, args.report, args.base) else 1)
