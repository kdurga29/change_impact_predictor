"""Shared resource and path validation. Never extract imported archives to the host."""
import io
import re
import stat
import zipfile
from pathlib import PurePosixPath

LIMIT = 12 * 1024 * 1024
EXTENSIONS = {'.py', '.js', '.jsx', '.ts', '.tsx'}
SKIP = {'.git', '.venv', 'venv', 'node_modules', '__pycache__', 'dist', 'build'}


def safe_path(name):
    path = PurePosixPath(name)
    reserved = {'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$'}
    reserved.update(prefix + digit for prefix in ('COM', 'LPT') for digit in '123456789¹²³')
    if (not name or len(name) > 500 or '\\' in name or ':' in name
            or path.is_absolute() or '..' in path.parts or '\x00' in name
            or any(part in {'', '.'} or part.endswith(('.', ' ')) or part.split('.')[0].upper() in reserved
                   for part in name.split('/'))):
        raise ValueError('Unsafe source path.')
    return path


def validate(files):
    if not files or len(files) > 2000:
        raise ValueError('Provide between 1 and 2000 source files.')
    total = 0
    for name, source in files.items():
        path = safe_path(name)
        size = len(source.encode('utf-8'))
        total += size
        if path.suffix not in EXTENSIONS or size > 500_000 or total > 20 * 1024 * 1024:
            raise ValueError('Unsupported source or source limit exceeded.')


def unpack(raw):
    if len(raw) > LIMIT:
        raise ValueError('ZIP exceeds 12 MB.')
    out = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 8000:
            raise ValueError('Too many archive entries.')
        for entry in entries:
            path = safe_path(entry.filename.rstrip('/'))
            if entry.is_dir() or path.suffix not in EXTENSIONS or SKIP.intersection(path.parts):
                continue
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError('Archive links are not permitted.')
            if entry.flag_bits & 1:
                raise ValueError('Encrypted archives are not supported.')
            if entry.filename in out:
                raise ValueError('Duplicate archive source path.')
            if entry.file_size > 500_000:
                raise ValueError('Source file exceeds 500 KB.')
            total += entry.file_size
            if total > 20 * 1024 * 1024 or len(out) >= 2000:
                raise ValueError('Source limit exceeded.')
            out[str(path)] = archive.read(entry).decode('utf-8-sig')
    if not out:
        raise ValueError('No supported Python, JavaScript or TypeScript files found.')
    if all('/' in p for p in out) and len({p.split('/')[0] for p in out}) == 1:
        out = {p.split('/', 1)[1]: v for p, v in out.items()}
    validate(out)
    return out
