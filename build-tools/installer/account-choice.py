#!/usr/bin/python3 -I
"""Select an explicit installer account profile; no passwords are collected."""
# SPDX-License-Identifier: GPL-3.0-or-later
import sys
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QRadioButton, QVBoxLayout, QHBoxLayout

app = QApplication(sys.argv[:1])
app.setApplicationName("Installa Aether OS")
dialog = QDialog()
dialog.setWindowTitle("Installa Aether OS · Il tuo accesso")
dialog.setMinimumWidth(600)
dialog.setStyleSheet("""
QDialog { background: #f3f5fb; color: #17213a; }
QLabel { color: #17213a; font-size: 15px; }
QRadioButton { background: white; border: 1px solid #d6deed; border-radius: 16px;
               padding: 18px; font-size: 16px; color: #17213a; }
QRadioButton::indicator { width: 18px; height: 18px; }
QPushButton { background: #e4e9f4; color: #17213a; border: 0; border-radius: 10px;
              padding: 11px 22px; font-size: 14px; }
QPushButton#primary { background: #2675ed; color: white; }
""")
layout = QVBoxLayout(dialog)
layout.setContentsMargins(30, 30, 30, 26)
layout.setSpacing(16)
title = QLabel("Il tuo Aether. Il tuo accesso.")
title.setStyleSheet("font-size: 27px; font-weight: 600")
layout.addWidget(title)
intro = QLabel("Scegli come accedere al computer dopo l'installazione.")
intro.setWordWrap(True)
layout.addWidget(intro)
password = QRadioButton("Con password\nDa 4 a 128 caratteri, scelta da te durante l'installazione.")
personal = QRadioButton("Senza password · PC personale\nAccesso automatico e autorizzazioni locali senza richieste ripetute.")
password.setChecked(True)
layout.addWidget(password)
layout.addWidget(personal)
note = QLabel("Con «Senza password», chi usa fisicamente questo PC può accedere ai tuoi file e alle "
              "operazioni di sistema previste. L'accesso automatico sarà attivo. Potrai impostare "
              "una password in Aether Control → Privacy e sicurezza.")
note.setWordWrap(True)
note.setStyleSheet("font-size: 13px; color: #566580; line-height: 1.4")
layout.addWidget(note)
buttons = QHBoxLayout()
cancel = QPushButton("Annulla")
proceed = QPushButton("Continua")
proceed.setObjectName("primary")
proceed.setDefault(True)
cancel.clicked.connect(dialog.reject)
proceed.clicked.connect(dialog.accept)
buttons.addStretch()
buttons.addWidget(cancel)
buttons.addWidget(proceed)
layout.addLayout(buttons)
if dialog.exec() == QDialog.DialogCode.Accepted:
    print("passwordless" if personal.isChecked() else "password")
    raise SystemExit(0)
raise SystemExit(1)
