"""Jungle Leopard USB screen protocol (CDC ACM serial). Works on Linux and Windows.

Protocol (public: richardaj-lgtm/Jungle-Leopard-PC-information-screen-Linux, The-Geek-Freaks/JungleDesktop):
  command  : 55 AA LEN(LE16) CMD PAYLOAD SUM(LE16)   LEN = 7 + len(PAYLOAD), SUM = 16-bit sum of the bytes before it
  commands : 0x01 restart, 0x03 brightness (1 byte 0-100), 0x06 info (JSON reply), 0x11 keep-alive (<1.5 s), 0x21 close (fw >= 3.1)
  frame    : JPEG 462x1920 (panel is 1920x462 rotated). fw < 2.8: raw JPEG. fw >= 2.8: LE32 len + JPEG + LE16 sum
"""
from __future__ import annotations

import json
import struct
import threading
import time

import serial
from serial.tools import list_ports

VENDOR_ID = 0x33C3
BAUD = 2_000_000
KEEPALIVE_S = 1.0
FLUSH = b"\xFF\xD9\xFF\xD9\x00\x00\x00\x00"

CMD_RESTART, CMD_BRIGHTNESS, CMD_INFO, CMD_PING, CMD_CLOSE = 0x01, 0x03, 0x06, 0x11, 0x21


def command(cmd: int, payload: bytes = b"") -> bytes:
    b = bytes([0x55, 0xAA]) + struct.pack("<H", 7 + len(payload)) + bytes([cmd]) + payload
    return b + struct.pack("<H", sum(b) & 0xFFFF)


def find_port() -> str | None:
    """First serial port whose USB vendor is 33c3 (any product id: 7788, 7792, 7815...)."""
    for p in list_ports.comports():
        if p.vid == VENDOR_ID:
            return p.device
    return None


def _version_tuple(v: str) -> tuple[int, ...]:
    try:
        return tuple(int(x) for x in v.split("."))
    except ValueError:
        return (0,)


class Screen:
    def __init__(self, port: str | None = None):
        self.port = port or find_port()
        if not self.port:
            raise FileNotFoundError("Jungle Leopard screen not found (no serial port with USB vendor 33c3)")
        self.ser = serial.Serial(self.port, BAUD, timeout=0.5, write_timeout=5)
        self.ser.dtr = self.ser.rts = True
        self.lock = threading.Lock()
        self.info = self._read_info()
        self.width = int(self.info.get("width", 1920))
        self.height = int(self.info.get("height", 462))
        self.version = _version_tuple(str(self.info.get("version", "0")))
        self.envelope = self.version >= (2, 8)
        self._stop = threading.Event()
        self._ka = threading.Thread(target=self._keepalive, daemon=True)
        self._ka.start()

    # -- low level ---------------------------------------------------------
    def _write(self, data: bytes) -> None:
        with self.lock:
            self.ser.write(data)

    def _read_info(self) -> dict:
        self.ser.reset_input_buffer()
        self.ser.write(FLUSH)
        time.sleep(0.1)
        self.ser.reset_input_buffer()
        self.ser.write(command(CMD_INFO))
        buf = b""
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            buf += self.ser.read(4096)
            start = buf.find(b"\x55\xAA")
            if start >= 0 and len(buf) >= start + 4:
                total = struct.unpack_from("<H", buf, start + 2)[0]
                if len(buf) >= start + total:
                    body = buf[start + 5 : start + total - 2]
                    return json.loads(body.decode("utf-8", "replace")).get("data", {})
        raise TimeoutError("screen did not answer the info command")

    def _keepalive(self) -> None:
        while not self._stop.wait(KEEPALIVE_S):
            try:
                self._write(command(CMD_PING))
                self.ser.reset_input_buffer()  # drop ping replies
            except (serial.SerialException, OSError):
                return

    # -- public ------------------------------------------------------------
    def send_jpeg(self, jpeg: bytes) -> None:
        if self.envelope:
            jpeg = struct.pack("<I", len(jpeg)) + jpeg
            jpeg += struct.pack("<H", sum(jpeg) & 0xFFFF) + b"\xFF\xD9\xFF\xD9"
        self._write(jpeg)

    def set_brightness(self, percent: int) -> None:
        self._write(command(CMD_BRIGHTNESS, bytes([max(0, min(100, percent))])))

    @property
    def alive(self) -> bool:
        return self._ka.is_alive()

    def close(self) -> None:
        self._stop.set()
        try:
            if self.version >= (3, 1):
                self._write(command(CMD_CLOSE))
            self.ser.close()
        except (serial.SerialException, OSError):
            pass
