"""Interview Desk: local Windows interview-assistance prototype."""
from datetime import datetime
import json
from pathlib import Path
import queue
import sys
import threading

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMainWindow, QPlainTextEdit, QProgressBar, QPushButton,
    QSlider, QSplitter, QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from audio import record_audio
from capture import set_capture_exclusion
from engine import AssistantWorker, CHAT_MODEL, EMBED_MODEL, read_document

ROOT = Path(__file__).parent


class InterviewDesk(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Interview Desk")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(1040, 780)
        self.events = queue.Queue()
        self.worker = AssistantWorker(self.events)
        self.session = 0
        self.audio_stop = None
        self.audio_thread = None
        self.history = []

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(22, 18, 22, 18)
        self.setCentralWidget(central)

        header = QLabel("Interview Desk")
        header.setObjectName("title")
        layout.addWidget(header)
        subtitle = QLabel("Local transcription · Resume context · Suggested answers")
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)

        controls = QHBoxLayout()
        self.listen = QPushButton("Start listening")
        self.listen.clicked.connect(self.toggle_listening)
        controls.addWidget(self.listen)
        self.source = QComboBox()
        self.source.addItems(["System output", "Microphone"])
        controls.addWidget(self.source)
        self.auto = QCheckBox("Auto-draft after speech")
        self.auto.setChecked(True)
        controls.addWidget(self.auto)
        cancel = QPushButton("Cancel response")
        cancel.clicked.connect(self.cancel_jobs)
        controls.addWidget(cancel)
        layout.addLayout(controls)

        capture_row = QHBoxLayout()
        self.exclude = QCheckBox("Exclude this window from supported captures")
        self.exclude.setChecked(True)
        self.exclude.toggled.connect(self.apply_exclusion)
        capture_row.addWidget(self.exclude)
        self.pin = QCheckBox("Always on top")
        self.pin.setChecked(True)
        self.pin.toggled.connect(self.change_pin)
        capture_row.addWidget(self.pin)
        layout.addLayout(capture_row)
        self.capture_status = QLabel()
        self.capture_status.setWordWrap(True)
        layout.addWidget(self.capture_status)

        splitter = QSplitter()
        layout.addWidget(splitter, 1)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 10, 0)
        tabs = QTabWidget()
        left_layout.addWidget(tabs, 1)

        profile = QWidget()
        profile_layout = QVBoxLayout(profile)
        self.filepath = QLineEdit()
        self.filepath.setPlaceholderText("Paste a resume file path: PDF, DOCX, TXT")
        profile_layout.addWidget(self.filepath)
        load = QPushButton("Load resume file")
        load.clicked.connect(self.load_resume)
        profile_layout.addWidget(load)
        self.resume = QPlainTextEdit()
        self.resume.setPlaceholderText("Or paste your actual resume text here.")
        profile_layout.addWidget(self.resume)
        tabs.addTab(profile, "Resume")
        self.jd = QPlainTextEdit()
        self.jd.setPlaceholderText("Paste the job description.")
        tabs.addTab(self.jd, "Job description")
        self.transcript = QPlainTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setPlaceholderText("Detected speech appears here.")
        tabs.addTab(self.transcript, "Transcript")

        self.question = QPlainTextEdit()
        self.question.setPlaceholderText("Type a question or edit detected speech.")
        self.question.setMaximumHeight(100)
        left_layout.addWidget(QLabel("Question"))
        left_layout.addWidget(self.question)
        self.answer_button = QPushButton("Answer now")
        self.answer_button.clicked.connect(self.answer_manually)
        left_layout.addWidget(self.answer_button)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(10, 0, 0, 0)
        right_layout.addWidget(QLabel("Suggested answer"))
        self.answer = QTextBrowser()
        self.answer.setOpenExternalLinks(False)
        self.answer.setPlaceholderText("Your answer will stream here.")
        right_layout.addWidget(self.answer)
        self.timing = QLabel("")
        right_layout.addWidget(self.timing)
        splitter.addWidget(right)
        splitter.setSizes([440, 560])

        tuning = QHBoxLayout()
        tuning.addWidget(QLabel("Speech threshold"))
        self.threshold = QSlider(Qt.Orientation.Horizontal)
        self.threshold.setRange(1, 100)
        self.threshold.setValue(30)
        self.threshold.setToolTip("Lower for quiet speech; higher to ignore background sound.")
        tuning.addWidget(self.threshold)
        tuning.addWidget(QLabel("Audio level"))
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setMaximumWidth(160)
        tuning.addWidget(self.level)
        layout.addLayout(tuning)

        footer = QHBoxLayout()
        model_check = QPushButton("Check models")
        model_check.clicked.connect(self.check_models)
        footer.addWidget(model_check)
        self.model_status = QLabel(f"Answers: {CHAT_MODEL} · Search: {EMBED_MODEL} · Speech: tiny.en")
        self.model_status.setWordWrap(True)
        footer.addWidget(self.model_status, 1)
        save = QPushButton("Save session")
        save.clicked.connect(self.save_session)
        footer.addWidget(save)
        clear = QPushButton("Clear session")
        clear.clicked.connect(self.clear_session)
        footer.addWidget(clear)
        layout.addLayout(footer)
        self.status = QLabel("Ready. Test a typed question first.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.setStyleSheet(ROOT.joinpath("style.qss").read_text(encoding="utf-8"))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_events)
        self.timer.start(60)
        QTimer.singleShot(200, self.check_models)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.apply_exclusion)

    def apply_exclusion(self, *_):
        accepted, message = set_capture_exclusion(int(self.winId()), self.exclude.isChecked())
        self.capture_status.setText(message)
        self.capture_status.setStyleSheet("color: #9fc9b3;" if accepted else "color: #ffb4a6;")

    def change_pin(self, enabled):
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        self.show()

    def snapshot(self):
        return {
            "resume": self.resume.toPlainText(),
            "jd": self.jd.toPlainText(),
        }

    def submit(self, task):
        task.update(
            session=self.session,
            profile=self.snapshot(),
            history=list(self.history[-4:]),
        )
        if not self.worker.submit(task):
            self.status.setText("Queue full. This question was skipped. Pause audio or use Answer now.")
            return False
        return True

    def check_models(self):
        self.submit({"kind": "check"})

    def load_resume(self):
        try:
            text = read_document(self.filepath.text())
            self.resume.setPlainText(text)
            self.status.setText("Resume loaded. Paste the job description next.")
        except Exception as error:
            self.status.setText(f"Could not load resume: {error}")

    def answer_manually(self):
        question = self.question.toPlainText().strip()
        if question:
            self.submit({"kind": "text", "question": question})
        else:
            self.status.setText("Type a question first.")

    def toggle_listening(self):
        if self.audio_stop is not None:
            self.stop_listening()
            return
        if sys.platform != "win32":
            self.status.setText("Live audio capture in this project requires Windows.")
            return
        stop = threading.Event()
        self.audio_stop = stop
        session = self.session
        threshold = self.threshold.value() / 10000
        source = self.source.currentText()

        def emit(kind, value):
            self.events.put((session, kind, value))

        def on_segment(samples):
            emit("audio", samples)

        self.audio_thread = threading.Thread(
            target=record_audio,
            args=(source, threshold, stop, emit, on_segment),
            daemon=True,
        )
        self.audio_thread.start()
        self.listen.setText("Stop listening")
        self.source.setEnabled(False)
        self.threshold.setEnabled(False)
        self.status.setText("Opening audio device…")

    def stop_listening(self):
        if self.audio_stop is not None:
            self.audio_stop.set()
        self.listen.setText("Stopping audio…")
        self.listen.setEnabled(False)

    def cancel_jobs(self):
        self.worker.cancel_all()
        self.status.setText("Cancellation requested. A blocked local request may need its timeout.")

    def clear_session(self):
        if self.audio_stop is not None:
            self.audio_stop.set()
        self.worker.cancel_all()
        self.session += 1
        self.history = []
        self.transcript.clear()
        self.question.clear()
        self.answer.clear()
        self.timing.clear()
        self.level.setValue(0)
        self.status.setText("Session cleared. Resume and job description are available for the next question.")

    def poll_events(self):
        # The GUI alone reads and changes Qt widgets.
        for _ in range(100):
            try:
                session, kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "capture_stopped":
                self.audio_stop = None
                self.listen.setText("Start listening")
                self.listen.setEnabled(True)
                self.source.setEnabled(True)
                self.threshold.setEnabled(True)
                self.level.setValue(0)
                continue
            if session != self.session:
                continue
            if kind == "audio":
                if self.audio_stop is not None and not self.audio_stop.is_set():
                    self.submit({"kind": "audio", "samples": value, "auto": self.auto.isChecked()})
            elif kind == "transcript":
                self.transcript.appendPlainText(value + "\n")
                if not self.question.hasFocus():
                    self.question.setPlainText(value)
            elif kind == "answer_start":
                self.answer.clear()
                self.timing.setText("")
                self.status.setText("Writing an answer…")
            elif kind == "answer_chunk":
                cursor = self.answer.textCursor()
                cursor.movePosition(QTextCursor.MoveOperation.End)
                cursor.insertText(value)
                self.answer.setTextCursor(cursor)
                self.answer.ensureCursorVisible()
            elif kind == "answer_done":
                self.history.extend([
                    {"role": "user", "content": value["question"]},
                    {"role": "assistant", "content": value["answer"]},
                ])
                self.timing.setText(f"Answer completed in {value['seconds']:.1f} seconds")
                self.status.setText("Answer ready.")
            elif kind == "models":
                missing = [
                    name for name in (CHAT_MODEL, EMBED_MODEL)
                    if name not in value and name.split(":")[0] not in value
                ]
                self.model_status.setText(
                    "Missing: " + ", ".join(missing) if missing
                    else f"Ready: {CHAT_MODEL} · {EMBED_MODEL} · Speech downloads on first use"
                )
            elif kind == "level":
                self.level.setValue(value)
            elif kind in {"error", "status"}:
                self.status.setText(value)
            elif kind == "idle" and self.status.text() == "Processing…":
                self.status.setText("Ready.")

    def save_session(self):
        folder = ROOT / "sessions"
        try:
            folder.mkdir(exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            path = folder / f"session-{stamp}.json"
            path.write_text(json.dumps({
                "transcript": self.transcript.toPlainText(),
                "conversation": self.history,
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            self.status.setText(f"Saved session to {path}")
        except Exception as error:
            self.status.setText(f"Could not save session: {error}")

    def closeEvent(self, event):
        if self.audio_stop is not None:
            self.audio_stop.set()
        self.worker.cancel_all()
        self.worker.shutdown.set()
        super().closeEvent(event)


if __name__ == "__main__":
    application = QApplication(sys.argv)
    application.setStyle("Fusion")
    window = InterviewDesk()
    window.show()
    sys.exit(application.exec())
