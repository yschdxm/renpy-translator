"""建项、更新、修复共用的译本发现、确认和工作副本处理。"""
from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, field, replace
from pathlib import Path
from uuid import uuid4

from services.translation_targets import Target, checked_identifier, classify_identifier, infer_locale
from tl_parser import (
    _IMPORT_MARKER, _NEW_RE, _OLD_RE, _dialogue_pairs, _split_top_level_blocks,
    translation_alias_edits,
)

_AUTO = {'exact', 'alias'}
_MAPPING = 'translation_import_mappings'


@dataclass
class Candidate:
    folder: Path
    layer: str
    kind: str
    total: int = 0
    translated: int | None = 0
    preview: list[str] = field(default_factory=list)
    ambiguous: bool = False

    @property
    def key(self):
        return (self.folder.name, self.layer)

    def sample(self, original, text):
        self.total += 1
        if original is None and text:
            self.translated = None  # 发行版可能把原文直接填在译文栏，又删除了原文注释。
        if text and text != original:
            if self.translated is not None:
                self.translated += 1
            if len(self.preview) < 3:
                self.preview.append(text[:120])

    def add(self, block):
        if block['block_type'] == 'dialogue':
            anchored = False
            for _, anchor, text in _dialogue_pairs(block['lines']):
                if anchor:
                    anchored = True
                elif anchored and text:
                    self.ambiguous = True
                self.sample(anchor[1] if anchor else None, text)
            return
        if block['block_type'] != 'strings':
            return
        original = None
        for raw in block['lines']:
            if match := _OLD_RE.match(raw):
                original = match[1]
            elif original is not None and (match := _NEW_RE.match(raw)):
                self.sample(original, match[1])
                original = None


@dataclass
class Inventory:
    folders: list[Path] = field(default_factory=list)
    rows: list[Candidate] = field(default_factory=list)
    other: set[str] = field(default_factory=set)
    count: int = 0
    can_delete: bool = True

    def choices(self, remembered):
        return {str(i): dict(id=str(i), folder=r.folder.name, layer=r.layer, kind=r.kind,
                             total=r.total, translated=r.translated, preview=r.preview,
                             remembered=r.key in remembered, selected=r.kind in _AUTO or r.key in remembered)
                for i, r in enumerate(self.rows)}


def discover(work: Path, target: Target) -> Inventory:
    """按目录和脚本中的真实声明分别建索引。未知译本不能凭目录获得删除权限。"""
    result = Inventory()
    root = work / 'game/tl'
    if not root.is_dir():
        return result
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.name == 'None':
            continue
        paths = sorted(folder.rglob('*.rpy'))
        bytecode = list(folder.rglob('*.rpyc'))
        if not paths and not bytecode:
            continue
        by_layer = {}
        safe = classify_identifier(folder.name, target) in _AUTO
        for path in paths:
            lines = path.read_text(encoding='utf-8-sig').splitlines()
            blocks = _split_top_level_blocks(lines)
            for block in blocks:
                layer = block['tl_language']
                if layer == 'None':
                    safe = False
                    continue
                if layer not in by_layer:
                    by_layer[layer] = Candidate(folder, layer, classify_identifier(layer, target))
                by_layer[layer].add(block)
            if not blocks or sum(bool(re.match(r'^\s*translate\s+', line)) for line in lines) != len(blocks):
                safe = False
        rows = [r for r in by_layer.values() if r.kind != 'foreign']
        if not rows and classify_identifier(folder.name, target) not in _AUTO:
            continue
        result.count += len(paths) + len(bytecode)
        result.folders.append(folder)
        result.rows.extend(rows)
        result.other.update(r.layer for r in by_layer.values() if r.kind not in _AUTO)
        if (not safe or not rows or result.other
                or any(not p.with_suffix('.rpy').is_file() for p in bytecode)):
            result.can_delete = False
    result.rows.sort(key=lambda r: (r.kind != 'exact', r.kind != 'alias', r.folder.name != r.layer, r.key))
    return result


def _write(path, data):
    path.write_bytes(data)
    # 重新编译修改过的译本，不让导出还原旧字节码。
    path.with_suffix('.rpyc').unlink(missing_ok=True)
    path.with_suffix('.rpyc.orig').unlink(missing_ok=True)


def _transfer(folder, destination, layer, index, incoming):
    """跨目录只迁移选中的声明。不同译本可以有同名文件，保留未选脚本和资源。"""
    for path in sorted(folder.rglob('*.rpy')):
        raw = path.read_bytes()
        lines = raw.decode('utf-8-sig').splitlines(keepends=True)
        moved = []
        for block in _split_top_level_blocks(lines):
            if block['tl_language'] != layer:
                continue
            start = block['start_idx']
            end = start + 1 + len(block['lines'])
            # 同一脚本标识可能分布在多个目录，先分开再按顺序补空。
            if incoming != layer:
                token = lines[start].index(layer, len('translate'))
                lines[start] = lines[start][:token] + incoming + lines[start][token + len(layer):]
            first = block['location_idx']
            moved.extend(lines[first:end])
            lines[first:end] = [''] * (end - first)
        if not moved:
            continue
        to = destination / f'rt_import_{index}' / path.relative_to(folder)
        to.parent.mkdir(parents=True, exist_ok=True)
        encoding = 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
        newline = '\r\n' if moved[0].endswith('\r\n') else '\n'
        with to.open('xb') as output:
            output.write((_IMPORT_MARKER + newline + ''.join(moved)).encode(encoding))
        _write(path, ''.join(lines).encode(encoding))


def _native_target(target, chosen, creating):
    # 新项目尽量沿用游戏已有语言按钮、图片和字体的标识。更新固定使用原项目的写入标识。
    if creating and chosen:
        first = chosen[0]
        if (first.layer == first.folder.name and infer_locale(first.layer) == target.locale
                and first.kind != 'unknown'):
            try:
                name = checked_identifier(first.layer)
            except ValueError:
                return target
            return replace(target, layer=name, directory=name)
    return target


def _apply(work, target, inventory, chosen, creating, conflicts=None):
    target = _native_target(target, chosen, creating)
    dest = work / 'game/tl' / target.directory
    # 未选中的同名声明仍会被 SDK 当成当前译本，在副本中保留为非活动译本。
    for row in inventory.rows:
        if row.layer == target.layer and row not in chosen:
            inactive = 'rt_preserved_' + uuid4().hex
            for path, data in translation_alias_edits(row.folder, inactive, row.layer, mixed=False):
                _write(path, data)

    folder = chosen[0].folder
    if (len(inventory.folders) == 1 and not dest.exists()
            and classify_identifier(folder.name, target) in _AUTO
            and (inventory.can_delete or any(r.layer == target.layer for r in chosen))):
        folder.rename(dest)
        layers = [row.layer for row in chosen]
    else:
        dest.mkdir(exist_ok=True)
        local = {r.layer for r in inventory.rows if r.folder.samefile(dest)}
        layers = [r.layer for r in chosen if r.folder.samefile(dest)]
        for i, row in enumerate(chosen):
            if row.folder.samefile(dest):
                continue
            incoming = row.layer
            if incoming in local or incoming in layers:
                incoming = 'rt_import_' + uuid4().hex
            _transfer(row.folder, dest, row.layer, i, incoming)
            layers.append(incoming)

    # 始终先使用目标译文，随后按稳定顺序用其他译本补空。
    mixed = target.layer in layers
    for alias in layers:
        if alias != target.layer:
            for path, updated in translation_alias_edits(dest, target.layer, alias, mixed=mixed, conflicts=conflicts):
                _write(path, updated)
            mixed = True
    return target


def _remove(work, target, inventory):
    # 等待确认时文件可能改变，删除前再次核对所有目录和归属。
    current = discover(work, target)
    if not current.can_delete or current != inventory:
        raise ValueError('游戏副本中的译本已变化，请重新核对后再删除')
    for folder in current.folders:
        shutil.rmtree(folder)


def _remembered(db):
    saved = db.get_meta(_MAPPING) if db is not None and hasattr(db, 'get_meta') else ''
    if not isinstance(saved, str) or not saved:
        return set()
    try:
        items = json.loads(saved)
    except ValueError:
        return set()
    return {tuple(pair) for pair in items if isinstance(pair, list) and len(pair) == 2
            and all(isinstance(v, str) for v in pair)} if isinstance(items, list) else set()


async def prepare_target_files(run, game_work_dir, target, confirm, progress, message, *, db=None, creating=False):
    """返回实际 SDK 目标，取消时返回 None。用户答案只能引用服务端本次列出的候选。"""
    inv = await run(discover, game_work_dir, target)
    if not inv.count:
        return target
    if confirm is None:
        raise RuntimeError('检测到目标语言译本但未提供确认回调')
    progress(.50, message)
    single = len(inv.rows) == 1 and inv.can_delete
    remembered = await run(_remembered, db)
    options = inv.choices(remembered)
    if single:
        answer = await confirm(inv.count)
    else:
        answer = await confirm(inv.count, target_layer=target.layer, other_layers=sorted(inv.other),
                               has_target=any(r.kind in _AUTO for r in inv.rows),
                               target_name=target.native, candidates=list(options.values()), can_delete=inv.can_delete)
    action = answer.get('action') if isinstance(answer, dict) else answer
    if action is True and single:
        action = 'delete'  # 旧的单译本回调
    if action == 'delete' and inv.can_delete:
        if not single:
            ids = answer.get('selected') if isinstance(answer, dict) else None
            if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids) or sorted(ids) != sorted(options):
                return None
        await run(_remove, game_work_dir, target, inv)
        return target
    if action == 'skip' and not any(r.kind in _AUTO for r in inv.rows):
        if remembered:
            remaining = remembered - {r.key for r in inv.rows}
            await run(db.set_meta, _MAPPING, json.dumps(sorted(remaining), ensure_ascii=False))
        return target
    if action != 'keep':
        return None
    chosen = [r for r in inv.rows if r.kind in _AUTO]
    if isinstance(answer, dict) and 'selected' in answer:
        ids = answer['selected']
        if (not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i in options for i in ids)
                or len(set(ids)) != len(ids)):
            return None
        chosen = [r for i, r in enumerate(inv.rows) if str(i) in ids]
    if not chosen:
        return target
    if any(row.ambiguous for row in chosen):
        progress(.50, '部分对白的原文与译文数量不一致，已保留未匹配的译文，请核对译本')
    conflicts = set()
    result = await run(_apply, game_work_dir, target, inv, chosen, creating, conflicts)
    if conflicts:
        progress(.50, f'有 {len(conflicts)} 个同名对白块的原文或语句无法核对，已保留其他译本供复核')
    custom = {row.key for row in chosen if row.kind not in _AUTO}
    if db is not None and (custom or remembered):
        mapped = (remembered - {r.key for r in inv.rows}) | custom
        await run(db.set_meta, _MAPPING, json.dumps(sorted(mapped), ensure_ascii=False))
    return result
