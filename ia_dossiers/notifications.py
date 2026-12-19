"""Envoi des e-mails par SMTP (Mailpit en local : rien ne sort de la machine)."""
import os
import smtplib
from email.message import EmailMessage


def envoyer(destinataire, sujet, corps):
    msg = EmailMessage()
    msg["From"] = os.environ.get("SMTP_FROM", "dossiers@example.org")
    msg["To"] = destinataire
    msg["Subject"] = sujet
    msg.set_content(corps)
    with smtplib.SMTP(os.environ.get("SMTP_HOST", "localhost"), int(os.environ.get("SMTP_PORT", "1025"))) as smtp:
        smtp.send_message(msg)
