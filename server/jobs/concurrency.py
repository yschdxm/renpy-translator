"""同一事件循环内的任务占用。按共享数据判定，和提交先后次序无关。"""
from dataclasses import dataclass


_GLOBAL = {'session.open', 'session.close', 'home.move', 'backup.delete'}
_PROJECT_EXCLUSIVE = {'project.update', 'project.rename', 'project.delete', 'project.create', 'project.import', 'language.edit', 'model.bind'}

# 每个集合包含互斥的操作。单条请求只通过条目 ID 互斥，但不能与重建、
# 替换或导出同一份数据并行。两种批译各自维护按内容类型共享的失败暂存。
_NAMES = {'names.prepare', 'names.refresh-characters', 'names.review'}
_GRAPHS = {'graph.story-build', 'graph.relations-build'}
_TEXT_WRITES = {'single.ui', 'single.dialogue', 'batch.ui', 'batch.dialogue',
                'edit.ui', 'edit.dialogue', 'bulk.ui', 'bulk.dialogue'}
_NAME_WRITES = _NAMES | {'names.batch', 'single.names', 'names.edit', 'names.structure'}
_EMBEDDED = {'embedded.scan', 'embedded.auto', 'single.embedded', 'embedded.edit'}
_GROUPS = (
    _NAMES | {'names.batch', 'names.structure'},
    _GRAPHS,
    {'ui.hints-rebuild', 'embedded.scan', 'embedded.auto'},
    {'embedded.scan', 'embedded.auto', 'embedded.edit'},
    {'embedded.scan', 'project.export-zip'},  # 可能重写正在复制的内嵌翻译表
    {'backup.attach', 'project.export-zip'},
    {'batch.ui', 'failures.ui'},
    {'batch.dialogue', 'failures.dialogue'},
    {'style.generate', 'style.edit'},
    {'glossary.edit'},
    {'graph.edit'},
    {'font.edit'},
    {'options.edit'},
)
_DEPENDENCIES = (
    (_NAMES | {'names.structure'}, {'single.names', 'names.edit'} | _TEXT_WRITES | _GRAPHS),
    ({'names.structure'}, {'glossary.edit'}),
    ({'ui.hints-rebuild', 'embedded.scan'}, {'batch.ui', 'single.ui', 'bulk.ui', 'edit.ui'}),
    ({'embedded.scan', 'embedded.auto', 'embedded.edit'}, {'single.embedded'}),
    (_NAME_WRITES | {'graph.edit'}, _GRAPHS),
    ({'graph.story-build'}, _TEXT_WRITES | {'embedded.scan'}),
    # 导出校验可能自动修复译文并重写内嵌表。不能与读取同一批译文的构图或打包交错。
    ({'export.game'}, _NAME_WRITES | _TEXT_WRITES | _EMBEDDED |
     {'project.export-zip', 'graph.story-build', 'ui.hints-rebuild', 'font.edit', 'fonts.shared'}),
    ({'fonts.shared'}, {'font.edit', 'fonts.shared'}),
    ({'import.texts'}, _TEXT_WRITES | _NAME_WRITES | _GRAPHS |
     {'import.texts', 'export.game', 'ui.hints-rebuild', 'glossary.edit', 'embedded.scan', 'draft'}),
    # 手工改译有提交前版本检查，允许覆盖在途模型结果。清空或替换会改变整批的范围。
    *(({f'bulk.{ct}'}, {f'{op}.{ct}' for op in ('batch', 'single', 'edit', 'bulk', 'failures')})
      for ct in ('ui', 'dialogue')),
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
        if {a, b} == {'backup.attach', 'backup.verify'}:
            return True
        if 'settings.sdk-download' in (a, b) or 'backup.verify' in (a, b):
            return a == b
        if self.project and other.project and self.project != other.project:
            return False
        if a in _PROJECT_EXCLUSIVE or b in _PROJECT_EXCLUSIVE:
            return True
        if self.kind == other.kind and (self.exclusive or other.exclusive):
            return True
        return (any(a in group and b in group for group in _GROUPS)
                or any((a in left and b in right) or (b in left and a in right)
                       for left, right in _DEPENDENCIES))
