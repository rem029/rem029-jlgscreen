import serial, time, struct, io
from PIL import Image, ImageDraw, ImageFont
def cmd(k):
    b = bytes([0x55,0xAA,0x07,0x00,k]); return b + struct.pack('<H', sum(b) & 0xFFFF)
f = ImageFont.load_default(size=200)
frames = []
for i in range(60):  # pre-encode so we measure USB/panel only
    img = Image.new('RGB', (1920, 462), (0, 40, 90)); d = ImageDraw.Draw(img)
    d.rectangle([i*30, 300, i*30+80, 440], fill='orange'); d.text((40, 40), f"{i:02d}", fill='white', font=f)
    b = io.BytesIO(); img.rotate(90, expand=True).save(b, 'JPEG', quality=85, subsampling=2); frames.append(b.getvalue())
print('avg jpeg', sum(map(len, frames))//len(frames), 'bytes')
s = serial.Serial('/dev/ttyACM1', 2_000_000, timeout=0, write_timeout=5); s.dtr = s.rts = True
s.write(cmd(0x11)); last = t0 = time.monotonic(); n = 0
while time.monotonic() - t0 < 6:
    s.write(frames[n % 60]); s.flush(); n += 1
    if time.monotonic() - last > 1: s.write(cmd(0x11)); last = time.monotonic()
dt = time.monotonic() - t0
print(f'{n} frames in {dt:.1f}s = {n/dt:.1f} fps, {sum(len(frames[i%60]) for i in range(n))/dt/1e6:.2f} MB/s')
s.close()
