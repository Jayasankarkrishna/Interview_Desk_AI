"""Request capture exclusion for this process's own top-level window."""
import ctypes
from ctypes import wintypes
import sys


def set_capture_exclusion(window_id, enabled):
    if sys.platform != "win32":
        return False, "Capture exclusion requires Windows."
    if enabled and sys.getwindowsversion().build < 19041:
        return False, "Full exclusion requires Windows 10 version 2004 or later."
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
    user32.GetWindowDisplayAffinity.argtypes = [
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD)
    ]
    user32.GetWindowDisplayAffinity.restype = wintypes.BOOL
    expected = 0x11 if enabled else 0
    if not user32.SetWindowDisplayAffinity(int(window_id), expected):
        return False, f"Windows rejected the setting (error {ctypes.get_last_error()})."
    actual = wintypes.DWORD()
    if not user32.GetWindowDisplayAffinity(int(window_id), ctypes.byref(actual)):
        return False, "The window setting could not be read back."
    if actual.value != expected:
        return False, "Windows reported a different capture setting."
    if enabled:
        return True, "Windows accepted exclusion. Verify it from the receiving device."
    return True, "Capture exclusion is off."
