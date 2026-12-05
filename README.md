# rem029-jlgscreen

Turns a **Jungle Leopard 9.16" USB case screen** (1920×462, USB `33c3:7788`) into a **real extended monitor** on Linux Wayland.
It shows up in Display Settings like any other monitor, so you can drag windows, widgets or a stats dashboard onto it.
The vendor app is Windows-only, and the existing Linux tools are either X11-only or only draw fixed images.

How it works: an evdi virtual monitor → capture changed frames → JPEG → USB serial → screen (30–60 fps).

## Tested on
- Bazzite 45 (Fedora Kinoite), kernel 7.3, **KDE Plasma 6.8 on Wayland**
- Python 3.12, libevdi 1.15.1 + `evdi` kernel module
- Screen: model `D215-FL7707N-9.16inch-hor`, firmware 2.2

Windows support (Virtual Display Driver + DXGI) is written but **untested**.

## Setup (Linux)
Needs [uv](https://docs.astral.sh/uv/) and `evdi` / `libevdi` (already on Bazzite; otherwise install them from your distro).

```sh
# 1. Let your user open the screen, and keep ModemManager off it
echo 'SUBSYSTEM=="tty", ATTRS{idVendor}=="33c3", TAG+="uaccess", ENV{ID_MM_DEVICE_IGNORE}="1"' | sudo tee /etc/udev/rules.d/61-jungle-leopard-screen.rules

# 2. Load evdi at boot with one virtual monitor your user can open
echo evdi | sudo tee /etc/modules-load.d/evdi.conf
echo 'options evdi initial_device_count=1' | sudo tee /etc/modprobe.d/evdi-jlscreen.conf
echo 'SUBSYSTEM=="drm", KERNEL=="card*", DRIVERS=="evdi", TAG+="uaccess"' | sudo tee /etc/udev/rules.d/62-evdi-jlscreen.rules
sudo udevadm control --reload && sudo udevadm trigger && sudo modprobe evdi

# 3. Install
git clone https://github.com/rem029/rem029-jlgscreen ~/jlscreen && cd ~/jlscreen && uv sync

# 4. Start at login
cp contrib/jlscreen.service ~/.config/systemd/user/
systemctl --user enable --now jlscreen
```
The screen then appears in **System Settings → Display & Monitor**: place it where you like.

## Usage
| Command | What it does |
|---|---|
| `uv run jlscreen run [--fps 30]` | Run the virtual monitor (what the service does) |
| `uv run jlscreen info` | Show the screen's model, firmware, size and brightness |
| `uv run jlscreen test` | Show a test picture for 10 s |
| `uv run jlscreen brightness 0-100` | Set brightness (stop the service first) |

Service: `systemctl --user restart jlscreen`, log: `journalctl --user -u jlscreen -n 20`.

## Credits
Protocol from [Jungle-Leopard-PC-information-screen-Linux](https://github.com/richardaj-lgtm/Jungle-Leopard-PC-information-screen-Linux) (MIT).
Idea similar to [JungleDesktop](https://github.com/The-Geek-Freaks/JungleDesktop), which is X11-only on Linux.

## License
MIT
