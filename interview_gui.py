import sys
import pyttsx3
import requests
import speech_recognition as sr
import datetime
import os
import re

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QTextEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QLineEdit, QMessageBox, QProgressBar,
    QFileDialog
)
from PyQt5.QtGui import QPalette, QColor, QFont, QPixmap
from PyQt5.QtCore import Qt

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


# Text-to-Speech
engine = pyttsx3.init()
engine.setProperty("rate", 150)

def ask_ollama(prompt):
    response = requests.post(
        'http://localhost:11434/api/generate',
        json={'model': 'llama3', 'prompt': prompt, 'stream': False}
    )
    return response.json()['response']


class InterviewApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Interview Taker")
        self.setGeometry(200, 100, 850, 750)

        self.question_count = 0
        self.questions = []
        self.answers = []
        self.feedbacks = []

        self.final_feedback = ""
        self.rating_out_of_10 = 0

        self.init_ui()
        self.set_dark_theme()

    def init_ui(self):
        layout = QVBoxLayout()

        title = QLabel("AI Interview Practice")
        title.setFont(QFont("Arial", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        self.field_input = QLineEdit()
        self.field_input.setPlaceholderText("Enter the interview field (e.g., Python, ML)...")
        layout.addWidget(self.field_input)

        self.start_button = QPushButton("Start Interview")
        self.start_button.clicked.connect(self.start_interview)
        layout.addWidget(self.start_button)

        self.progress = QProgressBar()
        self.progress.setMaximum(10)
        layout.addWidget(self.progress)

        self.question_display = QTextEdit()
        self.question_display.setReadOnly(True)
        layout.addWidget(self.question_display)

        self.answer_input = QTextEdit()
        self.answer_input.setPlaceholderText("Type or use voice to answer...")
        layout.addWidget(self.answer_input)

        voice_btns = QHBoxLayout()
        self.voice_button = QPushButton("🎤 Voice Input")
        self.voice_button.clicked.connect(self.record_voice)
        voice_btns.addWidget(self.voice_button)

        self.next_button = QPushButton("Next Question")
        self.next_button.clicked.connect(self.next_question)
        self.next_button.setEnabled(False)
        voice_btns.addWidget(self.next_button)

        layout.addLayout(voice_btns)

        self.feedback_display = QTextEdit()
        self.feedback_display.setReadOnly(True)
        layout.addWidget(self.feedback_display)

        self.rating_bar = QProgressBar()
        self.rating_bar.setMaximum(10)
        self.rating_bar.setValue(0)
        self.rating_bar.setFormat("Overall Rating: %v/10")
        layout.addWidget(self.rating_bar)

        self.star_label = QLabel("")
        self.star_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.star_label)

        self.setLayout(layout)

    def set_dark_theme(self):
        dark_palette = QPalette()
        dark_palette.setColor(QPalette.Window, QColor(30, 30, 30))
        dark_palette.setColor(QPalette.WindowText, Qt.white)
        dark_palette.setColor(QPalette.Base, QColor(45, 45, 45))
        dark_palette.setColor(QPalette.Text, Qt.white)
        dark_palette.setColor(QPalette.Button, QColor(70, 70, 70))
        dark_palette.setColor(QPalette.ButtonText, Qt.white)
        dark_palette.setColor(QPalette.Highlight, QColor(42, 130, 218))
        dark_palette.setColor(QPalette.HighlightedText, Qt.black)
        self.setPalette(dark_palette)

    def start_interview(self):
        self.field = self.field_input.text()
        if not self.field.strip():
            QMessageBox.warning(self, "Input Required", "Please enter a field before starting.")
            return
        self.start_button.setEnabled(False)
        self.next_button.setEnabled(True)
        self.ask_question()

    def ask_question(self):
        prompt = f"Please ask me a technical interview question related to {self.field}."
        question = ask_ollama(prompt)
        self.questions.append(question)
        self.question_display.setPlainText(f"Q{self.question_count+1}: {question}")
        self.answer_input.clear()
        self.feedback_display.clear()

    def record_voice(self):
        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            self.voice_button.setText("Listening...")
            QApplication.processEvents()
            try:
                audio = recognizer.listen(source, timeout=5)
                text = recognizer.recognize_google(audio)
                self.answer_input.setPlainText(text)
            except sr.UnknownValueError:
                QMessageBox.warning(self, "Speech Error", "Sorry, I couldn't understand the audio.")
            except sr.WaitTimeoutError:
                QMessageBox.warning(self, "Timeout", "Listening timed out.")
            except sr.RequestError:
                QMessageBox.warning(self, "API Error", "Could not request results from Google Speech API.")
            finally:
                self.voice_button.setText("🎤 Voice Input")

    def next_question(self):
        answer = self.answer_input.toPlainText().strip()
        if not answer:
            QMessageBox.warning(self, "Answer Required", "Please provide an answer before continuing.")
            return

        self.answers.append(answer)
        feedback = ask_ollama(f"Please give feedback on this answer and a rating out of 10: {answer}")
        self.feedbacks.append(feedback)
        self.feedback_display.setPlainText(feedback)

        improvement = ask_ollama(f"Please suggest what answer could be used in place of: {answer} for the question you asked based on the feedback: {feedback} (make sure to keep it concise and relevant till 20 words)")
        engine.say(improvement)
        engine.runAndWait()

        self.question_count += 1
        self.progress.setValue(self.question_count)

        if self.question_count >= 10:
            self.finish_interview()
        else:
            self.ask_question()

    def finish_interview(self):
        self.question_display.setPlainText("Interview Completed!")
        self.answer_input.setDisabled(True)
        self.next_button.setDisabled(True)
        self.voice_button.setDisabled(True)

        summary_prompt = (
            "Evaluate the following 10 interview answers and give an overall feedback summary and rating out of 10:\n\n"
        )
        for i in range(10):
            summary_prompt += f"Q{i+1}: {self.questions[i]}\nA{i+1}: {self.answers[i]}\nF{i+1}: {self.feedbacks[i]}\n\n"

        self.final_feedback = ask_ollama(summary_prompt)
        self.feedback_display.setPlainText("Final Feedback:\n\n" + self.final_feedback)

        # Extract rating from feedback
        rating_match = re.search(r"(\d(?:\.?\d)?) ?/ ?10", self.final_feedback)
        if rating_match:
            self.rating_out_of_10 = min(10, float(rating_match.group(1)))
            self.rating_bar.setValue(int(self.rating_out_of_10))
            self.display_star_rating(int(round(self.rating_out_of_10)))
        else:
            self.rating_bar.setFormat("Rating not found")

        engine.say("Here's your final feedback.")
        engine.say(self.final_feedback)
        engine.runAndWait()

        self.export_to_pdf()

    def display_star_rating(self, stars):
        full_star = "★"
        empty_star = "☆"
        self.star_label.setText("Rating: " + full_star * stars + empty_star * (10 - stars))

    def export_to_pdf(self):
        file_dialog = QFileDialog()
        file_path, _ = file_dialog.getSaveFileName(self, "Save PDF", "Interview_Report.pdf", "PDF Files (*.pdf)")
        if not file_path:
            return

        c = canvas.Canvas(file_path, pagesize=letter)
        width, height = letter
        y = height - 40

        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, y, "Interview Session Summary")
        y -= 30
        c.setFont("Helvetica", 12)
        c.drawString(50, y, f"Field: {self.field}")
        y -= 30

        for i in range(10):
            q = self.questions[i]
            a = self.answers[i]
            f = self.feedbacks[i]

            c.setFont("Helvetica-Bold", 12)
            c.drawString(50, y, f"Q{i+1}: {q}")
            y -= 15

            c.setFont("Helvetica", 11)
            for line in a.split('\n'):
                c.drawString(60, y, f"A: {line}")
                y -= 15
            for line in f.split('\n'):
                c.drawString(60, y, f"Feedback: {line}")
                y -= 15

            y -= 10
            if y < 100:
                c.showPage()
                y = height - 40

        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, "Final Summary:")
        y -= 15
        c.setFont("Helvetica", 11)
        for line in self.final_feedback.split('\n'):
            c.drawString(60, y, line)
            y -= 15
            if y < 100:
                c.showPage()
                y = height - 40

        c.save()
        QMessageBox.information(self, "PDF Exported", f"Interview report saved to:\n{file_path}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = InterviewApp()
    window.show()
    sys.exit(app.exec_())
# Ensure the Ollama server is running before starting the app
if not os.path.exists('ollama_server_running.txt'):
    QMessageBox.critical(None, "Error", "Ollama server is not running. Please start the server first.")
    sys.exit(1)