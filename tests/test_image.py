import serial, time, struct, io, sys
from PIL import Image, ImageDraw, ImageFont
def cmd(k, p=b''):
    b = bytes([0x55,0xAA]) + struct.pack('<H', 7+len(p)) + bytes([k]) + p; return b + struct.pack('<H', sum(b) & 0xFFFF)
img = Image.new('RGB', (1920, 462), (200, 0, 0))
d = ImageDraw.Draw(img)
f = ImageFont.load_default(size=90)
d.text((30, 20), "TOP LEFT", fill='white', font=f)
d.text((1450, 340), "BOTTOM RIGHT", fill='yellow', font=ImageFont.load_default(size=50))
d.rectangle([0,0,1919,461], outline='white', width=8)
mode = sys.argv[1] if len(sys.argv) > 1 else 'rot'
out = img.rotate(90, expand=True) if mode == 'rot' else img
buf = io.BytesIO(); out.save(buf, 'JPEG', quality=85, subsampling=2); jpg = buf.getvalue()
print('jpeg', out.size, len(jpg), 'bytes')
s = serial.Serial('/dev/ttyACM1', 2_000_000, timeout=0.3, write_timeout=5); s.dtr = s.rts = True
s.write(cmd(0x11)); time.sleep(0.1); print('ping reply:', s.read(64))
for i in range(4):  # resend + keep-alive for ~4 s
    s.write(jpg); s.flush(); time.sleep(0.5); s.write(cmd(0x11)); time.sleep(0.5)
print('reply:', s.read(256)); s.close()
