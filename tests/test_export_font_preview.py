"""导出预检通过真实应用、项目元数据及字体端点工作。"""
import json
import pickle
import struct
from urllib.parse import urljoin, urlsplit
import zlib

from PIL import ImageFont

from live_app import running_project
from server.api.export_fonts import EXPORT_FONT_SAMPLES
from services.game_export import GameExporter
from services.game_fonts import ENGINE_FONTS, detect_game_fonts
from services.translation_targets import TARGETS, save_target


def _font_collection(face: bytes) -> bytes:
    """Wrap the bundled TrueType face in a one-face TTC fixture."""
    header = struct.pack('>4sIII', b'ttcf', 0x00010000, 1, 16)
    tables, = struct.unpack_from('>H', face, 4)
    collection = bytearray(header + face)
    for table in range(tables):
        entry_offset = len(header) + 12 + 16 * table + 8
        offset, = struct.unpack_from('>I', collection, entry_offset)
        struct.pack_into('>I', collection, entry_offset, offset + len(header))
    return bytes(collection)


def test_export_font_samples_cover_every_supported_target():
    assert len(EXPORT_FONT_SAMPLES) == 41
    assert EXPORT_FONT_SAMPLES.keys() == TARGETS.keys()
    assert all(sample.strip() for sample in EXPORT_FONT_SAMPLES.values())


def test_export_font_detection_lists_data_only_rpa_indexes(tmp_path):
    game = tmp_path / 'game'
    game.mkdir()
    header = b'RPA-3.0 0000000000000022 00000000\n'
    assert len(header) == 0x22
    valid_index = pickle.dumps({b'fonts/Packed.ttf': [(1, 2, b'x')]}, protocol=2)
    object_index = pickle.dumps({'fonts/Invalid.ttf': str}, protocol=2)
    (game / 'valid.rpa').write_bytes(header + zlib.compress(valid_index))
    (game / 'object.rpa').write_bytes(header + zlib.compress(object_index))

    assert [f.id for f in detect_game_fonts(tmp_path) if f.source == 'rpa'] == [
        'rpa:valid.rpa:fonts/Packed.ttf',
    ]


async def test_export_preview_tracks_current_mapping_and_font_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr('rt_home.exe_dir', lambda: tmp_path / 'app')
    fonts = tmp_path / 'fonts'
    fonts.mkdir()
    latin = ImageFont.load_default().font_bytes
    first = fonts / 'A-first.ttf'
    selected = fonts / 'B 日本語.ttc'
    # 不使用操作系统或用户字体。字体字节是 Pillow 随库提供的测试输入。
    first.write_bytes(latin)
    collection = _font_collection(latin)
    selected.write_bytes(collection)

    async with running_project(tmp_path) as (client, state):
        async def preview():
            data = (await client.get(client.project + '/export/info')).raise_for_status().json()
            return data['target'], data['font_preview']

        def exported_font_map():
            game_root = tmp_path / 'exports' / 'fixture'
            tl = game_root / 'game' / 'tl' / 'japanese'
            tl.mkdir(parents=True)
            exporter = GameExporter(state.project_manager, state.db, state.logger)
            exporter._add_chinese_font(game_root, lambda _: None, [first, selected])
            return (tl / 'font_override.rpy').read_text(encoding='utf-8')

        target, legacy = await preview()
        assert target['locale'] == 'zh-Hans'
        assert legacy['name'] == first.name
        assert legacy['coverage'] == 'missing'
        assert '天' in legacy['missing_chars']

        await state.db_call(save_target, state.db, TARGETS['ja'])
        await state.db_call(state.db.set_meta, 'font_default', selected.name)
        target, configured = await preview()
        assert target['locale'] == 'ja'
        assert configured['name'] == selected.name
        script = await state.run_sync(exported_font_map)
        assert r'(u"fonts/B \u65e5\u672c\u8a9e.ttc", False, False)' in script
        assert configured['available'] is False
        assert configured['coverage'] == 'missing'
        assert 'こ' in configured['missing_chars']

        for url in (configured['src'], configured['fallback_src']):
            assert not urlsplit(url).netloc
            assert url.startswith('/api/' + client.project + '/export/font/')
            assert str(fonts) not in url
        font_url = urljoin(str(client.base_url), configured['src'])
        image_url = urljoin(str(client.base_url), configured['fallback_src'])
        font = (await client.get(font_url)).raise_for_status()
        assert font.headers['content-type'] == 'font/collection'
        assert font.content == collection
        png = (await client.get(image_url)).raise_for_status()
        assert png.headers['content-type'] == 'image/png'
        assert png.content.startswith(b'\x89PNG\r\n\x1a\n')
        assert png.headers['cache-control'] == 'no-store'
        english_png = (await client.get(f'{image_url}&text=Hello')).raise_for_status()
        assert english_png.content.startswith(b'\x89PNG\r\n\x1a\n')
        assert english_png.content != png.content

        selected.write_bytes(collection + b'changed')
        _, refreshed = await preview()
        refreshed_url = urljoin(str(client.base_url), refreshed['src'])
        assert refreshed_url != font_url
        assert (await client.get(font_url)).status_code == 404
        assert (await client.get(refreshed_url)).raise_for_status().content == collection + b'changed'
        (await client.delete(client.project)).raise_for_status()
        assert (await client.get(refreshed_url)).status_code == 409


async def test_export_preview_rejects_unmapped_paths_and_reports_unreadable_fonts(
    tmp_path, monkeypatch,
):
    monkeypatch.setattr('rt_home.exe_dir', lambda: tmp_path / 'app')
    fonts = tmp_path / 'fonts'
    fonts.mkdir()
    latin = ImageFont.load_default().font_bytes
    selected = fonts / 'A.ttf'
    selected.write_bytes(latin)
    (fonts / 'Unmapped.ttf').write_bytes(latin)

    async with running_project(tmp_path) as (client, state):
        async def preview():
            return (await client.get(client.project + '/export/info')).raise_for_status().json()['font_preview']

        initial = await preview()
        initial_url = urljoin(str(client.base_url), initial['src'])
        for key, value in (('project=sample', 'project=another'), ('name=A.ttf', 'name=Unmapped.ttf'),
                           ('name=A.ttf', 'name=..%2FUnmapped.ttf')):
            response = await client.get(initial_url.replace(key, value))
            assert response.status_code == 404
            assert response.json()['error']['code'] == 'FONT_NOT_FOUND'

        await state.db_call(state.db.set_meta, 'font_replacements', json.dumps({
            f'engine:{font}': 'Unmapped.ttf' for font in ENGINE_FONTS
        }))
        await state.db_call(save_target, state.db, TARGETS['en'])
        customized = await preview()
        assert customized['name'] == 'Unmapped.ttf'
        assert customized['coverage'] == 'covered'
        assert customized['missing_chars'] == []
        customized_url = urljoin(str(client.base_url), customized['src'])
        assert (await client.get(initial_url)).status_code == 404
        assert (await client.get(customized_url)).raise_for_status().content == latin

        await state.db_call(state.db.set_meta, 'font_replacements', json.dumps({
            f'engine:{font}': None for font in ENGINE_FONTS
        }))
        assert await preview() is None
        assert (await client.get(customized_url)).status_code == 404

        await state.db_call(state.db.set_meta, 'font_replacements', 'null')
        selected.write_bytes(b'invalid font')
        unreadable = await preview()
        assert unreadable['name'] == 'A.ttf'
        assert unreadable['coverage'] == 'unknown'
        assert unreadable['src'] is None

        selected.unlink()
        await state.db_call(state.db.set_meta, 'font_default', 'Missing.ttf')
        assert (await preview())['name'] == 'Unmapped.ttf'
        (fonts / 'Unmapped.ttf').unlink()
        assert await preview() is None
