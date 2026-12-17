# -*- coding: utf-8 -*-
"""生成应用图标：installer/icon.png (512) + installer/icon.ico (多尺寸) + web favicon

源文件为 .github/assets/logo.png（由 .github/assets/logo.svg 导出）。
用法: python installer/make_icon.py
"""
import shutil
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
ROOT = HERE.parent
SRC_LOGO = ROOT / '.github' / 'assets' / 'logo.png'
PNG = HERE / 'icon.png'
ICO = HERE / 'icon.ico'
FAVICON = ROOT / 'web' / 'public' / 'favicon.ico'


def main():
    if not SRC_LOGO.exists():
        raise FileNotFoundError(f'缺少源图标文件: {SRC_LOGO}')

    img = Image.open(SRC_LOGO).convert('RGBA')
    if img.size != (512, 512):
        img = img.resize((512, 512), Image.Resampling.LANCZOS)

    img.save(PNG, optimize=True)
    # Windows .ico（exe 图标/安装向导/桌面快捷方式）：多尺寸合一
    img.save(ICO, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    # 浏览器标签栏 favicon（web/public 会被 Vite 拷进 dist 根）
    FAVICON.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ICO, FAVICON)
    print(f'written: {PNG}, {ICO}, {FAVICON}')


if __name__ == '__main__':
    main()
