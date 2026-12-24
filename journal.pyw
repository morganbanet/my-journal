"""My Journal — a desktop journal shaped like a real leather-bound book lying open on your screen.

The window *is* the book: no frame, no box, just the cover and pages with smooth,
anti-aliased edges. Write straight onto the ruled pages, turn pages by clicking the
curled corners, and use the tabs for the to-do list, sticky notes and settings.

Needs PySide6:   python -m pip install PySide6   (on Linux, also: python -m pip install cryptography secretstorage)
Run it by double-clicking this file, or from a terminal:  python journal.pyw
Everything is saved automatically to data/journal.json next to this file.
"""
import datetime as dt
import itertools
import json
import re
import math
import os
import random
import sys
import time
import uuid
import zlib
import secrets
import shutil
import string
import hashlib
import hmac
import base64
import ctypes
import gc
import threading

from PySide6.QtCore import QProcess, QStandardPaths, QMimeData, QByteArray, Qt, QObject, QEvent, Signal, QUrl, QPoint, QPointF, QRect, QRectF, QTimer, QAbstractAnimation, QCoreApplication, QEasingCurve, QLocale, QTime
from PySide6.QtGui import (QDesktopServices, QColor, QPainter, QPainterPath, QPen, QFont, QFontMetricsF, QFontDatabase,
                           QLinearGradient, QRadialGradient, QPixmap, QImage, QTransform, QPolygonF, QBrush,
                           QTextBlockFormat, QTextCursor, QTextDocument, QShortcut, QKeySequence, QSyntaxHighlighter, QTextCharFormat,
                           QGuiApplication, QPalette, QIcon, QCursor, QTextLayout, QTextOption, QMouseEvent)
from PySide6.QtWidgets import (QApplication, QWidget, QTextEdit, QLineEdit, QCompleter, QPlainTextEdit, QMenu, QToolTip,
                               QSizeGrip, QFrame, QSystemTrayIcon, QDialog, QFileDialog, QGraphicsView, QGraphicsScene, QGraphicsItem)
try:
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
except ImportError:          # only used to keep to one copy of the app running
    QLocalServer = QLocalSocket = None
try:                         # your phone, over the home Wi-Fi
    from PySide6.QtNetwork import QTcpServer, QUdpSocket, QHostAddress, QNetworkInterface, QAbstractSocket
except ImportError:
    QTcpServer = None
try:
    from PySide6.QtMultimedia import QSoundEffect
except ImportError:          # typing sounds are optional
    QSoundEffect = None

APP_VERSION = "1.3.11"
APP_DIR = os.path.dirname(os.path.abspath(__file__))
IS_WIN = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")
OS_ACCOUNT = "your Windows account" if IS_WIN else "your account on this computer"
FROZEN = getattr(sys, "frozen", False)                # running from the installed app, not the script
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)           # where the sounds are packed
if FROZEN and not IS_WIN:   # installed on Linux: ~/.local/share/my-journal
    _home = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "my-journal")
elif FROZEN:    # installed: keep the journal in your own user folder, not next to the program
    _appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    _home = os.path.join(_appdata, "My Journal")
    _old_home = os.path.join(_appdata, "Deer Journal")    # where the short-lived "Deer Journal" builds kept it
    if not os.environ.get("JOURNAL_DATA") and not os.path.exists(_home) and os.path.isdir(_old_home):
        try:
            os.replace(_old_home, _home)
        except OSError:
            _home = _old_home
else:           # run as a script: keep it in data/ next to journal.pyw
    _home = os.path.join(APP_DIR, "data")
DATA_PATH = os.environ.get("JOURNAL_DATA") or os.path.join(_home, "journal.dat")


def local_name(name):
    """A name for a local pipe (Windows) or socket (Linux: in your private runtime folder, not the shared /tmp)."""
    if IS_WIN or os.path.isabs(name):
        return name
    run = os.environ.get("XDG_RUNTIME_DIR")
    if not (run and os.path.isdir(run)):
        run = os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.TempLocation) or "/tmp",
                           f"my-journal-{os.getuid()}")
        os.makedirs(run, mode=0o700, exist_ok=True)
    return os.path.join(run, name)


def pc_name():
    """This computer's name, for "changed on …" notes."""
    if os.environ.get("COMPUTERNAME"):
        return os.environ["COMPUTERNAME"]
    import socket
    return socket.gethostname().split(".")[0]


def open_folder(folder):
    if IS_WIN:
        os.startfile(folder)
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
# before it was encrypted, the journal was kept as plain JSON here; it's locked up and removed on first save
LEGACY_PATH = None if (os.environ.get("JOURNAL_DATA") or FROZEN) else os.path.join(APP_DIR, "data", "journal.json")

# ---------------------------------------------------------------- themes
THEMES = {
    "classic": dict(
        name="Classic", blurb="chestnut leather, crisp cream pages",
        leather="#5b2f22", leather_dark="#4a251b", leather_light="#6e3b2b", edge="#2c150e",
        stitch="#c79a63", brass="#c9a46a",
        paper="#fbf6e9", paper_light="#fffcf4", paper_shade="#d6c9ad", aged="#d2c4a5",
        page_line="#c9bb9a", rule="#cbd8e6", margin="#eab0ab", ink="#25306a", pencil="#8c8270",
        faint="#c4b9a3", red="#a8323a", ribbon="#9b1d2a", select="#f6e2a6",
        tabs=("#6f8fb0", "#7d9f72", "#d3a03f", "#b0736c", "#9a7f9e"), torn=False, texture=0.25),
    "rustic": dict(
        name="Rustic", blurb="worn leather, torn parchment",
        leather="#4a2b1c", leather_dark="#2f1b11", leather_light="#6b4431", edge="#1d0f09",
        stitch="#b8935f", brass="#a3804a",
        paper="#f3e8cb", paper_light="#f8f0dc", paper_shade="#c9b287", aged="#b08a50",
        page_line="#a98a5a", rule="#d5c19a", margin="#c98f7a", ink="#2e1f12", pencil="#85704f",
        faint="#b9a37d", red="#8c2d1f", ribbon="#7a2420", select="#e6d29a",
        tabs=("#7a3426", "#56603a", "#9c6f2a", "#5e3f52", "#4a5a5e"), torn=True, texture=0.6),
    "cafe": dict(
        name="Café", blurb="kraft cover, washi tape, tea-tag bookmark",
        style="cafe",
        leather="#a8794c", leather_dark="#8c6238", leather_light="#c49a69", edge="#5a3b22",
        spine="#3f2b22", stitch="#ead6b4", brass="#c27c4e",
        paper="#fbf4e6", paper_light="#fffaf1", paper_shade="#dcc7a8", aged="#cdb08a",
        page_line="#c9ae8a", rule="#e0cdb2", margin="#cf8f78", ink="#3b2a22", pencil="#8d7462",
        faint="#c7b29b", red="#b4553f", ribbon="#7f9c76", select="#f1dfc4",
        tabs=("#d08c6e", "#8ea77f", "#dcab55", "#ad8fb3", "#8fa3bf"), torn=False, texture=0.0),
}

SECTIONS = [("journal", "Journal"), ("todo", "To-Do"), ("notes", "Sticky Notes"), ("passwords", "Passwords"),
            ("settings", "Settings")]

NOTE_SIZE = (290, 263)                # the default size of a new sticky note
OLD_NOTE_SIZES = ((250, 230), (310, 320))

NOTE_COLORS = {
    "Cream": "#f6ebcd",
    "Rose": "#ecc5b8",
    "Sage": "#cfd9b0",
    "Blue": "#c8d6dc",
    "Lavender": "#d8cfdc",
    "Peach": "#f0cfa4",
}

class Autofill:
    """Filling logins in the browser: the My Journal autofill extension talks to a small helper program
    (autofill_host.py, my-journal-autofill.exe when installed), which talks to this app over a local pipe."""
    HOST = "com.myjournal.autofill"
    EXTENSION_ID = "pafdhmmohmjpkfbmonfjoakjpefjopdo"      # fixed by the "key" in the extension's manifest
    FIREFOX_ID = "autofill@my-journal.app"                 # its id in Firefox (manifest.firefox.json)
    FIREFOX_REG_KEY = r"Software\Mozilla\NativeMessagingHosts"
    XPI = "my-journal-autofill-firefox.xpi"
    # the browsers it can be added to: (key, name, its extensions page, its programs on Windows / Linux)
    BROWSERS = [("chrome", "Chrome", "chrome://extensions", ["chrome.exe"], ["google-chrome", "google-chrome-stable"]),
                ("edge", "Edge", "edge://extensions", ["msedge.exe"], ["microsoft-edge", "microsoft-edge-stable"]),
                ("brave", "Brave", "brave://extensions", ["brave.exe"], ["brave-browser", "brave"]),
                ("vivaldi", "Vivaldi", "vivaldi://extensions", ["vivaldi.exe"], ["vivaldi", "vivaldi-stable"]),
                ("chromium", "Chromium", "chrome://extensions", [], ["chromium", "chromium-browser"]),
                ("firefox", "Firefox", "about:debugging#/runtime/this-firefox", ["firefox.exe"], ["firefox"])]
    # where Chrome, Edge and Chromium look for helper programs (Brave, Opera and Vivaldi use Chrome's)
    REG_KEYS = [r"Software\Google\Chrome\NativeMessagingHosts",
                r"Software\Chromium\NativeMessagingHosts",
                r"Software\Microsoft\Edge\NativeMessagingHosts"]
    # on Linux, each browser looks in a folder of its own (for the ones that are installed)
    LINUX_DIRS = ["google-chrome", "google-chrome-beta", "chromium", "BraveSoftware/Brave-Browser",
                  "microsoft-edge", "vivaldi"]
    available = IS_WIN or IS_LINUX
    managed = available and not os.environ.get("JOURNAL_DATA")   # a test copy leaves the browsers alone

    @staticmethod
    def pipe_name():
        if os.environ.get("MYJOURNAL_AUTOFILL_PIPE"):
            return local_name(os.environ["MYJOURNAL_AUTOFILL_PIPE"])
        import getpass
        name = "MyJournalAutofill-" + getpass.getuser()
        if os.environ.get("JOURNAL_DATA"):
            name += "-" + hashlib.sha256(os.path.abspath(os.environ["JOURNAL_DATA"]).encode("utf-8")).hexdigest()[:10]
        return local_name(name)

    @staticmethod
    def extension_dir():
        if FROZEN:
            return os.path.join(os.path.dirname(sys.executable), "browser-extension")
        return os.path.join(APP_DIR, "browser-extension")

    @classmethod
    def helper_command(cls, folder):
        """The program the browser starts: the installed helper, or a little .bat running the script."""
        if FROZEN:
            return os.path.join(os.path.dirname(sys.executable), "my-journal-autofill" + (".exe" if IS_WIN else ""))
        if not IS_WIN:                                  # a little shell script running the helper with this Python
            sh = os.path.join(folder, "my-journal-autofill.sh")
            write_file(sh, f'#!/bin/sh\nexec "{sys.executable}" -u "{os.path.join(APP_DIR, "autofill_host.py")}" "$@"\n'
                       .encode("utf-8"))
            os.chmod(sh, 0o755)
            return sh
        exe = os.path.join(os.path.dirname(sys.executable), "python.exe")   # a console one: it talks over stdio
        if not os.path.exists(exe):
            exe = sys.executable
        bat = os.path.join(folder, "my-journal-autofill.bat")
        write_file(bat, f'@echo off\r\n"{exe}" -u "{os.path.join(APP_DIR, "autofill_host.py")}" %*\r\n'.encode("utf-8"))
        return bat

    @classmethod
    def host_manifests(cls, folder):
        """What tells each kind of browser about the helper: (Chromium's, Firefox's), as JSON bytes. Firefox
        names the extension by its id where Chromium browsers give its address."""
        base = {"name": cls.HOST, "description": "My Journal autofill", "path": cls.helper_command(folder), "type": "stdio"}
        chromium = dict(base, allowed_origins=[f"chrome-extension://{cls.EXTENSION_ID}/"])
        firefox = dict(base, allowed_extensions=[cls.FIREFOX_ID])
        return json.dumps(chromium, indent=1).encode("utf-8"), json.dumps(firefox, indent=1).encode("utf-8")

    @staticmethod
    def firefox_host_dirs(home=None):
        """Where Firefox on Linux looks for helpers: ~/.mozilla (Firefox installed the usual way, and the Snap,
        which asks the desktop to start the helper for it), and the Snap's own copy of it."""
        home = home or os.path.expanduser("~")
        out = [os.path.join(home, ".mozilla", "native-messaging-hosts")]
        if os.path.isdir(os.path.join(home, "snap", "firefox")):
            out.append(os.path.join(home, "snap", "firefox", "common", ".mozilla", "native-messaging-hosts"))
        return out

    @classmethod
    def has_firefox_linux(cls, home=None):
        home = home or os.path.expanduser("~")
        return bool(shutil.which("firefox")) or os.path.isdir(os.path.join(home, ".mozilla")) or \
            os.path.isdir(os.path.join(home, "snap", "firefox"))

    @classmethod
    def register(cls, folder):
        """Tell the browsers where the helper is. Done at every start, so it follows the app if it moves."""
        if not cls.managed:
            return False
        try:
            os.makedirs(folder, exist_ok=True)
            chromium, firefox = cls.host_manifests(folder)
            manifest = os.path.join(folder, cls.HOST + ".json")
            write_file(manifest, chromium)
            if not IS_WIN:
                config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
                for browser in cls.LINUX_DIRS:
                    if os.path.isdir(os.path.join(config, browser)):       # only the browsers you have
                        hosts = os.path.join(config, browser, "NativeMessagingHosts")
                        os.makedirs(hosts, exist_ok=True)
                        write_file(os.path.join(hosts, cls.HOST + ".json"), chromium)
                if cls.has_firefox_linux():
                    for hosts in cls.firefox_host_dirs():
                        os.makedirs(hosts, exist_ok=True)
                        write_file(os.path.join(hosts, cls.HOST + ".json"), firefox)
                return True
            import winreg
            ff_manifest = os.path.join(folder, "firefox", cls.HOST + ".json")
            os.makedirs(os.path.dirname(ff_manifest), exist_ok=True)
            write_file(ff_manifest, firefox)
            for key in cls.REG_KEYS:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + "\\" + cls.HOST) as k:
                    winreg.SetValueEx(k, "", 0, winreg.REG_SZ, manifest)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, cls.FIREFOX_REG_KEY + "\\" + cls.HOST) as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, ff_manifest)
            return True
        except OSError:
            return False

    @classmethod
    def firefox_package(cls, folder):
        """The extension for Firefox, as one file to load: the same scripts, with Firefox's manifest."""
        import io, zipfile
        src = cls.extension_dir()
        out = os.path.join(folder, cls.XPI)
        os.makedirs(folder, exist_ok=True)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(src):
                dirs.sort()
                for name in sorted(files):
                    full = os.path.join(root, name)
                    rel = os.path.relpath(full, src).replace(os.sep, "/")
                    if rel in ("manifest.json", "manifest.firefox.json"):
                        continue
                    info = zipfile.ZipInfo(rel, (2020, 1, 1, 0, 0, 0))    # (the same file each time, for the same scripts)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, open(full, "rb").read())
            info = zipfile.ZipInfo("manifest.json", (2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, open(os.path.join(src, "manifest.firefox.json"), "rb").read())
        data = buf.getvalue()
        try:
            if open(out, "rb").read() == data:       # already made (Firefox may even have it open): leave it be
                return out
        except OSError:
            pass
        write_file(out, data)
        return out

    @classmethod
    def browsers(cls):
        """The browsers on this computer it can be added to: [(key, name, extensions page, program)]."""
        out = []
        for key, name, page, win, linux in cls.BROWSERS:
            exe = None
            if IS_WIN:
                for prog in win:
                    exe = cls.windows_program(prog)
                    if exe:
                        break
            else:
                exe = next((shutil.which(prog) for prog in linux if shutil.which(prog)), None)
            if exe:
                out.append((key, name, page, exe))
        return out

    @staticmethod
    def windows_program(prog):
        """Where Windows says a program is (its "App Paths" entry), if it's installed."""
        import winreg
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + prog) as k:
                    path = winreg.QueryValueEx(k, "")[0].strip('"')
                    if path and os.path.exists(path):
                        return path
            except OSError:
                pass
        return None

    @staticmethod
    def host_of(url):
        from urllib.parse import urlsplit
        u = (url or "").strip()
        if u and "://" not in u:
            u = "https://" + u
        try:
            h = (urlsplit(u).hostname or "").lower().rstrip(".")
        except ValueError:
            return ""
        return h[4:] if h.startswith("www.") else h

    @classmethod
    def login_hosts(cls, login):
        """The sites a login is for: its website, or its name if that's an address (e.g. "github.com")."""
        out = set()
        h = cls.host_of(login.get("url"))
        if h:
            out.add(h)
        site = (login.get("site") or "").strip()
        if not h and "." in site and " " not in site:
            h = cls.host_of(site)
            if h and "." in h:
                out.add(h)
        return out

    # addresses where each subdomain belongs to someone different: those must match exactly
    SHARED = ("github.io", "gitlab.io", "blogspot.com", "herokuapp.com", "netlify.app", "vercel.app", "pages.dev",
              "web.app", "firebaseapp.com", "appspot.com", "azurewebsites.net", "cloudfront.net", "onrender.com",
              "glitch.me", "neocities.org", "wordpress.com", "tumblr.com", "substack.com", "myshopify.com",
              "s3.amazonaws.com", "workers.dev", "fly.dev", "repl.co", "ngrok.io", "ngrok-free.app")
    TWO_PART = ("co", "com", "net", "org", "gov", "ac", "edu", "ltd", "plc", "me", "nhs", "sch", "nic")
    # three-part endings that many separate sites share, like co.uk: universal-credit.service.gov.uk is one site,
    # and the tax service at www.tax.service.gov.uk another
    THREE_PART = ("service.gov.uk", "campaign.gov.uk", "blogspot.co.uk")

    @classmethod
    def base(cls, host):
        """The site's own domain: mail.google.com -> google.com, www.bbc.co.uk -> bbc.co.uk.
        On shared hosting (someone.github.io) and for plain addresses (localhost, 10.0.0.1), the whole host."""
        parts = host.split(".")
        if len(parts) < 2 or host.replace(".", "").isdigit() or ":" in host or "[" in host:
            return host
        for shared in cls.SHARED:
            if host == shared or host.endswith("." + shared):
                return host
        for end in cls.THREE_PART:
            if host.endswith("." + end):
                return ".".join(parts[-4:])
        n = 3 if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in cls.TWO_PART else 2
        return ".".join(parts[-n:])

    @classmethod
    def site_name(cls, host):
        """What an auto-saved login is called: www.amazon.co.uk -> amazon, mail.google.com -> google.
        Shared hosting and plain addresses keep the whole host (someone.github.io, localhost)."""
        b = cls.base(host)
        if b == host and (host.count(".") < 1 or host.replace(".", "").isdigit() or ":" in host or "[" in host
                          or any(host == sh or host.endswith("." + sh) for sh in cls.SHARED)):
            return host
        return b.split(".")[0] or host

    # words around a site's name in a sign-in page's title: "Sign in to your PayPal account", "Sign in - Google Accounts"
    LOGIN_WORDS = re.compile(
        r"\b(?:single\s+sign[\s-]?on|sign[\s-]?in|sign[\s-]?on|sign[\s-]?up|log[\s-]?in|log[\s-]?on|login|logon|signin|"
        r"my\s+account|accounts?|welcome|identity|authentication|authenticate|verification|verify|sso|portal|"
        r"to\s+continue|continue|password|secure|page|home|your|with|to|of\s+the|for)\b", re.I)

    @classmethod
    def page_name(cls, host, names):
        """What the page calls its site, if it plainly is this site: "Open University" for ou-identity.open.ac.uk
        titled "Sign in | The Open University". Its own og:site_name first, then the parts of its title.
        None if nothing fits, and the login is named after the address instead."""
        label = re.sub(r"[^a-z0-9]", "", cls.site_name(host).lower())
        if not label or label == host.replace(".", "") or len(label) < 2:
            return None
        for raw in names or []:
            raw = re.sub(r"[\x00-\x1f\x7f]", "", str(raw or ""))[:150]
            picks = []
            for part in re.split(r"\s+[|\-\u2013\u2014\u00b7:\u2022»›]\s+|\s*[|\u00b7\u2022»›]\s*", raw):
                name = cls.LOGIN_WORDS.sub(" ", part)
                name = re.sub(r"^\s*the\s+", "", re.sub(r"\s+", " ", name), flags=re.I).strip(" -–—:|·,.!?'\"")
                if re.fullmatch(r"[\w-]+(\.[a-z]{2,})+", name, re.I):       # "reddit.com": the address again
                    name = name.split(".")[0]
                key = re.sub(r"[^a-z0-9]", "", name.lower())
                if (name and len(name) <= 40 and len(name.split()) <= 5 and key
                        and (label in key or (len(key) >= 3 and key in label))):
                    picks.append(name)
            if picks:
                return min(picks, key=len)
        return None

    @classmethod
    def fits(cls, login, page_host):
        return bool(page_host) and cls.base(page_host) in {cls.base(h) for h in cls.login_hosts(login)}

    @staticmethod
    def tag(host):
        """A one-way code for a site, so locked logins can say "there's one for this site" without saying which."""
        return hashlib.sha256(("my-journal-autofill:" + host).encode("utf-8")).hexdigest()[:20]


# ---------------------------------------------------------------- your phone, over the home Wi-Fi
def qr_matrix(data):
    """A QR code for some bytes (byte mode, medium error correction, versions 1-10): rows of True for dark."""
    ECC = (10, 16, 26, 18, 24, 16, 18, 22, 22, 26)            # error-correction bytes per block, level M
    BLOCKS = (1, 1, 1, 2, 2, 4, 4, 4, 5, 5)

    def raw_bytes(ver):
        n = (16 * ver + 128) * ver + 64
        if ver >= 2:
            a = ver // 7 + 2
            n -= (25 * a - 10) * a - 55
            if ver >= 7:
                n -= 36
        return n // 8

    for ver in range(1, 11):
        cap = raw_bytes(ver) - ECC[ver - 1] * BLOCKS[ver - 1]
        if 4 + (8 if ver < 10 else 16) + 8 * len(data) <= cap * 8:
            break
    else:
        raise ValueError("too long for a QR code")
    bits = []

    def put(v, n):
        bits.extend((v >> i) & 1 for i in range(n - 1, -1, -1))
    put(4, 4)
    put(len(data), 8 if ver < 10 else 16)
    for b in data:
        put(b, 8)
    put(0, min(4, cap * 8 - len(bits)))
    put(0, -len(bits) % 8)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < cap:
        words.append(pad)
        pad ^= 0xEC ^ 0x11
    # Reed-Solomon over GF(256)
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):
        exp[i], log[x] = x, i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    mul = lambda a, b: 0 if a == 0 or b == 0 else exp[log[a] + log[b]]
    n_ecc, n_blocks, raw = ECC[ver - 1], BLOCKS[ver - 1], raw_bytes(ver)
    gen = [1]
    for i in range(n_ecc):                    # (x - a^0)(x - a^1)...: highest power first
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g
            nxt[j + 1] ^= mul(g, exp[i])
        gen = nxt
    short = n_blocks - raw % n_blocks
    short_len = raw // n_blocks
    blocks, k = [], 0
    for i in range(n_blocks):
        dlen = short_len - n_ecc + (0 if i < short else 1)
        dat = words[k:k + dlen]
        k += dlen
        rem = [0] * n_ecc
        for b in dat:
            f = b ^ rem[0]
            rem = rem[1:] + [0]
            for j in range(n_ecc):
                rem[j] ^= mul(gen[j + 1], f)
        blocks.append((dat, rem))
    out = []
    for i in range(short_len - n_ecc + 1):
        for dat, _ in blocks:
            if i < len(dat):
                out.append(dat[i])
    for i in range(n_ecc):
        for _, rem in blocks:
            out.append(rem[i])
    size = ver * 4 + 17
    dark = [[False] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def setf(x, y, v):
        dark[y][x], fixed[y][x] = bool(v), True
    for i in range(size):                      # timing
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):      # finders, with their light borders
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                xx, yy = cx + dx, cy + dy
                if 0 <= xx < size and 0 <= yy < size:
                    d = max(abs(dx), abs(dy))
                    setf(xx, yy, d not in (2, 4))
    if ver > 1:                                # alignment patterns
        na = ver // 7 + 2
        step = (ver * 8 + na * 3 + 5) // (na * 4 - 4) * 2
        pos = [6] + sorted(size - 7 - i * step for i in range(na - 1))
        for i, ax in enumerate(pos):
            for j, ay in enumerate(pos):
                if (i, j) in ((0, 0), (0, na - 1), (na - 1, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        setf(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)

    def format_bits(mask):
        d = (0 << 3) | mask                    # level M is 00
        r = d
        for _ in range(10):
            r = (r << 1) ^ ((r >> 9) * 0x537)
        b = (d << 10 | r) ^ 0x5412
        bit = lambda i: (b >> i) & 1
        for i in range(6):
            setf(8, i, bit(i))
        setf(8, 7, bit(6))
        setf(8, 8, bit(7))
        setf(7, 8, bit(8))
        for i in range(9, 15):
            setf(14 - i, 8, bit(i))
        for i in range(8):
            setf(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            setf(8, size - 15 + i, bit(i))
        setf(8, size - 8, 1)
    format_bits(0)                             # (reserves its places; drawn for real once the mask is chosen)
    if ver >= 7:
        r = ver
        for _ in range(12):
            r = (r << 1) ^ ((r >> 11) * 0x1F25)
        b = ver << 12 | r
        for i in range(18):
            v = (b >> i) & 1
            a, c = size - 11 + i % 3, i // 3
            setf(a, c, v)
            setf(c, a, v)
    i, total = 0, len(out) * 8
    right = size - 1
    while right >= 1:                          # the zigzag, two columns at a time
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if (right + 1) & 2 == 0 else vert
                if not fixed[y][x] and i < total:
                    dark[y][x] = bool((out[i >> 3] >> (7 - (i & 7))) & 1)
                    i += 1
        right -= 2
    masks = (lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
             lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
             lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
             lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0)

    def flip(m):
        for y in range(size):
            for x in range(size):
                if not fixed[y][x] and masks[m](x, y):
                    dark[y][x] = not dark[y][x]

    def penalty():
        score = 0
        lines = dark + [list(c) for c in zip(*dark)]
        for ln in lines:
            run, prev = 0, None
            for v in ln:
                run = run + 1 if v == prev else 1
                prev = v
                if run == 5:
                    score += 3
                elif run > 5:
                    score += 1
            s = "".join("1" if v else "0" for v in ln)
            score += 40 * (s.count("10111010000") + s.count("00001011101"))
        for y in range(size - 1):
            for x in range(size - 1):
                if dark[y][x] == dark[y][x + 1] == dark[y + 1][x] == dark[y + 1][x + 1]:
                    score += 3
        n = sum(map(sum, dark))
        score += abs(n * 20 - size * size * 10) // (size * size) * 10
        return score
    best = None
    for m in range(8):
        flip(m)
        format_bits(m)
        sc = penalty()
        if best is None or sc < best[0]:
            best = (sc, m)
        flip(m)
    flip(best[1])
    format_bits(best[1])
    return dark


def login_stamp():
    """When a login was last changed, to the second (UTC): which copy wins when your phone and PC both changed it."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def merge_gone(a, b):
    """Deleted logins, {id: when}, from both sides: the later time each, forgetting those over a year old."""
    out = dict(a or {})
    for k, v in (b or {}).items():
        if isinstance(k, str) and isinstance(v, str) and v > out.get(k, ""):
            out[k] = v
    old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=400)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {k: v for k, v in out.items() if v >= old}


LOGIN_FIELDS = ("site", "user", "password", "url", "group", "notes")


def stamp_login(e, old, now=None):
    """Note which of a login's fields just changed (from old, a copy of them before), and when: so when your
    phone and PC both changed it, each field is kept as it was changed last. Returns whether any did."""
    now = now or login_stamp()
    changed = [f for f in LOGIN_FIELDS if (e.get(f) or "") != (old.get(f) or "")]
    if changed:
        st = e.get("stamps") if isinstance(e.get("stamps"), dict) else {}
        e["stamps"] = dict(st, **{f: now for f in changed})
        e["edited"] = now
    return bool(changed)


def merge_login(mine, theirs):
    """The same login changed here and on a phone, put together field by field: each field as it was changed
    last (a password changed on the phone and the notes here: both kept). A field neither noted a change to
    goes with the copy changed last (this PC's on a tie)."""
    em, et = mine.get("edited") or "", theirs.get("edited") or ""
    later = theirs if et > em else mine
    sm = mine.get("stamps") if isinstance(mine.get("stamps"), dict) else {}
    st = theirs.get("stamps") if isinstance(theirs.get("stamps"), dict) else {}
    out = dict(later)
    stamps = {}
    for f in LOGIN_FIELDS:
        tm, tt = str(sm.get(f) or ""), str(st.get(f) or "")
        src = mine if tm > tt else theirs if tt > tm else later
        if f in src:
            out[f] = src[f]
        else:
            out.pop(f, None)
        if max(tm, tt):
            stamps[f] = max(tm, tt)
    if stamps:
        out["stamps"] = stamps
    else:
        out.pop("stamps", None)
    out["edited"] = max(em, et)
    return out


def merge_logins(mine, theirs, gone):
    """This PC's logins and a phone's together: a login changed on both put together field by field (each field
    as it was changed last), leaving out any deleted since."""
    out = {}
    for e in list(mine):
        out[e["id"]] = e
    for e in theirs:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str):
            continue
        cur = out.get(e["id"])
        if cur is None:
            out[e["id"]] = e
        elif e != cur:
            out[e["id"]] = merge_login(cur, e)
    return [e for k, e in out.items() if not (k in gone and gone[k] >= (e.get("edited") or ""))]


class PhoneLink:
    """Your phone keeps a copy of your logins, and the two keep in step over your Wi-Fi (both ways).
    Paired once by a QR code that carries a secret only the two of them know; every message between them is
    sealed with it (AES-256-GCM), and the logins inside are still sealed with your journal's password."""
    PORT = 47390                  # TCP for syncing, UDP for "where are you?" (on a new address)
    VERSION = 1

    @staticmethod
    def msg_key(secret):
        return hmac.new(secret, b"my-journal phone link 1", hashlib.sha256).digest()

    @classmethod
    def seal(cls, secret, phone, way, obj):
        nonce = secrets.token_bytes(12)
        body, tag = Vault.aes_gcm(cls.msg_key(secret), nonce, json.dumps(obj).encode("utf-8"),
                                  ("MJ1|" + way + "|" + phone).encode())
        return {"phone": phone, "nonce": base64.b64encode(nonce).decode(), "box": base64.b64encode(body + tag).decode()}

    @classmethod
    def open(cls, secret, phone, way, msg):
        box = base64.b64decode(msg["box"])
        if len(box) < 16:
            raise BadPassword()
        data = Vault.aes_gcm(cls.msg_key(secret), base64.b64decode(msg["nonce"]), box[:-16],
                             ("MJ1|" + way + "|" + phone).encode(), box[-16:])
        return json.loads(data.decode("utf-8"))

    @staticmethod
    def addresses():
        """This PC's addresses on the home network (IPv4)."""
        out = []
        if QTcpServer is None:
            return out
        for iface in QNetworkInterface.allInterfaces():
            fl = iface.flags()
            if not (fl & QNetworkInterface.InterfaceFlag.IsUp and fl & QNetworkInterface.InterfaceFlag.IsRunning) \
                    or fl & QNetworkInterface.InterfaceFlag.IsLoopBack:
                continue
            for entry in iface.addressEntries():
                a = entry.ip()
                if a.protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol and not a.isLoopback():
                    t = a.toString()
                    if t.startswith(("10.", "192.168.")) or re.match(r"172\.(1[6-9]|2\d|3[01])\.", t):
                        out.append(t)
        return out

    @staticmethod
    def pair_text(pc, phone, secret, port, addrs):
        """What the pairing QR code says."""
        return "MJP1|" + pc + "|" + phone + "|" + base64.urlsafe_b64encode(secret).decode().rstrip("=") + "|" + \
            str(port) + "|" + ",".join(addrs[:4])


class Autostart:
    """Starting with Windows, through the per-user Run key in the registry (no admin rights needed);
    on Linux, an entry in ~/.config/autostart."""
    KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    NAME = "MyJournal"
    OLD_NAMES = ("DeerJournal",)        # what the short-lived "Deer Journal" builds called the entry
    available = IS_WIN or IS_LINUX
    # a copy pointed at other data (JOURNAL_DATA) leaves the real sign-in entry alone
    managed = available and not os.environ.get("JOURNAL_DATA")

    @staticmethod
    def command():
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}" --startup'
        exe = sys.executable
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")   # no console window
        return f'"{pyw if os.path.exists(pyw) else exe}" "{os.path.abspath(__file__)}" --startup'

    @classmethod
    def desktop_file(cls):
        return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                            "autostart", "my-journal.desktop")

    @classmethod
    def apply(cls, on):
        """Add, refresh or remove the entry. Returns False if Windows wouldn't let us."""
        if not cls.managed:
            return True
        if not IS_WIN:
            path = cls.desktop_file()
            try:
                if on:
                    exe = sys.executable if FROZEN else f'"{sys.executable}" "{os.path.abspath(__file__)}"'
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    write_file(path, ("[Desktop Entry]\nType=Application\nName=My Journal\n"
                                      "Comment=Wait quietly in the tray when you log in\n"
                                      f"Exec={exe} --startup\nIcon=my-journal\nTerminal=false\n"
                                      "X-GNOME-Autostart-enabled=true\n").encode("utf-8"))
                elif os.path.exists(path):
                    os.remove(path)
                return True
            except OSError:
                return False
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cls.KEY, 0, winreg.KEY_SET_VALUE) as k:
                for old in cls.OLD_NAMES:
                    try:
                        winreg.DeleteValue(k, old)
                    except FileNotFoundError:
                        pass
                if on:
                    winreg.SetValueEx(k, cls.NAME, 0, winreg.REG_SZ, cls.command())
                else:
                    try:
                        winreg.DeleteValue(k, cls.NAME)
                    except FileNotFoundError:
                        pass
            return True
        except OSError:
            return False


DEFAULT_SETTINGS = {"theme": "classic", "rules": True, "margin": True, "title_page": True, "newest_first": False,
                    "typing_sounds": True, "page_sound": True, "volume": 0.6, "autostart": True, "ask_password": False,
                    "lock_minimize": False, "lock_close": False, "lock_idle": 0, "time_stamps": True}
LOCK_IDLE_CHOICES = (0, 5, 10, 15, 25)       # minutes left alone before the book locks itself (0: never)

STAMP_RE = re.compile(r"^\s*(\d{1,2})[:.](\d{2})\s*(?:([ap])\.?\s*m\.?)?\s*$", re.I)


def stamp_minutes(m):
    """A time stamp's time, in minutes after midnight."""
    h, mi = int(m.group(1)), int(m.group(2))
    if m.group(3):
        h = h % 12 + (12 if m.group(3).lower() == "p" else 0)
    return h * 60 + mi


def find_stamps(text):
    """The time stamps on a page, each a line of its own: [(start, end, minutes, how it's written)]."""
    out, pos = [], 0
    for line in text.split("\n"):
        m = STAMP_RE.match(line)
        if m and int(m.group(2)) < 60 and int(m.group(1)) < 24:
            out.append((pos, pos + len(line), stamp_minutes(m), line.strip()))
        pos += len(line) + 1
    return out


def time_text(t):
    """A time (a datetime.time or datetime) written the way Windows is set to write times: 9:42 pm, or 21:42."""
    q = QTime(t.hour, t.minute)
    text = QLocale.system().toString(q, QLocale.FormatType.ShortFormat)
    text = re.sub(r"\s*([AaPp])\.?\s*[Mm]\.?$", lambda m: " " + m.group(1).lower() + "m", text.strip())
    m = STAMP_RE.match(text)
    if not m or stamp_minutes(m) != t.hour * 60 + t.minute:
        text = f"{t.hour:02d}:{t.minute:02d}"
    return text


def done_day(iso):
    """The day a task was done, as a Done heading: "Today", "Yesterday", "Monday 14 December" (with the year if
    it's not this one), or "Some time ago" if it doesn't say."""
    try:
        when = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return "Some time ago"
    days = (dt.date.today() - when.date()).days
    if days == 0:
        return "Today"
    if days == 1:
        return "Yesterday"
    name = f"{when:%A} {when.day} {when:%B}"
    return name if when.year == dt.date.today().year else f"{name} {when.year}"


def when_text(iso):
    """When a task was done, short: "today, 21:42", "yesterday, 9:05 am", "14 Dec, 18:30", "3 Mar 2025"."""
    try:
        when = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    days = (dt.date.today() - when.date()).days
    if days == 0:
        day = "today"
    elif days == 1:
        day = "yesterday"
    elif when.year == dt.date.today().year:
        day = f"{when.day} {when:%b}"
    else:
        return f"{when.day} {when:%b} {when.year}"
    return f"{day}, {time_text(when)}"


def now_stamp():
    """The time now, written the way Windows is set to write times (9:42 pm, or 21:42)."""
    t = QTime.currentTime()
    text = QLocale.system().toString(t, QLocale.FormatType.ShortFormat)
    text = re.sub(r"\s*([AaPp])\.?\s*[Mm]\.?$", lambda m: " " + m.group(1).lower() + "m", text.strip())
    m = STAMP_RE.match(text)
    if not m or stamp_minutes(m) != t.hour() * 60 + t.minute():
        text = f"{t.hour():02d}:{t.minute():02d}"
    return text


TIMES_OF_DAY = {"morning": [(300, 719)], "afternoon": [(720, 1019)], "evening": [(1020, 1259)],
                "night": [(1260, 1439), (0, 299)]}


def parse_time_query(q):
    """A search for a time: 9pm, 9:42 pm, 21:42, 9:42 (am or pm), morning… as [(from, to)] minutes, or None."""
    q = q.strip().lower()
    if q.startswith("at "):
        q = q[3:].strip()
    if q in TIMES_OF_DAY:
        return TIMES_OF_DAY[q]
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?\s*([ap])\.?\s*m?\.?", q)
    if m:
        h, ap = int(m.group(1)), m.group(3)
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap == "p" else 0)
        if m.group(2) is None:
            return [(h * 60, h * 60 + 59)]
        mi = int(m.group(2))
        return [(h * 60 + mi, h * 60 + mi)] if mi < 60 else None
    m = re.fullmatch(r"(\d{1,2})[:.](\d{2})", q)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if h > 23 or mi > 59:
            return None
        hours = {h} | ({h + 12} if 1 <= h <= 11 else {0} if h == 12 else set())
        return [(x * 60 + mi, x * 60 + mi) for x in sorted(hours)]
    return None


MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def parse_date_query(q, today=None):
    """A search for a date: today, yesterday, monday, 14 dec, dec 14 2026, 14/12, 2026-12-14… or None.
    With no year, the latest one that isn't in the future."""
    today = today or dt.date.today()
    q = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", q.strip().lower().replace(",", " "))
    q = re.sub(r"\s+", " ", q)
    if q in ("today", "yesterday", "tomorrow"):
        return today + dt.timedelta(days={"today": 0, "yesterday": -1, "tomorrow": 1}[q])
    last = q.startswith("last ")
    word = q[5:] if last else q
    if len(word) >= 3 and word[:3] in WEEKDAYS and (word in ("tues", "thur", "thurs", "weds") or
                                                    "monday tuesday wednesday thursday friday saturday sunday".find(word) >= 0):
        back = (today.weekday() - WEEKDAYS.index(word[:3])) % 7
        return today - dt.timedelta(days=back or (7 if last else 0))

    def make(y, mo, d):
        try:
            when = dt.date(y if y is not None else today.year, mo, d)
        except ValueError:
            return None
        if y is None and when > today:
            try:
                when = when.replace(year=when.year - 1)
            except ValueError:
                return None
        return when

    def year(text):
        if text is None:
            return None
        y = int(text)
        return y + 2000 if y < 100 else y

    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", q)
    if m:
        return make(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2}|\d{4}))?", q)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        month_first = QLocale.system().dateFormat(QLocale.FormatType.ShortFormat).lower().lstrip("d").startswith("m") \
            and not QLocale.system().dateFormat(QLocale.FormatType.ShortFormat).lower().startswith("d")
        d, mo = (b, a) if month_first else (a, b)
        return make(year(m.group(3)), mo, d)
    m = re.fullmatch(r"(\d{1,2}) ([a-z]+)(?: (\d{2}|\d{4}))?", q) or None
    if m and m.group(2)[:3] in MONTHS and "january february march april may june july august september october november december".find(m.group(2)) >= 0:
        return make(year(m.group(3)), MONTHS.index(m.group(2)[:3]) + 1, int(m.group(1)))
    m = re.fullmatch(r"([a-z]+) (\d{1,2})(?: (\d{2}|\d{4}))?", q)
    if m and m.group(1)[:3] in MONTHS and "january february march april may june july august september october november december".find(m.group(1)) >= 0:
        return make(year(m.group(3)), MONTHS.index(m.group(1)[:3]) + 1, int(m.group(2)))
    return None


def long_date(d):
    return f"{d:%A} {d.day} {d:%B} {d.year}"


def snippet_of(text, start, end, before=34):
    """(before, the match, after) from a page, on one line, for a search result."""
    flat = text.replace("\n", " ")
    a = max(0, start - before)
    if a > 0:
        sp = flat.find(" ", a)
        a = sp + 1 if 0 <= sp < start else a
    return ("…" if a > 0 else "") + flat[a:start], flat[start:end], flat[end:end + 120]


def first_words(text):
    """A page's opening words (skipping its time stamps), for a search result."""
    lines = [ln for ln in text.split("\n") if ln.strip() and not STAMP_RE.match(ln)]
    return " ".join(lines)[:140] if lines else ""


def search_journal(app, q):
    """What the Find box shows for what's typed: places to go to (a date, a page) first, then the pages
    that match, newest first. Each is a dict: kind ("go" or "hit", "none" for one that can't be opened),
    date, title, info, snip (before, match, after), sel (where to select on the page, or None)."""
    book, pages = app.book, app.store.journal
    q = q.strip()
    out = []

    def page_info(d, at=None):
        part = book.line_at(pages.get(d.isoformat(), ""), at) // book.lines_per_page() if at is not None else 0
        no = book.page_of(d, part)
        return f"page {no}" if no >= 1 else ""

    if not q:                                        # nothing typed: the latest pages
        for key in sorted(pages, reverse=True)[:60]:
            d = dt.date.fromisoformat(key)
            stamps = find_stamps(pages[key])
            info = " · ".join(x for x in (page_info(d), stamps[-1][3] if stamps else "") if x)
            out.append({"kind": "hit", "date": d, "title": long_date(d), "info": info,
                        "snip": ("", "", first_words(pages[key])), "sel": None})
        return out
    when = parse_date_query(q)
    if when:
        no = book.page_of(when)
        text = pages.get(when.isoformat(), "")
        if no >= 1:
            out.append({"kind": "go", "date": when, "title": f"Go to {long_date(when)}", "info": f"page {no}",
                        "snip": ("", "", first_words(text) or "nothing written"), "sel": None})
        else:
            out.append({"kind": "none", "date": when, "title": long_date(when), "info": "",
                        "snip": ("", "", "before this journal begins" if when < dt.date.today() else "not in the book yet"),
                        "sel": None})
    m = re.fullmatch(r"(?:page|pg|p)\.?\s*(\d{1,6})|#?(\d{1,5})", q, re.I)
    if m:
        no = int(m.group(1) or m.group(2))
        if no >= 1:
            d, part = book.leaf(no)
            out.append({"kind": "go", "date": d, "title": f"Go to page {no}",
                        "info": long_date(d) + (", continued" if part else ""), "part": part,
                        "snip": ("", "", first_words(pages.get(d.isoformat(), "")) or "nothing written"), "sel": None})
    ranges = parse_time_query(q)
    if ranges:                                       # time stamps in that time
        for key in sorted(pages, reverse=True):
            d, text = dt.date.fromisoformat(key), pages[key]
            for start, end, mins, label in find_stamps(text):
                if any(lo <= mins <= hi for lo, hi in ranges):
                    after = first_words(text[end:])
                    out.append({"kind": "hit", "date": d, "title": long_date(d),
                                "info": " · ".join(x for x in (page_info(d, start), label) if x),
                                "snip": ("", label, "  " + after), "sel": (start, end)})
        if q.lower() not in TIMES_OF_DAY:            # "evening" might be a word you wrote, too
            return out
    words = q.lower().split()
    for key in sorted(pages, reverse=True):
        d, text = dt.date.fromisoformat(key), pages[key]
        low = text.lower()
        if not all(w in low for w in words):
            continue
        whole = " ".join(words)                      # where it's written just as typed, if it is
        hit = whole if len(words) > 1 and whole in low else words[0]
        i = low.find(hit)
        stamp = next((x[3] for x in reversed(find_stamps(text)) if x[0] <= i), "")
        count = low.count(hit)
        info = " · ".join(x for x in (page_info(d, i), stamp, f"{count} times" if count > 1 else "") if x)
        out.append({"kind": "hit", "date": d, "title": long_date(d), "info": info,
                    "snip": snippet_of(text, i, i + len(hit)), "sel": (i, i + len(hit))})
    return out


class StampHighlighter(QSyntaxHighlighter):
    """Time stamps written in pencil, so they stand apart from what you wrote."""

    def __init__(self, doc, color):
        super().__init__(doc)
        self.fmt = QTextCharFormat()
        self.fmt.setForeground(color)

    def highlightBlock(self, text):
        if STAMP_RE.match(text):
            self.setFormat(0, len(text), self.fmt)


def group_key(e):
    """A login's group, as compared: "Work" and "work " are the same group. "" for none."""
    return (e.get("group") or "").strip().casefold()


def group_names(entries):
    """{group key: how it's written}: the most common spelling, a capital letter winning a tie."""
    spellings = {}
    for e in entries:
        if group_key(e):
            name = e["group"].strip()
            spellings.setdefault(group_key(e), {}).setdefault(name, 0)
            spellings[group_key(e)][name] += 1
    return {k: max(v, key=lambda n: (v[n], n[:1].isupper(), n)) for k, v in spellings.items()}


VOLUMES = {"typing_sounds": "typing_volume", "page_sound": "page_volume"}     # each sound's switch -> its own volume


def volume_of(settings, key):
    """How loud a sound is, 0-1: "typing_volume" or "page_volume" (journals from before they were separate
    had one "volume" for both)."""
    v = settings.get(key)
    return settings.get("volume", .6) if v is None else v


AA = (QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
      | QPainter.RenderHint.SmoothPixmapTransform)
CENTER = int(Qt.AlignmentFlag.AlignCenter)


# ---------------------------------------------------------------- small helpers
def qc(c, a=255):
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c


def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


def shade(c, f):
    c = QColor(c)
    return QColor(min(255, int(c.red() * f)), min(255, int(c.green() * f)), min(255, int(c.blue() * f)))


def new_id():
    return uuid.uuid4().hex[:10]


def make_path(points):
    path = QPainterPath(QPointF(*points[0]))
    for x, y in points[1:]:
        path.lineTo(x, y)
    path.closeSubpath()
    return path


def wrap_text(fm, text, width):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            pieces = break_word(fm, word, width) if fm.horizontalAdvance(word) > width else [word]
            for j, piece in enumerate(pieces):
                trial = f"{cur} {piece}" if cur else piece
                if j == 0 and (not cur or fm.horizontalAdvance(trial) <= width):
                    cur = trial
                else:
                    if cur:
                        lines.append(cur)
                    cur = piece
        lines.append(cur)
    return lines or [""]


def break_word(fm, word, width):
    """A word too long for a line, in line-sized pieces: broken after a / or - where it can be, else
    between letters."""
    parts, cur = [], ""
    for tok in re.split(r"(?<=[/\\\-–—_.])", word):
        while tok:
            if fm.horizontalAdvance(cur + tok) <= width:
                cur, tok = cur + tok, ""
            elif cur:
                parts.append(cur)
                cur = ""
            else:                                          # wider than the line on its own: as much as fits
                n = 1
                while n < len(tok) and fm.horizontalAdvance(tok[:n + 1]) <= width:
                    n += 1
                parts.append(tok[:n])
                tok = tok[n:]
    if cur:
        parts.append(cur)
    return parts or [word]


def rounded_path(x1, y1, x2, y2, r, step):
    """Points (x, y, normal_x, normal_y) around a rounded rectangle, clockwise."""
    out = []

    def line(ax, ay, bx, by, nx, ny):
        n = max(1, int(math.hypot(bx - ax, by - ay) / step))
        for i in range(n):
            t = i / n
            out.append((ax + (bx - ax) * t, ay + (by - ay) * t, nx, ny))

    def arc(cx, cy, a0):
        n = max(2, int(r * math.pi / 2 / step))
        for i in range(n):
            a = math.radians(a0 + 90 * i / n)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a), math.cos(a), math.sin(a)))

    line(x1 + r, y1, x2 - r, y1, 0, -1)
    arc(x2 - r, y1 + r, -90)
    line(x2, y1 + r, x2, y2 - r, 1, 0)
    arc(x2 - r, y2 - r, 0)
    line(x2 - r, y2, x1 + r, y2, 0, 1)
    arc(x1 + r, y2 - r, 90)
    line(x1, y2 - r, x1, y1 + r, -1, 0)
    arc(x1 + r, y1 + r, 180)
    return out


class Wobble:
    """A smooth, random wobble along an edge: hand-torn paper, worn leather."""

    def __init__(self, rnd, amp, bumps=0, bump_amp=0.0):
        self.terms = [(amp * a, rnd.uniform(0.6, 1.4) * f, rnd.uniform(0, 2 * math.pi))
                      for a, f in ((.5, 1.3), (.3, 3.7), (.2, 8.9), (.15, 23.0), (.08, 51.0))]
        self.bumps = [(rnd.random(), rnd.uniform(.012, .045), rnd.uniform(.45, 1) * bump_amp)
                      for _ in range(bumps)]

    def __call__(self, t):
        v = sum(a * math.sin(2 * math.pi * f * t + p) for a, f, p in self.terms)
        return v + sum(h * math.exp(-((t - c) / w) ** 2) for c, w, h in self.bumps)


def note_tint(T, color):
    """A sticky note's colour as it looks in a theme: aged in Rustic, softened in the Café."""
    if T.torn:
        if QColor(color) == QColor(NOTE_COLORS["Cream"]):
            return QColor(T.paper)              # cream is the very paper the pages are made of
        return mix(color, T.aged, .15)
    if T.cafe:
        return mix(color, T.paper, .2)
    return QColor(color)


def paint_washi_strip(p, cx, cy, tw, th, angle, col, dots, seed):
    """A strip of patterned washi tape with torn, zig-zag ends."""
    rnd = random.Random(seed)
    p.save()
    p.translate(cx, cy)
    p.rotate(angle)
    top = [(-tw / 2 + i * tw / 12, -th / 2 + rnd.uniform(-1, 1)) for i in range(13)]
    rgt = [(tw / 2 + (1.6 if i % 2 else -1.4), -th / 2 + i * th / 6) for i in range(7)]
    bot = [(tw / 2 - i * tw / 12, th / 2 + rnd.uniform(-1, 1)) for i in range(13)]
    lft = [(-tw / 2 + (1.6 if i % 2 else -1.4), th / 2 - i * th / 6) for i in range(7)]
    tape = make_path(top + rgt + bot + lft)
    p.fillPath(tape.translated(0, 1.5), qc("#000000", 18))
    p.fillPath(tape, qc(mix(col, QColor("#ffffff"), .35), 175))
    p.setClipPath(tape, Qt.ClipOperation.IntersectClip)          # (never past the page's own edge)
    p.setPen(Qt.PenStyle.NoPen)
    if dots:
        p.setBrush(qc("#ffffff", 150))
        for i in range(-int(tw / 16) - 1, int(tw / 16) + 2):
            for j in (-1, 1):
                p.drawEllipse(QPointF(i * 8 + (4 if j > 0 else 0), j * th * .23), 1.8, 1.8)
    else:
        p.setPen(QPen(qc(shade(col, .8), 120), 4))
        for i in range(-int(tw / 10) - 2, int(tw / 10) + 3):
            p.drawLine(QPointF(i * 10 - 10, th), QPointF(i * 10 + 10, -th))
    p.restore()


def paint_tack(p, T, cx, cy, r=7.0):
    """A brass thumbtack pressed into the paper."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(qc("#000000", 60))
    p.drawEllipse(QPointF(cx + 2, cy + 3), r, r * .9)
    g = QRadialGradient(QPointF(cx - r * .35, cy - r * .35), r * 1.3)
    g.setColorAt(0, shade(T.brass, 1.6))
    g.setColorAt(.5, shade(T.brass, 1.05))
    g.setColorAt(1, shade(T.brass, .6))
    p.setBrush(g)
    p.setPen(QPen(shade(T.brass, .5), .8))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(qc("#ffffff", 120))
    p.drawEllipse(QPointF(cx - r * .3, cy - r * .35), r * .28, r * .2)


class Theme:
    def __init__(self, key):
        d = THEMES[key]
        self.key, self.name, self.blurb = key, d["name"], d["blurb"]
        self.torn, self.texture = d["torn"], d["texture"]
        self.style = d.get("style", "book")
        self.cafe = self.style == "cafe"
        for k, v in d.items():
            if isinstance(v, str) and v.startswith("#"):
                setattr(self, k, QColor(v))
        self.tabs = [QColor(c) for c in d["tabs"]]
        self.edge1 = mix(self.paper, self.aged, .28)


# ---------------------------------------------------------------- storage
# ---------------------------------------------------------------- keeping it private
class BadPassword(Exception):
    pass


class Vault:
    """Encryption, using what's built into Windows (no extra installs).

    * The journal on disk is locked with Windows' Data Protection (DPAPI): only your Windows
      account on this PC can open it, and you never have to type a password. On Linux, with a key of its
      own kept in your desktop's keyring (or, without one, in a file only your account can read).
    * Backups are locked with a password you choose (scrypt to turn it into a key, then AES-256-GCM),
      so you can restore them on any PC, and nobody can read or quietly change them without it."""
    LOCKED = b"MYJOURNAL-LOCKED\n"
    BACKUP = b"MYJOURNAL-BACKUP\n"
    ENTROPY = b"My Journal \xe2\x80\x94 private pages"    # never change: journals already saved need it
    KEYED = b"K1\n"                                        # (after LOCKED) locked with the Linux key, not DPAPI
    available = IS_WIN or IS_LINUX

    # -- this PC, this Windows account
    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.c_void_p)]

    @classmethod
    def _dpapi(cls, data, protect):
        crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
        fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
        fn.argtypes = [ctypes.POINTER(cls._Blob), ctypes.c_wchar_p, ctypes.POINTER(cls._Blob),
                       ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(cls._Blob)]
        fn.restype = ctypes.c_int
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree.restype = ctypes.c_void_p
        src, ent = ctypes.create_string_buffer(data, len(data)), ctypes.create_string_buffer(cls.ENTROPY, len(cls.ENTROPY))
        out = cls._Blob()
        ok = fn(ctypes.byref(cls._Blob(len(data), ctypes.cast(src, ctypes.c_void_p))),
                "My Journal" if protect else None,
                ctypes.byref(cls._Blob(len(cls.ENTROPY), ctypes.cast(ent, ctypes.c_void_p))),
                None, None, 0x1, ctypes.byref(out))            # 0x1: never show any Windows prompt
        if not ok:
            raise OSError(ctypes.GetLastError(), "Windows couldn't " + ("lock" if protect else "unlock") + " the journal")
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            kernel32.LocalFree(out.pbData)

    @classmethod
    def lock(cls, data):
        if not cls.available:
            return data
        if not IS_WIN:
            nonce = secrets.token_bytes(12)
            body, tag = cls.aes_gcm(cls.local_key(), nonce, zlib.compress(data), cls.LOCKED + cls.KEYED)
            return cls.LOCKED + cls.KEYED + nonce + body + tag
        return cls.LOCKED + cls._dpapi(zlib.compress(data), True)

    @classmethod
    def unlock(cls, raw):
        rest = raw[len(cls.LOCKED):]
        if rest.startswith(cls.KEYED):
            if IS_WIN:
                raise OSError("locked on Linux")
            rest = rest[len(cls.KEYED):]
            try:
                return zlib.decompress(cls.aes_gcm(cls.local_key(create=False), rest[:12], rest[12:-16],
                                                   cls.LOCKED + cls.KEYED, rest[-16:]))
            except BadPassword:
                raise OSError("locked with a different key") from None
        if not IS_WIN:
            raise OSError("locked on Windows")
        return zlib.decompress(cls._dpapi(rest, False))

    # -- Linux: this computer's key, in the keyring if there is one
    _key = None
    KEYRING = {"application": "my-journal", "purpose": "journal-key"}

    @classmethod
    def key_file(cls):
        if os.environ.get("JOURNAL_DATA"):              # a test copy keeps its own key, beside its data
            return os.path.abspath(os.environ["JOURNAL_DATA"]) + ".key"
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        return os.path.join(base, "my-journal-keys", "journal.key")

    @classmethod
    def _keyring(cls, create_with=None):
        """The key from the desktop's keyring (GNOME Keyring, KWallet), or None if there's no keyring."""
        if os.environ.get("JOURNAL_DATA") or os.environ.get("MYJOURNAL_NO_KEYRING"):
            return None
        try:
            import secretstorage
            conn = secretstorage.dbus_init()
            coll = secretstorage.get_default_collection(conn)
            if coll.is_locked():
                coll.unlock()
            if coll.is_locked():
                return None
            for item in coll.search_items(cls.KEYRING):
                return base64.b64decode(item.get_secret())
            if create_with is not None:
                coll.create_item("My Journal", cls.KEYRING, base64.b64encode(create_with), replace=True)
                return create_with
        except Exception:
            return None
        return None

    @classmethod
    def local_key(cls, create=True):
        if cls._key:
            return cls._key
        path = cls.key_file()
        key = None
        if os.path.exists(path):                         # one made before there was a keyring
            with open(path, "rb") as f:
                key = base64.b64decode(f.read().strip())
        if key is None:
            key = cls._keyring()
        if key is None:
            if not create:
                raise OSError("no key for this journal on this computer")
            fresh = secrets.token_bytes(32)
            key = cls._keyring(create_with=fresh)
            if key is None:                               # no keyring: a file only you can read
                os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(base64.b64encode(fresh) + b"\n")
                key = fresh
        cls._key = key
        return key

    # -- password-locked backups: AES-256-GCM through Windows' own crypto library (CNG)
    class _AuthInfo(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint32), ("dwInfoVersion", ctypes.c_uint32),
                    ("pbNonce", ctypes.c_void_p), ("cbNonce", ctypes.c_uint32),
                    ("pbAuthData", ctypes.c_void_p), ("cbAuthData", ctypes.c_uint32),
                    ("pbTag", ctypes.c_void_p), ("cbTag", ctypes.c_uint32),
                    ("pbMacContext", ctypes.c_void_p), ("cbMacContext", ctypes.c_uint32),
                    ("cbAAD", ctypes.c_uint32), ("cbData", ctypes.c_uint64), ("dwFlags", ctypes.c_uint32)]

    @classmethod
    def aes_gcm(cls, key, nonce, data, aad, tag=None):
        """Encrypt (tag=None) -> (ciphertext, tag), or decrypt and check -> plaintext."""
        if not IS_WIN:                                   # the same AES-256-GCM, from the cryptography package
            try:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                from cryptography.exceptions import InvalidTag
            except ImportError:
                raise OSError("Locking needs the cryptography package: python3 -m pip install cryptography") from None
            if tag is None:
                out = AESGCM(key).encrypt(nonce, data, aad)
                return out[:-16], out[-16:]
            try:
                return AESGCM(key).decrypt(nonce, data + tag, aad)
            except InvalidTag:
                raise BadPassword() from None
        bc = ctypes.windll.bcrypt
        for name in ("BCryptOpenAlgorithmProvider", "BCryptSetProperty", "BCryptGenerateSymmetricKey",
                     "BCryptEncrypt", "BCryptDecrypt", "BCryptDestroyKey", "BCryptCloseAlgorithmProvider"):
            getattr(bc, name).restype = ctypes.c_uint32

        def check(status):
            if status == 0xC000A002:                     # STATUS_AUTH_TAG_MISMATCH
                raise BadPassword()
            if status:
                raise OSError(status, f"Windows encryption failed (0x{status:08X})")

        alg, key_h = ctypes.c_void_p(), ctypes.c_void_p()
        check(bc.BCryptOpenAlgorithmProvider(ctypes.byref(alg), ctypes.c_wchar_p("AES"), None, 0))
        try:
            mode = ctypes.create_unicode_buffer("ChainingModeGCM")
            check(bc.BCryptSetProperty(alg, ctypes.c_wchar_p("ChainingMode"), mode, ctypes.sizeof(mode), 0))
            kb = ctypes.create_string_buffer(key, len(key))
            check(bc.BCryptGenerateSymmetricKey(alg, ctypes.byref(key_h), None, 0, kb, len(key), 0))
            try:
                nb = ctypes.create_string_buffer(nonce, len(nonce))
                ab = ctypes.create_string_buffer(aad, len(aad))
                tb = ctypes.create_string_buffer(tag, 16) if tag else ctypes.create_string_buffer(16)
                info = cls._AuthInfo()
                info.cbSize, info.dwInfoVersion = ctypes.sizeof(info), 1
                info.pbNonce, info.cbNonce = ctypes.cast(nb, ctypes.c_void_p), len(nonce)
                info.pbAuthData, info.cbAuthData = ctypes.cast(ab, ctypes.c_void_p), len(aad)
                info.pbTag, info.cbTag = ctypes.cast(tb, ctypes.c_void_p), 16
                src = ctypes.create_string_buffer(data, max(1, len(data)))
                dst = ctypes.create_string_buffer(max(1, len(data)))
                done = ctypes.c_uint32()
                fn = bc.BCryptDecrypt if tag else bc.BCryptEncrypt
                check(fn(key_h, src, len(data), ctypes.byref(info), None, 0, dst, len(data), ctypes.byref(done), 0))
                out = dst.raw[:done.value]
                return out if tag else (out, tb.raw)
            finally:
                bc.BCryptDestroyKey(key_h)
        finally:
            bc.BCryptCloseAlgorithmProvider(alg, 0)

    @staticmethod
    def key_from(password, salt, n, r, p):
        return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=128 * 1024 * 1024, dklen=32)

    KDF = {"kdf": "scrypt", "n": 2 ** 15, "r": 8, "p": 1}

    @classmethod
    def new_key(cls, password):
        """A fresh salt, and the key your password makes with it."""
        salt = secrets.token_bytes(16)
        return cls.key_from(password, salt, cls.KDF["n"], cls.KDF["r"], cls.KDF["p"]), salt

    @classmethod
    def seal(cls, payload, key, salt, **label):
        """Lock with a password's key. The salt goes on the label, so the password alone opens it anywhere."""
        nonce = secrets.token_bytes(12)
        head = {"app": "My Journal", "made": dt.datetime.now().isoformat(timespec="seconds"), **cls.KDF,
                "cipher": "AES-256-GCM", "salt": base64.b64encode(salt).decode(),
                "nonce": base64.b64encode(nonce).decode(), **label}
        top = cls.BACKUP + json.dumps(head).encode() + b"\n"
        body, tag = cls.aes_gcm(key, nonce, zlib.compress(json.dumps(payload, ensure_ascii=False).encode("utf-8")), top)
        return top + body + tag

    @classmethod
    def seal_backup(cls, payload, password):
        key, salt = cls.new_key(password)
        return cls.seal(payload, key, salt)

    @classmethod
    def backup_info(cls, raw):
        """The unencrypted label on a backup (when it was made), or None if it isn't one."""
        if not raw.startswith(cls.BACKUP):
            return None
        try:
            end = raw.index(b"\n", len(cls.BACKUP))
            return json.loads(raw[len(cls.BACKUP):end])
        except ValueError:
            return None

    @classmethod
    def key_for(cls, raw, password):
        head = cls.backup_info(raw)
        return cls.key_from(password, base64.b64decode(head["salt"]), int(head["n"]), int(head["r"]), int(head["p"]))

    @classmethod
    def open_with_key(cls, raw, key):
        head = cls.backup_info(raw)
        if head is None:
            raise ValueError("not a My Journal file")
        end = raw.index(b"\n", len(cls.BACKUP)) + 1
        top, body, tag = raw[:end], raw[end:-16], raw[-16:]
        data = cls.aes_gcm(key, base64.b64decode(head["nonce"]), body, top, tag)   # raises BadPassword
        return json.loads(zlib.decompress(data))

    @classmethod
    def open_backup(cls, raw, password):
        return cls.open_with_key(raw, cls.key_for(raw, password))


def is_pin(secret):
    """Your journal opens with a password (6 characters or more) or a PIN: exactly four digits."""
    return bool(re.fullmatch(r"[0-9]{4}", secret))


class WrongPins:
    """Counts wrong PINs, so nobody can sit and try one after another: after 5 in a row, each one more has to be waited
    for, half a minute at first and up to a quarter of an hour. Kept in a small file beside the journal, so
    starting the app again doesn't get round it."""
    FREE, WAITS = 5, (30, 60, 120, 300, 600, 900)

    def __init__(self, path):
        self.path = path

    def read(self):
        """(how many in a row, when the next one can be tried)"""
        try:
            with open(self.path, "rb") as f:
                n, until = json.loads(Vault.unlock(f.read()))
            return int(n), float(until)
        except (OSError, ValueError, TypeError, zlib.error):
            return 0, 0.0

    def write(self, n, until):
        try:
            write_file(self.path, Vault.lock(json.dumps([n, until]).encode()))
        except OSError:
            pass

    def wait(self):
        """How many seconds to wait before another can be tried (0: none)."""
        left = self.read()[1] - time.time()
        return math.ceil(min(left, self.WAITS[-1])) if left > 0 else 0     # (if the clock's been put back: not for ever)

    def one_more(self):
        """Another PIN's about to be tried: counted before it's checked, so quitting half way isn't a free go. Gives back
        how things were, for write() to put back if it turns out not to be the PIN's fault."""
        was = self.read()
        n = was[0] + 1
        self.write(n, time.time() + self.WAITS[min(n - self.FREE, len(self.WAITS) - 1)] if n >= self.FREE else 0)
        return was

    def forget(self):
        """The right one."""
        try:
            os.remove(self.path)
        except OSError:
            pass

    @staticmethod
    def says(left):
        return f"Too many wrong PINs. Try again in {left // 60}:{left % 60:02}."


def wipe_file(path):
    """Overwrite a file before removing it, so the old unencrypted copy doesn't linger."""
    try:
        n = os.path.getsize(path)
        with open(path, "r+b") as f:
            f.write(b"\0" * n)
            f.flush()
            os.fsync(f.fileno())
        os.remove(path)
    except OSError:
        pass


def write_file(path, data):
    """Write all at once: a half-written journal is never left behind, even if the power goes."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


SHARED_NAME = "journal.myjournal"        # the journal's file, in a folder you choose
OLD_SHARED_NAMES = ("My Journal.myjournal",)     # what earlier builds called it: renamed when found
LOCAL_KEYS = ("book_pos", "autostart", "seen_tray_hint", "ask_password", "ask_on_open", "lock_minimize", "lock_close",
              "lock_idle", "autofill_ask", "phones")    # settings that belong to each PC, not the journal


class Conflict(Exception):
    pass


class Place:
    """The folder you chose to keep the journal in (on a USB drive, say), as this PC remembers it.

    The journal there is locked with your password, so My Journal on any PC can open it. Each PC keeps
    the key the password makes, locked to your Windows account, so you type the password once per PC."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.folder = self.key = self.salt = None
        self.pin = False            # a PIN opens it, not a password
        self.remember = True        # False: this PC asks for the password each time instead
        try:
            with open(cfg, "rb") as f:
                raw = f.read()
            d = json.loads(Vault.unlock(raw) if raw.startswith(Vault.LOCKED) else raw)
            self.folder = d["folder"]
            self.salt = base64.b64decode(d["salt"])
            self.pin = bool(d.get("pin"))
            self.remember = "key" in d
            self.key = base64.b64decode(d["key"]) if self.remember else None
        except (OSError, ValueError, KeyError, TypeError, zlib.error):
            self.folder = None

    def __bool__(self):
        return bool(self.folder)

    @property
    def path(self):
        return os.path.join(self.folder, SHARED_NAME)

    @staticmethod
    def tidy(folder):
        """Give a journal saved under an older name its current one."""
        for old in OLD_SHARED_NAMES:
            src, dst = os.path.join(folder, old), os.path.join(folder, SHARED_NAME)
            if os.path.exists(src) and not os.path.exists(dst):
                try:
                    os.replace(src, dst)
                except OSError:
                    pass

    def set(self, folder, key, salt, remember=True, pin=False):
        d = {"folder": folder, "salt": base64.b64encode(salt).decode()}
        if pin:
            d["pin"] = True
        if remember:
            d["key"] = base64.b64encode(key).decode()
        write_file(self.cfg, Vault.lock(json.dumps(d).encode("utf-8")))
        self.folder, self.key, self.salt, self.remember, self.pin = folder, key, salt, remember, pin

    def clear(self):
        try:
            os.remove(self.cfg)
        except FileNotFoundError:
            pass
        self.folder = self.key = self.salt = None
        self.remember, self.pin = True, False


class Store:
    def __init__(self, path, legacy=None):
        self.path, self.legacy = path, legacy
        self.recovery = None        # why the saved data had to be moved aside, if it did
        self.journal = {}   # "YYYY-MM-DD" -> text
        self.todos = []     # {id, text, done, created}
        self.notes = []     # {id, text, color, x, y, w, h, visible, pinned}
        self.shop_lists = []    # archived shopping lists: {id, archived, items: [{text, got}]} (before 1.3.10, not all got)
        self.vault = None   # saved logins: sealed with the Passwords password, base64
        self.vault_key = None   # ...and the key that opens them, base64: kept inside the journal, so Passwords
                                # open whenever the journal does (no second password)
        self.vault_sites = []   # Autofill.tag() of each login's site, for "there's a login here" while locked
        self.vault_gone = {}    # logins deleted: {id: when}, so a phone deletes them too (and doesn't bring them back)
        self.settings = {}
        self.recovered_from = None
        # when it's kept in a folder you chose, this PC's file is a copy of it, which also holds
        # anything written while that folder can't be reached (the drive's unplugged, say)
        self.place = Place(os.path.join(os.path.dirname(os.path.abspath(path)), "location.dat"))
        self.base_rev = None        # which save of the folder's journal this PC's copy is up to date with
        self.dirty = False          # this PC has changes the folder hasn't got yet
        self.synced = None          # a fingerprint of the journal as it was when last in step with the folder
        self.offline = False        # the folder can't be reached
        self.unreadable = False     # the folder's journal won't open with this PC's key
        self.theirs_pin = False     # ...and it's a PIN it opens with now, not a password
        self.stamp = None           # (time, size) of the folder's file when we last read or wrote it
        self.conflict = None        # this PC's changes, when the folder's journal also changed elsewhere
        # "ask for a password each time": this PC's copy is locked with the password, not Windows,
        # and the key only lives in memory once you've typed it
        self.pw_key = self.pw_salt = None
        self.pw_pin = False         # ...or with a PIN
        self.locked_raw = None      # this PC's copy, waiting for the password (or PIN)
        self.load()
        self.fill_defaults()
        if self.place and not self.needs_password:
            self.pull()

    @property
    def needs_password(self):
        return self.locked_raw is not None or bool(self.place) and self.place.key is None

    @property
    def needs_pin(self):
        """Whether it's a PIN it's waiting for at start-up, rather than a password."""
        if self.locked_raw is not None:
            return bool((Vault.backup_info(self.locked_raw) or {}).get("pin"))
        return self.place.pin

    def unlock(self, password):
        """Open with the password (or PIN) typed at start-up. Returns why not (False: it's the wrong one), or None when
        it's open."""
        raw = self.locked_raw
        if raw is None:                                 # no copy on this PC: open the folder's
            try:
                with open(self.place.path, "rb") as f:
                    raw = f.read()
            except OSError:
                return "Its folder isn't connected, and there's no copy here."
        try:
            key = Vault.key_for(raw, password)
            data = Vault.open_with_key(raw, key)
        except BadPassword:
            if self.locked_raw is not None and self.place:  # changed on another PC? try the folder's journal
                try:
                    with open(self.place.path, "rb") as f:
                        shared = f.read()
                    skey = Vault.key_for(shared, password)
                    Vault.open_with_key(shared, skey)
                except (OSError, BadPassword, ValueError, KeyError, TypeError, zlib.error):
                    return False
                self.place.set(self.place.folder, skey, base64.b64decode(Vault.backup_info(shared)["salt"]),
                               remember=False, pin=is_pin(password))
                self.locked_raw = None
                return self.unlock(password)
            return False
        except (ValueError, KeyError, TypeError, zlib.error):
            return "Your journal's file is damaged."
        head = Vault.backup_info(raw)
        self.use(data)
        self.fill_defaults()
        if self.locked_raw is not None:
            sync = data.get("sync") or {}
            self.base_rev, self.dirty, self.synced = sync.get("rev"), bool(sync.get("dirty")), sync.get("synced")
        else:
            self.base_rev, self.dirty = head.get("rev"), False
        self.pw_key, self.pw_salt, self.pw_pin = key, base64.b64decode(head["salt"]), is_pin(password)
        self.settings["ask_password"] = True
        self.locked_raw = None
        if self.place:
            self.place.key = key
            self.pull()
        return None

    def password_matches(self, password, salt=None):
        key = Vault.key_from(password, salt or self.pw_salt, Vault.KDF["n"], Vault.KDF["r"], Vault.KDF["p"])
        return key if hmac.compare_digest(key, self.pw_key or self.place.key or b"") else None

    def fill_defaults(self):
        for k, v in DEFAULT_SETTINGS.items():
            self.settings.setdefault(k, v)
        if self.settings["theme"] not in THEMES:
            self.settings["theme"] = "classic"

    def load(self):
        src = self.path
        if not os.path.exists(src):
            if not (self.legacy and os.path.exists(self.legacy)):
                return
            src = self.legacy                                   # the old, unencrypted journal
        try:
            with open(src, "rb") as f:
                data = f.read()
            if data.startswith(Vault.LOCKED):
                try:
                    data = Vault.unlock(data)
                except OSError:
                    self.recovery = "locked"                    # locked by another Windows account or PC
                    raise
            if data.startswith(Vault.BACKUP) and Vault.backup_info(data):     # locked with your password (or PIN)
                self.locked_raw = data
                theme = Vault.backup_info(data).get("theme")
                if theme in THEMES:
                    self.settings["theme"] = theme       # so the password box matches your book
                return
            raw = json.loads(data.decode("utf-8"))
            sync = raw.get("sync") or {}
            self.base_rev, self.dirty, self.synced = sync.get("rev"), bool(sync.get("dirty")), sync.get("synced")
        except (OSError, ValueError, zlib.error, AttributeError):
            backup = f"{src}.unreadable-{dt.datetime.now():%Y%m%d-%H%M%S}"
            try:
                os.replace(src, backup)
                self.recovered_from = backup
            except OSError:
                pass
            return
        self.use(raw)

    def use(self, raw):
        """Take on saved (or imported) data, changing the dicts and lists in place."""
        self.journal.clear()
        self.journal.update(raw.get("journal", {}))
        self.todos[:] = raw.get("todos", [])
        self.notes[:] = raw.get("notes", [])
        self.shop_lists[:] = raw.get("shop_lists", [])
        old = [t for t in self.todos if t.get("done") and t.get("when") == "shop"]
        if old:                                 # shopping archived item by item (for a while): whole lists now
            groups = {}
            for t in old:
                groups.setdefault(t.get("archived") or t.get("done_at") or "", []).append(t)
            for when, ts in sorted(groups.items(), reverse=True):
                self.shop_lists.append({"id": new_id(), "archived": when or dt.datetime.now().isoformat(timespec="seconds"),
                                        "items": [{"text": t.get("text", ""), "got": True} for t in ts]})
            self.todos[:] = [t for t in self.todos if not any(t is o for o in old)]
        self.vault = raw.get("vault")       # saved logins, sealed with their own password (or None)
        self.vault_key = raw.get("vault_key") if self.vault else None
        self.vault_sites = list(raw.get("vault_sites") or [])
        self.vault_gone = dict(raw.get("vault_gone") or {}) if self.vault else {}
        for note in self.notes:                 # the old bright yellow is now a soft cream
            if note.get("color", "").lower() == "#f4e3a0":
                note["color"] = NOTE_COLORS["Cream"]
            if (note.get("w"), note.get("h")) in OLD_NOTE_SIZES:  # never resized: use the new default
                note["w"], note["h"] = NOTE_SIZE
        self.settings.clear()
        self.settings.update(raw.get("settings", {}))

    def use_shared(self, raw):
        """Take on the folder's journal, keeping the settings that belong to this PC."""
        keep = {k: self.settings[k] for k in LOCAL_KEYS if k in self.settings}
        self.use(raw)
        self.fill_defaults()
        self.settings.update(keep)

    def payload(self):
        out = {"version": 2, "journal": self.journal, "todos": self.todos,
               "notes": self.notes, "settings": self.settings}
        if self.shop_lists:
            out["shop_lists"] = self.shop_lists
        if self.vault:
            out["vault"] = self.vault
            if self.vault_key:
                out["vault_key"] = self.vault_key
            if self.vault_sites:
                out["vault_sites"] = self.vault_sites
            if self.vault_gone:
                out["vault_gone"] = self.vault_gone
        return out

    def fingerprint(self):
        """What the folder's copy would hold (leaving out this PC's own settings), boiled down to a short code."""
        out = dict(self.payload(), settings={k: v for k, v in self.settings.items() if k not in LOCAL_KEYS})
        return hashlib.sha256(json.dumps(out, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def has_words(self):
        """Anything written in this copy: pages, to-dos, sticky notes or saved logins."""
        return bool(any((v or "").strip() for v in self.journal.values()) or self.todos or self.shop_lists
                    or any((n.get("text") or "").strip() for n in self.notes) or self.vault)

    def snapshot(self):
        return json.loads(json.dumps(self.payload()))

    @staticmethod
    def label(pin):
        """What goes on the outside of a locked journal, so it's known to ask for a PIN."""
        return {"pin": True} if pin else {}

    def write_local(self, path=None):
        out = self.payload()
        if self.place and not path:
            out = dict(out, sync={"rev": self.base_rev, "dirty": self.dirty, "synced": self.synced})
        if self.pw_key:
            data = Vault.seal(out, self.pw_key, self.pw_salt, theme=self.settings.get("theme"), **self.label(self.pw_pin))
            if self.pw_pin:                 # four digits wouldn't keep anyone out who had the file: it's locked to
                data = Vault.lock(data)     # your Windows account as well, so it's no use without that
        else:
            data = Vault.lock(json.dumps(out, ensure_ascii=False).encode("utf-8"))
        write_file(path or self.path, data)

    def save(self, path=None):
        if self.locked_raw is not None:
            return                          # never write over a journal that hasn't been opened
        if path and os.path.abspath(path) != os.path.abspath(self.path):
            self.write_local(path)                      # a safety copy
            return
        if not self.place:
            self.write_local()
            if self.legacy and Vault.available:
                for old in (self.legacy, self.legacy + ".tmp"):   # the plain-text copy isn't needed any more
                    if os.path.exists(old):
                        wipe_file(old)
            return
        if not self.dirty and self.synced and self.fingerprint() == self.synced:
            self.write_local()              # nothing new for the folder (a moved window, say)
            return
        self.dirty = True
        self.write_local()                  # this PC's copy first, so nothing's lost if the folder's gone
        if self.unreadable:
            return
        try:
            self.push()
        except Conflict:
            self.pull()                     # it changed elsewhere: take that, keep ours aside
        except OSError:
            self.offline = True
            return
        self.write_local()

    # -- the chosen folder
    def check(self):
        """How the folder's journal looks since we last saw it: 'offline', 'same' or 'changed'."""
        try:
            st = os.stat(self.place.path)
        except FileNotFoundError:
            return "changed" if os.path.isdir(self.place.folder) else "offline"
        except OSError:
            return "offline"
        return "same" if (st.st_mtime_ns, st.st_size) == self.stamp and not self.offline else "changed"

    def pull(self):
        """Catch up with the folder's journal. True if what's in the book changed."""
        Place.tidy(self.place.folder)
        path = self.place.path
        try:
            st = os.stat(path)
            with open(path, "rb") as f:
                raw = f.read()
        except FileNotFoundError:
            if not os.path.isdir(self.place.folder):
                self.offline = True
                return False
            self.offline, self.stamp = False, None      # the file's gone but the folder's there: put it back
            self.send()
            return False
        except OSError:
            self.offline = True
            return False
        self.offline = False
        self.stamp = (st.st_mtime_ns, st.st_size)
        head = Vault.backup_info(raw) or {}
        if head.get("rev") == self.base_rev:
            self.unreadable = False
            if self.dirty:                              # changes made while the folder was away
                self.send()
            return False
        try:
            data = Vault.open_with_key(raw, self.place.key)
        except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
            self.unreadable = True                      # a new password, or a damaged file: leave it be
            self.theirs_pin = bool(head.get("pin"))
            return False
        self.unreadable = False
        if self.dirty and self.has_words():         # an empty book (nothing written yet here) isn't worth keeping aside
            self.conflict = self.snapshot()
        self.use_shared(data)
        self.base_rev, self.dirty = head.get("rev"), False
        self.synced = self.fingerprint()
        self.write_local()
        return True

    def send(self):
        try:
            self.push()
        except (OSError, Conflict):
            self.offline = True
            return
        self.write_local()

    def push(self):
        """Save to the folder, unless its journal changed since we last saw it (raises Conflict)."""
        path = self.place.path
        try:
            st = os.stat(path)
            now = (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            if not os.path.isdir(self.place.folder):
                raise
            now = None
        if now is not None and now != self.stamp:
            with open(path, "rb") as f:
                head = Vault.backup_info(f.read(4096)) or {}
            if head.get("rev") != self.base_rev:
                raise Conflict()
        rev = uuid.uuid4().hex
        write_file(path, Vault.seal(self.payload(), self.place.key, self.place.salt,
                                    rev=rev, by=pc_name(), **self.label(self.place.pin)))
        st = os.stat(path)
        self.stamp, self.base_rev, self.dirty, self.offline = (st.st_mtime_ns, st.st_size), rev, False, False
        self.synced = self.fingerprint()


# ---------------------------------------------------------------- fonts
class Fonts:
    # Windows' handwriting fonts can't be shared, so elsewhere free lookalikes come with the app (fonts/),
    # each sized to take up the same room on the page as the one it stands in for
    OPEN = {"hand": ("Patrick Hand", 1.12), "script": ("Dancing Script", 1.38), "cafe": ("Patrick Hand", 1.32),
            "serif": ("Gelasio", 1.0)}

    def __init__(self):
        families = set(QFontDatabase.families())
        self.open = not IS_WIN or bool(os.environ.get("MYJOURNAL_OPEN_FONTS"))   # Windows: its own fonts, as ever
        if self.open:
            folder = os.path.join(RES_DIR, "fonts")
            for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
                if name.lower().endswith((".ttf", ".otf")):
                    QFontDatabase.addApplicationFont(os.path.join(folder, name))
            families = set(QFontDatabase.families())

        def pick(*names):
            return next((n for n in names if n in families), "")

        k = {}

        def lookalike(role, *windows_names, fallback):
            if not self.open:
                return pick(*windows_names) or fallback
            fam, scale = self.OPEN[role]
            if fam in families:
                k[fam + role] = scale
                return fam
            return pick(*windows_names) or fallback

        hand = lookalike("hand", "Ink Free", "Segoe Print", "Comic Sans MS", fallback="sans-serif")
        script = lookalike("script", "Segoe Script", "Lucida Handwriting", fallback=hand)
        serif = lookalike("serif", "Georgia", "Cambria", "Times New Roman", fallback="serif")
        cafe = lookalike("cafe", "Segoe Print", "Ink Free", fallback=hand)
        ui = pick("Segoe UI") or "sans-serif"

        def F(family, size, bold=False, italic=False, role=None):
            f = QFont(family)
            size *= k.get(family + (role or ""), 1.0)
            f.setPointSizeF(size)
            f.setBold(bold)
            f.setItalic(italic)
            f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
            f.setHintingPreference(QFont.HintingPreference.PreferVerticalHinting)
            return f

        self.hand = F(hand, 15, role="hand")
        self.hand_small = F(hand, 12, role="hand")
        self.mini = F(hand, 10.5, role="hand")
        self.note = F(hand, 14, role="hand")
        self.note_cafe = F(cafe, 11.5, role="cafe")
        self.script = F(script, 24, role="script")
        self.title = F(script, 34, role="script")
        self.stamp = F(script, 11, bold=True, role="script")
        self.cafe_head = F(cafe, 19, bold=True, role="cafe")
        self.cafe_title = F(cafe, 28, bold=True, role="cafe")
        self.serif_it = F(serif, 11, italic=True, role="serif")
        self.num = F(serif, 9, italic=True, role="serif")
        self.tab = F(serif, 10.5, bold=True, role="serif")
        self.emoji = F(pick("Segoe UI Emoji") or ui, 10.5)
        self.ui = F(ui, 9)

    def head(self, T):
        return self.cafe_head if T.cafe else self.script

    def big_title(self, T):
        return self.cafe_title if T.cafe else self.title


def measure_baseline(font, line_h):
    """Where Qt puts the text baseline inside a fixed-height line (so ruled lines can match)."""
    doc = QTextDocument()
    doc.setDefaultFont(font)
    doc.setDocumentMargin(0)
    doc.setPlainText("x")
    cur = QTextCursor(doc)
    cur.select(QTextCursor.SelectionType.Document)
    bf = QTextBlockFormat()
    bf.setLineHeight(float(line_h), QTextBlockFormat.LineHeightTypes.FixedHeight.value)
    cur.mergeBlockFormat(bf)
    doc.documentLayout().blockBoundingRect(doc.firstBlock())
    lay = doc.firstBlock().layout()
    if lay.lineCount():
        ln = lay.lineAt(0)
        return lay.position().y() + ln.y() + ln.ascent()
    return line_h * 0.8


# ---------------------------------------------------------------- movement
class Refreshes(threading.Thread):
    """Windows: says each time a screen refreshes. (A thread of its own, which does nothing but wait for that.)"""

    def __init__(self, tell):
        super().__init__(name="screen refreshes", daemon=True)
        self.tell = tell
        self.on = threading.Event()
        self.window = 0                              # the window whose screen it goes by
        self.failed = -1e9                           # when it last couldn't tell (the screen was asleep, say)
        self.start()

    def follow(self, window):
        self.window = window
        self.on.set()

    def rest(self):
        self.on.clear()

    def run(self):
        class Monitor(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint32), ("at", ctypes.c_int32 * 4), ("work", ctypes.c_int32 * 4),
                        ("flags", ctypes.c_uint32), ("name", ctypes.c_wchar * 32)]

        class Adapter(ctypes.Structure):
            _fields_ = [("dc", ctypes.c_void_p), ("handle", ctypes.c_uint32), ("luid", ctypes.c_uint32 * 2),
                        ("source", ctypes.c_uint32)]

        class Wait(ctypes.Structure):
            _fields_ = [("adapter", ctypes.c_uint32), ("device", ctypes.c_uint32), ("source", ctypes.c_uint32)]

        user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        user.MonitorFromWindow.restype = gdi.CreateDCW.restype = ctypes.c_void_p
        user.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        user.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        gdi.CreateDCW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p]
        gdi.DeleteDC.argtypes = [ctypes.c_void_p]
        while True:
            self.on.wait()
            window, mon, ad = self.window, Monitor(size=ctypes.sizeof(Monitor)), Adapter()
            ok = user.GetMonitorInfoW(user.MonitorFromWindow(window, 2), ctypes.byref(mon))
            if ok:
                ad.dc = gdi.CreateDCW(None, mon.name, None, None)
                ok = bool(ad.dc) and gdi.D3DKMTOpenAdapterFromHdc(ctypes.byref(ad)) == 0
                if ad.dc:
                    gdi.DeleteDC(ad.dc)
            wait, quick = Wait(ad.handle, 0, ad.source), 0
            while ok and self.on.is_set() and self.window == window:
                t = time.perf_counter()
                failed = gdi.D3DKMTWaitForVerticalBlankEvent(ctypes.byref(wait))
                quick = quick + 1 if time.perf_counter() - t < 2e-4 else 0
                if failed or quick > 30:             # (coming straight back every time: it isn't really waiting)
                    ok = False
                    break
                self.tell()
            if ad.handle:
                gdi.D3DKMTCloseAdapter(ctypes.byref(ctypes.c_uint32(ad.handle)))
            if not ok:
                self.failed = time.monotonic()
                self.on.clear()
                self.tell()                          # (whoever's listening goes by the clock instead)


class Beat(QObject):
    """What everything that moves keeps time by: a beat for each refresh of the screen the book's on, be it 60 a
    second or 240. (Qt's own animations tick every 16 ms whatever the screen, so most screens show one frame for
    one refresh and the next for two, and movement judders.)

    A PC that can't draw in time for every refresh draws for every second one, or third, so movement stays even.
    If something holds it up for a moment, things carry on from where they were, with no jump."""
    _beat = Signal()
    one = None

    def __init__(self):
        super().__init__()
        self.moving, self.fresh = [], set()          # what's moving, and what's only just started to
        self.window = None                           # the book: its screen sets the time
        self.running = self.due = False
        self.period, self.every = 1 / 60, 1          # seconds between refreshes, and how many go by for each frame
        self.at = self.last = self.began = 0.0       # the latest refresh, the one we last drew for, the first
        self.gaps, self.took = [], []                # time between the last few frames, and how long each took to draw
        self.hurried = False                         # ...and it's getting to be too long
        self.short = self.lent = 0                   # frames with too little time to get the next pages ready in
        self.count = 0
        self.refreshes = None
        self._beat.connect(self._on_beat, Qt.ConnectionType.QueuedConnection)
        self.timer = QTimer(self)                    # Linux, or a screen Windows can't tell us about: by the clock
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._by_clock)
        self.guard = QTimer(self)                    # never stuck half way, whatever becomes of the screen
        self.guard.setInterval(60)
        self.guard.timeout.connect(self._stuck)

    @classmethod
    def get(cls):
        if cls.one is None:
            cls.one = cls()
        return cls.one

    @classmethod
    def busy(cls):
        """Is anything moving? (Things that can wait, like saving, wait until it's not.)"""
        return bool(cls.one and cls.one.moving)

    def add(self, thing):
        """Move this along on every beat: it has a step(seconds), which says whether there's further to go."""
        if thing not in self.moving:
            self.moving.append(thing)
            self.fresh.add(id(thing))
        if not self.running:
            self._start()

    def drop(self, thing):
        if thing in self.moving:
            self.moving.remove(thing)

    def _start(self):
        w = self.window
        screen = (w.screen() if w is not None else None) or QGuiApplication.primaryScreen()
        rate = screen.refreshRate() if screen else 60
        self.period = 1 / (rate if 20 <= rate <= 1000 else 60)
        self.running, self.due = True, False
        self.at = self.last = self.began = time.perf_counter()
        self.took.clear()
        self.gaps = [self.period * self.every] * 2
        self.short = self.count = 0
        gc.disable()                                 # (Python tidies its memory between movements, not during them)
        self._urgent(True)
        if IS_WIN and w is not None and w.isVisible() and QGuiApplication.platformName() == "windows" \
                and (self.refreshes is None or time.monotonic() - self.refreshes.failed > 300):
            if self.refreshes is None:
                self.refreshes = Refreshes(self._tell)
            self.refreshes.follow(int(w.winId()))
            self.guard.start()
        else:
            self._aim()

    def _stop(self):
        self.running = False
        if self.refreshes is not None:
            self.refreshes.rest()
        self.guard.stop()
        self.timer.stop()
        self.fresh.clear()
        self._urgent(False)
        gc.enable()

    @staticmethod
    def _urgent(on):
        """Windows: draw ahead of whatever else the PC's busy with, while something moves."""
        if not IS_WIN:
            return
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentThread.restype, k.SetThreadPriority.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_int]
        k.SetThreadPriority(k.GetCurrentThread(), 2 if on else 0)

    def _tell(self):
        """(On the other thread.) A refresh: pass it on, unless the last one's still waiting its turn."""
        self.at = time.perf_counter()
        if not self.due:
            self.due = True
            self._beat.emit()

    def _aim(self):
        """By the clock: the next refresh, on an even count from the first."""
        gone = time.perf_counter() - self.began
        self.count = max(self.count + 1, int(gone / self.period) + 1)
        self.timer.start(max(1, round((self.count * self.period - gone) * 1000)))

    def _by_clock(self):
        self.at = self.began + self.count * self.period
        self._on_beat()
        if self.running:
            self._aim()

    def _stuck(self):
        """Nothing heard from the screen for a while: carry on without it."""
        if time.perf_counter() - self.at > .055:
            self.at = time.perf_counter()
            self._on_beat()

    def _on_beat(self):
        self.due = False
        if not self.running:
            return
        if self.guard.isActive() and not self.refreshes.on.is_set():
            self.guard.stop()                        # no word from the screen after all (over a remote desktop, say)
            self.began, self.count = time.perf_counter(), 0
            self._aim()
        start, at, R = time.perf_counter(), self.at, self.period
        gap = at - self.last                         # (from refresh to refresh, however late we heard of this one)
        if gap < (self.every - .4) * R:              # (a slower PC: it's not drawing for this one)
            return
        n = round(gap / R)
        if n and abs(gap - n * R) < .3 * R:
            gap = n * R
        self.last = at
        self.gaps = self.gaps[-4:] + [gap]           # held up, just this once? Then don't jump; but if it's always this
        gap = min(gap, max(.034, 2.5 * sorted(self.gaps)[len(self.gaps) // 2]))      # slow, things must still get there
        for thing in list(self.moving):
            dt = min(gap, self.every * R) if id(thing) in self.fresh else gap
            self.fresh.discard(id(thing))
            try:
                more = thing.step(dt)
            except RuntimeError:                     # (what it moved has gone)
                more = False
            except Exception:                        # (never stuck on it, beat after beat)
                sys.excepthook(*sys.exc_info())
                more = False
            if not more:
                self.drop(thing)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.UpdateRequest.value)     # on screen now, all together
        if not self.moving:
            self._stop()
            return
        self.took = self.took[-8:] + [time.perf_counter() - start]
        by_time = sorted(self.took)
        usual, long = by_time[len(by_time) * 2 // 3], by_time[-2:][0]      # (one slow frame doesn't mean a slow PC)
        if len(self.took) > 4:
            need = usual / R
            self.hurried = need > .6 * self.every
            if need > self.every * .95:
                self.every = min(6, self.every + 1)
                self.took.clear()
            elif self.every > 1 and need < (self.every - 1) * .75 and self.lent <= 0:
                self.every -= 1
                self.took.clear()
        self.lent -= 1
        # time to spare: before the next refresh; or at a pinch, until the next frame has to be started if it's to be
        # ready for its own
        frame = self.every * R
        soon, by = at + frame * .9, at + frame + max(0.0, frame * .8 - long)
        for thing in list(self.moving):
            if hasattr(thing, "meanwhile") and thing.meanwhile(soon, by):
                self.short += 1                      # not enough: take the time of every other refresh for a while
                if self.short > 4 and self.every == 1 and R < 1 / 90:
                    self.every, self.lent, self.short = 2, 30, 0


class Glide(QObject):
    """A value moving from one number to another over a set time, in step with the screen (see Beat). Works like
    Qt's QVariantAnimation."""
    valueChanged = Signal(float)
    finished = Signal()

    def __init__(self, parent=None, ms=300, curve=QEasingCurve.Type.OutCubic):
        super().__init__(parent)
        self.ms, self.curve = ms, QEasingCurve(curve)
        self.start_v, self.end_v, self.at, self.on = 0.0, 1.0, 0.0, False

    def setDuration(self, ms):
        self.ms = max(1, int(ms))

    def duration(self):
        return self.ms

    def setStartValue(self, v):
        self.start_v = float(v)

    def startValue(self):
        return self.start_v

    def setEndValue(self, v):
        self.end_v = float(v)

    def endValue(self):
        return self.end_v

    def setEasingCurve(self, curve):
        self.curve = QEasingCurve(curve)

    def state(self):
        return QAbstractAnimation.State.Running if self.on else QAbstractAnimation.State.Stopped

    def currentTime(self):
        return self.at if self.on else 0

    def start(self):
        self.at, self.on = 0.0, True
        Beat.get().add(self)

    def stop(self):
        self.on = False
        Beat.get().drop(self)

    def to(self, v, frm):
        """Off to v, from frm (wherever it had got to)."""
        self.stop()
        self.start_v, self.end_v = float(frm), float(v)
        self.start()

    def step(self, dt):
        self.at = min(self.ms, self.at + dt * 1000)
        k = self.at / self.ms
        done = k >= 1.0
        if done:
            self.on = False
        self.valueChanged.emit(self.start_v + (self.end_v - self.start_v) * self.curve.valueForProgress(k))
        if done:
            self.finished.emit()
        return self.on                               # (what it finished may have set it going again)


# ---------------------------------------------------------------- text you write on the page
class LinedTextEdit(QTextEdit):
    """A transparent text box whose lines sit exactly on the page's ruled lines."""

    def __init__(self, page, text, on_change, hint="", doc=None):
        super().__init__(page)
        self.page, self.hint = page, hint
        self.pinned = None                       # a journal page: the scroll it stays at (its slice of the day)
        self.dx = 0                              # ...and how far it's moved across the page (right-hand pages)
        T = page.app.T
        self.setAcceptRichText(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self.setStyleSheet(
            f"QTextEdit {{ background: transparent; border: none; color: {T.ink.name()};"
            f" selection-background-color: {T.select.name()}; selection-color: {T.ink.name()}; }}")
        self.setFont(page.app.fonts.hand)
        self.setCursorWidth(2)
        self.line_fmt = QTextBlockFormat()          # every line exactly one ruled line tall
        self.line_fmt.setLineHeight(float(page.L), QTextBlockFormat.LineHeightTypes.FixedHeight.value)
        if doc is not None:                         # a journal day's text, shared by the pages it runs over
            self.setDocument(doc)
            self.textChanged.connect(lambda: on_change(self.toPlainText()))
            self._kept = doc.contentsChange.connect(self._soon_keep)
            return
        doc = self.document()
        self.blockSignals(True)
        self.setPlainText(text)
        doc.setDocumentMargin(0)
        ff = doc.rootFrame().frameFormat()
        ff.setLeftMargin(page.x0)
        ff.setRightMargin(page.w - page.x1)
        ff.setTopMargin(0)
        ff.setBottomMargin(page.L * 2)
        doc.rootFrame().setFrameFormat(ff)
        cur = QTextCursor(doc)
        cur.select(QTextCursor.SelectionType.Document)
        cur.mergeBlockFormat(self.line_fmt)
        doc.clearUndoRedoStacks()
        self.blockSignals(False)
        self.textChanged.connect(lambda: on_change(self.toPlainText()))
        self._kept = doc.contentsChange.connect(self._soon_keep)

    @staticmethod
    def make_doc(page, text):
        """A journal day's text, laid out on the ruled lines, for the page (or pages) it's written over.
        Belongs to the book, so it outlives any one page showing it. Laid out with the left page's margins:
        a right-hand page shows it moved across (dx), so a day carrying over onto the facing page lines up."""
        page = page.book.left
        doc = QTextDocument(page.book)
        doc.setDefaultFont(page.app.fonts.hand)
        doc.setPlainText(text)
        doc.setDocumentMargin(0)
        ff = doc.rootFrame().frameFormat()
        ff.setLeftMargin(page.x0)
        ff.setRightMargin(page.w - page.x1)
        ff.setTopMargin(0)
        ff.setBottomMargin(page.h)                  # room to show the last page's slice, however little is on it
        doc.rootFrame().setFrameFormat(ff)
        fmt = QTextBlockFormat()
        fmt.setLineHeight(float(page.L), QTextBlockFormat.LineHeightTypes.FixedHeight.value)
        cur = QTextCursor(doc)
        cur.select(QTextCursor.SelectionType.Document)
        cur.mergeBlockFormat(fmt)
        doc.clearUndoRedoStacks()
        doc.documentLayout().setProperty("cursorWidth", 2)
        return doc

    def _soon_keep(self, *_):
        QTimer.singleShot(0, self.keep_on_lines)

    def detach(self):
        """Stop listening to a shared document (this page is going; the document may stay on another)."""
        try:
            doc = self.document()
            doc.contentsChange.disconnect(self._kept)
            doc.views = [v for v in getattr(doc, "views", []) if v is not self]
            if getattr(doc, "sel_from", None) is self:
                doc.sel_from = None
        except (RuntimeError, TypeError):
            pass

    def pin(self, off, lines):
        """Show this slice of the text (lines of it) and never scroll away from it: a page of a book, not a
        window. The page draws its own lines (see paintEvent), so it has its own blinking cursor too."""
        self.pinned, self.lines = off, lines
        self._blink_on = True
        self._blink = QTimer(self)
        self._blink.setInterval(max(250, QApplication.cursorFlashTime() // 2))
        self._blink.timeout.connect(self._toggle_blink)
        self.cursorPositionChanged.connect(self._wake_cursor)
        self.textChanged.connect(self._wake_cursor)
        self.selectionChanged.connect(self._show_selection)
        doc = self.document()
        doc.views = [v for v in getattr(doc, "views", []) if v is not self] + [self]
        sb = self.verticalScrollBar()
        sb.rangeChanged.connect(lambda *_: self._repin())
        sb.valueChanged.connect(lambda *_: self._repin())
        self._repin()

    def _repin(self):
        sb = self.verticalScrollBar()
        if self.pinned is not None and sb.value() != self.pinned:
            sb.setValue(self.pinned)

    def wheelEvent(self, e):
        if self.pinned is None:
            super().wheelEvent(e)
        elif isinstance(self.parentWidget(), PageView):
            self.parentWidget().wheelEvent(e)         # a journal page: the wheel turns the book's pages
        else:
            e.ignore()

    def _show_selection(self):
        """A day's pages show one selection (the page last written on's): both redraw when it changes."""
        doc = self.document()
        if self.hasFocus() or self.textCursor().hasSelection():
            doc.sel_from = self
        for v in getattr(doc, "views", []):
            v.viewport().update()

    def _toggle_blink(self):
        self._blink_on = not self._blink_on
        self.viewport().update()

    def _wake_cursor(self):
        if self.pinned is not None and self.hasFocus():
            self._blink_on = True
            self._blink.start()
            self.viewport().update()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        if self.pinned is not None:
            self._wake_cursor()
            self._show_selection()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if self.pinned is not None:
            self._blink.stop()
            self.viewport().update()

    def _on_page(self, e):
        """A click (or a drag) below a page's last line goes on its last line, not the next page's first; above
        its first line, on its first line, not the last of the page before."""
        if self.pinned is None:                  # (not a journal page: a box like a login's notes)
            return e
        top, bottom = 2, self.lines * self.page.L - 2
        y = e.position().y()
        if top <= y <= bottom:
            return e
        pos = QPointF(e.position().x(), min(max(y, top), bottom))
        return QMouseEvent(e.type(), pos, e.globalPosition(), e.button(), e.buttons(), e.modifiers())

    def caret_line(self, pos):
        """(block layout, line) the cursor at pos is on. The end of a line that wraps onto the next is also
        where the next one starts: it counts as the end of the first (so clicking at the end of a page's last
        line keeps you on that page, and the page turns when what you type goes onto the next)."""
        return self.line_with(self.document(), pos)

    @staticmethod
    def line_with(doc, pos):
        b = doc.findBlock(pos)
        if not b.isValid():
            return None, None
        bl, i = b.layout(), pos - b.position()
        ln = bl.lineForTextPosition(i)
        if ln.isValid() and ln.lineNumber() > 0 and i == ln.textStart():
            ln = bl.lineAt(ln.lineNumber() - 1)
        return (bl, ln) if ln.isValid() else (None, None)

    def mousePressEvent(self, e):
        super().mousePressEvent(self._on_page(e))

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(self._on_page(e))

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(self._on_page(e))

    def mouseDoubleClickEvent(self, e):
        super().mouseDoubleClickEvent(self._on_page(e))

    before_typing = None                     # called just before a typed letter goes in (journal time stamps)

    def keyPressEvent(self, e):
        if (self.before_typing and e.text() and e.text().isprintable()
                and not (e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier))):
            self.before_typing()
        # Enter makes the new line here: Qt's own Enter, on an empty line, only clears that line's format
        # (so the first Enter on a fresh page did nothing, and the lines after it drifted off the rules)
        if (e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not (e.modifiers() & ~Qt.KeyboardModifier.KeypadModifier)):
            cur = self.textCursor()
            cur.beginEditBlock()
            cur.removeSelectedText()
            cur.insertBlock(self.line_fmt)
            cur.endEditBlock()
            self.setTextCursor(cur)
            if self.pinned is None:
                self.ensureCursorVisible()
            return
        super().keyPressEvent(e)

    def keep_on_lines(self):
        """A safety net: any line that's lost the ruled height (pasted, undone…) gets it back."""
        try:
            doc = self.document()
        except RuntimeError:
            return
        b = doc.begin()
        while b.isValid():
            if b.blockFormat().lineHeightType() != QTextBlockFormat.LineHeightTypes.FixedHeight.value:
                cur = QTextCursor(doc)
                cur.joinPreviousEditBlock()               # part of what just happened, for undo
                cur.select(QTextCursor.SelectionType.Document)
                cur.mergeBlockFormat(self.line_fmt)
                cur.endEditBlock()
                return
            b = b.next()

    def paint_page(self):
        """A journal page, with what's selected on it and the cursor."""
        self.page.book.page_painted()
        doc, cur = self.document(), self.textCursor()
        src = getattr(doc, "sel_from", None)
        sel = src.textCursor() if src is not None and src in getattr(doc, "views", []) else cur
        p = QPainter(self.viewport())
        self.paint_day(p, self.page, doc, self.dx, self.pinned, self.lines, self.hint,
                       (sel.selectionStart(), sel.selectionEnd()),
                       cur.position() if self.hasFocus() and self._blink_on else -1)
        p.end()

    @staticmethod
    def paint_day(p, pg, doc, dx, off, count, hint="", sel=(0, 0), caret=-1, rules=True):
        """The writing on a journal page: its ruled lines (if they're not there already), then just its own lines of
        the day (count of them, from off down), each whole. (Qt's own drawing would let the tails of letters on the
        line before a page's first poke in at its top, and clip those on its last.)"""
        T, L = pg.app.T, pg.L
        p.setRenderHints(AA)
        p.save()
        p.translate(-dx, 0)
        if rules and pg.app.settings["rules"]:
            for k in range(count):
                pg.paint_rule(p, k * L + pg.base + pg.rule_gap)
        if hint and doc.isEmpty():
            p.setFont(pg.app.fonts.hand)
            p.setPen(T.faint)
            p.drawText(QPointF(pg.x0, pg.base), hint)
        p.restore()
        p.translate(0, -off)
        p.setPen(T.ink)                             # (letters and the cursor are drawn with the pen)
        lay = doc.documentLayout()
        # only lines starting on this page (a handwritten "g" on the line above the page's first reaches down
        # into it), drawn one at a time: Qt's own drawing takes a paragraph at a time, and which of its lines
        # it draws depends on whether something's selected
        top, bottom = off - L / 2, off + (count - .5) * L
        s0, s1 = sel

        def x_at(ln, i):
            x = ln.cursorToX(i)
            return x[0] if isinstance(x, tuple) else x

        b = doc.begin()
        while b.isValid():
            r = lay.blockBoundingRect(b)
            if r.top() > bottom:
                break
            if r.bottom() > top:
                bl, bs = b.layout(), b.position()
                at = bl.position()
                for k in range(bl.lineCount()):
                    ln = bl.lineAt(k)
                    y = at.y() + ln.y()
                    if not top <= y < bottom:
                        continue
                    a = max(s0, bs + ln.textStart())
                    z = min(s1, bs + ln.textStart() + ln.textLength())
                    if s1 > s0 and a < z:                # the selection, under the writing
                        x0, x1 = x_at(ln, a - bs), x_at(ln, z - bs)
                        p.fillRect(QRectF(at.x() + min(x0, x1), y, abs(x1 - x0), ln.height()), T.select)
                    ln.draw(p, at)
                if bs <= caret < bs + b.length():
                    _, ln = LinedTextEdit.line_with(doc, caret)
                    if ln is not None and top <= at.y() + ln.y() < bottom:
                        x = ln.cursorToX(caret - bs)
                        x = x[0] if isinstance(x, tuple) else x
                        p.fillRect(QRectF(at.x() + x, at.y() + ln.y(), 2, ln.height()), T.ink)
            b = b.next()

    def paintEvent(self, e):
        if self.pinned is not None:
            self.paint_page()
            return
        pg = self.page
        p = QPainter(self.viewport())
        p.setRenderHints(AA)
        p.translate(-self.dx, 0)
        off = self.verticalScrollBar().value()
        if pg.app.settings["rules"]:
            k = max(0, int(off // pg.L))
            vh = self.viewport().height()
            while True:
                y = k * pg.L + pg.base + pg.rule_gap - off
                if y > vh:
                    break
                pg.paint_rule(p, y)
                k += 1
        if self.hint and self.document().isEmpty():
            p.setFont(pg.app.fonts.hand)
            p.setPen(pg.app.T.faint)
            p.drawText(QPointF(pg.x0, pg.base - off), self.hint)
        p.end()
        super().paintEvent(e)


class PaperLineEdit(QLineEdit):
    """A one-line, borderless text box written straight onto the paper."""

    def __init__(self, parent, app, text="", placeholder="", font=None, on_escape=None, center=False):
        super().__init__(parent)
        T = app.T
        font = font or app.fonts.hand
        self.setFrame(False)
        self.setFont(font)
        self.setText(text)
        self.setPlaceholderText(placeholder)
        self.setStyleSheet(
            f"QLineEdit {{ background: transparent; border: none; padding: 0; color: {T.ink.name()};"
            f" selection-background-color: {T.select.name()}; selection-color: {T.ink.name()}; }}")
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.PlaceholderText, T.faint)
        self.setPalette(pal)
        self.setTextMargins(0, 0, 0, 0)
        if center:
            self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.on_escape = on_escape
        fm = QFontMetricsF(font)
        self.asc = fm.ascent()
        self.setFixedHeight(int(math.ceil(fm.height())) + 4)

    def place(self, x, baseline, width):
        self.setGeometry(int(x), int(round(baseline - self.asc - 2)), int(width), self.height())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.on_escape:
            self.on_escape()
            return
        super().keyPressEvent(e)


# ---------------------------------------------------------------- the curled page corner
class DogEar:
    SMALL, BIG = 22.0, 42.0

    def __init__(self, page, direction):
        self.page, self.direction = page, direction
        self.size = self.SMALL
        self.hot = False
        self.anim = None                             # (made when it first moves: most corners never do)

    def area(self):
        """The bit of the page it's drawn on."""
        pg, r = self.page, int(self.BIG) + 14
        return QRect(pg.w - r if pg.side == "right" else 0, pg.h - r, r, r)

    def _grow(self, v):
        self.size = float(v)
        self.page.update(self.area())

    def set_hot(self, hot):
        if hot == self.hot:
            return
        self.hot = hot
        if self.anim is None:
            self.anim = Glide(self.page, 200)
            self.anim.valueChanged.connect(self._grow)
            self.anim.finished.connect(self._up)
        self.anim.to(self.BIG if hot else self.SMALL, self.size)

    def _up(self):
        if self.hot:                                 # likely about to be clicked: have the pages ready
            self.page.book.expect(self.direction)

    def discard(self):
        if self.anim is not None:
            self.anim.stop()
            self.anim.deleteLater()
            self.anim = None

    def contains(self, pos):
        pg = self.page
        cx = pg.w if pg.side == "right" else 0
        u, v = abs(pos.x() - cx), pg.h - pos.y()
        return v >= 0 and u + v < 54

    def paint(self, p):
        pg, T, s = self.page, self.page.app.T, self.size
        right = pg.side == "right"
        C = QPointF(pg.w if right else 0, pg.h)
        ix = -1 if right else 1                         # pointing into the page
        A = QPointF(C.x() + ix * s, C.y())             # where the fold meets the bottom edge
        B = QPointF(C.x(), C.y() - s)                  # where the fold meets the outer edge
        tip = QPointF(A.x(), B.y())                    # where the curled corner ends up
        fold_ctrl = QPointF((A.x() + B.x()) / 2 - ix * s * .12, (A.y() + B.y()) / 2 + s * .12)
        # the page underneath, showing where the corner lifted away
        under = QPainterPath(A)
        under.lineTo(C)
        under.lineTo(B)
        under.quadTo(fold_ctrl, A)
        g = QLinearGradient(C, (A + B) / 2)
        g.setColorAt(0, mix(T.paper, T.aged, .55))
        g.setColorAt(1, mix(T.paper, T.aged, .35))
        p.fillPath(under, g)
        # the curled flap, with softly rounded edges and tip
        r = s * .2
        flap = QPainterPath(A)
        flap.quadTo(QPointF(A.x() + ix * s * .1, (A.y() + tip.y()) / 2), QPointF(tip.x(), tip.y() + r))
        flap.quadTo(tip, QPointF(tip.x() - ix * r, tip.y()))
        flap.quadTo(QPointF((tip.x() + B.x()) / 2, tip.y() - s * .1), B)
        flap.quadTo(fold_ctrl, A)
        for i in range(8):                                         # soft shadow under the flap
            d = .03 + i * .03
            p.fillPath(flap.translated(ix * s * d * .6, -s * d), qc("#000000", 9 - i))
        fg = QLinearGradient((A + B) / 2, tip)
        fg.setColorAt(0, mix(T.paper, QColor("#ffffff"), .45))
        fg.setColorAt(1, mix(T.paper, T.aged, .22))
        p.fillPath(flap, fg)
        p.setPen(QPen(qc(T.page_line, 150), .9))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(flap)


# ---------------------------------------------------------------- what's on a page
class Content:
    lined = True
    scrollbar = False           # draw a scroll bar down the page's outer edge when it scrolls

    def __init__(self, page):
        self.page, self.book, self.app = page, page.book, page.app
        self.f, self.T = self.app.fonts, self.app.T
        self.widgets = []
        self.hover = None
        self.scroll = 0.0
        self.max_scroll = 0.0
        self.bar_drag = None
        self.bar_hover = False

    def setup(self):
        pass

    def teardown(self):
        for w in self.widgets:
            w.hide()
            w.deleteLater()
        self.widgets = []
        for anim in self.__dict__.get("anims", {}).values():
            anim.stop()
            anim.deleteLater()
        self.glide_to = None
        Beat.get().drop(self)

    def items(self):
        return []           # [(shape, key, action)]

    def paint(self, p):
        pass

    def place(self):
        pass

    def focus(self):
        pass

    def hit(self, pos):
        for shape, key, action in reversed(self.items()):
            if shape.contains(pos):
                return key, action
        return None, None

    # -- the scroll bar
    def bar_shown(self):
        return self.scrollbar and self.max_scroll > 0

    BAR_W = 4

    def bar_track(self):
        """Where the scroll bar runs: just inside the page's outer edge, past the ends of the ruled lines."""
        pg = self.page
        x = pg.w - 9 - self.BAR_W / 2 if pg.side == "right" else 7 - self.BAR_W / 2
        return QRectF(x, pg.ty - 6, self.BAR_W, pg.h - pg.ty - 22)

    def bar_thumb(self):
        tr = self.bar_track()
        th = max(36.0, tr.height() * self.page.h / (self.page.h + self.max_scroll))
        y = tr.top() + (tr.height() - th) * (self.scroll / self.max_scroll if self.max_scroll else 0)
        return QRectF(tr.left(), y, tr.width(), th)

    glide_to = None             # where the wheel's taking it, while it's still on its way there

    def set_scroll(self, v):
        self.glide_to = None
        self._scroll(v)

    def _scroll(self, v):
        v = max(0.0, min(self.max_scroll, v))
        if v != self.scroll:
            self.scroll = v
            self.place()
            self.page.update()

    def step(self, dt):
        """Scrolling: most of the way there at once, then easing in (however often the screen refreshes)."""
        if self.glide_to is None:
            return False
        to = self.glide_to = max(0.0, min(self.max_scroll, self.glide_to))
        left = (to - self.scroll) * math.exp(-dt / .055)
        self._scroll(to - left if abs(left) > .4 else to)
        if abs(left) <= .4:
            self.glide_to = None
        return self.glide_to is not None

    def bar_drag_to(self, y):
        tr, th = self.bar_track(), self.bar_thumb().height()
        room = tr.height() - th
        if room > 0:
            self.set_scroll((y - self.bar_drag - tr.top()) / room * self.max_scroll)

    def paint_scrollbar(self, p):
        if not self.bar_shown():
            return
        T = self.T                                  # just a slim pencil-grey bar: no groove behind it
        p.setPen(Qt.PenStyle.NoPen)
        r = self.BAR_W / 2
        active = self.bar_drag is not None or self.bar_hover
        p.setBrush(qc(T.pencil, 235 if active else 165))
        p.drawRoundedRect(self.bar_thumb(), r, r)

    def press(self, e):
        pos = e.position()
        if self.bar_shown() and self.bar_track().adjusted(-7, 0, 7, 0).contains(pos):
            thumb = self.bar_thumb()
            if not thumb.adjusted(-7, 0, 7, 0).contains(pos):          # click the track: jump there
                self.bar_drag = thumb.height() / 2
                self.bar_drag_to(pos.y())
            self.bar_drag = pos.y() - self.bar_thumb().top()
            self.page.update()
            return
        _, action = self.hit(pos)
        if action:
            action()

    def context(self, e):
        pass

    def release(self, e):
        if self.bar_drag is not None:
            self.bar_drag = None
            self.page.update()

    def move(self, e):
        if self.bar_drag is not None:
            if e.buttons() & Qt.MouseButton.LeftButton:
                self.bar_drag_to(e.position().y())
                return
            self.bar_drag = None
        over = self.bar_shown() and self.bar_track().adjusted(-7, 0, 7, 0).contains(e.position())
        if over != self.bar_hover:
            self.bar_hover = over
            self.page.update()
        if over:
            self.page.setCursor(Qt.CursorShape.ArrowCursor)
            return
        key, _ = self.hit(e.position())
        if key != self.hover:
            self.hover = key
            self.page.update()
        self.page.setCursor(Qt.CursorShape.PointingHandCursor if key else Qt.CursorShape.ArrowCursor)

    def leave(self):
        if self.hover is not None or self.bar_hover:
            self.hover = None
            self.bar_hover = False
            self.page.update()

    def wheel(self, e):
        if self.max_scroll <= 0:
            return
        at = self.scroll if self.glide_to is None else self.glide_to
        self.glide_to = max(0.0, min(self.max_scroll, at - e.angleDelta().y() / 120 * self.page.L * 2))
        Beat.get().add(self)


class JournalContent(Content):
    """One page of a day. A day's writing runs over as many pages as it needs, like a real book: part 0 is
    its first page, with the date; parts 1, 2… carry on. The pages of a day showing at once share its text."""

    def __init__(self, page, date, page_no, turn, part=0):
        super().__init__(page)
        self.date, self.page_no, self.turn, self.part = date, page_no, turn, part
        self.key = f"journal:{date.isoformat()}"
        self.corner = None
        self.edit = None

    def setup(self):
        pg, store, app, book = self.page, self.app.store.journal, self.app, self.book
        key = self.date.isoformat()
        self.n_parts = book.parts_of(self.date)

        def changed(txt):
            if txt.strip():
                store[key] = txt
            else:
                store.pop(key, None)
            app.schedule_save()
            book.overlay.stale = book.flipping      # (typed on while a page turns over it)
            n = book.parts_of(self.date)
            if n != self.n_parts:                   # it now runs onto another page (or one less)
                self.n_parts = n
                book.pages_changed()

        self.doc = self.open_doc()
        self.edit = LinedTextEdit(pg, "", changed, self.hint(), doc=self.doc)
        self.lpp = book.lines_per_page()
        self.edit.setGeometry(self.writing_rect())
        self.edit.dx = self.edit.x()
        self.edit.pin(self.part * self.lpp * pg.L, self.lpp)
        self.edit.before_typing = self.stamp_if_new
        self.edit.cursorPositionChanged.connect(self.cursor_moved)
        self.edit.show()
        self.widgets.append(self.edit)
        if self.turn:
            self.corner = DogEar(pg, self.turn)

    def teardown(self):
        if self.edit is not None:
            self.edit.detach()
            self.edit.pinned = None
        if self.corner:
            self.corner.discard()
        super().teardown()
        if self.edit is not None:
            self.book.release_doc(self.date, self.doc)

    def hint(self):
        return "Dear diary…" if self.date == dt.date.today() and not self.part else ""

    def open_doc(self):
        """The day's text (shared by whatever shows it: the book's told when it's done with, release_doc)."""
        text = self.app.store.journal.get(self.date.isoformat(), "")
        doc = self.book.journal_doc(self.date, text, lambda: LinedTextEdit.make_doc(self.page, text))
        if not getattr(doc, "stamps", None):
            doc.stamps = StampHighlighter(doc, self.T.pencil)
            doc.stamps.rehighlight()                # (now, not a moment later: a turning page shows it already)
        return doc

    def writing_rect(self):
        """Where the writing goes on the page. (A right-hand page's is moved across: see make_doc.)"""
        pg = self.page
        return QRect(int(pg.x0 - self.book.left.x0), pg.ty, pg.w, self.lpp * pg.L + pg.L // 2)   # + room for tails

    def lay_out(self):
        """Get its writing ready to draw (paint_still), when the page isn't really there."""
        self.lpp = self.book.lines_per_page()
        self.doc = self.open_doc()
        self.doc.setTextWidth(self.page.w)
        self.doc.documentLayout().documentSize()

    def paint_still(self, p, paper):
        """The whole page with nothing live on it: how it looks as it's turned to, before it's really there. On this
        paper: a picture of a page with no words yet (see blank), and where it goes."""
        pg, r = self.page, self.writing_rect()
        p.drawImage(paper[1], paper[0])
        p.setRenderHints(AA)
        self.paint_words(p)
        p.translate(r.topLeft())
        p.setClipRect(QRectF(0, 0, r.width(), r.height()), Qt.ClipOperation.IntersectClip)
        LinedTextEdit.paint_day(p, pg, self.doc, r.x(), self.part * self.lpp * pg.L, self.lpp, self.hint(), rules=False)

    def blank(self, p):
        """The page with no words on it: all that's the same on every page, so it needs drawing only once."""
        pg = self.page
        self.lpp = self.book.lines_per_page()
        self.corner = DogEar(pg, self.turn) if self.turn else None
        self.paint_words = lambda p: None
        pg.paint_sheet(p, self)
        if self.app.settings["rules"]:
            r = self.writing_rect()
            p.save()
            p.setClipRect(QRectF(r), Qt.ClipOperation.IntersectClip)
            for k in range(self.lpp):
                pg.paint_rule(p, r.y() + k * pg.L + pg.base + pg.rule_gap)
            p.restore()
        self.corner = None

    def line_of_cursor(self):
        """Which line of the day the cursor's on (0 = the day's first)."""
        bl, ln = self.edit.caret_line(self.edit.textCursor().position())
        if ln is None:
            r = self.edit.cursorRect()
            return int((r.top() + r.height() / 2 + (self.edit.pinned or 0)) // self.page.L)
        return int((bl.position().y() + ln.y() + ln.height() / 2) // self.page.L)

    def cursor_moved(self):
        """Writing past the bottom of the page (or back up past its top): carry on on the page it's on now.
        Never while the mouse is down (clicking and selecting stay on the page: only the corner turns it)."""
        if not self.edit.hasFocus() or self.book.flipping or QApplication.mouseButtons() != Qt.MouseButton.NoButton:
            return
        part = self.line_of_cursor() // self.lpp
        if part != self.part:
            QTimer.singleShot(0, lambda: self.book.follow_writing(self.date))

    def paint(self, p):
        if self.lpp:                                    # the ruled lines below the writing
            self.page.draw_rules(p, 0, start_k=self.lpp)
        self.paint_words(p)
        if self.corner:
            self.corner.paint(p)

    def paint_words(self, p):
        pg, T, f, d = self.page, self.T, self.f, self.date
        if self.part:                                   # a day carrying on: no new date, just where it's from
            tw = pg.paint_header(p, "", f"{d:%A}, {d:%B} {d.day}, continued")
        else:
            tw = pg.paint_header(p, f"{d:%A}", f"{d:%B} {d.day}, {d.year}")
        if d == dt.date.today() and not self.part:
            fm = QFontMetricsF(f.stamp)
            sw, sh = fm.horizontalAdvance("today") + 18, fm.height() + 6
            p.save()
            p.translate(pg.x0 + tw + 20 + sw / 2, 20 + QFontMetricsF(f.head(T)).ascent() * .62)
            p.rotate(-5)
            p.setPen(QPen(T.red, 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            box = QRectF(-sw / 2, -sh / 2, sw, sh)
            p.drawEllipse(box)
            p.setFont(f.stamp)
            p.drawText(box, CENTER, "today")
            p.restore()
        r = self.find_rect()                            # find: a little magnifying glass
        ink = shade(T.red, .75) if self.hover == ("find", None) else qc(T.red, 200)
        p.setPen(QPen(ink, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        cy = r.center().y()
        p.drawEllipse(QPointF(r.left() + 6, cy - 1), 5, 5)
        p.drawLine(QPointF(r.left() + 9.6, cy + 2.6), QPointF(r.left() + 13.5, cy + 6.5))
        p.setFont(f.hand_small)
        p.setPen(ink)
        p.drawText(QPointF(r.left() + 19, cy + QFontMetricsF(f.hand_small).ascent() / 2 - 1), "find")
        p.setFont(f.num)
        p.setPen(T.pencil)
        p.drawText(QRectF(0, pg.h - 32, pg.w, 20), CENTER, str(self.page_no))

    STAMP_GAP = 30 * 60          # a new time stamp after this long away from the page (seconds)

    def stamp_if_new(self):
        """Starting to write on today's page (or coming back to it after a while): the time goes on a line
        of its own above what you write. Only at the end of the page, never in the middle of it."""
        app = self.app
        now = dt.datetime.now()
        typed = app.__dict__.setdefault("last_typed", {})
        last, typed[self.key] = typed.get(self.key), now
        if not app.settings.get("time_stamps", True) or self.date != now.date():
            return
        if last and (now - last).total_seconds() < self.STAMP_GAP:
            return
        ed = self.edit
        cur = ed.textCursor()
        text = ed.toPlainText()
        if cur.hasSelection() or text[cur.position():].strip():
            return
        stamps = find_stamps(text)
        if stamps and 0 <= now.hour * 60 + now.minute - stamps[-1][2] < self.STAMP_GAP // 60:
            return                                    # stamped a moment ago (before My Journal restarted)
        before = text[:cur.position()]
        cur.beginEditBlock()
        if before.strip():
            for _ in range(0 if before.endswith("\n\n") else 1 if before.endswith("\n") else 2):
                cur.insertBlock(ed.line_fmt)
        cur.insertText(now_stamp())
        cur.insertBlock(ed.line_fmt)
        cur.endEditBlock()
        ed.setTextCursor(cur)

    def find_rect(self):
        pg, f = self.page, self.f
        w = QFontMetricsF(f.hand_small).horizontalAdvance("find") + 22
        return QRectF(pg.x1 - w, 18, w, 24)

    def items(self):
        return [(self.find_rect(), ("find", None), self.app.open_find)]

    def press(self, e):
        if self.corner and self.corner.contains(e.position()):
            self.book.flip(self.corner.direction)
            return
        if self.find_rect().contains(e.position()):
            self.app.open_find()
            return
        self.focus()

    def move(self, e):
        hot = bool(self.corner and self.corner.contains(e.position()))
        if self.corner:
            self.corner.set_hot(hot)
        find = self.find_rect().contains(e.position())
        if (self.hover == ("find", None)) != find:
            self.hover = ("find", None) if find else None
            self.page.update()
        self.page.setCursor(Qt.CursorShape.PointingHandCursor if hot or find else Qt.CursorShape.IBeamCursor)

    def leave(self):
        if self.corner:
            self.corner.set_hot(False)
        if self.hover:
            self.hover = None
            self.page.update()

    lpp = 0

    def focus(self):
        """Write on this page: at the end of what's on it."""
        ed = self.edit
        ed.setFocus()
        if self.part == self.n_parts - 1:
            ed.moveCursor(QTextCursor.MoveOperation.End)
        else:
            ed.setTextCursor(ed.cursorForPosition(QPoint(int(self.page.x1 - ed.dx) - 2, int(self.lpp * self.page.L - self.page.L / 2))))


class WaitingContent(Content):
    """In place of every page but Settings while the journal in your folder won't open with what this PC
    remembers (its password was changed elsewhere): no empty book that looks like everything's gone."""

    def setup(self):
        self.left = self.page.side == "left"

    def link_rect(self):
        pg = self.page
        fm = QFontMetricsF(self.f.hand)
        y = pg.baseline(self.link_k) - self.scroll
        return QRectF(pg.x0, y - fm.ascent() - 2, fm.horizontalAdvance("type the password") + 4, fm.height() + 4)

    def items(self):
        if not self.left:
            return []
        out = [(self.link_rect(), ("open", None), self.app.reopen_folder_journal)]
        fm = QFontMetricsF(self.f.hand_small)
        y = self.page.baseline(self.link_k + 2) - self.scroll
        out.append((QRectF(self.page.x0, y - fm.ascent(), fm.horizontalAdvance("settings") + 2, fm.height()),
                    ("settings", None), lambda: self.book.goto_mode("settings")))
        return out

    def paint(self, p):
        pg, T, f, app = self.page, self.T, self.f, self.app
        place = app.store.place
        if not self.left:                                   # a padlock, and the reassurance
            pg.paint_header(p, "", "nothing's been changed")
            cx, cy = (pg.x0 + pg.x1) / 2, pg.h * .45
            p.setPen(QPen(T.pencil, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(cx - 26, cy - 62, 52, 60), 0, 180 * 16)
            p.drawLine(QPointF(cx - 26, cy - 32), QPointF(cx - 26, cy - 14))
            p.drawLine(QPointF(cx + 26, cy - 32), QPointF(cx + 26, cy - 14))
            p.setPen(QPen(T.pencil, 2))
            p.setBrush(qc(T.leather_light, 210))
            p.drawRoundedRect(QRectF(cx - 42, cy - 16, 84, 66), 8, 8)
            p.setBrush(qc(T.edge, 200))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy + 10), 6, 6)
            p.drawRect(QRectF(cx - 2.5, cy + 12, 5, 16))
            return
        what = "PIN" if self.app.store.theirs_pin else "password"
        pg.paint_header(p, "Waiting", f"for your {what}", self.scroll)
        pg.draw_rules(p, self.scroll)
        folder = place.folder if place else ""
        text = (f"Your journal is kept in {folder}, and it doesn't open with the {'PIN' if self.app.pin else 'password'} this PC "
                f"remembers{' (it has a ' + what + ' now)' if self.app.pin != self.app.store.theirs_pin else ''}. It was probably changed on another PC, or in another copy of My Journal. "
                "Your journal isn't shown until you type it, so nothing here is mixed up with it.")
        fm = QFontMetricsF(f.hand_small)
        p.setFont(f.hand_small)
        p.setPen(T.pencil)
        k = 0
        for ln in wrap_text(fm, text.replace("\\", "\\ ").replace("/", "/ "), pg.x1 - pg.x0):
            p.drawText(QPointF(pg.x0, pg.baseline(k) - self.scroll), ln.replace("\\ ", "\\").replace("/ ", "/"))
            k += 1
        self.link_k = k + 1
        p.setFont(f.hand)
        p.setPen(shade(T.red, .75) if self.hover == ("open", None) else T.red)
        p.drawText(QPointF(pg.x0, pg.baseline(self.link_k) - self.scroll), f"type the {what}")
        p.setFont(f.hand_small)
        x = pg.x0
        for part, key in (("settings", ("settings", None)), (" has the other choices, like keeping this PC's copy instead.", None)):
            p.setPen((shade(T.red, .75) if self.hover == key else T.red) if key else T.pencil)
            p.drawText(QPointF(x, pg.baseline(self.link_k + 2) - self.scroll), part)
            x += fm.horizontalAdvance(part)

    link_k = 5


class FlyleafContent(Content):
    """The very first page: the book's title and who it belongs to."""
    lined = False

    def setup(self):
        pg, app = self.page, self.app
        self.cx = (pg.x0 + pg.x1) / 2
        self.lw = 270
        self.line_y = pg.h * .6 + 32 + pg.L
        self.name = PaperLineEdit(pg, app, app.settings.get("owner", ""), "your name", center=True)
        self.name.place(self.cx - self.lw / 2, self.line_y - 7, self.lw)
        self.name.textChanged.connect(self._named)
        self.name.show()
        self.widgets.append(self.name)

    def _named(self, txt):
        self.app.settings["owner"] = txt.strip()
        self.app.schedule_save()

    def paint(self, p):
        pg, T, f, cx = self.page, self.T, self.f, self.cx
        start = self.book.start
        y = pg.h * .22

        def center(text, font, color, baseline):
            p.setFont(font)
            p.setPen(color)
            p.drawText(QPointF(cx - QFontMetricsF(font).horizontalAdvance(text) / 2, baseline), text)

        if T.cafe:
            paint_cup(p, T, cx, y + 4)
        else:
            paint_flourish(p, T, cx, y - 8)
        center("My Journal", f.big_title(T), T.ink, y + 78)
        center(f"begun {start:%B} {start.day}, {start.year}", f.serif_it, T.pencil, y + 122)
        fy = y + 150
        p.setPen(QPen(T.faint, 1))
        p.drawLine(QPointF(cx - 110, fy), QPointF(cx - 14, fy))
        p.drawLine(QPointF(cx + 14, fy), QPointF(cx + 110, fy))
        p.setBrush(T.faint)
        p.drawPolygon(QPolygonF([QPointF(cx, fy - 4), QPointF(cx + 4, fy), QPointF(cx, fy + 4), QPointF(cx - 4, fy)]))
        center("this journal belongs to", f.serif_it, T.pencil, pg.h * .6)
        p.setPen(QPen(T.pencil, 1))
        p.drawLine(QPointF(cx - self.lw / 2, self.line_y), QPointF(cx + self.lw / 2, self.line_y))

    def focus(self):
        self.name.setFocus()


def paint_flourish(p, T, cx, cy):
    """A small hand-drawn swash, mirrored either side of a dot."""
    pen = QPen(T.pencil, 1.4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for s in (1, -1):
        path = QPainterPath(QPointF(cx + s * 9, cy))
        path.cubicTo(QPointF(cx + s * 30, cy - 14), QPointF(cx + s * 46, cy + 12), QPointF(cx + s * 66, cy))
        path.cubicTo(QPointF(cx + s * 74, cy - 5), QPointF(cx + s * 70, cy - 12), QPointF(cx + s * 63, cy - 8))
        p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(T.pencil)
    p.drawEllipse(QPointF(cx, cy), 3, 3)


def paint_cup(p, T, cx, cy):
    """A little hand-drawn coffee cup with steam curling up from it."""
    pen = QPen(T.pencil, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(qc(T.tabs[0], 70))
    cup = QPainterPath(QPointF(cx - 20, cy - 8))
    cup.lineTo(cx + 20, cy - 8)
    cup.cubicTo(QPointF(cx + 19, cy + 10), QPointF(cx + 12, cy + 18), QPointF(cx, cy + 18))
    cup.cubicTo(QPointF(cx - 12, cy + 18), QPointF(cx - 19, cy + 10), QPointF(cx - 20, cy - 8))
    p.drawPath(cup)
    p.setBrush(Qt.BrushStyle.NoBrush)
    handle = QPainterPath(QPointF(cx + 19, cy - 3))
    handle.cubicTo(QPointF(cx + 31, cy - 5), QPointF(cx + 31, cy + 9), QPointF(cx + 15, cy + 10))
    p.drawPath(handle)
    p.drawLine(QPointF(cx - 30, cy + 22), QPointF(cx + 30, cy + 22))          # saucer
    p.setPen(QPen(T.faint, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for dx in (-8, 0, 8):                                                     # steam
        s = QPainterPath(QPointF(cx + dx, cy - 13))
        s.cubicTo(QPointF(cx + dx - 6, cy - 19), QPointF(cx + dx + 6, cy - 25), QPointF(cx + dx, cy - 31))
        p.drawPath(s)


def paint_checkbox(p, T, rect, checked, seed):
    rnd = random.Random(seed)
    j = lambda: rnd.uniform(-.9, .9)
    x, y, b = rect.x(), rect.y(), rect.width()
    box = make_path([(x + j(), y + j()), (x + b + j(), y + j()), (x + b + j(), y + b + j()), (x + j(), y + b + j())])
    pen = QPen(T.ink, 1.5)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    if T.cafe:                                          # bullet-journal circles in the café
        p.drawEllipse(QPointF(x + b / 2 + j() * .3, y + b / 2), b / 2 + .5, b / 2 + .5)
    else:
        p.drawPath(box)
    if checked:
        tick = QPainterPath(QPointF(x + b * .1, y + b * .5))
        tick.quadTo(QPointF(x + b * .3, y + b * .66), QPointF(x + b * .42, y + b * .94))
        tick.quadTo(QPointF(x + b * .62, y + b * .25), QPointF(x + b * 1.2, y - b * .3))
        pen = QPen(T.red, 2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPath(tick)


def paint_order_link(p, content, r, text):
    """The Done list's order, at the top of the page: click it to turn the list the other way up."""
    T, f = content.T, content.f
    ink = shade(T.red, .75) if content.hover == ("order", None) else qc(T.red, 200)
    p.setPen(QPen(ink, 1.3))
    cx, cy = r.left() + 6, r.center().y()
    p.drawLine(QPointF(cx - 2.5, cy - 6), QPointF(cx - 2.5, cy + 5))      # ⇅
    p.drawLine(QPointF(cx - 2.5, cy - 6), QPointF(cx - 5, cy - 3))
    p.drawLine(QPointF(cx - 2.5, cy - 6), QPointF(cx, cy - 3))
    p.drawLine(QPointF(cx + 2.5, cy + 6), QPointF(cx + 2.5, cy - 5))
    p.drawLine(QPointF(cx + 2.5, cy + 6), QPointF(cx, cy + 3))
    p.drawLine(QPointF(cx + 2.5, cy + 6), QPointF(cx + 5, cy + 3))
    p.setFont(f.hand_small)
    p.setPen(ink)
    p.drawText(QPointF(r.left() + 16, cy + QFontMetricsF(f.hand_small).ascent() / 2 - 1), text)


def paint_find_link(p, content, r):
    """find, with a little magnifying glass, at the top of a page."""
    T, f = content.T, content.f
    ink = shade(T.red, .75) if content.hover == ("find", None) else qc(T.red, 200)
    p.setPen(QPen(ink, 1.4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    cy = r.center().y()
    p.drawEllipse(QPointF(r.left() + 6, cy - 1), 5, 5)
    p.drawLine(QPointF(r.left() + 9.6, cy + 2.6), QPointF(r.left() + 13.5, cy + 6.5))
    p.setFont(f.hand_small)
    p.setPen(ink)
    p.drawText(QPointF(r.left() + 19, cy + QFontMetricsF(f.hand_small).ascent() / 2 - 1), "find")


def paint_flash(p, content, t, k, n):
    """The task just picked in Find, picked out with the highlighter for a moment."""
    if content.book.todo_flash != t["id"]:
        return
    pg = content.page
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(qc(content.T.select, 200))
    p.drawRoundedRect(QRectF(pg.x0 - 8, pg.row_top(k) + 3 - content.scroll, pg.x1 - pg.x0 + 12, n * pg.L - 4), 5, 5)


def todo_menu(content, t, edit, e):
    """Right-click a task: edit it, tick it off (or back on), archive it, or delete it."""
    book = content.book
    m = paper_menu(content.app, content.page)
    m.addAction("Edit", edit)
    shop = not t["done"] and todo_section(t) == "shop"
    if shop:
        m.addAction("Not got yet" if t.get("got") else "Got it", lambda: book.toggle_todo(t))
    else:
        m.addAction("Not done yet" if t["done"] else "Mark as done", lambda: book.toggle_todo(t))
    if not t["done"]:
        for key, name in SECTIONS_TODO:
            if key != todo_section(t):
                m.addAction(f"Move to {name}", lambda key=key: book.move_todo(t, key))
    if shop and shopping_got(book.app):
        m.addAction("Archive ticked-off shopping", book.archive_shopping)
        m.addAction("Clear ticked-off shopping", book.clear_shopping)
    if t["done"]:
        if t.get("archived"):
            m.addAction("Back to the To-Do page", lambda: book.archive_todo(t, False))
        else:
            m.addAction("Archive", lambda: book.archive_todo(t, True))
            if sum(1 for x in book.app.store.todos if x["done"] and not x.get("archived")) > 1:
                m.addAction("Archive all crossed-off tasks", book.archive_done)
    m.addSeparator()
    m.addAction("Delete", lambda: book.delete_todo(t))
    if t["done"] and not t.get("archived") and \
            sum(1 for x in book.app.store.todos if x["done"] and not x.get("archived")) > 1:
        m.addAction("Delete all crossed-off tasks", book.clear_done)      # (asks first)
    m.exec(e.globalPosition().toPoint() if hasattr(e, "globalPosition") else e.globalPos())


def day_text(iso):
    """A day, short: today, yesterday, 14 Dec, 3 Mar 2025."""
    try:
        d = dt.datetime.fromisoformat(iso).date()
    except (TypeError, ValueError):
        return ""
    days = (dt.date.today() - d).days
    return ("today" if days == 0 else "yesterday" if days == 1 else
            f"{d.day} {d:%b}" if d.year == dt.date.today().year else f"{d.day} {d:%b} {d.year}")


def search_todos(app, q):
    """What the Find box shows on the To-Do pages: every task with all the words typed (in its words, or in
    when it was done: "yesterday", "14 Dec"), still to do first, then crossed off and archived, newest first.
    Tasks whose own words match come before ones found only by when they were done."""
    words = q.lower().split()
    todo = [t for t in app.store.todos if not t["done"]]
    done = sorted((t for t in app.store.todos if t["done"]), key=lambda t: t.get("done_at") or "", reverse=True)
    out = []
    for t in todo + [t for t in done if not t.get("archived")] + [t for t in done if t.get("archived")]:
        when = when_text(t.get("done_at")) if t["done"] else ""
        text = t["text"].replace("\n", " ")
        if not all(w in text.lower() + " " + when.lower() for w in words):
            continue
        section = todo_section(t)
        where = (("archived" if t.get("archived") else "done") if t["done"] else
                 ("shopping list, got" if t.get("got") else "shopping list") if section == "shop" else f"to do {section}")
        added = day_text(t.get("created"))
        detail = " · ".join(x for x in (f"done {when}" if when else "", f"added {added}" if added else "") if x)
        out.append({"kind": "hit", "title": text, "todo": t, "snip": (detail, "", ""), "info": where,
                    "words": all(w in text.lower() for w in words)})
    for lst in sorted(app.store.shop_lists, key=lambda x: x.get("archived") or "", reverse=True):
        stamp = list_stamp(lst.get("archived"))         # past shopping lists: what was on them, and when
        for it in lst.get("items", []):
            text = it.get("text", "").replace("\n", " ")
            if not all(w in text.lower() + " " + stamp.lower() for w in words):
                continue
            out.append({"kind": "hit", "title": text, "shoplist": lst, "snip": (f"archived {stamp}", "", ""),
                        "info": "past shopping list, got" if it.get("got") else "past shopping list",
                        "words": all(w in text.lower() for w in words)})
    out.sort(key=lambda r: not r["words"])
    return out


SECTIONS_TODO = (("today", "Today"), ("soon", "Soon"), ("shop", "Shopping"))
PAGE_SECTIONS = SECTIONS_TODO[:2]        # on the To-Do page; Shopping is on its own note, clipped to the cover


def todo_section(t):
    """Which list a task is on: "today", "soon" or "shop" (tasks from before there were lists are today's)."""
    return t["when"] if t.get("when") in ("soon", "shop") else "today"


def shopping_got(app):
    """What's been ticked off on the shopping list (still on it, crossed out, until it's cleared)."""
    return [t for t in app.store.todos if not t["done"] and todo_section(t) == "shop" and t.get("got")]


class TodoContent(Content):
    """The left page of To-Do: Today and Soon, each with its own "add a task…" line. Drag a task to move it
    between them (or up and down, or onto the shopping note); click it to change its words."""
    key = "todo"
    scrollbar = True

    def setup(self):
        pg, app, book = self.page, self.app, self.book
        self.fm = QFontMetricsF(self.f.hand)
        self.b = pg.L * .5
        self.tx = pg.x0 + self.b + 14
        self.tw = pg.x1 - self.tx - 24
        app.store.todos[:] = [t for t in app.store.todos if t["text"].strip()]
        self.editing = None
        self.drag = None            # a task being dragged: {"t", "k", "start", "moving"}
        self.drop = None            # where it would land: (section, index)
        self.drag_pos = None
        self.entries = {}
        for key, _ in PAGE_SECTIONS:
            ed = PaperLineEdit(pg, app, book.todo_drafts.get(key, ""), "add a task…")
            ed.textChanged.connect(lambda s, key=key: book.todo_drafts.__setitem__(key, s))
            ed.returnPressed.connect(lambda key=key: book.add_todo(key))
            ed.show()
            self.entries[key] = ed
            self.widgets.append(ed)
        self.entry = self.entries["today"]
        self.rebuild()

    def rebuild(self):
        """self.rows: (task, k, lines, section); self.heads[section] = heading's row; self.new_ks[section] = its
        "add a task…" row. Today first, then a gap, then Soon."""
        pg = self.page
        todo = [t for t in self.app.store.todos if not t.get("archived")]   # crossed-off ones stay, crossed out
        self.rows, self.heads, self.new_ks, k = [], {}, {}, 0
        for i, (key, _) in enumerate(PAGE_SECTIONS):
            if i:
                k += 1                                     # a blank line between the two
            self.heads[key] = k
            k += 1
            for t in (t for t in todo if todo_section(t) == key):
                lines = wrap_text(self.fm, t["text"], self.tw)
                self.rows.append((t, k, lines, key))
                k += len(lines)
            self.new_ks[key] = k
            k += 1
        self.new_k = self.new_ks["today"]
        self.links = []                                    # under the lists, once something's crossed off
        if any(t["done"] for t, *_ in self.rows):
            self.links = [("archive crossed-off tasks", ("archive", None), self.book.archive_done),
                          ("clear crossed-off tasks", ("clear", None), self.book.clear_done)]
            k += 1
        self.link_k = k
        k += len(self.links)
        self.max_scroll = max(0.0, pg.rule_y(k + 1) - (pg.h - 30))
        self.scroll = min(self.scroll, self.max_scroll)
        self.place()

    def place(self):
        pg = self.page
        for key, ed in self.entries.items():
            ed.place(self.tx, pg.baseline(self.new_ks[key]) - self.scroll, self.tw)
        if self.editing:
            ed, k = self.editing[1], self.editing[2]
            ed.place(self.tx, pg.baseline(k) - self.scroll, self.tw)

    def box_rect(self, k):
        pg, b = self.page, self.b
        return QRectF(pg.x0, pg.baseline(k) - b + 1 - self.scroll, b, b)

    def items(self):
        pg, out = self.page, []
        for t, k, lines, _ in self.rows:
            top = pg.row_top(k) - self.scroll
            out.append((QRectF(self.tx, top, self.tw, len(lines) * pg.L), ("text", t["id"]),
                        lambda t=t, k=k: self.start_edit(t, k)))
            out.append((self.box_rect(k).adjusted(-5, -5, 5, 5), ("box", t["id"]),
                        lambda t=t: self.book.tick(t, [r[0] for r in self.rows])))
            out.append((QRectF(pg.x1 - 16, top, 22, pg.L), ("del", t["id"]),
                        lambda t=t: self.book.delete_todo(t)))
        out.append((self.find_rect(), ("find", None), self.app.open_find))
        for r, key, action in self.link_rects():
            out.append((r, key, action))
        return out

    def link_rects(self):
        pg, sfm = self.page, QFontMetricsF(self.f.hand_small)
        return [(QRectF(pg.x0, pg.baseline(self.link_k + i) - self.scroll - sfm.ascent() - 2,
                        sfm.horizontalAdvance(text) + 4, sfm.height() + 4), key, action)
                for i, (text, key, action) in enumerate(self.links)]

    def find_rect(self):
        w = QFontMetricsF(self.f.hand_small).horizontalAdvance("find") + 22
        return QRectF(self.page.x1 - w, 18 - self.scroll, w, 24)


    def context(self, e):
        key, _ = self.hit(e.position())
        row = next((r for r in self.rows if key and key[0] in ("text", "box", "del") and r[0]["id"] == key[1]), None)
        if row:
            todo_menu(self, row[0], lambda: self.start_edit(row[0], row[1]), e)

    # -- dragging a task to Today or Soon
    def press(self, e):
        pos = e.position()
        if e.type() != QEvent.Type.MouseButtonDblClick and not (self.bar_shown() and self.bar_track().adjusted(-7, 0, 7, 0).contains(pos)):
            key, _ = self.hit(pos)
            row = next((r for r in self.rows if key and key[0] == "text" and r[0]["id"] == key[1]), None)
            if row:
                self.drag = {"t": row[0], "k": row[1], "start": pos, "moving": False}
                return
        super().press(e)

    def drop_at(self, pos):
        """(section, index) for a task dropped at pos: the list whose part of the page it's over, and how many
        of that list's other tasks sit above it."""
        note = self.book.shop_note
        at = note.from_book(QPointF(self.page.mapTo(self.book, pos.toPoint())))
        if note.state != "gone" and note.over(at) and not (self.drag and self.drag["t"]["done"]):  # over the shopping note
            if note.state == "peek":
                note.pull_out()                              # (just its edge showing: out it comes)
            elif note.anim.state() != QAbstractAnimation.State.Running:
                return "shop", note.index_at(at.y(), self.drag["t"] if self.drag else None)
        pg, y = self.page, pos.y() + self.scroll
        section = PAGE_SECTIONS[0][0]
        for key, _ in PAGE_SECTIONS:                     # the last list whose heading it's below
            if y >= pg.row_top(self.heads[key]) - pg.L * .5:
                section = key
        moving = self.drag["t"] if self.drag else None
        mine = [r for r in self.rows if r[3] == section and r[0] is not moving]
        index = sum(1 for _, k, lines, _ in mine if pg.row_top(k) + len(lines) * pg.L / 2 < y)
        return section, index

    def move(self, e):
        d = self.drag
        if d is not None:
            if not (e.buttons() & Qt.MouseButton.LeftButton):
                self.drag = None
            else:
                pos = e.position()
                if not d["moving"] and (pos - d["start"]).manhattanLength() > 8:
                    d["moving"] = True
                if d["moving"]:
                    pg = self.page
                    if pos.y() < pg.ty and self.scroll > 0:                    # near the edges: scroll along
                        self.set_scroll(self.scroll - pg.L / 2)
                    elif pos.y() > pg.h - 40 and self.scroll < self.max_scroll:
                        self.set_scroll(self.scroll + pg.L / 2)
                    self.drop, self.drag_pos = self.drop_at(pos), pos
                    self.book.shop_note.show_drop(d["t"], self.drop[1] if self.drop[0] == "shop" else None)
                    self.page.setCursor(Qt.CursorShape.ClosedHandCursor)
                    self.page.update()
                return
        super().move(e)

    def release(self, e):
        d = self.drag
        if d is not None:
            self.drag, drop, self.drop, self.drag_pos = None, self.drop, None, None
            self.book.shop_note.show_drop(None)
            if d["moving"]:
                self.page.setCursor(Qt.CursorShape.ArrowCursor)
                if drop:
                    self.book.move_todo(d["t"], *drop)
                else:
                    self.page.update()
            else:
                self.start_edit(d["t"], d["k"])
            return
        super().release(e)

    def paint(self, p):
        pg, T, f = self.page, self.T, self.f
        pg.paint_header(p, "To-Do", "little things to get done", self.scroll)
        paint_find_link(p, self, self.find_rect())
        pg.draw_rules(p, self.scroll)
        sfm = QFontMetricsF(f.hand_small)
        dragging = self.drag and self.drag["moving"]
        for key, name in PAGE_SECTIONS:                  # the two headings, with how many are on each
            y = pg.baseline(self.heads[key]) - self.scroll
            target = dragging and self.drop and self.drop[0] == key
            p.setFont(f.hand)
            p.setPen(T.red if target else T.ink)
            p.drawText(QPointF(pg.x0, y), name)
            w = self.fm.horizontalAdvance(name)
            p.setPen(QPen(qc(T.red if target else T.ink, 170), 1.3))
            p.drawLine(QPointF(pg.x0, y + 4), QPointF(pg.x0 + w + 6, y + 3))
            n = sum(1 for r in self.rows if r[3] == key and not r[0].get("got") and not r[0]["done"])
            if n:
                p.setFont(f.hand_small)
                p.setPen(T.pencil)
                p.drawText(QPointF(pg.x0 + w + 14, y), str(n))
        hover_id = self.hover[1] if self.hover and not dragging else None
        asc = self.fm.ascent()
        for t, k, lines, section in self.rows:
            paint_flash(p, self, t, k, len(lines))
            moving = dragging and self.drag["t"] is t
            got = (section == "shop" and t.get("got")) or t["done"]
            paint_checkbox(p, T, self.box_rect(k), bool(got), t["id"])
            if self.editing and self.editing[0] is t:
                continue
            p.setFont(f.hand)
            for j, line in enumerate(lines):
                y = pg.baseline(k + j) - self.scroll
                p.setPen(T.faint if moving else T.pencil if got else T.ink)
                p.drawText(QPointF(self.tx, y), line)
                if got:                                  # in the basket: crossed out, like the Done page
                    pen = QPen(qc(T.ink, 210), 1.6)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    p.setPen(pen)
                    w = self.fm.horizontalAdvance(line)
                    p.drawLine(QPointF(self.tx - 3, y - asc * .3 + 1), QPointF(self.tx + w + 4, y - asc * .34 - 1))
            if hover_id == t["id"]:
                p.setPen(T.red if self.hover[0] == "del" else T.faint)
                p.drawText(QPointF(pg.x1 - 12, pg.baseline(k) - self.scroll), "×")
        p.setFont(f.hand_small)
        for i, (text, key, _) in enumerate(self.links):       # archive / clear the crossed-off ones
            p.setPen(shade(T.red, .8) if self.hover == key else T.red)
            p.drawText(QPointF(pg.x0, pg.baseline(self.link_k + i) - self.scroll), text)
        p.setFont(f.hand)
        p.setPen(T.pencil)
        for key in self.new_ks:
            p.drawText(QPointF(pg.x0 + 1, pg.baseline(self.new_ks[key]) - self.scroll), "+")
        if dragging and self.drop and self.drop[0] in self.new_ks:   # where it'll go: a red line between tasks
            section, index = self.drop
            mine = [r for r in self.rows if r[3] == section and r[0] is not self.drag["t"]]
            y = pg.row_top(mine[index][1] if index < len(mine) else self.new_ks[section]) - self.scroll + 2
            pen = QPen(T.red, 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(pg.x0 - 4, y), QPointF(pg.x1 - 20, y))
            p.setBrush(T.red)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(pg.x0 - 4, y), 3, 3)
        if dragging and self.drag_pos is not None:       # the task, following the pointer
            text = self.fm.elidedText(self.drag["t"]["text"], Qt.TextElideMode.ElideRight, 260)
            r = QRectF(self.drag_pos.x() + 14, self.drag_pos.y() + 6, self.fm.horizontalAdvance(text) + 16, self.fm.height() + 6)
            p.setPen(QPen(qc(T.ink, 60), 1))
            p.setBrush(qc(T.paper_light, 235))
            p.drawRoundedRect(r, 5, 5)
            p.setFont(f.hand)
            p.setPen(T.ink)
            p.drawText(QPointF(r.left() + 8, r.top() + 3 + self.fm.ascent()), text)

    def show_drop(self, t, drop=None, pos=None):
        """An item dragged off the shopping note, over this page: where it'd land (t None: not any more)."""
        if t is None:
            if self.drag and self.drag.get("ext"):
                self.drag = self.drop = self.drag_pos = None
                self.page.update()
            return
        self.drag = {"t": t, "k": -1, "start": QPointF(), "moving": True, "ext": True}
        self.drop, self.drag_pos = drop, pos
        self.page.update()

    def start_edit(self, t, k):
        state = {"done": False}

        def finish(keep=True):
            if state["done"]:
                return
            state["done"] = True
            if keep and ed.text().strip():
                t["text"] = ed.text().strip()
                self.app.schedule_save()
            QTimer.singleShot(0, lambda: self.book.render_spread(keep_scroll=True))   # (staying scrolled where it was)

        ed = PaperLineEdit(self.page, self.app, t["text"], on_escape=lambda: finish(False))
        ed.editingFinished.connect(finish)
        self.editing = (t, ed, k)
        self.widgets.append(ed)
        self.place()
        ed.show()
        ed.setFocus()
        self.page.update()

    def focus(self):
        self.entries.get(self.book.todo_focus, self.entry).setFocus()


class DoneContent(Content):
    """The right page of To-Do: the archive, crossed-off tasks put away (with when they were done)."""
    scrollbar = True

    def setup(self):
        pg = self.page
        self.fm = QFontMetricsF(self.f.hand)
        self.b = pg.L * .5
        self.tx = pg.x0 + self.b + 14
        self.tw = pg.x1 - self.tx - 24
        self.sfm = QFontMetricsF(self.f.hand_small)
        self.editing = None
        self.rebuild()

    def rebuild(self):
        pg, book = self.page, self.book
        archive = True                                     # (the right page is the archive)
        done = [t for t in self.app.store.todos if t["done"]]
        self.n_archived = sum(1 for t in done if t.get("archived"))
        shown = sorted((t for t in done if bool(t.get("archived")) == archive),
                       key=lambda t: t.get("done_at") or "")
        if self.app.settings.get("todo_newest_first", False):
            shown.reverse()
        self.rows, self.heads, k = [], [], 0             # grouped by the day each was done, under its heading
        for t in shown:
            day = done_day(t.get("done_at"))
            if not self.heads or self.heads[-1][1] != day:
                if self.heads:
                    k += 1                                 # a blank line between days
                self.heads.append([k, day, 0])
                k += 1
            self.heads[-1][2] += 1
            try:                                           # (the heading says the day: just the time here)
                when = time_text(dt.datetime.fromisoformat(t.get("done_at")))
            except (TypeError, ValueError):
                when = ""
            ww = self.sfm.horizontalAdvance(when) + 14 if when else 0
            lines = wrap_text(self.fm, t["text"], self.tw - ww)
            self.rows.append((t, k, lines, when))
            k += len(lines)
        self.end_k = k
        # under the list: (text, key, action)
        self.links = [("empty the archive", ("empty", None), book.empty_archive) if self.rows
                      else ("nothing archived yet", None, None)]
        self.link_k = k + 1 if self.rows else 0
        self.max_scroll = max(0.0, pg.rule_y(self.link_k + len(self.links) + 1) - (pg.h - 30))
        self.scroll = min(self.scroll, self.max_scroll)
        self.place()

    def place(self):
        if self.editing:
            ed, k = self.editing[1], self.editing[2]
            ed.place(self.tx, self.page.baseline(k) - self.scroll, self.tw)

    def order_rect(self):
        w = QFontMetricsF(self.f.hand_small).horizontalAdvance(self.order_text()) + 20
        return QRectF(self.page.x1 - w, 18 - self.scroll, w, 24)

    def order_text(self):
        return "newest at the top" if self.app.settings.get("todo_newest_first") else "oldest at the top"

    def start_edit(self, t, k):
        """Change a crossed-off task's words, where it is."""
        state = {"done": False}

        def finish(keep=True):
            if state["done"]:
                return
            state["done"] = True
            if keep and ed.text().strip():
                t["text"] = ed.text().strip()
                self.app.schedule_save()
            QTimer.singleShot(0, lambda: self.book.render_spread(keep_scroll=True))   # (staying scrolled where it was)

        ed = PaperLineEdit(self.page, self.app, t["text"], on_escape=lambda: finish(False))
        ed.editingFinished.connect(finish)
        self.editing = (t, ed, k)
        self.widgets.append(ed)
        self.place()
        ed.show()
        ed.setFocus()
        self.page.update()

    def press(self, e):
        if e.type() == QEvent.Type.MouseButtonDblClick:
            return
        super().press(e)

    def context(self, e):
        key, _ = self.hit(e.position())
        row = next((r for r in self.rows if key and key[0] in ("text", "box", "del") and r[0]["id"] == key[1]), None)
        if row:
            todo_menu(self, row[0], lambda: self.start_edit(row[0], row[1]), e)

    def double(self, e):
        key, _ = self.hit(e.position())
        row = next((r for r in self.rows if key and key[0] == "text" and r[0]["id"] == key[1]), None)
        if row:
            self.start_edit(row[0], row[1])

    def items(self):
        pg, out = self.page, []
        for t, k, lines, _ in self.rows:
            top = pg.row_top(k) - self.scroll
            out.append((QRectF(self.tx, top, self.tw, len(lines) * pg.L), ("text", t["id"]), None))
            out.append((QRectF(pg.x0 - 5, pg.baseline(k) - self.b - 4 - self.scroll, self.b + 10, self.b + 10),
                        ("box", t["id"]), lambda t=t: self.book.tick(t, [r[0] for r in self.rows])))
            out.append((QRectF(pg.x1 - 16, top, 22, pg.L), ("del", t["id"]), lambda t=t: self.book.delete_todo(t)))
        if len(self.rows) > 1:
            out.append((self.order_rect(), ("order", None), self.book.flip_todo_order))
        for i, (text, key, action) in enumerate(self.links):
            if key:
                y = pg.baseline(self.link_k + i) - self.scroll
                out.append((QRectF(pg.x0, y - self.sfm.ascent(), self.sfm.horizontalAdvance(text), self.sfm.height()),
                            key, action))
        return out

    def paint(self, p):
        pg, T, f = self.page, self.T, self.f
        pg.paint_header(p, "Done", "crossed off and put away", self.scroll)
        if len(self.rows) > 1:
            paint_order_link(p, self, self.order_rect(), self.order_text())
        pg.draw_rules(p, self.scroll)
        for k, day, n in self.heads:                     # each day's heading, as on the To-Do page, with how many
            y = pg.baseline(k) - self.scroll
            p.setFont(f.hand)
            p.setPen(T.ink)
            p.drawText(QPointF(pg.x0, y), day)
            w = self.fm.horizontalAdvance(day)
            p.setPen(QPen(qc(T.ink, 170), 1.3))
            p.drawLine(QPointF(pg.x0, y + 4), QPointF(pg.x0 + w + 6, y + 3))
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(QPointF(pg.x0 + w + 14, y), str(n))
        hover_id = self.hover[1] if self.hover else None
        asc = self.fm.ascent()
        for t, k, lines, when in self.rows:
            paint_flash(p, self, t, k, len(lines))
            paint_checkbox(p, T, QRectF(pg.x0, pg.baseline(k) - self.b + 1 - self.scroll, self.b, self.b), True, t["id"])
            if when:                                       # when it was crossed off, pencilled in at the end
                p.setFont(f.hand_small)
                p.setPen(T.pencil)
                p.drawText(QPointF(pg.x1 - 22 - self.sfm.horizontalAdvance(when), pg.baseline(k) - self.scroll), when)
            if self.editing and self.editing[0] is t:
                continue
            p.setFont(f.hand)
            for j, line in enumerate(lines):
                y = pg.baseline(k + j) - self.scroll
                p.setPen(T.pencil)
                p.drawText(QPointF(self.tx, y), line)
                pen = QPen(qc(T.ink, 210), 1.6)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                p.setPen(pen)
                w = self.fm.horizontalAdvance(line)
                p.drawLine(QPointF(self.tx - 3, y - asc * .3 + 1), QPointF(self.tx + w + 4, y - asc * .34 - 1))
            if hover_id == t["id"]:
                p.setPen(T.red if self.hover[0] == "del" else T.faint)
                p.drawText(QPointF(pg.x1 - 12, pg.baseline(k) - self.scroll), "×")
        p.setFont(f.hand_small)
        for i, (text, key, _) in enumerate(self.links):
            p.setPen(T.faint if not key else shade(T.red, .8) if self.hover == key else T.red)
            p.drawText(QPointF(pg.x0, pg.baseline(self.link_k + i) - self.scroll), text)


class PadsContent(Content):
    def setup(self):
        pg = self.page
        cols, gap = 3, 26
        size = min((pg.x1 - pg.x0 - gap * (cols - 1)) / cols, pg.h * .2)
        y0 = pg.ty + 16
        self.pads = []
        for i, (name, col) in enumerate(NOTE_COLORS.items()):
            r, c = divmod(i, cols)
            self.pads.append((name, col, QRectF(pg.x0 + c * (size + gap), y0 + r * (size + gap + 8), size, size)))
        bottom = self.pads[-1][2].bottom() + 14
        self.tips_k = max(0, math.ceil((bottom - pg.ty) / pg.L))

    def items(self):
        return [(r, ("pad", name), lambda col=col: self.app.new_note(col)) for name, col, r in self.pads]

    def paint(self, p):
        pg, T, f = self.page, self.T, self.f
        pg.paint_header(p, "Sticky Notes", "peel one off for your desktop")
        pg.draw_rules(p, start_k=self.tips_k)
        for name, col, r in self.pads:
            col = note_tint(T, col)
            lift = -3 if self.hover == ("pad", name) else 0
            r = r.translated(0, lift)
            for i in range(6):                                     # soft shadow
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc("#000000", 12 - i * 1.5))
                p.drawRoundedRect(r.adjusted(-i + 2, -i + 5 - lift, i + 4, i + 7 - lift), 3 + i, 3 + i)
            for j in (3, 2, 1):                                    # the pad underneath
                p.setBrush(shade(col, 1 - j * .045))
                p.setPen(QPen(shade(col, .8), .8))
                p.drawRect(r.translated(j * 2.5, j * 2.5))
            g = QLinearGradient(r.topLeft(), r.bottomRight())
            g.setColorAt(0, shade(col, 1.03))
            g.setColorAt(1, shade(col, .95))
            p.setBrush(g)
            p.drawRect(r)
            p.fillRect(QRectF(r.x(), r.y(), r.width(), r.height() * .15), shade(col, .93))
            p.setFont(f.script)
            p.setPen(shade(col, .55))
            p.drawText(r.adjusted(0, 6, 0, 0), CENTER, "+")
        tips = ["click a pad to stick a new note on your desktop",
                "drag a note by its top bar, resize from the corner",
                "the pin button keeps a note above other windows",
                "the book button on a note opens this journal",
                "Ctrl+N makes a new note any time"]
        p.setFont(f.hand_small)
        p.setPen(T.pencil)
        for j, tip in enumerate(tips):
            p.drawText(QPointF(pg.x0, pg.baseline(self.tips_k + j)), "• " + tip)


class NoteListContent(Content):
    scrollbar = True

    def setup(self):
        pg = self.page
        notes = self.app.store.notes
        cols, gap = 2, 24
        mw = (pg.x1 - pg.x0 - gap) / cols
        mh = mw * .62
        y0 = pg.ty + 14
        self.minis = []
        for i, note in enumerate(notes):
            r, c = divmod(i, cols)
            self.minis.append((note, QRectF(pg.x0 + c * (mw + gap), y0 + r * (mh + 44), mw, mh)))
        rows = math.ceil(len(notes) / cols)
        self.link_k = max(0, math.ceil((y0 + rows * (mh + 44) - pg.ty) / pg.L)) if notes else 0
        self.max_scroll = max(0.0, pg.rule_y(self.link_k + 2) - (pg.h - 30))
        self.scroll = min(self.scroll, self.max_scroll)

    def toggle(self, note):
        if note.get("visible"):
            self.app.hide_note(note)
        else:
            self.app.open_note(note)

    def items(self):
        out = [(r.translated(0, -self.scroll), ("note", n["id"]), lambda n=n: self.toggle(n)) for n, r in self.minis]
        if self.minis:
            fm = QFontMetricsF(self.f.hand_small)
            y = self.page.baseline(self.link_k) - self.scroll - fm.ascent()
            x0 = self.page.x0
            out.append((QRectF(x0, y, fm.horizontalAdvance("show all"), fm.height()), ("all", 1), self.app.show_all_notes))
            out.append((QRectF(x0 + 90, y, fm.horizontalAdvance("hide all"), fm.height()), ("all", 0),
                        self.app.hide_all_notes))
            out.append((QRectF(x0 + 180, y, fm.horizontalAdvance("delete all"), fm.height()), ("all", -1),
                        self.app.delete_all_notes))
        return out

    def context(self, e):
        key, _ = self.hit(e.position())
        if not key or key[0] != "note":
            return
        note = next(n for n, _ in self.minis if n["id"] == key[1])
        app = self.app
        m = paper_menu(app, self.page)
        if note.get("visible"):
            m.addAction("Bring to front", lambda: app.open_note(note))
            m.addAction("Hide", lambda: app.hide_note(note))
        else:
            m.addAction("Show on desktop", lambda: app.open_note(note))
        m.addSeparator()
        m.addAction("Delete", lambda: app.delete_note(note))
        m.exec(e.globalPosition().toPoint())

    def paint(self, p):
        pg, T, f = self.page, self.T, self.f
        notes = self.app.store.notes
        on = sum(1 for n in notes if n.get("visible"))
        pg.paint_header(p, "Your Notes", f"{on} on your desktop" if notes else "", self.scroll)
        if not notes:
            pg.draw_rules(p)
            p.setFont(f.hand)
            p.setPen(T.faint)
            p.drawText(QPointF(pg.x0, pg.baseline(0)), "no notes yet — click a pad on the left")
            return
        pg.draw_rules(p, self.scroll, start_k=self.link_k)
        for note, r in self.minis:
            r = r.translated(0, -self.scroll)
            visible = note.get("visible")
            col = note_tint(T, note["color"]) if visible else mix(note_tint(T, note["color"]), T.paper, .55)
            if self.hover == ("note", note["id"]):
                r = r.translated(0, -2)
            for i in range(5):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc("#000000", 11 - i * 2))
                p.drawRoundedRect(r.adjusted(-i + 2, -i + 4, i + 3, i + 6), 3 + i, 3 + i)
            p.setBrush(col)
            p.setPen(QPen(shade(col, .82), .8))
            p.drawRect(r)
            if T.torn:
                paint_tack(p, T, r.center().x(), r.y() + 9, 5)
            elif T.cafe:
                paint_washi_strip(p, r.center().x(), r.y() + 1, 52, 14, -3, T.tabs[sum(map(ord, note["id"])) % 3],
                                  ord(note["id"][-1]) % 2 == 0, ord(note["id"][0]))
            else:
                p.fillRect(QRectF(r.x(), r.y(), r.width(), r.height() * .14), shade(col, .93))
            # the note's words, wrapped to the little note and as many lines as fit (… if there's more)
            fm = QFontMetricsF(f.mini)
            text_r = QRectF(r.x() + 10, r.y() + r.height() * .14 + 6, r.width() - 20, 0)
            text_r.setBottom(r.bottom() - 6)
            text = re.sub(r"\n{3,}", "\n\n", note["text"].strip().replace("\r", "").replace("\t", "    "))
            lines = wrap_text(fm, text, text_r.width()) if text else ["(empty)"]
            fit = max(1, int(text_r.height() // fm.lineSpacing()))
            if len(lines) > fit:
                lines = lines[:fit]
                while len(lines) > 1 and not lines[-1].strip():   # (the … on a line with words, not a blank one)
                    lines.pop()
                last = lines[-1].rstrip()
                lines[-1] = fm.elidedText(last + " …", Qt.TextElideMode.ElideRight, text_r.width()) \
                    if fm.horizontalAdvance(last + " …") > text_r.width() else last + " …"
            p.save()
            p.setClipRect(r.adjusted(1, 1, -1, -1))
            p.setFont(f.mini)
            p.setPen(T.ink if visible else T.pencil)
            for j, ln in enumerate(lines):
                p.drawText(QPointF(text_r.x(), text_r.y() + fm.ascent() + j * fm.lineSpacing()), ln)
            p.restore()
            p.setFont(f.num)
            p.setPen(T.pencil)
            p.drawText(QPointF(r.x() + 2, r.bottom() + 20), "on your desktop" if visible else "tucked away  ·  click to show")
        p.setFont(f.hand_small)
        y = pg.baseline(self.link_k) - self.scroll
        for text, x, key in (("show all", pg.x0, ("all", 1)), ("hide all", pg.x0 + 90, ("all", 0)),
                             ("delete all", pg.x0 + 180, ("all", -1))):
            p.setPen(shade(T.red, .75) if self.hover == key else T.red)
            p.drawText(QPointF(x, y), text)


def list_stamp(iso):
    """When a shopping list was archived, in full: "Tue 15 Dec, 04:50" ("... 2025, ..." from other years)."""
    try:
        d = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return ""
    year = f" {d.year}" if d.year != dt.date.today().year else ""
    return f"{d:%a} {d.day} {d:%b}{year}, {time_text(d)}"


class ShopArchiveContent(Content):
    """The To-Do pages turned to the shopping you've archived: each time's a list of its own, on a little note
    dated and timed, newest first. Two columns on each page; right-click one to put it back or delete it."""
    scrollbar = True
    GAP = 24

    def setup(self):
        pg = self.page
        L = pg.L
        self.fm = QFontMetricsF(self.f.hand)
        self.b = L * .5
        cw = (pg.x1 - pg.x0 - self.GAP) / 2
        self.tx_off = 18 + self.b + 12
        tw = cw - self.tx_off - 16
        self.oldest = bool(self.app.settings.get("shop_lists_oldest_first"))
        lists = sorted(self.app.store.shop_lists, key=lambda x: x.get("archived") or "", reverse=not self.oldest)
        self.n = len(lists)
        y0 = pg.ty + 26
        cols = [y0] * 4                                  # left page: columns 0 and 1; right page: 2 and 3
        mine = (0, 1) if pg.side == "left" else (2, 3)
        self.cards = []
        for lst in lists:
            rows, k = [], 0
            for it in lst.get("items", []):
                lines = wrap_text(self.fm, it.get("text", ""), tw)
                rows.append((it, k, lines))
                k += len(lines)
            h = 56 + max(1, k) * L + 14
            c = min(range(4), key=lambda i: (cols[i], i))
            if c in mine:
                x = pg.x0 + (c - mine[0]) * (cw + self.GAP)
                self.cards.append((lst, QRectF(x, cols[c], cw, h), rows))
            cols[c] += h + 34
        bottom = max(cols[i] for i in mine)
        self.max_scroll = max(0.0, bottom - (pg.h - 30))
        self.scroll = min(self.scroll, self.max_scroll)

    def door_rect(self):
        sfm = QFontMetricsF(self.f.hand_small)
        y = self.page.ty - 18 - self.scroll
        return QRectF(self.page.x0, y - sfm.ascent() - 3, sfm.horizontalAdvance("‹ back to To-Do") + 4, sfm.height() + 6)

    def find_rect(self):
        w = QFontMetricsF(self.f.hand_small).horizontalAdvance("find") + 22
        return QRectF(self.page.x1 - w, 18 - self.scroll, w, 24)

    def order_text(self):
        return "oldest at the top" if self.oldest else "newest at the top"

    def order_rect(self):
        w = QFontMetricsF(self.f.hand_small).horizontalAdvance(self.order_text()) + 20
        return QRectF(self.page.x1 - w, 18 - self.scroll, w, 24)

    def items(self):
        out = [(r.translated(0, -self.scroll), ("list", lst["id"]), None) for lst, r, _ in self.cards]
        if self.page.side == "left":
            out.append((self.door_rect(), ("back", None), lambda: self.book.show_shop_archive(False)))
            out.append((self.find_rect(), ("find", None), self.app.open_find))
        elif self.n > 1:
            out.append((self.order_rect(), ("order", None), self.book.flip_shop_order))
        return out

    def move(self, e):
        super().move(e)
        if self.hover and self.hover[0] == "list":
            self.page.setCursor(Qt.CursorShape.ArrowCursor)

    def context(self, e):
        key, _ = self.hit(e.position())
        if not key or key[0] != "list":
            return
        lst = next(x for x, _, _ in self.cards if x["id"] == key[1])
        m = paper_menu(self.app, self.page)
        m.addAction("Put back on the shopping list", lambda: self.book.restore_shop_list(lst))
        m.addSeparator()
        m.addAction("Delete", lambda: self.book.delete_shop_list(lst))
        m.exec(e.globalPosition().toPoint())

    def paint(self, p):
        pg, T, f = self.page, self.T, self.f
        if pg.side == "left":
            pg.paint_header(p, "Shopping Lists", "your past lists", self.scroll)
            paint_find_link(p, self, self.find_rect())
            r = self.door_rect()
            p.setFont(f.hand_small)
            p.setPen(shade(T.red, .75) if self.hover == ("back", None) else qc(T.red, 210))
            p.drawText(QPointF(r.left() + 2, pg.ty - 18 - self.scroll), "‹ back to To-Do")
        else:
            pg.paint_header(p, "", f"{self.n} list{'' if self.n == 1 else 's'}" if self.n else None, self.scroll)
            if self.n > 1:
                paint_order_link(p, self, self.order_rect(), self.order_text())
        pg.draw_rules(p, self.scroll)
        if not self.n and pg.side == "left":
            p.setFont(f.hand)
            p.setPen(T.faint)
            p.drawText(QPointF(pg.x0, pg.baseline(0)), "no lists archived yet")
        for lst, r, rows in self.cards:
            self.paint_card(p, lst, r.translated(0, -self.scroll), rows)

    def paint_card(self, p, lst, r, rows):
        T, f, L = self.T, self.f, self.page.L
        if r.bottom() < 0 or r.top() > self.page.h:
            return
        seed = lst["id"]
        tilt = (sum(map(ord, seed)) % 7 - 3) * .45         # each one sits a little askew, its own way
        if self.hover == ("list", seed):
            r = r.translated(0, -2)
        if self.book.shop_flash == seed:                   # just picked in Find
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qc(T.select, 210))
            p.drawRoundedRect(r.adjusted(-9, -9, 9, 9), 10, 10)
        card = ShopCard(r, "shopping" + seed)
        c = note_tint(T, NOTE_COLORS["Cream"])
        p.save()
        p.translate(r.center())
        p.rotate(tilt)
        p.translate(-r.center())
        if T.torn:
            card.paint_rustic(p, T, c)
        elif T.cafe:
            card.paint_cafe(p, T, c)
        else:
            card.paint_classic(p, T, c)
        y = r.top() + 38                                   # when it was archived
        p.setFont(f.hand)
        p.setPen(T.ink)
        stamp = list_stamp(lst.get("archived"))
        day, _, time = stamp.rpartition(", ")
        p.drawText(QPointF(r.left() + 18, y), day)
        w = self.fm.horizontalAdvance(day)
        p.setPen(QPen(qc(T.ink, 170), 1.3))
        p.drawLine(QPointF(r.left() + 18, y + 4), QPointF(r.left() + 18 + w + 6, y + 3))
        p.setFont(f.hand_small)
        p.setPen(T.pencil)
        p.drawText(QPointF(r.left() + 18 + w + 14, y), time)
        top = r.top() + 56
        if self.app.settings["rules"]:
            p.setPen(QPen(qc(T.rule, 150), 1))
            for k in range(max(1, sum(len(lines) for _, _, lines in rows))):
                ry = top + k * L + self.app.base + 4.5
                p.drawLine(QPointF(r.left() + 12, ry), QPointF(r.right() - 12, ry))
        asc = self.fm.ascent()
        tx = r.left() + self.tx_off
        for it, k, lines in rows:
            got = bool(it.get("got"))
            by0 = top + k * L + self.app.base
            paint_checkbox(p, T, QRectF(r.left() + 18, by0 - self.b + 1, self.b, self.b), got, f"{seed}{k}")
            p.setFont(f.hand)
            for j, line in enumerate(lines):
                by = by0 + j * L
                p.setPen(T.pencil if got else T.ink)
                p.drawText(QPointF(tx, by), line)
                if got:
                    pen = QPen(qc(T.ink, 210), 1.6)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    p.setPen(pen)
                    lw = self.fm.horizontalAdvance(line)
                    p.drawLine(QPointF(tx - 3, by - asc * .3 + 1), QPointF(tx + lw + 4, by - asc * .34 - 1))
        p.restore()


def secret_mime(text):
    """Clipboard contents for a password: kept out of clipboard history (Win+V), off other devices, and
    skipped by Linux clipboard managers."""
    md = QMimeData()
    md.setText(text)
    for fmt, val in (("ExcludeClipboardContentFromMonitorProcessing", b"\0"),
                     ("CanIncludeInClipboardHistory", b"\0\0\0\0"),
                     ("CanUploadToCloudClipboard", b"\0\0\0\0")):
        md.setData(f'application/x-qt-windows-mime;value="{fmt}"', QByteArray(val))
    md.setData("x-kde-passwordManagerHint", QByteArray(b"secret"))
    return md


class SecretView(QTextEdit):
    """The password maker's password: plain to read, and you can drag across it to pick out a part. Copying
    a part (Ctrl+C) is like any password copy: kept out of clipboard history, and cleared after 30 seconds."""

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.setReadOnly(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)          # (the box keeps the keys: arrows, Enter, Esc)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setFrameStyle(QFrame.Shape.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAcceptDrops(False)
        self.viewport().setAutoFillBackground(False)
        self.viewport().setCursor(Qt.CursorShape.IBeamCursor)
        self.document().setDocumentMargin(0)
        self.base = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        self.base.setPointSizeF(11)
        self.retheme()

    def retheme(self):
        T = self.app.T
        pal = self.palette()
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            pal.setColor(group, QPalette.ColorRole.Text, QColor(T.ink))
            pal.setColor(group, QPalette.ColorRole.Highlight, mix(QColor(T.red), QColor(T.paper_light), .62))
            pal.setColor(group, QPalette.ColorRole.HighlightedText, QColor(T.ink))
        self.setPalette(pal)
        self.setStyleSheet("QTextEdit { background: transparent; }")

    def show_password(self, text, phrase):
        """Put it up, its letters smaller if need be so all of it shows; a passphrase breaks between words."""
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere if phrase
                             else QTextOption.WrapMode.WrapAnywhere)
        font = QFont(self.base)
        self.document().setDefaultFont(font)
        self.setPlainText(text)
        doc = self.document()
        doc.setTextWidth(self.viewport().width())
        while font.pointSizeF() > 6.5 and doc.size().height() > self.viewport().height():
            font.setPointSizeF(font.pointSizeF() - .5)
            doc.setDefaultFont(font)
            doc.setTextWidth(self.viewport().width())

    def selected(self):
        return self.textCursor().selectedText()

    def createMimeDataFromSelection(self):
        return secret_mime(self.selected())


# the kinds of character the password maker can use: (key, what it's called, the characters)
PW_SETS = (("upper", "A–Z", string.ascii_uppercase),
           ("lower", "a–z", string.ascii_lowercase),
           ("digits", "0–9", string.digits),
           ("symbols", "symbols  # % & ?", string.punctuation),
           ("extended", "extended ASCII  é ß ¿", "".join(chr(c) for c in range(161, 256) if c != 173)))
PW_MAX = 128
# a passphrase: words from the EFF's long list (7,776 words, so each adds about 12.9 bits), and what goes between
PP_MIN, PP_MAX = 1, 40
PP_SEPS = (("-", "-"), (" ", "space"), (".", "."), ("_", "_"), ("", "none"))
PP_CASES = (("lower", "lower"), ("title", "Title"), ("upper", "UPPER"), ("mixed", "mIxEd"))
PW_DEFAULT = {"kind": "password", "length": 20, "upper": True, "lower": True, "digits": True, "symbols": True,
              "extended": False, "words": 2, "sep": " ", "case": "title"}
_WORDS = []


def passphrase_words():
    """The EFF's long word list (CC BY 3.0 US, www.eff.org/dice), read once when first needed."""
    if not _WORDS:
        with open(os.path.join(RES_DIR, "words", "eff_large_wordlist.txt"), encoding="utf-8") as f:
            _WORDS.extend(w for w in (line.strip() for line in f) if w)
    return _WORDS


def password_options(raw=None):
    """The password maker's choices, made safe: a length of 1 to 128, and at least one kind of character."""
    raw = raw if isinstance(raw, dict) else {}
    out = dict(PW_DEFAULT)
    for key, lo, hi in (("length", 1, PW_MAX), ("words", PP_MIN, PP_MAX)):
        try:
            out[key] = max(lo, min(hi, int(raw.get(key, out[key]))))
        except (TypeError, ValueError, OverflowError):
            pass
    for key in [k for k, _, _ in PW_SETS]:
        if key in raw:
            out[key] = bool(raw[key])
    if raw.get("kind") in ("password", "passphrase"):
        out["kind"] = raw["kind"]
    if raw.get("sep") in [sep for sep, _ in PP_SEPS]:
        out["sep"] = raw["sep"]
    if raw.get("case") in [c for c, _ in PP_CASES]:
        out["case"] = raw["case"]
    if not any(out[k] for k, _, _ in PW_SETS):
        out["lower"] = True
    return out


def make_secret(opts):
    """A new password or passphrase, as the password maker's choices say."""
    o = password_options(opts)
    if o["kind"] == "passphrase":
        return make_passphrase(o["words"], o["sep"], o["case"])
    return make_password(o["length"], o["upper"], o["lower"], o["digits"], o["symbols"], o["extended"])


def secret_bits(opts):
    """About how strong a password or passphrase made with these choices is, in bits."""
    o = password_options(opts)
    if o["kind"] == "passphrase":
        words = passphrase_words()
        bits = o["words"] * math.log2(len(words))
        if o["case"] == "mixed":                      # each letter upper or lower: a bit a letter
            bits += o["words"] * sum(len(w) - w.count("-") for w in words) / len(words)
        return bits
    pool = sum(len(chars) for key, _, chars in PW_SETS if o[key])
    return o["length"] * math.log2(pool)


def make_passphrase(words=6, sep="-", case="lower"):
    """Words picked at random from the EFF's list, e.g. "tidy-cradle-gnarly-ozone-mosaic-thread", in lower
    case, Title Case, UPPER CASE or mIxEd case (each letter upper or lower at random)."""
    rnd = secrets.SystemRandom()
    pick = [rnd.choice(passphrase_words()) for _ in range(max(PP_MIN, min(PP_MAX, int(words))))]
    if case == "title":
        pick = [w.capitalize() for w in pick]
    elif case == "upper":
        pick = [w.upper() for w in pick]
    elif case == "mixed":
        pick = ["".join(c.upper() if rnd.random() < .5 else c for c in w) for w in pick]
    return sep.join(pick)


def make_password(length=20, upper=True, lower=True, digits=True, symbols=True, extended=False):
    """A strong random password of the kinds of character chosen, with one of each when it's long enough."""
    chosen = {"upper": upper, "lower": lower, "digits": digits, "symbols": symbols, "extended": extended}
    sets = [chars for key, _, chars in PW_SETS if chosen[key]] or [string.ascii_lowercase]
    length = max(1, min(PW_MAX, int(length)))
    rnd = secrets.SystemRandom()
    pw = [rnd.choice(chars) for chars in sets] if length >= len(sets) else []
    pool = "".join(sets)
    pw += [rnd.choice(pool) for _ in range(length - len(pw))]
    rnd.shuffle(pw)
    return "".join(pw)


def paint_padlock(p, T, cx, cy, s=1.0):
    p.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(shade(T.tabs[3], .7), 7 * s)
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setPen(pen)
    path = QPainterPath(QPointF(cx - 17 * s, cy + 2 * s))
    path.lineTo(cx - 17 * s, cy - 16 * s)
    path.arcTo(QRectF(cx - 17 * s, cy - 34 * s, 34 * s, 36 * s), 180, -180)
    path.lineTo(cx + 17 * s, cy + 2 * s)
    p.drawPath(path)
    body = QRectF(cx - 28 * s, cy - 2 * s, 56 * s, 46 * s)
    g = QLinearGradient(body.topLeft(), body.bottomLeft())
    g.setColorAt(0, T.tabs[3])
    g.setColorAt(1, shade(T.tabs[3], .78))
    p.setPen(QPen(shade(T.tabs[3], .6), 1.4))
    p.setBrush(g)
    p.drawRoundedRect(body, 7 * s, 7 * s)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(shade(T.tabs[3], .45))
    p.drawEllipse(QPointF(cx, cy + 16 * s), 5.5 * s, 5.5 * s)
    p.drawRoundedRect(QRectF(cx - 2.5 * s, cy + 17 * s, 5 * s, 13 * s), 2 * s, 2 * s)


class PasswordListContent(Content):
    """The left page of Passwords: search, add, and every saved login."""
    scrollbar = True
    LIST_K = 2

    def setup(self):
        app, pg = self.app, self.page
        self.search = None
        if app.vault is not None:
            self.search = PaperLineEdit(pg, app, self.book.vault_search, "search…")
            self.search.textChanged.connect(self.searched)
            self.search.show()
            self.widgets.append(self.search)
        self.rebuild()

    def searched(self, text):
        self.book.vault_search = text
        self.rebuild()
        self.page.update()

    def rebuild(self):
        """self.rows: ("group", key, name, count) headings, each followed by its logins ("login", entry).
        No headings at all until some login has a group; logins without one come last, under "no group"."""
        pg, app = self.page, self.app
        self.entries, self.rows = [], []
        if app.vault is not None:
            q = self.book.vault_search.strip().lower()
            self.entries = sorted((e for e in app.vault["entries"]
                                   if not q or any(q in (e.get(k) or "").lower() for k in ("site", "user", "url", "group"))),
                                  key=lambda e: (group_key(e) or "\uffff", (e.get("site") or "").strip().lower() or "\uffff", e["id"]))
            if not any(group_key(e) for e in app.vault["entries"]):
                self.rows = [("login", e) for e in self.entries]
            else:
                closed = self.book.vault_closed
                names = group_names(app.vault["entries"])
                for key, members in itertools.groupby(self.entries, group_key):
                    members = list(members)
                    name = names[key] if key else "no group"
                    self.rows.append(("group", key, name, len(members)))
                    if q or key not in closed:          # a search opens every group
                        self.rows += [("login", e) for e in members]
        self.max_scroll = max(0.0, pg.rule_y(self.LIST_K + len(self.rows) + 1) - (pg.h - 30)) if app.vault else 0.0
        self.scroll = min(self.scroll, self.max_scroll)
        self.place()

    def place(self):
        if self.search:
            pg = self.page
            self.search.place(pg.x0 + 24, pg.baseline(0) - self.scroll, pg.x1 - pg.x0 - 24)

    def focus(self):
        if self.search:
            self.search.setFocus()

    def lock_text(self):
        if self.app.store.vault:
            return 10, "unlock", self.app.vault_unlock
        return 8, "set up Passwords", self.app.vault_setup

    GEN = "make a strong password"

    def gen_rect(self):
        """"make a strong password": at the end of the add-a-login line; while locked, under "unlock"."""
        pg, fm = self.page, QFontMetricsF(self.f.hand_small)
        w = fm.horizontalAdvance(self.GEN)
        if self.app.vault is None:
            k = self.lock_text()[0] + 2
            x = (pg.x0 + pg.x1 - w) / 2 if self.app.store.vault else pg.x0
            return QRectF(x, pg.row_top(k), w, pg.L)
        return QRectF(pg.x1 - w, pg.row_top(1) - self.scroll, w, pg.L)

    def paint_gen(self, p):
        r, f, T = self.gen_rect(), self.f, self.T
        p.setFont(f.hand_small)
        p.setPen(shade(T.red, .75) if self.hover == ("gen", None) else T.red)
        p.drawText(QPointF(r.left(), r.top() + self.page.base), self.GEN)

    def lock_rect(self):
        """**lock** (with a little padlock), at the top right: locks the whole journal now."""
        pg = self.page
        fm = QFontMetricsF(self.f.hand)
        w = fm.horizontalAdvance("lock") + 20
        hfm = QFontMetricsF(self.f.head(self.T))
        y = 20 + hfm.ascent() - self.scroll                 # on the title's line
        return QRectF(pg.x1 - w, y - fm.ascent() - 2, w, fm.height() + 4)

    def paint_lock(self, p):
        T, r = self.T, self.lock_rect()
        col = shade(T.red, .75) if self.hover == ("locknow", None) else T.red
        cx, by = r.left() + 6, r.top() + r.height() * .62      # a small padlock, drawn in the red ink
        p.setPen(QPen(col, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        shackle = QPainterPath(QPointF(cx - 3.6, by - 3))
        shackle.lineTo(cx - 3.6, by - 6)
        shackle.arcTo(QRectF(cx - 3.6, by - 9.8, 7.2, 7.6), 180, -180)
        shackle.lineTo(cx + 3.6, by - 3)
        p.drawPath(shackle)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(cx - 5.5, by - 3.5, 11, 8.5), 1.6, 1.6)
        p.setFont(self.f.hand)
        p.setPen(col)
        p.drawText(QPointF(r.left() + 20, r.top() + 2 + QFontMetricsF(self.f.hand).ascent()), "lock")

    def items(self):
        app, pg = self.app, self.page
        fm = QFontMetricsF(self.f.hand)
        gen = (self.gen_rect(), ("gen", None), app.copy_strong_password)
        if app.vault is None:
            k, text, action = self.lock_text()
            w = fm.horizontalAdvance(text)
            x = (pg.x0 + pg.x1 - w) / 2 if app.store.vault else pg.x0
            return [(QRectF(x, pg.baseline(k) - fm.ascent(), w, fm.height()), ("lock", None), action), gen]
        out = [(QRectF(pg.x0, pg.row_top(1) - self.scroll, fm.horizontalAdvance("+ add a login"), pg.L),
                ("add", None), app.add_login), gen, (self.lock_rect(), ("locknow", None), app.lock_now)]
        for i, row in enumerate(self.rows):
            r = QRectF(pg.x0 - 6, pg.row_top(self.LIST_K + i) - self.scroll + 2, pg.x1 - pg.x0 + 12, pg.L)
            if row[0] == "group":
                out.append((r, ("group", row[1]), lambda key=row[1]: self.fold(key)))
            else:
                out.append((r, ("login", row[1]["id"]), lambda e=row[1]: app.select_login(e)))
        return out

    # -- dragging a login onto a group (its heading, or any login in it)
    def press(self, e):
        key, _ = self.hit(e.position())
        self.drag = {"id": key[1], "from": e.position(), "on": False} if key and key[0] == "login" else None
        super().press(e)

    def drop_target(self, pos):
        """The group a login dropped here goes into: its key ("" for no group), or None for nowhere."""
        if not any(row[0] == "group" for row in self.rows):
            return None
        key, _ = self.hit(pos)
        if not key:
            return None
        if key[0] == "group":
            return key[1]
        if key[0] == "login":
            e = next((e for e in self.app.vault["entries"] if e["id"] == key[1]), None)
            return group_key(e) if e else None
        return None

    def move(self, e):
        d = getattr(self, "drag", None)
        if d and e.buttons() & Qt.MouseButton.LeftButton:
            pos = e.position()
            if not d["on"] and (pos - d["from"]).manhattanLength() > 8:
                d["on"] = True
            if d["on"]:
                pg = self.page
                if pos.y() < pg.ty + 10:                      # near an edge: scroll along
                    self.set_scroll(self.scroll - 10)
                elif pos.y() > pg.h - 40:
                    self.set_scroll(self.scroll + 10)
                d["pos"], d["target"] = pos, self.drop_target(pos)
                self.page.setCursor(Qt.CursorShape.ClosedHandCursor if d["target"] is not None
                                    else Qt.CursorShape.ForbiddenCursor)
                self.page.update()
                return
        super().move(e)

    def release(self, e):
        d, self.drag = getattr(self, "drag", None), None
        if d and d["on"]:
            target = self.drop_target(e.position())
            login = next((x for x in self.app.vault["entries"] if x["id"] == d["id"]), None) if self.app.vault else None
            if login is not None and target is not None and target != group_key(login):
                self.app.set_login_group(login, group_names(self.app.vault["entries"]).get(target, ""))
            self.page.setCursor(Qt.CursorShape.ArrowCursor)
            self.page.update()
            return
        super().release(e)

    def leave(self):
        super().leave()

    # -- right-click: new group, move to a group, rename a group
    def context(self, e):
        key, _ = self.hit(e.position())
        app = self.app
        if not key or app.vault is None:
            return
        names = group_names(app.vault["entries"])
        m = paper_menu(app, self.page)
        if key[0] == "login":
            login = next(x for x in app.vault["entries"] if x["id"] == key[1])
            app.select_login(login)
            mine = group_key(login)
            m.addAction("New group…", lambda: self.new_group(login))
            if names:
                sub_menu = paper_menu(app, m)
                sub_menu.setTitle("Move to group")
                for k, name in sorted(names.items(), key=lambda kv: kv[1].lower()):
                    a = sub_menu.addAction(name, lambda name=name: app.set_login_group(login, name))
                    a.setCheckable(True)
                    a.setChecked(k == mine)
                    a.setEnabled(k != mine)
                m.addMenu(sub_menu)
            if mine:
                m.addAction(f"Take out of {names[mine]}", lambda: app.set_login_group(login, ""))
            m.addSeparator()
            m.addAction("Delete login…", lambda: app.delete_login(login))
        elif key[0] == "group" and key[1]:
            m.addAction(f"Rename {names[key[1]]}…", lambda: self.rename_group(key[1]))
            m.addAction(f"Ungroup its logins", lambda: app.rename_group(key[1], ""))
        else:
            return
        m.exec(e.globalPosition().toPoint())

    def new_group(self, login):
        name = NameBox.ask(self.app, self.book, "New group",
                           f"Put {(login.get('site') or '').strip() or 'this login'} in a new group called:",
                           "e.g. Work, Shopping", "Make group")
        if name:
            self.app.set_login_group(login, name)

    def rename_group(self, key):
        old = group_names(self.app.vault["entries"]).get(key, "")
        name = NameBox.ask(self.app, self.book, "Rename group", f"A new name for {old}:", "group name", "Rename",
                           start=old)
        if name:
            self.app.rename_group(key, name)

    def fold(self, key):
        """Close a group's logins away under its heading, or open them again."""
        if self.book.vault_search.strip():
            return                                   # searching shows every match
        closed = self.book.vault_closed
        closed.symmetric_difference_update({key})
        self.rebuild()
        self.page.update()

    def paint(self, p):
        pg, T, f, app = self.page, self.T, self.f, self.app
        pg.paint_header(p, "Passwords", "kept under lock and key", self.scroll)
        pg.draw_rules(p, self.scroll)
        fm = QFontMetricsF(f.hand)
        if app.vault is None:
            k, text, _ = self.lock_text()
            if app.store.vault:
                cx = (pg.x0 + pg.x1) / 2
                paint_padlock(p, T, cx, pg.baseline(4), 1.15)
                p.setFont(f.hand)
                p.setPen(T.ink)
                p.drawText(QRectF(pg.x0, pg.row_top(7), pg.x1 - pg.x0, pg.L), CENTER, "Locked")
                p.setFont(f.hand_small)
                p.setPen(T.pencil)
                p.drawText(QRectF(pg.x0, pg.row_top(8), pg.x1 - pg.x0, pg.L), CENTER,
                           f"it opens with {app.secret()}")
            else:
                p.setFont(f.hand)
                p.setPen(T.ink)
                for j, ln in enumerate(wrap_text(fm, "Keep your logins here: websites, usernames and passwords, "
                                                     "with notes.", pg.x1 - pg.x0)):
                    p.drawText(QPointF(pg.x0, pg.baseline(j)), ln)
                p.setFont(f.hand_small)
                p.setPen(T.pencil)
                sfm = QFontMetricsF(f.hand_small)
                for j, ln in enumerate(wrap_text(sfm, f"They're locked with {app.secret() if app.journal_pw() else 'a password or PIN'}"
                                                      ", on top of the journal's own encryption, and open and lock along with "
                                                      "your journal.",
                                                 pg.x1 - pg.x0)):
                    p.drawText(QPointF(pg.x0, pg.baseline(3 + j)), ln)
            p.setFont(f.hand)
            p.setPen(shade(T.red, .75) if self.hover == ("lock", None) else T.red)
            r = self.items()[0][0]
            p.drawText(QPointF(r.left(), pg.baseline(k)), text)
            self.paint_gen(p)
            return
        self.paint_lock(p)
        # search: a little magnifying glass
        y0 = pg.baseline(0) - self.scroll
        p.setPen(QPen(T.pencil, 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(pg.x0 + 7, y0 - 8), 6, 6)
        p.drawLine(QPointF(pg.x0 + 11.5, y0 - 3.5), QPointF(pg.x0 + 16, y0 + 1))
        p.setFont(f.hand)
        p.setPen(shade(T.red, .75) if self.hover == ("add", None) else T.red)
        p.drawText(QPointF(pg.x0, pg.baseline(1) - self.scroll), "+ add a login")
        self.paint_gen(p)
        sfm = QFontMetricsF(f.hand_small)
        sel = self.book.vault_sel
        if not self.entries:
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(QPointF(pg.x0, pg.baseline(self.LIST_K) - self.scroll),
                       "no matches" if self.book.vault_search.strip() else "nothing saved yet")
        grouped = any(row[0] == "group" for row in self.rows)
        head_in = 18 if grouped else 0                       # a group's name, after its arrow
        indent = 34 if grouped else 0                        # ...and its logins, a little further in
        d = getattr(self, "drag", None)
        dragging = bool(d and d.get("on"))
        if dragging and d.get("target") is not None:         # the group it'll go into
            ks = [self.LIST_K + i for i, row in enumerate(self.rows)
                  if (row[0] == "group" and row[1] == d["target"]) or (row[0] == "login" and group_key(row[1]) == d["target"])]
            if ks:
                box = QRectF(pg.x0 - 8, pg.row_top(min(ks)) - self.scroll + 3, pg.x1 - pg.x0 + 16,
                             pg.row_top(max(ks) + 1) - pg.row_top(min(ks)) - 1)
                p.setBrush(qc(T.select, 90))
                p.setPen(QPen(T.red, 1.4, Qt.PenStyle.DashLine))
                p.drawRoundedRect(box, 5, 5)
        searching = bool(self.book.vault_search.strip())
        for i, row in enumerate(self.rows):
            k = self.LIST_K + i
            y = pg.baseline(k) - self.scroll
            if row[0] == "group":
                _, key, name, count = row
                hot = self.hover == ("group", key)
                is_open = searching or key not in self.book.vault_closed
                cx, cy = pg.x0 + 5, y - 7                # a little arrow: down when open, right when folded
                tri = QPainterPath()
                if is_open:
                    tri.moveTo(cx - 5, cy - 3); tri.lineTo(cx + 5, cy - 3); tri.lineTo(cx, cy + 3.5)
                else:
                    tri.moveTo(cx - 3, cy - 5); tri.lineTo(cx - 3, cy + 5); tri.lineTo(cx + 3.5, cy)
                tri.closeSubpath()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(shade(T.red, .75) if hot else T.red if key else T.pencil)
                p.drawPath(tri)
                p.setFont(f.hand)
                p.setPen(T.ink if key else T.pencil)
                label = fm.elidedText(name, Qt.TextElideMode.ElideRight, pg.x1 - pg.x0 - 70)
                p.drawText(QPointF(pg.x0 + head_in, y), label)
                p.setFont(f.hand_small)
                p.setPen(T.pencil)
                p.drawText(QPointF(pg.x0 + head_in + fm.horizontalAdvance(label) + 10, y), str(count))
                continue
            e = row[1]
            if e["id"] == sel or self.hover == ("login", e["id"]):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(T.select, 150 if e["id"] == sel else 70))
                p.drawRoundedRect(QRectF(pg.x0 - 6 + indent, pg.row_top(k) - self.scroll + 4,
                                         pg.x1 - pg.x0 + 12 - indent, pg.L - 2), 4, 4)
            user = sfm.elidedText(e.get("user") or "", Qt.TextElideMode.ElideRight, (pg.x1 - pg.x0) * .42)
            uw = sfm.horizontalAdvance(user)
            p.setFont(f.hand)
            p.setPen(T.ink if (e.get("site") or "").strip() else T.faint)
            p.drawText(QPointF(pg.x0 + indent, y), fm.elidedText((e.get("site") or "").strip() or "untitled",
                                                                 Qt.TextElideMode.ElideRight, pg.x1 - pg.x0 - uw - 16 - indent))
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(QPointF(pg.x1 - uw, y), user)
        if dragging and "pos" in d:                          # the login, held under the pointer
            e = next((x for x in app.vault["entries"] if x["id"] == d["id"]), None)
            if e:
                label = (e.get("site") or "").strip() or "untitled"
                w = fm.horizontalAdvance(label) + 24
                r = QRectF(d["pos"].x() + 14, d["pos"].y() + 8, w, pg.L)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 40))
                p.drawRoundedRect(r.translated(2, 3), 5, 5)
                p.setBrush(T.paper_light)
                p.setPen(QPen(qc(T.ink, 110), 1))
                p.drawRoundedRect(r, 5, 5)
                p.setFont(f.hand)
                p.setPen(T.ink)
                p.drawText(r, CENTER, label)


class PasswordDetailContent(Content):
    """The right page of Passwords: the chosen login, ready to edit. What you change is kept aside (in
    book.vault_draft, so it lasts while the page is redrawn) until **save changes**; **undo changes** drops it."""
    FIELDS = (("site", "title", "e.g. gmail"), ("user", "username", "name or email"),
              ("password", "password", ""), ("url", "website", "https://…"), ("group", "group", "e.g. Work, Shopping"))
    ROWS = {"site": 0, "user": 1, "password": 2, "url": 4, "group": 5}
    LABEL_W = 92
    NOTES_K = 7

    KEYS = ("site", "user", "password", "url", "group", "notes")
    SAVE_K = 14

    def setup(self):
        app, pg = self.app, self.page
        self.login = app.editing_login()
        self.edits = {}
        self.saver = None
        if not self.login:
            return
        fm = QFontMetricsF(self.f.hand)
        draft = self.draft()
        val = lambda key: draft.get(key, self.login.get(key, "")) if draft else self.login.get(key, "")
        for key, _, hint in self.FIELDS:
            font = None
            if key == "password":                    # every character plain: l, 1 and I look different
                font = QFont("Consolas") if "Consolas" in QFontDatabase.families() else \
                    QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
                font.setPointSizeF(15 * .82)
            ed = PaperLineEdit(pg, app, val(key), hint, font=font)
            ed.returnPressed.connect(self.save)                  # Enter saves, as well as **save changes**
            if key == "password" and not self.book.vault_show:
                ed.setEchoMode(QLineEdit.EchoMode.Password)
            if key == "group":
                self.offer_groups(ed)
            ed.textChanged.connect(lambda text, key=key: self.changed(key, text))
            x = pg.x0 + self.LABEL_W
            w = pg.x1 - x - (fm.horizontalAdvance("copy") + 14 if key == "user" else 0)
            ed.place(x, pg.baseline(self.ROWS[key]), w)
            ed.show()
            self.widgets.append(ed)
            self.edits[key] = ed
        notes = LinedTextEdit(pg, val("notes"), lambda text: self.changed("notes", text), "notes…")
        notes.setGeometry(0, int(pg.row_top(self.NOTES_K)), pg.w, int(pg.row_top(self.NOTES_K + 6) - pg.row_top(self.NOTES_K)))
        notes.show()
        self.widgets.append(notes)
        self.edits["notes"] = notes
        self.saver = QShortcut(QKeySequence.StandardKey.Save, pg)       # Ctrl+S
        self.saver.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.saver.activated.connect(self.save)

    def teardown(self):
        super().teardown()
        if self.saver is not None:
            self.saver.setEnabled(False)
            self.saver.deleteLater()
            self.saver = None

    # -- changes, kept aside until they're saved
    def draft(self):
        d = self.book.vault_draft
        return d["values"] if d and self.login and d["id"] == self.login["id"] else None

    def is_new(self):
        return bool(self.login) and self.app.vault is not None and self.login not in self.app.vault["entries"]

    def value(self, key):
        d = self.draft()
        return d[key] if d and key in d else self.login.get(key, "")

    @staticmethod
    def same(key, a, b):
        if key in ("group", "site", "user", "url"):
            return (a or "").strip() == (b or "").strip()
        return (a or "") == (b or "")

    def dirty(self):
        if not self.login:
            return False
        if self.is_new():
            return True                                      # a new login isn't kept until it's saved
        d = self.draft() or {}
        return any(not self.same(k, v, self.login.get(k, "")) for k, v in d.items())

    def changed(self, key, text):
        if not self.login:
            return
        d = self.book.vault_draft
        if not d or d["id"] != self.login["id"]:
            d = self.book.vault_draft = {"id": self.login["id"], "values": {}}
        d["values"][key] = text
        if not self.dirty():
            self.book.vault_draft = None                     # changed back to how it was
        self.page.update()

    def save(self):
        """Keep what's changed (a new login joins the list)."""
        if not self.login or self.app.vault is None:
            return
        new = self.is_new()
        if not self.dirty():
            return
        d = self.draft() or {}
        old = {k: self.login.get(k) for k in LOGIN_FIELDS}
        for key in self.KEYS:
            if key not in d:
                continue
            text = d[key]
            if key in ("site", "user", "url"):
                text = text.strip()
            if key == "group":
                text = text.strip()
                if not text:
                    self.login.pop("group", None)
                    continue
            self.login[key] = text
        self.login["changed"] = dt.date.today().isoformat()
        stamp_login(self.login, {} if new else old)
        self.login["edited"] = login_stamp()
        if new:
            self.app.vault["entries"].append(self.login)
            self.book.vault_new = None
        self.book.vault_draft = None
        self.app.vault_save()
        left = self.book.left.content
        if isinstance(left, PasswordListContent):
            left.rebuild()
            self.book.left.update()
        self.page.update()
        r = self.save_rect()
        QToolTip.showText(self.page.mapToGlobal(r.bottomLeft().toPoint() if r else QPoint(0, 0)), "Saved", self.page)

    def undo(self):
        """Put it back as it was saved (a new login, not added after all)."""
        self.book.vault_draft = None
        if self.is_new():
            self.book.vault_new = None
            self.book.vault_sel = None
        self.book.render_spread()

    def save_rect(self):
        """The **save changes** button, at the foot of the page (while there's something to save)."""
        if not self.dirty():
            return None
        pg = self.page
        fm = QFontMetricsF(self.f.hand)
        w = fm.horizontalAdvance("save changes") + 30
        y = pg.baseline(self.SAVE_K)
        return QRectF(pg.x1 - w, y - fm.ascent() - 6, w, fm.height() + 10)

    def offer_groups(self, ed):
        """Typing in "group" offers the groups you already have, in a list drawn like the page."""
        names = group_names(e for e in self.app.vault["entries"] if e is not self.login)
        if not names:
            return
        comp = QCompleter(sorted(names.values(), key=str.lower), ed)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        T, pop = self.T, comp.popup()
        pop.setFont(self.f.hand)
        pop.setStyleSheet(
            f"QListView {{ background: {T.paper_light.name()}; color: {T.ink.name()}; border: 1px solid {qc(T.ink, 90).name(QColor.NameFormat.HexArgb)};"
            f" border-radius: 4px; padding: 3px; outline: none; }}"
            f" QListView::item {{ padding: 2px 6px; }}"
            f" QListView::item:selected {{ background: {T.select.name()}; color: {T.ink.name()}; }}")
        ed.setCompleter(comp)

    def focus(self):
        if "site" in self.edits:
            self.edits["site"].setFocus()

    def blank_lines(self):
        """What the page says when no login's chosen, wrapped to the page."""
        text = ("Choose a login on the left, or add one." if self.app.vault is not None else
                "Each login keeps a title, a username, a password and notes. Copying a password puts it "
                "on the clipboard for 30 seconds, then it's cleared, and it's kept out of "
                + ("Windows' clipboard history." if IS_WIN else "clipboard history."))
        return wrap_text(QFontMetricsF(self.f.hand_small), text, self.page.x1 - self.page.x0)

    def links(self):
        """[(row, x, text, key, action)]"""
        if not self.login:
            return [(len(self.blank_lines()) + 1, self.page.x0, "fill logins in your browser", "autofill",
                     self.app.autofill_setup)]
        pg, app = self.page, self.app
        fm = QFontMetricsF(self.f.hand)
        out, x = [], pg.x0 + self.LABEL_W
        for text, key, action in ((("hide" if self.book.vault_show else "show"), "show", app.toggle_show_password),
                                  ("copy", "copy_pw", lambda: app.copy_secret(self.value("password"), "Password")),
                                  ("make a strong one", "gen", app.generate_for_login)):
            out.append((3, x, text, key, action))
            x += fm.horizontalAdvance(text) + 26
        out.append((1, pg.x1 - fm.horizontalAdvance("copy"), "copy", "copy_user",
                    lambda: app.copy_secret(self.value("user"), "Username")))
        sr = self.save_rect()
        if self.is_new():
            out.append((self.SAVE_K, pg.x0, "don't add it", "undo", self.undo))
        else:
            out.append((self.SAVE_K, pg.x0, "delete this login", "delete", lambda: app.delete_login(self.login)))
            if sr:
                text = "undo changes"
                out.append((self.SAVE_K, sr.left() - fm.horizontalAdvance(text) - 22, text, "undo", self.undo))
        return out

    def items(self):
        pg = self.page
        fm = QFontMetricsF(self.f.hand)
        out = [(QRectF(x, pg.baseline(k) - fm.ascent(), fm.horizontalAdvance(text), fm.height()), ("link", key), action)
               for k, x, text, key, action in self.links()]
        sr = self.save_rect()
        if sr:
            out.append((sr, ("save", None), self.save))
        return out

    def paint(self, p):
        pg, T, f = self.page, self.T, self.f
        if not self.login:
            pg.paint_header(p, "Your logins", "one place for all of them")
            pg.draw_rules(p)
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            sfm = QFontMetricsF(f.hand_small)
            for j, ln in enumerate(self.blank_lines()):
                p.drawText(QPointF(pg.x0, pg.baseline(j)), ln)
            p.setFont(f.hand)
            for k, x, text, key, _ in self.links():
                p.setPen(shade(T.red, .75) if self.hover == ("link", key) else T.red)
                p.drawText(QPointF(x, pg.baseline(k)), text)
            return
        site = (self.value("site") or "").strip()
        changed = self.login.get("changed")
        try:
            d = dt.date.fromisoformat(changed)
            sub = f"changed {d:%B} {d.day}, {d.year}"
        except (TypeError, ValueError):
            sub = "a new login"
        if self.is_new():
            sub = "a new login, not saved yet"
        elif self.dirty():
            sub = "changes not saved yet"
        pg.paint_header(p, site or "New login", sub)
        pg.draw_rules(p)
        p.setFont(f.hand_small)
        p.setPen(T.pencil)
        for key, label, _ in self.FIELDS:
            p.drawText(QPointF(pg.x0, pg.baseline(self.ROWS[key])), label)
        p.drawText(QPointF(pg.x0, pg.baseline(self.NOTES_K - 1)), "notes")
        p.setFont(f.hand)
        for k, x, text, key, _ in self.links():
            hot = self.hover == ("link", key)
            p.setPen(shade(T.red, .75) if hot else T.red)
            p.drawText(QPointF(x, pg.baseline(k)), text)
        sr = self.save_rect()
        if sr:                                          # a button, in the theme's red ink, like the boxes' Yes
            hot = self.hover == ("save", None)
            rad = 8 if T.cafe else 4
            p.setPen(QPen(shade(T.red, .7), 1))
            p.setBrush(shade(T.red, .88) if hot else T.red)
            p.drawRoundedRect(sr, rad, rad)
            p.setPen(QColor(T.paper_light))
            p.drawText(sr, CENTER, "save changes")


def paint_switch(p, T, r, v):
    """An on/off switch; v runs from 0 (off) to 1 (on) as it slides."""
    p.setPen(QPen(qc(T.ink, 170), 1.3))
    p.setBrush(mix(mix(T.paper, T.aged, .25), T.tabs[1], v))
    p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
    kx = r.x() + r.height() / 2 + v * (r.width() - r.height())
    p.setBrush(mix(T.paper_light, QColor("#ffffff"), .4))
    p.drawEllipse(QPointF(kx, r.center().y()), r.height() / 2 - 3.5, r.height() / 2 - 3.5)


class ScrollingRows(Content):
    """A page laid out in rows (Settings, This Journal) that scrolls, wheel and scroll bar, when there are more
    rows than fit: with bigger handwriting (Linux's fonts) or a smaller screen. Subclasses lay themselves out as
    if unscrolled, in rows_items() and paint_rows(); this moves it all up by the scroll."""
    scrollbar = True

    def row_count(self):
        return 0

    def fit(self):
        """How far it scrolls: just enough to bring the last row's writing up into view (none if it all fits)."""
        pg, n = self.page, self.row_count()
        bottom = pg.baseline(n - 1) + 8 if n else 0          # (the foot of the last row's letters)
        self.max_scroll = max(0.0, bottom - (pg.h - 18))
        self.scroll = min(self.scroll, self.max_scroll)

    def at(self, pos):
        """A point on the page, as it'd be with the page unscrolled."""
        return QPointF(pos.x(), pos.y() + self.scroll)

    def slide_knob(self, key, end, row, rows):
        """Slide a switch over to on (1) or off (0): just its own row (or rows) is drawn again as it goes."""
        def moved(v):
            self.knob[key] = float(v)
            pg = self.page
            pg.update(QRectF(0, pg.row_top(row) - self.scroll - 4, pg.w, pg.L * rows + 12).toAlignedRect())
        anim = self.anims.get(key)
        if anim is None:
            anim = self.anims[key] = Glide(self.page, 180)
            anim.finished.connect(self.page.update)
        else:
            anim.valueChanged.disconnect()
        anim.valueChanged.connect(moved)
        anim.to(end, self.knob[key])

    def items(self):
        return [(r.translated(0, -self.scroll), key, action) for r, key, action in self.rows_items()]

    def paint(self, p):
        self.fit()
        p.save()
        p.translate(0, -self.scroll)
        self.paint_rows(p)
        p.restore()
        self.paint_scrollbar(p)


class SettingsContent(ScrollingRows):
    TOGGLES = [("rules", "Ruled lines", "the faint lines you write on"),
               ("margin", "Margin line", "the line down the side of each page"),
               ("title_page", "Title page", "the “My Journal” page at the front"),
               ("newest_first", "Flip the book", "newest first, and pages turn the other way"),
               ("time_stamps", "Time stamps", "the time, as you start writing on today's page"),
               ("typing_sounds", "Typing sounds", "a soft clack of keys as you write"),
               ("page_sound", "Page turn sound", "a papery swish when a page turns")]
    if Autostart.available:
        TOGGLES.append(("autostart", "Start with Windows" if IS_WIN else "Start when you log in",
                        "wait quietly in the tray when you sign in"))

    def setup(self):
        self.knob = {k: 1.0 if self.app.settings[k] else 0.0 for k, _, _ in self.TOGGLES}
        self.anims = {}
        self.theme_k = 1
        self.toggle_k = self.theme_k + len(THEMES) + 1
        self.dragging = None                     # the volume being dragged: "typing_volume" or "page_volume"
        self.last_preview = 0.0
        self.fit()

    def row_count(self):
        return self.toggle_k + len(self.TOGGLES) * 2

    def track(self, vol):
        """A sound's volume slider, on its own row between the name and the switch."""
        switch = next(k for k, v in VOLUMES.items() if v == vol)
        i = next(i for i, (k, _, _) in enumerate(self.TOGGLES) if k == switch)
        pg = self.page
        return QRectF(pg.x1 - 196, pg.baseline(self.toggle_k + i * 2) - 9, 128, 4)

    def set_volume(self, vol, x):
        r = self.track(vol)
        v = round(max(0.0, min(1.0, (x - r.left()) / r.width())), 2)
        if v != volume_of(self.app.settings, vol):
            self.app.settings[vol] = v
            self.app.schedule_save()
            self.page.update()
            now = time.monotonic()
            gap = .09 if vol == "typing_volume" else .45      # let you hear it as you slide
            if now - self.last_preview > gap:
                self.last_preview = now
                self.app.sounds.play("key" if vol == "typing_volume" else "page", preview=True)

    def press(self, e):
        for vol in VOLUMES.values():
            if self.track(vol).adjusted(-10, -12, 10, 12).contains(self.at(e.position())):
                self.dragging = vol
                self.set_volume(vol, e.position().x())
                return
        super().press(e)

    def move(self, e):
        if self.dragging:
            if e.buttons() & Qt.MouseButton.LeftButton:
                self.set_volume(self.dragging, e.position().x())
                return
            self.dragging = None
        super().move(e)

    def release(self, e):
        self.dragging = None

    def toggle_rect(self, k):
        pg = self.page
        return QRectF(pg.x1 - 48, pg.baseline(k) - 19, 46, 24)

    def rows_items(self):
        pg, out = self.page, []
        for i, key in enumerate(THEMES):
            k = self.theme_k + i
            out.append((QRectF(pg.x0, pg.row_top(k) + 2, pg.x1 - pg.x0, pg.L), ("theme", key),
                        lambda key=key: self.app.set_theme(key)))
        for i, (key, _, _) in enumerate(self.TOGGLES):
            k = self.toggle_k + i * 2
            out.append((QRectF(pg.x0, pg.row_top(k) + 2, pg.x1 - pg.x0, pg.L * 2), ("toggle", key),
                        lambda key=key: self.flip_toggle(key)))
        for vol in VOLUMES.values():
            out.append((self.track(vol).adjusted(-10, -12, 10, 12), ("volume", vol), None))
        return out

    def flip_toggle(self, key):
        on = self.app.toggle_setting(key)
        i = next(i for i, (k, _, _) in enumerate(self.TOGGLES) if k == key)
        self.slide_knob(key, 1.0 if on else 0.0, self.toggle_k + i * 2, 2)

    def paint_rows(self, p):
        pg, T, f, app = self.page, self.T, self.f, self.app
        p.save()
        p.translate(0, self.scroll)                  # (the header and the ruled lines take the scroll themselves)
        pg.paint_header(p, "Settings", "make it yours", self.scroll)
        pg.draw_rules(p, self.scroll)
        p.restore()
        fm = QFontMetricsF(f.hand)
        p.setFont(f.hand)
        p.setPen(T.ink)
        p.drawText(QPointF(pg.x0, pg.baseline(0)), "Theme")
        for i, (key, d) in enumerate(THEMES.items()):
            k = self.theme_k + i
            y = pg.baseline(k)
            chosen = app.settings["theme"] == key
            hot = self.hover == ("theme", key)
            cx, cy = pg.x0 + 9, y - 7
            p.setPen(QPen(T.ink, 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 7, 7)
            if chosen:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(T.red)
                p.drawEllipse(QPointF(cx, cy), 3.8, 3.8)
            p.setFont(f.hand)
            p.setPen(T.ink if chosen or hot else T.pencil)
            p.drawText(QPointF(pg.x0 + 26, y), d["name"])
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(QPointF(pg.x0 + 34 + fm.horizontalAdvance(d["name"]), y), "— " + d["blurb"])
            sx = pg.x1 - 46                                         # tiny swatches of the theme
            for j, c in enumerate((d["leather"], d["paper"], d["tabs"][0])):
                p.setPen(QPen(qc(T.ink, 90), .8))
                p.setBrush(QColor(c))
                p.drawRoundedRect(QRectF(sx + j * 16, y - 15, 13, 13), 3, 3)
        for i, (key, label, desc) in enumerate(self.TOGGLES):
            k = self.toggle_k + i * 2
            p.setFont(f.hand)
            p.setPen(T.ink)
            p.drawText(QPointF(pg.x0, pg.baseline(k)), label)
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(QPointF(pg.x0, pg.baseline(k + 1)), desc)
            paint_switch(p, T, self.toggle_rect(k), self.knob[key])
            if key in VOLUMES:
                self.paint_volume(p, VOLUMES[key], self.knob[key])

    def paint_volume(self, p, key, on):
        """A sound's own volume slider; faded while that sound is switched off (it can still be set)."""
        T, f = self.T, self.f
        vol = volume_of(self.app.settings, key)
        r = self.track(key)
        p.save()
        p.setOpacity(.45 + .55 * on)
        p.setFont(f.hand_small)
        p.setPen(T.pencil)
        pct = f"{round(vol * 100)}%"
        p.drawText(QPointF(r.left() - 12 - QFontMetricsF(f.hand_small).horizontalAdvance(pct), r.center().y() + 5), pct)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(mix(T.paper, T.aged, .35))
        p.drawRoundedRect(r, 2, 2)
        p.setBrush(T.tabs[1])
        p.drawRoundedRect(QRectF(r.left(), r.top(), r.width() * vol, r.height()), 2, 2)
        hot = self.dragging == key or self.hover == ("volume", key)
        p.setPen(QPen(qc(T.ink, 170), 1.3))
        p.setBrush(mix(T.paper_light, QColor("#ffffff"), .4))
        p.drawEllipse(QPointF(r.left() + r.width() * vol, r.center().y()), 9 if hot else 8, 9 if hot else 8)
        p.restore()


class AboutContent(ScrollingRows):
    SWITCHES = ("ask_password", "lock_minimize", "lock_close")

    def setup(self):
        self.knob = {k: 1.0 if self.app.settings.get(k) else 0.0 for k in self.SWITCHES}
        self.anims = {}
        self.fit()

    def row_count(self):
        return len(self.rows())

    def flip(self, key):
        self.app.toggle_setting(key)
        for k in self.SWITCHES:                      # one can change the other
            end = 1.0 if self.app.settings.get(k) else 0.0
            if self.knob[k] == end:
                continue
            row = next((i for i, r in enumerate(self.rows()) if r[0] == "switch" and r[4] == k), 0)
            self.slide_knob(k, end, row, 1)

    def rows(self):
        """What's on the page, line by line: ("text", text, font, color) or ("links", [(key, text, action)])."""
        app, f, T = self.app, self.f, self.T
        store, place = app.store, app.store.place
        start = self.book.start
        words = sum(len(v.split()) for v in store.journal.values())
        todo = sum(1 for t in store.todos if not t["done"] and todo_section(t) != "shop")
        done = sum(1 for t in store.todos if t["done"])
        n = len(store.journal)
        out = [("text", f"begun {start:%B} {start.day}, {start.year}", f.hand, T.ink),
               ("text", f"{n} page{'s' if n != 1 else ''} written  ·  {words:,} word{'s' if words != 1 else ''}", f.hand, T.ink),
               ("text", f"{todo} to do  ·  {done} done", f.hand, T.ink),
               ("text", f"{len(store.notes)} sticky note{'s' if len(store.notes) != 1 else ''}", f.hand, T.ink),
               ("text", "", f.hand, T.ink),
               ("text", "Where it's kept", f.hand, T.ink)]
        fm = QFontMetricsF(f.ui)
        path = place.path if place else os.path.abspath(DATA_PATH)
        for ln in wrap_text(fm, path.replace("\\", "\\ ").replace("/", "/ "), self.page.x1 - self.page.x0):
            out.append(("text", ln.replace("\\ ", "\\").replace("/ ", "/"), f.ui, T.pencil))
        if not place:
            status = f"on this PC only, locked with {app.secret('your password')}" if store.pw_key else \
                f"on this PC only, locked to {OS_ACCOUNT}"
        elif store.unreadable:
            status = f"it opens with a new {'PIN' if store.theirs_pin else 'password'} now: type it below"
        elif store.offline:
            status = "not connected: changes wait on this PC till it's back"
        else:
            status = f"locked with {app.secret('your password')}, so other PCs can open it"
        out.append(("text", status, f.hand_small, T.red if place and (store.offline or store.unreadable) else T.pencil))
        if place and store.unreadable:
            out.append(("links", [(("place", "reopen"), f"type the new {'PIN' if store.theirs_pin else 'password'}",
                                   app.reopen_folder_journal),
                                  (("place", "here"), "keep it on this PC only", app.keep_here)]))
        elif place:
            out.append(("links", [(("place", "folder"), "change folder", app.choose_folder),
                                  (("place", "here"), "keep it on this PC only", app.keep_here)]))
        else:
            out.append(("links", [(("place", "folder"), "keep it in a folder", app.choose_folder)]))
        out += [("text", "", f.hand, T.ink),
                ("text", "Lock it when…", f.hand, T.ink),
                ("switch", "My Journal starts", f.hand, T.ink, "ask_password"),
                ("switch", "the book's minimized", f.hand, T.ink, "lock_minimize"),
                ("switch", "it's closed to the tray", f.hand, T.ink, "lock_close"),
                ("idle", "it's left alone for", f.hand, T.ink),
                ("with", "and open it with", f.hand, T.ink)]
        if app.journal_pw():
            out.append(("links", [(("pw", "change"), "change your PIN" if app.pin else "change your journal's password",
                                   app.change_password)]))
        out += [
                ("text", "", f.hand, T.ink),
                ("text", "Backups", f.hand, T.ink),
                ("links", [(("backup", "export"), "export a backup", app.export_backup),
                           (("backup", "import"), "import a backup", app.import_backup)]),
                ("text", "a password-locked copy of everything, to keep safe", f.hand_small, T.pencil)]
        if QTcpServer is not None:
            out += [("text", "", f.hand, T.ink),
                    ("text", "Your phone", f.hand, T.ink)]
            phones = app.phone_list()
            for ph in phones:
                out.append(("text", ph.get("name") or "a phone", f.hand, T.ink))
                out.append(("text", app.phone_seen(ph), f.hand_small, T.pencil))
            if not phones:
                out.append(("text", "its own copy of your logins, kept in step over your Wi-Fi", f.hand_small, T.pencil))
            out.append(("links", [(("phone", "get"), "get the phone app", app.get_phone_app)]))
            links = [(("phone", "pair"), "pair a phone", app.pair_phone)]
            if phones:
                links.append((("phone", "forget"), "forget a phone", app.forget_phone))
            out.append(("links", links))
        return out

    def rows_items(self):
        pg, fm = self.page, QFontMetricsF(self.f.hand)
        out = []
        for k, row in enumerate(self.rows()):
            if row[0] == "switch":
                out.append((QRectF(pg.x0, pg.row_top(k) + 2, pg.x1 - pg.x0, pg.L), ("switch", row[4]),
                            lambda key=row[4]: self.flip(key)))
            if row[0] == "idle":
                for r, m in self.idle_choices(k):
                    out.append((r, ("idle", m), lambda m=m: self.app.set_lock_idle(m)))
            if row[0] == "with":
                for r, pin, _ in self.with_choices(k):
                    out.append((r, ("with", pin), lambda pin=pin: self.app.open_with(pin)))
            if row[0] != "links":
                continue
            x, y = pg.x0, pg.baseline(k) - fm.ascent()
            for key, text, action in row[1]:
                w = fm.horizontalAdvance(text)
                out.append((QRectF(x, y, w, fm.height()), key, action))
                x += w + 36
        return out

    def idle_choices(self, k):
        """Where "never  5  10  15  25 min" sit on row k, right-aligned: [(rect, minutes)]."""
        pg, fm = self.page, QFontMetricsF(self.f.hand)
        labels = [("never" if m == 0 else str(m) + (" min" if m == LOCK_IDLE_CHOICES[-1] else ""), m)
                  for m in LOCK_IDLE_CHOICES]
        gap = 16
        x = pg.x1 - 2 - sum(fm.horizontalAdvance(t) for t, _ in labels) - gap * (len(labels) - 1)
        out = []
        for t, m in labels:
            w = fm.horizontalAdvance(t)
            out.append((QRectF(x - 4, pg.baseline(k) - fm.ascent() - 2, w + 8, fm.height() + 4), m))
            x += w + gap
        return out

    def with_choices(self, k):
        """Where "a password" and "a 4-digit PIN" sit on row k, right-aligned: [(rect, is it the PIN, words)]."""
        pg, fm = self.page, QFontMetricsF(self.f.hand)
        out, x = [], pg.x1 - 2
        for pin, t in ((True, "a 4-digit PIN"), (False, "a password")):
            w = fm.horizontalAdvance(t)
            out.insert(0, (QRectF(x - w - 4, pg.baseline(k) - fm.ascent() - 2, w + 8, fm.height() + 4), pin, t))
            x -= w + 22
        return out

    def paint_with(self, p, k):
        """What it opens with: yours, ringed in red ink like "today"; neither, till you've chosen one."""
        pg, T, f = self.page, self.T, self.f
        fm = QFontMetricsF(f.hand)
        p.setFont(f.hand)
        for r, pin, t in self.with_choices(k):
            mine = bool(self.app.journal_pw()) and pin == self.app.pin
            p.setPen(T.ink if mine else shade(T.red, .75) if self.hover == ("with", pin) else T.red)
            p.drawText(QPointF(r.left() + 4, pg.baseline(k)), t)
            if mine:
                self.ring(p, r.left() + 4, pg.baseline(k), fm.horizontalAdvance(t), 1.5, 14, 2)

    def ring(self, p, x, base, w, tilt=4, out=7, up=0):
        """Round these words, in red ink (longer ones need more room at the ends)."""
        high = QFontMetricsF(self.f.hand).ascent() * .78 + up
        r = QRectF(x - out, base - high - 3, w + 2 * out, high + 9 + up)
        p.save()
        p.setPen(QPen(self.T.red, 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.translate(r.center()); p.rotate(-tilt); p.translate(-r.center())
        p.drawEllipse(r)
        p.restore()

    def paint_idle(self, p, k):
        pg, T, f = self.page, self.T, self.f
        fm = QFontMetricsF(f.hand)
        chosen = self.app.settings.get("lock_idle") or 0
        p.setFont(f.hand)
        for r, m in self.idle_choices(k):
            t = "never" if m == 0 else str(m) + (" min" if m == LOCK_IDLE_CHOICES[-1] else "")
            p.setPen(shade(T.red, .75) if self.hover == ("idle", m) else T.red if m != chosen else T.ink)
            p.drawText(QPointF(r.left() + 4, pg.baseline(k)), t)
            if m == chosen:                          # the choice, ringed in red ink like "today"
                self.ring(p, r.left() + 4, pg.baseline(k), fm.horizontalAdvance(t.replace(" min", "")))

    def paint_rows(self, p):
        pg, T, f = self.page, self.T, self.f
        p.save()
        p.translate(0, self.scroll)                  # (the header and the ruled lines take the scroll themselves)
        pg.paint_header(p, "This Journal", "a few numbers", self.scroll)
        pg.draw_rules(p, self.scroll)
        p.restore()
        for k, row in enumerate(self.rows()):
            if row[0] == "switch":
                paint_switch(p, T, QRectF(pg.x1 - 48, pg.baseline(k) - 19, 46, 24), self.knob[row[4]])
            if row[0] == "idle":
                self.paint_idle(p, k)
            if row[0] == "with":
                self.paint_with(p, k)
            if row[0] in ("text", "switch", "idle", "with"):
                _, text, font, color = row[:4]
                p.setFont(font)
                p.setPen(color)
                p.drawText(QPointF(pg.x0, pg.baseline(k)), text)
                continue
            p.setFont(f.hand)
            x = pg.x0
            fm = QFontMetricsF(f.hand)
            for key, text, _ in row[1]:
                p.setPen(shade(T.red, .75) if self.hover == key else T.red)
                p.drawText(QPointF(x, pg.baseline(k)), text)
                x += fm.horizontalAdvance(text) + 36


# ---------------------------------------------------------------- one page of the book
class PageView(QWidget):
    def __init__(self, book, side, rect):
        super().__init__(book)
        self.book, self.app, self.side = book, book.app, side
        self.setGeometry(rect)
        self.w, self.h = rect.width(), rect.height()
        self.setMouseTracking(True)
        self.L = self.app.line_h
        self.base = self.app.base
        self.rule_gap = 4
        outer, spine = 40, 48
        self.x0, self.x1 = (outer, self.w - spine) if side == "left" else (spine, self.w - outer)
        self.ty = 104
        self.content = None
        self._paper = None
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)    # it's paper: nothing under it needs drawing

    def row_top(self, k):
        return self.ty + k * self.L

    def baseline(self, k):
        return self.ty + k * self.L + self.base

    def rule_y(self, k):
        return self.baseline(k) + self.rule_gap

    def rule_span(self):
        return (24, self.w - 10) if self.side == "right" else (10, self.w - 24)

    def invalidate(self):
        self._paper = None
        self.update()

    def set_content(self, content):
        if self.content:
            self.content.teardown()
        self.content = content
        content.setup()
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def paper(self):
        dpr = self.devicePixelRatioF()
        if self._paper is not None and self._paper.devicePixelRatio() == dpr:
            return self._paper
        T, w, h = self.app.T, self.w, self.h
        pm = QPixmap(math.ceil(w * dpr), math.ceil(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(T.paper)
        p = QPainter(pm)
        p.setRenderHints(AA)
        rect = QRectF(0, 0, w, h)
        rg = QRadialGradient(QPointF(w * .5, h * .42), max(w, h) * .8)
        rg.setColorAt(0, T.paper_light)
        rg.setColorAt(.65, T.paper)
        rg.setColorAt(1, mix(T.paper, T.aged, .14))
        p.fillRect(rect, rg)
        for y0, y1 in ((0, 16), (h, h - 16)):                       # top & bottom edges
            g = QLinearGradient(0, y0, 0, y1)
            g.setColorAt(0, qc(T.edge1, 230))
            g.setColorAt(1, qc(T.edge1, 0))
            p.fillRect(QRectF(0, min(y0, y1), w, 16), g)
        d = 1 if self.side == "right" else -1
        ox = w if self.side == "right" else 0                       # outer edge meets the torn edge
        g = QLinearGradient(ox - d * 22, 0, ox, 0)
        g.setColorAt(0, qc(T.edge1, 0))
        g.setColorAt(1, qc(T.edge1, 255))
        p.fillRect(QRectF(min(ox, ox - d * 22), 0, 22, h), g)
        sx = 0 if self.side == "right" else w                       # curving into the spine
        g = QLinearGradient(sx, 0, sx + d * 84, 0)
        g.setColorAt(0, qc(T.paper_shade, 245))
        g.setColorAt(.06, qc(T.paper_shade, 190))
        g.setColorAt(.3, qc(T.paper_shade, 80))
        g.setColorAt(1, qc(T.paper_shade, 0))
        p.fillRect(QRectF(min(sx, sx + d * 84), 0, 84, h), g)
        p.end()
        self._paper = pm
        return pm

    def paint_header(self, p, title, sub=None, dy=0.0):
        f, T = self.app.fonts, self.app.T
        font = f.head(T)
        fm = QFontMetricsF(font)
        p.setFont(font)
        p.setPen(T.ink)
        p.drawText(QPointF(self.x0, 20 + fm.ascent() - dy), title)
        if sub:
            p.setFont(f.serif_it)
            p.setPen(T.pencil)
            p.drawText(QPointF(self.x1 - QFontMetricsF(f.serif_it).horizontalAdvance(sub), self.ty - 18 - dy), sub)
        return fm.horizontalAdvance(title)

    def draw_rules(self, p, dy=0.0, start_k=0):
        if not self.app.settings["rules"]:
            return
        k = start_k
        while True:
            y = self.rule_y(k) - dy
            if y > self.h - 34:
                break
            if y > 0:
                self.paint_rule(p, y)
            k += 1

    def paint_rule(self, p, y):
        """One ruled writing line."""
        rx0, rx1 = self.rule_span()
        p.setPen(QPen(self.app.T.rule, 1))
        p.drawLine(QPointF(rx0, y + .5), QPointF(rx1, y + .5))

    def paintEvent(self, e):
        self.book.page_painted()
        p = QPainter(self)
        self.paint_sheet(p, self.content)
        p.end()

    def paint_sheet(self, p, content):
        """The page and what's drawn on it (its text boxes draw themselves)."""
        p.setRenderHints(AA)
        p.drawPixmap(0, 0, self.paper())
        T = self.app.T
        if self.app.settings["margin"] and content and content.lined:
            pen = QPen(qc(T.margin, 200), 1.2)
            if T.cafe:
                pen.setDashPattern([3, 3])
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            x = self.x0 - 14.5
            p.drawLine(QPointF(x, 0), QPointF(x, self.h))
        if content:
            content.paint(p)
            content.paint_scrollbar(p)
        if T.cafe:
            self.paint_washi(p)

    def paint_washi(self, p):
        """A strip of patterned washi tape holding the top of the page down."""
        T = self.app.T
        right = self.side == "right"
        col = T.tabs[0] if right else T.tabs[1]
        paint_washi_strip(p, self.w * (.62 if right else .38), 3, 96, 22, -4 if right else 3.5, col, right,
                          11 if right else 5)

    def mousePressEvent(self, e):
        if not self.content:
            return
        if e.button() == Qt.MouseButton.RightButton:
            self.content.context(e)
        elif e.button() == Qt.MouseButton.LeftButton:
            self.content.press(e)

    def mouseDoubleClickEvent(self, e):
        c = self.content
        if c and e.button() == Qt.MouseButton.LeftButton and hasattr(c, "double"):
            c.double(e)
        else:
            super().mouseDoubleClickEvent(e)

    def mouseMoveEvent(self, e):
        if self.content:
            self.content.move(e)

    def mouseReleaseEvent(self, e):
        if self.content:
            self.content.release(e)

    def leaveEvent(self, e):
        if self.content:
            self.content.leave()

    def wheelEvent(self, e):
        if self.content and self.content.max_scroll > 0:
            self.content.wheel(e)                   # a long list scrolls
        else:
            self.book.wheel_turn(e)                 # the journal's pages turn


class StandIn(QWidget):
    """Never seen: pages that aren't out yet are drawn by way of this, so they're drawn just as real ones are. (On Linux,
    letters are smoothed differently in a picture from how they are on a window's own pages.)"""
    draw = None

    def paintEvent(self, e):
        p = QPainter(self)
        self.draw(p)
        p.end()


# ---------------------------------------------------------------- the page-turn animation
class Spread:
    """What a pair of facing pages looks like, in the book: a still picture, lying on its side (see FlipOverlay)."""

    def __init__(self, picture, made_of=None):
        self.picture = picture
        self.brush = QBrush(picture)
        self.made_of = made_of                       # what it shows: when that's changed, it's out of date


class Sheet:
    """One sheet of paper on its way over the spine."""

    def __init__(self, right, left, to_left, ms, spreads):
        self.right, self.left = right, left          # what's on it (a Spread's page) lying on the right, and on the left
        self.spreads = spreads                       # which spread that leaves the book open at: (right, left)
        self.a = self.before = 0.0 if to_left else 1.0      # how far over it is: 0 lying on the right … 1 on the left
        self.lean = 1.0 if to_left else -1.0         # which way it bends: its outer edge leads the way
        self.go(to_left, ms, .35)

    def go(self, to_left, ms, eager=0.0):
        """Off to the left, or the right, from wherever it is. Eager: how briskly it sets off."""
        self.to_left, self.since, self.frm, self.eager = to_left, 0.0, self.a, eager
        self.ms = max(1.0, ms * abs((1.0 if to_left else 0.0) - self.a) ** .6)

    def step(self, dt):
        self.since += dt * 1000
        self.before = self.a
        u = min(1.0, self.since / self.ms)
        far = (1 - self.eager) * (.5 - .5 * math.cos(math.pi * u)) + self.eager * math.sin(math.pi / 2 * u)
        self.a = self.frm + ((1.0 if self.to_left else 0.0) - self.frm) * far
        self.lean += ((1.0 if self.to_left else -1.0) - self.lean) * min(1.0, dt * 14)

    @property
    def down(self):
        return self.since >= self.ms


class FlipOverlay(QWidget):
    """The pages turning over the spine: one, or a flutter of them when you flick the wheel. Each is a bent sheet
    seen in perspective, lit as it turns.

    It has to be quick, to keep up with any screen. While pages turn, the book under them is one still picture, and
    from one frame to the next only what's changed is drawn. And it's all drawn lying on its side, then stood up:
    that makes each upright strip of a page a row of pixels, and rows are what a processor is fast at."""
    BEND = .75                   # how much a page bends (radians at its outer edge)
    PIECES = 22                  # the bend, as this many flat pieces
    INK = QColor("#2a1a0a")      # its shaded side

    def __init__(self, book):
        super().__init__(book)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.book = book
        self.sheets = []         # the pages in the air, from the left to the right
        self.below = [None, None]                    # the Spreads lying open under them, on the left and on the right
        self.live = None         # the Spread that's really there already (and can be typed on), if there is one
        self.stale = False       # ...and it's been typed on since
        self.after = None
        self.scale = 0
        self.frame = self.under = self.cover = None
        self.blanks, self.old = {}, []               # (paper ready to be written on, and pictures to use again)
        self.rough, self.rough_till = False, 0.0     # (a slow PC, or one that's busy: drawn less finely mid-turn)
        self.was, self.touched = QRect(), QRect()
        n = self.PIECES
        self.curl = [((i + .5) / n) ** 1.6 for i in range(n)], [((i + 1) / n) ** 1.6 for i in range(n)]
        self.hide()

    # -- still pictures of the book
    def fit(self):
        """Measure up, in the screen's own pixels: the part of the window that pages turn over."""
        b, D = self.book, self.book.devicePixelRatioF()
        if D == self.scale:
            return
        L, R = b.left_rect, b.right_rect

        def on_a_pixel(xs):                          # (on a screen at 125%, say, not every edge falls on one)
            return next((x for x in xs if abs(x * D - round(x * D)) < 1e-4), xs[0])
        x0, x1 = on_a_pixel(range(L.left(), L.left() + 9)), on_a_pixel(range(R.right() + 1, R.right() - 8, -1))
        self.box, self.scale = QRect(x0, 0, x1 - x0, b.height()), D
        self.W, self.H = round((x1 - x0) * D), math.ceil(b.height() * D - 1e-6)
        self.mid = (b.spine_x - x0) * D              # the spine, the pages' width, and where they are from top to bottom
        self.w = (R.right() + 1 - b.spine_x) * D
        self.top, self.h = L.top() * D, L.height() * D
        self.cy = self.top + self.h / 2
        room = max(4.0, min(self.top, self.H - self.top - self.h) - 2 * D)
        # how near to you a lifted page comes: never so near that it's out of the window's top
        self.deep = max(2600 * D, .985 * self.w * (self.h / 2 + room) / room)
        self.clear()
        b.forget_pictures()

    def desk(self):
        """The book, upright, with its cover and page edges: somewhere to draw pages. (There's just the one, used over
        and over: a page covers whatever was there before it.)"""
        if self.cover is None or self.cover[0] is not self.book.chrome:
            img = QImage(self.W, self.H, QImage.Format.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(self.scale)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            p.translate(-self.box.topLeft())
            self.book.paint_cover(p, self.box)
            p.end()
            self.cover = self.book.chrome, img
        return self.cover[1]

    def blank_page(self, page, content):
        """The paper a journal page is written on, with its lines and its corner, ready for the words."""
        st = self.book.app.settings
        key = (page.side, content.turn, page.paper().cacheKey(), st["rules"], st["margin"])
        if key not in self.blanks:
            if len(self.blanks) > 8:                 # (from before the theme changed, say)
                self.blanks.clear()
            at = QPointF(page.pos() - self.box.topLeft()) * self.scale
            img = QImage(math.ceil(page.w * self.scale) + 1, math.ceil(page.h * self.scale) + 1,
                         QImage.Format.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(self.scale)
            img.fill(Qt.GlobalColor.transparent)
            part = QPointF(at.x() - math.floor(at.x()), at.y() - math.floor(at.y())) / self.scale
            p = QPainter(img)                        # (where the page starts part way into a pixel, so does this)
            p.translate(part)
            p.setClipRect(QRectF(0, 0, page.w, page.h))
            content.blank(p)
            p.end()
            self.blanks[key] = img, -part
        return self.blanks[key]

    def lay_down(self, img, side, onto):
        """Lay one side (0 the left, 1 the right) of an upright picture of the book down onto one lying on its side."""
        cut = round(self.mid)
        part = QRect(cut, 0, self.W - cut, self.H) if side else QRect(0, 0, cut, self.H)
        img.setDevicePixelRatio(1)
        q = QPainter(onto)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        q.setTransform(QTransform(0, -1, 1, 0, 0, self.W))
        q.drawImage(part.topLeft(), img, part)
        q.end()
        img.setDevicePixelRatio(self.scale)

    def lying(self):
        """A blank picture to lie on its side: one that's finished with, if there is one (it's quicker than a new one)."""
        return self.old.pop() if self.old else QImage(self.H, self.W, QImage.Format.Format_ARGB32_Premultiplied)

    def recycle(self, spread):
        """This one's not wanted any more: its picture can be drawn over."""
        used = [x for s in self.sheets for x in (s.left, s.right)] + self.below + [self.live, self.book.out]
        if len(self.old) < 4 and not any(x is spread for x in used):
            spread.brush = None
            self.old.append(spread.picture)
            spread.picture = None

    def capture(self):
        """The spread that's out now, just as it looks."""
        self.fit()
        self.book.making = None                      # (one being drawn on the desk has to start again)
        img, down = self.desk(), self.lying()
        p = QPainter(img)
        p.translate(-self.box.topLeft())
        for page in (self.book.left, self.book.right):
            page.render(p, page.pos())
        p.end()
        for side in (0, 1):
            self.lay_down(img, side, down)
        return Spread(down, self.book.painted)

    def clear(self):
        """Put everything away till it's needed again: there's nothing left with your writing on it."""
        self.frame = self.under = self.cover = None
        self.blanks, self.old, self.below = {}, [], [None, None]

    # -- sending pages over
    def begin(self, spread):
        """Lay a still picture of the book over the pages, ready for sheets to go over it."""
        if self.frame is None:
            self.frame, self.under = self.lying(), self.lying()
        self.was = QRect()
        self.lay_open(0, spread)
        self.lay_open(1, spread)
        self.draw()
        self.setGeometry(self.box)
        self.raise_()
        self.show()

    def lay_open(self, side, spread):
        """Have this spread's page lie open under the ones in the air: on the left (0) or the right (1)."""
        self.below[side] = spread
        spine = self.W - round(self.mid)
        rows = QRect(0, 0, self.H, spine) if side else QRect(0, spine, self.H, self.W - spine)
        q = QPainter(self.under)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        q.drawImage(rows.topLeft(), spread.picture, rows)
        q.end()
        self.touched = self.touched.united(rows)

    def send(self, frm, to, to_left, ms, spreads=(0, 0)):
        """Send a sheet over, from one Spread to another."""
        s = Sheet(frm if to_left else to, to if to_left else frm, to_left, ms, spreads)
        self.sheets.insert(len(self.sheets) if to_left else 0, s)
        self.lay_open(1 if to_left else 0, to)
        Beat.get().add(self)

    def turn_back(self, to_left, ms):
        """If a sheet's still in the air on its way the other way, send it back to where it came from."""
        for s in self.sheets if to_left else self.sheets[::-1]:
            if s.to_left != to_left:
                s.go(to_left, ms)
                return s
        return None

    def meanwhile(self, soon, by):
        """There's a little time to spare (till soon; or by, if a page is overdue): draw the ones that'll be needed
        next, a bit at a time. True if there isn't enough of it to go round."""
        while self.book.more_to_draw():
            t = time.perf_counter()
            late = t - self.book.sent_at - self.book.turn_gap if self.book.wheel_pending else -1
            if t + self.bit * 1.2 > (by if late > 0 else soon):
                return late > self.book.turn_gap / 2
            self.book.get_ready()
            self.bit += (time.perf_counter() - t - self.bit) * .3
        return False

    bit = .0015                  # how long a bit of a page takes to draw, as a rule (seconds)

    def step(self, dt):
        try:
            return self.turn_on(dt)
        except Exception:                            # whatever went wrong, the book's never left with a page in the air
            sys.excepthook(*sys.exc_info())
            self.sheets.clear()
            self.book.wheel_pending = 0
            self.land()
            return False

    def turn_on(self, dt):
        """Every page in the air a little further over, and the next frame drawn."""
        self.book.next_sheet()
        if self.stale:                               # typed on while it turns: show that
            self.stale, new = False, self.capture()
            for s in self.sheets:
                s.left, s.right = (new if x is self.live else x for x in (s.left, s.right))
            for side in (0, 1):
                if self.below[side] is self.live:
                    self.lay_open(side, new)
            self.live = new
        air = self.sheets
        for s in air:
            s.step(dt)
        for a, b in zip(air, air[1:]):               # they never pass through each other
            if b.a > a.a:
                if b.to_left:
                    b.a = a.a
                else:
                    a.a = b.a
        while air and air[0].to_left and air[0].down:
            self.lay_open(0, air.pop(0).left)
        while air and not air[-1].to_left and air[-1].down:
            self.lay_open(1, air.pop().right)
        self.draw()
        if air or self.book.wheel_pending:
            return True
        self.land()
        return bool(self.sheets)                     # (landing may have set another off)

    def land(self):
        """Every page is down: back to the real ones."""
        self.sheets.clear()
        after, self.after, self.live, self.stale = self.after, None, None, False
        self.book.landed()
        self.hide()
        self.below = [None, None]
        if after:
            after()

    def finish(self):
        """Never mind the rest (the book's being put away): every page is down now."""
        if self.sheets:
            self.book.wheel_pending = 0
            Beat.get().drop(self)
            self.land()

    # -- drawing
    def shape(self, a, lean):
        """The page, a of the way over, seen from above: points along it from the spine to its outer edge, as (how
        far along, how far right of the spine, how much nearer to you, how dark). It's a bent sheet, not a stiff
        board: early on the outer edge leads (you lift it by the corner), later it trails behind and floats down."""
        t, w, n, deep = math.pi * a, self.w, self.PIECES, self.deep
        bend = self.BEND * math.sin(2 * t) + .3 * lean * math.sin(t)
        x = z = 0.0
        ds, cos, sin = w / n, math.cos, math.sin
        out = [(0.0, 0.0, 1.0, 120 * (1 - abs(cos(t))) ** 1.4)]
        for i, (at, end) in enumerate(zip(*self.curl), 1):
            x += cos(t + bend * at) * ds
            z += sin(t + bend * at) * ds
            out.append((i * ds, x, deep / (deep - z), 120 * (1 - abs(cos(t + bend * end))) ** 1.4))
        return out

    def draw(self):
        """The next frame: put the still book back where pages were, then draw them where they are now."""
        D, W, H, mid = self.scale, self.W, self.H, self.mid
        shapes = [(s, self.shape(s.a, s.lean)) for s in self.sheets]
        now = QRect()
        if shapes:
            lo, hi, near = 0.0, 0.0, 1.0
            for s, pts in shapes:
                xs = [q[1] for q in pts]
                edge, soft = xs[-1], (80 * math.sin(math.pi * s.a) + 6) * D      # (with the shadow by its edge)
                lo, hi = min(lo, min(xs), edge - soft if edge < 0 else 0), max(hi, max(xs), edge + soft if edge >= 0 else 0)
                near = max(near, max(q[2] for q in pts))
            up = near * self.h / 2 + 2 * D
            now = QRect(QPoint(int(self.cy - up), int(W - mid - hi) - 2), QPoint(int(self.cy + up) + 1, int(W - mid - lo) + 2))
            now = now.intersected(QRect(0, 0, H, W))
        dirty = now.united(self.was).united(self.touched)
        self.was, self.touched = now, QRect()
        if dirty.isEmpty():
            return
        q = QPainter(self.frame)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        q.drawImage(dirty.topLeft(), self.under, dirty)
        if shapes:
            now_ = time.monotonic()
            if Beat.get().hurried:
                self.rough_till = now_ + 30
            self.rough = now_ < self.rough_till
            hidden, right, left = {}, 0.0, 0.0       # behind a page nearer the top, there's no need to draw one
            for s, pts in shapes:
                hidden[id(s)] = [0.0, right]
                right = max(right, max(q_[1] for q_ in pts))
            for s, pts in reversed(shapes):
                hidden[id(s)][0] = left
                left = max(left, -min(q_[1] for q_ in pts))
            dim = 1 / (1 + .3 * (len(shapes) - 1))
            for s, pts in [x for x in shapes if x[0].a > .5] + [x for x in reversed(shapes) if x[0].a <= .5]:
                self.draw_shadow(q, s, pts, dim)
                self.draw_sheet(q, s, pts, *hidden[id(s)])
        q.end()
        r = QRectF((W - dirty.bottom() - 1) / D, dirty.left() / D, dirty.height() / D, dirty.width() / D)
        self.update(r.toAlignedRect())

    def draw_shadow(self, q, s, pts, dim):
        """The shadow a lifted page casts on the paper beside its outer edge."""
        lift, edge = math.sin(math.pi * s.a), pts[-1][1]
        far = edge + (80 * lift + 6) * self.scale * (1 if edge >= 0 else -1)
        a, b = self.W - self.mid - edge, self.W - self.mid - far
        g = QLinearGradient(0, a, 0, b)
        g.setColorAt(0, qc("#000000", (80 * lift + 8) * dim))
        g.setColorAt(1, qc("#000000", 0))
        lim = sorted((a, max(self.W - self.mid - self.w, min(self.W - self.mid + self.w, b))))
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        q.fillRect(QRectF(self.top, lim[0], self.h, lim[1] - lim[0]), QBrush(g))

    def draw_sheet(self, q, s, pts, hide_left, hide_right):
        W, mid, cy, half = self.W, self.mid, self.cy, self.h / 2
        spine = W - mid
        slow = abs(s.a - s.before) * self.w < 2.5 * self.scale               # (just setting off, or settling)
        q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, slow or not self.rough)
        fine = .8 * self.scale * (1.5 if len(self.sheets) > 2 else 1)        # (how far out a strip's edge can be)
        sides, last = [], 0                          # each side of the paper that's showing: the points along it
        fill = q.fillRect
        q.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        for p0, p1 in zip(pts, pts[1:]):
            s0, x0, f0, dark0 = p0
            s1, x1, f1, dark1 = p1
            dx = x1 - x0
            if -.02 < dx < .02:
                continue
            way = 1 if dx > 0 else -1                # facing you: the side that shows on the right, or on the left
            lo, hi = (x0, x1) if way > 0 else (x1, x0)
            if lo >= -1:                             # (behind a page nearer the top, there's nothing to draw)
                lo = max(lo, hide_right - 1.5)
            elif hi <= 1:
                hi = min(hi, 1.5 - hide_left)
            if hi <= lo:
                last = 0
                continue
            cut = lo if way > 0 else hi              # where it comes into view, on its way out from the spine
            if way != last or not sides:
                k = (cut - x0) / dx
                sides.append([(s0, cut, f0 + (f1 - f0) * k, dark0 + (dark1 - dark0) * k)])
                last = way
            sides[-1].append(p1)
            a, z = round(mid + lo), round(mid + hi)
            if z <= a:
                continue
            brush = (s.right if way > 0 else s.left).brush
            put = brush.setTransform
            ds, df = (s1 - s0) / dx, (f1 - f0) / dx
            off, by = spine - way * (s0 + ds * (spine - x0)), way * ds       # its strip of the picture, as rows
            by = by or 1e-6
            sy, dy = 1 / by, -off / by
            slope = abs(df) * half
            n = max(1, min(64, int(fine / slope))) if slope > .01 else 64
            for x in range(a, z, n):                 # strips just wide enough that you can't see them
                k = min(n, z - x)
                f = f0 + df * (x + k / 2 - mid - x0)
                put(QTransform(f, 0, 0, sy, cy * (1 - f), dy))
                c = round(cy - f * half)
                fill(c, W - x - k, round(cy + f * half) - c, k, brush)
        # light and shade: brightest lying flat, darker as the paper turns edge-on to you
        q.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        line = QPen(qc(self.book.app.T.page_line, 200), self.scale)
        for side in sides:
            y0, y1 = spine - side[0][1], spine - side[-1][1]
            g = QLinearGradient(0, y0, 0, y1)
            for _, x, _, dark in side:
                g.setColorAt(max(0.0, min(1.0, (spine - x - y0) / ((y1 - y0) or 1))), qc(self.INK, dark))
            top = [QPointF(cy - f * half, spine - x) for _, x, f, _ in side]
            foot = [QPointF(cy + f * half, spine - x) for _, x, f, _ in side]
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(QBrush(g))
            q.drawPolygon(QPolygonF(top + foot[::-1]))
            q.setPen(line)                           # a fine line along its edges
            q.setBrush(Qt.BrushStyle.NoBrush)
            q.drawPolyline(QPolygonF(top))
            q.drawPolyline(QPolygonF(foot))
        _, x, f, _ = pts[-1]
        if x >= hide_right or -x >= hide_left:
            q.drawLine(QPointF(cy - f * half, spine - x), QPointF(cy + f * half, spine - x))

    def paintEvent(self, e):
        if self.frame is None:
            return
        D, W, r = self.scale, self.W, e.rect()
        part = QRect(QPoint(math.floor(r.top() * D), W - math.ceil((r.right() + 1) * D)),
                     QPoint(math.ceil((r.bottom() + 1) * D) - 1, W - math.floor(r.left() * D) - 1)).intersected(self.frame.rect())
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.setTransform(QTransform(0, 1 / D, -1 / D, 0, W / D, 0))                # stand it up
        p.drawImage(part.topLeft(), self.frame, part)
        p.end()

    def mousePressEvent(self, e):
        self.book.clicked_mid_turn(e.position() + QPointF(self.pos()))


# ---------------------------------------------------------------- the book window
class BookWindow(QWidget):
    def __init__(self, app):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("My Journal")
        self.setWindowIcon(app.icon)
        self.setMouseTracking(True)
        self.app = app
        self.mode = "journal"
        Beat.get().window = self    # (whatever moves keeps time with the screen the book's on)
        self.flipping = False       # pages are turning...
        self.riffling = False       # ...through the journal, one after another
        self.then = None            # what to do once they're down (a tab clicked meanwhile)
        self.pictures, self.making, self.wanted = {}, None, []     # journal pages drawn ahead: see picture()
        self.out = None                                            # the one that's out, while pages turn
        self._long = None
        self.todo_drafts = {}       # To-Do: what's typed on Today's and Soon's "add a task" lines
        self.todo_focus = "today"   # ...and which one to go back to
        self.shop_archive = False   # To-Do: both pages showing the archived shopping lists
        self.shop_flash = None      # an archived shopping list just picked in Find
        self.todo_flash = None      # ...and the task just picked in Find, highlighted for a moment
        self.vault_search = ""      # Passwords: what's typed in search, the login chosen, passwords shown
        self.vault_closed = set()   # ...and the groups folded away
        self.vault_sel = None
        self.vault_show = False
        self.vault_draft = None     # ...changes to the chosen login, not saved yet: {"id", "values"}
        self.vault_new = None       # ...and a new login, before it's saved
        self.hover = None
        self.start = app.journal_start()
        self.spread = 0
        self._notes_timer = QTimer(self)
        self._notes_timer.setSingleShot(True)
        self._notes_timer.setInterval(300)
        self._notes_timer.timeout.connect(self._render_notes)

        scr = QGuiApplication.primaryScreen().availableGeometry()
        H = int(min(scr.height() * .8, 790))
        W = int(min(H * 1.48, scr.width() * .9))
        self.W, self.H = W, H
        self.m = m = 38
        self.tab_out = 37
        self.ribbon_out = 70
        self.g = 2
        self.pw = (W - 2 * m - self.g) // 2
        self.ph = H - 2 * m
        self.oy = 40                                 # room for the shadow and lifted pages...
        self.ox = ShoppingNote.PW - ShoppingNote.TUCK + ShoppingNote.M + 12 - (m - ShoppingNote.IN)   # ...and the shopping slip
        self.note_out = self.ox - 40                 # (the window's that much wider than it was before the note)
        ww = self.ox + W + self.tab_out + 30
        wh = self.oy + H + self.ribbon_out + 12
        self.resize(ww, wh)
        pos = app.settings.get("book_pos")           # kept as it was before the note: the book stays put
        bw = ww - self.note_out
        if pos and QGuiApplication.screenAt(QPoint(pos[0] + bw // 2, pos[1] + 80)):
            self.move(pos[0] - self.note_out, pos[1])
        else:
            self.move(scr.x() + (scr.width() - bw) // 2 - self.note_out, scr.y() + max(0, (scr.height() - wh) // 2))
        self.left_rect = QRect(self.ox + m, self.oy + m, self.pw, self.ph)
        self.right_rect = QRect(self.ox + m + self.pw + self.g, self.oy + m, self.pw, self.ph)
        self.spine_x = self.ox + m + self.pw + self.g / 2

        self.build_chrome()
        self.left = PageView(self, "left", self.left_rect)
        self.right = PageView(self, "right", self.right_rect)
        self.stand_in = StandIn(self)
        self.stand_in.hide()
        self.overlay = FlipOverlay(self)
        self.shop_note = ShoppingNote(self)
        self.wheel_pending = 0                          # how many spreads there are still to turn (back: below 0)
        self.turn_ms, self.turn_gap, self.sent_at = self.TURN, 0.0, 0.0
        self.wheel_sum, self.wheel_part, self.wheel_at = 0, 0.0, 0.0    # the scroll wheel: part of a notch, part of
        self.wheel_log = []                             # a spread, and when the last few notches came, for its speed
        self.halting = False                            # a flick's coming to a stop at today
        self.wheel_stopped = None                       # (...and it has: its direction, and until when)
        self.fetch, self.tidy = QTimer(self), QTimer(self)      # drawing pages ahead, and forgetting them after a while
        for t, fn in ((self.fetch, self._fetch), (self.tidy, self.forget_pictures)):
            t.setSingleShot(True)
            t.timeout.connect(fn)
        for key, step in (("PgUp", -1), ("PgDown", 1)):
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(lambda step=step: self.flip(step) if self.mode == "journal" else None)
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(lambda: self.app.open_find())
        QShortcut(QKeySequence("Ctrl+L"), self).activated.connect(lambda: self.app.lock_now())   # lock it now
        self.spread = self.today_spread()                # (needs the pages, to know how much fits on one)
        self.render_spread()

    # -- page numbers
    def newest_first(self):
        """The book is flipped over: newest entries first, and pages turn left-to-right."""
        return bool(self.app.settings.get("newest_first"))

    def base(self):
        """Number of the lowest page on the first spread: 0 is the title page, 1 when it's hidden."""
        return 0 if self.app.settings.get("title_page", True) else 1

    def page_on(self, side, spread=None):
        """Page number shown on a side. A flipped book is mirrored: the lower page is on the right."""
        lower = (side == "left") != self.newest_first()
        return (self.spread if spread is None else spread) + (0 if lower else 1)

    def side_turning(self, direction):
        """The page that turns over when going forward (+1) or back (-1)."""
        forward_side = "left" if self.newest_first() else "right"
        if direction > 0:
            return forward_side
        return "right" if forward_side == "left" else "left"

    # A day's writing takes as many pages as it needs (part 0, 1, …); days with nothing written take one.
    def lines_per_page(self):
        pg = self.left
        return max(1, int((pg.h - pg.ty - 46) // pg.L))

    def lines_of(self, text):
        """How many ruled lines some writing takes on a page, wrapping as the page does."""
        if not text:
            return 0
        cache = self.__dict__.setdefault("_lines", {})
        if text not in cache:
            if len(cache) > 5000:
                cache.clear()
            doc = LinedTextEdit.make_doc(self.left, text)
            doc.setTextWidth(self.left.w)
            doc.documentLayout().documentSize()
            n, b = 0, doc.begin()
            while b.isValid():
                n += max(1, b.layout().lineCount())
                b = b.next()
            doc.deleteLater()
            cache[text] = n
        return cache[text]

    def line_at(self, text, pos):
        """The line (0 = first) that a place in some writing is on."""
        return max(0, self.lines_of(text[:pos] + "|") - 1)

    def parts_of(self, d):
        return max(1, -(-self.lines_of(self.app.store.journal.get(d.isoformat(), "")) // self.lines_per_page()))

    def day_index(self, d):
        """Where a day comes in the book, counting one page a day (0 = the first)."""
        return (dt.date.today() - d).days if self.newest_first() else (d - self.start).days

    def day_at(self, i):
        return dt.date.today() - dt.timedelta(days=i) if self.newest_first() else self.start + dt.timedelta(days=i)

    def long_days(self):
        """[(day index, extra pages)] for the days that run over more than one page, in book order."""
        if self._long is not None:                      # (worked out once, while pages are flying by)
            return self._long
        out = []
        for key in self.app.store.journal:
            try:
                d = dt.date.fromisoformat(key)
            except ValueError:
                continue
            i, n = self.day_index(d), self.parts_of(d)
            if i >= 0 and n > 1:
                out.append((i, n - 1))
        return sorted(out)

    def page_of(self, d, part=0):
        """The page number a day's part is on (below 1: not in the book)."""
        i = self.day_index(d)
        if i < 0:
            return i + 1
        return i + 1 + part + sum(extra for j, extra in self.long_days() if j < i)

    def leaf(self, page_no):
        """(day, part) on a page."""
        k = page_no - 1
        for i, extra in self.long_days():
            if k < i:
                break
            if k <= i + extra:
                return self.day_at(i), k - i
            k -= extra
        return self.day_at(k), 0

    def date_for(self, page_no):
        return self.leaf(page_no)[0]

    def journal_doc(self, d, text, make):
        """The text of a day, shared by the pages showing it (counted, so it goes when the last one does).
        Made afresh if the day's writing has changed since (brought in from another PC, or imported)."""
        docs = self.__dict__.setdefault("_docs", {})
        doc = docs.get(d)
        if doc is not None:
            now = doc.toPlainText()
            if (now if now.strip() else "") != text:
                doc = None
        if doc is None:
            doc = docs[d] = make()
            doc.users = 0
        doc.users += 1
        return doc

    def release_doc(self, d, doc):
        doc.users -= 1
        if doc.users <= 0:
            if self.__dict__.get("_docs", {}).get(d) is doc:
                del self._docs[d]
            doc.deleteLater()

    def pages_changed(self):
        """A day now runs onto one page more (or fewer): put the right pages out, after this keystroke."""
        if not getattr(self, "_pages_pending", False):
            self._pages_pending = True
            QTimer.singleShot(0, self.sync_pages)

    def sync_pages(self):
        self._pages_pending = False
        if self.mode != "journal" or self.flipping:
            return
        writing = next((pg.content for pg in (self.left, self.right) if isinstance(pg.content, JournalContent)
                        and pg.content.edit.hasFocus()), None)
        kept = False
        for page in (self.left, self.right):
            c, no = page.content, self.page_on(page.side)
            d, part = self.leaf(no) if no > 0 else (None, None)
            if not (isinstance(c, JournalContent) and c.date == d and c.part == part and c.page_no == no) \
                    and not (no <= 0 and isinstance(c, FlyleafContent)):
                if c is writing:
                    kept = True                         # never pull the page out from under the cursor...
                    continue
                page.set_content(self.content_for(page))
        if writing is not None:
            self.follow_writing(writing.date)
            if kept and not writing.edit.hasFocus():    # ...but once the cursor's moved off it, put it right
                self.pages_changed()

    def follow_writing(self, d):
        """The cursor's on a line of a day that belongs on another page: write there, turning to it if need be."""
        if self.mode != "journal" or self.flipping:
            return
        here = next((pg.content for pg in (self.left, self.right) if isinstance(pg.content, JournalContent)
                     and pg.content.date == d and pg.content.edit.hasFocus()), None)
        if here is None:
            return
        cur = here.edit.textCursor()
        pos, anchor = cur.position(), cur.anchor()
        part = min(here.line_of_cursor() // here.lpp, self.parts_of(d) - 1)
        if part == here.part:
            return

        def land():
            for page in (self.left, self.right):
                c = page.content
                if isinstance(c, JournalContent) and c.date == d and c.part == part:
                    ed = c.edit
                    ed.setFocus()
                    cur = QTextCursor(ed.document())
                    cur.setPosition(min(anchor, ed.document().characterCount() - 1))
                    cur.setPosition(min(pos, ed.document().characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
                    ed.setTextCursor(cur)
                    return True
            return False

        if land():
            return
        no = self.page_of(d, part)
        target = self.spread_of_page(no)
        if target == self.spread:                      # its page isn't out yet (it's only just needed)
            self.sync_pages()
            land()
            return

        def change():
            self.spread = target
        self.flip(1 if target > self.spread else -1, change)
        land()                                          # already laid out under the turning page: keep typing
        self.overlay.stale = self.flipping              # (with the cursor there)

    def spread_of_page(self, p):
        base = self.base()
        return max(base, p - (p - base) % 2)

    def today_spread(self):
        """Where today's writing is up to: the spread with its last page."""
        today = dt.date.today()
        return self.spread_for(today, self.parts_of(today) - 1)

    def go_to(self, d, sel=None, part=None):
        """Turn to a date's page, and select some of what's written there (a search match), or go to its end
        (or to one of its pages, part, when a day runs over several)."""
        text = self.app.store.journal.get(d.isoformat(), "")
        if part is None:
            part = (self.line_at(text, sel[0]) // self.lines_per_page()) if sel else self.parts_of(d) - 1
        part = max(0, min(part, self.parts_of(d) - 1))
        target = self.spread_for(d, part)

        def show():
            for page in (self.left, self.right):
                c = page.content
                if isinstance(c, JournalContent) and c.date == d and c.part == part:
                    ed = c.edit
                    ed.setFocus()
                    if sel:
                        cur = ed.textCursor()
                        n = len(ed.toPlainText())
                        cur.setPosition(min(sel[0], n))
                        cur.setPosition(min(sel[1], n), QTextCursor.MoveMode.KeepAnchor)
                        ed.setTextCursor(cur)
                    else:
                        c.focus()

        if self.mode == "journal" and self.spread == target:
            show()
            return
        d_ = -1 if self.mode != "journal" else (1 if target > self.spread else -1)

        def change():
            self.mode = "journal"
            self.spread = target

        self.flip(d_, change, after=show)

    def spread_for(self, d, part=0):
        return self.spread_of_page(self.page_of(d, part))

    # -- drawing the book (the parts that don't change are drawn once into a picture)
    def cover_outline(self, inset=0.0):
        pts = []
        for (x, y, nx, ny), o in zip(self.cover_pts, self.cover_offs):
            d = o - inset
            pts.append((x + nx * d, y + ny * d))
        return make_path(pts)

    def build_chrome(self):
        T = self.app.T
        ox, oy, W, H, m = self.ox, self.oy, self.W, self.H, self.m
        rnd = random.Random(21)
        self.cover_pts = rounded_path(ox, oy, ox + W, oy + H, 22, 3)
        n = len(self.cover_pts)
        wob = Wobble(rnd, 1.5 if T.torn else .35, bumps=6 if T.torn else 0, bump_amp=-3.2)
        self.cover_offs = [wob(i / n) for i in range(n)]
        cover = self.cover_outline()
        dpr = self.devicePixelRatioF() or 1.0
        size = self.size()

        # soft shadow: draw the silhouette small, then scale it up smoothly
        k = 10
        img = QImage(max(1, size.width() // k), max(1, size.height() // k), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHints(AA)
        p.scale(1 / k, 1 / k)
        p.fillPath(cover.translated(0, 12), qc("#000000", 150))
        p.end()
        self.shadow = QPixmap.fromImage(img.scaled(size.width(), size.height(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                                   Qt.TransformationMode.SmoothTransformation))

        pm = QPixmap(int(size.width() * dpr), int(size.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHints(AA)
        if T.cafe:
            self.paint_kraft_cover(p, cover, rnd)
        else:
            self.paint_leather_cover(p, cover, rnd)
        self.left_upper = QPixmap(int(size.width() * dpr), int(size.height() * dpr))   # (the top sheets, again:
        self.left_upper.setDevicePixelRatio(dpr)                                          # over the shopping slip)
        self.left_upper.fill(Qt.GlobalColor.transparent)
        pu = QPainter(self.left_upper)
        pu.setRenderHints(AA)
        self.paint_sheets(p, QRectF(self.left_rect), "left", 3, pu)
        pu.end()
        self.paint_sheets(p, QRectF(self.right_rect), "right", 5)
        if T.cafe:
            self.paint_tea_tag(p)
        else:
            self.paint_ribbon(p)
        p.end()
        self.chrome = pm

    def paint_kraft_cover(self, p, cover, rnd):
        """A kraft-board cover with a cloth-bound spine and copper corner caps."""
        T = self.app.T
        ox, oy, W, H = self.ox, self.oy, self.W, self.H
        p.fillPath(cover, T.leather)
        p.save()
        p.setClipPath(cover)
        for _ in range(3200):                                          # paper fibres
            x, y = rnd.uniform(ox, ox + W), rnd.uniform(oy, oy + H)
            a, ln = rnd.uniform(0, math.pi), rnd.uniform(2, 7)
            col = T.leather_dark if rnd.random() < .6 else T.leather_light
            p.setPen(QPen(qc(col, rnd.uniform(30, 70)), .7))
            p.drawLine(QPointF(x, y), QPointF(x + math.cos(a) * ln, y + math.sin(a) * ln))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width, a in ((24, 22), (9, 40), (2.4, 120)):              # worn, darker edges
            p.setPen(QPen(qc(T.edge, a), width))
            p.drawPath(cover)
        sx, bw = self.spine_x, 92                                      # cloth tape over the spine
        band = QRectF(sx - bw / 2, oy - 4, bw, H + 8)
        p.fillRect(band, T.spine)
        p.setPen(QPen(qc("#ffffff", 14), 1))
        y = band.top()
        while y < band.bottom():                                       # woven texture
            p.drawLine(QPointF(band.left(), y), QPointF(band.right(), y))
            y += 2
        p.setPen(QPen(qc("#000000", 22), 1))
        x = band.left()
        while x < band.right():
            p.drawLine(QPointF(x, band.top()), QPointF(x, band.bottom()))
            x += 2
        for ex in (band.left(), band.right()):                         # where the cloth meets the board
            p.setPen(QPen(qc("#000000", 70), 2))
            p.drawLine(QPointF(ex, band.top()), QPointF(ex, band.bottom()))
        sg = QLinearGradient(sx - 14, 0, sx + 14, 0)
        sg.setColorAt(0, qc("#000000", 0))
        sg.setColorAt(.5, qc("#000000", 120))
        sg.setColorAt(1, qc("#000000", 0))
        p.fillRect(QRectF(sx - 14, oy, 28, H), sg)
        cs = 46                                                        # copper corner caps
        for cx, cy, dx, dy in ((ox, oy, 1, 1), (ox + W, oy, -1, 1), (ox, oy + H, 1, -1), (ox + W, oy + H, -1, -1)):
            cap = QPainterPath(QPointF(cx, cy + dy * cs))
            cap.lineTo(cx, cy)
            cap.lineTo(cx + dx * cs, cy)
            cap.quadTo(QPointF(cx + dx * cs * .42, cy + dy * cs * .42), QPointF(cx, cy + dy * cs))
            g = QLinearGradient(QPointF(cx, cy), QPointF(cx + dx * cs * .5, cy + dy * cs * .5))
            g.setColorAt(0, shade(T.brass, .75))
            g.setColorAt(.6, shade(T.brass, 1.3))
            g.setColorAt(1, shade(T.brass, 1.0))
            p.fillPath(cap.translated(0, 1.5), qc("#000000", 60))
            p.fillPath(cap, g)
            p.setPen(QPen(shade(T.brass, .6), .8))
            p.drawPath(cap)
        p.restore()

    def paint_tea_tag(self, p):
        """The café's bookmark: a tea-bag tag on a string, hanging out of the bottom."""
        T = self.app.T
        x = self.right_rect.left() + 54
        top = self.right_rect.bottom() - 4
        bot = self.oy + self.H + self.ribbon_out - 16
        tw, th = 30, 34
        ty = bot - th
        string = QPainterPath(QPointF(x, top))
        string.cubicTo(QPointF(x - 8, top + 18), QPointF(x + 10, ty - 14), QPointF(x + 2, ty + 3))
        p.setPen(QPen(QColor("#efe6d4"), 1.3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(string)
        tag = QRectF(x + 2 - tw / 2, ty, tw, th)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc("#000000", 50))
        p.drawRoundedRect(tag.translated(1, 2), 3, 3)
        p.setBrush(QColor("#f5ecdc"))
        p.setPen(QPen(QColor("#cbb894"), .8))
        p.drawRoundedRect(tag, 3, 3)
        p.fillRect(QRectF(tag.left() + .5, tag.top() + .5, tag.width() - 1, 9), T.ribbon)
        p.setPen(QPen(QColor("#9a9a9a"), 2))                         # the staple
        p.drawLine(QPointF(tag.center().x() - 4, ty + 4), QPointF(tag.center().x() + 4, ty + 4))
        leaf = QPainterPath(QPointF(tag.center().x() - 7, tag.bottom() - 7))  # a tea leaf
        leaf.quadTo(QPointF(tag.center().x() - 6, tag.top() + 13), QPointF(tag.center().x() + 7, tag.top() + 13))
        leaf.quadTo(QPointF(tag.center().x() + 6, tag.bottom() - 7), QPointF(tag.center().x() - 7, tag.bottom() - 7))
        p.setPen(QPen(shade(T.ribbon, .7), 1))
        p.setBrush(qc(T.ribbon, 160))
        p.drawPath(leaf)
        p.drawLine(QPointF(tag.center().x() - 7, tag.bottom() - 7), QPointF(tag.center().x() + 3, tag.top() + 17))
        stroke = QPainterPath(QPointF(x - 8, top))
        stroke.addRect(QRectF(x - 10, top, 22, ty - top))
        stroke.addRect(tag.adjusted(-3, -3, 3, 3))
        self.ribbon_path = stroke

    def paint_leather_cover(self, p, cover, rnd):
        T = self.app.T
        ox, oy, W, H = self.ox, self.oy, self.W, self.H
        p.fillPath(cover, T.leather)
        p.save()
        p.setClipPath(cover)
        for div, alpha in ((18, 1.0), (6, .5)):                        # mottled leather
            cols, rows = max(2, W // div), max(2, H // div)
            tex = QImage(cols, rows, QImage.Format.Format_RGB32)
            for yy in range(rows):
                for xx in range(cols):
                    tex.setPixelColor(xx, yy, mix(T.leather_dark, T.leather_light, rnd.random()))
            p.setOpacity(T.texture * alpha)
            p.drawImage(QRectF(ox, oy, W, H), tex.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio,
                                                         Qt.TransformationMode.SmoothTransformation))
        p.setOpacity(1)
        for _ in range(16):                                            # scuffs from use
            x, y = rnd.uniform(ox + 8, ox + W - 8), rnd.uniform(oy + 8, oy + H - 8)
            r = rnd.uniform(10, 38)
            rg = QRadialGradient(QPointF(x, y), r)
            rg.setColorAt(0, qc(T.leather_light, 55))
            rg.setColorAt(1, qc(T.leather_light, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rg)
            p.drawEllipse(QPointF(x, y), r, r * rnd.uniform(.4, .8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width, a in ((30, 30), (14, 50), (6, 85), (2.2, 170)):    # darker, burnished edges
            p.setPen(QPen(qc(T.edge, a), width))
            p.drawPath(cover)
        sg = QLinearGradient(self.spine_x - 12, 0, self.spine_x + 12, 0)   # the spine's fold
        sg.setColorAt(0, qc(T.edge, 0))
        sg.setColorAt(.5, qc(T.edge, 210))
        sg.setColorAt(1, qc(T.edge, 0))
        p.fillRect(QRectF(self.spine_x - 12, oy, 24, H), sg)
        p.restore()
        stitch = self.cover_outline(13)                                # saddle stitching
        for path, col, width in ((stitch.translated(.8, .9), qc(T.edge, 170), 2.0), (stitch, T.stitch, 1.6)):
            pen = QPen(col, width)
            pen.setDashPattern([3.5, 2.6])
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPath(path)

    def paint_sheets(self, p, rect, side, seed, upper=None):
        """The page block: a stack of sheets around each page (torn and uneven, or neat). The top few sheets
        are painted on upper too (the shopping slip is tucked in under them)."""
        T, m = self.app.T, self.m
        rnd = random.Random(seed)
        right = side == "right"
        spine, outer = (rect.left(), rect.right()) if right else (rect.right(), rect.left())
        d = 1 if right else -1
        top, bot = rect.top(), rect.bottom()
        lt, lo = rect.width(), rect.height()
        total = 2 * lt + lo
        geo = []
        for i in range(int(total / 3) + 1):
            u = min(total, i * 3)
            if u <= lt:
                g = (spine + d * u, top, 0, -1, "top")
            elif u <= lt + lo:
                g = (outer, top + (u - lt), d, 0, "outer")
            else:
                g = (outer - d * (u - lt - lo), bot, 0, 1, "bottom")
            t = min(1.0, abs(g[0] - spine) / 95)
            geo.append(g + (t * t * (3 - 2 * t), u / total))

        def offsets(base, wob, jitter):
            out = []
            for bx, by, nx, ny, edge, taper, t in geo:
                o = (base + wob(t) + rnd.uniform(-jitter, jitter)) * taper
                o = max(.5, min(o, m + 9))
                if right and edge == "top" and abs(bx - outer) < 130:
                    o = min(o, m - 24)                      # keep the brass buttons on clear leather
                out.append(o)
            return out

        def path(offs, frac=1.0):
            pts = [(spine, top)] + [(bx + nx * o * frac, by + ny * o * frac)
                                    for (bx, by, nx, ny, *_), o in zip(geo, offs)] + [(spine, bot)]
            return make_path(pts)

        n = 9
        light, dark = mix(T.paper, T.aged, .42), mix(T.paper, T.aged, .9 if T.torn else .7)
        for i in range(n, 0, -1):
            if T.torn:
                base = 4 + i * 1.15 + rnd.uniform(0, 1.2)
                stray = rnd.random() < .35                  # now and then a sheet pokes right out
                wob = Wobble(rnd, 2.2, bumps=rnd.choice((1, 2)) if stray else rnd.choice((0, 0, 1)),
                             bump_amp=rnd.uniform(18, 34) if stray else rnd.uniform(4, 9))
                jitter = .6
            else:
                base, wob, jitter = 2 + i * 1.4, Wobble(rnd, 0), 0
            fill = mix(light, dark, i / n)
            sheet = path(offsets(base, wob, jitter))
            for q in (p, upper) if upper is not None and i <= ShoppingNote.UNDER else (p,):
                q.setPen(QPen(mix(fill, QColor("#000000"), .28), .8))
                q.setBrush(fill)
                q.drawPath(sheet)
        topo = offsets(4.5 if T.torn else 2.5, Wobble(rnd, 1.8 if T.torn else 0), .5 if T.torn else 0)
        for q in (p, upper) if upper is not None else (p,):
            q.setPen(QPen(T.page_line, .8))
            q.setBrush(mix(T.paper, T.aged, .58))
            q.drawPath(path(topo))
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(mix(T.paper, T.aged, .42))
            q.drawPath(path(topo, .62))
            q.setBrush(T.edge1)
            q.drawPath(path(topo, .3))

    def paint_ribbon(self, p):
        T = self.app.T
        rnd = random.Random(4)
        x = self.right_rect.left() + 46
        top = self.right_rect.bottom() - 4
        bot = self.oy + self.H + self.ribbon_out - 14
        rw, sway, hgt = 17, 10, bot - top
        path = QPainterPath(QPointF(x, top))
        path.lineTo(x + rw, top)
        path.cubicTo(QPointF(x + rw + 1, top + hgt * .4), QPointF(x + rw + sway - 1, bot - hgt * .3),
                     QPointF(x + rw + sway, bot))
        path.lineTo(x + sway, bot + 1)
        path.cubicTo(QPointF(x + sway - 1, bot - hgt * .3), QPointF(x + 1, top + hgt * .4), QPointF(x, top))
        g = QLinearGradient(x, 0, x + rw + sway, 0)
        g.setColorAt(0, shade(T.ribbon, .75))
        g.setColorAt(.45, shade(T.ribbon, 1.15))
        g.setColorAt(1, shade(T.ribbon, .7))
        p.setPen(QPen(shade(T.ribbon, .55), .8))
        p.setBrush(g)
        p.drawPath(path)
        for k in range(8):                                             # frayed end
            fx = x + sway + rw * (k + .5) / 8
            pen = QPen(rnd.choice((T.ribbon, shade(T.ribbon, .7), shade(T.ribbon, 1.2))), 1.3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(fx, bot), QPointF(fx + rnd.uniform(-2, 2), bot + rnd.uniform(4, 11)))
        self.ribbon_path = QPainterPath(path)
        self.ribbon_path.addRect(QRectF(x + sway - 2, bot - 2, rw + 4, 14))

    def tab_specs(self):
        right = self.ox + self.W
        th, gap = 110, 9
        y = self.oy + self.m + 34
        for i, (key, label) in enumerate(SECTIONS):
            active = key == self.mode
            ext = self.tab_out - (0 if active else 8) + (3 if self.hover == ("tab", key) and not active else 0)
            yield key, label, self.app.T.tabs[i], QRectF(right - 30, y + i * (th + gap), 30 + ext, th), ext

    def controls(self):
        cy = self.oy + 18
        return [("close", QPointF(self.ox + self.W - self.m - 8, cy), self.app.on_close),
                ("min", QPointF(self.ox + self.W - self.m - 32, cy), self.app.minimize_book)]

    def paintEvent(self, e):
        p = QPainter(self)
        self.paint_cover(p, e.rect())
        p.end()

    def paint_cover(self, p, area):
        """The book round the pages: what falls in this area of the window."""
        p.setRenderHints(AA)
        p.drawPixmap(0, 0, self.shadow)
        T, f = self.app.T, self.app.fonts
        right = self.ox + self.W
        for key, label, col, rect, ext in self.tab_specs():          # tabs tuck under the cover
            if not area.intersects(rect.toAlignedRect().adjusted(-2, -2, 2, 2)):
                continue
            if key != self.mode:
                col = mix(col, T.edge, .3)
            g = QLinearGradient(rect.left(), 0, rect.right(), 0)
            g.setColorAt(0, shade(col, .8))
            g.setColorAt(.6, col)
            g.setColorAt(1, shade(col, .88))
            p.setPen(QPen(shade(col, .55), 1))
            p.setBrush(g)
            p.drawRoundedRect(rect, 8, 8)
            if T.cafe:                                                # striped, like washi tape
                p.save()
                clip = QPainterPath()
                clip.addRoundedRect(rect, 8, 8)
                p.setClipPath(clip)
                p.setPen(QPen(qc("#ffffff", 40), 3.5))
                yy = rect.top() - rect.width()
                while yy < rect.bottom():
                    p.drawLine(QPointF(rect.left(), yy + rect.width()), QPointF(rect.right(), yy))
                    yy += 9
                p.restore()
            else:
                pen = QPen(qc(mix(col, QColor("#f3e6c8"), .45), 200), 1.1)
                pen.setDashPattern([3, 2.5])
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 6, 6)
            p.save()
            # centre the label on the actual letter shapes (not the font's line box), in the part
            # of the tab you can see between the cover's edge and the stitched border
            glyphs = QPainterPath()
            glyphs.addText(0, 0, f.tab, label)
            box = glyphs.boundingRect()
            p.translate(right + (ext - 2) / 2 - 1.5, rect.center().y() + 3)
            p.rotate(90)
            p.translate(-box.center())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#f6ead0") if key == self.mode else mix(QColor("#f6ead0"), col, .3))
            p.drawPath(glyphs)
            p.restore()
        p.drawPixmap(0, 0, self.chrome)
        for key, c, _ in self.controls():                             # brass buttons
            if not area.intersects(QRectF(c.x() - 10, c.y() - 10, 20, 20).toAlignedRect()):
                continue
            hot = self.hover == ("ctl", key)
            rg = QRadialGradient(c + QPointF(-2, -2), 9)
            rg.setColorAt(0, shade(T.brass, 1.45 if hot else 1.3))
            rg.setColorAt(1, shade(T.brass, .8))
            p.setPen(QPen(T.edge, 1.2))
            p.setBrush(rg)
            p.drawEllipse(c, 7.5, 7.5)
            pen = QPen(T.edge, 1.5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            if key == "close":
                p.drawLine(c + QPointF(-2.6, -2.6), c + QPointF(2.6, 2.6))
                p.drawLine(c + QPointF(-2.6, 2.6), c + QPointF(2.6, -2.6))
            else:
                p.drawLine(c + QPointF(-3, 0), c + QPointF(3, 0))

    # -- mouse on the cover
    def hit(self, pos):
        for key, c, fn in self.controls():
            if math.hypot(pos.x() - c.x(), pos.y() - c.y()) < 10:
                return ("ctl", key), fn
        right = self.ox + self.W
        for key, _, _, rect, ext in self.tab_specs():
            if QRectF(right - 2, rect.top(), ext + 2, rect.height()).contains(pos):
                return ("tab", key), lambda k=key: self.goto_mode(k)
        if self.ribbon_path.contains(pos):
            return ("ribbon", None), self.go_today
        return None, None

    def hideEvent(self, e):
        super().hideEvent(e)
        self.overlay.finish()
        self.forget_pictures()                       # (none of the journal left lying about while it's put away)

    def mousePressEvent(self, e):
        key, fn = self.hit(e.position())
        if self.flipping:                            # a tab, or the bookmark: there next, once the page is down
            if e.button() == Qt.MouseButton.LeftButton and key and key[0] in ("tab", "ribbon"):
                self.then, self.wheel_pending = fn, 0
            return
        if e.button() == Qt.MouseButton.RightButton:
            m = paper_menu(self.app, self)
            m.addAction("Go to today", self.go_today)
            m.addAction("New sticky note", self.app.new_note)
            m.addSeparator()
            m.addAction("Minimize", self.app.minimize_book)
            m.addAction("Close book", self.app.on_close)
            m.addAction("Quit My Journal", self.app.quit)
            m.exec(e.globalPosition().toPoint())
        elif fn:
            fn()
        elif e.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()

    def mouseMoveEvent(self, e):
        key, _ = self.hit(e.position())
        if key != self.hover:
            self.hover = key
            self.update()
            if key == ("ribbon", None):
                QToolTip.showText(e.globalPosition().toPoint(), "Bookmark: back to today's page", self)
            else:
                QToolTip.hideText()
        self.setCursor(Qt.CursorShape.PointingHandCursor if key else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, e):
        if self.hover:
            self.hover = None
            self.update()

    def moveEvent(self, e):
        self.app.settings["book_pos"] = [self.x() + self.note_out, self.y()]

    def book_frame(self):
        """The book itself on screen (not the room left for the shopping note): boxes open in its middle."""
        g = self.frameGeometry()
        return g.adjusted(self.note_out, 0, 0, 0)
        self.app.schedule_save()

    def closeEvent(self, e):
        if self.app.quitting:
            e.accept()
            return
        e.ignore()
        self.app.on_close()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.WindowStateChange and self.isMinimized() and self.app.locks("minimize"):
            QTimer.singleShot(0, self.locked_minimize)       # minimized from the taskbar: locks, as the button does

    def locked_minimize(self):
        if self.isMinimized() and self.isVisible() and self.app.locks("minimize"):
            self.app.tuck_away(True)

    # -- pages
    def content_for(self, page):
        mode = self.mode
        if mode != "settings" and self.app.waiting_for_password():
            return WaitingContent(page)
        if mode == "journal":
            return self.journal_content(page, self.spread)
        left = page.side == "left"
        if mode == "todo":
            if self.shop_archive:
                return ShopArchiveContent(page)
            return TodoContent(page) if left else DoneContent(page)
        if mode == "notes":
            return PadsContent(page) if left else NoteListContent(page)
        if mode == "passwords":
            return PasswordListContent(page) if left else PasswordDetailContent(page)
        return SettingsContent(page) if left else AboutContent(page)

    def journal_content(self, page, spread):
        no = self.page_on(page.side, spread)
        if no <= 0:
            return FlyleafContent(page)
        turn = None
        if page.side == self.side_turning(1):
            turn = 1
        elif page.side == self.side_turning(-1) and spread > self.base():
            turn = -1
        d, part = self.leaf(no)
        return JournalContent(page, d, no, turn, part)

    def render_spread(self, keep_scroll=False):
        """Draw both pages afresh. keep_scroll: the same pages, changed (a task ticked, say): stay scrolled where
        they were, rather than jumping back to the top."""
        for page in (self.left, self.right):
            old = page.content
            going = old.glide_to if old is not None else None
            page.set_content(self.content_for(page))
            if keep_scroll and old is not None and type(old) is type(page.content) and (old.scroll or going):
                page.content.set_scroll(old.scroll)
                if going is not None:                    # (still gliding there: carry on)
                    page.content.glide_to = going
                    Beat.get().add(page.content)
        if hasattr(self, "shop_note"):
            self.shop_note.refresh()

    # -- journal pages drawn ahead, so there's no wait when you turn to them
    def picture(self, spread, now=True):
        """A still picture of the journal open at this spread. If it isn't made yet it is now; or, with now=False,
        a bit more of it is, so nothing's held up, and it's None until it's done."""
        self.overlay.fit()                              # (moved to another screen? then none of the old ones will do)
        what = self.shows(spread)
        got = self.pictures.get(spread)
        if got is not None and got.made_of == what:
            return got
        if self.making is None or self.making[:2] != (spread, what):
            self.making = (spread, what, self.make_picture(spread, what))
        for got in self.making[2]:
            if got is not None:
                self.making = None
                return got
            if not now:
                return None

    def make_picture(self, spread, what):
        ov = self.overlay
        ov.fit()
        img, down = ov.desk(), ov.lying()
        for side, page in enumerate((self.left, self.right)):
            c = self.journal_content(page, spread) if not self.app.waiting_for_password() else WaitingContent(page)
            real = isinstance(c, JournalContent)
            if real:
                paper = ov.blank_page(page, self.journal_content(page, spread))
                c.lay_out()
            try:
                yield None
                p = QPainter(img)
                p.translate(page.pos() - ov.box.topLeft())
                if real:
                    self.stand_in.setGeometry(page.geometry())
                    self.stand_in.draw = lambda q: c.paint_still(q, paper)
                    self.stand_in.render(p, QPoint(0, 0))
                    self.stand_in.draw = None
                else:                                # (the title page has a box to write in: it takes a whole page)
                    ghost = PageView(self, page.side, page.geometry())
                    ghost.set_content(type(c)(ghost))
                    ghost.render(p, QPoint(0, 0))
                    ghost.content.teardown()
                    ghost.deleteLater()
                p.end()
            finally:
                if real:
                    self.release_doc(c.date, c.doc)
            yield None
            ov.lay_down(img, side, down)
            yield None
        self.pictures[spread] = pic = Spread(down, what)
        room = max(3, int(5e7 / (ov.W * ov.H * 4)))  # (about 50 MB of them at most: the ones nearest where you are)
        for n in sorted(self.pictures, key=lambda n: abs(n - spread))[room:]:
            ov.recycle(self.pictures.pop(n))
        self.tidy.start(30000)
        yield pic

    def shows(self, spread):
        """Everything a picture of this spread is made of: when any of it changes, it needs making again."""
        st, days = self.app.settings, self.app.store.journal
        pages = []
        for side in ("left", "right"):
            no = self.page_on(side, spread)
            d, part = self.leaf(no) if no > 0 else (None, 0)
            pages.append((no, d, part, days.get(d.isoformat(), "") if d else st.get("owner", "")))
        return (self.app.T.key, st["rules"], st["margin"], self.newest_first(), self.base(), self.start,
                dt.date.today(), self.app.waiting_for_password(), pages)

    def forget_pictures(self):
        self.pictures, self.making, self.wanted, self.shot = {}, None, [], None
        if not self.flipping:
            self.overlay.clear()

    def expect(self, *turns):
        """You may well turn this many spreads next (1 on, -1 back): draw them while there's time."""
        if self.mode == "journal":
            self.wanted = [n for n in (self.spread + 2 * k for k in turns) if n >= self.base()]
            self.fetch.start(20)

    def _fetch(self):
        if self.flipping or not self.isVisible() or self.mode != "journal":
            return
        while self.wanted:
            if self.picture(self.wanted[0], now=False) is None:
                self.fetch.start(4)
                return
            self.wanted.pop(0)
        if not Beat.busy() and any(isinstance(pg.content, JournalContent) and pg.content.corner and pg.content.corner.hot
                                   for pg in (self.left, self.right)):
            self.as_it_looks()                           # the mouse is on a corner: be ready for a click

    painted = 0                     # goes up whenever a page is drawn
    shot = None                     # how they looked last time we needed to know

    def page_painted(self):
        self.painted += 1
        if self.shot is not None:
            self.shot = None
            self.fetch.start(30)                         # (the cursor blinked, say, with the mouse still on the corner)

    def as_it_looks(self):
        """A picture of the pages that are out now, just as they look."""
        self.overlay.fit()
        if self.shot is None or self.shot.made_of != self.painted:
            clean = self.pictures.get(self.spread) if self.mode == "journal" else None
            if clean is not None and self.untouched() and clean.made_of == self.shows(self.spread):
                return clean                             # (they look just as they were drawn)
            self.shot = self.overlay.capture()
        return self.shot

    def untouched(self):
        """Nothing pointed at, selected or being written on the pages?"""
        fw = QApplication.focusWidget()
        for page in (self.left, self.right):
            c = page.content
            if not isinstance(c, JournalContent) or c.hover or (fw is not None and page.isAncestorOf(fw)) \
                    or c.edit.textCursor().hasSelection() or (c.corner and c.corner.size != DogEar.SMALL):
                return False
        return True

    # -- turning pages
    TURN = 700                      # a page turned by its corner, or to another section (ms)
    WHEEL = 430                     # ...and by the wheel

    def flip(self, direction, change=None, after=None, duration=TURN):
        """Turn a page: on (1) or back (-1). In the journal that's to the next spread; otherwise change() says what
        it turns to (and after() is called once it's down)."""
        if change is None and self.mode == "journal":
            if abs(self.wheel_pending) < 2:         # (clicked again while it turns: another follows it)
                self.turn_by(direction, self.TURN, .16)
            return
        if self.flipping or change is None:
            return
        if self.mode == "passwords" and not self.app.login_leave_ok():
            return                                      # (changes to a login: saved, dropped, or staying put)
        self.flipping = True
        ov = self.overlay
        to_left = self.side_turning(direction) == "right"
        was, self.shot = self.as_it_looks(), None
        change()
        self.update()
        self.render_spread()                            # (the real pages, under the one that's turning)
        now = ov.capture()
        self.app.sounds.play("page")
        ov.begin(was)
        ov.live, ov.after = now, after
        ov.send(was, now, to_left, duration)

    def turn_by(self, n, ms, gap):
        """Turn n spreads on in the journal (or back, below 0). The first page sets off at once, whatever else is in
        the air, and the rest follow it, gap seconds apart at the least."""
        if self.flipping and not self.riffling:
            return                                      # (on its way to another section)
        if self.wheel_pending * n < 0:                  # the other way, with some still to go: just stop there
            self.wheel_pending, self.wheel_log = 0, []
            return
        d = 1 if n > 0 else -1
        to_left = self.side_turning(d) == "right"
        while n and self.riffling and not self.wheel_pending:
            s = self.overlay.turn_back(to_left, ms * .8)    # ...or with one still in the air: that one turns back
            if s is None:
                break
            n -= d
            self.spread, self.out = (s.spreads[1], s.left) if to_left else (s.spreads[0], s.right)
        if not n:
            return
        self.wheel_pending = max(-120, min(120, self.wheel_pending + n))
        self.turn_ms, self.turn_gap = ms, gap
        if self.flipping:
            return                                      # (it goes on the next beat: see next_sheet)
        to = self.next_stop()
        if to is None:
            return
        fw = QApplication.focusWidget()
        self.left_off = fw if fw is not None and (self.left.isAncestorOf(fw) or self.right.isAncestorOf(fw)) else None
        if self.left_off is not None:
            self.setFocus()                             # (no typing on a page that's turned)
        self.flipping = self.riffling = True
        self._long, self.came_from = self.long_days(), self.spread
        self.pictures = {n: p for n, p in self.pictures.items() if p.made_of == self.shows(n)}     # (none out of date)
        self.out = self.as_it_looks()
        self.shot = None
        self.overlay.begin(self.out)
        self.send_sheet(to, self.picture(to))

    def next_stop(self):
        """The spread the next sheet over takes you to. The next one; or with a long way to go, a few at once (fewer
        and fewer as it slows down, so it comes to rest a page at a time). A flick forwards from the past stops
        at today; scroll on and it carries on into the days ahead. None: there's nowhere further to go."""
        n = self.wheel_pending
        d, far, room = (1 if n > 0 else -1), abs(n), None
        if d < 0:
            room = (self.spread - self.base()) // 2     # to the front of the book
        elif not self.newest_first() and self.turn_gap < .1:
            today = self.today_spread()
            if self.spread < today:                     # (past today it runs on, just as it does going back)
                room = (today - self.spread) // 2
                self.halting = self.halting or far > room
        if room is not None:
            far = min(far, room)
        self.wheel_pending = d * far
        if far <= 0:
            return None
        return self.spread + 2 * d * (1 if far < 3 else min(8, math.ceil(far / 4)))

    def next_sheet(self):
        """(On each beat, while pages turn.) Send the next one over, if there's further to go and it's time to."""
        if self.riffling and self.wheel_pending and time.perf_counter() - self.sent_at >= self.turn_gap:
            to = self.up_next()
            if to is not None:
                pic = self.pictures.get(to)
                if pic is None and (not self.overlay.sheets or time.perf_counter() - self.sent_at > .25):
                    pic = self.picture(to)              # (no time to spare to get it ready: have it now)
                if pic is not None:
                    self.send_sheet(to, pic)

    def up_next(self):
        """The spread the next sheet over is for: settled on once, so there's time to draw it."""
        if self.next_up is None or (self.next_up - self.spread) * self.wheel_pending <= 0:
            self.next_up = self.next_stop()
        return self.next_up

    def more_to_draw(self):
        """While pages turn: is there one that'll be wanted next, and isn't drawn yet?"""
        if not self.riffling:
            return False
        if self.wheel_pending:
            self.next_one = self.up_next()
        else:                                           # nothing asked for yet: one more the same way, in case
            self.next_one = self.spread + (2 if self.spread > self.came_from else -2)
        return self.next_one is not None and self.next_one >= self.base() and self.next_one not in self.pictures

    def get_ready(self):
        """...then draw a bit more of it."""
        self.picture(self.next_one, now=False)

    next_up = None
    heard_at = 0.0

    def send_sheet(self, to, pic):
        d = 1 if to > self.spread else -1
        to_left = self.side_turning(d) == "right"
        flying = len(self.overlay.sheets)
        self.overlay.send(self.out, pic, to_left, max(290, self.turn_ms * (1 - .14 * flying)),
                          (self.spread, to) if to_left else (to, self.spread))
        turned = (to - self.spread) // 2
        self.wheel_pending -= max(turned, self.wheel_pending) if d < 0 else min(turned, self.wheel_pending)
        self.out, self.spread, self.next_up = pic, to, None
        self.sent_at = time.perf_counter()
        if self.sent_at - self.heard_at > .13:          # (a flutter of pages is a flutter of swishes, not a buzz)
            self.heard_at = self.sent_at
            self.app.sounds.play("page")
        if self.halting and not self.wheel_pending:     # a flick's got to today: a moment's pause there
            self.halting, self.wheel_stopped = False, (d, time.monotonic() + .45)

    def landed(self):
        """Every page is down: put out the real ones, if they aren't already."""
        self.flipping = False
        if self.riffling:
            self.riffling, self._long, self.next_up, self.halting = False, None, None, False
            if self.spread != self.came_from:
                self.render_spread()
            elif self.left_off is not None:             # turned back to where you were writing: carry on
                try:
                    self.left_off.setFocus()
                except RuntimeError:                    # (that page has been put out afresh since)
                    pass
            self.left_off = self.out = None
            on = 1 if self.spread >= self.came_from else -1
            self.expect(on, -on, 2 * on)
        then, self.then = self.then, None
        if then:
            QTimer.singleShot(0, then)

    def clicked_mid_turn(self, pos):
        """A click on the pages while they turn. On a corner: another page is to follow."""
        for page in (self.left, self.right):
            g = page.geometry()
            u = g.right() + 1 - pos.x() if page.side == "right" else pos.x() - g.left()
            v = g.bottom() + 1 - pos.y()
            if self.riffling and u >= 0 and v >= 0 and u + v < 54:
                self.flip(1 if page.side == self.side_turning(1) else -1)

    def wheel_turn(self, e):
        """The scroll wheel turns the journal's pages: down for the next, up for the ones before. Every notch sends
        a page over, there and then; scroll faster and there are more of them in the air at once, and a real
        flick of the wheel takes you further with each. Scrolling back turns back the ones still in the air. A
        touchpad turns one each time it's scrolled as far as a notch."""
        now = time.monotonic()
        if self.mode != "journal":
            self.wheel_sum = 0
            return
        if now - self.wheel_at > .4:
            self.wheel_sum, self.wheel_part, self.wheel_log = 0, 0.0, []
        self.wheel_at = now
        self.wheel_sum += e.angleDelta().y()
        notches = int(self.wheel_sum / 120)
        if not notches:
            return
        self.wheel_sum -= notches * 120
        d = -1 if notches > 0 else 1                               # (down: forwards)
        if self.wheel_stopped and d == self.wheel_stopped[0] and now < self.wheel_stopped[1]:
            return                                  # (a moment's pause at today, after a flick stops there)
        if self.wheel_log and self.wheel_log[-1][1] * notches < 0:
            self.wheel_log, self.wheel_part = [], 0.0              # (the other way: it's a new scroll)
        self.wheel_log = [(t, k) for t, k in self.wheel_log if now - t < .25] + [(now, notches)]
        rate = abs(sum(k for _, k in self.wheel_log)) / .25        # notches a second, just now: past 18 or so, it's a flick
        far = abs(notches) * max(1.0, min(3.5, 1 + (rate - 18) / 12)) + self.wheel_part
        self.wheel_part = far - int(far)
        self.turn_by(d * int(far), self.WHEEL, .06)

    def wheelEvent(self, e):
        self.wheel_turn(e)                          # (over the leather round the pages too)

    def goto_mode(self, key):
        if self.flipping or key == self.mode:
            return
        order = [k for k, _ in SECTIONS]
        d = 1 if order.index(key) > order.index(self.mode) else -1
        after = self.focus_default
        if key == "passwords":
            # once the page turn has fully finished: a box opened inside it would never fade in
            after = lambda: (self.focus_default(), QTimer.singleShot(0, self.app.passwords_opened))
        self.flip(d, lambda: (setattr(self, "mode", key), setattr(self, "shop_archive", False)), after=after)

    def go_today(self):
        target = self.today_spread()
        if self.mode == "journal" and self.spread == target:
            QToolTip.showText(QCursor.pos(), "You're already on today's page", self)
            self.focus_default()
            return
        d = -1 if self.mode != "journal" else (1 if target > self.spread else -1)

        def change():
            self.mode = "journal"
            self.spread = target

        self.flip(d, change, after=self.focus_default)

    def focus_default(self):
        if self.mode == "journal":
            key = f"journal:{dt.date.today().isoformat()}"
            mine = [page.content for page in (self.left, self.right) if getattr(page.content, "key", None) == key]
            if mine:
                max(mine, key=lambda c: c.part).focus()     # where today's writing is up to
                return
        elif self.mode in ("todo", "passwords"):
            self.left.content.focus()

    def retheme(self):
        self.build_chrome()
        for page in (self.left, self.right):
            page.invalidate()
        self.render_spread()
        self.update()

    # -- to-do actions
    def todos_changed(self, focus=False):
        self.app.schedule_save()
        self.render_spread(keep_scroll=True)
        if focus:
            if self.todo_focus == "shop" and self.shop_note.wanted():
                self.shop_note.focus()
            else:
                self.left.content.focus()

    def toggle_todo(self, t):
        self.set_ticked(t, not self.ticked(t))
        self.todos_changed()


    @staticmethod
    def ticked(t):
        """Is its box ticked: done (or, on the shopping list, got)?"""
        return bool(t.get("got")) if not t["done"] and todo_section(t) == "shop" else bool(t["done"])

    def set_ticked(self, t, on):
        now = dt.datetime.now().isoformat(timespec="seconds")
        if not t["done"] and todo_section(t) == "shop":  # shopping: crossed out where it is, not sent to Done
            if on:
                t["got"] = t.get("got") or now
            else:
                t.pop("got", None)
            return
        if on and not t["done"]:
            t["done"], t["done_at"] = True, now
        elif not on and t["done"]:
            t["done"] = False
            t.pop("done_at", None)
            t.pop("archived", None)

    def tick(self, t, order):
        """A click on a task's box: tick it, or untick it. With Shift held, every box from the last one clicked
        (in the same list, order) to this one goes the same way as this one."""
        ids = [x["id"] for x in order]
        if not self.ticked(t):
            self.app.sounds.play("scribble")              # a tick (or a run of them) pencilled in
        anchor, was = getattr(self, "tick_anchor", (None, []))
        shift = QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier
        if shift and anchor != t["id"] and anchor in was and t["id"] in was:
            # (the list as it was at that first click: a ticked task has moved off the To-Do page since)
            i, j = sorted((was.index(anchor), was.index(t["id"])))
            want = not self.ticked(t)
            by_id = {x["id"]: x for x in self.app.store.todos}
            for tid in was[i:j + 1]:
                if tid in by_id:
                    self.set_ticked(by_id[tid], want)
            self.tick_anchor = (t["id"], was)
            self.todos_changed()
            return
        self.tick_anchor = (t["id"], ids)
        self.toggle_todo(t)

    def archive_todo(self, t, put_away=True):
        """Put a crossed-off task away in the archive, or bring it back to the Done page."""
        if put_away:
            t["archived"] = dt.datetime.now().isoformat(timespec="seconds")
        else:
            t.pop("archived", None)
        self.todos_changed()

    def archive_done(self):
        """Everything on the Done page goes into the archive (kept, with when it was done)."""
        now = dt.datetime.now().isoformat(timespec="seconds")
        for t in self.app.store.todos:
            if t["done"] and not t.get("archived"):
                t["archived"] = now
        self.todos_changed()

    def show_todo(self, t):
        """Turn to a task picked in Find: open the archive if it's in there, scroll to it, and pick it out."""
        if t not in self.app.store.todos:
            return
        self.shop_archive = False
        self.todo_flash = t["id"]
        self.render_spread()
        if not t["done"] and todo_section(t) == "shop":
            self.shop_note.pull_out()
            self.shop_note.scroll_to(t)
        c = (self.right if t.get("archived") else self.left).content
        row = next((r for r in c.rows if r[0] is t), None)
        if row:
            pg = c.page
            c.set_scroll(pg.row_top(row[1]) - pg.h / 3)
        c.page.update()

        def unflash(tid=t["id"]):
            if self.todo_flash == tid:
                self.todo_flash = None
                self.left.update()
                self.right.update()
                self.shop_note.update()
        QTimer.singleShot(2200, unflash)

    def empty_archive(self):
        n = sum(1 for t in self.app.store.todos if t["done"] and t.get("archived"))
        if not n or not ConfirmBox.ask(
                self.app, self, "Empty the archive?",
                f"{'All ' + str(n) + ' archived tasks' if n > 1 else 'The archived task'} and when "
                f"{'they were' if n > 1 else 'it was'} done will be gone for good.",
                yes="Empty it", no="Keep them" if n > 1 else "Keep it"):
            return
        self.app.store.todos[:] = [t for t in self.app.store.todos if not (t["done"] and t.get("archived"))]
        self.todos_changed()

    def flip_todo_order(self):
        """The Done page: what you finished most recently at the top, or the oldest."""
        st = self.app.settings
        st["todo_newest_first"] = not st.get("todo_newest_first", False)
        self.todos_changed()

    def delete_todo(self, t):
        words = t["text"].strip()
        if len(words) > 60:
            words = words[:57].rstrip() + "…"
        when = when_text(t.get("done_at")) if t.get("done") else ""
        if not ConfirmBox.ask(self.app, self, "Delete this task?",
                              f"“{words}”{f' (done {when})' if when else ''} will be gone for good.",
                              yes="Delete", no="Keep it"):
            return
        if t in self.app.store.todos:
            self.app.store.todos.remove(t)
        self.todos_changed()

    def add_todo(self, section="today"):
        text = self.todo_drafts.get(section, "").strip()
        if not text:
            return
        self.app.store.todos.append({"id": new_id(), "text": text, "done": False, "when": section,
                                     "created": dt.datetime.now().isoformat()})
        self.todo_drafts[section] = ""
        self.todo_focus = section
        self.todos_changed(focus=True)

    def move_todo(self, t, section, index=None):
        """Put a task on Today or Soon, index-th among that list's others (None: at the end)."""
        todos = self.app.store.todos
        if t not in todos:
            return
        if section == "shop":                           # (the shopping note shows only what's still to get)
            others = [x for x in todos if not x["done"] and x is not t and todo_section(x) == section]
        else:                                           # (Today and Soon show crossed-off tasks too, in place)
            others = [x for x in todos if not x.get("archived") and x is not t and todo_section(x) == section]
        if section != "shop":
            t.pop("got", None)                          # off the shopping list: not ticked any more
        t["when"] = section
        todos.remove(t)
        if index is not None and index < len(others):
            todos.insert(todos.index(others[index]), t)
        elif others:
            todos.insert(todos.index(others[-1]) + 1, t)
        else:
            todos.append(t)
        self.todos_changed()

    def archive_shopping(self):
        """What's been ticked off the shopping list, put away in the shopping archive as a list of its own, dated
        and timed. What hasn't been stays on the shopping list."""
        self.shop_note.end_edit()                       # (one being changed goes in with its new words)
        store, got = self.app.store, shopping_got(self.app)
        if not got:
            return
        store.shop_lists.insert(0, {"id": new_id(), "archived": dt.datetime.now().isoformat(timespec="seconds"),
                                    "items": [{"text": t["text"], "got": True} for t in got]})
        store.todos[:] = [t for t in store.todos if not any(t is g for g in got)]
        self.todos_changed()

    def show_shop_archive(self, on):
        self.shop_archive = on
        self.render_spread()

    def flip_shop_order(self):
        """The Shopping Lists pages: newest list first, or oldest."""
        st = self.app.settings
        st["shop_lists_oldest_first"] = not st.get("shop_lists_oldest_first", False)
        self.app.schedule_save()
        self.render_spread()

    def show_shop_list(self, lst):
        """Turn to an archived shopping list picked in Find, and pick it out."""
        if lst not in self.app.store.shop_lists:
            return
        if self.mode != "todo":
            return
        self.shop_archive = True
        self.shop_flash = lst["id"]
        self.render_spread()
        for pg in (self.left, self.right):
            c = pg.content
            card = next((r for x, r, _ in getattr(c, "cards", []) if x is lst), None)
            if card is not None:
                c.set_scroll(card.top() - pg.h / 4)
                pg.update()

        def unflash(lid=lst["id"]):
            if self.shop_flash == lid:
                self.shop_flash = None
                self.left.update()
                self.right.update()
        QTimer.singleShot(2200, unflash)

    def restore_shop_list(self, lst):
        """An archived list's things back on the shopping list (after anything on it now)."""
        now = dt.datetime.now().isoformat(timespec="seconds")
        for it in lst.get("items", []):
            t = {"id": new_id(), "text": it.get("text", ""), "done": False, "when": "shop", "created": now}
            if it.get("got"):
                t["got"] = now
            self.app.store.todos.append(t)
        self.app.store.shop_lists[:] = [x for x in self.app.store.shop_lists if x is not lst]
        if not self.app.store.shop_lists:
            self.shop_archive = False
        self.todos_changed()

    def delete_shop_list(self, lst):
        if not ConfirmBox.ask(self.app, self, "Delete this shopping list?",
                              f"The list from {list_stamp(lst.get('archived'))} will be gone for good.",
                              yes="Delete it", no="Keep it"):
            return
        self.app.store.shop_lists[:] = [x for x in self.app.store.shop_lists if x is not lst]
        self.todos_changed()

    def clear_shopping(self):
        """Take what's been ticked off the shopping list off it (asks first)."""
        got = shopping_got(self.app)
        n = len(got)
        if not n or not ConfirmBox.ask(
                self.app, self, "Clear ticked-off shopping?",
                f"{'All ' + str(n) + ' ticked-off items' if n > 1 else 'The ticked-off item'} on the shopping list "
                f"will be gone for good.", yes="Clear them" if n > 1 else "Clear it", no="Keep them" if n > 1 else "Keep it"):
            return
        self.app.store.todos[:] = [t for t in self.app.store.todos if not any(t is g for g in got)]
        self.todos_changed()

    def clear_done(self):
        n = sum(1 for t in self.app.store.todos if t["done"] and not t.get("archived"))
        if not n or not ConfirmBox.ask(
                self.app, self, "Clear crossed-off tasks?",
                f"{'All ' + str(n) + ' crossed-off tasks' if n > 1 else 'The crossed-off task'} on the To-Do page, and when "
                f"{'they were' if n > 1 else 'it was'} done, will be gone for good. To keep them out of the way "
                f"instead, archive them.",
                yes="Clear them" if n > 1 else "Clear it", no="Keep them" if n > 1 else "Keep it"):
            return
        self.app.store.todos[:] = [t for t in self.app.store.todos if not t["done"] or t.get("archived")]
        self.todos_changed()

    def notes_changed(self):
        if self.mode in ("notes", "settings"):
            self._notes_timer.start()

    def _render_notes(self):
        if self.mode in ("notes", "settings") and not self.flipping:
            self.render_spread()


# ---------------------------------------------------------------- a sticky note on the desktop
def paint_icon(p, key, c, ink, on, T):
    """Small hand-drawn icons for a sticky note's buttons, in the theme's ink."""
    pen = QPen(ink, 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    x, y = c.x(), c.y()
    if key == "new":
        p.drawLine(QPointF(x - 5, y), QPointF(x + 5, y))
        p.drawLine(QPointF(x, y - 5), QPointF(x, y + 5))
    elif key == "close":
        p.drawLine(QPointF(x - 4, y - 4), QPointF(x + 4, y + 4))
        p.drawLine(QPointF(x - 4, y + 4), QPointF(x + 4, y - 4))
    elif key == "hide":
        p.drawLine(QPointF(x - 5, y + 1), QPointF(x + 5, y + 1))
    elif key == "pin":                                    # a push-pin, filled in when pinned
        p.save()
        p.translate(x, y)
        p.rotate(35)
        head = QPainterPath(QPointF(-4, -6))
        head.lineTo(4, -6)
        head.lineTo(3, -1)
        head.lineTo(5, 1)
        head.lineTo(-5, 1)
        head.lineTo(-3, -1)
        head.closeSubpath()
        p.setBrush(T.red if on else Qt.BrushStyle.NoBrush)
        p.drawPath(head)
        p.drawLine(QPointF(0, 1), QPointF(0, 7))
        p.restore()
    elif key == "color":                                  # three little dots of colour
        for i, col in enumerate(list(NOTE_COLORS.values())[:3]):
            a = math.radians(-90 + i * 120)
            p.setBrush(QColor(col))
            p.setPen(QPen(ink, 1))
            p.drawEllipse(QPointF(x + math.cos(a) * 3.6, y + math.sin(a) * 3.6), 2.6, 2.6)
    elif key == "book":                                   # an open book
        left = QPainterPath(QPointF(x, y - 3))
        left.quadTo(QPointF(x - 3, y - 5), QPointF(x - 6, y - 4))
        left.lineTo(x - 6, y + 4)
        left.quadTo(QPointF(x - 3, y + 3), QPointF(x, y + 5))
        p.drawPath(left)
        p.drawPath(QTransform(-1, 0, 0, 1, 2 * x, 0).map(left))
        p.drawLine(QPointF(x, y - 3), QPointF(x, y + 5))


class NotePaper:
    """The theme's sticky-note paper, shared by the desktop notes and the app's pop-up boxes.
    Needs self.paper() (the paper's rect) and self.paper_seed() (keeps its torn edge the same)."""

    def soft_shadow(self, p, path, steps=8, strength=10):
        for i in range(steps):
            p.fillPath(path.translated(0, 2 + i * .9), qc("#000000", max(1, strength - i * strength / steps)))

    def paint_classic(self, p, T, c):
        """A crisp note card with a fine double border, its bottom corners lifting a little,
        held by a gold paper clip."""
        r = self.paper()
        for cx in (r.left() + 14, r.right() - 14):                 # shadows under the lifted corners
            g = QRadialGradient(QPointF(cx, r.bottom() - 2), 24)
            g.setColorAt(0, qc("#000000", 45))
            g.setColorAt(1, qc("#000000", 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx, r.bottom() - 2), 24, 8)
        card = QPainterPath()
        card.addRoundedRect(r, 2, 2)
        self.soft_shadow(p, card, 6, 7)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, shade(c, 1.05))
        g.setColorAt(1, shade(c, .95))
        p.fillPath(card, g)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(qc(shade(c, .7), 150), 1))                   # fine double border
        p.drawRect(r.adjusted(4.5, 4.5, -4.5, -4.5))
        p.setPen(QPen(qc(shade(c, .7), 90), .8))
        p.drawRect(r.adjusted(7.5, 7.5, -7.5, -7.5))
        if not getattr(self, "bare", False):
            self.paint_clip(p, T, r.left() + 46, r.top() - 11)

    def paint_clip(self, p, T, x, y):
        clip = QPainterPath(QPointF(5, 12))
        clip.lineTo(5, 32)
        clip.arcTo(QRectF(5, 29, 6, 6), 180, 180)
        clip.lineTo(11, 5)
        clip.arcTo(QRectF(1, 0, 10, 10), 0, 180)
        clip.lineTo(1, 35)
        clip.arcTo(QRectF(1, 29, 12, 12), 180, 180)
        clip.lineTo(13, 16)
        p.save()
        p.translate(x, y)
        p.rotate(-6)
        for path, col, width in ((clip.translated(1, 1.5), qc("#000000", 60), 2.6),
                                 (clip, shade(T.brass, .7), 2.6), (clip, shade(T.brass, 1.25), 1.3)):
            pen = QPen(col, width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        p.restore()

    def paint_rustic(self, p, T, c):
        """A torn scrap of parchment pinned by a brass tack, in the same paper and shading as the pages."""
        r = self.paper()
        rnd = random.Random(self.paper_seed())
        pts = rounded_path(r.left() + 2, r.top() + 2, r.right() - 2, r.bottom() - 2, 5, 3)
        wob = Wobble(rnd, 1.8, bumps=6, bump_amp=-3.5)
        n = len(pts)
        scrap = make_path([(x + nx * wob(i / n), y + ny * wob(i / n)) for i, (x, y, nx, ny) in enumerate(pts)])
        self.soft_shadow(p, scrap, 8, 12)
        cream = c == QColor(T.paper)
        light = QColor(T.paper_light) if cream else mix(c, T.paper_light, .45)
        edge = mix(c, T.aged, .28)                                 # as T.edge1 is for the pages
        rg = QRadialGradient(QPointF(r.center().x(), r.top() + r.height() * .42), max(r.width(), r.height()) * .8)
        rg.setColorAt(0, light)                                    # shaded exactly like a page
        rg.setColorAt(.65, c)
        rg.setColorAt(1, mix(c, T.aged, .14))
        p.fillPath(scrap, rg)
        p.save()
        p.setClipPath(scrap)
        for (x0, y0, x1, y1), band in (((0, r.top(), 0, r.top() + 18), QRectF(r.left(), r.top(), r.width(), 18)),
                                       ((0, r.bottom(), 0, r.bottom() - 18), QRectF(r.left(), r.bottom() - 18, r.width(), 18)),
                                       ((r.left(), 0, r.left() + 24, 0), QRectF(r.left(), r.top(), 24, r.height())),
                                       ((r.right(), 0, r.right() - 24, 0), QRectF(r.right() - 24, r.top(), 24, r.height()))):
            g = QLinearGradient(x0, y0, x1, y1)                    # the darker, aged band at the page edges
            g.setColorAt(0, qc(edge, 255))
            g.setColorAt(1, qc(edge, 0))
            p.fillRect(band, g)
        p.fillRect(r.adjusted(-4, -4, 4, 4), qc(T.aged, 26))       # a touch darker overall
        p.restore()
        p.setPen(QPen(qc(T.page_line, 160), .8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(scrap)
        if not getattr(self, "bare", False):
            paint_tack(p, T, r.center().x(), r.top() + 2)

    def paint_cafe(self, p, T, c):
        r = self.paper()
        card = QPainterPath()
        card.addRoundedRect(r, 4, 4)
        self.soft_shadow(p, card)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, shade(c, 1.04))
        g.setColorAt(1, shade(c, .96))
        p.fillPath(card, g)
        pen = QPen(qc(shade(c, .62), 150), 1.1)                    # stitched border
        pen.setDashPattern([3, 3])
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(6, 6, -6, -6), 3, 3)
        seed = sum(map(ord, self.paper_seed()))
        tape = T.tabs[seed % 3]
        if not getattr(self, "bare", False):
            paint_washi_strip(p, r.left() + 10, r.top() + 2, 54, 17, -38, tape, seed % 2 == 0, seed)
            paint_washi_strip(p, r.right() - 10, r.top() + 2, 54, 17, 38, tape, seed % 2 == 0, seed + 1)



class ShopCard(NotePaper):
    """An archived shopping list, drawn as the little note it was (clip, tack or tape and all)."""

    def __init__(self, rect, seed):
        self.rect, self.seed = rect, seed

    def paper(self):
        return self.rect

    def paper_seed(self):
        return self.seed

    def paint_clip(self, p, T, x, y):
        """Classic: the clip at its top right, clear of the date."""
        NotePaper.paint_clip(self, p, T, self.rect.right() - 34, y)


class StickyNote(NotePaper, QWidget):
    """A note on your desktop, dressed to match the journal's theme:
    Classic is a neat ruled note with a curled corner, Rustic a torn scrap of parchment held by a
    brass tack, and the Café a stitched card stuck down with washi tape."""
    M, BAR = 16, 30
    BUTTONS = ("close", "hide", "pin", "color", "book")

    def __init__(self, app, note):
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
        if note.get("pinned"):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setWindowTitle("Sticky note")
        self.setWindowIcon(app.icon)
        self.app, self.note = app, note
        self.hover = None
        self._ready = False
        M = self.M
        self.edit = QPlainTextEdit(self)
        self.edit.setFrameShape(QFrame.Shape.NoFrame)
        self.edit.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.edit.viewport().setAutoFillBackground(False)
        self.edit.setPlainText(note.get("text", ""))
        self.edit.textChanged.connect(self._typed)
        self.grip = QSizeGrip(self)
        self.grip.setFixedSize(18, 18)
        self.grip.setStyleSheet("background: transparent;")
        self.setMinimumSize(170 + 2 * M, 130 + 2 * M)
        self.apply_theme()
        x, y = note.get("x", 100), note.get("y", 100)
        w, h = note.get("w", NOTE_SIZE[0]), note.get("h", NOTE_SIZE[1])
        if not QGuiApplication.screenAt(QPoint(x + 20, y + 10)):
            x, y = app.default_note_position()
        self.setGeometry(x - M, y - M, w + 2 * M, h + 2 * M)
        self._ready = True

    def apply_theme(self):
        T, f = self.app.T, self.app.fonts
        self.edit.setFont(f.note_cafe if T.cafe else f.note)
        sel = qc(T.ink, 45)
        self.edit.setStyleSheet(
            f"QPlainTextEdit {{ background: transparent; border: none; color: {T.ink.name()};"
            f" selection-background-color: rgba({sel.red()},{sel.green()},{sel.blue()},45); selection-color: {T.ink.name()}; }}")
        self.place_edit()
        self.update()

    def paper(self):
        M = self.M
        return QRectF(M, M, self.width() - 2 * M, self.height() - 2 * M)

    def paper_seed(self):
        return self.note["id"]

    def buttons(self):
        r, s = self.paper(), 24
        T = self.app.T
        top = r.top() + (4 if T.cafe else 10)
        out = [("new", QRectF(r.left() + 6, top, s, s))]
        for i, key in enumerate(self.BUTTONS):
            out.append((key, QRectF(r.right() - 6 - (i + 1) * s, top, s, s)))
        return out

    def resizeEvent(self, e):
        self.place_edit()
        self._store()

    def place_edit(self):
        r = self.paper()
        T = self.app.T
        pad = 8 if T.cafe else 13
        top = self.BAR + (4 if T.cafe else 9)
        self.edit.setGeometry(int(r.x() + pad), int(r.y() + top), int(r.width() - 2 * pad),
                              int(r.height() - top - 18))
        self.grip.move(int(r.right() - 18), int(r.bottom() - 18))

    def moveEvent(self, e):
        self._store()

    def _store(self):
        if not self._ready:
            return
        g, M = self.geometry(), self.M
        self.note.update(x=g.x() + M, y=g.y() + M, w=g.width() - 2 * M, h=g.height() - 2 * M)
        self.app.schedule_save()

    def _typed(self):
        self.note["text"] = self.edit.toPlainText()
        self.app.note_changed()

    # -- drawing
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(AA)
        T = self.app.T
        c = note_tint(T, self.note["color"])
        if T.torn:
            self.paint_rustic(p, T, c)
        elif T.cafe:
            self.paint_cafe(p, T, c)
        else:
            self.paint_classic(p, T, c)
        self.paint_buttons(p, T, c)
        p.end()

    def paint_buttons(self, p, T, c):
        ink = qc(T.ink, 190)
        for key, br in self.buttons():
            on = key == "pin" and self.note.get("pinned")
            if self.hover == key or on:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(shade(c, .78), 150 if self.hover == key else 110))
                p.drawEllipse(br.adjusted(2, 2, -2, -2))
            paint_icon(p, key, br.center(), ink, on, T)

    def button_at(self, pos):
        return next((k for k, br in self.buttons() if br.contains(pos)), None)

    def mousePressEvent(self, e):
        key = self.button_at(e.position())
        if key:
            self.press_button(key, e)
        elif e.button() == Qt.MouseButton.LeftButton and e.position().y() < self.M + self.BAR and self.windowHandle():
            self.windowHandle().startSystemMove()

    def mouseMoveEvent(self, e):
        key = self.button_at(e.position())
        if key != self.hover:
            self.hover = key
            self.update()
        in_bar = e.position().y() < self.M + self.BAR
        self.setCursor(Qt.CursorShape.PointingHandCursor if key else
                       Qt.CursorShape.SizeAllCursor if in_bar else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, e):
        self.hover = None
        self.update()

    def closeEvent(self, e):
        if self.app.quitting:          # quitting: the note stays open for next time
            e.accept()
            return
        e.ignore()
        self.app.hide_note(self.note)

    def press_button(self, key, e):
        app, note = self.app, self.note
        if key == "new":
            app.new_note(note["color"], near=note)
        elif key == "close":
            app.delete_note(note)
        elif key == "hide":
            app.hide_note(note)
        elif key == "pin":
            note["pinned"] = not note.get("pinned")
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, note["pinned"])
            self.show()
            app.note_changed()
        elif key == "color":
            m = paper_menu(app, self)
            for name, col in NOTE_COLORS.items():
                pm = QPixmap(14, 14)
                pm.fill(QColor(col))
                m.addAction(QIcon(pm), name, lambda col=col: self.set_color(col))
            m.exec(e.globalPosition().toPoint())
        elif key == "book":
            app.show_main()

    def set_color(self, col):
        self.note["color"] = col
        self.update()
        self.app.note_changed()


class NoteStage(QGraphicsView):
    """The strip left of the book's left page, where the shopping slip's tucked in between the pages. It shows
    the slip at a slight tilt (a real widget you can type on, just turned a little), lying on the cover, with
    the top few sheets of the page block laid back over it: so it comes out from between them."""

    def __init__(self, book, note):
        super().__init__(book)
        self.note = note
        self.setScene(QGraphicsScene(self))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("background: transparent; border: none;")
        self.viewport().setAutoFillBackground(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform |
                            QPainter.RenderHint.TextAntialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.BoundingRectViewportUpdate)
        self.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontSavePainterState)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        w = book.left_rect.left()
        self.setGeometry(0, 0, w, book.height())
        self.scene().setSceneRect(0, 0, w, book.height())
        self.hide()

    def drawForeground(self, p, rect):
        """The pages' shade on the slip where it goes in between them, then the top sheets over it."""
        n, book = self.note, self.note.book
        if n.proxy is None or not hasattr(book, "left_upper"):
            return
        path = QPainterPath()
        path.addPolygon(n.proxy.mapToScene(QPolygonF(n.paper().adjusted(0, 6, 0, -6))))
        E = n.edge()
        g = QLinearGradient(E - 16, 0, E + 6, 0)
        g.setColorAt(0, qc("#000000", 0))
        g.setColorAt(1, qc("#000000", 70))
        p.save()
        p.setClipPath(path)
        p.fillRect(QRectF(E - 16, 0, 22, self.height()), g)
        p.restore()
        pm = book.left_upper
        k = pm.devicePixelRatio()
        r = rect.intersected(QRectF(0, 0, self.width(), self.height()))
        p.drawPixmap(r, pm, QRectF(r.left() * k, r.top() * k, r.width() * k, r.height() * k))


class ShoppingNote(NotePaper, QWidget):
    """The shopping list: a slip of paper tucked in between the left-hand pages while the To-Do pages (or the past
    shopping lists) are open, a corner of it poking out. Click the corner and it slides out, at a slight tilt;
    "tuck away" slides it back. Tick something off and it's crossed out where it is; "archive ticked" puts those
    away in the archive (stamped with when), "clear ticked" takes them off. Drag an item up and down, or onto the
    To-Do page (and a task from there onto the slip); right-click for the rest."""
    M, PW = 16, 212                      # shadow room, the paper's width
    TUCK = 30                            # how much of it stays in between the pages when it's out
    IN = 8                               # where it goes in: this far inside the page block's outer edge
    UNDER = 4                            # it's tucked in under the top 4 sheets
    PEEK = 46                            # how far its corner pokes out when it's tucked away
    TOP = 52                             # the paper's top to its first line
    bare = True                          # (tucked in the book: no clip, tack or tape)
    TILTS = (-9.0, -12.0, -2.2)          # gone, tucked away (askew, so just a corner pokes out), out

    def __init__(self, book):
        super().__init__(None)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.book, self.app = book, book.app
        self.page = book                 # (the right-click menu opens on the book's window)
        self.setMouseTracking(True)
        self.scroll = 0.0
        self.max_scroll = 0.0
        self.rows, self.hover, self.drag, self.drop, self.drag_pos = [], None, None, None, None
        self.ext = None                  # a task dragged here from the To-Do page: (task, index)
        self.editing = None
        self.entry, self.entry_T = None, None
        self.new_k, self.got = 0, False
        self.fm = QFontMetricsF(self.app.fonts.hand)
        self.state, self.s = "gone", 0.0
        self.top_y = book.oy + 58
        self.proxy = None
        self.anim = Glide(self)
        self.anim.valueChanged.connect(self.set_s)
        self.anim.finished.connect(self._arrived)
        self.resize(self.PW + 2 * self.M, 300)
        self.stage = NoteStage(book, self)
        self.proxy = self.stage.scene().addWidget(self)
        self.set_s(0.0)

    # -- tucked in, peeking out, or out
    def edge(self):
        """Where it goes in between the pages (in the book window's coordinates)."""
        return self.book.left_rect.left() - self.IN

    def spot(self, s):
        """(x, tilt) for s: 0 all in between the pages, 1 its corner poking out, 2 out."""
        E, M = self.edge(), self.M

        def corner_at(x, tilt):                            # where it is for its top left corner to be at x
            a = math.radians(tilt)
            dx, dy = -self.PW, -(self.height() / 2 - M)    # (that corner, from the point it turns about)
            return x - (M + self.PW) - (dx * math.cos(a) - dy * math.sin(a))
        xs = (corner_at(E + 6, self.TILTS[0]), corner_at(E - self.PEEK, self.TILTS[1]),
              E + self.TUCK - M - self.PW)
        s = min(s, 2.12)                                   # (a touch too far, but never off the cover's edge)
        i = 0 if s < 1 else 1
        f = s - i
        return xs[i] + (xs[i + 1] - xs[i]) * f, self.TILTS[i] + (self.TILTS[i + 1] - self.TILTS[i]) * f

    def set_s(self, v):
        self.s = float(v)
        x, tilt = self.spot(self.s)
        if self.anim.state() == QAbstractAnimation.State.Running and self.anim.duration():
            k = self.anim.currentTime() / self.anim.duration()      # it swings a little as it moves, and settles
            tilt -= 1.6 * math.sin(math.pi * k) * (1 if self.anim.endValue() > self.anim.startValue() else -.6)
        self.proxy.setPos(x, self.top_y)
        self.proxy.setRotation(tilt)

    def go(self, state):
        """Slide to gone, peek or out, from wherever it's got to."""
        target = {"gone": 0.0, "peek": 1.0, "out": 2.0}[state]
        running = self.anim.state() == QAbstractAnimation.State.Running
        if state == self.state and (running or self.s == target):
            return
        self.state = state
        self.anim.stop()
        if state != "out" and self.stage.hasFocus() or state != "out" and self.isAncestorOf(QApplication.focusWidget()):
            self.book.setFocus()                           # (no typing on it while it's tucked away)
        if state != "gone":
            self.stage.show()
        dist = abs(target - self.s)
        if dist < 1e-3:
            self.set_s(target)
            self._arrived()
            return
        coming = target > self.s
        curve = QEasingCurve(QEasingCurve.Type.OutBack if coming else QEasingCurve.Type.InOutCubic)
        if coming:
            curve.setOvershoot(1.0)
        self.anim.setEasingCurve(curve)
        self.anim.setDuration(int(300 + 230 * dist if coming else 220 + 150 * dist))
        self.anim.setStartValue(self.s)
        self.anim.setEndValue(target)
        self.proxy.setCacheMode(QGraphicsItem.CacheMode.ItemCoordinateCache)
        if not self.book.flipping:                         # (tucking it in or taking it out, not a tab change)
            if (state, coming) in (("out", True), ("peek", False)) and self.s >= .9:
                self.app.sounds.play("slip")
        self.anim.start()

    def _arrived(self):
        self.proxy.setCacheMode(QGraphicsItem.CacheMode.NoCache)
        if self.state == "gone":
            self.stage.hide()
        self.set_s(self.s)
        self.update()

    def remember(self, out):
        if bool(self.app.settings.get("shop_note_out")) != out:
            self.app.settings["shop_note_out"] = out
            self.app.schedule_save()

    def pull_out(self):
        if self.wanted() and self.state != "out":
            self.go("out")
            self.remember(True)

    def tuck_away(self):
        self.end_edit()
        self.hover = None
        self.go("peek")
        self.remember(False)

    # -- between this note and the book's window
    def to_book(self, pt):
        st = self.stage
        return QPointF(st.mapTo(self.book, st.mapFromScene(self.proxy.mapToScene(QPointF(pt)))))

    def from_book(self, pt):
        st = self.stage
        return self.proxy.mapFromScene(st.mapToScene(st.mapFrom(self.book, QPointF(pt).toPoint())))

    def over(self, pos):
        """Is this point (in the note's coordinates) on the part of the paper that's showing?"""
        return self.paper().contains(pos) and self.to_book(pos).x() < self.edge()

    # -- layout
    def make_entry(self):
        if self.entry is not None:
            self.entry.deleteLater()
        book = self.book
        self.entry = PaperLineEdit(self, self.app, book.todo_drafts.get("shop", ""), "add an item…")
        self.entry.textChanged.connect(lambda s: book.todo_drafts.__setitem__("shop", s))
        self.entry.returnPressed.connect(lambda: book.add_todo("shop"))
        self.entry_T = self.app.T

    def wanted(self):
        b = self.book
        return b.mode == "todo" and not self.app.waiting_for_password()

    def refresh(self):
        """After the book's pages are put out: tuck in (or go in all the way) with the To-Do pages, and list
        what's on it."""
        if not self.wanted():
            if self.state != "gone":
                self.go("gone")                            # in under the cover
            return
        if self.entry is None or self.entry_T is not self.app.T:
            self.make_entry()
        draft = self.book.todo_drafts.get("shop", "")
        if self.entry.text() != draft:                     # (just added: the line's empty again)
            self.entry.setText(draft)
        self.end_edit()                                    # (whatever else was clicked, the words typed are kept)
        L = self.app.line_h
        self.fm = QFontMetricsF(self.app.fonts.hand)
        self.b = L * .5
        self.tx = self.M + 18 + self.b + 12
        self.tw = self.vis_right() - 20 - self.tx         # (clear of the page edges, torn ones too)
        self.rows, k = [], 0
        for t in self.app.store.todos:
            if not t["done"] and todo_section(t) == "shop":
                lines = wrap_text(self.fm, t["text"], self.tw)
                self.rows.append((t, k, lines))
                k += len(lines)
        self.new_k = k
        self.got = bool(shopping_got(self.app))
        content = (k + 1 + (2 if self.got else 0) + (1 if self.app.store.shop_lists else 0)) * L
        bk = self.book
        foot = self.foot()
        ph = max(self.TOP + 4 * L + 18 + foot, min(self.TOP + content + 18 + foot, bk.H - 150))
        self.resize(int(self.PW + 2 * self.M), int(ph + 2 * self.M))
        self.top_y = bk.oy + 58
        self.proxy.setTransformOriginPoint(QPointF(self.M + self.PW, self.height() / 2))
        self.max_scroll = max(0.0, self.TOP + content + 14 + foot - ph)
        self.scroll = min(self.scroll, self.max_scroll)
        self.place()
        if self.state == "gone":
            self.go("out" if self.app.settings.get("shop_note_out") else "peek")
        else:
            self.set_s(self.s)
        self.update()

    def paper(self):
        return QRectF(self.M, self.M, self.PW, self.height() - 2 * self.M)

    def vis_right(self):
        """Where the paper goes in under the cover, when it's out."""
        return self.M + self.PW - self.TUCK

    def paper_seed(self):
        return "shopping"

    def row_top(self, k):
        return self.paper().top() + self.TOP + k * self.app.line_h - self.scroll

    def baseline(self, k):
        return self.row_top(k) + self.app.base

    def foot(self):
        """Room at the bottom of the paper for "tuck away"."""
        return self.app.line_h * .9

    def view(self):
        """Where the list shows: below the heading, above "tuck away" at the paper's bottom."""
        r = self.paper()
        return QRectF(r.left() + 6, r.top() + self.TOP - 6, r.width() - 12, r.height() - self.TOP - 2 - self.foot())

    def place(self):
        y = self.baseline(self.new_k)
        self.entry.place(self.tx, y, self.tw)
        v = self.view()
        self.entry.setVisible(v.top() <= y - self.fm.ascent() and y + 4 <= v.bottom())
        if self.editing:
            t, ed, k = self.editing
            ed.place(self.tx, self.baseline(k), self.tw)

    def box_rect(self, k):
        return QRectF(self.M + 18, self.baseline(k) - self.b + 1, self.b, self.b)

    def link_rect(self, label, k):
        w = QFontMetricsF(self.app.fonts.hand_small).horizontalAdvance(label) + 4
        y = self.baseline(k)
        return QRectF(self.tx - 2, y - self.app.line_h * .7, w, self.app.line_h * .9)

    def archive_rect(self):
        return self.link_rect("archive ticked", self.new_k + 1)

    def clear_rect(self):
        return self.link_rect("clear ticked", self.new_k + 2)

    def past_rect(self):
        """Under the other links: the way to the lists archived before."""
        return self.link_rect("past lists ›", self.new_k + (3 if self.got else 1))

    def past_on(self):
        """Is that link there? Not while those lists are open (its line's left blank, so nothing moves)."""
        return bool(self.app.store.shop_lists) and not self.book.shop_archive

    def heading_y(self):
        return self.paper().top() + 38

    def tuck_y(self):
        return self.paper().bottom() - 15

    def tuck_rect(self):
        fm = QFontMetricsF(self.app.fonts.hand_small)
        w = fm.horizontalAdvance("tuck away ›") + 6
        y = self.tuck_y()
        return QRectF(self.vis_right() - 12 - w, y - fm.ascent() - 4, w + 4, fm.height() + 6)

    def hit(self, pos):
        if self.tuck_rect().contains(pos):
            return ("tuck", None)
        if self.past_on() and self.past_rect().contains(pos):
            return ("past", None)
        if not self.view().contains(pos):
            return None
        L = self.app.line_h
        for t, k, lines in self.rows:
            top = self.row_top(k)
            if self.box_rect(k).adjusted(-5, -5, 5, 5).contains(pos):
                return ("box", t)
            if top <= pos.y() < top + len(lines) * L:
                if self.vis_right() - 44 <= pos.x() < self.vis_right() - 16:
                    return ("del", t)
                if self.tx - 4 <= pos.x() < self.vis_right():
                    return ("text", t)
        if self.got and self.archive_rect().contains(pos):
            return ("archive", None)
        if self.got and self.clear_rect().contains(pos):
            return ("clear", None)
        return None

    def index_at(self, y, moving=None):
        """Where a dragged item would go: how many of the others sit above y (in this note's coordinates)."""
        L = self.app.line_h
        return sum(1 for t, k, lines in self.rows if t is not moving and self.row_top(k) + len(lines) * L / 2 < y)

    # -- drawing
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(AA)
        self.paint_note(p)
        p.end()

    def paint_note(self, p):
        T, f = self.app.T, self.app.fonts
        c = note_tint(T, NOTE_COLORS["Cream"])
        if T.torn:
            self.paint_rustic(p, T, c)
        elif T.cafe:
            self.paint_cafe(p, T, c)
        else:
            self.paint_classic(p, T, c)
        r, L = self.paper(), self.app.line_h
        y = self.heading_y()                               # the heading, with how many are still to get
        p.setFont(f.hand)
        p.setPen(T.ink)
        p.drawText(QPointF(self.M + 18, y), "Shopping")
        w = self.fm.horizontalAdvance("Shopping")
        p.setPen(QPen(qc(T.ink, 170), 1.3))
        p.drawLine(QPointF(self.M + 18, y + 4), QPointF(self.M + 18 + w + 6, y + 3))
        n = sum(1 for t, _, _ in self.rows if not t.get("got"))
        p.setFont(f.hand_small)
        if n:
            p.setPen(T.pencil)
            p.drawText(QPointF(self.M + 18 + w + 14, y), str(n))
        tr = self.tuck_rect()                              # put it back in the book
        p.setPen(shade(T.red, .75) if self.hover and self.hover[0] == "tuck" else qc(T.pencil, 220))
        p.drawText(QPointF(tr.left() + 3, self.tuck_y()), "tuck away ›")
        v = self.view()
        right = self.vis_right()
        p.save()
        p.setClipRect(v)
        if self.app.settings["rules"]:
            p.setPen(QPen(qc(T.rule, 150), 1))
            k = 0
            while True:
                ry = self.baseline(k) + 4
                if ry > v.bottom():
                    break
                if ry >= v.top():
                    p.drawLine(QPointF(r.left() + 12, ry + .5), QPointF(r.right() - 12, ry + .5))
                k += 1
        dragging = self.drag and self.drag["moving"]
        asc = self.fm.ascent()
        for t, k, lines in self.rows:
            if self.book.todo_flash == t["id"]:            # just picked in Find
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(T.select, 200))
                p.drawRoundedRect(QRectF(self.M + 12, self.row_top(k) + 3, right - self.M - 16, len(lines) * L - 4), 5, 5)
            got = bool(t.get("got"))
            moving = dragging and self.drag["t"] is t
            paint_checkbox(p, T, self.box_rect(k), got, t["id"])
            if self.editing and self.editing[0] is t:
                continue
            p.setFont(f.hand)
            for j, line in enumerate(lines):
                by = self.baseline(k + j)
                p.setPen(T.faint if moving else T.pencil if got else T.ink)
                p.drawText(QPointF(self.tx, by), line)
                if got:
                    pen = QPen(qc(T.ink, 210), 1.6)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    p.setPen(pen)
                    lw = self.fm.horizontalAdvance(line)
                    p.drawLine(QPointF(self.tx - 3, by - asc * .3 + 1), QPointF(self.tx + lw + 4, by - asc * .34 - 1))
            if self.hover and self.hover[1] is t and not dragging:
                p.setPen(T.red if self.hover[0] == "del" else T.faint)
                p.drawText(QPointF(right - 36, self.baseline(k)), "×")
        p.setFont(f.hand)
        p.setPen(T.pencil)
        p.drawText(QPointF(self.M + 19, self.baseline(self.new_k)), "+")
        p.setFont(f.hand_small)
        for kind, on, rect, label in (("archive", self.got, self.archive_rect(), "archive ticked"),
                                      ("clear", self.got, self.clear_rect(), "clear ticked"),
                                      ("past", self.past_on(), self.past_rect(), "past lists ›")):
            if on:
                p.setPen(shade(T.red, .75) if self.hover and self.hover[0] == kind else qc(T.red, 200))
                p.drawText(QPointF(rect.left() + 2, rect.top() + self.app.line_h * .7), label)
        index = self.drop[1] if dragging and self.drop and self.drop[0] == "shop" else self.ext[1] if self.ext else None
        if index is not None:                              # where it'll go: a red line between items
            moving = self.drag["t"] if dragging else self.ext[0]
            mine = [(t, k) for t, k, _ in self.rows if t is not moving]
            ly = self.row_top(mine[index][1] if index < len(mine) else self.new_k) + 2
            pen = QPen(T.red, 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(self.M + 14, ly), QPointF(right - 8, ly))
        p.restore()
        if self.max_scroll > 0:                            # more below (or above)
            for edge, more in ((v.top(), self.scroll > 0), (v.bottom(), self.scroll < self.max_scroll)):
                if more:
                    p.setPen(T.pencil)
                    p.setFont(f.hand_small)
                    p.drawText(QPointF(right - 40, edge + (14 if edge == v.top() else -4)), "⋯")
        if dragging and self.drag_pos is not None and self.drop and self.drop[0] == "shop":
            self.paint_ghost(p, self.drag_pos, self.drag["t"])

    def paint_ghost(self, p, pos, t):
        T, f = self.app.T, self.app.fonts
        text = self.fm.elidedText(t["text"], Qt.TextElideMode.ElideRight, 150)
        r = QRectF(pos.x() + 14, pos.y() + 6, self.fm.horizontalAdvance(text) + 16, self.fm.height() + 6)
        p.setPen(QPen(qc(T.ink, 60), 1))
        p.setBrush(qc(T.paper_light, 235))
        p.drawRoundedRect(r, 5, 5)
        p.setFont(f.hand)
        p.setPen(T.ink)
        p.drawText(QPointF(r.left() + 8, r.top() + 3 + self.fm.ascent()), text)

    # -- using it
    def set_scroll(self, v):
        self.scroll = max(0.0, min(self.max_scroll, v))
        self.place()
        self.update()

    def wheelEvent(self, e):
        if self.max_scroll > 0 and self.state == "out":
            self.set_scroll(self.scroll - e.angleDelta().y() / 120 * self.app.line_h)

    def scroll_to(self, t):
        row = next((r for r in self.rows if r[0] is t), None)
        if row:
            v = self.view()
            self.set_scroll(self.scroll + self.row_top(row[1]) - (v.top() + v.height() / 3))

    def page_drop(self, pos):
        """The To-Do page under a point of this note (dragging an item off it), and where on it it'd go."""
        c = self.book.left.content
        if not isinstance(c, TodoContent):
            return None, None
        at = self.book.left.mapFrom(self.book, self.to_book(pos).toPoint())
        if not self.book.left.rect().contains(at):
            return c, None
        return c, c.drop_at(QPointF(at))

    def mousePressEvent(self, e):
        if self.state != "out" or self.anim.state() == QAbstractAnimation.State.Running and self.anim.endValue() < 2:
            if e.button() == Qt.MouseButton.LeftButton and self.state == "peek":
                self.pull_out()                            # click the bit that's showing: out it comes
            return
        if e.button() == Qt.MouseButton.RightButton:
            return
        hit = self.hit(e.position())
        if not hit:
            return
        kind, t = hit
        if kind == "tuck":
            self.tuck_away()
        elif kind == "box":
            self.book.tick(t, [r[0] for r in self.rows])
        elif kind == "del":
            self.book.delete_todo(t)
        elif kind == "archive":
            self.book.archive_shopping()
        elif kind == "past":
            self.book.show_shop_archive(True)
        elif kind == "clear":
            self.book.clear_shopping()
        elif kind == "text":
            row = next(r for r in self.rows if r[0] is t)
            self.drag = {"t": t, "k": row[1], "start": e.position(), "moving": False}

    def mouseMoveEvent(self, e):
        pos = e.position()
        d = self.drag
        if d is not None and e.buttons() & Qt.MouseButton.LeftButton:
            if not d["moving"] and (pos - d["start"]).manhattanLength() > 8:
                d["moving"] = True
            if d["moving"]:
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self.drag_pos = pos
                c, drop = self.page_drop(pos)
                if self.over(pos) or drop is None:
                    self.drop = ("shop", self.index_at(pos.y(), d["t"]))
                    if c is not None:
                        c.show_drop(None)
                else:
                    self.drop = drop
                    c.show_drop(d["t"], drop, QPointF(self.book.left.mapFrom(self.book, self.to_book(pos).toPoint())))
                self.update()
            return
        if self.state != "out":
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            return
        hit = self.hit(pos)
        hover = (hit[0], hit[1]) if hit else None
        if hover != self.hover:
            self.hover = hover
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if hit and hit[0] in ("box", "del", "clear", "archive", "tuck", "past")
                       else Qt.CursorShape.IBeamCursor if hit else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, e):
        d, self.drag = self.drag, None
        if d is None:
            return
        drop, self.drop, self.drag_pos = self.drop, None, None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        c, _ = self.page_drop(e.position())
        if c is not None:
            c.show_drop(None)
        if not d["moving"]:
            self.start_edit(d["t"], d["k"])
        elif drop:
            self.book.move_todo(d["t"], *drop)
        else:
            self.update()

    def contextMenuEvent(self, e):
        if self.state != "out":
            return
        hit = self.hit(e.pos().toPointF())
        if hit and hit[0] in ("box", "text", "del"):
            t = hit[1]
            row = next(r for r in self.rows if r[0] is t)
            todo_menu(self, t, lambda: self.start_edit(t, row[1]), e)

    def leaveEvent(self, e):
        if self.hover:
            self.hover = None
            self.update()

    def show_drop(self, t, index=None):
        """A task from the To-Do page being dragged over this note (t None: not any more)."""
        self.ext = (t, index) if t is not None and index is not None else None
        self.update()

    def start_edit(self, t, k):
        self.end_edit()                                    # (only ever one item being changed)

        def finish(keep=True):
            if self.editing and self.editing[1] is ed:
                self.end_edit(keep)
                QTimer.singleShot(0, lambda: self.book.render_spread(keep_scroll=True))   # (staying scrolled where it was)

        ed = PaperLineEdit(self, self.app, t["text"], on_escape=lambda: finish(False))
        ed.editingFinished.connect(finish)
        self.editing = (t, ed, k)
        self.place()
        ed.show()
        self.stage.setFocus()
        ed.setFocus()
        self.update()

    def end_edit(self, keep=True):
        """Done changing an item's words: keep them (or not), and the box goes for good."""
        if not self.editing:
            return
        t, ed, k = self.editing
        self.editing = None
        text = ed.text().strip()
        if keep and text and text != t["text"]:
            t["text"] = text
            self.app.schedule_save()
        ed.hide()
        ed.deleteLater()
        self.update()

    def focus(self):
        if self.entry is not None:
            self.pull_out()
            self.stage.setFocus()
            self.entry.setFocus()


class ConfirmBox(NotePaper, QDialog):
    """A question (or just a message) on a slip of the theme's note paper, with a little pop as it appears.
    Its buttons press in while held and act when let go; it's moved by its top, where the title is."""
    M, W, PAD = 18, 420, 30
    pressed = None          # the button being held down
    room = {}               # a longer label a button must have room for (e.g. "Copied"), so it doesn't change size

    def __init__(self, app, parent, title, text, yes, no):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setMouseTracking(True)
        self.setWindowTitle(title)
        self.app, self.title, self.text = app, title, text
        self.labels = {k: v for k, v in (("yes", yes), ("no", no)) if v}
        self.hover = None
        self.focus_key = "no"                      # the safe answer is the default
        flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        self.text_h = QFontMetricsF(app.fonts.hand).boundingRect(QRectF(0, 0, self.W - 2 * self.PAD, 4000), flags, text).height()
        self.body_top = 38 + QFontMetricsF(self.head_font()).height()
        self.H = int(self.body_top + self.text_h + 26 + 58 + self.extra_height())
        self.setFixedSize(self.W + 2 * self.M, self.H + 2 * self.M)
        host = (parent.book_frame() if hasattr(parent, "book_frame") else parent.frameGeometry()) \
            if parent and parent.isVisible() else \
            QGuiApplication.primaryScreen().availableGeometry()
        self.move(host.center() - self.rect().center())
        self.setWindowOpacity(0.0)
        self.fade = Glide(self, 140)
        self.fade.valueChanged.connect(self.setWindowOpacity)

    @classmethod
    def ask(cls, app, parent, title, text, yes="Yes", no="Cancel"):
        box = cls(app, parent, title, text, yes, no)
        return box.exec() == QDialog.DialogCode.Accepted

    @classmethod
    def tell(cls, app, parent, title, text, ok="OK"):
        cls(app, parent, title, text, None, ok).exec()

    def extra_height(self):
        return 0

    def paint_extra(self, p, r):
        pass

    def head_font(self):
        T = self.app.T
        head = QFont(self.app.fonts.head(T))
        head.setPointSizeF(head.pointSizeF() * (.8 if not T.cafe else .95))
        while QFontMetricsF(head).horizontalAdvance(self.title) > self.W - 2 * self.PAD and head.pointSizeF() > 10:
            head.setPointSizeF(head.pointSizeF() - .5)       # keep the heading inside the paper
        return head

    def showEvent(self, e):
        super().showEvent(e)
        self.app.sounds.play("pop")
        self.fade.start()
        QTimer.singleShot(400, lambda: self.setWindowOpacity(1.0))   # never left invisible, whatever opened it
        self.raise_()
        self.activateWindow()
        if IS_WIN:                                   # e.g. asked for from the browser: in front of it
            try:
                ctypes.windll.user32.SetForegroundWindow(int(self.winId()))
            except Exception:
                pass

    def paper(self):
        M = self.M
        return QRectF(M, M, self.W, self.H)

    def paper_seed(self):
        return "confirm"

    def buttons(self):
        r, T, f = self.paper(), self.app.T, self.app.fonts
        fm = QFontMetricsF(f.hand)
        out, x = [], r.right() - 24
        for key in [k for k in ("yes", "no") if k in self.labels]:   # right to left: the risky one at the far end
            w = max(fm.horizontalAdvance(t) for t in (self.labels[key], self.room.get(key, ""))) + 34
            out.append((key, QRectF(x - w, r.bottom() - 58, w, 34)))
            x -= w + 12
        return out

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(AA)
        T, f = self.app.T, self.app.fonts
        c = note_tint(T, NOTE_COLORS["Cream"])
        if T.torn:
            self.paint_rustic(p, T, c)
        elif T.cafe:
            self.paint_cafe(p, T, c)
        else:
            self.paint_classic(p, T, c)
        r = self.paper()
        pad = self.PAD
        head = self.head_font()
        p.setFont(head)
        p.setPen(T.ink)
        fm = QFontMetricsF(head)
        p.drawText(QPointF(r.left() + pad, r.top() + 30 + fm.ascent()), self.title)
        p.setFont(f.hand)
        p.setPen(qc(T.ink, 220))
        body = QRectF(r.left() + pad, r.top() + 38 + fm.height(), r.width() - 2 * pad, r.height())
        p.drawText(body, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, self.text)
        self.paint_extra(p, r)
        rad = 8 if T.cafe else 4
        for key, br in self.buttons():
            hot, down = self.hover == key, self.pressed == key   # (flat; held down, a shade darker)
            if key == "yes":                        # the destructive one, in the theme's red ink
                fill = shade(T.red, .74) if down else shade(T.red, .88) if hot else T.red
                p.setPen(QPen(shade(T.red, .7), 1))
                p.setBrush(fill)
                p.drawRoundedRect(br, rad, rad)
                p.setPen(QColor(T.paper_light))
            else:
                p.setPen(QPen(qc(T.ink, 150 if hot or down else 90), 1.2))
                p.setBrush(qc(T.ink, 45) if down else qc(T.ink, 22) if hot else Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(br, rad, rad)
                p.setPen(T.ink)
            if self.focus_key == key:               # which answer Enter picks
                pen = QPen(qc(T.ink, 120), 1)
                pen.setDashPattern([2, 2])
                p.setPen(pen)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(br.adjusted(-4, -4, 4, 4), 10 if T.cafe else 6, 10 if T.cafe else 6)
                p.setPen(QColor(T.paper_light) if key == "yes" else T.ink)
            p.drawText(br, CENTER, self.labels[key])
        p.end()

    def button_at(self, pos):
        return next((k for k, br in self.buttons() if br.contains(pos)), None)

    def mouseMoveEvent(self, e):
        key = self.button_at(e.position())
        if key != self.hover:
            self.hover = key
            self.update()
        self.setCursor(Qt.CursorShape.PointingHandCursor if key else Qt.CursorShape.ArrowCursor)

    def leaveEvent(self, e):
        self.hover = None
        self.update()

    def press_button(self, key):
        """A button let go of (or Enter): what it does."""
        if key == "yes":
            self.accept()
        elif key == "no":
            self.reject()

    def in_top(self, pos):
        """The strip along the top, with the title: where the box is dragged by."""
        r = self.paper()
        return r.top() <= pos.y() < r.top() + self.body_top and r.left() <= pos.x() <= r.right()

    def mousePressEvent(self, e):
        key = self.button_at(e.position())
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if key in dict(self.buttons()):
            self.pressed = key                      # pressed in now; it acts when it's let go of
            self.update()
        elif self.in_top(e.position()) and self.windowHandle():
            self.windowHandle().startSystemMove()

    def mouseReleaseEvent(self, e):
        key, self.pressed = self.pressed, None
        if key:
            self.update()
            if self.button_at(e.position()) == key:   # (let go somewhere else: it's not pressed after all)
                self.press_button(key)

    def flash(self, key):
        """A button pressed from the keyboard: it presses in for a moment, then acts."""
        self.pressed = key
        self.update()

        def act():
            if self.pressed == key:
                self.pressed = None
                self.update()
                self.press_button(key)
        QTimer.singleShot(110, act)

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.flash(self.focus_key)
        elif k in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_Left, Qt.Key.Key_Right):
            if "yes" in self.labels:
                self.focus_key = "yes" if self.focus_key == "no" else "no"
                self.update()
        elif k == Qt.Key.Key_Escape:
            self.reject()

    def focusNextPrevChild(self, nxt):
        return False                                # let Tab switch between the two answers


class PasswordMakerBox(ConfirmBox):
    """The password maker: a strong password or passphrase to paste anywhere. A password's length (1 to 128) and
    kinds of character, or a passphrase's number of words and what goes between them, are yours to choose,
    and kept for next time."""
    TAB_H, PW_H, INFO_H, LEN_H, OPT_H = 32, 112, 28, 44, 30

    def __init__(self, app, parent):
        super().__init__(app, parent, "Make a strong password",
                         "Copy it to paste anywhere. It's cleared from the clipboard after 30 seconds.", "Copy", "Close")
        self.opts = app.password_choices()
        self.focus_key = "yes"
        self.room = {"yes": "Copied"}
        self.setModal(False)                           # the journal stays usable while it's open
        self.dragging = False
        self.password = ""
        self.copies = 0
        self.view = SecretView(self, app)
        self.view.setGeometry(self.pw_rect().adjusted(12, 9, -12, -8).toRect())
        self.new_password()

    def extra_height(self):
        return self.TAB_H + self.PW_H + self.INFO_H + self.LEN_H + 3 * self.OPT_H + 6

    def phrase(self):
        return self.opts["kind"] == "passphrase"

    def new_password(self):
        self.password = make_secret(self.opts)
        if hasattr(self, "view"):
            self.view.show_password(self.password, self.phrase())
        self.app.keep_password_choices(self.opts)      # (kept as you go, for next time)
        self.update()

    # where things go
    def area(self):
        r = self.paper()
        return r.left() + self.PAD, r.top() + self.body_top + self.text_h + 8, r.width() - 2 * self.PAD

    def tab_rects(self):
        x, y, _ = self.area()
        fm = QFontMetricsF(self.app.fonts.hand)
        out = []
        for kind in ("password", "passphrase"):
            w = fm.horizontalAdvance(kind)
            out.append((kind, QRectF(x, y, w, self.TAB_H - 4)))
            x += w + 26
        return out

    def pw_rect(self):
        x, y, w = self.area()
        return QRectF(x, y + self.TAB_H, w, self.PW_H)

    def new_rect(self):
        x, y, w = self.area()
        tw = QFontMetricsF(self.app.fonts.hand_small).horizontalAdvance("make another")
        return QRectF(x + w - tw, y + self.TAB_H + self.PW_H + 1, tw, self.INFO_H)

    def len_top(self):
        return self.area()[1] + self.TAB_H + self.PW_H + self.INFO_H

    def span(self):
        """What the slider sets, and from what to what."""
        return ("words", PP_MIN, PP_MAX) if self.phrase() else ("length", 1, PW_MAX)

    def track(self):
        x, _, w = self.area()
        return QRectF(x + 70, self.len_top() + self.LEN_H / 2 - 1, w - 70 - 56, 2)

    def knob_x(self):
        key, lo, hi = self.span()
        t = self.track()
        return t.left() + (self.opts[key] - lo) / (hi - lo) * t.width()

    def opt_rects(self):
        """The choices under the slider: [(key, label, rect)]."""
        x, _, w = self.area()
        top = self.len_top() + self.LEN_H
        if self.phrase():
            fm = QFontMetricsF(self.app.fonts.hand_small)
            out = []
            for row, (kind, choices) in enumerate((("case", PP_CASES), ("sep", PP_SEPS))):
                cx = x + fm.horizontalAdvance("between words") + 14
                for val, label in choices:
                    cw = fm.horizontalAdvance(label) + 16
                    out.append((f"{kind}:{val}", label, QRectF(cx, top + row * self.OPT_H + 3, cw, self.OPT_H - 6)))
                    cx += cw + 5
            return out
        out = []
        for i, (key, label, _) in enumerate(PW_SETS):
            col, row = (i % 2, i // 2) if i < 4 else (0, 2)
            out.append(("opt:" + key, label,
                        QRectF(x + col * w / 2, top + row * self.OPT_H, w / 2 if i < 4 else w, self.OPT_H)))
        return out

    def hits(self):
        t = self.track()
        out = [("kind:" + k, r) for k, r in self.tab_rects()]
        out += [("new", self.new_rect()), ("track", QRectF(t.left() - 10, t.top() - 14, t.width() + 20, 30))]
        return out + [(key, r) for key, _, r in self.opt_rects()]

    def button_at(self, pos):
        return super().button_at(pos) or next((k for k, r in self.hits() if r.contains(pos)), None)

    # changing it
    def set_count(self, n):
        key, lo, hi = self.span()
        n = max(lo, min(hi, int(n)))
        if n != self.opts[key]:
            self.opts[key] = n
            self.new_password()

    def count_at(self, x):
        key, lo, hi = self.span()
        t = self.track()
        self.set_count(round(lo + (x - t.left()) / t.width() * (hi - lo)))

    def toggle(self, key):
        on = not self.opts[key]
        if not on and key in [k for k, _, _ in PW_SETS] and sum(bool(self.opts[k]) for k, _, _ in PW_SETS) == 1:
            QToolTip.showText(QCursor.pos(), "It needs at least one kind of character.", self)
            return
        self.opts[key] = on
        self.new_password()

    def pick(self, key):
        if key == "new":
            self.new_password()
        elif key.startswith("kind:"):
            if self.opts["kind"] != key[5:]:
                self.opts["kind"] = key[5:]
                self.new_password()
        elif key.startswith("opt:"):
            self.toggle(key[4:])
        elif key.startswith(("sep:", "case:")):
            kind, val = key.split(":", 1)
            self.opts[kind] = val
            self.new_password()

    def copy(self, text=None):
        """Copy it (or the part picked out), and stay open: the button says so for a moment."""
        self.app.copy_secret(text or self.password, "Password", tip=False)
        self.copies += 1
        self.labels["yes"] = "Copied"
        self.update()
        n = self.copies
        QTimer.singleShot(1800, lambda: self.copied_done(n))

    def copied_done(self, n):
        if n == self.copies:
            self.labels["yes"] = "Copy"
            self.update()

    def press_button(self, key):
        if key == "yes":
            self.copy()
        else:
            super().press_button(key)

    def mousePressEvent(self, e):
        key = self.button_at(e.position())
        if key == "track":
            self.dragging = True
            self.count_at(e.position().x())
        elif key and key not in ("yes", "no"):
            self.pick(key)
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.dragging:
            self.count_at(e.position().x())
            return
        super().mouseMoveEvent(e)

    def mouseDoubleClickEvent(self, e):
        key = self.button_at(e.position())
        if key and key not in ("yes", "no", "track"):
            self.pick(key)                           # two quick clicks: each one counts (two choices, or two new ones)

    def mouseReleaseEvent(self, e):
        self.dragging = False
        super().mouseReleaseEvent(e)

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        if d:
            self.set_count(self.opts[self.span()[0]] + (1 if d > 0 else -1))

    def keyPressEvent(self, e):
        k, n = e.key(), self.opts[self.span()[0]]
        if e.matches(QKeySequence.StandardKey.Copy):    # Ctrl+C: the part picked out, or all of it
            self.copy(self.view.selected())
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_Down, Qt.Key.Key_Minus):
            self.set_count(n - 1)
        elif k in (Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.set_count(n + 1)
        elif k in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
            self.set_count(n + (8 if k == Qt.Key.Key_PageUp else -8))
        else:
            super().keyPressEvent(e)

    @staticmethod
    def strength(bits):
        return "weak" if bits < 50 else "fair" if bits < 70 else "strong" if bits < 100 else "very strong"

    def paint_extra(self, p, r):
        T, f = self.app.T, self.app.fonts
        LEFT_MID = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        RIGHT_MID = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        # password or passphrase
        p.setFont(f.hand)
        for kind, tr in self.tab_rects():
            on, hot = self.opts["kind"] == kind, self.hover == "kind:" + kind
            p.setPen(T.ink if on else (qc(T.ink, 190) if hot else T.pencil))
            p.drawText(tr, LEFT_MID, kind)
            if on:
                p.setPen(QPen(T.red, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(tr.left(), tr.bottom() - 1), QPointF(tr.right(), tr.bottom() - 1))
        # the password itself, in letters that can't be mistaken for each other
        pr = self.pw_rect()
        p.setPen(QPen(qc(T.ink, 70), 1))
        p.setBrush(qc(QColor(T.paper_light), 200))
        p.drawRoundedRect(pr, 6, 6)
        nr = self.new_rect()
        p.setFont(f.hand_small)
        bits = secret_bits(self.opts)
        p.setPen(T.pencil)
        p.drawText(QRectF(pr.left(), nr.top(), nr.left() - pr.left() - 10, nr.height()), LEFT_MID,
                   f"{self.strength(bits)}: about {round(bits)} bits")
        p.setPen(shade(T.red, .75) if self.hover == "new" else T.red)
        p.drawText(nr, RIGHT_MID, "make another")
        # how long: a slider, and the number
        x, _, w = self.area()
        y = self.len_top()
        key, lo, hi = self.span()
        p.setPen(T.pencil)
        p.drawText(QRectF(x, y, 70, self.LEN_H), LEFT_MID, key)
        t = self.track()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(qc(T.ink, 45))
        p.drawRoundedRect(t, 1, 1)
        kx = self.knob_x()
        p.setBrush(T.red)
        p.drawRoundedRect(QRectF(t.left(), t.top(), kx - t.left(), t.height()), 1, 1)
        hot = self.dragging or self.hover == "track"
        p.setBrush(shade(T.red, .8) if hot else T.red)
        p.setPen(QPen(QColor(T.paper_light), 1.5))
        p.drawEllipse(QPointF(kx, t.center().y()), 8 if hot else 7, 8 if hot else 7)
        p.setFont(f.hand)
        p.setPen(T.ink)
        p.drawText(QRectF(t.right() + 12, y, x + w - t.right() - 12, self.LEN_H), RIGHT_MID, str(self.opts[key]))
        # the choices
        p.setFont(f.hand_small)
        if self.phrase():
            p.setPen(T.pencil)
            p.drawText(QRectF(x, y + self.LEN_H, 200, self.OPT_H), LEFT_MID, "case")
            p.drawText(QRectF(x, y + self.LEN_H + self.OPT_H, 200, self.OPT_H), LEFT_MID, "between words")
        for key, label, rr in self.opt_rects():
            hot = self.hover == key
            if key.startswith(("sep:", "case:")):
                kind, val = key.split(":", 1)
                on = self.opts[kind] == val
                p.setPen(QPen(T.red if on else qc(T.ink, 150 if hot else 90), 1.3 if on else 1))
                p.setBrush(qc(T.red, 30) if on else (qc(T.ink, 18) if hot else Qt.BrushStyle.NoBrush))
                p.drawRoundedRect(rr, 5, 5)
                p.setPen(T.ink if on else T.pencil)
                p.drawText(rr, CENTER, label)
                continue
            on = self.opts[key[4:]]
            b = QRectF(rr.left(), rr.center().y() - 8, 16, 16)
            p.setPen(QPen(qc(T.ink, 170 if hot else 120), 1.3))
            p.setBrush(qc(T.ink, 18) if hot else Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(b, 3, 3)
            if on:
                tick = QPainterPath(QPointF(b.left() + 3.5, b.center().y()))
                tick.lineTo(b.left() + 7, b.bottom() - 3.5)
                tick.lineTo(b.right() - 2.5, b.top() + 3)
                p.setPen(QPen(T.red, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(tick)
            p.setPen(T.ink if on else T.pencil)
            p.drawText(QRectF(b.right() + 9, rr.top(), rr.width() - 26, rr.height()), LEFT_MID, label)


class QrBox(ConfirmBox):
    """A box with a QR code for your phone to scan, under a few words."""
    W = 440

    def __init__(self, app, parent, title, words, text, no="Close"):
        self.qr = qr_matrix(text.encode("utf-8"))
        super().__init__(app, parent, title, words, None, no)

    def extra_height(self):
        return 250

    def paint_extra(self, p, r):
        n = len(self.qr) + 8                       # (with a quiet border)
        side = 232
        cell = side / n
        box = QRectF(r.center().x() - side / 2, r.top() + self.body_top + self.text_h + 14, side, side)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(box, 6, 6)
        p.setBrush(QColor("#111111"))
        for y, row in enumerate(self.qr):
            for x, v in enumerate(row):
                if v:
                    p.drawRect(QRectF(box.left() + (x + 4) * cell, box.top() + (y + 4) * cell, cell + .3, cell + .3))


class PairBox(QrBox):
    """Pairing a phone: a QR code for the My Journal app on it to scan."""

    def __init__(self, app, parent, text):
        self.paired_name = None
        super().__init__(app, parent, "Pair your phone",
                         "In the My Journal app on your phone, tap Pair with your PC and scan this. "
                         "Your phone needs to be on the same Wi-Fi as this PC. (No app on it yet? Close this and "
                         "choose get the phone app.)", text, "Cancel")

    def paired(self, name):
        self.paired_name = name
        self.accept()


class ChoiceBox(ConfirmBox):
    """A question with a few answers: a button for each (wrapping onto more rows if need be), and Close."""
    ROW = 46

    def __init__(self, app, parent, title, text, choices, no="Close"):
        super().__init__(app, parent, title, text, None, no)
        self.choices = [k for k, _ in choices]
        self.labels = dict(choices, no=no)
        self.choice = None
        self.focus_key = self.choices[0] if self.choices else "no"
        self.rows = self.layout_choices()
        self.H += len({round(r.top()) for r in self.rows.values()}) * self.ROW
        self.setFixedSize(self.W + 2 * self.M, self.H + 2 * self.M)
        host = (parent.book_frame() if hasattr(parent, "book_frame") else parent.frameGeometry()) \
            if parent and parent.isVisible() else QGuiApplication.primaryScreen().availableGeometry()
        self.move(host.center() - self.rect().center())

    def layout_choices(self):
        """Where each answer's button goes, under the words: left to right, onto a new row when full."""
        fm = QFontMetricsF(self.app.fonts.hand)
        left, right = self.M + self.PAD, self.M + self.W - self.PAD
        x, y, out = left, self.M + self.body_top + self.text_h + 22, {}
        for key in self.choices:
            w = fm.horizontalAdvance(self.labels[key]) + 34
            if x > left and x + w > right:
                x, y = left, y + self.ROW
            out[key] = QRectF(x, y, w, 34)
            x += w + 12
        return out

    def buttons(self):
        rows = getattr(self, "rows", {})
        return list(rows.items()) + [b for b in super().buttons() if b[0] == "no"]

    def pick(self, key):
        if key in self.choices:
            self.choice = key
            self.accept()
        elif key == "no":
            self.reject()

    def press_button(self, key):
        self.pick(key)

    def keyPressEvent(self, e):
        k = e.key()
        order = self.choices + ["no"]
        if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.flash(self.focus_key)
        elif k in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_Left, Qt.Key.Key_Right):
            step = -1 if k in (Qt.Key.Key_Backtab, Qt.Key.Key_Left) else 1
            self.focus_key = order[(order.index(self.focus_key) + step) % len(order)]
            self.update()
        elif k == Qt.Key.Key_Escape:
            self.reject()


def paper_menu(app, parent):
    """A right-click menu drawn like the journal's paper."""
    T, m = app.T, QMenu(parent)
    m.setFont(app.fonts.hand)
    m.setStyleSheet(
        f"QMenu {{ background: {T.paper_light.name()}; color: {T.ink.name()};"
        f" border: 1px solid {qc(T.ink, 90).name(QColor.NameFormat.HexArgb)}; border-radius: 4px; padding: 4px; }}"
        f" QMenu::item {{ padding: 4px 22px 4px 22px; border-radius: 3px; }}"
        f" QMenu::item:selected {{ background: {T.select.name()}; color: {T.ink.name()}; }}"
        f" QMenu::item:disabled {{ color: {T.pencil.name()}; }}"
        f" QMenu::separator {{ height: 1px; background: {qc(T.ink, 50).name(QColor.NameFormat.HexArgb)}; margin: 4px 8px; }}"
        f" QMenu::indicator {{ width: 12px; left: 6px; }}")
    return m


class PasswordBox(ConfirmBox):
    """A ConfirmBox with password boxes written onto the paper. check(values) returns a problem to
    show, or None to close; the box stays open until the answer is right or it's cancelled."""
    ROW = 46

    def __init__(self, app, parent, title, text, fields, check, yes, no="Cancel"):
        self.n_fields = len(fields)
        super().__init__(app, parent, title, text, yes, no)
        self.check, self.error, self.values = check, "", None
        self.focus_key = "yes"                     # Enter goes ahead once you've typed it
        self.fields = []
        for hint in fields:
            ed = PaperLineEdit(self, app, placeholder=hint)
            ed.setEchoMode(QLineEdit.EchoMode.Password)
            ed.textEdited.connect(self.clear_error)
            self.fields.append(ed)
        r = self.paper()
        for i, ed in enumerate(self.fields):
            ed.place(r.left() + self.PAD, self.field_baseline(i), r.width() - 2 * self.PAD)

    @classmethod
    def get(cls, app, parent, title, text, fields, check, yes="OK", no="Cancel"):
        box = cls(app, parent, title, text, fields, check, yes, no)
        return box.values if box.exec() == QDialog.DialogCode.Accepted else None

    def extra_height(self):
        return self.n_fields * self.ROW + 22

    def field_baseline(self, i):
        return self.paper().top() + self.body_top + self.text_h + 34 + i * self.ROW

    def paint_extra(self, p, r):
        T, f = self.app.T, self.app.fonts
        for i, ed in enumerate(self.fields):
            y = self.field_baseline(i) + 7
            p.setPen(QPen(qc(T.ink, 170 if ed.hasFocus() else 90), 1))
            p.drawLine(QPointF(r.left() + self.PAD, y), QPointF(r.right() - self.PAD, y))
        if self.error:
            p.setFont(f.hand_small)
            p.setPen(T.red)
            p.drawText(QPointF(r.left() + self.PAD, self.field_baseline(self.n_fields - 1) + 32), self.error)
            p.setFont(f.hand)                        # (the buttons come next, in their own size)

    def clear_error(self):
        if self.error:
            self.error = ""
            self.update()

    def showEvent(self, e):
        super().showEvent(e)
        self.fields[0].setFocus()

    def try_accept(self):
        values = [ed.text() for ed in self.fields]
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            problem = self.check(values)
        finally:
            QApplication.restoreOverrideCursor()
        if problem:
            self.error = problem
            self.fields[0].setFocus()
            self.fields[0].selectAll()
            self.update()
            return
        self.values = values
        self.accept()

    def press_button(self, key):
        if key == "yes":
            self.try_accept()
        else:
            super().press_button(key)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.flash("yes")
        elif e.key() == Qt.Key.Key_Escape:
            self.reject()

    def focusNextPrevChild(self, nxt):
        ok = QDialog.focusNextPrevChild(self, nxt)  # Tab moves between the password boxes
        self.update()
        return ok


class PinBox(PasswordBox):
    """Asks for your 4-digit PIN: it's checked as soon as the last digit's in. check(pin) gives None if it's right, how
    many seconds there are to wait after too many wrong ones, or what to say."""
    SLOT, GAP = 34, 20

    def __init__(self, app, parent, title, text, check, yes, no="Cancel"):
        self.waiting = QTimer()                      # counting down, after too many wrong ones
        super().__init__(app, parent, title, text, [""], self.answer, yes, no)
        self.right = check
        self.digits = self.fields[0]                 # what's typed: drawn as dots, a line under each
        self.digits.setMaxLength(4)
        self.digits.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.digits.setInputMethodHints(Qt.InputMethodHint.ImhDigitsOnly | Qt.InputMethodHint.ImhSensitiveData)
        self.digits.setStyleSheet("QLineEdit { background: transparent; border: none; color: transparent;"
                                  " selection-background-color: transparent; selection-color: transparent; }")
        first, last = self.slot(0), self.slot(3)
        self.digits.setGeometry(QRectF(first.left() - 8, first.top(), last.right() - first.left() + 16, first.height()).toRect())
        self.digits.textEdited.connect(self.typed)
        self.waiting.setInterval(250)
        self.waiting.timeout.connect(self.wait)
        self.wait()

    @classmethod
    def get(cls, app, parent, title, text, check, yes="OK", no="Cancel"):
        box = cls(app, parent, title, text, check, yes, no)
        return box.values if box.exec() == QDialog.DialogCode.Accepted else None

    def slot(self, i):
        """Where the i-th digit goes."""
        w = 4 * self.SLOT + 3 * self.GAP
        x = self.paper().center().x() - w / 2 + i * (self.SLOT + self.GAP)
        return QRectF(x, self.field_baseline(0) - 24, self.SLOT, 30)

    def wait(self):
        """Too many wrong ones: nothing can be typed until the time's up."""
        left = self.app.wrong_pins.wait()
        if left:
            self.error = WrongPins.says(left)
            self.digits.setEnabled(False)
            self.waiting.start()
        elif self.waiting.isActive():
            self.waiting.stop()
            self.error = ""
            self.digits.setEnabled(True)
            self.digits.setFocus()
        self.update()

    def typed(self, text):
        clean = re.sub("[^0-9]", "", text)
        if clean != text:
            self.digits.setText(clean)
        self.update()
        if is_pin(clean):
            QTimer.singleShot(90, self.all_in)       # (once the last dot's been drawn)

    def all_in(self):
        if self.isVisible() and self.values is None and is_pin(self.digits.text()):
            self.try_accept()

    def answer(self, v):
        if self.waiting.isActive():
            return self.error
        if not is_pin(v[0]):
            return self.error or "Your PIN is four digits."
        why = self.right(v[0])
        if why is False:
            return "That isn't your PIN."
        return WrongPins.says(why) if isinstance(why, int) else why

    def try_accept(self):
        super().try_accept()
        if self.values is None:
            self.digits.clear()
            self.wait()

    def paint_extra(self, p, r):
        T, f = self.app.T, self.app.fonts
        n, off = len(self.digits.text()), self.waiting.isActive()
        for i in range(4):
            s = self.slot(i)
            p.setPen(QPen(qc(T.ink, 45 if off else 190 if i == n and self.digits.hasFocus() else 90), 1.6))
            p.drawLine(QPointF(s.left(), s.bottom()), QPointF(s.right(), s.bottom()))
            if i < n:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(T.ink)
                p.drawEllipse(s.center() + QPointF(0, 1), 5.5, 5.5)
        if self.error:
            p.setFont(f.hand_small)
            p.setPen(T.red)
            p.drawText(QPointF(r.left() + self.PAD, self.field_baseline(0) + 32), self.error)
            p.setFont(f.hand)


class ChooseBox(PasswordBox):
    """Choosing what your journal opens with: a password, or a 4-digit PIN, typed twice. If it's being changed (now: the
    "password" or "PIN" it has), that one's typed first; check(secret) says if it's right, as a PinBox's does."""
    TABS_H = 40

    def __init__(self, app, parent, title, text, yes, pin=False, now="", check=None):
        self.now, self.first, self.pin, self.back_to = now, 1 if now else 0, None, 0
        super().__init__(app, parent, title, text, ([f"your {now} now"] if now else []) + ["", ""], self.right, yes)
        self.is_it = check
        for ed in self.fields:
            ed.textEdited.connect(lambda text, ed=ed: self.typed(ed, text))
        if now == "PIN":
            self.fields[0].setMaxLength(4)
        self.turn(pin)

    # the two of them, above the lines for the new one
    def extra_height(self):
        return super().extra_height() + self.TABS_H

    def field_baseline(self, i):
        return super().field_baseline(i) + (self.TABS_H if i >= self.first else 0)

    def tab_rects(self):
        fm, x, y = QFontMetricsF(self.app.fonts.hand), self.paper().left() + self.PAD, self.field_baseline(self.first) - 60
        out = []
        for pin, name in ((False, "a password"), (True, "a 4-digit PIN")):
            w = fm.horizontalAdvance(name)
            out.append((pin, name, QRectF(x, y, w, 28)))
            x += w + 26
        return out

    def turn(self, pin):
        """A password, or a PIN."""
        if pin == self.pin:
            return
        self.pin, self.error = pin, ""
        for ed, hint in zip(self.fields[-2:], ("four digits", "the same four again") if pin else
                            ("a new password" if self.now else "password", "the same password again")):
            ed.clear()
            ed.setMaxLength(4 if pin else 32767)
            ed.setPlaceholderText(hint)
        if self.isVisible():
            self.fields[0 if self.now and not self.fields[0].text() else self.first].setFocus()
        self.update()

    def digits_only(self, ed):
        return self.pin if ed in self.fields[-2:] else self.now == "PIN"

    def typed(self, ed, text):
        if not self.digits_only(ed):
            return
        clean = re.sub("[^0-9]", "", text)
        if clean != text:
            ed.setText(clean)
        if is_pin(clean) and ed is not self.fields[-1]:      # (four digits in: on to the next line)
            self.fields[self.fields.index(ed) + 1].setFocus()
            self.update()

    def right(self, v):
        self.back_to = 0
        if self.now:
            why = self.is_it(v[0])
            if why is False:
                return f"That isn't your {'PIN' if self.now == 'PIN' else 'password'}."
            if why is not None:
                return WrongPins.says(why) if isinstance(why, int) else why
        self.back_to = self.first
        new, again = v[-2:]
        if self.pin:
            if not is_pin(new):
                return "A PIN is four digits."
            if new != again:
                return "Those two PINs don't match."
        else:
            if is_pin(new):
                return "For a 4-digit PIN, choose it above."
            if len(new) < 6:
                return "Use at least 6 characters" + (" for the new one." if self.now else ".")
            if new != again:
                return "The new passwords don't match." if self.now else "Those two passwords don't match."
        if self.now and new == v[0]:
            return "That's the same as the one you have now."

    def try_accept(self):
        super().try_accept()
        if self.values is None:                      # back to the line it's about
            for ed in self.fields[self.back_to:] if self.digits_only(self.fields[self.back_to]) else []:
                ed.clear()
            self.fields[self.back_to].setFocus()
            self.fields[self.back_to].selectAll()
            self.update()

    def button_at(self, pos):
        return next((f"tab {name}" for _, name, r in self.tab_rects() if r.adjusted(-6, -4, 6, 4).contains(pos)), None) or \
            super().button_at(pos)

    def mousePressEvent(self, e):
        for pin, name, _ in self.tab_rects():
            if e.button() == Qt.MouseButton.LeftButton and self.button_at(e.position()) == f"tab {name}":
                self.turn(pin)
                return
        super().mousePressEvent(e)

    def paint_extra(self, p, r):
        super().paint_extra(p, r)
        T = self.app.T
        p.setFont(self.app.fonts.hand)
        for pin, name, tr in self.tab_rects():
            on = pin == self.pin
            p.setPen(T.ink if on else (qc(T.ink, 190) if self.hover == f"tab {name}" else T.pencil))
            p.drawText(tr, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), name)
            if on:
                p.setPen(QPen(T.red, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(tr.left(), tr.bottom()), QPointF(tr.right(), tr.bottom()))

    @classmethod
    def choose(cls, app, parent, title, text, yes, **k):
        box = cls(app, parent, title, text, yes, **k)
        return box.values if box.exec() == QDialog.DialogCode.Accepted else None


# ---------------------------------------------------------------- sounds

class FindBox(ConfirmBox):
    """Find in your journal: words, a time, a date or a page; pick a result to turn to it."""
    W, ROWS, ROW_H = 560, 7, 50

    TITLE = "Find in your journal"
    BLURB = "Words, a time (9pm, 21:30, morning), a date (14 Dec, yesterday) or a page (page 12)."
    EMPTY = "nothing written yet"

    def find(self, text):
        return search_journal(self.app, text)

    def __init__(self, app, parent):
        super().__init__(app, parent, self.TITLE, self.BLURB, None, "Close")
        self.field = PaperLineEdit(self, app, placeholder="search…")
        self.field.installEventFilter(self)
        self.field.textChanged.connect(self.search)
        r = self.paper()
        self.field.place(r.left() + self.PAD + 22, self.field_baseline(), r.width() - 2 * self.PAD - 22)
        self.results, self.sel, self.top, self.row_hover, self.chosen = [], 0, 0, None, None
        self.search("")

    def extra_height(self):
        return 52 + self.ROWS * self.ROW_H

    def field_baseline(self):
        return self.paper().top() + self.body_top + self.text_h + 30

    def row_rect(self, i):
        r = self.paper()
        return QRectF(r.left() + self.PAD - 10, self.field_baseline() + 20 + i * self.ROW_H,
                      r.width() - 2 * self.PAD + 20, self.ROW_H - 4)

    def search(self, text):
        self.results = self.find(text)
        self.sel = next((i for i, x in enumerate(self.results) if x["kind"] != "none"), 0)
        self.top = 0
        self.update()

    def row_at(self, pos):
        for i in range(self.ROWS):
            if self.top + i < len(self.results) and self.row_rect(i).contains(pos):
                return self.top + i
        return None

    def choose(self, i):
        if 0 <= i < len(self.results) and self.results[i]["kind"] != "none":
            self.chosen = self.results[i]
            self.accept()

    def move_sel(self, step):
        if not self.results:
            return
        self.sel = max(0, min(len(self.results) - 1, self.sel + step))
        if self.sel < self.top:
            self.top = self.sel
        elif self.sel >= self.top + self.ROWS:
            self.top = self.sel - self.ROWS + 1
        self.update()

    def eventFilter(self, obj, e):
        if obj is self.field and e.type() == QEvent.Type.KeyPress:
            k = e.key()
            if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                self.move_sel(1 if k == Qt.Key.Key_Down else -1)
                return True
            if k in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                self.move_sel(self.ROWS if k == Qt.Key.Key_PageDown else -self.ROWS)
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.choose(self.sel)
                return True
            if k == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, e)

    def showEvent(self, e):
        super().showEvent(e)
        self.field.setFocus()

    def wheelEvent(self, e):
        step = -1 if e.angleDelta().y() > 0 else 1
        self.top = max(0, min(max(0, len(self.results) - self.ROWS), self.top + step))
        self.update()

    def mousePressEvent(self, e):
        i = self.row_at(e.position())
        if i is not None and e.button() == Qt.MouseButton.LeftButton:
            self.choose(i)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        i = self.row_at(e.position())
        if i != self.row_hover:
            self.row_hover = i
            self.update()
        if i is not None and self.results[i]["kind"] != "none":
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            return
        super().mouseMoveEvent(e)

    def paint_extra(self, p, r):
        T, f = self.app.T, self.app.fonts
        y = self.field_baseline()
        p.setPen(QPen(T.pencil, 1.6))                 # the magnifying glass, and the line you type on
        p.setBrush(Qt.BrushStyle.NoBrush)
        x0 = r.left() + self.PAD
        p.drawEllipse(QPointF(x0 + 7, y - 8), 6, 6)
        p.drawLine(QPointF(x0 + 11.5, y - 3.5), QPointF(x0 + 16, y + 1))
        p.setPen(QPen(qc(T.ink, 170 if self.field.hasFocus() else 90), 1))
        p.drawLine(QPointF(x0, y + 7), QPointF(r.right() - self.PAD, y + 7))
        fm, sfm = QFontMetricsF(f.hand), QFontMetricsF(f.hand_small)
        if not self.results:
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(self.row_rect(0).adjusted(10, 0, 0, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       "nothing found" if self.field.text().strip() else self.EMPTY)
        for i in range(self.ROWS):
            n = self.top + i
            if n >= len(self.results):
                break
            res, rr = self.results[n], self.row_rect(i)
            dead = res["kind"] == "none"
            if not dead and (n == self.sel or n == self.row_hover):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(qc(T.select, 160 if n == self.sel else 80))
                p.drawRoundedRect(rr, 5, 5)
            p.save()
            p.setClipRect(rr.adjusted(0, 0, -4, 0))
            x, y1, y2 = rr.left() + 10, rr.top() + 20, rr.top() + 41
            info = res["info"]
            iw = sfm.horizontalAdvance(info)
            p.setFont(f.hand)
            p.setPen(T.pencil if dead else T.red if res["kind"] == "go" else T.ink)
            p.drawText(QPointF(x, y1), fm.elidedText(res["title"], Qt.TextElideMode.ElideRight, rr.width() - iw - 34))
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            p.drawText(QPointF(rr.right() - 10 - iw, y1), info)
            pre, hit, post = res["snip"]
            for part, color in ((pre, T.pencil), (hit, T.red), (post, T.pencil)):
                if part:
                    p.setPen(color)
                    p.drawText(QPointF(x, y2), part)
                    x += sfm.horizontalAdvance(part)
            p.restore()
        more = len(self.results) - self.ROWS
        if more > 0:
            p.setFont(f.hand_small)
            p.setPen(T.pencil)
            shown = f"{self.top + 1}–{min(len(self.results), self.top + self.ROWS)} of {len(self.results)}, scroll for more"
            p.drawText(QPointF(r.left() + self.PAD, r.bottom() - 36), shown)


class TodoFindBox(FindBox):
    """Find a task: to do, crossed off or archived. Or something on a shopping list, past ones too."""
    TITLE = "Find a task"
    BLURB = ("Words from a task, or when it was done (yesterday, 14 Dec). Finds crossed-off and archived ones too, "
             "and what's on your shopping lists, past ones too.")
    EMPTY = "no tasks yet"

    def find(self, text):
        return search_todos(self.app, text)


class NameBox(PasswordBox):
    """One line to type a name into (a new group's), letters showing."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for ed in self.fields:
            ed.setEchoMode(QLineEdit.EchoMode.Normal)

    @classmethod
    def ask(cls, app, parent, title, text, hint, yes, start=""):
        def check(values):
            return None if values[0].strip() else "Type a name first."
        box = cls(app, parent, title, text, [hint], check, yes)
        box.fields[0].setText(start)
        box.fields[0].selectAll()
        return box.values[0].strip() if box.exec() == QDialog.DialogCode.Accepted else None

class IdleWatch(QObject):
    """Notes when you last typed, clicked, scrolled or moved the mouse anywhere in the app (for the idle lock)."""
    INPUT = {QEvent.Type.KeyPress, QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove, QEvent.Type.Wheel,
             QEvent.Type.TouchBegin}

    def __init__(self, app):
        super().__init__()
        self.app = app

    def eventFilter(self, obj, e):
        if e.type() in self.INPUT:
            self.app.last_input = time.monotonic()
        return False


class Sounds(QObject):
    """Key sounds for typing anywhere in the app, and the swish of a turning page."""
    COPIES = 3            # the same sound can overlap itself when you type fast

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.effects = {}
        self.turn = 0
        self.last = 0.0
        if QSoundEffect is None:
            return
        folder = os.path.join(RES_DIR, "sounds")          # keystrokes cut from a real typing recording
        files = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        for kind in ("key", "space", "enter", "page", "pop", "slip", "scribble"):
            for name in files:
                if not (name.startswith(kind) and name.endswith(".wav")):
                    continue
                path = os.path.join(folder, name)
                for _ in range(self.COPIES):
                    fx = QSoundEffect(self)
                    fx.setSource(QUrl.fromLocalFile(path))
                    self.effects.setdefault(kind, []).append(fx)

    def play(self, kind, preview=False):
        pool = self.effects.get(kind)
        if not pool:
            return
        if kind in ("page", "slip"):
            if not (preview or self.app.settings.get("page_sound", True)):
                return
        elif kind in ("pop", "scribble"):           # quiet only when every sound is switched off
            if not (self.app.settings.get("page_sound", True) or self.app.settings.get("typing_sounds", True)):
                return
        else:
            if not (preview or self.app.settings.get("typing_sounds", True)):
                return
            now = time.monotonic()
            if now - self.last < .018:
                return
            self.last = now
        free = [fx for fx in pool if not fx.isPlaying()] or pool
        fx = random.choice(free)
        loud = {"page": .55, "pop": .7, "slip": .36, "scribble": random.uniform(.27, .32)}.get(kind) or random.uniform(.6, .8)
        st = self.app.settings
        if kind in ("page", "slip"):
            vol = volume_of(st, "page_volume")
        elif kind in ("pop", "scribble"):            # a sticky note, a tick: as loud as the page turn, if that's on
            vol = volume_of(st, "page_volume" if st.get("page_sound", True) else "typing_volume")
        else:
            vol = volume_of(st, "typing_volume")
        fx.setVolume(vol * loud)
        fx.play()

    def eventFilter(self, obj, e):
        if (e.type() == QEvent.Type.KeyPress
                and isinstance(obj, (QTextEdit, QPlainTextEdit, QLineEdit)) and not obj.isReadOnly()):
            key = e.key()
            ctrl = e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.play("enter")
            elif key == Qt.Key.Key_Space:
                self.play("space")
            elif key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete) or (e.text() and e.text().isprintable() and not ctrl):
                self.play("key")
        return False


# ---------------------------------------------------------------- the app
def make_icon(size=64, image=False):
    """The app icon: a rustic leather journal, stitched, with a strap closed by a brass stud, its pages showing
    at the edge and a red ribbon at its foot. Drawn at the size asked for, so it stays sharp at any size."""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHints(AA)
    p.scale(size / 64, size / 64)
    fine = size >= 40                       # stitching, grain and tooling only where they can be seen
    hair = 64 / size                        # one device pixel, in icon units
    ink = QColor("#2b160c")

    # the pages, peeking out at the fore-edge and the foot
    pages = QRectF(10, 6.5, 48.5, 52)
    g = QLinearGradient(0, 6, 0, 59)
    g.setColorAt(0, QColor("#f6ecd2")); g.setColorAt(1, QColor("#dcc79c"))
    p.setPen(QPen(ink, max(1.0, hair)))
    p.setBrush(g)
    p.drawRoundedRect(pages, 3, 3)
    if fine:
        p.setPen(QPen(QColor(150, 115, 70, 150), hair * .8))
        for i in range(9):
            y = 10 + i * 5.2
            p.drawLine(QPointF(53.6, y), QPointF(57.8, y))

    # the red ribbon, hanging from the foot
    p.setPen(QPen(QColor("#4a0d12"), max(.8, hair * .9)))
    p.setBrush(QColor("#b0202c"))
    p.drawPolygon(QPolygonF([QPointF(21, 52), QPointF(27, 52), QPointF(27, 63.2), QPointF(24, 60.4), QPointF(21, 63.2)]))

    # the cover: chestnut leather, lit from the top left
    cover = QRectF(4, 4, 49.5, 52.5)
    path = QPainterPath(); path.addRoundedRect(cover, 4.5, 4.5)
    g = QRadialGradient(QPointF(24, 18), 46)
    g.setColorAt(0, QColor("#b06a3b")); g.setColorAt(.55, QColor("#8a4a26")); g.setColorAt(1, QColor("#5a2b14"))
    p.setPen(QPen(ink, max(1.1, hair * 1.1)))
    p.setBrush(g)
    p.drawPath(path)
    p.save(); p.setClipPath(path)
    if fine:                                 # the leather's grain: a scatter of tiny dark and light flecks
        rnd = random.Random(7)
        p.setPen(Qt.PenStyle.NoPen)
        for _ in range(900):
            x, y = rnd.uniform(4, 54), rnd.uniform(4, 57)
            dark = rnd.random() < .6
            p.setBrush(QColor(40, 18, 6, rnd.randint(18, 45)) if dark else QColor(255, 220, 170, rnd.randint(10, 26)))
            r = rnd.uniform(.25, .7)
            p.drawEllipse(QPointF(x, y), r, r * rnd.uniform(.5, 1))
        # scuffs: worn, lighter patches at the corners and edges
        for cx, cy, rr in ((50, 7, 7), (50, 54, 8), (16, 55, 6), (30, 5, 6)):
            gg = QRadialGradient(QPointF(cx, cy), rr)
            gg.setColorAt(0, QColor(220, 160, 105, 60)); gg.setColorAt(1, QColor(220, 160, 105, 0))
            p.setBrush(gg); p.drawEllipse(QPointF(cx, cy), rr, rr)

    # the spine, rounded, with two raised bands
    g = QLinearGradient(4, 0, 13, 0)
    g.setColorAt(0, QColor("#3e1d0d")); g.setColorAt(.45, QColor("#7a3f1f")); g.setColorAt(1, QColor("#4a2310"))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(g)
    p.drawRect(QRectF(4, 4, 9, 52.5))
    p.setPen(QPen(QColor(25, 10, 3, 170), max(.9, hair)))
    p.drawLine(QPointF(13, 4), QPointF(13, 56.5))           # the hinge
    for y in (13, 47):
        p.setPen(QPen(QColor(30, 12, 4, 200), 1.6 if fine else 1.4)); p.drawLine(QPointF(4, y + 1), QPointF(13, y + 1))
        p.setPen(QPen(QColor(210, 150, 100, 170), 1.2 if fine else 1)); p.drawLine(QPointF(4, y - .4), QPointF(13, y - .4))

    if fine:                                 # saddle stitching round the cover, and a blind-tooled frame
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(35, 15, 5, 120), 1.6, Qt.PenStyle.SolidLine))
        p.drawRoundedRect(QRectF(17.5, 9.6, 31.5, 42.4), 2.5, 2.5)
        st = QPen(QColor("#ecca8e"), 1.15, Qt.PenStyle.CustomDashLine)
        st.setDashPattern([2.2, 1.6]); st.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(st)
        p.drawRoundedRect(QRectF(16.6, 8.2, 33.6, 45.2), 3, 3)
        p.setPen(QPen(QColor(40, 16, 5, 110), 1.1))
        p.drawRoundedRect(QRectF(21, 13.5, 23, 31), 1.5, 1.5)
        p.setPen(QPen(QColor(230, 170, 120, 55), .8))
        p.drawRoundedRect(QRectF(21.6, 14.1, 23, 31), 1.5, 1.5)
    p.restore()

    # a wrap-around strap, closed with a brass stud
    sp = QPainterPath()
    sp.addRoundedRect(QRectF(36, 27, 25.5, 9.5), 4.75, 4.75)
    g = QLinearGradient(0, 27, 0, 36.5)
    g.setColorAt(0, QColor("#7a3c1c")); g.setColorAt(1, QColor("#4a220f"))
    p.setPen(QPen(ink, max(1.0, hair))); p.setBrush(g)
    p.drawPath(sp)
    if fine:
        st = QPen(QColor("#ddb97c"), .9, Qt.PenStyle.CustomDashLine); st.setDashPattern([2, 1.6])
        p.setPen(st); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(46, 29.2), QPointF(58.5, 29.2)); p.drawLine(QPointF(46, 34.3), QPointF(58.5, 34.3))
    g = QRadialGradient(QPointF(40, 30.4), 5)
    g.setColorAt(0, QColor("#fff0b0")); g.setColorAt(.45, QColor("#d9a83e")); g.setColorAt(1, QColor("#7d5414"))
    p.setPen(QPen(QColor("#3c2606"), max(.9, hair))); p.setBrush(g)
    p.drawEllipse(QPointF(41, 31.75), 3.9, 3.9)
    p.end()
    return img if image else QIcon(QPixmap.fromImage(img))


class App:
    def __init__(self, qapp, startup=False):
        self.qapp = qapp
        self.quitting = False
        qapp.setQuitOnLastWindowClosed(False)
        self.store = Store(DATA_PATH, LEGACY_PATH)
        self.settings = self.store.settings
        self.T = Theme(self.settings["theme"])
        self.fonts = Fonts()
        self.line_h = round(QFontMetricsF(self.fonts.hand).lineSpacing()) + 3
        self.base = measure_baseline(self.fonts.hand, self.line_h)
        self.icon = make_icon()
        qapp.setWindowIcon(self.icon)
        self.sounds = Sounds(self)
        qapp.installEventFilter(self.sounds)
        here = os.path.dirname(os.path.abspath(DATA_PATH))
        self.wrong_pins = WrongPins(os.path.join(here, "tries.dat"))
        typed = None                                 # the password (or PIN), if it's typed to open the journal now
        if self.store.needs_password:
            typed = self.ask_secret(None, "My Journal is locked", "Type {it} to open your journal.", self.store.unlock,
                                    yes="Open", no="Quit", who="your password", pin=self.store.needs_pin)
            if typed is None:
                raise SystemExit(0)
            self.T = Theme(self.settings["theme"])
        self.settings["ask_password"] = bool(self.store.pw_key)
        if self.settings.pop("ask_on_open", False):  # (earlier builds: one switch for both closing and minimizing)
            self.settings["lock_minimize"] = self.settings["lock_close"] = True
        if self.settings.get("lock_idle") not in LOCK_IDLE_CHOICES:
            self.settings["lock_idle"] = 0
        if not self.journal_pw():                    # the locks open with your journal's password: none, no locks
            self.settings["lock_minimize"] = self.settings["lock_close"] = False
            self.settings["lock_idle"] = 0
        self.book_locked = False                     # asks for the password before the book opens again
        self.vault = None                            # Passwords, while unlocked: {key, salt, entries}
        self.copied = None                           # what we put on the clipboard, to clear it again
        self.asking = False
        self.sticky = {}
        self.save_timer = QTimer()
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(600)
        self.save_timer.timeout.connect(lambda: self.save_timer.start(250) if Beat.busy() else self.save_now())

        self.book = BookWindow(self)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.make_tray()
        if not (startup and self.tray):              # at sign-in, the book waits in the tray
            self.book.show()
        else:
            self.book_locked = self.locks("close")  # (waiting in the tray, as if it had been closed)
        self.vault_open(typed)                       # Passwords open with the journal: no second password
        self.last_input = time.monotonic()           # when you last typed, clicked or moved the mouse in the app
        self.idle_watch = IdleWatch(self)
        qapp.installEventFilter(self.idle_watch)
        self.idle_timer = QTimer()
        self.idle_timer.setInterval(5000)
        self.idle_timer.timeout.connect(self.check_idle)
        self.idle_timer.start()
        Autostart.apply(self.settings.get("autostart", True))   # keep the entry pointing at this copy
        for note in self.store.notes:
            if note.get("visible"):
                self.sticky[note["id"]] = sn = StickyNote(self, note)
                sn.show()
        sc = QShortcut(QKeySequence("Ctrl+N"), self.book)
        sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
        sc.activated.connect(self.new_note)
        QTimer.singleShot(200, self.book.focus_default)
        self.autofill_start()
        self.phone_start()
        self.place_timer = QTimer()                  # notice the drive coming and going, and edits from other PCs
        self.place_timer.setInterval(3000)
        self.place_timer.timeout.connect(self.poll_place)
        if self.store.place:
            self.place_timer.start()
            QTimer.singleShot(600, lambda: self.after_sync(False, False))
        self.schedule_save()
        if self.store.recovered_from:
            where = self.store.recovered_from.replace("\\", "\\\u200b")   # let a long path wrap
            if self.store.recovery == "locked":
                ConfirmBox.tell(self, self.book, "This journal is locked",
                                "Your journal was encrypted on a different computer or account, so it can't be "
                                f"opened here. It's been kept safe at:\n{where}\n\nTo get your pages back here, "
                                "import a backup from Settings.")
            else:
                ConfirmBox.tell(self, self.book, "Your journal started fresh",
                                f"Your saved data couldn't be read, so it was moved aside to:\n{where}")

    def journal_start(self):
        """Page 1 is the day the journal was started (or its earliest entry)."""
        try:
            start = dt.date.fromisoformat(self.settings["start_date"])
        except (KeyError, ValueError):
            start = dt.date.today()
        for key in self.store.journal:
            try:
                start = min(start, dt.date.fromisoformat(key))
            except ValueError:
                pass
        self.settings["start_date"] = start.isoformat()
        return start

    # -- settings
    def set_theme(self, key):
        if key == self.T.key:
            return
        self.settings["theme"] = key
        self.T = Theme(key)
        self.schedule_save()
        self.book.retheme()
        for sn in self.sticky.values():
            sn.apply_theme()
        self.retheme_maker()

    def retheme_maker(self):
        """The password maker, if it's open, in the new theme: made again where it was, with the same password
        (its size and fonts come from the theme)."""
        old = getattr(self, "maker_box", None)
        if old is None or not old.isVisible():
            return
        pos, opts, pw = old.pos(), dict(old.opts), old.password
        old.reject()
        self.maker_box = box = PasswordMakerBox(self, self.book)
        box.opts = opts
        box.password = pw
        box.view.show_password(pw, box.phrase())
        box.finished.connect(lambda _: self.keep_password_choices(box.opts))
        box.show()
        box.move(pos)

    def toggle_setting(self, key):
        if key == "ask_password":
            return self.set_ask_password(not self.store.pw_key)
        if key in ("lock_minimize", "lock_close"):
            on = not self.settings.get(key)
            if on and not self.ensure_journal_pw():
                return False                         # it needs a password: that was cancelled
            self.settings[key] = on
            self.schedule_save()
            return on
        self.settings[key] = not self.settings.get(key)
        if key == "autostart" and not Autostart.apply(self.settings[key]):
            self.settings[key] = not self.settings[key]
            ConfirmBox.tell(self, self.book, "Couldn't change that",
                            "Windows wouldn't let the journal change its start-up setting.")
        if key in ("newest_first", "title_page"):
            self.book.spread = self.book.today_spread()
        self.schedule_save()
        self.book.left.update()
        self.book.right.update()
        return self.settings[key]

    # -- your journal's password: one password for start-up, the folder and Passwords. Or a 4-digit PIN, if you'd
    #    rather: it's one or the other, and opens the same things ("password" below can be either)
    @property
    def pin(self):
        """Whether your journal opens with a PIN, rather than a password."""
        st = self.store
        if st.place and st.place.key:
            return st.place.pin
        if st.pw_key:
            return st.pw_pin
        return bool((self.settings.get("journal_pw") or {}).get("pin"))

    def secret(self, who="your journal's password"):
        """What it's called: "your journal's password" (or however that's put), or "your PIN"."""
        return "your PIN" if self.pin else who

    def is_it(self, secret, check=None, pin=None):
        """Is this your password, or your PIN? None if it is, False if it isn't, how many seconds there are to wait
        (after too many wrong PINs), or something else that's wrong. check: how to tell, if not the usual way."""
        check = check or (lambda x: None if self.is_journal_pw(x) else False)
        if not (self.pin if pin is None else pin):
            return check(secret)
        left = self.wrong_pins.wait()
        if left:
            return left
        was = self.wrong_pins.one_more()
        why = check(secret)
        if why is None:
            self.wrong_pins.forget()
        elif why is not False:                       # (the file's damaged, say: that's not the PIN's fault)
            self.wrong_pins.write(*was)
        return why

    def ask_secret(self, parent, title, text, check, yes, no="Cancel", who="your journal's password", pin=None):
        """Ask for your password, or your PIN: "{it}" in the text is whichever it is. check(typed) gives None if it's
        right, False if it isn't, or what else is wrong. Gives what was typed, or None if cancelled."""
        pin = self.pin if pin is None else pin
        text = text.replace("{it}", "your PIN" if pin else who)
        if pin:
            vals = PinBox.get(self, parent, title, text, lambda x: self.is_it(x, check, True), yes, no)
        else:
            def right(v):
                why = check(v[0])
                return f"That isn't {who}." if why is False else why
            vals = PasswordBox.get(self, parent, title, text, ["password" if who == "your password" else who], right, yes, no)
        return vals[0] if vals else None

    def journal_pw(self):
        """(salt, key) your journal's password makes, or None if it hasn't got one yet."""
        st = self.store
        if st.place and st.place.key:
            return st.place.salt, st.place.key
        if st.pw_key:
            return st.pw_salt, st.pw_key
        jp = self.settings.get("journal_pw")
        try:
            return base64.b64decode(jp["salt"]), base64.b64decode(jp["key"])
        except (TypeError, KeyError, ValueError):
            return None

    def is_journal_pw(self, password):
        jp = self.journal_pw()
        if not jp:
            return False
        key = Vault.key_from(password, jp[0], Vault.KDF["n"], Vault.KDF["r"], Vault.KDF["p"])
        return hmac.compare_digest(key, jp[1])

    def remember_journal_pw(self, salt, key, pin):
        """Keep what's needed to check the password (not the password) inside the encrypted journal."""
        self.settings["journal_pw"] = dict({"salt": base64.b64encode(salt).decode(), "key": base64.b64encode(key).decode()},
                                           **Store.label(pin))

    def ask_journal_pw(self, title, text, yes, pin=False):
        """Your journal's password (or PIN), typed and checked; or if it hasn't got one yet, chosen: a password or a PIN,
        whichever you'd like (pin: which it offers first). None if cancelled."""
        if self.journal_pw():
            return self.ask_secret(self.book, title, text + " Type {it}.", self.is_journal_pw_or_not, yes)
        vals = ChooseBox.choose(self, self.book, title, text + " Choose a password or a 4-digit PIN. It's the same "
                                "one for everything that asks, and it can't be recovered if you forget it.",
                                yes, pin=pin)
        if not vals:
            return None
        key, salt = Vault.new_key(vals[0])
        self.remember_journal_pw(salt, key, is_pin(vals[0]))
        self.wrong_pins.forget()
        return vals[0]

    def is_journal_pw_or_not(self, secret):
        return None if self.is_journal_pw(secret) else False

    def open_with(self, pin):
        """Settings: a password, or a PIN? Chosen now, if there isn't one yet; or changed from one to the other."""
        if not self.journal_pw():
            if self.ask_journal_pw("What should it open with?", "This is for when your journal's locked, for your "
                                   "Passwords, and for keeping it in a folder.", "Keep it", pin=pin):
                self.save_now()
                self.book.right.update()
        elif pin != self.pin:
            self.change_password(pin)

    def change_password(self, pin=None):
        """Change your journal's password or PIN, or have one instead of the other (pin: which it offers first)."""
        st = self.store
        if not self.journal_pw():
            return
        had, pin = self.pin, self.pin if pin is None else pin
        self.save_now()
        if st.place and (st.offline or st.unreadable):
            ConfirmBox.tell(self, self.book, "Plug in your journal's drive first",
                            "Your journal's folder can't be reached right now, and the journal there needs the new "
                            "password too. Try again once it's connected.")
            return

        text = ("The new one is for everything that asks: starting My Journal, your folder and Passwords. It can't be "
                "recovered if you forget it.")
        if st.place:
            text += (" Your other PCs will ask for it too. In a folder, a PIN is easy to work out for anyone who gets hold "
                     "of the file, so a password is much safer.")
        vals = ChooseBox.choose(self, self.book, "Use a PIN instead" if pin and not had else "Use a password instead"
                                if had and not pin else "Change your PIN" if had else "Change your journal's password",
                                text, "Change", pin=pin, now="PIN" if had else "password", check=self.is_it)
        if not vals:
            return
        old, new = vals[0], vals[1]
        pin = is_pin(new)
        if st.vault:                                 # Passwords: open with the old one, lock with the new
            raw = base64.b64decode(st.vault)
            try:
                entries = Vault.open_with_key(raw, Vault.key_for(raw, old))
            except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
                entries = None                       # still on a separate password from an earlier version
            if entries is not None:
                vkey, vsalt = Vault.new_key(new)
                st.vault = base64.b64encode(Vault.seal(entries, vkey, vsalt)).decode()
                st.vault_key = base64.b64encode(vkey).decode()
                if self.vault is not None:
                    self.vault.update(key=vkey, salt=vsalt, entries=entries)
        key, salt = Vault.new_key(new)
        self.remember_journal_pw(salt, key, pin)
        self.wrong_pins.forget()
        self.menu_passes.clear()                     # the browser's menu asks for the new one
        if st.pw_key:
            st.pw_key, st.pw_salt, st.pw_pin = key, salt, pin
        if st.place:
            try:
                st.place.set(st.place.folder, key, salt, remember=st.place.remember, pin=pin)
            except OSError as err:
                ConfirmBox.tell(self, self.book, "Couldn't change it", f"{err.strerror or err}")
                return
        self.save_now()
        what = "PIN" if pin else "password"
        msg = f"Your journal opens with your new {what} from now on." + (f" Its old {'PIN' if had else 'password'} is gone."
                                                                          if had != pin else "")
        if st.place and (st.offline or st.dirty):
            msg += (f" The journal in your folder couldn't be saved yet: it gets the new {what} as soon as the "
                    "folder can be reached.")
        ConfirmBox.tell(self, self.book, "Password changed" if not pin else "PIN changed" if had else "That's your PIN now", msg)
        self.book.left.update()
        self.book.right.update()

    def reopen_folder_journal(self):
        """The folder's journal won't open with what this PC remembers: its password was changed on another PC."""
        st = self.store
        if not st.place:
            return
        try:
            with open(st.place.path, "rb") as f:
                raw = f.read()
        except OSError:
            ConfirmBox.tell(self, self.book, "Can't reach your journal's folder", "Plug its drive in and try again.")
            return
        got, theirs = {}, bool((Vault.backup_info(raw) or {}).get("pin"))

        def check(typed):
            try:
                key = Vault.key_for(raw, typed)
                Vault.open_with_key(raw, key)
                got["key"] = key
            except BadPassword:
                return False
            except (ValueError, KeyError, TypeError, zlib.error):
                return "The journal there is damaged."
        what = "PIN" if theirs else "password"
        typed = self.ask_secret(self.book, f"Your journal's {what} changed",
                                f"The journal in your folder opens with a {'different ' if theirs == self.pin else ''}{what} "
                                "now, so it was probably changed on another PC. Type the new one to keep using it here.",
                                check, yes="Open", who="the new password", pin=theirs)
        if typed is None:
            return
        salt, pin = base64.b64decode(Vault.backup_info(raw)["salt"]), is_pin(typed)
        st.place.set(st.place.folder, got["key"], salt, remember=st.place.remember, pin=pin)
        if st.pw_key:
            st.pw_key, st.pw_salt, st.pw_pin = got["key"], salt, pin
        self.remember_journal_pw(salt, got["key"], pin)
        st.unreadable, st.stamp = False, None
        self.told_unreadable = False
        was_offline = st.offline
        changed = st.pull()
        self.after_sync(was_offline, changed)
        self.book.render_spread()
        self.save_now()

    def ensure_journal_pw(self):
        """The locks open with your journal's password: if it hasn't got one yet, choose one. False if cancelled."""
        return bool(self.journal_pw()) or self.ask_journal_pw(
            "Lock your journal?", "Once it's locked, the book doesn't open again until you've typed your password or "
            "PIN.", "Turn on") is not None

    def set_lock_idle(self, minutes):
        if minutes == self.settings.get("lock_idle"):
            return
        if minutes and not self.ensure_journal_pw():
            return
        self.settings["lock_idle"] = minutes
        self.last_input = time.monotonic()
        self.schedule_save()
        self.book.left.update()
        self.book.right.update()

    def set_ask_password(self, on):
        st = self.store
        self.save_now()
        if on:
            if st.place:
                if self.ask_secret(self.book, f"Ask for {self.secret('your password')}?",
                                   "Each time My Journal starts, it'll ask for {it} before it opens, and this PC will stop "
                                   "remembering it. Type it now to turn this on.",
                                   lambda x: None if st.password_matches(x, st.place.salt) else False, yes="Turn on"):
                    st.pw_key, st.pw_salt, st.pw_pin = st.place.key, st.place.salt, st.place.pin
                    st.place.set(st.place.folder, st.place.key, st.place.salt, remember=False, pin=st.place.pin)
            elif self.ask_journal_pw(f"Ask for {self.secret('your password')}?" if self.journal_pw() else "Ask when it starts?",
                                     f"Each time My Journal starts, it'll ask for "
                                     f"{self.secret() if self.journal_pw() else 'your password or PIN'} before it opens, and "
                                     "your journal on this PC is locked with it.", "Turn on"):
                pin = self.pin
                st.pw_salt, st.pw_key = self.journal_pw()
                st.pw_pin = pin
        elif self.ask_secret(self.book, f"Stop asking for {self.secret('your password')}?",
                             "Type {it} to turn this off. My Journal will then open without asking, on this PC.",
                             lambda x: None if st.password_matches(x) else False, yes="Turn off"):
            if not st.place:
                self.remember_journal_pw(st.pw_salt, st.pw_key, st.pw_pin)     # still your journal's password
            if st.place:
                st.place.set(st.place.folder, st.place.key, st.place.salt, remember=True, pin=st.place.pin)
            st.pw_key = st.pw_salt = None               # (the other locks stay: they use the password kept above)
            st.pw_pin = False
        self.settings["ask_password"] = bool(st.pw_key)
        self.save_now()
        return self.settings["ask_password"]

    # -- saving
    def schedule_save(self):
        self.save_timer.start(600)

    def save_now(self):
        self.save_timer.stop()
        was_offline = self.store.offline
        try:
            self.store.save()
        except OSError as err:
            why = f"{err.strerror}:\n{err.filename}" if err.strerror and err.filename else str(err)
            ConfirmBox.tell(self, self.book, "Couldn't save your journal", why.replace("\\", "\\\u200b"))
            return
        if self.store.place:
            self.after_sync(was_offline, False)

    # -- keeping it in a folder you chose
    def poll_place(self):
        st = self.store
        if not st.place or self.save_timer.isActive() or Beat.busy():   # mid-edit: the save will catch up
            return                                                      # (mid-turn: next time will do)
        look = st.check()
        if look == "same":
            return
        was_offline = st.offline
        changed = False
        if look == "offline":
            st.offline = True
        else:
            changed = st.pull()
        self.after_sync(was_offline, changed)

    def waiting_for_password(self):
        """The journal in your folder won't open with what this PC remembers: the book waits for its password."""
        st = getattr(self, "store", None)
        return bool(st and st.place and st.unreadable)

    def after_sync(self, was_offline, changed):
        st = self.store
        waiting = self.waiting_for_password()
        if changed or st.conflict is not None or waiting != getattr(self, "was_waiting", False):
            self.refresh_all()
        self.was_waiting = waiting
        if st.conflict is not None:
            self.keep_conflict()
            was_offline = st.offline            # that message says enough
        if st.offline != was_offline:
            if st.offline:
                self.notice("Your journal's folder isn't connected",
                            f"Can't reach {st.place.folder}. Anything you write is kept on this PC "
                            "and saved there as soon as it's back.")
            else:
                self.notice("Your journal's folder is back", f"Everything's saved to {st.place.folder} again.")
        if st.unreadable and not getattr(self, "told_unreadable", False):
            self.told_unreadable = True
            self.notice("Your journal's folder won't open",
                        f"The journal in {st.place.folder} won't open with what this PC remembers, so it's left "
                        "alone. If its password was changed on another PC, choose type the new password in "
                        "Settings. Until then, anything you write is kept on this PC.")
        self.refresh_about()

    def notice(self, title, text):
        if self.tray and self.tray.isVisible() and not self.book.isVisible():
            self.tray.showMessage(title, text, self.icon, 8000)
        else:
            ConfirmBox.tell(self, self.book, title, text.replace("\\", "\\\u200b"))

    def refresh_about(self):
        for page in (self.book.left, self.book.right):
            if isinstance(page.content, AboutContent):
                page.update()

    def keep_conflict(self):
        st = self.store
        snap, st.conflict = st.conflict, None
        pc = "".join(c if c.isalnum() else "-" for c in (pc_name() or "this-pc").lower())
        name = f"journal-changes-from-{pc}-{dt.datetime.now():%Y-%m-%d-%H%M%S}.myjournal"
        data = Vault.seal(snap, st.place.key, st.place.salt, **Store.label(st.place.pin))
        where = None
        for folder in (st.place.folder, os.path.dirname(os.path.abspath(DATA_PATH))):
            try:
                write_file(os.path.join(folder, name), data)
                where = os.path.join(folder, name)
                break
            except OSError:
                continue
        self.show_main()
        ConfirmBox.tell(self, self.book, "Your journal changed on another PC",
                        "The journal in your folder was changed on another PC while this one had changes it "
                        "hadn't saved there yet. The book now shows the other PC's version.\n\n" +
                        (f"What this PC had written is kept as:\n{where}\n\nTo look at it, use import a backup "
                         f"in Settings, with {self.secret()}." if where else
                         "This PC's changes couldn't be kept.").replace("\\", "\\\u200b"))

    def choose_folder(self):
        st = self.store
        self.save_now()
        start = st.place.folder if st.place else QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation)
        folder = QFileDialog.getExistingDirectory(self.book, "Choose a folder for your journal", start)
        if not folder:
            return
        folder = os.path.normpath(os.path.abspath(folder))
        here = os.path.normcase(os.path.dirname(os.path.abspath(DATA_PATH)))
        if st.place and os.path.normcase(folder) == os.path.normcase(st.place.folder):
            ConfirmBox.tell(self, self.book, "Already there", "Your journal is already kept in that folder.")
            return
        if os.path.normcase(folder) == here:
            ConfirmBox.tell(self, self.book, "That's this PC's own folder",
                            "Choose another folder, or keep it on this PC only.")
            return
        Place.tidy(folder)
        target = os.path.join(folder, SHARED_NAME)
        show = lambda path: path.replace("\\", "\\\u200b")
        if os.path.exists(target):
            self.use_folder_journal(folder, target, show)
        else:
            self.move_to_folder(folder, target, show)

    def use_folder_journal(self, folder, target, show):
        """The folder already has a journal (from another PC): open it with its password and switch to it."""
        st = self.store
        try:
            with open(target, "rb") as f:
                raw = f.read()
        except OSError as err:
            ConfirmBox.tell(self, self.book, "Couldn't open that journal", f"{err.strerror or err}")
            return
        head = Vault.backup_info(raw)
        if not head:
            ConfirmBox.tell(self, self.book, "That folder has a file in the way",
                            f"There's a file called {SHARED_NAME} there, but it isn't a journal. Choose another folder.")
            return
        got, theirs = {}, bool(head.get("pin"))

        def check(typed):
            try:
                key = Vault.key_for(raw, typed)
                got["data"], got["key"], got["pin"] = Vault.open_with_key(raw, key), key, is_pin(typed)
            except BadPassword:
                return False
            except (ValueError, KeyError, TypeError, zlib.error):
                return "This journal file is damaged."
        try:
            made = dt.datetime.fromisoformat(head.get("made", ""))
            when = f"{made:%B} {made.day}, {made.year} at {made:%H:%M}"
        except ValueError:
            when = "an unknown date"
        by = f" on {head['by']}" if head.get("by") else ""
        if st.place:                         # the same journal somewhere new (a new drive letter, say)?
            try:
                got["data"], got["key"], got["pin"] = Vault.open_with_key(raw, st.place.key), st.place.key, st.place.pin
            except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
                pass
        if "data" not in got and self.ask_secret(self.book, "Open the journal there",
                                                 f"That folder already has a journal, last saved{by} on {when}. "
                                                 f"Type its {'PIN' if theirs else 'password'} to use it on this PC.", check,
                                                 yes="Open", who="its password", pin=theirs) is None:
            return
        data = got["data"]
        pages, todos, notes = len(data.get("journal", {})), len(data.get("todos", [])), len(data.get("notes", []))
        if not ConfirmBox.ask(self, self.book, "Switch to that journal?",
                              f"It has {pages} page{'s' if pages != 1 else ''}, {todos} to-do{'s' if todos != 1 else ''} "
                              f"and {notes} sticky note{'s' if notes != 1 else ''}. From now on this PC uses it, "
                              "and saves to it. A copy of what's in the book now is kept in the data folder, just in case.",
                              yes="Switch", no="Cancel"):
            return
        try:
            st.save(os.path.join(os.path.dirname(os.path.abspath(DATA_PATH)),
                                 f"before-switch-{dt.datetime.now():%Y%m%d-%H%M%S}.dat"))
            salt = base64.b64decode(head["salt"])
            st.place.set(folder, got["key"], salt, remember=not st.pw_key, pin=got["pin"])
            if st.pw_key:                  # this PC's copy now goes by that journal's password
                st.pw_key, st.pw_salt, st.pw_pin = got["key"], salt, got["pin"]
        except OSError as err:
            ConfirmBox.tell(self, self.book, "Couldn't switch", f"{err.strerror or err}")
            return
        stt = os.stat(target)
        st.stamp, st.base_rev, st.dirty, st.offline, st.unreadable = (stt.st_mtime_ns, stt.st_size), head.get("rev"), False, False, False
        st.use_shared(data)
        st.synced = st.fingerprint()
        st.write_local()
        self.refresh_all()
        self.place_timer.start()
        ConfirmBox.tell(self, self.book, "Switched",
                        f"This PC now uses the journal in:\n{show(folder)}\n\nIf that folder's drive is "
                        "unplugged, anything you write waits on this PC and is saved there when it's back.")

    def move_to_folder(self, folder, target, show):
        """Put this journal in the folder, locked with a password so other PCs can open it too."""
        st = self.store
        if st.place:                       # moving from one chosen folder to another: same password
            key, salt, pin = st.place.key, st.place.salt, st.place.pin
        else:
            has = self.journal_pw()
            if not self.ask_journal_pw("Keep it in a folder",
                                       f"Your journal, to-dos and sticky notes will be kept in {show(folder)}, locked "
                                       f"with {self.secret() if has else 'a password or PIN'}, so My Journal on another PC can "
                                       "open them too. You'll type it once on each PC." +
                                       ("" if has and not self.pin else " A PIN is easy to work out for anyone who gets hold "
                                        "of that file, so a password is much safer here."), "Move"):
                return
            (salt, key), pin = self.journal_pw(), self.pin
        old = st.place.folder if st.place else None
        rev = uuid.uuid4().hex
        try:
            write_file(target, Vault.seal(st.payload(), key, salt, rev=rev, by=pc_name(), **Store.label(pin)))
            with open(target, "rb") as f:
                Vault.open_with_key(f.read(), key)                 # read it back before relying on it
            st.place.set(folder, key, salt, remember=not st.pw_key, pin=pin)
            if st.pw_key:
                st.pw_key, st.pw_salt, st.pw_pin = key, salt, pin
        except (OSError, ValueError, BadPassword) as err:
            ConfirmBox.tell(self, self.book, "Couldn't move your journal",
                            f"{getattr(err, 'strerror', None) or err or 'The copy in that folder could not be read back.'}")
            return
        stt = os.stat(target)
        st.stamp, st.base_rev, st.dirty, st.offline, st.unreadable = (stt.st_mtime_ns, stt.st_size), rev, False, False, False
        st.synced = st.fingerprint()
        st.write_local()
        self.place_timer.start()
        self.refresh_about()
        ConfirmBox.tell(self, self.book, "Your journal has moved",
                        f"It's now kept in:\n{show(folder)}\n\nTo use it on another PC, install My Journal there, "
                        f"then choose this same folder in Settings and type {self.secret('your password')}." +
                        (f"\n\nThe copy in {show(old)} is left where it was." if old else ""))

    def keep_here(self):
        st = self.store
        if not st.place:
            return
        self.save_now()
        folder = st.place.folder
        if not ConfirmBox.ask(self, self.book, "Keep it on this PC only?",
                              f"Your journal will be kept only on this PC again, locked to {OS_ACCOUNT}. "
                              f"The copy in {folder} stays there, so delete it yourself if you don't need it."
                              .replace("\\", "\\\u200b") +
                              (" This PC hasn't been able to reach that folder, so the book keeps what this PC has."
                               if st.offline or st.unreadable else ""),
                              yes="Keep it here", no="Cancel"):
            return
        self.remember_journal_pw(st.place.salt, st.place.key, st.place.pin)    # the folder's password stays your journal's
        st.place.clear()
        st.base_rev, st.dirty, st.offline, st.unreadable, st.stamp = None, False, False, False, None
        self.place_timer.stop()
        self.save_now()
        self.was_waiting = False
        self.book.render_spread()

    # -- backups
    def export_backup(self):
        self.save_now()

        def check(v):
            if len(v[0]) < 6:
                return "Use at least 6 characters."
            if v[0] != v[1]:
                return "Those two passwords don't match."
        vals = PasswordBox.get(self, self.book, "Export a backup",
                               "Everything goes in: your journal, to-dos, sticky notes and settings. Choose a "
                               "password to lock it. You'll need it to import the backup, and it can't be "
                               "recovered if you forget it.",
                               ["password", "the same password again"], check, yes="Next")
        if not vals:
            return
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        default = os.path.join(folder, f"journal-backup-{dt.date.today():%Y-%m-%d}.myjournal")
        path, _ = QFileDialog.getSaveFileName(self.book, "Save your backup", default, "Journal backups (*.myjournal)")
        if not path:
            return
        if not path.lower().endswith(".myjournal"):
            path += ".myjournal"
        try:
            data = Vault.seal_backup(self.store.payload(), vals[0])
            tmp = path + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        except OSError as err:
            ConfirmBox.tell(self, self.book, "Couldn't export", f"{err.strerror or err}")
            return
        ConfirmBox.tell(self, self.book, "Backup saved",
                        f"Your backup is saved as:\n{os.path.normpath(path)}\n\n".replace("\\", "\\\u200b") +
                        "Keep the password somewhere safe.")

    def import_backup(self):
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        path, _ = QFileDialog.getOpenFileName(self.book, "Import a backup", folder, "Journal backups (*.myjournal *.deerjournal)")
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError as err:
            ConfirmBox.tell(self, self.book, "Couldn't open that file", f"{err.strerror or err}")
            return
        info = Vault.backup_info(raw)
        if not info:
            ConfirmBox.tell(self, self.book, "That isn't a backup",
                            "Choose a .myjournal file made with Export a backup.")
            return
        got = {}

        def check(v):
            try:
                got["data"] = Vault.open_backup(raw, v[0])
            except BadPassword:
                return "That password doesn't open this backup."
            except (ValueError, KeyError, TypeError, zlib.error):
                return "This backup file is damaged."
        try:
            made = dt.datetime.fromisoformat(info.get("made", ""))
            when = f"{made:%B} {made.day}, {made.year} at {made:%H:%M}"
        except ValueError:
            when = "an unknown date"
        what = "PIN" if info.get("pin") else "password"      # (what a PC had written, put aside, can have your PIN)
        if not PasswordBox.get(self, self.book, "Import a backup",
                               f"This backup was made on {when}. Type its {what} to open it.",
                               [what], check, yes="Open"):
            return
        data = got["data"]
        pages, todos, notes = len(data.get("journal", {})), len(data.get("todos", [])), len(data.get("notes", []))
        if not ConfirmBox.ask(self, self.book, "Replace your journal?",
                              f"The backup has {pages} page{'s' if pages != 1 else ''}, {todos} to-do{'s' if todos != 1 else ''} "
                              f"and {notes} sticky note{'s' if notes != 1 else ''}. They'll replace everything in your "
                              "journal now. A copy of what you have now is kept in the data folder, just in case.",
                              yes="Replace", no="Cancel"):
            return
        self.save_now()
        try:
            self.store.save(os.path.join(os.path.dirname(os.path.abspath(DATA_PATH)),
                                         f"before-import-{dt.datetime.now():%Y%m%d-%H%M%S}.dat"))
        except OSError as err:
            ConfirmBox.tell(self, self.book, "Couldn't import", f"Couldn't keep a copy of your journal first: {err.strerror or err}")
            return
        self.use_backup(data)
        ConfirmBox.tell(self, self.book, "Backup imported", "Your journal, to-dos and sticky notes are back.")

    def use_backup(self, data):
        self.store.use_shared(data)          # keeps this PC's own settings (window place, Start with Windows)
        self.refresh_all()
        self.save_now()

    def refresh_all(self):
        """Redraw everything after the journal was replaced (imported, or changed on another PC)."""
        self.vault_reload()
        for sn in list(self.sticky.values()):          # close the old notes, without changing them
            sn.hide()
            sn.deleteLater()
        self.sticky.clear()
        self.T = Theme(self.settings["theme"])
        self.book.start = self.journal_start()
        self.book.retheme()
        for note in self.store.notes:
            if note.get("visible"):
                self.sticky[note["id"]] = sn = StickyNote(self, note)
                sn.show()

    # -- passwords
    def passwords_opened(self):
        if self.store.vault and self.vault is None and not self.vault_open():
            self.vault_unlock()          # (only once, the first time on this PC: its key isn't kept here yet)

    def keep_vault_key(self, key):
        """Keep the key that opens Passwords inside the journal (encrypted with it), so they open with it."""
        kept = base64.b64encode(key).decode()
        if self.store.vault_key != kept:
            self.store.vault_key = kept
            self.schedule_save()

    def vault_open(self, password=None):
        """Open Passwords along with the journal, without asking: with the key kept in the journal, or the
        journal's password just typed. Not while the book's locked. True if they're open."""
        if self.vault is not None:
            return True
        st = self.store
        if not st.vault or self.book_locked:
            return False
        try:
            raw = base64.b64decode(st.vault)
            head = Vault.backup_info(raw)
        except (ValueError, KeyError, TypeError):
            return False
        keys = []
        if st.vault_key:
            try:
                keys.append(base64.b64decode(st.vault_key))
            except ValueError:
                pass
        if password:
            try:
                keys.append(Vault.key_for(raw, password))
            except (BadPassword, ValueError, KeyError, TypeError):
                pass
        for key in keys:
            try:
                entries = Vault.open_with_key(raw, key)
            except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
                continue
            self.vault = {"key": key, "salt": base64.b64decode(head["salt"]), "entries": entries}
            self.keep_vault_key(key)
            if self.book.mode == "passwords":
                self.book.render_spread()
            return True
        return False

    def vault_setup(self):
        pw = self.ask_journal_pw("Set up Passwords", f"Your saved logins are locked with {self.secret()}, and open whenever "
                                 "your journal does." if self.journal_pw() else "Your saved logins are locked with your "
                                 "journal, and open whenever it does.", "Set up")
        if not pw:
            return
        key, salt = Vault.new_key(pw)              # its own salt: the key only comes from typing the password
        self.vault = {"key": key, "salt": salt, "entries": []}
        self.vault_save()
        self.save_now()
        return True
        self.book.render_spread()
        self.book.focus_default()

    def vault_unlock(self, why=None):
        if not self.store.vault:
            return self.vault_setup()
        raw = base64.b64decode(self.store.vault)
        got = {}

        def check(pw):
            has_pw = self.journal_pw() is not None
            if has_pw and not self.is_journal_pw(pw):
                return False
            try:
                key = Vault.key_for(raw, pw)
                got["entries"], got["key"] = Vault.open_with_key(raw, key), key
            except BadPassword:
                if not has_pw:
                    return "That password doesn't open your passwords."
                got["older"] = True        # locked with a password of their own, by an earlier version
            except (ValueError, KeyError, TypeError, zlib.error):
                return "Your saved passwords are damaged."
            got["pw"] = pw
        if self.ask_secret(self.book, "Open your passwords", (why + " " if why else "") + "Type {it} to open them.", check,
                           yes="Open") is None:
            return
        if got.get("older"):
            def check_old(v):
                try:
                    got["entries"] = Vault.open_with_key(raw, Vault.key_for(raw, v[0]))
                except BadPassword:
                    return "That password doesn't open them."
                except (ValueError, KeyError, TypeError, zlib.error):
                    return "Your saved passwords are damaged."
            if not PasswordBox.get(self, self.book, "One more time",
                                   "Your logins are still locked with the separate password you chose for Passwords. "
                                   f"Type that one once, and from now on they'll open with {self.secret()}.",
                                   ["the Passwords password"], check_old, yes="Open"):
                return
            got["key"], salt = Vault.new_key(got["pw"])
            self.vault = {"key": got["key"], "salt": salt, "entries": got["entries"]}
            self.vault_save()
        else:
            head = Vault.backup_info(raw)
            self.vault = {"key": got["key"], "salt": base64.b64decode(head["salt"]), "entries": got["entries"]}
            if self.journal_pw() is None:              # set up before the journal had a password: now it has
                key, salt = Vault.new_key(got["pw"])
                self.remember_journal_pw(salt, key, is_pin(got["pw"]))
                self.schedule_save()
            self.keep_vault_key(got["key"])              # from now on they open with the journal
            sites = sorted({Autofill.tag(Autofill.base(h)) for e in got["entries"] for h in Autofill.login_hosts(e)})
            if sites != self.store.vault_sites:         # logins saved before autofill: note their sites
                self.store.vault_sites = sites
                self.schedule_save()
        self.book.vault_show = False
        if self.book.mode == "passwords":
            self.book.render_spread()
            self.book.focus_default()
        return True

    def vault_lock(self):
        if self.vault is None:
            return
        self.vault = None
        self.book.vault_show = False
        self.book.vault_search = ""
        self.book.vault_draft = self.book.vault_new = None     # (changes not saved go with the lock)
        self.clear_copied()
        if self.book.mode == "passwords":
            self.book.render_spread()

    def vault_save(self):
        v = self.vault
        self.store.vault = base64.b64encode(Vault.seal(v["entries"], v["key"], v["salt"])).decode()
        self.store.vault_key = base64.b64encode(v["key"]).decode()
        self.store.vault_sites = sorted({Autofill.tag(Autofill.base(h)) for e in v["entries"] for h in Autofill.login_hosts(e)})
        self.schedule_save()

    def vault_reload(self):
        """After the journal was replaced: open its logins with the same key, or lock."""
        if self.vault is None:
            return
        try:
            raw = base64.b64decode(self.store.vault or "")
            self.vault["entries"] = Vault.open_with_key(raw, self.vault["key"])
            self.vault["salt"] = base64.b64decode(Vault.backup_info(raw)["salt"])
        except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
            self.vault = None
            self.vault_open()

    def selected_login(self):
        if self.vault is None:
            return None
        return next((e for e in self.vault["entries"] if e["id"] == self.book.vault_sel), None)

    def editing_login(self):
        """The login on the right-hand page: a saved one, or a new one not saved yet."""
        if self.vault is None:
            return None
        new = self.book.vault_new
        if new and new["id"] == self.book.vault_sel:
            return new
        return self.selected_login()

    def login_leave_ok(self):
        """Before going from a login with changes not saved: save them, drop them, or stay (False)."""
        c = self.book.right.content
        if self.vault is None or not isinstance(c, PasswordDetailContent) or not c.dirty():
            return True
        name = (c.value("site") or "").strip()
        new = c.is_new()
        box = ChoiceBox(self, self.book, "Save this login?" if new else "Save your changes?",
                        (f"{name or 'This new login'} isn't saved yet." if new else
                         f"You've changed {name or 'this login'}, and it isn't saved yet."),
                        [("save", "Save"), ("drop", "Don't add it" if new else "Don't save")], no="Cancel")
        box.exec()
        if box.choice == "save":
            c.save()
        elif box.choice == "drop":
            self.book.vault_draft = self.book.vault_new = None
        else:
            return False
        return True

    def select_login(self, e):
        if e["id"] == self.book.vault_sel:
            return
        if not self.login_leave_ok():
            return
        self.book.vault_sel = e["id"]
        self.book.vault_show = False
        self.book.vault_draft = self.book.vault_new = None
        self.book.right.set_content(self.book.content_for(self.book.right))   # (the list keeps its scroll)
        self.book.left.update()

    def add_login(self):
        if not self.login_leave_ok():
            return
        e = {"id": new_id(), "site": "", "user": "", "password": self.login_password(), "url": "", "notes": ""}
        self.book.vault_new, self.book.vault_draft = e, None      # (on the list once it's saved)
        self.book.vault_sel, self.book.vault_search, self.book.vault_show = e["id"], "", False
        self.book.render_spread()
        self.book.right.content.focus()

    def open_find(self):
        """Find in your journal (Ctrl+F), then turn to what's picked."""
        if not self.book.isVisible() or self.book.flipping:
            return
        if self.book.mode == "todo":
            box = TodoFindBox(self, self.book)
            if box.exec() == QDialog.DialogCode.Accepted and box.chosen:
                if box.chosen.get("shoplist"):
                    self.book.show_shop_list(box.chosen["shoplist"])
                else:
                    self.book.show_todo(box.chosen["todo"])
            return
        box = FindBox(self, self.book)
        if box.exec() == QDialog.DialogCode.Accepted and box.chosen:
            self.book.go_to(box.chosen["date"], box.chosen.get("sel"), box.chosen.get("part"))

    def set_login_group(self, e, name):
        """Put a login in a group ("" takes it out of its group)."""
        name = (name or "").strip()
        old = {"group": e.get("group")}
        if name:
            e["group"] = name
            self.book.vault_closed.discard(name.casefold())     # open, so you see it land
        else:
            e.pop("group", None)
        stamp_login(e, dict(e, **old))
        e["edited"] = login_stamp()
        self.vault_save()
        if self.book.vault_sel == e["id"]:
            self.book.right.set_content(self.book.content_for(self.book.right))
        left = self.book.left.content
        if isinstance(left, PasswordListContent):
            left.rebuild()
        self.book.left.update()

    def rename_group(self, key, name):
        """Every login in a group, moved to another name ("" ungroups them)."""
        for e in self.vault["entries"]:
            if group_key(e) == key:
                old = dict(e)
                if name.strip():
                    e["group"] = name.strip()
                else:
                    e.pop("group", None)
                stamp_login(e, old)
                e["edited"] = login_stamp()
        self.book.vault_closed.discard(key)
        self.vault_save()
        self.book.render_spread()

    def delete_login(self, e):
        name = (e.get("site") or "").strip() or "This login"
        if not ConfirmBox.ask(self, self.book, "Delete this login?",
                              f"{name} and its password will be removed. This can't be undone.",
                              yes="Delete", no="Keep it"):
            return
        self.vault["entries"].remove(e)
        self.store.vault_gone[e["id"]] = login_stamp()
        self.book.vault_sel = self.book.vault_draft = None
        self.vault_save()
        self.book.render_spread()

    def toggle_show_password(self):
        self.book.vault_show = not self.book.vault_show
        ed = getattr(self.book.right.content, "edits", {}).get("password")
        if ed:
            ed.setEchoMode(QLineEdit.EchoMode.Normal if self.book.vault_show else QLineEdit.EchoMode.Password)
        self.book.right.update()

    def generate_for_login(self):
        ed = getattr(self.book.right.content, "edits", {}).get("password")
        if not ed:
            return
        if ed.text() and not ConfirmBox.ask(self, self.book, "Replace this password?",
                                            "A new, strong password will replace the one saved here. Change it on "
                                            "the website too, or you won't be able to sign in.",
                                            yes="Replace", no="Cancel"):
            return
        ed.setText(self.login_password())             # (kept only when you save changes: undo changes puts it back)
        if not self.book.vault_show:
            self.toggle_show_password()

    def password_choices(self):
        return password_options(self.settings.get("password_maker"))

    def login_password(self):
        """A new login's password (and "make a strong one"): always a password, not a passphrase, with the
        password maker's kinds of character, and never shorter than 12 (20 if the maker's set shorter)."""
        o = dict(self.password_choices(), kind="password")
        if o["length"] < 12:
            o["length"] = 20
        return make_secret(o)

    def keep_password_choices(self, opts):
        opts = password_options(opts)
        if opts != self.password_choices():
            self.settings["password_maker"] = opts
            self.schedule_save()
        return opts

    def copy_strong_password(self):
        """The password maker: a strong password or passphrase, its length and kinds of character as you like,
        to copy. It sits alongside the book (which still works) until it's closed; opening it again brings it up."""
        box = getattr(self, "maker_box", None)
        if box is not None and box.isVisible():
            box.raise_()
            box.activateWindow()
            return
        self.maker_box = box = PasswordMakerBox(self, self.book)
        box.finished.connect(lambda _: self.keep_password_choices(box.opts))
        box.show()

    def close_maker(self):
        box = getattr(self, "maker_box", None)
        if box is not None and box.isVisible():
            box.reject()

    def copy_secret(self, text, what, tip=True):
        if not text:
            if tip:
                QToolTip.showText(QCursor.pos(), "Nothing to copy", self.book)
            return
        QGuiApplication.clipboard().setMimeData(secret_mime(text))
        self.copied = text
        QTimer.singleShot(30000, lambda: self.clear_copied(text))
        if tip:
            QToolTip.showText(QCursor.pos(), f"{what} copied. It's cleared from the clipboard in 30 seconds.", self.book)

    def clear_copied(self, text=None):
        if self.copied is None or (text is not None and text != self.copied):
            return
        cb = QGuiApplication.clipboard()
        if cb.text() == self.copied:
            cb.clear()
        self.copied = None

    # -- sticky notes
    def default_note_position(self):
        scr = QGuiApplication.primaryScreen().availableGeometry()
        n = len(self.sticky) % 8
        return scr.right() - NOTE_SIZE[0] - 60 - n * 28, scr.top() + 90 + n * 28

    def new_note(self, color=None, near=None):
        if near:
            x, y = near["x"] + 30, near["y"] + 30
        else:
            x, y = self.default_note_position()
        note = {"id": new_id(), "text": "", "color": color or NOTE_COLORS["Cream"],
                "x": x, "y": y, "w": NOTE_SIZE[0], "h": NOTE_SIZE[1], "visible": True, "pinned": False}
        self.store.notes.append(note)
        sn = self.sticky[note["id"]] = StickyNote(self, note)
        sn.show()
        sn.raise_()
        sn.activateWindow()
        sn.edit.setFocus()
        self.note_changed()

    def open_note(self, note):
        note["visible"] = True
        sn = self.sticky.get(note["id"])
        if sn is None:
            sn = self.sticky[note["id"]] = StickyNote(self, note)
        sn.show()
        sn.raise_()
        self.note_changed()

    def hide_note(self, note):
        sn = self.sticky.pop(note["id"], None)
        if sn:
            note["text"] = sn.edit.toPlainText()
            sn.hide()
            sn.deleteLater()
        note["visible"] = False
        self.note_changed()
        self.quit_if_nothing_open()

    def show_all_notes(self):
        for note in self.store.notes:
            self.open_note(note)

    def hide_all_notes(self):
        for note in list(self.store.notes):
            if note.get("visible"):
                self.hide_note(note)

    def delete_all_notes(self):
        notes = self.store.notes
        if not notes:
            return
        n = len(notes)
        if not ConfirmBox.ask(self, self.book, "Delete all sticky notes?",
                              f"All {n} sticky note{'s' if n != 1 else ''} will go, including any tucked away. "
                              "This can't be undone.", yes="Delete all", no="Keep them"):
            return
        for sn in self.sticky.values():
            sn.hide()
            sn.deleteLater()
        self.sticky.clear()
        notes.clear()
        self.note_changed()
        self.quit_if_nothing_open()

    def delete_note(self, note):
        sn = self.sticky.get(note["id"])
        if note["text"].strip():
            if not ConfirmBox.ask(self, sn or self.book, "Delete this note?",
                                  "This sticky note will go for good. This can't be undone.",
                                  yes="Delete", no="Keep it"):
                return
        if sn:
            self.sticky.pop(note["id"])
            sn.hide()
            sn.deleteLater()
        self.store.notes.remove(note)
        self.note_changed()
        self.quit_if_nothing_open()

    def note_changed(self):
        self.schedule_save()
        self.book.notes_changed()

    # -- the system tray
    def make_tray(self):
        self.tray = QSystemTrayIcon(self.icon)
        self.tray.setToolTip("My Journal")
        m = self.tray_menu = QMenu()
        self.tray_open = m.addAction("Open journal", self.show_main)
        self.tray_lock = m.addAction("Lock journal", self.lock_now)
        m.addAction("New sticky note", self.new_note)
        m.addSeparator()
        self.tray_show = m.addAction("Show all sticky notes", self.show_all_notes)
        self.tray_hide = m.addAction("Hide all sticky notes", self.hide_all_notes)
        m.addSeparator()
        m.addAction("Quit My Journal", self.quit)
        f = self.tray_open.font()
        f.setBold(True)
        self.tray_open.setFont(f)
        m.aboutToShow.connect(self.update_tray_menu)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(self.tray_clicked)
        self.tray.show()

    def update_tray_menu(self):
        self.tray_lock.setEnabled(not self.book_locked)
        notes = self.store.notes
        shown = sum(1 for n in notes if n.get("visible"))
        self.tray_show.setEnabled(shown < len(notes))
        self.tray_hide.setEnabled(shown > 0)

    def tray_clicked(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_main()

    def lock_now(self):
        """Lock the whole journal now (Passwords too): it opens again with your journal's password."""
        if self.book_locked or self.asking or QApplication.activeModalWidget():
            return
        if not self.journal_pw() and not self.ask_journal_pw(
                "Lock your journal?", "It'll ask for your password or PIN before it opens again.", "Lock"):
            return
        if not self.login_leave_ok():                # changes to a login: saved, dropped, or not locking yet
            return
        if self.tray is not None:
            self.tuck_away(True)                     # into the tray, locked
        else:                                        # no tray to wait in: it asks straight away
            self.close_maker()
            self.save_now()
            self.book.hide()
            self.book_locked = True
            self.vault_lock()
            QTimer.singleShot(0, self.show_main)

    # -- windows
    def locks(self, when):
        """Whether the book locks when it's "close"d to the tray or "minimize"d (it needs the tray, to wait in,
        and a password to open it with)."""
        return bool(self.tray and self.settings.get("lock_" + when) and self.journal_pw())

    def check_idle(self):
        """Left alone long enough: the book locks itself, into the tray if it's open."""
        mins = self.settings.get("lock_idle") or 0
        if not mins or self.book_locked or self.asking or not self.tray or not self.journal_pw():
            return
        if QApplication.activeModalWidget():         # a box is waiting for an answer: not while that's open
            return
        if time.monotonic() - self.last_input < mins * 60:
            return
        if self.book.isVisible():
            self.tuck_away(True)
        else:
            self.book_locked = True                  # already in the tray: it opens with the password now
            self.vault_lock()

    def show_main(self):
        if self.book_locked and not self.book.isVisible():
            if self.asking:                          # already asking: bring that box forward
                box = QApplication.activeModalWidget()
                if box:
                    box.raise_()
                    box.activateWindow()
                return
            self.asking = True
            try:
                typed = self.ask_secret(None, "Open your journal", "Type {it} to open it.", self.is_journal_pw_or_not,
                                        yes="Open", who="your password")
            finally:
                self.asking = False
            if typed is None:
                return
            self.book_locked = False
            self.vault_open(typed)                   # and Passwords with it
        was_hidden = not self.book.isVisible()
        self.book.showNormal()
        self.book.raise_()
        self.book.activateWindow()
        if was_hidden:
            if self.book.mode == "journal" and getattr(self, "shown_on", None) != dt.date.today():
                self.book.spread = self.book.today_spread()   # it's a new day since: open at today
                self.book.render_spread()
            QTimer.singleShot(60, self.book.focus_default)
        self.shown_on = dt.date.today()

    def on_close(self):
        """Closing the book tucks it away: the app keeps running in the system tray."""
        if self.tray is None:                       # no tray: the old way, close once nothing's open
            if not self.sticky:
                return self.quit()
        self.tuck_away(self.locks("close"))

    def tuck_away(self, lock):
        """The book goes into the tray; locked, it asks for the password before it opens again."""
        if self.tray is not None and not self.settings.get("seen_tray_hint"):
            self.settings["seen_tray_hint"] = True
            self.tray.showMessage("My Journal is still running",
                                  "It's in the system tray. Click the icon to open your journal, or right-click "
                                  "it to show or hide your sticky notes or to quit.", self.icon, 6000)
        self.close_maker()
        self.save_now()
        self.book.hide()
        self.book_locked = lock
        if lock:
            self.vault_lock()                        # Passwords lock when the journal does

    def minimize_book(self):
        if self.locks("minimize"):
            self.tuck_away(True)                     # into the tray, locked, instead of the taskbar
        else:
            self.book.showMinimized()

    def quit_if_nothing_open(self):
        if self.tray is None and not self.book.isVisible() and not self.sticky:
            self.quit()

    # -- your phone, over the home Wi-Fi
    def phone_start(self):
        self.phone_server = self.phone_udp = None
        self.phone_pending = None            # a pairing under way: {"id", "key", "box"}
        self.phone_heard = []                # messages already answered (each only once)
        self.phone_listen()

    def phone_info(self):
        """This PC's side of the pairing (kept on this PC only): {"pc": its id, "list": [phones]}."""
        info = self.settings.get("phones")
        if not isinstance(info, dict) or not info.get("pc"):
            info = {"pc": secrets.token_hex(8), "list": []}
        return info

    def phone_list(self):
        info = self.settings.get("phones")
        return list(info.get("list") or []) if isinstance(info, dict) else []

    def phone_seen(self, ph):
        when = ph.get("synced")
        day = lambda d: f"{d:%B} {d.day}"
        if not when:
            try:
                return "paired " + day(dt.date.fromisoformat(ph.get("paired") or "")) + ", not in step yet"
            except ValueError:
                return "paired, not in step yet"
        try:
            t = dt.datetime.fromisoformat(when.replace("Z", "+00:00")).astimezone()
        except ValueError:
            return "synced"
        today = dt.date.today()
        on = "today" if t.date() == today else "yesterday" if t.date() == today - dt.timedelta(days=1) \
            else day(t.date())
        return f"last in step {on} at {t:%H:%M}"

    def phone_listen(self):
        """Listen on the home network only while there's a phone paired (or being paired)."""
        want = QTcpServer is not None and bool(self.phone_list() or self.phone_pending)
        if want and self.phone_server is None:
            server = QTcpServer()
            where = QHostAddress(os.environ["MYJOURNAL_PHONE_HOST"]) if os.environ.get("MYJOURNAL_PHONE_HOST") \
                else QHostAddress(QHostAddress.SpecialAddress.AnyIPv4)       # (tests: this PC only)
            for port in range(PhoneLink.PORT, PhoneLink.PORT + 10):
                if server.listen(where, port):
                    break
            if not server.isListening():
                return
            server.newConnection.connect(self.phone_connected)
            self.phone_server = server
            udp = QUdpSocket()
            if udp.bind(where, PhoneLink.PORT,
                        QAbstractSocket.BindFlag.ShareAddress | QAbstractSocket.BindFlag.ReuseAddressHint):
                udp.readyRead.connect(self.phone_where)
                self.phone_udp = udp
        elif not want and self.phone_server is not None:
            self.phone_server.close()
            self.phone_server.deleteLater()
            self.phone_server = None
            if self.phone_udp is not None:
                self.phone_udp.close()
                self.phone_udp.deleteLater()
                self.phone_udp = None

    def phone_where(self):
        """A paired phone asking where this PC is now (its address changed): say which port."""
        while self.phone_udp is not None and self.phone_udp.hasPendingDatagrams():
            d = self.phone_udp.receiveDatagram(512)
            ask = bytes(d.data())
            info = self.phone_info()
            if ask == b"MJ? " + info["pc"].encode() and self.phone_server is not None:
                self.phone_udp.writeDatagram(b"MJ! " + info["pc"].encode() + b" " + str(self.phone_server.serverPort()).encode(),
                                             d.senderAddress(), d.senderPort())

    def phone_connected(self):
        while self.phone_server is not None and self.phone_server.hasPendingConnections():
            sock = self.phone_server.nextPendingConnection()
            sock.setParent(self.phone_server)
            buf = bytearray()
            QTimer.singleShot(20000, sock, sock.abort)          # (a phone that goes quiet)

            def readable(sock=sock, buf=buf):
                buf += bytes(sock.readAll())
                if len(buf) >= 4:
                    n = int.from_bytes(buf[:4], "big")
                    if n > 16 * 1024 * 1024:
                        sock.abort()
                    elif len(buf) >= 4 + n:
                        sock.readyRead.disconnect()
                        try:
                            msg = json.loads(bytes(buf[4:4 + n]).decode("utf-8"))
                        except ValueError:
                            msg = {}
                        QTimer.singleShot(0, lambda: self.phone_answer(sock, msg))
            sock.readyRead.connect(readable)
            sock.disconnected.connect(sock.deleteLater)
            if sock.bytesAvailable():
                readable()

    def phone_answer(self, sock, msg):
        reply = None
        try:
            phone = msg.get("phone") if isinstance(msg, dict) else None
            ph = next((x for x in self.phone_list() if x.get("id") == phone), None)
            pend = self.phone_pending if self.phone_pending and self.phone_pending["id"] == phone else None
            secret = base64.b64decode(ph["key"]) if ph else pend["key"] if pend else None
            if secret is None:
                reply = {"phone": phone, "unknown": True}           # (forgotten, or never paired)
            else:
                req = PhoneLink.open(secret, phone, "ask", msg)
                late = abs(time.time() * 1000 - float(req.get("t") or 0)) > 10 * 60 * 1000
                if late or req.get("n") in self.phone_heard:
                    out = {"ok": False, "why": "stale"}
                else:
                    self.phone_heard = (self.phone_heard + [req.get("n")])[-500:]
                    out = self.phone_handle(phone, req, pend)
                out["n"] = req.get("n")
                import socket
                out["pc_name"] = socket.gethostname()
                out["theme"] = self.T.key                           # (so the phone wears the same theme)
                reply = PhoneLink.seal(secret, phone, "answer", out)
        except (BadPassword, ValueError, KeyError, TypeError, AttributeError, zlib.error):
            reply = None
        except Exception:
            reply = None
        try:
            if reply is not None and sock.state() == QAbstractSocket.SocketState.ConnectedState:
                data = json.dumps(reply).encode("utf-8")
                sock.write(len(data).to_bytes(4, "big") + data)
                sock.flush()
            sock.disconnectFromHost()
        except RuntimeError:
            pass

    def phone_handle(self, phone, req, pend):
        op = req.get("op")
        if op == "hello":
            info = self.phone_info()
            name = str(req.get("name") or "a phone")[:60]
            if pend:
                info["list"] = [x for x in info["list"] if x.get("id") != phone] + [
                    {"id": phone, "name": name, "key": base64.b64encode(pend["key"]).decode(),
                     "paired": dt.date.today().isoformat()}]
                self.settings["phones"] = info
                self.phone_pending = None
                self.schedule_save()
                box = pend.get("box")
                if box is not None:
                    QTimer.singleShot(0, lambda: box.paired(name))
            return {"ok": True, "passwords": bool(self.store.vault)}
        if op == "sync":
            if pend:
                return {"ok": False, "why": "unknown"}
            out = self.phone_sync(req)
            if out.get("ok"):
                info = self.phone_info()
                for x in info["list"]:
                    if x.get("id") == phone:
                        x["synced"] = login_stamp()
                        x["name"] = str(req.get("name") or x.get("name") or "a phone")[:60]
                self.settings["phones"] = info
                self.schedule_save()
                if self.book.mode == "settings":
                    self.book.left.update()
                    self.book.right.update()
            return out
        return {"ok": False, "why": "op"}

    def phone_sync(self, req):
        """A phone's logins and this PC's, put together: kept here, and sent back for the phone to keep."""
        st = self.store
        if not st.vault:
            return {"ok": False, "why": "none"}                 # Passwords aren't set up yet
        raw = base64.b64decode(st.vault)
        head = Vault.backup_info(raw)
        key = self.vault["key"] if self.vault is not None else base64.b64decode(st.vault_key) if st.vault_key else None
        if key is None:
            return {"ok": False, "why": "open"}                 # (an older journal: open Passwords once first)
        try:
            mine = self.vault["entries"] if self.vault is not None else Vault.open_with_key(raw, key)
        except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
            return {"ok": False, "why": "open"}
        theirs = []
        if req.get("vault"):
            try:
                theirs = Vault.open_with_key(base64.b64decode(req["vault"]), key)
            except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
                # sealed with your journal's old password: the phone asks for the new one, then tries again
                return {"ok": False, "why": "password", "vault": st.vault}
            if not isinstance(theirs, list):
                theirs = []
        gone = merge_gone(st.vault_gone, req.get("gone") if isinstance(req.get("gone"), dict) else {})
        merged = merge_logins(mine, theirs, gone)
        canon = lambda es: json.dumps(sorted(es, key=lambda e: e["id"]), sort_keys=True, ensure_ascii=False)
        if canon(merged) != canon(mine) or gone != st.vault_gone:
            st.vault_gone = gone
            self.phone_take(merged, key, head)
        return {"ok": True, "vault": st.vault, "gone": st.vault_gone}

    def phone_take(self, merged, key, head):
        """Keep what came from the phone: in the open Passwords if they're open (the same logins, changed in
        place), else sealed straight into the journal."""
        if self.vault is not None:
            entries = self.vault["entries"]
            new = {e["id"]: e for e in merged}
            keep = []
            for e in entries:
                n = new.pop(e["id"], None)
                if n is None:
                    continue                                    # deleted on the phone
                if n is not e:
                    e.clear()
                    e.update(n)
                keep.append(e)
            keep += list(new.values())
            entries[:] = keep
            if self.book.vault_sel and not any(e["id"] == self.book.vault_sel for e in entries):
                self.book.vault_sel = None
            self.vault_save()
            if self.book.mode == "passwords":
                left = self.book.left.content
                if isinstance(left, PasswordListContent):
                    left.rebuild()
                self.book.left.update()
                right = self.book.right.content
                if not (isinstance(right, PasswordDetailContent) and right.dirty()):
                    self.book.right.set_content(self.book.content_for(self.book.right))
        else:
            self.store.vault = base64.b64encode(Vault.seal(merged, key, base64.b64decode(head["salt"]))).decode()
            self.store.vault_sites = sorted({Autofill.tag(Autofill.base(h)) for e in merged for h in Autofill.login_hosts(e)})
            self.schedule_save()

    PHONE_APP = "https://github.com/morganbanet/my-journal/releases/latest/download/my-journal-phone.apk"

    def get_phone_app(self):
        """A QR code to download the phone app from the journal's latest release."""
        if self.asking or QApplication.activeModalWidget():
            return
        QrBox(self, self.book, "Get the phone app",
              "Scan this with your phone's camera to download My Journal for Android (it needs Android 11 or "
              "later). Open the download to install it: the first time, Android asks you to allow installing apps "
              "from your browser. Then choose pair a phone.", self.PHONE_APP).exec()

    def pair_phone(self):
        if self.asking or QApplication.activeModalWidget():
            return
        if QTcpServer is None:
            return
        info = self.phone_info()
        if not self.settings.get("phones"):
            self.settings["phones"] = info
            self.schedule_save()
        self.phone_pending = {"id": secrets.token_hex(8), "key": secrets.token_bytes(32), "box": None}
        self.phone_listen()
        if self.phone_server is None:
            self.phone_pending = None
            ConfirmBox.tell(self, self.book, "Can't pair a phone", "Something else on this PC is using the "
                            "network port My Journal needs. Try again after restarting your PC.")
            return
        text = PhoneLink.pair_text(info["pc"], self.phone_pending["id"], self.phone_pending["key"],
                                   self.phone_server.serverPort(), PhoneLink.addresses())
        box = PairBox(self, self.book, text)
        self.phone_pending["box"] = box
        self.asking = True
        try:
            box.exec()
        finally:
            self.asking = False
            self.phone_pending = None
            self.phone_listen()
        if box.paired_name:
            ConfirmBox.tell(self, self.book, "Phone paired", f"{box.paired_name} keeps a copy of your logins now, "
                            "and it and this journal keep each other up to date whenever it's on the same Wi-Fi "
                            "as this PC (with My Journal running).")
        if self.book.mode == "settings":
            self.book.render_spread()

    def forget_phone(self):
        phones = self.phone_list()
        if not phones or self.asking or QApplication.activeModalWidget():
            return
        if len(phones) == 1:
            ph = phones[0]
            if not ConfirmBox.ask(self, self.book, "Forget this phone?", f"{ph.get('name') or 'Your phone'} won't be "
                                  "kept up to date any more, and can't change your logins here. (It keeps the copy "
                                  "it has: remove the app there to delete it.)", yes="Forget it", no="Keep it"):
                return
        else:
            box = ChoiceBox(self, self.book, "Forget which phone?", "It won't be kept up to date any more.",
                            [(ph["id"], ph.get("name") or "a phone") for ph in phones], "Cancel")
            box.exec()
            ph = next((p for p in phones if p["id"] == box.choice), None)
            if ph is None:
                return
        info = self.phone_info()
        info["list"] = [x for x in info["list"] if x.get("id") != ph.get("id")]
        self.settings["phones"] = info
        self.schedule_save()
        self.phone_listen()
        if self.book.mode == "settings":
            self.book.render_spread()

    # -- filling logins in the browser
    AUTOFILL_RELOCK_MS = 5 * 60 * 1000

    def autofill_start(self):
        self.autofill_server = None
        self.autofill_relock = QTimer()      # unlocked from the browser with the book closed: lock again soon
        self.autofill_relock.setSingleShot(True)
        self.autofill_relock.setInterval(self.AUTOFILL_RELOCK_MS)
        self.autofill_relock.timeout.connect(self.autofill_lock_again)
        self.autofill_busy = False
        self.autofill_ok = None              # a fill already approved by typing the password
        self.menu_passes = {}                # the extension's menu, unlocked until the browser closes: {hash: key}
        if not QLocalServer:
            return
        Autofill.register(os.path.join(os.path.dirname(os.path.abspath(DATA_PATH)), "autofill"))
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)   # only this Windows user
        if not IS_WIN:
            QLocalServer.removeServer(Autofill.pipe_name())     # (only one copy runs: any socket there is a leftover)
        if server.listen(Autofill.pipe_name()):
            server.newConnection.connect(self.autofill_connected)
            self.autofill_server = server

    def autofill_connected(self):
        while self.autofill_server.hasPendingConnections():
            sock = self.autofill_server.nextPendingConnection()
            sock.setParent(self.autofill_server)
            buf = bytearray()

            def readable(sock=sock, buf=buf):
                buf += bytes(sock.readAll())
                if b"\n" in buf:
                    sock.readyRead.disconnect()
                    try:
                        req = json.loads(bytes(buf).split(b"\n", 1)[0].decode("utf-8"))
                    except ValueError:
                        req = {}
                    QTimer.singleShot(0, lambda: self.autofill_answer(sock, req))   # not inside Qt's socket code
                elif len(buf) > 65536:
                    sock.abort()
            sock.readyRead.connect(readable)
            sock.disconnected.connect(sock.deleteLater)
            if sock.bytesAvailable():
                readable()

    def autofill_theme(self):
        """The colours and fonts of the journal's pop-up boxes in the current theme, for the browser."""
        T = self.T
        c = note_tint(T, NOTE_COLORS["Cream"])
        hx = lambda q: QColor(q).name()
        seed = sum(map(ord, "confirm"))                        # the same tape the app's boxes wear
        tape = QColor(T.tabs[seed % 3])
        return {"kind": "rustic" if T.torn else "cafe" if T.cafe else "classic",
                "paper": hx(c), "top": hx(shade(c, 1.05)), "bottom": hx(shade(c, .95)),
                "border": hx(shade(c, .62 if T.cafe else .7)),
                "light": hx(T.paper_light), "dark": hx(mix(c, T.aged, .14)), "edge": hx(mix(c, T.aged, .28)),
                "line": hx(T.page_line), "ink": hx(T.ink), "pencil": hx(T.pencil), "red": hx(T.red),
                "red_hot": hx(shade(T.red, .88)), "red_edge": hx(shade(T.red, .7)), "paper_light": hx(T.paper_light),
                "on": hx(T.tabs[1]), "select": hx(T.select),
                "brass_hi": hx(shade(T.brass, 1.6)), "brass": hx(shade(T.brass, 1.05)), "brass_lo": hx(shade(T.brass, .6)),
                "brass_edge": hx(shade(T.brass, .5)), "clip_dark": hx(shade(T.brass, .7)), "clip_light": hx(shade(T.brass, 1.25)),
                "tape": hx(mix(tape, QColor("#ffffff"), .35)), "tape_line": hx(shade(tape, .8)), "dots": seed % 2 == 0,
                "head": self.fonts.head(T).family(), "head_bold": bool(T.cafe)}

    def autofill_answer(self, sock, req):
        try:
            reply = self.autofill_reply(req if isinstance(req, dict) else {})
        except Exception:
            reply = {"error": "failed"}
        try:
            reply["theme"] = self.autofill_theme()
            reply["pin"] = self.pin                  # (so it asks for "your PIN", not "your password")
        except Exception:
            pass
        try:
            if sock.state() == QLocalSocket.LocalSocketState.ConnectedState:
                sock.write(json.dumps(reply).encode("utf-8") + b"\n")
                sock.flush()
                sock.disconnectFromServer()
        except RuntimeError:
            pass                              # the browser gave up waiting

    def autofill_matches(self, host):
        return [{"id": e["id"], "site": e.get("site", ""), "user": e.get("user", "")}
                for e in sorted(self.vault["entries"], key=lambda e: (e.get("site") or "").lower())
                if Autofill.fits(e, host) and (e.get("password") or e.get("user"))]

    def autofill_settings(self):
        return {"ask": bool(self.settings.get("autofill_ask")), "locked": self.vault is None,
                "has_logins": bool(self.store.vault)}

    def autofill_set_ask(self, on):
        """Ask for the journal's password before every fill. Turning it off needs the password."""
        if on:
            self.settings["autofill_ask"] = True
        elif self.settings.get("autofill_ask"):
            if self.autofill_busy or self.asking:
                return self.autofill_settings()
            if self.journal_pw():
                self.autofill_busy = True
                try:
                    ok = self.ask_secret(self.book, "Stop asking before every fill?",
                                         "Logins will be filled in without asking while Passwords is unlocked. "
                                         "Type {it} to turn this off.", self.is_journal_pw_or_not, yes="Turn off")
                finally:
                    self.autofill_busy = False
                if not ok:
                    return self.autofill_settings()
            self.settings["autofill_ask"] = False
        self.schedule_save()
        return self.autofill_settings()

    def autofill_may(self, login, host, first_step=False, copying=False):
        """With "ask before every fill" on: the journal's password, once per fill (or copy). Unlocking from the
        browser counts for the fill right after it, and a fill on a username page counts for its password page."""
        if not self.settings.get("autofill_ask"):
            return True
        ok, now = self.autofill_ok, time.monotonic()
        self.autofill_ok = None
        if not copying and ok and now < ok["until"] and ok["id"] in (None, login["id"]):
            if first_step:
                self.autofill_ok = {"until": now + 120, "id": login["id"]}
            return True
        if self.autofill_busy or self.asking:
            return False
        site = (login.get("site") or "").strip() or Autofill.base(host)
        who = f" ({login['user']})" if login.get("user") else ""
        self.autofill_busy = True
        try:
            if copying:
                title, text, yes = "Copy this password?", f"My Journal will copy your password for {site}{who}.", "Copy it"
            else:
                title, text, yes = "Fill in your login?", f"My Journal will fill in your login for {site}{who}.", "Fill it in"
            ok = self.ask_secret(self.book, title, text + " Type {it}.", self.is_journal_pw_or_not, yes=yes)
        finally:
            self.autofill_busy = False
        if ok and first_step:
            self.autofill_ok = {"until": time.monotonic() + 120, "id": login["id"]}
        return bool(ok)

    def autofill_unlock(self, why):
        """Unlock Passwords for the browser. With the book closed, they lock again 5 minutes after the last use."""
        if self.vault is not None or self.vault_open():
            return True
        if self.autofill_busy or self.asking:
            return False
        self.autofill_busy = True
        try:
            if not self.vault_unlock(why=why):
                return False
        finally:
            self.autofill_busy = False
        self.autofill_ok = {"until": time.monotonic() + 60, "id": None}
        if not self.book.isVisible():
            self.autofill_relock.start()
        return True

    def menu_pass_open(self, token):
        """The menu was unlocked earlier this browser session: open Passwords with the key kept for it.
        False if there's no such pass (My Journal restarted, the menu was locked, or the password changed)."""
        h = hashlib.sha256(str(token or "").encode()).hexdigest()
        kept = self.menu_passes.get(h) if token else None
        if not kept:
            return False
        if self.vault is None:
            raw = base64.b64decode(self.store.vault or "")
            try:
                entries = Vault.open_with_key(raw, kept["key"])
            except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
                self.menu_passes.pop(h, None)         # locked with another password now
                return False
            self.vault = {"key": kept["key"], "salt": base64.b64decode(Vault.backup_info(raw)["salt"]), "entries": entries}
            if not self.book.isVisible():
                self.autofill_relock.start()
            if self.book.mode == "passwords":
                self.book.render_spread()
        elif self.autofill_relock.isActive():
            self.autofill_relock.start()
        return True

    def autofill_open_with(self, password):
        """Your journal's password (or PIN), typed in the extension's menu: right? Then Passwords open too, if locked.
        None if the logins are still on a separate password from an earlier version (open them in the app). Too many
        wrong PINs: how long there is to wait, in words."""
        why = self.is_it(password)
        if why is not None:
            return why if why is False else WrongPins.says(why) if isinstance(why, int) else False
        if self.vault is None:
            raw = base64.b64decode(self.store.vault)
            try:
                key = Vault.key_for(raw, password)
                entries = Vault.open_with_key(raw, key)
            except (BadPassword, ValueError, KeyError, TypeError, zlib.error):
                return None
            self.vault = {"key": key, "salt": base64.b64decode(Vault.backup_info(raw)["salt"]), "entries": entries}
            if not self.book.isVisible():
                self.autofill_relock.start()
            if self.book.mode == "passwords":
                self.book.render_spread()
        return True

    def autofill_list(self, url):
        """Every login (no passwords), for the extension's menu, marking those that fit the tab it's on."""
        if self.vault is None:
            return {"locked": True, "has_logins": bool(self.store.vault), "ask": bool(self.settings.get("autofill_ask"))}
        if self.autofill_relock.isActive():
            self.autofill_relock.start()
        host = Autofill.host_of(url) if url.lower().startswith(("https://", "http://")) else ""
        out = []
        for e in sorted(self.vault["entries"], key=lambda e: ((e.get("site") or "").lower(), (e.get("user") or "").lower())):
            link = (e.get("url") or "").strip()
            if link and "://" not in link:
                link = "https://" + link
            if not link.lower().startswith(("https://", "http://")):
                link = ""
            out.append({"id": e["id"], "site": e.get("site", ""), "user": e.get("user", ""), "url": link,
                        "fits": bool(host) and Autofill.fits(e, host)})
        return {"logins": out, "ask": bool(self.settings.get("autofill_ask"))}

    def autofill_reply(self, req):
        kind, url = req.get("type"), str(req.get("url") or "")
        if kind == "copy-new":               # one from the extension's password maker: copied like any password,
                                             # gone from the clipboard in 30 s
            pw = str(req.get("password") or "")[:400]
            self.copy_secret(pw, "Password", tip=False)
            return {"copied": bool(pw)}
        if kind == "settings":
            return self.autofill_settings()
        if kind == "set-ask":
            return self.autofill_set_ask(bool(req.get("on")))
        if kind == "list":                   # the extension's menu: your journal's password, once a browser session
            if not self.store.vault:
                return {"logins": [], "ask": bool(self.settings.get("autofill_ask"))}
            password = str(req.get("password") or "")
            if not password:
                if self.menu_pass_open(req.get("pass")):
                    return self.autofill_list(url)
                return {"need_password": True}
            opened = self.autofill_open_with(password)
            if opened is None:
                return {"error": "older"}
            if isinstance(opened, str):
                return {"need_password": True, "wrong": True, "wait": opened}
            if not opened:
                return {"need_password": True, "wrong": True}
            token = secrets.token_urlsafe(32)        # the browser keeps this in memory until it closes
            self.menu_passes[hashlib.sha256(token.encode()).hexdigest()] = {"key": self.vault["key"], "salt": self.vault["salt"]}
            return dict(self.autofill_list(url), **{"pass": token})
        if kind == "menu-open":
            return {"ok": self.menu_pass_open(req.get("pass"))}
        if kind == "menu-lock":
            self.menu_passes.pop(hashlib.sha256(str(req.get("pass") or "").encode()).hexdigest(), None)
            return {"ok": True}
        if kind == "copy":
            if self.vault is None and not self.menu_pass_open(req.get("pass")):
                return {"locked": True}
            login = next((e for e in self.vault["entries"] if e.get("id") == req.get("id")), None)
            if not login:
                return {}
            if req.get("what") == "user":
                self.copy_secret(login.get("user", ""), "Username", tip=False)
                return {"copied": "user"}
            if not self.autofill_may(login, "", copying=True):
                return {"error": "cancelled"}
            self.copy_secret(login.get("password", ""), "Password", tip=False)
            return {"copied": "password"}
        host = Autofill.host_of(url)
        if not host or not url.lower().startswith(("https://", "http://")):
            return {"logins": []}
        if kind in ("check", "save", "never"):
            names = req.get("names") if isinstance(req.get("names"), list) else []
            return self.autofill_saving(kind, url, host, str(req.get("user") or ""), str(req.get("password") or ""), names)
        if not self.store.vault:
            return {"logins": []}
        if kind == "query":
            if self.vault is None:
                return {"locked": True} if Autofill.tag(Autofill.base(host)) in self.store.vault_sites else {"logins": []}
            return {"logins": self.autofill_matches(host), "ask": bool(self.settings.get("autofill_ask"))}
        if kind == "unlock":
            if not self.autofill_unlock(f"To fill in your login on {host}."):
                return {"logins": []}
            return {"logins": self.autofill_matches(host), "ask": bool(self.settings.get("autofill_ask"))}
        if kind == "fill":
            if self.vault is None:
                return {"locked": True}
            login = next((e for e in self.vault["entries"] if e.get("id") == req.get("id")), None)
            if not login or not Autofill.fits(login, host):
                return {"logins": []}
            local = host in ("localhost", "127.0.0.1", "[::1]") or host.endswith(".localhost")
            if not url.lower().startswith("https://") and not local:
                return {"error": "insecure"}
            if not self.autofill_may(login, host, first_step=bool(req.get("first_step"))):
                return {"error": "cancelled"}
            if self.autofill_relock.isActive():
                self.autofill_relock.start()
            return {"user": login.get("user", ""), "password": login.get("password", "")}
        return {"error": "unknown"}

    def autofill_same_user(self, host, user, password=None):
        """The saved login for this site and username. Failing that, one saved without a username but
        with this password: signing in again fills its username in, instead of making a second one. And a
        sign-in with no username (a "verify it's you" page asks only for the password) is the saved login
        with that password."""
        fits = [e for e in self.vault["entries"] if Autofill.fits(e, host)]
        same = next((e for e in fits if (e.get("user") or "").strip().casefold() == user.strip().casefold()), None)
        if same is None and user.strip() and password:
            same = next((e for e in fits if not (e.get("user") or "").strip() and e.get("password") == password), None)
        if same is None and not user.strip() and password:
            same = next((e for e in fits if e.get("password") == password), None)
        return same

    def autofill_saving(self, kind, url, host, user, password, names=()):
        """A sign-in the browser just sent: is it new? Save it (or its new password), or never ask for this site."""
        site = Autofill.base(host)
        name = Autofill.page_name(host, names) or Autofill.site_name(host).replace("-", " ")
        name = name.lower()                     # (named like the rest: "google", "open university")
        never = self.settings.setdefault("autofill_never", [])
        if kind == "never":
            if Autofill.tag(site) not in never:
                never.append(Autofill.tag(site))
                self.schedule_save()
            return {"ok": True}
        if not password or Autofill.tag(site) in never:
            return {}
        if kind == "check":
            if self.vault is None:             # locked: going by the site alone (one there? then it's saved)
                if self.store.vault and Autofill.tag(site) in self.store.vault_sites:
                    return {}
                return {"offer": "save", "site": name}
            e = self.autofill_same_user(host, user, password)
            if e is None:
                return {"offer": "save", "site": name}
            if e.get("password") == password and (e.get("user") or "").strip():
                return {}
            return {"offer": "update", "site": e.get("site") or name}
        # save
        if not self.autofill_unlock(f"To save your login for {name} in My Journal."):
            return {}
        from urllib.parse import urlsplit
        parts = urlsplit(url)
        e = self.autofill_same_user(host, user, password)
        updated = e is not None
        if e is None:
            e = {"id": new_id(), "site": name, "user": user, "password": password,
                 "url": f"{parts.scheme}://{parts.netloc}", "notes": ""}
            self.vault["entries"].append(e)
        elif e.get("password") == password and (e.get("user") or "").strip():
            return {"saved": True, "updated": False}
        old = {} if not updated else dict(e)
        if user.strip() and not (e.get("user") or "").strip():
            e["user"] = user
        e["password"] = password
        e["changed"] = dt.date.today().isoformat()
        stamp_login(e, old)
        e["edited"] = login_stamp()
        self.vault_save()
        self.save_now()
        if self.book.mode == "passwords":
            self.book.render_spread()
        return {"saved": True, "updated": updated}

    def autofill_lock_again(self):
        if not self.book.isVisible() and self.book_locked:   # (opened for the browser while the journal's locked)
            self.vault_lock()

    def autofill_setup(self):
        """Add the extension to a browser: pick one of the browsers on this computer, and My Journal opens
        it at the right page with what to pick already copied, so it's a click or two there."""
        title = "Fill logins in your browser"
        found = Autofill.browsers()
        if not found:
            ConfirmBox.tell(self, self.book, title,
                            "My Journal can fill logins in Chrome, Edge, Brave, Vivaldi, Chromium and Firefox, "
                            "but none of them is installed here.", ok="Close")
            return
        box = ChoiceBox(self, self.book, title, "Which browser should My Journal fill your logins in?",
                        [(key, name) for key, name, _, _ in found])
        if box.exec() != QDialog.DialogCode.Accepted or not box.choice:
            return
        key, name, page, exe = next(b for b in found if b[0] == box.choice)
        if key == "firefox":
            try:
                path = Autofill.firefox_package(os.path.join(os.path.dirname(os.path.abspath(DATA_PATH)), "autofill"))
            except OSError:
                ConfirmBox.tell(self, self.book, title, "My Journal couldn't make the extension for Firefox.", ok="Close")
                return
            steps = ("Firefox only keeps extensions that Mozilla has checked, so My Journal's is added for as "
                     "long as Firefox stays open:\n"
                     "1. On the page that opens, click Load Temporary Add-on.\n"
                     "2. Paste into the file name box (the file is copied for you) and press Enter.\n"
                     "After Firefox restarts, come back here to add it again.")
        else:
            path = Autofill.extension_dir()
            steps = (f"Add My Journal to {name} once:\n"
                     "1. On the page that opens, turn on Developer mode"
                     + (" (on the left)" if key == "edge" else " (top right)") + ".\n"
                     "2. Click Load unpacked.\n"
                     "3. Paste into the folder box (the folder is copied for you) and choose Select Folder.\n"
                     f"After that, signing in to a site you've a login for, My Journal offers to fill it in.")
        if ConfirmBox.ask(self, self.book, f"My Journal in {name}", steps, yes=f"Open {name}", no="Close"):
            QApplication.clipboard().setText(path)
            if not QProcess.startDetached(exe, [page]):
                ConfirmBox.tell(self, self.book, title, f"My Journal couldn't open {name}. Open it yourself, and "
                                f"go to {page} there.", ok="Close")

    def quit(self):
        self.save_now()
        self.clear_copied()
        self.quitting = True        # windows close for good now, instead of tucking away
        if self.tray:
            self.tray.hide()
        self.qapp.exit(0)


def main():
    if sys.platform == "win32":
        try:  # its own taskbar entry instead of grouping with Python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MyJournal.App")
        except Exception:
            pass
    if IS_LINUX and os.environ.get("WAYLAND_DISPLAY") and os.environ.get("DISPLAY") \
            and not os.environ.get("QT_QPA_PLATFORM"):
        import ctypes.util                           # (X11 through XWayland, if Qt's X11 part can load: it needs this)
        if ctypes.util.find_library("xcb-cursor"):
            os.environ["QT_QPA_PLATFORM"] = "xcb;wayland"   # Wayland won't let windows (or notes) be put where
                                                            # you left them; still Wayland if X11 won't open
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    qapp = QApplication(sys.argv)
    qapp.setDesktopFileName("my-journal")            # Linux: the menu entry's icon and name for the window
    qapp.setApplicationName("My Journal")
    name = local_name("MyJournal-" + uuid.uuid5(uuid.NAMESPACE_URL, os.path.abspath(DATA_PATH)).hex[:12])
    if QLocalSocket:                                 # already running (maybe in the tray)? bring it up
        sock = QLocalSocket()
        sock.connectToServer(name)
        if sock.waitForConnected(400):
            sock.write(b"show")
            sock.waitForBytesWritten(400)
            sock.disconnectFromServer()
            return
    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.CreateMutexW(None, False, "MyJournalAppMutex")
        except Exception:
            pass
    holder = {}
    if QLocalServer:
        QLocalServer.removeServer(name)              # clear a leftover from a crash
        server = QLocalServer()

        def knock():
            server.nextPendingConnection()
            if "app" in holder:
                holder["app"].show_main()
            elif QApplication.activeModalWidget():    # still asking for the password
                QApplication.activeModalWidget().raise_()
                QApplication.activeModalWidget().activateWindow()
        server.newConnection.connect(knock)
        server.listen(name)
    app = holder["app"] = App(qapp, startup="--startup" in sys.argv)
    if QLocalServer:
        app.server = server
    report = os.environ.get("JOURNAL_SELFTEST")        # for checking a packaged build: write a report, then quit
    if report:
        def selftest():
            with open(report, "w", encoding="utf-8") as f:
                json.dump({"version": APP_VERSION, "frozen": bool(FROZEN), "data": DATA_PATH,
                           "data_encrypted": open(DATA_PATH, "rb").read().startswith(Vault.LOCKED),
                           "sounds": {k: [fx.status().name for fx in v][:1] + [len(v)] for k, v in app.sounds.effects.items()},
                           "folder": app.store.place.folder, "folder_offline": app.store.offline,
                           "tray": bool(app.tray and app.tray.isVisible()), "book": app.book.isVisible(),
                           "fonts": [app.fonts.hand.family(), app.fonts.script.family()]}, f, indent=1)
            app.quit()
        QTimer.singleShot(4000, selftest)
    sys.exit(qapp.exec())


if __name__ == "__main__":
    main()
