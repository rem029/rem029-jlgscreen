"""Linux backend: an evdi virtual monitor (same kernel module DisplayLink uses), via ctypes on libevdi.

KWin/Mutter see a real connector, so the screen appears in Display settings and works on Wayland.
Needs: evdi module loaded with a free device (`options evdi initial_device_count=1`) and rw access
to its /dev/dri/cardN (udev uaccess rule), see README.
"""
from __future__ import annotations

import ctypes as C
import select
import time

import numpy as np

from .. import edid
from ..encode import bgrx_to_rgb

lib = C.CDLL("libevdi.so.1")


class Rect(C.Structure):
    _fields_ = [("x1", C.c_int), ("y1", C.c_int), ("x2", C.c_int), ("y2", C.c_int)]


class Mode(C.Structure):
    _fields_ = [("width", C.c_int), ("height", C.c_int), ("refresh_rate", C.c_int),
                ("bits_per_pixel", C.c_int), ("pixel_format", C.c_uint)]


class Buffer(C.Structure):
    _fields_ = [("id", C.c_int), ("buffer", C.c_void_p), ("width", C.c_int), ("height", C.c_int),
                ("stride", C.c_int), ("rects", C.POINTER(Rect)), ("rect_count", C.c_int)]


DPMS = C.CFUNCTYPE(None, C.c_int, C.c_void_p)
MODE = C.CFUNCTYPE(None, Mode, C.c_void_p)
UPDATE = C.CFUNCTYPE(None, C.c_int, C.c_void_p)
CRTC = C.CFUNCTYPE(None, C.c_int, C.c_void_p)


class EventContext(C.Structure):
    _fields_ = [("dpms", DPMS), ("mode", MODE), ("update", UPDATE), ("crtc", CRTC),
                ("cursor_set", C.c_void_p), ("cursor_move", C.c_void_p), ("ddcci", C.c_void_p),
                ("user_data", C.c_void_p)]


lib.evdi_check_device.argtypes = [C.c_int]
lib.evdi_check_device.restype = C.c_int
lib.evdi_open.argtypes = [C.c_int]
lib.evdi_open.restype = C.c_void_p
lib.evdi_close.argtypes = [C.c_void_p]
lib.evdi_connect.argtypes = [C.c_void_p, C.c_char_p, C.c_uint, C.c_uint32]
lib.evdi_disconnect.argtypes = [C.c_void_p]
lib.evdi_enable_cursor_events.argtypes = [C.c_void_p, C.c_bool]
lib.evdi_register_buffer.argtypes = [C.c_void_p, Buffer]
lib.evdi_unregister_buffer.argtypes = [C.c_void_p, C.c_int]
lib.evdi_request_update.argtypes = [C.c_void_p, C.c_int]
lib.evdi_request_update.restype = C.c_bool
lib.evdi_grab_pixels.argtypes = [C.c_void_p, C.POINTER(Rect), C.POINTER(C.c_int)]
lib.evdi_handle_events.argtypes = [C.c_void_p, C.POINTER(EventContext)]
lib.evdi_get_event_ready.argtypes = [C.c_void_p]
lib.evdi_get_event_ready.restype = C.c_int

AVAILABLE = 0
MAX_RECTS = 16
BUF_ID = 1


class EvdiMonitor:
    """Yields full desktop frames (HxWx3 RGB) of the virtual monitor whenever something changed."""

    def __init__(self, width: int = 1920, height: int = 462):
        self.w, self.h = width, height
        self.handle = None
        for n in range(32):
            if lib.evdi_check_device(n) == AVAILABLE:
                self.handle = lib.evdi_open(n)
                if self.handle:
                    self.device = n
                    break
        if not self.handle:
            raise RuntimeError("no free evdi device: load evdi with initial_device_count=1 (see README)")
        self.mode: Mode | None = None
        self.on = True
        self.updated = False
        self._fb = None
        self._ctx = EventContext(DPMS(self._on_dpms), MODE(self._on_mode), UPDATE(self._on_update),
                                 CRTC(self._on_crtc), None, None, None, None)
        lib.evdi_enable_cursor_events(self.handle, False)  # cursor gets painted into the frame
        e = edid.build(width, height)  # one 60 Hz mode; other rates = KDE custom modes (README)
        lib.evdi_connect(self.handle, e, len(e), width * height)
        self.fd = lib.evdi_get_event_ready(self.handle)

    # -- callbacks (run inside evdi_handle_events) --------------------------
    def _on_dpms(self, mode, _):
        self.on = mode == 0

    def _on_crtc(self, state, _):
        pass

    def _on_update(self, _buf, _):
        self.updated = True

    def _on_mode(self, mode, _):
        if self._fb is not None:
            lib.evdi_unregister_buffer(self.handle, BUF_ID)
        self.mode = Mode(mode.width, mode.height, mode.refresh_rate, mode.bits_per_pixel, mode.pixel_format)
        stride = mode.width * 4
        self._fb = np.zeros((mode.height, mode.width, 4), np.uint8)
        self._rects = (Rect * MAX_RECTS)()
        self._buf = Buffer(BUF_ID, self._fb.ctypes.data, mode.width, mode.height, stride, self._rects, MAX_RECTS)
        lib.evdi_register_buffer(self.handle, self._buf)
        self.updated = False
        print(f"mode {mode.width}x{mode.height} @ {mode.refresh_rate} Hz", flush=True)

    # -- public -------------------------------------------------------------
    def _pump(self, timeout: float) -> None:
        r, _, _ = select.select([self.fd], [], [], timeout)
        if r:
            lib.evdi_handle_events(self.handle, C.byref(self._ctx))

    def frames(self, max_fps: float | None = None):
        """Generator of RGB frames at the refresh rate picked in the display settings
        (capped at `max_fps` if given). Yields None when the monitor is off."""
        while True:
            if self._fb is None:          # not enabled in Display settings yet
                self._pump(0.5)
                continue
            t0 = time.monotonic()
            fps = self.mode.refresh_rate or 60
            if max_fps:
                fps = min(fps, max_fps)
            period = 1.0 / fps
            if lib.evdi_request_update(self.handle, BUF_ID):
                self.updated = True
            while not self.updated:
                self._pump(1.0)
                if self._fb is None:
                    break
            if self._fb is None:
                continue
            self.updated = False
            n = C.c_int(MAX_RECTS)
            lib.evdi_grab_pixels(self.handle, self._rects, C.byref(n))
            if n.value > 0:
                yield bgrx_to_rgb(self._fb) if self.on else None
            wait = period - (time.monotonic() - t0)
            if wait > 0:
                time.sleep(wait)

    def close(self) -> None:
        if self.handle:
            lib.evdi_disconnect(self.handle)
            lib.evdi_close(self.handle)
            self.handle = None
