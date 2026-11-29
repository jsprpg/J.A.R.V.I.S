"""Matériel du serveur : RAM, processeur et carte graphique utilisable par Ollama (pour conseiller un modèle)."""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from functools import lru_cache

# cartes que Ollama sait utiliser ; les puces graphiques intégrées (Intel, Radeon « Graphics ») ne comptent pas
_DISCRETE_AMD = ("radeon rx", "radeon pro", "radeon vii", "instinct", "radeon ai pro")


def _run(cmd: list[str], timeout: int = 8) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def ram_gb() -> float:
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(st)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return round(st.ullTotalPhys / 2**30, 1)
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal"):
                    return round(int(line.split()[1]) / 2**20, 1)
    except (OSError, ValueError, AttributeError):
        pass
    return 0.0


def _gpu() -> str | None:
    if shutil.which("nvidia-smi"):
        out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"])
        if out:
            return "NVIDIA " + out.splitlines()[0].strip()
    if shutil.which("rocm-smi"):
        out = _run(["rocm-smi", "--showproductname"])
        if "card" in out.lower():
            return "AMD (ROCm)"
    names: list[str] = []
    if os.name == "nt":
        out = _run(["powershell", "-NoProfile", "-Command",
                    "(Get-CimInstance Win32_VideoController).Name"], timeout=15)
        names = [n.strip() for n in out.splitlines() if n.strip()]
    elif shutil.which("lspci"):
        names = [l for l in _run(["lspci"]).splitlines() if "vga" in l.lower() or "3d controller" in l.lower()]
    for n in names:
        low = n.lower()
        if "nvidia" in low:
            return n.split(":")[-1].strip()
        if any(k in low for k in _DISCRETE_AMD):
            return n.split(":")[-1].strip()
    return None


@lru_cache(maxsize=1)
def detect() -> dict:
    """Détection mise en cache (le matériel ne change pas pendant que Jarvis tourne)."""
    return {"ram_gb": ram_gb(), "cpu_threads": os.cpu_count() or 0,
            "cpu": platform.processor() or platform.machine(), "gpu": _gpu()}
