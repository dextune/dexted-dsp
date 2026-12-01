"""Optional Linux cgroup-v2 charged-memory policy for trusted workers.

This is not an exact process RSS quota or a security sandbox. Only a
caller-delegated cgroup-v2 subtree is accepted; the library never enables
controllers in the caller's parent or changes ancestor limits.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os
import re
import sys
import time
import uuid


@dataclass(frozen=True, slots=True)
class CgroupMemoryPolicy:
    parent: str
    max_memory_bytes: int
    max_processes: int = 8

    def __post_init__(self):
        if type(self.parent) is not str or not Path(self.parent).is_absolute():
            raise ValueError('cgroup parent must be an explicit absolute path')
        if (type(self.max_memory_bytes) is not int or
                not 32*1024**2 <= self.max_memory_bytes <= 1024**3):
            raise ValueError('cgroup memory cap must be 32 MiB..1 GiB')
        if type(self.max_processes) is not int or not 2 <= self.max_processes <= 64:
            raise ValueError('cgroup process cap must be 2..64')


@dataclass(frozen=True, slots=True)
class CgroupReceipt:
    memory_limit_bytes: int
    memory_peak_bytes: int
    memory_limit_events: int
    oom_events: int
    oom_kills: int
    pids_limit_events: int
    pids_limit: int
    swap_limit_bytes: int
    policy_intact: bool
    residual_processes: bool


def _decode_mount(value):
    return re.sub(r'\\([0-7]{3})',lambda m:chr(int(m.group(1),8)),value)


def _delegated_parent(path):
    if not sys.platform.startswith('linux'):
        raise OSError('cgroup v2 requires Linux')
    parent=Path(path).resolve(strict=True)
    if not parent.is_dir():
        raise OSError('cgroup parent must be a directory')
    for line in Path('/proc/self/mountinfo').read_text(encoding='utf-8').splitlines():
        left,sep,right=line.partition(' - ')
        if sep and right.split()[0]=='cgroup2':
            mount=Path(_decode_mount(left.split()[4])).resolve()
            if parent!=mount and parent.is_relative_to(mount):
                return parent
    raise OSError('parent must be a non-root directory on a cgroup-v2 mount')


def _read(path):
    return path.read_text(encoding='ascii').strip()


def _write(path,value):
    path.write_text(str(value),encoding='ascii')


def _counters(path):
    result={}
    for line in _read(path).splitlines():
        key,value=line.split()
        n=int(value)
        if n<0 or key in result:raise ValueError('invalid cgroup counter')
        result[key]=n
    return result


# Enter the new group before importing the worker package or reading any
# untrusted request. -I -S keeps this tiny trusted bootstrap independent of
# user sitecustomize/PYTHONPATH. Exec then starts the normal package command.
_JOIN = ("import os,sys\n"
         "p=sys.argv[1]; pid=str(os.getpid())\n"
         "with open(os.path.join(p,'cgroup.procs'),'w') as f: f.write(pid)\n"
         "with open(os.path.join(p,'cgroup.procs'),'r') as f:\n"
         " if pid not in f.read().split(): raise SystemExit(125)\n"
         "os.execv(sys.argv[2],sys.argv[2:])\n")


class _CgroupSession:
    def __init__(self,policy):
        if type(policy) is not CgroupMemoryPolicy:raise TypeError('invalid cgroup policy')
        parent=_delegated_parent(policy.parent)
        if not {'memory','pids'} <= set(_read(parent/'cgroup.subtree_control').split()):
            raise OSError('caller parent has not delegated memory and pids controllers')
        self.policy=policy
        self.path=parent/('dexted-'+uuid.uuid4().hex)
        self.closed=False
        self.path.mkdir()
        try:
            required=('memory.max','memory.swap.max','memory.oom.group',
                      'memory.peak','memory.events','pids.max','pids.events',
                      'cgroup.procs','cgroup.events','cgroup.kill')
            if any(not (self.path/name).exists() for name in required):
                raise OSError('required cgroup-v2 kernel interfaces unavailable')
            _write(self.path/'memory.max',policy.max_memory_bytes)
            _write(self.path/'memory.swap.max',0)
            _write(self.path/'memory.oom.group',1)
            _write(self.path/'pids.max',policy.max_processes)
            if not self._policy_matches() or self._populated():
                raise OSError('new cgroup does not match the requested policy')
        except BaseException:
            self.close()
            raise

    def _policy_matches(self):
        return (_read(self.path/'memory.max')==str(self.policy.max_memory_bytes)
                and _read(self.path/'memory.swap.max')=='0'
                and _read(self.path/'memory.oom.group')=='1'
                and _read(self.path/'pids.max')==str(self.policy.max_processes))

    def _populated(self):
        value=_counters(self.path/'cgroup.events')['populated']
        if value not in (0,1):raise OSError('invalid populated flag')
        return bool(value)

    def wrap(self,command):
        if self.closed or not self._policy_matches():
            raise OSError('cgroup policy not installed or changed')
        return [sys.executable,'-I','-S','-c',_JOIN,str(self.path),*command]

    def _empty(self):
        residual=self._populated()
        if residual:
            _write(self.path/'cgroup.kill',1)
            end=time.monotonic()+1.0
            while self._populated():
                if time.monotonic()>=end:
                    raise OSError('cgroup residual processes could not be reaped')
                time.sleep(.01)
        return residual

    def finish(self):
        if self.closed:raise OSError('cgroup already closed')
        residual=self._empty()
        memory=_counters(self.path/'memory.events')
        pids=_counters(self.path/'pids.events')
        peak=int(_read(self.path/'memory.peak'))
        if peak<0:raise OSError('invalid cgroup memory peak')
        receipt=CgroupReceipt(self.policy.max_memory_bytes,peak,memory['max'],
                             memory['oom'],memory['oom_kill'],pids['max'],
                             self.policy.max_processes,0,self._policy_matches(),residual)
        self.path.rmdir()
        self.closed=True
        return receipt

    def close(self):
        if not self.closed:
            self._empty()
            self.path.rmdir()
            self.closed=True
