class JobCancelled(Exception):
    """任务被取消（ask 等待中或检查点触发）"""
