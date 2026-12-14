# !/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ANADOCTORFADY v2 - entry only. Run: python main.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
def main():
    # moved-data guard BEFORE any database import. No pointer
    # (fresh install included) proceeds normally; a pointer whose
    # drive/folder is missing stops here with Retry/Choose/Exit and
    # never creates an empty database.
    from src.ui.data_location_startup import ensure_data_location
    if not ensure_data_location():
        return
    from src.models.database import init_db
    from src.ui.shell import App
    init_db()
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    App().mainloop()
if __name__ == "__main__":
    main()
