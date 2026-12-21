"""Case-sensitive NFC matching for known target spellings."""

from collections.abc import Iterator, Mapping

from .analyzer import check_target_span_boundary
from .unicode_text import build_nfc_view, scan_protected_spans


class _Node[T]:
    __slots__ = ('children', 'value')

    def __init__(self):
        self.children: dict[str, _Node[T]] = {}
        self.value: T | None = None


class TargetSpellingTrie[T]:
    """Find leftmost, longest valid matches from a mapping of NFC spellings."""

    def __init__(self, spellings: Mapping[str, T]):
        self._root = _Node[T]()
        for spelling, value in spellings.items():
            if not spelling:
                continue
            node = self._root
            for char in spelling:
                child = node.children.get(char)
                if child is None:
                    child = node.children[char] = _Node[T]()
                node = child
            node.value = value

    def __bool__(self) -> bool:
        return bool(self._root.children)

    def find(self, text: str) -> Iterator[tuple[int, int, T]]:
        if not text or not self:
            return
        protected = scan_protected_spans(text)
        remaining = iter(protected)
        region = next(remaining, None)
        view = build_nfc_view(text)
        nfc = view.nfc_text
        root = self._root.children
        pos = 0
        while pos < len(nfc):
            start = view.nfc_to_orig[pos]
            while region is not None and region[1] <= start:
                region = next(remaining, None)
            if region is not None and region[0] <= start:
                pos += 1
                continue
            node = root.get(nfc[pos])
            if node is None:
                pos += 1
                continue
            hits = []
            end = pos + 1
            while node is not None:
                if node.value is not None:
                    hits.append((end, node.value))
                if end == len(nfc):
                    break
                node = node.children.get(nfc[end])
                end += 1
            for end, value in reversed(hits):
                span = view.map_span(pos, end)
                if span is None or not check_target_span_boundary(
                    text, *span, protected_spans=protected, grapheme_bounds=view.orig_grapheme_bounds,
                ):
                    continue
                yield span[0], span[1], value
                pos = end
                break
            else:
                pos += 1
