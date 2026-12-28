"""Network guard for the offline tests (job 9, DECISIONS.md D-100). Test tooling only; the app never imports it.

Put on PYTHONPATH by app/tests/offline/no_network.sh, so every Python process of the app and the pipeline (the server, the
pose script, the helpers) loads it at start-up. It refuses any connection, name lookup or datagram to a host other than
this computer, and writes one line per attempt (pid, call, target, the innermost frames of the caller) to the file in
CA_NET_GUARD_LOG, so a test can show that nothing even tried to reach the network. Loopback and Unix sockets pass.
Then it runs the interpreter's own sitecustomize (Homebrew Python has one), which this file would otherwise shadow.
"""
import errno
import os
import socket
import sys
import traceback

_LOG = os.environ.get("CA_NET_GUARD_LOG")
_LOCAL_NAMES = {"localhost", "127.0.0.1", "::1", "", None}


def _is_local(host):
    if isinstance(host, bytes):
        host = host.decode("latin-1", "replace")
    if host in _LOCAL_NAMES:
        return True
    h = str(host).strip("[]").lower()
    return h.startswith("127.") or h == "::1" or h == "localhost" or h.endswith(".localhost")


def _record(call, target):
    if not _LOG:
        return
    where = " < ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in traceback.extract_stack()[-6:-2][::-1])
    try:
        with open(_LOG, "a") as fh:
            fh.write(f"{os.getpid()}\t{call}\t{target!r}\t{os.path.basename(sys.argv[0]) if sys.argv else ''}\t{where}\n")
    except OSError:
        pass


def _refuse(call, target):
    _record(call, target)
    raise OSError(errno.ENETUNREACH, f"network blocked by the offline test guard ({call} {target!r})")


_getaddrinfo, _gethostbyname, _connect, _connect_ex, _sendto = (socket.getaddrinfo, socket.gethostbyname,
                                                                socket.socket.connect, socket.socket.connect_ex,
                                                                socket.socket.sendto)


def getaddrinfo(host, *a, **k):
    if not _is_local(host):
        _refuse("getaddrinfo", host)
    return _getaddrinfo(host, *a, **k)


def gethostbyname(host):
    if not _is_local(host):
        _refuse("gethostbyname", host)
    return _gethostbyname(host)


def _inet_target(sock, addr):
    return sock.family in (socket.AF_INET, socket.AF_INET6) and isinstance(addr, tuple) and not _is_local(addr[0])


def connect(self, addr):
    if _inet_target(self, addr):
        _refuse("connect", addr)
    return _connect(self, addr)


def connect_ex(self, addr):
    if _inet_target(self, addr):
        _record("connect_ex", addr)
        return errno.ENETUNREACH
    return _connect_ex(self, addr)


def sendto(self, data, *args):
    addr = args[-1] if args else None
    if _inet_target(self, addr):
        _refuse("sendto", addr)
    return _sendto(self, data, *args)


socket.getaddrinfo, socket.gethostbyname = getaddrinfo, gethostbyname
socket.socket.connect, socket.socket.connect_ex, socket.socket.sendto = connect, connect_ex, sendto

# chain to the next sitecustomize on the path (Homebrew's), as if this file were not here
_here = os.path.dirname(os.path.abspath(__file__))
try:
    import importlib.machinery
    import importlib.util
    _spec = importlib.machinery.PathFinder.find_spec(
        "sitecustomize", [p for p in sys.path if os.path.abspath(p or ".") != _here])
    if _spec is not None and _spec.loader is not None:
        _mod = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
except Exception:  # noqa: BLE001  (a broken chained file must not hide the guard)
    pass
