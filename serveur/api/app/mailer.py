"""Envoi des mails d'alerte. Aucun contenu médical ni identifiant de patient dans le mail."""
import logging
import smtplib
from email.message import EmailMessage

from .config import get_settings

log = logging.getLogger("vigie.mail")
outbox: list[EmailMessage] = []  # gardé en mémoire pour les tests


def send(to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.mail_from, to, subject
    msg.set_content(body)
    outbox.append(msg)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=5) as smtp:
            smtp.send_message(msg)
    except OSError as exc:  # l'alerte reste visible sur le site même si le mail échoue
        log.warning("mail non envoyé à %s : %s", to, exc)


def alert_mail(to: str, escalated: bool) -> None:
    url = get_settings().public_url
    subject = "[Vigie] Alerte non acquittée – garde" if escalated else "[Vigie] Alerte à traiter"
    body = ("Une alerte de télésurveillance cardiaque attend une action.\n"
            f"Connectez-vous à Vigie pour la consulter : {url}\n\n"
            "Ce message ne contient volontairement aucune donnée médicale.")
    send(to, subject, body)
