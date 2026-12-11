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

## Install (Linux)
```sh
curl -fsSL https://raw.githubusercontent.com/rem029/rem029-jlgscreen/main/install.sh | bash
```
Run the same line again to **update**. To **uninstall**, add `-s -- --uninstall` after `bash`.

It installs [uv](https://docs.astral.sh/uv/) if needed, puts the app in `~/.jlscreen`, adds the `jlscreen` command, sets up the
udev rules and `evdi` module (asks for your sudo password once) and starts it at login.
You need `evdi` + `libevdi` from your distro (already on Bazzite). Reboot once if the screen stays dark.

Then place the new screen in **System Settings → Display & Monitor**.

<details><summary>Manual install</summary>

```sh
echo 'SUBSYSTEM=="tty", ATTRS{idVendor}=="33c3", TAG+="uaccess", ENV{ID_MM_DEVICE_IGNORE}="1"' | sudo tee /etc/udev/rules.d/61-jungle-leopard-screen.rules
echo 'SUBSYSTEM=="drm", KERNEL=="card*", DRIVERS=="evdi", TAG+="uaccess"' | sudo tee /etc/udev/rules.d/62-evdi-jlscreen.rules
echo evdi | sudo tee /etc/modules-load.d/evdi.conf
echo 'options evdi initial_device_count=1' | sudo tee /etc/modprobe.d/evdi-jlscreen.conf
sudo udevadm control --reload && sudo udevadm trigger && sudo modprobe evdi
git clone https://github.com/rem029/rem029-jlgscreen ~/jlscreen && cd ~/jlscreen && uv sync
cp contrib/jlscreen.service ~/.config/systemd/user/ && systemctl --user enable --now jlscreen
```
</details>

## Usage
| Command | What it does |
|---|---|
| `jlscreen run [--fps N]` | Run the virtual monitor (what the service does). Frame rate = the refresh rate picked for the screen in Display settings ; `--fps` only caps it |
| `jlscreen info` | Show the screen's model, firmware, size and brightness |
| `jlscreen test` | Show a test picture for 10 s |
| `jlscreen brightness 0-100` | Set brightness (stop the service first) |

Service: `systemctl --user restart jlscreen`, log: `journalctl --user -u jlscreen -n 20`.

## Credits
Protocol from [Jungle-Leopard-PC-information-screen-Linux](https://github.com/richardaj-lgtm/Jungle-Leopard-PC-information-screen-Linux) (MIT).
Idea similar to [JungleDesktop](https://github.com/The-Geek-Freaks/JungleDesktop), which is X11-only on Linux.

## License
MIT

## Frame rate (refresh rate)

jlscreen sends frames at the refresh rate picked for the screen in Display settings (on Linux).
The screen only reports 60 Hz, and KDE hides modes smaller than 640x480 that the screen does not mark as preferred, so add the other rates once as KDE custom modes:

```
for r in 50 40 30 20 15 10; do kscreen-doctor output.DVI-I-1.addCustomMode.1920.462.${r}000.full; done
```

Then pick one in System Settings → Display & Monitor → the Jungle Leopard screen → Refresh rate, or `kscreen-doctor output.DVI-I-1.mode.<id>` (ids: `kscreen-doctor -o`). KDE remembers it. A lower rate also makes KDE redraw that screen less often. Remove a custom mode: `kscreen-doctor output.DVI-I-1.removeCustomMode.<index>`.
