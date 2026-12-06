"""任务进度事件：阶段切换与完成进度不得被节流吞掉"""
import asyncio

from server.appdb import AppDatabase
from server.jobs.registry import Job, JobRegistry


def test_completion_progress_survives_throttle(tmp_path):
    """打包末尾已接近 100% 时，完成文本仍须送达前端。

    若完成事件被节流，任务虽已进入 succeeded，对话框仍停留在最后一条
    「正在打包...」阶段文本。
    """
    db = AppDatabase(tmp_path / 'app.db')
    job_id = db.create_job('export.game', '导出游戏', {})

    async def emit():
        job = Job(JobRegistry(db, None), job_id, 'export.game', '导出游戏')
        job.emit_progress(0.999, '正在打包... (3620/3691)')
        job.emit_progress(1.0, '导出完成（编译校验通过）')

    asyncio.run(emit())
    events = [e for e in db.get_events(job_id) if e['kind'] == 'progress']
    db.close()
    assert [(e['data']['value'], e['data']['text']) for e in events] == [
        (0.999, '正在打包... (3620/3691)'),
        (1.0, '导出完成（编译校验通过）'),
    ]


def test_high_frequency_file_progress_is_throttled(tmp_path):
    """逐文件计数文本每次都变，也不得绕过时间窗口与进度阈值节流。"""
    db = AppDatabase(tmp_path / 'app.db')
    job_id = db.create_job('export.game', '导出游戏', {})

    async def emit():
        job = Job(JobRegistry(db, None), job_id, 'export.game', '导出游戏')
        for i in range(1, 101):
            job.emit_progress(0.1 + i * 0.00001, f'正在复制文件... ({i}/100)')

    asyncio.run(emit())
    events = [e for e in db.get_events(job_id) if e['kind'] == 'progress']
    db.close()

    assert len(events) < 5
