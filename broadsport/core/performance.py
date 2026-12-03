"""Desempenho no Windows: prioridade do processo e que placa gráfica o BROADSport usa.

- Prioridade: SetPriorityClass (Normal / Acima do normal / Alta). "Alta" é o recomendado em
  emissão: o Windows dá tempo de CPU ao BROADSport antes de outros programas.
- Placa gráfica: o Windows guarda por programa a preferência "Alto desempenho" (placa dedicada,
  ex.: NVIDIA) ou "Poupança de energia" (integrada) em
  HKCU\\Software\\Microsoft\\DirectX\\UserGpuPreferences — é o mesmo que Definições do Windows ▸
  Ecrã ▸ Gráficos. Vale a partir do próximo arranque.
- O tracking (IA) corre na placa escolhida em Definições ▸ Desempenho (DirectML/CUDA).
  O desenho do grafismo é feito pelo Qt no CPU (é leve: só redesenha quando algo muda).
"""

from __future__ import annotations

import logging
import subprocess
import sys

log = logging.getLogger(__name__)

PRIORITIES = {"normal": 0x20, "above_normal": 0x8000, "high": 0x80}
GPU_PREF = {"auto": 0, "power_saving": 1, "high_performance": 2}


def apply_priority(name: str) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        k = ctypes.windll.kernel32
        return bool(k.SetPriorityClass(k.GetCurrentProcess(), PRIORITIES.get(name, PRIORITIES["normal"])))
    except Exception:
        log.exception("prioridade")
        return False


def apply_gpu_preference(name: str) -> bool:
    """Grava a preferência de GPU do Windows para o executável do BROADSport."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False       # a correr do código-fonte o executável é o python.exe: não mexer
    try:
        import winreg

        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences")
        with key:
            if name == "auto":
                try:
                    winreg.DeleteValue(key, sys.executable)
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(key, sys.executable, 0, winreg.REG_SZ, f"GpuPreference={GPU_PREF[name]};")
        return True
    except Exception:
        log.exception("preferência de GPU")
        return False


def list_gpus() -> list[str]:
    """Nomes das placas gráficas, pela ordem do Windows (a mesma do número usado pelo DirectML, normalmente)."""
    if sys.platform != "win32":
        return []
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }"],
                             capture_output=True, text=True, timeout=8,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    except Exception:
        log.exception("listar GPUs")
        return []


def onnx_engines() -> list[str]:
    try:
        import onnxruntime as ort

        return [p.replace("ExecutionProvider", "") for p in ort.get_available_providers()]
    except Exception as exc:
        return [f"onnxruntime indisponível: {exc}"]


def apply_all(settings) -> None:
    perf = settings.performance
    apply_priority(perf.priority)
    apply_gpu_preference(perf.gpu_preference)
