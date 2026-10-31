"""Lightweight entry point so the animated splash appears before app imports."""
from __future__ import annotations
import os
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "4"
import multiprocessing as mp
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QIcon, QMovie
from PySide6.QtWidgets import QApplication, QWidget, QLabel, QVBoxLayout, QProgressBar, QMessageBox

_main_window = None


def asset_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / "assets" / name


class StartupSplash(QWidget):
    """Animated brand splash; progress marks completed startup milestones."""
    def __init__(self):
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setFixedSize(560, 420)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet("""
            QWidget { background:#f4f0f6; color:#302438; font-family:'Segoe UI'; }
            QLabel#brand { color:#574571; font-size:26px; font-weight:700; }
            QLabel#status { color:#675772; font-size:14px; }
            QLabel#percent { color:#574571; font-size:13px; font-weight:600; }
            QProgressBar { border:0; border-radius:5px; background:#e1d7e7;
                min-height:12px; max-height:12px; text-align:center; }
            QProgressBar::chunk { background:#7fa074; border-radius:5px; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        self.animation = QLabel()
        self.animation.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.animation.setFixedSize(520, 300)
        self.animation.setStyleSheet("background:#e9e2ed;border-radius:14px;")
        layout.addWidget(self.animation, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.brand = QLabel("Repic Vision")
        self.brand.setObjectName("brand")
        self.brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.brand)
        self.status = QLabel("آماده‌سازی برنامه…")
        self.status.setObjectName("status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status)
        row = QWidget()
        row_layout = QVBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.percent = QLabel("۰٪")
        self.percent.setObjectName("percent")
        self.percent.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row_layout.addWidget(self.progress)
        row_layout.addWidget(self.percent)
        layout.addWidget(row)
        self.movie = None
        gif = asset_path("splash.gif")
        if gif.is_file():
            self.movie = QMovie(str(gif))
            self.movie.setCacheMode(QMovie.CacheMode.CacheAll)
            if self.movie.jumpToFrame(0):
                frame_size = self.movie.currentImage().size()
                if frame_size.isValid():
                    self.movie.setScaledSize(frame_size.scaled(QSize(520, 300), Qt.AspectRatioMode.KeepAspectRatio))
            self.animation.setMovie(self.movie)
            self.movie.start()
        else:
            self.animation.setText("Repic Vision")
            self.animation.setStyleSheet("font-size:32px;color:#574571;background:#e9e2ed;border-radius:14px;")

    @staticmethod
    def persian_digits(value):
        return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

    def update_stage(self, value, message):
        value = max(self.progress.value(), min(100, int(value)))
        self.progress.setValue(value)
        self.percent.setText(self.persian_digits(value) + "٪")
        self.status.setText(message)
        QApplication.processEvents()


def main():
    global _main_window
    app = QApplication(sys.argv)
    app.setApplicationName("RepicVision")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    icon = asset_path("RepicVision.ico")
    if icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))

    splash = StartupSplash()
    splash.show()
    app.processEvents()  # paint the first frame before importing heavy modules

    def initialize():
        global _main_window
        try:
            splash.update_stage(12, "بارگذاری اجزای اصلی…")
            # Importing app loads image-processing dependencies. Keep it after the
            # splash has been shown so the user sees real startup activity.
            from app import MainWindow
            splash.update_stage(62, "ساخت پنجره و آماده‌سازی تنظیمات…")
            _main_window = MainWindow()
            splash.update_stage(88, "نمایش محیط برنامه…")
            _main_window.show()
            if icon.is_file():
                _main_window.setWindowIcon(QIcon(str(icon)))
            app.processEvents()
            splash.update_stage(100, "آماده")
            QTimer.singleShot(450, splash.close)
            if "--smoke-test" in sys.argv:
                QTimer.singleShot(1500, app.quit)
        except Exception:
            splash.close()
            QMessageBox.critical(None, "راه‌اندازی Repic Vision ناموفق بود",
                                 "برنامه هنگام شروع با خطا روبه‌رو شد:\n\n" + traceback.format_exc()[-4000:])
            app.exit(1)

    QTimer.singleShot(80, initialize)
    return app.exec()


if __name__ == "__main__":
    mp.freeze_support()
    sys.exit(main())
