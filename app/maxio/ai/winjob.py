"""Tie child processes to maxio's lifetime on Windows.

llama-server holds ~6 GB of VRAM. If maxio crashes or is killed, the normal
shutdown hook never runs and the server would keep the GPU busy. A Job Object
with KILL_ON_JOB_CLOSE makes Windows end every process in the job the moment
maxio's last handle to it closes, which happens on any kind of exit.
"""

from __future__ import annotations

import sys

_job = None  # one job for the whole app; kept alive until the process exits


def bind_to_this_process(proc) -> bool:
    """Put ``proc`` (a subprocess.Popen) in the app's kill-on-close job. False if unsupported."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    global _job
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.OpenProcess.restype = wintypes.HANDLE

    if _job is None:
        class BASIC(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in (
                "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

        class EXTENDED(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        job = k32.CreateJobObjectW(None, None)
        if not job:
            return False
        info = EXTENDED()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k32.SetInformationJobObject(wintypes.HANDLE(job), 9,  # JobObjectExtendedLimitInformation
                                           ctypes.byref(info), ctypes.sizeof(info)):
            k32.CloseHandle(wintypes.HANDLE(job))
            return False
        _job = job

    handle = k32.OpenProcess(0x0001 | 0x0100, False, proc.pid)  # PROCESS_TERMINATE | PROCESS_SET_QUOTA
    if not handle:
        return False
    try:
        return bool(k32.AssignProcessToJobObject(wintypes.HANDLE(_job), wintypes.HANDLE(handle)))
    finally:
        k32.CloseHandle(wintypes.HANDLE(handle))
