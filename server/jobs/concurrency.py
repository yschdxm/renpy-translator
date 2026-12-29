"""同一事件循环内的任务占用。按共享数据判定，和提交先后次序无关。"""
from dataclasses import dataclass


_GLOBAL = {'project.update', 'backup.attach', 'session.open', 'session.close',
           'project.rename', 'home.move', 'backup.delete'}
_DIRECTORY = {'project.delete', 'project.create', 'project.import'}

# 每个集合包含互斥的操作。单条请求只通过条目 ID 互斥，但不能与重建、
# 替换或导出同一份数据并行。两种批译各自维护按内容类型共享的失败暂存。
_NAMES = {'names.prepare', 'names.refresh-characters', 'names.review'}
_GRAPHS = {'graph.story-build', 'graph.relations-build'}
_GROUPS = (
    _NAMES | {'names.batch'},
    _GRAPHS,
    {'ui.hints-rebuild', 'embedded.scan'},
    {'embedded.scan', 'embedded.auto'},
    {'embedded.scan', 'project.export-zip'},  # 可能重写正在复制的内嵌翻译表
    {'batch.ui', 'failures.ui'},
    {'batch.dialogue', 'failures.dialogue'},
    {'style.generate'},
)
_DEPENDENCIES = (
    (_NAMES, {'single.names', 'single.ui', 'single.dialogue', 'batch.ui', 'batch.dialogue'} | _GRAPHS),
    ({'ui.hints-rebuild', 'embedded.scan'}, {'batch.ui', 'single.ui'}),
    ({'embedded.scan', 'embedded.auto'}, {'single.embedded'}),
    ({'names.batch', 'single.names'}, _GRAPHS),
    ({'graph.story-build'}, {'batch.dialogue', 'single.dialogue', 'batch.ui', 'single.ui', 'embedded.scan'}),
    ({'export.game'}, _NAMES | {'names.batch', 'single.names', 'single.dialogue', 'single.ui',
                                'batch.dialogue', 'batch.ui', 'embedded.scan'}),
)


def _operation(kind: str) -> str:
    if kind.startswith(('texts.translate-', 'texts.failed-retry.')):
        return 'batch.' + kind.rsplit('.', 1)[-1]
    if kind.startswith('names.translate-all.'):
        return 'names.batch'
    return kind


@dataclass(eq=False, frozen=True)
class Occupation:
    kind: str
    label: str
    project: str
    exclusive: bool = False

    def conflicts(self, other: 'Occupation') -> bool:
        """未标明项目时按可能共享处理。独立扫描不持有前台连接。"""
        a, b = _operation(self.kind), _operation(other.kind)
        if {a, b} == {'session.open', 'embedded.auto'}:
            return False
        if a in _GLOBAL or b in _GLOBAL:
            return True
        if 'settings.sdk-download' in (a, b) or 'backup.verify' in (a, b):
            return a == b
        if self.project and other.project and self.project != other.project:
            return False
        if a in _DIRECTORY or b in _DIRECTORY:
            return True
        if self.kind == other.kind and (self.exclusive or other.exclusive):
            return True
        return (any(a in group and b in group for group in _GROUPS)
                or any((a in left and b in right) or (b in left and a in right)
                       for left, right in _DEPENDENCIES))
