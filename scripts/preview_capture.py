"""Capture screenshots of all main application pages."""
import os
import sys
from pathlib import Path

# BASE_DIR setup
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont

from services.container import AppContext
from ui.styles import APP_STYLESHEET
from ui.windows.main_window import MainWindow

def capture_all():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET)
    
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    
    ctx = AppContext()
    win = MainWindow(ctx)
    win.resize(1280, 800)
    win.show()
    app.processEvents()
    
    out_dir = Path("screenshots")
    out_dir.mkdir(exist_ok=True)
    
    for i, (name, page) in enumerate(win.pages):
        win.sidebar.setCurrentRow(i)
        app.processEvents()
        clean_name = f"{i+1}_{name.lower().replace(' ', '_').replace('/', '_')}.png"
        pixmap = win.grab()
        pixmap.save(str(out_dir / clean_name))
        print(f"Captured {clean_name}")
        
    win.close()
    ctx.close()
    print("All captures completed.")

if __name__ == "__main__":
    capture_all()
