"""Responsive branded startup screen; shows real phases, never a fake percent."""
from __future__ import annotations
import os
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "4"
import multiprocessing as mp
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QThread, QTimer, Signal, Slot, QObject
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QVBoxLayout, QProgressBar, QMessageBox


def asset_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / "assets" / name


class StartupWorker(QThread):
    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            # Load image/native dependencies off the UI thread so the splash stays responsive.
            from app import MainWindow
            self.loaded.emit(MainWindow)
        except Exception:
            self.failed.emit(traceback.format_exc()[-4000:])


class StartupSplash(QWidget):
    """Quiet light-table start screen using the user's static brand artwork."""
    def __init__(self):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(520, 390)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet("""
            QWidget#splash { background:#f5f1f7; color:#302438;
                font-family:'Segoe UI'; border:1px solid #e2d8e8; border-radius:18px; }
            QLabel#logo { background:#ffffff; border:1px solid #ece5f0; border-radius:20px; }
            QLabel#brand { color:#574571; font-size:25px; font-weight:700; }
            QLabel#tagline { color:#766b7e; font-size:13px; }
            QLabel#status { color:#574571; font-size:13px; }
            QProgressBar { border:0; border-radius:4px; background:#e7dfea;
                min-height:7px; max-height:7px; }
            QProgressBar::chunk { background:#796195; border-radius:4px; }
        """)
        self.setObjectName("splash")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 20)
        layout.setSpacing(9)
        layout.addStretch(1)
        self.logo = QLabel()
        self.logo.setObjectName("logo")
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo.setFixedSize(184, 184)
        pixmap = QPixmap(str(asset_path("Repic-logo.png")))
        if not pixmap.isNull():
            self.logo.setPixmap(pixmap.scaled(QSize(156, 156), Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation))
        else:
            self.logo.setText("Repic Vision")
        layout.addWidget(self.logo, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(3)
        self.brand = QLabel("Repic Vision")
        self.brand.setObjectName("brand")
        self.brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.brand)
        self.tagline = QLabel("کارگاه آفلاین ترمیم تصویر")
        self.tagline.setObjectName("tagline")
        self.tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.tagline)
        layout.addSpacing(8)
        self.status = QLabel("آماده‌سازی برنامه…")
        self.status.setObjectName("status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)
        self.progress = QProgressBar()
        # Module loading has no reliable total duration; an indeterminate bar is
        # honest, unlike a fabricated 0-to-100 percentage.
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        layout.addStretch(1)

    def set_status(self, message):
        self.status.setText(message)
        QApplication.processEvents()

    def finish(self):
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.status.setText("آماده")
        QApplication.processEvents()


class StartupController(QObject):
    """Receives worker results on Qt's GUI thread before creating widgets."""
    def __init__(self, app, splash, icon):
        super().__init__()
        self.app = app
        self.splash = splash
        self.icon = icon
        self.window = None
        self.worker = StartupWorker(self)
        self.worker.loaded.connect(self.show_main_window)
        self.worker.failed.connect(self.show_failure)

    @Slot(object)
    def show_main_window(self, window_class):
        self.splash.set_status("ساخت محیط برنامه…")
        try:
            self.window = window_class()
            if self.icon.is_file():
                self.window.setWindowIcon(QIcon(str(self.icon)))
            self.window.show()
            self.app.processEvents()
            self.splash.finish()
            QTimer.singleShot(300, self.splash.close)
            if "--smoke-test" in sys.argv:
                QTimer.singleShot(1200, self.app.quit)
        except Exception:
            self.show_failure(traceback.format_exc()[-4000:])

    @Slot(str)
    def show_failure(self, message):
        self.splash.close()
        QMessageBox.critical(None, "راه‌اندازی Repic Vision ناموفق بود", message)
        self.app.exit(1)

    def start(self):
        self.splash.set_status("بارگذاری اجزای تصویر و رابط…")
        self.worker.start()


def center_on_screen(widget, app):
    screen = app.primaryScreen()
    if screen is not None:
        widget.move(screen.availableGeometry().center() - widget.rect().center())


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("RepicVision")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    icon = asset_path("RepicVision.ico")
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    splash = StartupSplash()
    center_on_screen(splash, app)
    splash.show()
    app.processEvents()
    controller = StartupController(app, splash, icon)
+    app._repic_startup_controller = controller
+    QTimer.singleShot(80, controller.start)
+    return app.exec()
+
+
+if __name__ == "__main__":
+    mp.freeze_support()
+    sys.exit(main())
