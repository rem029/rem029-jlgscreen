"""Pick the virtual-monitor backend for this OS."""
import sys


def open_monitor(width: int = 1920, height: int = 462, hz: int = 60):
    if sys.platform.startswith("linux"):
        from .linux_evdi import EvdiMonitor
        return EvdiMonitor(width, height, hz)
    if sys.platform == "win32":
        from .windows_dxgi import DxgiMonitor
        return DxgiMonitor(width, height, hz)
    raise NotImplementedError(f"no virtual monitor backend for {sys.platform}")
