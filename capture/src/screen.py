from __future__ import annotations

import os
from PIL import Image

_MSS_AVAILABLE = False
try:
    import mss
    _MSS_AVAILABLE = True
except ImportError:
    pass


class ScreenGrabber:
    def __init__(self):
        self._mss = mss.mss() if _MSS_AVAILABLE else None

    def grab(self) -> Image.Image:
        if self._mss:
            monitor = self._mss.monitors[1]
            sct_img = self._mss.grab(monitor)
            return Image.frombytes("RGB", sct_img.size, sct_img.rgb)
        raise RuntimeError("No screen capture backend available (install mss)")
