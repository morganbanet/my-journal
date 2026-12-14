"""My Journal's go-between for the browser extension.

The browser starts this program and talks to it over stdin/stdout (Chrome's "native messaging": each
message is 4 bytes of length, then JSON). It passes each request on to the running My Journal app over a
local pipe that only this Windows user can open, and passes the answer back. It keeps nothing itself.
"""
import ctypes
import getpass
import hashlib
import json
import os
import struct
import sys
import threading

DATA = os.environ.get("JOURNAL_DATA")


def pipe_name():
    if os.environ.get("MYJOURNAL_AUTOFILL_PIPE"):
        return os.environ["MYJOURNAL_AUTOFILL_PIPE"]
    name = "MyJournalAutofill-" + getpass.getuser()
    if DATA:                    # a copy pointed at other data (tests) has a pipe of its own
        name += "-" + hashlib.sha256(os.path.abspath(DATA).encode("utf-8")).hexdigest()[:10]
    return name


PIPE = r"\\.\pipe" + "\\" + pipe_name()
out_lock = threading.Lock()


def send(msg):
    data = json.dumps(msg).encode("utf-8")
    with out_lock:
        sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
        sys.stdout.buffer.flush()


def let_app_come_forward(f):
    """The browser started us, so we may let My Journal bring its password box to the front."""
    try:
        import msvcrt
        pid = ctypes.c_ulong()
        handle = msvcrt.get_osfhandle(f.fileno())
        if ctypes.windll.kernel32.GetNamedPipeServerProcessId(ctypes.c_void_p(handle), ctypes.byref(pid)):
            ctypes.windll.user32.AllowSetForegroundWindow(pid.value)
    except Exception:
        pass


def ask_app(req):
    try:
        f = open(PIPE, "r+b", buffering=0)
    except OSError:
        return {"error": "no-app"}            # My Journal isn't running
    try:
        if req.get("type") == "unlock":
            let_app_come_forward(f)
        f.write(json.dumps(req).encode("utf-8") + b"\n")
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = f.read(65536)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode("utf-8")) if buf.strip() else {"error": "no-answer"}
    except (OSError, ValueError):
        return {"error": "no-answer"}
    finally:
        f.close()


def handle(msg):
    reply = ask_app(msg.get("req") or {})
    reply["rid"] = msg.get("rid")
    send(reply)


def main():
    stdin = sys.stdin.buffer
    while True:
        head = stdin.read(4)
        if len(head) < 4:
            return                             # the browser closed the connection
        size = struct.unpack("<I", head)[0]
        if size > 1 << 20:
            return
        try:
            msg = json.loads(stdin.read(size).decode("utf-8"))
        except ValueError:
            continue
        threading.Thread(target=handle, args=(msg,)).start()     # answers still on their way finish first


if __name__ == "__main__":
    main()
