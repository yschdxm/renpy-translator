"""用真实 Git 变更和两种报告格式验证 CI 的失败条件。"""
import json
import subprocess

import pytest

from scripts import coverage_gate as gate


def report(path, missed=1):
    return {
        'meta': {'branch_coverage': True},
        'files': {path: {
            'executed_lines': list(range(1, 11 - missed)),
            'missing_lines': list(range(11 - missed, 11)),
            'executed_branches': [[1, 2], [1, 3]],
            'missing_branches': [],
            'summary': dict(covered_lines=10 - missed, num_statements=10,
                            covered_branches=2, num_branches=2),
        }},
    }


def test_diff_compares_commits_and_filters_comments_and_deletions(tmp_path, monkeypatch, capsys):
    def git(*args):
        return subprocess.check_output(['git', '-c', 'user.name=Fixture', '-c',
                                        'user.email=ci@example.invalid', '-c', 'commit.gpgsign=false',
                                        *args], cwd=tmp_path, text=True).strip()

    git('init', '--quiet')
    path = 'src/module name.py'
    module = tmp_path / path
    module.parent.mkdir()
    module.write_text('a = 0\n' * 9 + 'a = 1\n# old\n# delete\n')
    git('add', '.')
    git('commit', '-qm', 'base')
    base = git('rev-parse', 'HEAD')
    module.write_text('a = 0\n' * 9 + 'a = 2\n# new\n')
    git('commit', '-qam', 'edit')
    monkeypatch.setattr(gate, 'ROOT', tmp_path)
    monkeypatch.setitem(gate.CORE, 'backend', {path})
    file = tmp_path / 'coverage.json'
    file.write_text(json.dumps(report(path)))
    assert gate.check('backend', file, None)
    assert not gate.check('backend', file, base)
    output = capsys.readouterr().out
    assert '新增行 0/1' in output and 'src/module name.py [10]' in output
    file.write_text(json.dumps(report(path, missed=0)))
    assert gate.check('backend', file, base)
    with pytest.raises(ValueError, match='基准提交'):
        gate.check('backend', file, '--no-index')
    with pytest.raises(subprocess.CalledProcessError):
        gate.check('backend', file, 'f' * 40)


def test_v8_same_line_is_counted_once_and_core_is_not_diluted():
    name = 'web/src/a.vue'
    location = {'start': {'line': 12}}
    data = {name: {'statementMap': {'0': location, '1': location},
                   's': {'0': 0, '1': 4},
                   'branchMap': {'0': {'locations': [location, location]}},
                   'b': {'0': [2, 0]}}}
    records = gate.load_report('frontend', data)
    records['other'] = gate.FileStats({1}, {1}, 100, 100)
    metrics, uncovered = gate.measure(records, {name}, {name}, {name: {12, 13}})
    assert metrics == [(2, 2), (101, 102), (1, 2), (1, 1)]
    assert not uncovered
    data[name]['b']['0'].pop()
    with pytest.raises(ValueError, match='映射'):
        gate.load_report('frontend', data)


def test_reports_without_branch_evidence_or_missing_source_fail():
    path = 'server/handler.py'
    data = report(path)
    data['meta']['branch_coverage'] = False
    with pytest.raises(ValueError, match='分支'):
        gate.load_report('backend', data)
    data['meta']['branch_coverage'] = True
    data['files'][path]['missing_lines'].clear()
    with pytest.raises(ValueError, match='计数'):
        gate.load_report('backend', data)
    with pytest.raises(ValueError, match='缺少文件'):
        gate.measure({}, {path}, set(), {})
    with pytest.raises(ValueError, match='分母'):
        gate.measure({path: gate.FileStats({1}, {1}, 0, 0)}, {path}, {path}, {})
    assert gate.added_lines('diff --git a/f b/f\n+++ b/f\n@@ -2,4 +1,0 @@\n') == {'f': set()}
