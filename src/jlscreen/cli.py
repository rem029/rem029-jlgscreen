"""jlscreen: use a Jungle Leopard USB screen as an extended monitor.

  jlscreen run [--fps N] [--rotation 90]    virtual monitor -> screen (main mode); fps = refresh rate set in Display settings, --fps caps it
  jlscreen info                             print what the screen reports
  jlscreen test                             show a test pattern for 10 s
  jlscreen brightness 0-100
"""
from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
import time

import numpy as np

from .device import Screen
from .encode import to_jpeg


class Sender:
    """Keeps only the newest frame and sends it; reconnects when the screen is unplugged."""

    def __init__(self, rotation: int):
        self.rotation = rotation
        self.frame: np.ndarray | None = None
        self.cond = threading.Condition()
        self.screen: Screen | None = None
        self.blank = False
        self.stats = {"pushed": 0, "sent": 0, "enc": 0.0, "bytes": 0}
        threading.Thread(target=self._loop, daemon=True).start()
        threading.Thread(target=self._report, daemon=True).start()

    def _report(self, every: float = 60.0) -> None:
        while True:
            time.sleep(every)
            st, self.stats = self.stats, {"pushed": 0, "sent": 0, "enc": 0.0, "bytes": 0}
            if not st["sent"]:
                continue
            n = st["sent"]
            print(f"stats: captured {st['pushed']/every:.1f} fps, sent {st['sent']/every:.1f} fps, "
                  f"encode {st['enc']/n*1000:.1f} ms, jpeg {st['bytes']/n/1024:.0f} KB", flush=True)

    def push(self, rgb: np.ndarray | None) -> None:
        with self.cond:
            if rgb is None:
                self.blank = True
                rgb = np.zeros((462, 1920, 3), np.uint8)
            else:
                self.blank = False
                rgb = rgb.copy()          # capture buffer is reused, take a snapshot
            self.frame = rgb
            self.stats["pushed"] += 1
            self.cond.notify()

    def _connect(self) -> None:
        while self.screen is None:
            try:
                self.screen = Screen()
                print(f"screen: {self.screen.port} fw {self.screen.info.get('version')} "
                      f"{self.screen.width}x{self.screen.height}", flush=True)
            except Exception as e:  # not plugged in, busy, etc.
                print(f"waiting for screen: {e}", flush=True)
                time.sleep(3)

    def _loop(self) -> None:
        last = None
        while True:
            self._connect()
            with self.cond:
                self.cond.wait_for(lambda: self.frame is not None and self.frame is not last, timeout=2)
                frame = self.frame
            if frame is None or frame is last:
                if not self.screen.alive:
                    self._drop()
                continue
            last = frame
            try:
                t = time.perf_counter()
                jpg = to_jpeg(frame, self.rotation)
                self.stats["enc"] += time.perf_counter() - t
                self.screen.send_jpeg(jpg)
                self.stats["sent"] += 1
                self.stats["bytes"] += len(jpg)
            except Exception as e:
                print(f"send failed ({e}), reconnecting", flush=True)
                self._drop()
                last = None       # resend the current frame after reconnect

    def _drop(self) -> None:
        if self.screen:
            self.screen.close()
        self.screen = None


def cmd_run(a) -> None:
    from .capture import open_monitor
    mon = open_monitor()
    sender = Sender(a.rotation)
    print("virtual monitor connected: arrange it in Display settings", flush=True)

    def stop(*_):
        mon.close()
        if sender.screen:
            sender.screen.close()
        sys.exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    for frame in mon.frames(a.fps):
        sender.push(frame)


def cmd_info(_a) -> None:
    s = Screen()
    print(json.dumps({"port": s.port, **s.info}, indent=2))
    s.close()


def cmd_test(a) -> None:
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1920, 462), (0, 60, 120))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1919, 461], outline="white", width=8)
    d.text((40, 30), "jlscreen test", fill="white", font=ImageFont.load_default(size=110))
    d.text((1500, 360), "bottom right", fill="yellow", font=ImageFont.load_default(size=50))
    s = Screen()
    s.send_jpeg(to_jpeg(np.asarray(img), a.rotation))
    time.sleep(10)
    s.close()


def cmd_brightness(a) -> None:
    s = Screen()
    s.set_brightness(a.value)
    time.sleep(0.3)
    s.close()


def main() -> None:
    p = argparse.ArgumentParser(prog="jlscreen", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--fps", type=float, default=None, help="max fps (default: follow the refresh rate set in Display settings)")
    r.add_argument("--rotation", type=int, default=90, choices=[0, 90, 180, 270])
    sub.add_parser("info")
    t = sub.add_parser("test")
    t.add_argument("--rotation", type=int, default=90, choices=[0, 90, 180, 270])
    b = sub.add_parser("brightness")
    b.add_argument("value", type=int)
    a = p.parse_args()
    {"run": cmd_run, "info": cmd_info, "test": cmd_test, "brightness": cmd_brightness}[a.cmd](a)


if __name__ == "__main__":
    main()
