"""Build a 128-byte EDID so the OS sees a 1920x462@60 monitor called "Jungle Leopard"."""
from __future__ import annotations

import struct


def _detailed_timing(w: int, h: int, hz: int, mm_w: int, mm_h: int) -> bytes:
    hfp, hsync, hbp = 48, 32, 80          # CVT reduced-blanking style
    vfp, vsync, vbp = 3, 6, 9
    hblank, vblank = hfp + hsync + hbp, vfp + vsync + vbp
    clock = (w + hblank) * (h + vblank) * hz // 10_000  # in 10 kHz units
    return bytes([
        clock & 0xFF, clock >> 8,
        w & 0xFF, hblank & 0xFF, ((w >> 8) << 4) | (hblank >> 8),
        h & 0xFF, vblank & 0xFF, ((h >> 8) << 4) | (vblank >> 8),
        hfp & 0xFF, hsync & 0xFF, ((vfp & 0xF) << 4) | (vsync & 0xF),
        ((hfp >> 8) << 6) | ((hsync >> 8) << 4) | ((vfp >> 4) << 2) | (vsync >> 4),
        mm_w & 0xFF, mm_h & 0xFF, ((mm_w >> 8) << 4) | (mm_h >> 8),
        0, 0, 0x1E,                        # no border, digital separate sync, +h +v
    ])


def _text(tag: int, text: str) -> bytes:
    t = text.encode("ascii")[:13]
    if len(t) < 13:
        t += b"\n" + b" " * (12 - len(t))
    return bytes([0, 0, 0, tag, 0]) + t


def build(w: int = 1920, h: int = 462, hz: int = 60, name: str = "JungleLeopard") -> bytes:
    mfg = "JLP"
    m = (ord(mfg[0]) - 64) << 10 | (ord(mfg[1]) - 64) << 5 | (ord(mfg[2]) - 64)
    e = bytearray(b"\x00\xFF\xFF\xFF\xFF\xFF\xFF\x00")
    e += struct.pack(">H", m) + struct.pack("<H", 0x7788) + struct.pack("<I", 1)
    e += bytes([1, 36, 1, 4])                    # week, year 2026, EDID 1.4
    e += bytes([0xA5, 23, 5, 0x78, 0x06])        # digital 8-bit DP, 23x5 cm, gamma 2.2, RGB, preferred timing
    e += bytes([0xEE, 0x91, 0xA3, 0x54, 0x4C, 0x99, 0x26, 0x0F, 0x50, 0x54])  # sRGB-ish chromaticity
    e += bytes([0, 0, 0])                        # no legacy timings
    e += b"\x01\x01" * 8                         # no standard timings
    e += _detailed_timing(w, h, hz, 226, 54)
    e += _text(0xFC, name)                       # monitor name
    e += _text(0xFF, "JL0001")                   # serial
    e += bytes([0, 0, 0, 0xFD, 0, 50, 75, 20, 40, 10, 0, 0x0A]) + b" " * 6  # range limits
    e += bytes([0])                              # no extensions
    e.append((-sum(e)) & 0xFF)
    assert len(e) == 128
    return bytes(e)
