"""PEP 517 backend delegating to setuptools, with explicit reproducible mode."""
from __future__ import annotations

import gzip
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile
import tempfile
import time
import zipfile

def _backend():
    from setuptools import build_meta
    return build_meta


def __getattr__(name):
    # Preserve setuptools' other PEP 517/660 hooks.
    return getattr(_backend(), name)


def _epoch():
    value = os.environ.get('SOURCE_DATE_EPOCH')
    if value is None:
        return None
    if not value.isascii() or not value.isdecimal() or len(value) > 10:
        raise ValueError('SOURCE_DATE_EPOCH must be an unsigned integer')
    epoch = int(value)
    if not 0 <= epoch <= 0xffffffff:
        raise ValueError('SOURCE_DATE_EPOCH outside supported gzip timestamp range')
    return epoch


def _path(name, seen):
    if not name or '\\' in name or '\x00' in name:
        raise ValueError('unsupported archive path')
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or not p.parts or str(p) != name.rstrip('/'):
        raise ValueError('unsafe or noncanonical archive path')
    if str(p) in seen:
        raise ValueError('duplicate archive member')
    seen.add(str(p))


def _mode(mode, directory=False):
    return 0o755 if directory or mode & 0o111 else 0o644


def _atomic_rewrite(path, callback):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix='.dexted-repack-', dir=path.parent)
    os.close(fd)
    try:
        callback(path, Path(name))
        os.chmod(name, stat.S_IMODE(path.stat().st_mode))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def _canonical_wheel(path, epoch):
    date = time.gmtime(max(epoch, 315532800))[:6]
    def write(source, target):
        seen = set()
        with zipfile.ZipFile(source) as src, zipfile.ZipFile(target, 'w') as dst:
            for item in sorted(src.infolist(), key=lambda x: x.filename):
                _path(item.filename, seen)
                old_mode = item.external_attr >> 16
                directory = item.is_dir()
                kind = stat.S_IFMT(old_mode)
                if kind not in (0, stat.S_IFDIR if directory else stat.S_IFREG):
                    raise ValueError('unsupported wheel entry type')
                info = zipfile.ZipInfo(item.filename, date_time=date)
                info.create_system = 3
                mode = _mode(old_mode, directory)
                info.external_attr = ((stat.S_IFDIR if directory else stat.S_IFREG) | mode) << 16
                if directory:
                    info.external_attr |= 0x10
                dst.writestr(info, src.read(item), compress_type=zipfile.ZIP_DEFLATED,
                             compresslevel=9)
    _atomic_rewrite(path, write)


def _canonical_sdist(path, epoch):
    def write(source, target):
        seen = set()
        with tarfile.open(source, 'r:gz') as src, target.open('wb') as raw:
            with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=epoch,
                               compresslevel=9) as gz:
                with tarfile.open(fileobj=gz, mode='w', format=tarfile.PAX_FORMAT) as dst:
                    for item in sorted(src.getmembers(), key=lambda x: x.name):
                        _path(item.name, seen)
                        if not (item.isdir() or item.isfile()):
                            raise ValueError('unsupported sdist entry type')
                        info = tarfile.TarInfo(item.name)
                        info.type = tarfile.DIRTYPE if item.isdir() else tarfile.REGTYPE
                        info.mode = _mode(item.mode, item.isdir())
                        info.mtime = epoch
                        info.size = 0 if item.isdir() else item.size
                        # TarInfo defaults to uid/gid 0 and empty owner/group names.
                        if item.isdir():
                            dst.addfile(info)
                        else:
                            with src.extractfile(item) as stream:
                                dst.addfile(info, stream)
    _atomic_rewrite(path, write)


def _check_distribution_notices():
    """Require the copied legal assets to match their checkout originals."""
    assets = Path(__file__).resolve().parent
    repository = assets.parent.parent.parent
    if (repository / "src" / "python" / "packaging").resolve() != assets:
        return  # A source distribution has its own copies and no repository parent.
    if not (repository / "AGENTS.md").is_file():
        return
    if not (repository / "src" / "cpp" / "CMakeLists.txt").is_file():
        return
    for name, canonical in (("LICENSE", "LICENSE"), ("NOTICE", "docs/legal/NOTICE.md")):
        if (assets / name).read_bytes() != (repository / canonical).read_bytes():
            raise ValueError(f"packaging/{name} differs from repository {canonical}; synchronize the copy")


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    _check_distribution_notices()
    epoch = _epoch()
    name = _backend().build_wheel(wheel_directory, config_settings, metadata_directory)
    if epoch is not None:
        _canonical_wheel(Path(wheel_directory)/name, epoch)
    return name


def build_sdist(sdist_directory, config_settings=None):
    _check_distribution_notices()
    epoch = _epoch()
    name = _backend().build_sdist(sdist_directory, config_settings)
    if epoch is not None:
        _canonical_sdist(Path(sdist_directory)/name, epoch)
    return name

