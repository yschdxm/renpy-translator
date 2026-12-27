"""Read the runtime version shipped by RAPT without running any packaged code."""
import gzip
import io
import re
import tarfile
import zlib

MARKER = '.rt-android-version'
_MAX_PRIVATE = 64 << 20
_VERSION = rb'([78]\.\d{1,3}\.\d{1,3})\.\d{4,12}'


def _version(name, data):
    if name.endswith('.py'):
        match = re.search(rb'''(?m)^version\s*=\s*['"]''' + _VERSION + rb'''['"]''', data)
        return match[1].decode('ascii') if match else None
    # CPython short ASCII constants have a one-byte length. Never unmarshal a game pyc.
    if data[2:4] == b'\r\n':
        for match in re.finditer(rb'[z\xfa](.)' + _VERSION, data[16:], re.DOTALL):
            if match[1][0] == len(match[0]) - 2:
                return match[2].decode('ascii')
    return None


def apk_runtime(apk, check):
    """The private archive is optional. Unknown layouts retain the script version fallback."""
    name = 'assets/private.mp3'
    if name not in apk.namelist() or apk.getinfo(name).file_size > 32 << 20:
        return None
    try:
        buf = io.BytesIO()
        with apk.open(name) as src, gzip.GzipFile(fileobj=src) as gz:
            while chunk := gz.read(1 << 20):
                check()
                if buf.tell() + len(chunk) > _MAX_PRIVATE:
                    return None
                buf.write(chunk)
        buf.seek(0)
        with tarfile.open(fileobj=buf, mode='r:') as archive:
            for index, entry in enumerate(archive):
                check()
                if index >= 20000:
                    break
                path = entry.name.removeprefix('./')
                if (path in ('renpy/vc_version.pyc', 'renpy/vc_version.py')
                        and entry.isfile() and not entry.issparse() and 0 < entry.size <= 65536):
                    with archive.extractfile(entry) as stream:
                        version = _version(path, stream.read())
                    if version:
                        return version
    except (gzip.BadGzipFile, EOFError, zlib.error, tarfile.TarError):
        pass
    return None


def detected_runtime(base):
    path = base / MARKER
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 12:
            return None
        version = path.read_bytes()
    except OSError:
        return None
    if re.fullmatch(rb'[78]\.\d{1,3}\.\d{1,3}', version):
        return tuple(map(int, version.split(b'.')))
    return None
