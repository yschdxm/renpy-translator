import pytest

from scripts.check_delivery import check_message, release_notes, distribution_files


@pytest.mark.parametrize('title', [
    'fix: 修复失败任务重发范围', 'feat(ui): 新增术语筛选', 'refactor(jobs)!: 调整事件格式',
    'ci: 验证安装包', 'docs: 记录开发约定',
])
def test_subject_examples(title):
    check_message(title)


@pytest.mark.parametrize('title', ['修复翻译', 'fix:无空格', 'fix:    ', 'other: abc',
                                   'fix(): 空范围', 'fixup! feat: 未整理', 'Fix: 说明'])
def test_bad_subjects(title):
    with pytest.raises(ValueError):
        check_message(title)


def test_release_notes_must_match_latest_version():
    log = '## [v1.2.3] - 2026-12-21\n\n### 修复\n\n- 恢复任务\n\n## [v1.2.2]\n旧版本'
    assert release_notes('v1.2.3', '1.2.3', log) == '### 修复\n\n- 恢复任务'
    for tag, version, content in [('v1.2.2', '1.2.3', log), ('v1.2.2', '1.2.2', log),
                                  ('v1.2.3', '1.2.3', '## [v1.2.3]\n\n'),
                                  ('v1.2.3', '1.2.3', log + '\n' + log),
                                  ('v1.2', '1.2', log)]:
        with pytest.raises(ValueError):
            release_notes(tag, version, content)


def test_artifacts_must_be_complete_and_nonempty(tmp_path):
    from scripts.check_delivery import package_names
    names = package_names('1.2.3')
    assert len(names) == 11
    for name in names:
        (tmp_path / name).write_bytes(b'fixture')
    assert len(distribution_files(tmp_path, '1.2.3')) == 11
    one = tmp_path / names[0]
    one.write_bytes(b'')
    with pytest.raises(ValueError):
        distribution_files(tmp_path, '1.2.3')
    one.unlink()
    with pytest.raises(ValueError):
        distribution_files(tmp_path, '1.2.3')
