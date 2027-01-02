# PyInstaller 打包配置：renpy-translator (onedir)
# 用法: .venv/Scripts/pyinstaller renpy-translator.spec --noconfirm
#
# 布局：
#   dist/renpy-translator/renpy-translator.exe   入口（GUI 默认）
#   dist/renpy-translator/_internal/            解释器 + 依赖 + src/ + web/dist
#   <exe 目录>/projects|config|logs|data|exports|fonts|tools   用户数据（RT_HOME，运行时生成/自带）
#
# 惰性加载清单（运行期首次使用才初始化，静态分析/普通冒烟覆盖不到，
# 由 CI 的 /api/health/deep 深度冒烟验证；改动依赖收集时同步核对）：
#   - openai            首次翻译请求才建 client（httpx/anyio 后端随其拉入）
#   - tiktoken          get_encoding('cl100k_base') 首次计数才加载编码表，
#                       依赖 tiktoken_ext 命名空间包（下方 collect_all 收集）
#   - PIL / pillow      图标与图片处理按需导入
#   - pystray           托盘模式才导入（server 模式不加载）
#   - webview(pywebview) 桌面窗口模式才导入（平台后端见 hiddenimports）
#   - openpyxl / python-docx  文本导出首次使用才导入；python-docx 依赖包内
#                       docx/templates/default.docx 数据文件（静态分析收集不到，
#                       下方 collect_all 整体收集），漏收则 Document() 冻结后必崩

from PyInstaller.utils.hooks import collect_all, collect_submodules
from pathlib import Path
import sys

block_cipher = None

datas = [('src', 'src'), ('web/dist', 'web/dist'),
         ('installer/icon.png', 'assets'),
         # 版本号来源：冻结态 /api/health 与更新检查从 _MEIPASS 读它
         ('pyproject.toml', '.')]
# tiktoken 的编码表（cl100k_base 等）在命名空间包 tiktoken_ext 里，
# 由 pkgutil.iter_modules 动态发现 importlib 导入，静态分析追踪不到，
# 冻结后 "Plugins found: []"。整体收集 tiktoken_ext 即可（它随 tiktoken
# wheel 分发，没有独立的 dist 元数据，不要 copy_metadata）。
binaries = []
hiddenimports = [
    'anyio._backends._asyncio',
    'uvicorn.lifespan.on',
    'tiktoken_ext.openai_public',
    'webview.platforms.gtk' if sys.platform.startswith('linux') else
    'webview.platforms.cocoa' if sys.platform == 'darwin' else
    'webview.platforms.winforms',
]
if sys.platform == 'win32':
    hiddenimports.append('uvicorn.protocols.http.httptools_impl')
elif sys.platform.startswith('linux'):
    # pystray 和 pywebview 动态选择通知与浏览器后端。WebKit 及辅助进程来自系统。
    import gi
    gi.require_version('GIRepository', '2.0')
    from gi.repository import GIRepository
    repo = GIRepository.Repository.get_default()
    for namespace, version in [('DBus', '1.0'), ('Soup', '3.0'),
                               ('JavaScriptCore', '4.1'), ('WebKit2', '4.1')]:
        gi.require_version(namespace, version)
        repo.require(namespace, version, 0)
        datas.append((repo.get_typelib_path(namespace), 'gi_typelibs'))

# pythonnet/clr_loader 仅 Windows（pywebview winforms 后端）；
# tiktoken/pystray/pillow/anthropic 的动态部分整体收集
for pkg in (['pythonnet', 'clr_loader'] if sys.platform == 'win32' else []) \
        + ['tiktoken', 'tiktoken_ext', 'pystray', 'PIL', 'docx', 'anthropic']:
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

if sys.platform == 'darwin':
    # pywebview cocoa 后端（pyobjc）
    hiddenimports += ['objc', 'Foundation', 'AppKit', 'WebKit',
                      'PyObjCTools', 'security']

hiddenimports += collect_submodules('webview')
hiddenimports += collect_submodules('uvicorn')
# MCP SDK（/mcp 接入层）：只收服务端相关子模块。
# 不可 collect 全量——mcp.cli 会 import typer（mcp[cli] 可选依赖），
# 冻结环境没装，PyInstaller 自省直接炸（v0.5.0 首打包即踩）
hiddenimports += collect_submodules(
    'mcp',
    filter=lambda n: not n.startswith('mcp.cli'),
)
hiddenimports += collect_submodules('mcp_types')

a = Analysis(
    ['run.py'],
    pathex=['src'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'pytest_asyncio', 'nicegui'],
    cipher=block_cipher,
    noarchive=False,
)

if sys.platform.startswith('linux'):
    # 22.04 的旧库不能抢在宿主 WebKit、GIO、libsoup 与 libsecret 的依赖之前加载。
    system_libs = ('libglib-2.0.so.', 'libgobject-2.0.so.', 'libgmodule-2.0.so.',
                   'libgio-2.0.so.', 'libgthread-2.0.so.', 'libstdc++.so.', 'libgcc_s.so.',
                   'libmount.so.', 'libblkid.so.', 'libsystemd.so.', 'libselinux.so.',
                   'libcap.so.', 'libpcre2-8.so.', 'liblz4.so.', 'libzstd.so.',
                   'libfontconfig.so.', 'libfreetype.so.', 'libgnutls.so.', 'libnettle.so.',
                   'libhogweed.so.', 'libgmp.so.', 'libp11-kit.so.', 'libtasn1.so.',
                   'libbrotlidec.so.', 'libbrotlicommon.so.', 'libbrotlienc.so.')
    a.binaries = [item for item in a.binaries if not Path(item[0]).name.startswith(system_libs)]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='renpy-translator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # 无控制台窗口：默认托盘模式，日志写 logs/
    icon='installer/icon.icns' if sys.platform == 'darwin'
         else 'installer/icon.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='renpy-translator',
)

# macOS：打成 .app 捆绑包（分发用 DMG 封装）
if sys.platform == 'darwin':
    app_bundle = BUNDLE(
        coll,
        name="RenPyTranslator.app",
        icon=None,
        bundle_identifier='dev.yschdxm.renpy-translator',
        info_plist={
            'CFBundleName': "Ren'Py 翻译工具",
            'CFBundleDisplayName': "Ren'Py 翻译工具",
            'NSHighResolutionCapable': True,
        },
    )
