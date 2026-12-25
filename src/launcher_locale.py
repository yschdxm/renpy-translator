"""服务启动前的语言选择与本地页面。不得依赖 Web 应用或触发数据库升级。"""
from contextlib import closing
from html import escape
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

_DIR = Path(__file__).parent
MESSAGES = json.loads((_DIR / 'startup_messages.json').read_text('utf8'))


def _match_locale(tag: str) -> str:
    """把桌面语言标签映射到翻译目标目录。中文显式文字系统优先于地区。"""
    base = tag.strip().lower().split('.')[0].split('@')[0]
    language, *parts = base.replace('_', '-').split('-')
    if language == 'zh':
        if 'hans' in parts or 'chs' in parts:
            return 'zh-Hans'
        if {'hant', 'cht', 'tw', 'hk', 'mo'}.intersection(parts):
            return 'zh-Hant'
        return 'zh-Hans'
    aliases = {'nb': 'no', 'nn': 'no', 'iw': 'he', 'in': 'id', 'tl': 'fil'}
    code = aliases.get(language, language)
    return code if code in MESSAGES else 'en'


def _desktop_language() -> str:
    if sys.platform == 'win32':
        import ctypes
        import locale

        # 用户显示语言可能与日期、数字使用的区域格式不同。
        kernel = ctypes.windll.kernel32
        lang_id = kernel.GetUserDefaultUILanguage()
        name = ctypes.create_unicode_buffer(85)  # LOCALE_NAME_MAX_LENGTH
        if kernel.LCIDToLocaleName(lang_id, name, len(name), 0):
            return name.value
        return locale.windows_locale.get(lang_id, '')
    if sys.platform == 'darwin':
        languages = subprocess.check_output(
            ['/usr/bin/defaults', 'read', '-g', 'AppleLanguages'],
            stderr=subprocess.DEVNULL, encoding='utf-8', timeout=2)
        match = re.search(r'[a-zA-Z][a-zA-Z_-]*', languages)
        return match[0] if match else ''
    return (os.getenv('LANGUAGE', '').split(':')[0] or os.getenv('LC_ALL')
            or os.getenv('LC_MESSAGES') or os.getenv('LANG', ''))


def system_locale() -> str:
    try:
        return _match_locale(_desktop_language())
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return 'en'


def startup_locale(home: Path) -> str:
    """在服务可能未启动时只读已有偏好。新用户和不可读的库跟随系统。"""
    path = home / 'data' / 'app.db'
    if path.is_file():
        try:
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=0.2)) as conn:
                row = conn.execute("SELECT value FROM settings WHERE key='project_defaults'").fetchone()
                prefs = json.loads(row[0]) if row else {}
                code = prefs.get('ui_locale') if isinstance(prefs, dict) else None
                if isinstance(code, str) and code in MESSAGES:
                    return code
        except (OSError, ValueError, TypeError, sqlite3.Error):
            pass
    return system_locale()


def startup_messages(home: Path) -> dict[str, str]:
    return MESSAGES[startup_locale(home)]


def _attributes(code: str) -> str:
    direction = 'rtl' if code in ('ar', 'fa', 'he', 'ur') else 'ltr'
    return f'lang="{code}" dir="{direction}"'


def startup_html(code: str) -> str:
    text = MESSAGES[code]
    return ((_DIR / 'startup.html').read_text('utf8')
            .replace('{{attributes}}', _attributes(code))
            .replace("{{title}}", escape(text['title'], quote=False))
            .replace('{{loading}}', escape(text['loading'], quote=False)))


def service_error(code: str, key: str, port: int, log: str) -> str:
    text = MESSAGES[code]
    return f'{text[key].format(port=port)} {text["log"]}: {log}'


def failure_html(code: str, reason: str, log: str, url: str = '') -> str:
    text = MESSAGES[code]
    return (f'<html {_attributes(code)}><meta charset="utf-8">'
            '<body style="background:#101014;color:#eee;font:16px system-ui;padding:8%">'
            f'<h2>{escape(text["failed"])}</h2><p><bdi>{escape(reason)}</bdi></p>'
            f'<p>{escape(text["log"])}: <bdi>server.log · {escape(log)}</bdi></p>'
            f'<p>{escape(text["hint"])}: <bdi>{escape(url)}</bdi></p></body></html>')
