"""Windows backend (UNTESTED): capture a 1920x462 virtual monitor with DXGI Desktop Duplication (dxcam).

Windows has no evdi, so the virtual monitor comes from an Indirect Display driver, e.g. the open-source
"Virtual Display Driver" (github.com/VirtualDrivers/Virtual-Display-Driver), set to a 1920x462 custom
resolution. Then this backend finds that monitor and streams it, like the Linux evdi backend.
"""
from __future__ import annotations

import time

import dxcam  # type: ignore[import-not-found]


class DxgiMonitor:
    def __init__(self, width: int = 1920, height: int = 462, hz: int = 60):
        self.w, self.h = width, height
        target = None
        for line in dxcam.output_info().splitlines():  # "Device[0] Output[1]: Res:(1920, 462) Rot:0 Primary:False"
            if f"Res:({width}, {height})" in line:
                dev = int(line.split("Device[")[1].split("]")[0])
                out = int(line.split("Output[")[1].split("]")[0])
                target = (dev, out)
                break
        if target is None:
            raise RuntimeError(f"no {width}x{height} monitor: install Virtual Display Driver and add that resolution")
        self.cam = dxcam.create(device_idx=target[0], output_idx=target[1], output_color="RGB")

    def frames(self, max_fps: float | None = None):
        period = 1.0 / (max_fps or 60)
        while True:
            t0 = time.monotonic()
            frame = self.cam.grab()   # None when nothing changed
            if frame is not None:
                yield frame
            wait = period - (time.monotonic() - t0)
            if wait > 0:
                time.sleep(wait)

    def close(self) -> None:
        del self.cam
