"""Bounded readers for the subset of Android binary XML and bundletool used by import."""
from collections import defaultdict
from struct import error, unpack_from
from xml.etree import ElementTree


def _strings(data, start, size, header):
    count, _, flags, offset = unpack_from('<4I', data, start + 8)
    if count > 65536 or header + count * 4 > size:
        raise ValueError('Manifest 字符串表过大')
    remaining = 8 << 20
    for index in range(count):
        pos = start + offset + unpack_from('<I', data, start + header + index * 4)[0]
        if flags & 256:
            pos += 2 if data[pos] & 128 else 1
            length = data[pos]
            pos += 1
            if length & 128:
                length = ((length & 127) << 8) + data[pos]
                pos += 1
            encoding = 'utf8'
        else:
            length = unpack_from('<H', data, pos)[0]
            pos += 2
            if length & 32768:
                length = ((length & 32767) << 16) + unpack_from('<H', data, pos)[0]
                pos += 2
            length *= 2
            encoding = 'utf-16-le'
        remaining -= length
        if remaining < 0 or pos + length > start + size:
            raise ValueError('Manifest 字符串越界')
        yield data[pos:pos + length].decode(encoding)


def _tags(data):
    if data.lstrip().startswith(b'<'):
        if b'<!' in data:
            raise ValueError('Manifest 不允许外部声明')
        for node in ElementTree.fromstring(data).iter():
            yield node.tag, {k.split('}')[-1]: v for k, v in node.attrib.items()}
        return
    kind, start, end = unpack_from('<HHI', data)
    if kind != 3 or start != 8 or end != len(data):
        raise ValueError('AndroidManifest.xml 格式不受支持')
    pool = []
    while start < end:
        kind, header, size = unpack_from('<HHI', data, start)
        if header < 8 or size < header or start + size > end:
            raise ValueError('Manifest 块损坏')
        if kind == 1:
            pool = list(_strings(data, start, size, header))
        elif kind == 0x102:
            ext = start + header
            name, offset, stride, count = unpack_from('<IHHH', data, ext + 4)
            if stride < 20 or header + offset + stride * count > size:
                raise ValueError('Manifest 属性损坏')
            attrs = {}
            for i in range(count):
                key, raw, _, _, typ, value = unpack_from('<IIHBBI', data, ext + offset + stride * i + 4)
                attrs[pool[key]] = (pool[raw] if raw != 0xffffffff else
                                    pool[value] if typ == 3 else str(value))
            yield pool[name], attrs
        start += size


def manifest(data):
    try:
        tags = iter(_tags(data))
        tag, attrs = next(tags)
        if tag != 'manifest' or not attrs.get('package') or not attrs.get('versionCode'):
            raise ValueError('APK 缺少应用标识或版本')
        attrs['requires'] = {a['name'] for t, a in tags if t == 'uses-split'}
        return attrs
    except (IndexError, KeyError, error, StopIteration, ElementTree.ParseError) as exc:
        raise ValueError('AndroidManifest.xml 损坏') from exc


def _fields(data):
    """Length-delimited protobuf fields. Skip unknown scalars without recursion."""
    pos = 0

    def number():
        nonlocal pos
        n = 0
        for shift in range(0, 70, 7):
            if pos >= len(data):
                break
            b = data[pos]
            pos += 1
            n |= (b & 127) << shift
            if b < 128:
                return n
        raise ValueError('toc.pb 数字损坏')

    result = defaultdict(list)
    while pos < len(data):
        key = number()
        wire = key & 7
        if wire == 0:
            number()
        elif wire == 2:
            length = number()
            result[key >> 3].append(data[pos:pos + length])
            pos += length
        elif wire in (1, 5):
            pos += 8 if wire == 1 else 4
        else:
            raise ValueError('未知 toc.pb 字段类型')
        if pos > len(data):
            raise ValueError('toc.pb 不完整')
    return result


def bundle_paths(data):
    # bundletool commands.proto, BuildApksResult → Variant → ApkSet → ApkDescription
    toc = _fields(data)

    def items(groups):
        return [_fields(a) for group in groups for a in _fields(group)[2]]

    variants = [items(_fields(v)[2]) for v in toc[1]]
    split = [v for v in variants if any(3 in a for a in v)]
    choices = split or variants
    if len(choices) != 1 or not choices[0]:
        raise ValueError('APKS 变体不唯一，请选择同一套 APK')
    desc = choices[0] + (items(toc[3]) if split else [])
    if any(len(a[2]) != 1 for a in desc):
        raise ValueError('APKS 索引缺少路径')
    return {a[2][0].decode() for a in desc}, next(iter(toc[4]), b'').decode()
