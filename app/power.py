"""Listens for Windows shutdown / sleep via a hidden window (Win32)."""
import ctypes, threading, logging
from ctypes import wintypes as wt

log = logging.getLogger("power")
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
WM_QUERYENDSESSION, WM_ENDSESSION, WM_POWERBROADCAST = 0x11, 0x16, 0x218
PBT_APMSUSPEND, PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND = 0x4, 0x12, 0x7
WM_WTSSESSION_CHANGE, WTS_SESSION_LOCK, WTS_SESSION_UNLOCK = 0x2B1, 0x7, 0x8


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON), ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]


u32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
u32.DefWindowProcW.restype = LRESULT
u32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
u32.CreateWindowExW.restype = wt.HWND
u32.ShutdownBlockReasonCreate.argtypes = [wt.HWND, wt.LPCWSTR]
u32.ShutdownBlockReasonDestroy.argtypes = [wt.HWND]
u32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]


def watch(on_shutdown, on_suspend, on_resume, on_lock=None, on_unlock=None):
    """Start a thread that fires the callbacks on shutdown / sleep / resume."""
    def run():
        done = {"shutdown": False}

        def proc(hwnd, msg, wp, lp):
            try:
                if msg == WM_QUERYENDSESSION:
                    if not done["shutdown"]:
                        done["shutdown"] = True
                        u32.ShutdownBlockReasonCreate(hwnd, "Turning off the LED strip…")
                        on_shutdown()
                        u32.ShutdownBlockReasonDestroy(hwnd)
                    return 1
                if msg == WM_ENDSESSION:
                    return 0
                if msg == WM_WTSSESSION_CHANGE:
                    if wp == WTS_SESSION_LOCK and on_lock:
                        on_lock()
                    elif wp == WTS_SESSION_UNLOCK and on_unlock:
                        on_unlock()
                    return 0
                if msg == WM_POWERBROADCAST:
                    if wp == PBT_APMSUSPEND:
                        on_suspend()
                    elif wp in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                        on_resume()
                    return 1
            except Exception:
                log.exception("power proc")
            return u32.DefWindowProcW(hwnd, msg, wp, lp)

        cb = WNDPROC(proc)
        run.cb = cb  # keep a reference
        hinst = k32.GetModuleHandleW(None)
        wc = WNDCLASS(lpfnWndProc=cb, hInstance=hinst, lpszClassName="LumenPowerWatcher")
        u32.RegisterClassW(ctypes.byref(wc))
        # invisible top-level window (not message-only: it must receive broadcasts)
        hwnd = u32.CreateWindowExW(0, "LumenPowerWatcher", "Lumen power", 0, 0, 0, 0, 0, None, None, hinst, None)
        # get notified among the last -> other apps close first, BLE stays alive
        k32.SetProcessShutdownParameters(0x100, 0)
        try:  # lock / unlock notifications (Windows + L)
            ctypes.WinDLL("wtsapi32").WTSRegisterSessionNotification(wt.HWND(hwnd), 0)
        except Exception:
            log.exception("WTSRegisterSessionNotification")
        msg = wt.MSG()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u32.TranslateMessage(ctypes.byref(msg))
            u32.DispatchMessageW(ctypes.byref(msg))

    threading.Thread(target=run, daemon=True, name="power").start()
