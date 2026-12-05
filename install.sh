#!/usr/bin/env bash
# jlscreen installer: Jungle Leopard USB case screen -> extended monitor (Linux, Wayland).
#   Install / update:  curl -fsSL https://raw.githubusercontent.com/rem029/rem029-jlgscreen/main/install.sh | bash
#   Uninstall:         curl -fsSL https://raw.githubusercontent.com/rem029/rem029-jlgscreen/main/install.sh | bash -s -- --uninstall
# Options (env vars): JLSCREEN_DIR=~/.jlscreen (install folder), JLSCREEN_NO_SERVICE=1, JLSCREEN_NO_SUDO=1
set -euo pipefail

REPO="https://github.com/rem029/rem029-jlgscreen.git"
DIR="${JLSCREEN_DIR:-$HOME/.jlscreen}"
BIN="$HOME/.local/bin"
UNIT="$HOME/.config/systemd/user/jlscreen.service"

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31mxx\033[0m %s\n' "$*" >&2; exit 1; }

if [ "${1:-}" = "--uninstall" ]; then
    say "Uninstalling jlscreen"
    systemctl --user disable --now jlscreen 2>/dev/null || true
    rm -f "$UNIT" "$BIN/jlscreen"
    systemctl --user daemon-reload 2>/dev/null || true
    rm -rf "$DIR"
    say "Removed $DIR, the launcher and the service."
    echo "   System files stay (remove with sudo if you want):"
    echo "   /etc/udev/rules.d/61-jungle-leopard-screen.rules /etc/udev/rules.d/62-evdi-jlscreen.rules"
    echo "   /etc/modules-load.d/evdi.conf /etc/modprobe.d/evdi-jlscreen.conf"
    exit 0
fi

[ "$(uname -s)" = "Linux" ] || die "This installer is for Linux. On Windows see the README."
command -v git >/dev/null || die "git is missing: install it first."

# 1. uv (Python manager; also fetches Python 3.12 if needed)
if ! command -v uv >/dev/null; then
    if [ -x "$HOME/.local/bin/uv" ]; then export PATH="$HOME/.local/bin:$PATH"
    else say "Installing uv (https://docs.astral.sh/uv)"; curl -LsSf https://astral.sh/uv/install.sh | sh
         export PATH="$HOME/.local/bin:$PATH"; fi
fi

# 2. libevdi (virtual monitor library)
HAVE_EVDI=0
for f in /usr/lib*/libevdi.so* /usr/lib/*/libevdi.so* /usr/local/lib*/libevdi.so*; do [ -e "$f" ] && HAVE_EVDI=1; done
if [ "$HAVE_EVDI" = 0 ]; then
    warn "libevdi not found. Install evdi + libevdi from your distro (e.g. Fedora: 'evdi', Arch: 'evdi', Ubuntu: 'evdi-dkms libevdi0'), then run this again."
    exit 1
fi

# 3. Code: clone or update
if [ -d "$DIR/.git" ]; then
    say "Updating $DIR"; git -C "$DIR" pull --ff-only --quiet
else
    say "Downloading to $DIR"; git clone --quiet --depth 1 "$REPO" "$DIR"
fi
say "Installing Python packages"; (cd "$DIR" && uv sync --quiet)
mkdir -p "$BIN"; ln -sf "$DIR/.venv/bin/jlscreen" "$BIN/jlscreen"

# 4. System setup (one time, needs sudo): serial + evdi access, evdi at boot
put() {  # put <file> <content>: write only if missing, so your own edits are kept
    [ -e "$1" ] && return 0
    echo "   $1"; echo "$2" | sudo tee "$1" >/dev/null; CHANGED=1
}
CHANGED=0
if [ -z "${JLSCREEN_NO_SUDO:-}" ]; then
    NEED=0
    for f in /etc/udev/rules.d/61-jungle-leopard-screen.rules /etc/udev/rules.d/62-evdi-jlscreen.rules \
             /etc/modules-load.d/evdi.conf /etc/modprobe.d/evdi-jlscreen.conf; do [ -e "$f" ] || NEED=1; done
    if [ "$NEED" = 1 ]; then
        say "System setup (sudo asks for your password once)"
        put /etc/udev/rules.d/61-jungle-leopard-screen.rules 'SUBSYSTEM=="tty", ATTRS{idVendor}=="33c3", TAG+="uaccess", ENV{ID_MM_DEVICE_IGNORE}="1"'
        put /etc/udev/rules.d/62-evdi-jlscreen.rules 'SUBSYSTEM=="drm", KERNEL=="card*", DRIVERS=="evdi", TAG+="uaccess"'
        put /etc/modules-load.d/evdi.conf 'evdi'
        put /etc/modprobe.d/evdi-jlscreen.conf 'options evdi initial_device_count=1'
        sudo udevadm control --reload && sudo udevadm trigger
        sudo modprobe evdi || warn "Could not load evdi now; it loads after a reboot."
    fi
fi

# 5. Start at login
if [ -z "${JLSCREEN_NO_SERVICE:-}" ]; then
    say "Enabling the jlscreen user service"
    mkdir -p "$(dirname "$UNIT")"
    sed "s|%h/jlscreen|$DIR|" "$DIR/contrib/jlscreen.service" > "$UNIT"
    systemctl --user daemon-reload
    systemctl --user enable --quiet jlscreen
    systemctl --user restart jlscreen
fi

say "Done. The screen shows up in System Settings -> Display & Monitor."
echo "   jlscreen info | test | brightness 0-100   (log: journalctl --user -u jlscreen -n 20)"
case ":$PATH:" in *":$BIN:"*) ;; *) warn "Add $BIN to your PATH to use the 'jlscreen' command.";; esac
[ "$CHANGED" = 1 ] && warn "If the screen stays dark, reboot once (evdi and udev changes)."
exit 0
