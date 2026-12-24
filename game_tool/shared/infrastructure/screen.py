import ctypes
import sys
from ctypes import wintypes

import cv2
import mss
import numpy as np


def capture(region=None):
    with mss.mss() as capturer:
        if region is None:
            region = next(
                (
                    monitor
                    for monitor in capturer.monitors[1:]
                    if monitor["left"] == 0 and monitor["top"] == 0
                ),
                capturer.monitors[1],
            )
        image = np.asarray(capturer.grab(region))
        return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR), dict(region)


def visible_windows():
    """Remember the desktop z-order before showing the region selector."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    windows = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback_type
    def collect(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            rect = wintypes.RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                windows.append((hwnd, (rect.left, rect.top, rect.right, rect.bottom)))
        return True

    user32.EnumWindows(collect, 0)
    return windows


def source_window(windows, region):
    x = region["left"] + region["width"] // 2
    y = region["top"] + region["height"] // 2
    return next(
        (
            hwnd
            for hwnd, (left, top, right, bottom) in windows
            if left <= x < right and top <= y < bottom
        ),
        None,
    )


def source_visible(hwnd, region):
    if not hwnd or sys.platform != "win32":
        return True
    user32 = ctypes.windll.user32
    if not user32.IsWindow(hwnd) or user32.IsIconic(hwnd):
        return False
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    for fx, fy in ((0.1, 0.1), (0.9, 0.1), (0.5, 0.5), (0.1, 0.9), (0.9, 0.9)):
        point = wintypes.POINT(
            round(region["left"] + region["width"] * fx),
            round(region["top"] + region["height"] * fy),
        )
        at_point = user32.WindowFromPoint(point)
        if user32.GetAncestor(at_point, 2) != hwnd:
            return False
    return True
