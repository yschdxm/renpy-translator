"""项目管理器 - 使用 SQLite 存储项目数据

每个项目一个独立的 .db 文件，替代原来的 JSON 文件存储。
支持导入旧格式 JSON 项目（向后兼容）。
"""

import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from datetime import datetime
from typing import Callable, List, Optional, Dict, Any
from dataclasses import dataclass

from database import ProjectDatabase


@dataclass
class ProjectInfo:
    """项目摘要信息（用于列表显示）"""
    name: str
    game_dir: str
    total_dialogues: int = 0
    translated_dialogues: int = 0
    total_strings: int = 0
    translated_strings: int = 0
    total_names: int = 0
    translated_names: int = 0
    updated_at: str = ""
    # 最近一次建项/更新/导出实际使用的 SDK 版本；空串表示没有记录
    sdk_version: str = ""
    # True 与游戏引擎版本一致；False 不一致；None 引擎版本不可靠或无 SDK
    sdk_exact: bool | None = None
    target: dict | None = None

    @property
    def progress_percent(self) -> float:
        total = self.total_dialogues + self.total_strings + self.total_names
        translated = (self.translated_dialogues + self.translated_strings
                      + self.translated_names)
        if total == 0:
            return 0
        return 100.0 if translated >= total else min(99.9, round(translated / total * 100, 1))

    @property
    def progress_text(self) -> str:
        return (f"{self.translated_dialogues}/{self.total_dialogues} 对话, "
                f"{self.translated_strings}/{self.total_strings} 字符串, "
                f"{self.translated_names}/{self.total_names} 人物 "
                f"({self.progress_percent}%)")


class ProjectManager:
    """项目管理器

    每个项目对应 projects/<name>/project.db 文件。
    """

    def __init__(self, projects_dir: str = None):
        if projects_dir is None:
            from rt_home import home
            projects_dir = str(home() / "projects")

        self.projects_dir = Path(projects_dir)
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def project_dir(self, name: str) -> Path:
        """获取项目目录路径"""
        safe_name = "".join(c for c in name if c.isalnum() or c in "._- ")
        safe_name = safe_name.strip()
        return self.projects_dir / safe_name

    def _get_db_path(self, name: str) -> Path:
        """获取项目数据库文件路径"""
        return self.project_dir(name) / "project.db"

    def list_projects(self) -> List[ProjectInfo]:
        """列出所有项目"""
        projects = []

        for item in self.projects_dir.iterdir():
            if not item.is_dir():
                continue

            # 查找 SQLite 数据库
            db_path = item / "project.db"
            if not db_path.exists():
                continue

            try:
                db = ProjectDatabase(str(db_path))
                db.connect()
                meta = db.get_all_meta()
                dialogue_stats = db.get_dialogue_count()
                ui_stats = db.get_ui_text_count()
                name_stats = db.get_char_dict_count()
                from services.translation_targets import target_info
                target = target_info(db)
                db.close()

                projects.append(ProjectInfo(
                    name=meta.get("name", item.name), target=target,
                    game_dir=meta.get("game_dir", ""),
                    total_dialogues=dialogue_stats["total"],
                    translated_dialogues=dialogue_stats["translated"],
                    total_strings=ui_stats["total"],
                    translated_strings=ui_stats["translated"],
                    total_names=name_stats["total"],
                    translated_names=name_stats["translated"],
                    updated_at=meta.get("updated_at", ""),
                    sdk_version=meta.get("sdk_version", ""),
                    sdk_exact={'1': True, '0': False}.get(
                        meta.get("sdk_exact", "")),
                ))
            except Exception as e:
                print(f"读取项目 {item.name} 失败: {e}")

        # 按更新时间排序
        projects.sort(key=lambda p: p.updated_at, reverse=True)
        return projects

    def create_project(self, name: str, game_dir: str) -> ProjectDatabase:
        """创建新项目

        Returns:
            已连接的 ProjectDatabase 实例
        """
        db_path = self._get_db_path(name)
        if db_path.exists():
            raise ValueError(f"项目 '{name}' 已存在")

        now = datetime.now().isoformat()

        # 创建数据库
        db = ProjectDatabase(str(db_path))
        db.connect()

        # 写入元数据
        db.set_meta("name", name)
        db.set_meta("game_dir", game_dir)
        db.set_meta("created_at", now)
        db.set_meta("updated_at", now)
        db.set_meta("last_position", json.dumps({"index": 0, "file": "", "line": 0}))

        return db

    def open_project(self, name: str) -> Optional[ProjectDatabase]:
        """打开项目（返回已连接的数据库实例）"""
        db_path = self._get_db_path(name)

        if not db_path.exists():
            return None

        db = ProjectDatabase(str(db_path))
        db.connect()
        return db

    def delete_project(self, name: str) -> bool:
        """删除项目"""
        try:
            project_dir = self.project_dir(name)
            if project_dir.exists():
                shutil.rmtree(project_dir)
            return True
        except Exception as e:
            print(f"删除项目失败: {e}")
            return False

    def project_exists(self, name: str) -> bool:
        """检查项目是否存在"""
        return self._get_db_path(name).exists()

    def export_project_json(self, name: str) -> Optional[dict]:
        """导出项目为 JSON 字典（用于项目包导出）"""
        db = self.open_project(name)
        if not db:
            return None
        try:
            return db.to_json_dict()
        finally:
            db.close()

    def import_from_zip(self, zip_extract_dir: str,
                        project_name: str = None, *, progress=None, check=lambda: None,
                        before_publish: Callable[[str], None] | None = None) -> dict:
        """从解压的 ZIP 目录导入项目（仅支持新格式 .db）

        Args:
            zip_extract_dir: ZIP 解压后的临时目录
            project_name: 项目名称（可选）
            before_publish: 暂存完成后、发布前以最终项目名同步调用。抛错时取消发布并清理暂存。

        Returns:
            {'success': bool, 'message': str, 'project_name': str}
        """
        extract_path = Path(zip_extract_dir)

        # 查找 project.db（新格式）
        db_file = None
        for candidate in [extract_path / "project.db"] + list(extract_path.rglob("project.db")):
            if candidate.exists():
                db_file = candidate
                break

        if not db_file:
            return {'success': False,
                    'message': '无法识别该项目包，请选择本工具导出的 zip 项目包'}

        try:
            from services.translation_targets import from_db
            temp_db = ProjectDatabase(str(db_file))
            temp_db.connect()
            try:
                if temp_db.get_meta("translation_target_locale") or temp_db.get_meta("tl_target_dir"):
                    from_db(temp_db)
                if not project_name:
                    project_name = temp_db.get_meta("name", "imported_project")
            finally:
                temp_db.close()
            if self.project_dir(project_name).resolve().parent != self.projects_dir.resolve():
                raise ValueError('项目名称无效')

            # 检查是否已存在
            if self.project_exists(project_name):
                i = 1
                while self.project_exists(f"{project_name}_{i}"):
                    i += 1
                project_name = f"{project_name}_{i}"

            # db_file 所在目录就是项目包的根目录
            package_dir = db_file.parent

            # 在同一文件系统内暂存，完整复制后才发布，失败时不留下半个项目。
            project_dir = self.project_dir(project_name)
            with tempfile.TemporaryDirectory(dir=self.projects_dir) as tmp:
                staged = Path(tmp) / "project"
                staged.mkdir()
                from services.transfer_progress import ByteProgress
                from functools import partial
                game_src = package_dir / "game"
                size = db_file.stat().st_size
                for item in game_src.rglob('*'):
                    check()
                    if item.is_file():
                        size += item.stat().st_size
                meter = ByteProgress(progress, '正在导入项目', size)
                meter.copy_file(db_file, staged / "project.db", check)
                copy = ProjectDatabase(str(staged / "project.db"))
                copy.connect()
                try:
                    copy.set_meta_many({"name": project_name,
                                        "translation_project_id": uuid.uuid4().hex})
                finally:
                    copy.close()
                if game_src.exists():
                    shutil.copytree(game_src, staged / "game", copy_function=partial(meter.copy_file, check=check))
                check()
                meter.finish()
                if before_publish is not None:
                    before_publish(project_name)
                staged.rename(project_dir)

            return {
                'success': True,
                'message': f'项目已导入: {project_name}',
                'project_name': project_name
            }

        except Exception as e:
            return {'success': False, 'message': f'导入失败: {str(e)}'}
