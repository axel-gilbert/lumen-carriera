"""Automatic updates from the GitHub releases of this repository.

At startup and every few hours, Lumen asks GitHub for the latest release. If its version
is newer than the running one, it downloads Lumen-Setup.exe and runs it silently; the
installer closes Lumen, updates it and starts it again.
"""
import json, os, re, subprocess, tempfile, threading, time, logging, urllib.request

log = logging.getLogger("update")
REPO = "axel-gilbert/lumen-carriera"
ASSET = "Lumen-Setup.exe"
CHECK_EVERY = 6 * 3600

try:
    from _version import __version__ as VERSION  # written by build.ps1
except Exception:
    VERSION = "dev"


def _ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "")[:3]) or (0,)


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Lumen-updater", "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def latest():
    """(version, download_url) of the latest release, or None."""
    with _get(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
        rel = json.load(r)
    url = next((a["browser_download_url"] for a in rel.get("assets", []) if a.get("name") == ASSET), None)
    return (rel.get("tag_name", ""), url) if url else None


class Updater:
    def __init__(self, enabled=lambda: True, on_status=lambda msg: None, before_install=lambda: None):
        self.enabled = enabled
        self.on_status = on_status
        self.before_install = before_install
        self.available = None
        if VERSION != "dev":
            threading.Thread(target=self._loop, daemon=True, name="updater").start()

    def _loop(self):
        time.sleep(45)  # let Lumen connect to the strip first
        while True:
            if self.enabled():
                try:
                    self.check_and_install()
                except Exception as e:
                    log.info("update check failed: %s", e)
            time.sleep(CHECK_EVERY)

    def check_and_install(self):
        info = latest()
        if not info or _ver(info[0]) <= _ver(VERSION):
            return False
        tag, url = info
        self.available = tag
        log.info("updating %s -> %s", VERSION, tag)
        self.on_status(f"Updating to {tag}…")
        folder = tempfile.mkdtemp(prefix="lumen-update-")
        path = os.path.join(folder, ASSET)
        with _get(url, timeout=120) as r, open(path, "wb") as f:
            while chunk := r.read(1 << 16):
                f.write(chunk)
        if os.path.getsize(path) < 1_000_000:
            raise RuntimeError("downloaded installer looks too small")
        self.before_install()
        # the installer closes Lumen and installs the new version; once it is done,
        # start Lumen again next to the clock (a second copy is harmless: single instance)
        import sys
        exe = sys.executable if getattr(sys, "frozen", False) else None
        cmd = f'start "" /wait "{path}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /UPDATE=1'
        if exe:
            cmd += f' & start "" "{exe}" --tray'
        # pass one string: a list would get its quotes escaped as \" which cmd.exe does not understand
        subprocess.Popen(f'cmd.exe /d /c "{cmd}"', creationflags=0x00000200 | 0x08000000)  # new group, no window
        return True
