"""场景合成器测试：真实图像、layeredimage、transform、立绘回退与候选帧排序。"""
from pathlib import Path

from PIL import Image, ImageDraw

from flow_parser import SceneOp
from scene_composer import (
    ImageResolver,
    _SceneState,
    _hex_rgb,
    _paste_cover,
    _paste_sprite_layers,
    _sprite_geometry,
    compose_scene,
    compose_scene_candidates,
    state_after,
    thumb_key,
)


def _img(path: Path, size=(200, 300), color=(180, 120, 80, 255), mode='RGBA'):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new(mode, size, color)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return path


def _make_rich_game(tmp_path: Path) -> Path:
    root = tmp_path / 'game'
    # 背景与分层图
    _img(root / 'images' / 'bg' / 'room.png', (640, 360), (90, 130, 180, 255))
    _img(root / 'images' / 'bg' / 'night.png', (640, 360), (5, 5, 8, 255))
    _img(root / 'images' / 'bg' / 'block_bg.png', (640, 360), (140, 160, 120, 255))
    _img(root / 'images' / 'sprites' / 'anna' / 'base.png', (200, 400), (200, 100, 100, 200))
    _img(root / 'images' / 'sprites' / 'anna' / 'smile.png', (200, 400), (240, 220, 100, 180))
    # 自动图像：下划线/拆分/ stem / cg 横图 / 黑名单目录
    _img(root / 'images' / 'q_1.webp', (200, 300), (100, 200, 100, 255))
    _img(root / 'images' / 'dir' / 'sub.png', (200, 300), (120, 100, 220, 255))
    _img(root / 'images' / 'cg' / 'maria_event.png', (640, 360), (200, 160, 120, 255))
    _img(root / 'images' / 'bg' / 'onlybg_scene.png', (640, 360), (80, 80, 120, 255))
    _img(root / 'images' / 'background_extra' / 'skipme.png', (640, 360), (80, 80, 120, 255))
    _img(root / 'gui' / 'frame.png', (100, 100), (255, 255, 255, 255))
    _img(root / 'images' / 'broken.png', (100, 100), (255, 0, 0, 255))
    (root / 'images' / 'broken.png').write_bytes(b'not-an-image')
    _img(root / 'images' / 'chars' / 'eileen_main.png', (220, 360), (150, 90, 200, 255))
    _img(root / 'images' / 'chars' / 'hero_alt.png', (220, 360), (90, 150, 200, 255))
    _img(root / 'images' / 'chars' / 'cherry.png', (220, 360), (210, 60, 110, 255))

    # 另一张叠层，尺寸不同触发 resize 分支
    _img(root / 'images' / 'sprites' / 'anna' / 'hat.png', (120, 240), (50, 50, 200, 160))

    (root / 'defs.rpy').write_text(
        'define config.screen_width = 1280\n'
        'define config.screen_height = 720\n'
        'define e = Character("Eileen", image="eileen_main")\n'
        'define dyn = Character("[c_hero_name]")\n'
        'define dem = Character("Demon Cherry")\n'
        'image bg solid_red = Solid("#f00")\n'
        'image bg solid_blue = Solid("#224488")\n'
        'image bg room = "bg/room.png"\n'
        'image bg block:\n'
        '    "images/bg/block_bg.png"\n'
        'layeredimage anna:\n'
        '    always:\n'
        '        "sprites/anna/base.png"\n'
        '    attribute smile:\n'
        '        "sprites/anna/smile.png"\n'
        '    attribute hat:\n'
        '        "sprites/anna/hat.png"\n'
        'layeredimage broken_li:\n'
        '    always:\n'
        '        "images/broken.png"\n'
        'transform custom_spot:\n'
        '    zoom 1.5\n'
        '    xzoom 0.8\n'
        '    yzoom 0.9\n'
        '    xpos 640\n'
        '    ypos 720\n'
        '    xanchor 100\n'
        '    yanchor 0.5\n'
        '    xcenter 500\n'
        '    ycenter 360\n'
        '    xoffset 12\n'
        '    yoffset -6\n'
        '    linear 0.5 xpos 100\n'
        'transform tail_end:\n'
        '    xalign 0.25\n'
        '    yalign 0.75\n'
        '    zoom 0.9\n'
        'transform empty_anim:\n'
        '    pause 1.0\n',
        encoding='utf-8',
    )
    return root


def test_resolver_indexes_explicit_layered_transforms_and_auto(tmp_path):
    root = _make_rich_game(tmp_path)
    r = ImageResolver(str(root))

    # 画面尺寸与自定义 transform（动画前停采、文件末尾块收尾）
    assert (r.screen_w, r.screen_h) == (1280, 720)
    assert r._transforms['custom_spot']['zoom'] == 1.5
    assert r._transforms['custom_spot']['xpos'] == 640.0
    assert r._transforms['tail_end']['xalign'] == 0.25
    assert 'empty_anim' not in r._transforms

    # 显式定义、Solid、块定义
    assert r._solids[('bg', 'solid_red')] == '#f00'
    assert r.resolve(['bg', 'room']).name == 'room.png'
    assert r.resolve(['bg', 'block']).name == 'block_bg.png'
    # gui 被排除出自动索引
    assert r.resolve(['frame']) is None
    # 空输入 / 不存在
    assert r.resolve([]) is None
    assert r.resolve(['no', 'such', 'img']) is None
    assert r.resolve_composite([]) == []
    assert r.resolve_composite(['no', 'such']) == []

    # 下划线合并与拆分、stem 解析
    assert r.resolve(['q', '1']).name == 'q_1.webp'
    assert r.resolve(['dir_sub']).name == 'sub.png'
    assert r.resolve(['sub']).name == 'sub.png'

    # layeredimage 最长前缀匹配 + always + attribute
    layers = r.resolve_composite(['anna', 'smile', 'hat'])
    assert [p.name for p in layers] == ['base.png', 'smile.png', 'hat.png']
    assert r.resolve_composite(['anna'])[0].name == 'base.png'


def test_avatar_resolution_portrait_cg_fallback_and_blacklist(tmp_path):
    root = _make_rich_game(tmp_path)
    r = ImageResolver(str(root))

    # Character(image=...) 显式竖幅命中
    assert r.resolve_char_sprite('e', 'Eileen').name == 'eileen_main.png'
    # 占位显示名 "[c_hero_name]" → stem "hero"
    assert r.resolve_char_sprite('h', '[c_hero_name]').name == 'hero_alt.png'
    # 多词显示名末词回退（"Demon Cherry" → cherry）
    assert r.resolve_char_sprite('d', 'Demon Cherry').name == 'cherry.png'
    # 无竖幅但 cg 目录有横图 → 回退 CG
    assert r.resolve_char_sprite('maria', 'Maria').name == 'maria_event.png'
    # 黑名单目录（bg / background_extra）不作立绘
    assert r.resolve_char_sprite('onlybg', 'Onlybg') is None
    assert r.resolve_char_sprite('skipme', 'Skipme') is None
    # 损坏图片读取失败时按竖幅放行（宁多勿漏）
    assert r._is_portrait(root / 'images' / 'broken.png') is True


def test_scene_state_geometry_paste_and_candidates(tmp_path):
    root = _make_rich_game(tmp_path)
    r = ImageResolver(str(root))

    # 未知 transform 回退启发式，自定义 transform 使用屏幕比例和像素偏移
    w, h, x, y = _sprite_geometry(r, ['unknown_tf'], 200, 400, 960, 540)
    assert h == round(540 * 0.96) and y == 540 - h
    gw, gh, gx, gy = _sprite_geometry(r, ['custom_spot'], 200, 400, 960, 540)
    assert gw > 0 and gh > 0 and isinstance(gx, int) and isinstance(gy, int)

    # _paste_sprite_layers 越界裁剪与空图层列表
    canvas = Image.new('RGBA', (200, 100), (0, 0, 0, 255))
    _paste_sprite_layers(canvas, [], (50, 50, 0, 0))
    _paste_sprite_layers(canvas, [Image.new('RGBA', (40, 40), (255, 0, 0, 255))],
                         (40, 40, -100, -100))  # 完全在画布外，不报错
    _paste_cover(canvas, Image.new('RGBA', (400, 100), (20, 40, 60, 255)))
    assert _hex_rgb('#f00') == (255, 0, 0)
    assert _hex_rgb('#224488') == (34, 68, 136)

    # 状态机：dynamic / 空 images / 未知 op 返回 False
    st = _SceneState()
    assert st.apply(SceneOp(1, 'scene', [], [])) is False
    assert st.apply(SceneOp(2, 'show', ['x'], [], dynamic=True)) is False
    assert st.apply(SceneOp(3, 'exec', ['x'], [])) is False
    assert st.apply(SceneOp(4, 'scene', ['bg', 'solid_red'], [])) is True
    assert st.apply(SceneOp(5, 'show', ['anna', 'smile'], ['left'])) is True
    assert st.apply(SceneOp(6, 'hide', ['anna'], [])) is True
    assert st.layers == {}

    # 无台词 + 多语句：补中间取态点；先暗后亮时亮帧排首
    ops = [
        SceneOp(1, 'scene', ['bg', 'night']),
        SceneOp(2, 'show', ['anna', 'smile', 'hat'], ['custom_spot']),
        SceneOp(3, 'scene', ['bg', 'solid_red']),
        SceneOp(4, 'scene', ['bg', 'room']),
        SceneOp(5, 'show', ['anna', 'hat'], ['tail_end']),
        SceneOp(6, 'scene', ['bg', 'night']),
    ]
    out_dir = tmp_path / 'out'
    names, fin = compose_scene_candidates(r, ops, 0, 0, str(out_dir), 'scene_a')
    assert names and names[0] == 'scene_a.webp'
    assert all((out_dir / n).exists() for n in names)
    assert fin.bg == ('bg', 'night')

    # 全暗场景按亮度降序排（stops=[1, 0] 各出 1 帧）
    dark_names, _ = compose_scene_candidates(
        r, [SceneOp(1, 'scene', ['bg', 'night'])], 1, 1, str(out_dir), 'all_dark')
    assert dark_names == ['all_dark.webp', 'all_dark_2.webp']

    # 损坏图层与无图场景返回 []
    bad_names, _ = compose_scene_candidates(
        r, [SceneOp(1, 'scene', ['broken_li']), SceneOp(2, 'show', ['missing'])],
        1, 2, str(out_dir), 'bad_only')
    assert bad_names == []

    # compose_scene 便捷包装：Solid 背景、分层背景成功写盘，无图返回 False
    target = out_dir / 'single.webp'
    assert compose_scene(r, ops[:4], 1, 4, str(target)) is True
    assert target.exists()
    solid_target = out_dir / 'solid_only.webp'
    assert compose_scene(r, [SceneOp(1, 'scene', ['bg', 'solid_red'])], 1, 1, str(solid_target)) is True
    assert solid_target.exists()
    layered_bg = out_dir / 'layered_bg.webp'
    assert compose_scene(r, [SceneOp(1, 'scene', ['anna', 'smile'])], 1, 1, str(layered_bg)) is True
    assert layered_bg.exists()
    assert compose_scene(r, [SceneOp(1, 'scene', ['missing'])], 1, 1, str(out_dir / 'nope.webp')) is False

    # thumb_key 随初始状态与 ops 变化；state_after 不渲染即可传播
    k1 = thumb_key(ops[:2], 1, 2, None)
    st_after = state_after(ops[:2], None)
    k2 = thumb_key(ops[:2], 1, 2, st_after)
    assert k1 != k2
    assert st_after.bg == ('bg', 'night')
