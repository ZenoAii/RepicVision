# Subject: offline photo-restoration workbench for Persian-speaking Windows users.
# Design: a lilac photographic light-table, not a dashboard. Two equal image wells
# carry the visual hierarchy; controls live in a compact tool panel.
# Tokens: ink #302438, paper #f4f0f6, lilac #574571, border #d6ccde,
# sage #7fa074. Segoe UI for controls, Segoe UI Semibold for headings.
# Signature: side-by-side before/after wells with truthful engine status.
from __future__ import annotations
import os
for _key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "4"
import multiprocessing as mp
import sys
import time
import uuid
import threading
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QSize, QUrl
from PySide6.QtGui import QImageReader, QPixmap, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QListWidget, QTabWidget, QComboBox,
    QSpinBox, QDoubleSpinBox, QFormLayout, QProgressBar, QMessageBox,
    QSplitter, QFrame, QInputDialog, QScrollArea,
)
from engine import (Settings, data_dir, image_files, EXTENSIONS, MAX_FILE_BYTES,
                    MAX_INPUT_PIXELS, MAX_OUTPUT_PIXELS, MAX_SIDE, VERSION)
from models import model_dir, model_status
from jobs import batch_main, clean_staging

STYLE = """
QWidget { background:#f4f0f6; color:#302438; font-family:'Segoe UI'; font-size:14px; }
QMainWindow { background:#f4f0f6; }
QLabel#title { font-size:27px; font-weight:700; color:#574571; }
QLabel#caption { color:#675772; }
QFrame#well { background:#e9e2ed; border:1px solid #d6ccde; border-radius:14px; }
QFrame#well QLabel { background:transparent; }
QLabel#image { background:#e2d9e7; border-radius:10px; color:#675772; }
QPushButton { padding:9px 14px; background:#574571; color:#fff;
 border:0; border-radius:8px; min-height:20px; }
QPushButton:disabled { background:#cec4d6; color:#796b83; }
QPushButton:hover { background:#705688; }
QPushButton#quiet { background:#e4dbea; color:#493655; }
QListWidget,QComboBox,QSpinBox,QDoubleSpinBox { background:#fff;
 border:1px solid #d6ccde; border-radius:6px; padding:6px; }
QListWidget::item { padding:9px 4px; }
QListWidget::item:selected { background:#ddd0e7; color:#302438; }
QTabWidget::pane { border:0; }
QTabBar::tab { padding:10px 18px; background:#e6deec; }
QTabBar::tab:selected { background:#574571; color:white; }
QProgressBar { border:0; background:#e1d7e7; border-radius:5px;
 min-height:15px; text-align:center; }
QProgressBar::chunk { background:#7fa074; border-radius:5px; }
"""

ALGORITHMS = [
    ("کاهش نویز • Non-local Means", "nlm",
     "کاهش نویز واقعی، بدون وزن عصبی. قدرت زیاد ممکن است بافت را صاف کند."),
    ("رفع تاری • Wiener", "wiener",
     "رفع تاری با PSF انتخابی شما. شعاع یا نوع تاری اشتباه می‌تواند هاله بسازد."),
    ("رفع تاری • Richardson-Lucy", "rl",
     "رفع تاری تکرارشونده با PSF انتخابی. تکرار زیاد نویز را تقویت می‌کند."),
    ("کاهش نویز عصبی • NAFNet SIDD", "nafnet-sidd",
     "شبکه عصبی محلی، نیازمند وزن رسمی SIDD width64 و PyTorch. وزن همراه این سورس نیست."),
    ("رفع تاری عصبی • NAFNet GoPro", "nafnet-gopro",
     "شبکه عصبی محلی، نیازمند وزن رسمی GoPro width32. اجرای قطعه‌ای با NAFNetLocal یکسان نیست."),
]


class InstallWorker(QThread):
    result = Signal(bool, str)

    def __init__(self, model_id, path, digest):
        super().__init__()
        self.args = (model_id, path, digest)

    def run(self):
        try:
            from install_model import install
            install(*self.args)
            self.result.emit(True, "وزن ثبت شد؛ اعتبار معماری هنگام اولین پردازش بررسی می‌شود.")
        except Exception as exc:
            self.result.emit(False, str(exc)[:600])


class ImageWell(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setObjectName("well")
        self.pixmap = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.addWidget(QLabel(title))
        self.label = QLabel("تصویری انتخاب نشده")
        self.label.setTextFormat(Qt.PlainText)
        self.label.setObjectName("image")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setMinimumSize(220, 220)
        layout.addWidget(self.label, 1)

    def clear(self, text):
        self.pixmap = None
        self.label.clear()
        self.label.setText(text)

    def set_image(self, path, output=False):
        try:
            path = Path(path)
            if path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError()
            reader = QImageReader(str(path))
            reader.setAutoTransform(True)
            size = reader.size()
            if (not size.isValid() or size.width() * size.height() >
                    (MAX_OUTPUT_PIXELS if output else MAX_INPUT_PIXELS)
                    or max(size.width(), size.height()) > (MAX_SIDE * 4 if output else MAX_SIDE)):
                raise ValueError()
            reader.setScaledSize(size.scaled(QSize(1400, 1400), Qt.KeepAspectRatio))
            image = reader.read()
            if image.isNull():
                raise ValueError()
            self.pixmap = QPixmap.fromImage(image)
            self.render()
        except Exception:
            self.clear("پیش‌نمایش موجود نیست؛ اندازه یا فرمت فایل را بررسی کنید")

    def render(self):
        if self.pixmap is not None:
            self.label.setPixmap(self.pixmap.scaled(
                self.label.size() - QSize(12, 12), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.render()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Repic Vision {VERSION} | کاملاً محلی")
        self.resize(1280, 850)
        self.setMinimumSize(960, 660)
        self.setAcceptDrops(True)
        self.files = []
        self.outputs = {}
        self.errors = []
        self.process = None
        self.retiring = []
        self.connection = None
        self.installer = None
        self.deadline_start = 0
        self.index = 0
        self.completed = False
        self.last_output = data_dir() / "output"
        self.setStyleSheet(STYLE)
        self.build_ui()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(80)
        self.algorithm_changed()
        from transactions import recover_abandoned
        threading.Thread(target=recover_abandoned, args=(data_dir() / "output",), daemon=True).start()

    def build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 16)
        title = QLabel("Repic Vision")
        title.setObjectName("title")
        layout.addWidget(title)
        subtitle = QLabel("کارگاه ترمیم عکس • بدون ارسال تصویر و بدون API")
        subtitle.setObjectName("caption")
        layout.addWidget(subtitle)
        split = QSplitter()
        side = QWidget()
        tools = QVBoxLayout(side)
        tools.setContentsMargins(0, 0, 8, 0)
        self.tabs = QTabWidget()
        queue_page = QWidget()
        qlayout = QVBoxLayout(queue_page)
        self.add_button = QPushButton("افزودن عکس")
        self.add_button.clicked.connect(self.add_files)
        self.folder_button = QPushButton("افزودن پوشه")
        self.folder_button.setObjectName("quiet")
        self.folder_button.clicked.connect(self.add_folder)
        qlayout.addWidget(self.add_button)
        qlayout.addWidget(self.folder_button)
        self.queue = QListWidget()
        self.queue.currentRowChanged.connect(self.preview)
        qlayout.addWidget(self.queue, 1)
        self.clear_button = QPushButton("پاک‌کردن صف")
        self.clear_button.setObjectName("quiet")
        self.clear_button.clicked.connect(self.clear_queue)
        qlayout.addWidget(self.clear_button)
        self.tabs.addTab(queue_page, "تصاویر")
        algorithm_page = QWidget()
        alayout = QVBoxLayout(algorithm_page)
        alayout.addWidget(QLabel("الگوریتم را خودتان انتخاب کنید"))
        self.algorithm = QComboBox()
        for name, key, _ in ALGORITHMS:
            self.algorithm.addItem(name, key)
        self.algorithm.currentIndexChanged.connect(self.algorithm_changed)
        alayout.addWidget(self.algorithm)
        self.description = QLabel()
        self.description.setWordWrap(True)
        alayout.addWidget(self.description)
        self.ready = QLabel()
        self.ready.setWordWrap(True)
        alayout.addWidget(self.ready)
        self.install_button = QPushButton("افزودن وزن رسمی از فایل محلی")
        self.install_button.clicked.connect(self.install_weight)
        alayout.addWidget(self.install_button)
        form = QFormLayout()
        self.scale = QComboBox()
        self.scale.addItems(["1x (پیشنهادی)", "2x Lanczos", "3x Lanczos", "4x Lanczos"])
        form.addRow("مقیاس خروجی", self.scale)
        self.strength = QSpinBox()
        self.strength.setRange(1, 30)
        self.strength.setValue(8)
        form.addRow("قدرت کاهش نویز", self.strength)
        self.psf = QComboBox()
        self.psf.addItems(["Gaussian", "Motion افقی"])
        form.addRow("نوع تاری تخمینی", self.psf)
        self.radius = QDoubleSpinBox()
        self.radius.setRange(0.3, 5)
        self.radius.setSingleStep(0.1)
        self.radius.setValue(1.2)
        form.addRow("شعاع Gaussian", self.radius)
        self.motion = QSpinBox()
        self.motion.setRange(3, 31)
        self.motion.setSingleStep(2)
        self.motion.setValue(9)
        form.addRow("طول Motion", self.motion)
        self.balance = QDoubleSpinBox()
        self.balance.setDecimals(4)
        self.balance.setRange(0.0001, 0.5)
        self.balance.setSingleStep(0.001)
        self.balance.setValue(0.01)
        form.addRow("تنظیم Wiener", self.balance)
        self.iterations = QSpinBox()
        self.iterations.setRange(1, 40)
        self.iterations.setValue(12)
        form.addRow("تکرار Richardson-Lucy", self.iterations)
        self.tile = QComboBox()
        self.tile.addItems(["128", "256", "384"])
        self.tile.setCurrentIndex(1)
        form.addRow("اندازه قطعه عصبی", self.tile)
        self.device = QComboBox()
        self.device.addItems(["CPU", "CUDA"])
        form.addRow("دستگاه مدل عصبی", self.device)
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 30)
        self.timeout.setValue(10)
        form.addRow("مهلت هر عکس (دقیقه)", self.timeout)
        alayout.addLayout(form)
        note = QLabel("اندازه پیش‌نمایش محدود است؛ خروجی کامل PNG ذخیره می‌شود.\n"
                      "مدل‌های تحقیقاتی دیگر هنوز پیاده‌سازی نشده‌اند؛ تب نمایشی ندارند.")
        note.setWordWrap(True)
        alayout.addWidget(note)
        alayout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(algorithm_page)
        self.tabs.addTab(scroll, "الگوریتم‌ها")
        tools.addWidget(self.tabs, 1)
        self.run_button = QPushButton("شروع پردازش")
        self.run_button.clicked.connect(self.run_batch)
        self.run_button.setEnabled(False)
        tools.addWidget(self.run_button)
        self.cancel_button = QPushButton("توقف پردازش")
        self.cancel_button.setObjectName("quiet")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(lambda: self.stop("متوقف شد؛ خروجی‌های کامل حفظ شدند."))
        tools.addWidget(self.cancel_button)
        split.addWidget(side)
        preview = QWidget()
        p = QVBoxLayout(preview)
        p.setContentsMargins(0, 0, 0, 0)
        wells = QHBoxLayout()
        self.before = ImageWell("تصویر ورودی")
        self.after = ImageWell("نتیجه پردازش")
        wells.addWidget(self.before)
        wells.addWidget(self.after)
        p.addLayout(wells, 1)
        self.comparison = QLabel("خروجی بدون تغییر، ترمیم موفق شمرده نمی‌شود.")
        self.comparison.setWordWrap(True)
        p.addWidget(self.comparison)
        self.open_button = QPushButton("بازکردن پوشه خروجی")
        self.open_button.setObjectName("quiet")
        self.open_button.clicked.connect(self.open_output)
        p.addWidget(self.open_button)
        split.addWidget(preview)
        split.setSizes([335, 905])
        layout.addWidget(split, 1)
        self.progress = QProgressBar()
        layout.addWidget(self.progress)
        self.status = QLabel("آماده • تصاویر را بکشید و اینجا رها کنید")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

    def algorithm_changed(self):
        key = self.algorithm.currentData()
        self.description.setText(ALGORITHMS[self.algorithm.currentIndex()][2])
        neural = key.startswith("nafnet")
        self.install_button.setEnabled(neural and self.installer is None)
        if neural:
            available, message = model_status(key)
            self.ready.setText(message)
        else:
            available = True
            self.ready.setText("آماده • روش کلاسیک، نه مدل عصبی")
        for w in (self.psf, self.radius, self.motion):
            w.setEnabled(key in ("wiener", "rl"))
        self.balance.setEnabled(key == "wiener")
        self.iterations.setEnabled(key == "rl")
        self.strength.setEnabled(not neural)
        self.tile.setEnabled(neural)
        self.device.setEnabled(neural)
        self.run_button.setEnabled(bool(self.files) and available and self.process is None and not self.retiring)

    def add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "انتخاب تصاویر", "", "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)")
        self.add_paths(paths)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "انتخاب پوشه")
        if folder:
            try:
                self.add_paths(image_files(Path(folder)))
            except OSError as e:
                self.status.setText(str(e))

    def add_paths(self, paths):
        if self.process is not None:
            return
        existing = set(self.files)
        for path in paths:
            path = Path(path)
            if len(self.files) >= 200:
                self.status.setText("حداکثر ۲۰۰ تصویر در هر صف")
                break
            try:
                name = str(path.resolve())
                if (path.is_file() and not path.is_symlink()
                        and path.suffix.lower() in EXTENSIONS and name not in existing):
                    self.files.append(name)
                    existing.add(name)
                    self.queue.addItem(path.name)
            except OSError:
                continue
        if self.queue.currentRow() < 0 and self.files:
            self.queue.setCurrentRow(0)
        self.algorithm_changed()

    def clear_queue(self):
        self.files.clear()
        self.outputs.clear()
        self.queue.clear()
        self.before.clear("تصویری انتخاب نشده")
        self.after.clear("تصویری انتخاب نشده")
        self.progress.setValue(0)
        self.algorithm_changed()

    def preview(self, index):
        if 0 <= index < len(self.files):
            path = self.files[index]
            self.before.set_image(path)
            info = self.outputs.get(path)
            if info:
                self.after.set_image(info["output"], output=True)
                report = info["report"]
                self.comparison.setText(report["warning"])
            else:
                self.after.clear("در انتظار پردازش")

    def set_busy(self, busy):
        for w in (self.tabs, self.add_button, self.folder_button, self.clear_button):
            w.setEnabled(not busy)
        self.run_button.setEnabled(not busy and bool(self.files))
        self.cancel_button.setEnabled(busy)
        if not busy:
            self.algorithm_changed()

    def run_batch(self):
        if self.process is not None or self.retiring or not self.files:
            return
        settings = Settings(
            algorithm=self.algorithm.currentData(), scale=self.scale.currentIndex() + 1,
            strength=self.strength.value(), psf=("gaussian" if self.psf.currentIndex() == 0 else "motion"),
            radius=self.radius.value(), motion_length=self.motion.value(), balance=self.balance.value(),
            iterations=self.iterations.value(), tile=int(self.tile.currentText()),
            device=self.device.currentText().lower())
        try:
            settings.validate()
            self.last_output = data_dir() / "output" / (
                datetime.now().strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:8])
            self.last_output.mkdir(parents=True, exist_ok=False)
            context = mp.get_context("spawn")
            self.connection, child = context.Pipe(duplex=False)
            self.process = context.Process(
                target=batch_main, args=(child, self.files.copy(), str(self.last_output), asdict(settings)),
                daemon=True)
            self.process.start()
            child.close()
        except Exception as exc:
            self.cleanup()
            QMessageBox.warning(self, "شروع پردازش ناموفق", str(exc))
            return
        self.outputs.clear()
        self.errors.clear()
        self.completed = False
        self.index = 0
        self.deadline_start = time.monotonic()
        self.progress.setValue(0)
        self.set_busy(True)
        self.status.setText("شروع پردازش محلی در فرایند جداگانه")
        self.preview(self.queue.currentRow())

    def poll(self):
        for process, output in self.retiring[:]:
            if not process.is_alive():
                process.join()
                process.close()
                clean_staging(output)
                self.retiring.remove((process, output))
                self.algorithm_changed()
        if self.process is None:
            return
        try:
            # Bound work per UI tick even if the worker emits many messages.
            for _ in range(50):
                if not self.connection.poll():
                    break
                event = self.connection.recv()
                kind = event["event"]
                if kind == "begin":
                    self.index = event["index"]
                    self.deadline_start = time.monotonic()
                elif kind == "progress":
                    self.progress.setValue(int((self.index * 100 + event["value"]) / len(self.files)))
                    self.status.setText(f"{self.index + 1}/{len(self.files)} • {event['message']}")
                elif kind == "result":
                    self.outputs[event["source"]] = event
                    self.queue.item(self.files.index(event["source"])).setText(
                        ("بدون تغییر: " if event["report"]["unchanged"] else "پردازش شد: ")
                        + Path(event["source"]).name)
                    self.preview(self.queue.currentRow())
                elif kind == "error":
                    self.errors.append(f"{Path(event['source']).name}: {event['message']}")
                    self.queue.item(self.files.index(event["source"])).setText(
                        "خطا: " + Path(event["source"]).name)
                elif kind == "fatal":
                    self.errors.append(event["message"])
                    self.stop("پردازش با خطا متوقف شد.")
                    return
                elif kind == "complete":
                    self.completed = True
            if self.completed and not self.process.is_alive():
                self.finish()
            elif not self.process.is_alive() and not self.connection.poll():
                self.stop("فرایند پردازش ناگهانی متوقف شد؛ اندازه تصویر و حافظه را بررسی کنید.")
            elif time.monotonic() - self.deadline_start > self.timeout.value() * 60:
                self.stop("مهلت عکس تمام شد؛ صف متوقف شد. مقیاس یا اندازه قطعه را کاهش دهید.")
        except (EOFError, OSError):
            if self.completed:
                self.finish()
            else:
                self.stop("ارتباط با پردازشگر قطع شد؛ خروجی‌های کامل حفظ شدند.")

    def cleanup(self):
        if self.process is not None:
            if self.process.pid is not None:
                if self.process.is_alive():
                    self.process.terminate()
                    self.process.join(timeout=0.3)
                    if self.process.is_alive():
                        self.process.kill()
                self.process.join(timeout=0.3)
            if self.process.is_alive():
                self.retiring.append((self.process, self.last_output))
            else:
                self.process.close()
                clean_staging(self.last_output)
        self.process = None
        if self.connection is not None:
            self.connection.close()
        self.connection = None

    def stop(self, message):
        self.cleanup()
        self.set_busy(False)
        self.status.setText(message)

    def finish(self):
        self.cleanup()
        self.set_busy(False)
        self.progress.setValue(100)
        unchanged = sum(e["report"]["unchanged"] for e in self.outputs.values())
        self.status.setText(f"{len(self.outputs)} خروجی • {unchanged} بدون تغییر • {len(self.errors)} خطا")
        if self.errors:
            QMessageBox.warning(self, "گزارش خطاها", "\n".join(self.errors[:8]))

    def install_weight(self):
        key = self.algorithm.currentData()
        if not key.startswith("nafnet") or self.installer is not None:
            return
        file, _ = QFileDialog.getOpenFileName(self, "وزن رسمی مطابق مدل انتخابی", "", "Checkpoint (*.pth)")
        if not file:
            return
        digest, ok = QInputDialog.getText(
            self, "بررسی یکپارچگی وزن",
            "SHA-256 ثبت‌شده هنگام دریافت از منبع مورد اعتماد را وارد کنید.\n"
            "هش به‌تنهایی رسمی بودن یا بی‌خطر بودن فایل را ثابت نمی‌کند.")
        if not ok:
            return
        self.installer = InstallWorker(key, file, digest.strip().lower())
        self.install_button.setEnabled(False)
        self.installer.result.connect(lambda success, text: self.status.setText(text))
        self.installer.finished.connect(self.install_finished)
        self.installer.start()
        self.status.setText("کپی و بررسی وزن در پس‌زمینه")

    def install_finished(self):
        self.installer.deleteLater()
        self.installer = None
        self.algorithm_changed()

    def open_output(self):
        try:
            self.last_output.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_output)))
        except OSError as exc:
            self.status.setText(str(exc))

    def dragEnterEvent(self, event):
        if self.process is None and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.add_paths([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    def closeEvent(self, event):
        if self.installer is not None and self.installer.isRunning():
            self.status.setText("ثبت وزن در حال انجام است؛ پس از اتمام پنجره را ببندید.")
            event.ignore()
            return
        self.cleanup()
        if self.retiring:
            QTimer.singleShot(100, self.close)
            event.ignore()
            return
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("RepicVision")
    app.setLayoutDirection(Qt.RightToLeft)
    QImageReader.setAllocationLimit(128)
    window = MainWindow()
    window.show()
    if "--smoke-test" in sys.argv:
        QTimer.singleShot(1500, app.quit)
    return app.exec()


if __name__ == "__main__":
    mp.freeze_support()
    sys.exit(main())
