import serial, time, struct
def cmd(k):
    b = bytes([0x55,0xAA,0x07,0x00,k]); return b + struct.pack('<H', sum(b) & 0xFFFF)
s = serial.Serial('/dev/ttyACM1', 2_000_000, timeout=0.5, write_timeout=5)
s.dtr = True; s.rts = True
s.reset_input_buffer()
s.write(b'\xFF\xD9\xFF\xD9\x00\x00\x00\x00'); time.sleep(0.2); print('after probe:', s.read(256))
s.write(cmd(0x06)); time.sleep(0.5)
r = s.read(4096); print('info raw:', r)
s.close()
