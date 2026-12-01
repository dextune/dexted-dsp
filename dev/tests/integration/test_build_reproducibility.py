"""Canonical archive metadata is deterministic, with unchanged file contents."""
import gzip
import io
import os
from pathlib import Path
import stat
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

# In-tree build-only backend; locate source explicitly when tests run from checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src/python/packaging"))
try:
    import _dexted_build_backend as backend
finally:
    sys.path.pop(0)


class ArchiveTests(unittest.TestCase):
    def test_epoch_contract(self):
        for value in ('-1','NaN','1.0','4294967296',''):
            with patch.dict(os.environ, {'SOURCE_DATE_EPOCH':value}):
                with self.assertRaises(ValueError):backend._epoch()
        with patch.dict(os.environ, {'SOURCE_DATE_EPOCH':'0'}):
            self.assertEqual(backend._epoch(),0)

    def test_zip_same_contents_and_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths=[Path(tmp)/f'{i}.whl' for i in range(2)]
            for i,path in enumerate(paths):
                with zipfile.ZipFile(path,'w') as z:
                    names=['package/a.py','package/script'] if i==0 else ['package/script','package/a.py']
                    for name in names:
                        info=zipfile.ZipInfo(name,(2026,1,i+1,0,0,0))
                        info.create_system=3
                        mode=0o700 if name.endswith('script') else (0o600 if i==0 else 0o664)
                        info.external_attr=(stat.S_IFREG|mode)<<16
                        z.writestr(info,name.encode())
                backend._canonical_wheel(path,1700000000)
            self.assertEqual(paths[0].read_bytes(),paths[1].read_bytes())
            with zipfile.ZipFile(paths[0]) as z:
                for info in z.infolist():
                    self.assertEqual(z.read(info),info.filename.encode())
                    self.assertEqual((info.external_attr>>16)&0o777,
                                     0o755 if info.filename.endswith('script') else 0o644)

    def test_tar_same_contents_and_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths=[Path(tmp)/f'{i}.tar.gz' for i in range(2)]
            for i,path in enumerate(paths):
                with tarfile.open(path,'w:gz') as t:
                    names=['pkg/a','pkg/script'] if i==0 else ['pkg/script','pkg/a']
                    for name in names:
                        info=tarfile.TarInfo(name)
                        data=name.encode()
                        info.size=len(data);info.uid=i+1;info.gid=i+2
                        info.uname='user';info.gname='group';info.mtime=123+i
                        info.mode=0o700 if name.endswith('script') else (0o600 if i==0 else 0o664)
                        t.addfile(info,io.BytesIO(data))
                backend._canonical_sdist(path,1700000000)
            self.assertEqual(paths[0].read_bytes(),paths[1].read_bytes())
            with tarfile.open(paths[0],'r:gz') as t:
                for info in t:
                    self.assertEqual(t.extractfile(info).read(),info.name.encode())
                    self.assertEqual((info.uid,info.gid,info.mtime),(0,0,1700000000))
                    self.assertEqual(info.mode,0o755 if info.name.endswith('script') else 0o644)

    def test_unsafe_zip_rejected_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'unsafe.whl'
            with zipfile.ZipFile(path,'w') as z:z.writestr('../bad','x')
            raw=path.read_bytes()
            with self.assertRaises(ValueError):backend._canonical_wheel(path,1700000000)
            self.assertEqual(path.read_bytes(),raw)

    def test_special_tar_rejected_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'unsafe.tar.gz'
            with tarfile.open(path,'w:gz') as t:
                info=tarfile.TarInfo('pkg/link');info.type=tarfile.SYMTYPE
                info.linkname='/etc/passwd';t.addfile(info)
            raw=path.read_bytes()
            with self.assertRaises(ValueError):backend._canonical_sdist(path,1700000000)
            self.assertEqual(path.read_bytes(),raw)

