#!/bin/bash
# Builds installer/Output/my-journal_<version>_amd64.deb (Ubuntu, Debian, Mint, Pop!_OS...).
# Needs: Linux with Python 3, PySide6, PyInstaller, cryptography and secretstorage
#   (python3 -m pip install PySide6 pyinstaller cryptography secretstorage), and dpkg-deb.
# Usage: bash installer/build-linux.sh   (BUILD_DIR=... to build somewhere else; it's quicker off a Windows drive)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"
build="${BUILD_DIR:-$here/build-linux}"
version="$(sed -n 's/^APP_VERSION = "\(.*\)"\r\{0,1\}$/\1/p' "$root/journal.pyw" | tr -d '\r')"
echo "Building My Journal $version for Linux"

rm -rf "$build"
mkdir -p "$build/art"

# 1. the icon, as PNGs
python3 "$here/make_art.py" "$build/art" --png -platform offscreen

# 2. the app, with Python packed in (and the sounds and fonts), then the autofill helper beside it
python3 -m PyInstaller "$root/journal.pyw" \
    --name my-journal --windowed --noconfirm --clean \
    --add-data "$root/sounds:sounds" --add-data "$root/fonts:fonts" --add-data "$root/words:words" \
    --distpath "$build/dist" --workpath "$build/work" --specpath "$build" \
    --exclude-module tkinter --exclude-module unittest
python3 -m PyInstaller "$root/autofill_host.py" \
    --name my-journal-autofill --onefile --console --noconfirm \
    --distpath "$build/dist/my-journal" --workpath "$build/work-autofill" --specpath "$build" \
    --exclude-module tkinter --exclude-module unittest
cp -r "$root/browser-extension" "$build/dist/my-journal/browser-extension"

# PyInstaller also packs the build machine's own system libraries (GLib, GTK, X11, keyboard, fonts, OpenSSL...).
# Loaded beside a newer Linux's copies of the same libraries, they crash the app, so take them out and
# use the system's (the package depends on them). Keep only what Linux doesn't have: Qt, PySide, Python,
# and the ICU and FFmpeg that come with Qt. Qt's GTK theme plugin goes too: it's what pulled GTK in.
internal="$build/dist/my-journal/_internal"
for lib in "$internal"/*.so*; do
    case "$(basename "$lib")" in
        libQt6*|libpyside6*|libshiboken6*|libpython3*|libicu*|libavcodec*|libavformat*|libavutil*|libswresample*|libswscale*|*.cpython-*|_*) ;;
        *) rm -f "$lib" ;;
    esac
done
rm -f "$internal/PySide6/Qt/plugins/platformthemes/libqgtk3.so"

# 3. the package: the app in /opt, a command, a menu entry and its icon
pkg="$build/pkg"
mkdir -p "$pkg/DEBIAN" "$pkg/opt" "$pkg/usr/bin" "$pkg/usr/share/applications" "$pkg/usr/share/doc/my-journal"
cp -r "$build/dist/my-journal" "$pkg/opt/my-journal"
ln -s /opt/my-journal/my-journal "$pkg/usr/bin/my-journal"
for size in 16 24 32 48 64 128 256 512; do
    mkdir -p "$pkg/usr/share/icons/hicolor/${size}x${size}/apps"
    cp "$build/art/icon-$size.png" "$pkg/usr/share/icons/hicolor/${size}x${size}/apps/my-journal.png"
done
cat > "$pkg/usr/share/applications/my-journal.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=My Journal
GenericName=Journal
Comment=A journal for your desktop, shaped like a leather-bound book
Exec=/opt/my-journal/my-journal
Icon=my-journal
Terminal=false
Categories=Office;Utility;
Keywords=diary;journal;notes;todo;passwords;
StartupWMClass=my-journal
DESKTOP
cat > "$pkg/usr/share/doc/my-journal/copyright" <<COPYRIGHT
My Journal - https://github.com/morganbanet/my-journal
Fonts in /opt/my-journal/_internal/fonts: Patrick Hand, Dancing Script and Gelasio,
under the SIL Open Font License 1.1 (each licence is beside its font).
COPYRIGHT
size_kb="$(du -sk "$pkg/opt" | cut -f1)"
cat > "$pkg/DEBIAN/control" <<CONTROL
Package: my-journal
Version: $version
Section: utils
Priority: optional
Architecture: amd64
Installed-Size: $size_kb
Depends: libc6, libstdc++6, libgcc-s1, zlib1g, libzstd1, libbz2-1.0, liblzma5, libexpat1, libffi8,
 libssl3t64 | libssl3, libglib2.0-0t64 | libglib2.0-0, libdbus-1-3, libfontconfig1, libfreetype6,
 libpng16-16t64 | libpng16-16, libgssapi-krb5-2, libgl1, libegl1, libdrm2, libwayland-client0,
 libwayland-cursor0, libwayland-egl1, libxkbcommon0, libxkbcommon-x11-0, libx11-6, libx11-xcb1, libxcb1,
 libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render0,
 libxcb-render-util0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-util1, libxcb-xfixes0, libxcb-xkb1,
 libxcb-glx0, libxext6, libxrandr2, libxrender1, libpulse0, libva2, libva-drm2
Recommends: gnome-keyring | kwalletmanager
Maintainer: My Journal <noreply@users.noreply.github.com>
Homepage: https://github.com/morganbanet/my-journal
Description: A journal for your desktop, shaped like a leather-bound book
 Write straight onto the ruled pages of a book that sits open on your desktop,
 with a to-do list, a shopping list, sticky notes and a password book. Your
 journal is kept encrypted, and can be kept in sync through a folder you choose.
CONTROL
chmod 755 "$pkg/DEBIAN" "$pkg/opt/my-journal/my-journal" "$pkg/opt/my-journal/my-journal-autofill"
mkdir -p "$here/Output"
out="$here/Output/my-journal_${version}_amd64.deb"
dpkg-deb --build --root-owner-group "$pkg" "$out" >/dev/null
echo "Done: $out  ($(du -h "$out" | cut -f1))"
