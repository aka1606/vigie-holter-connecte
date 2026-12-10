"""Envoi des mails d'alerte. Aucun contenu médical ni identifiant de patient dans le mail."""
import logging
import smtplib
from collections import deque
from email.message import EmailMessage

from .config import get_settings

log = logging.getLogger("vigie.mail")
outbox: deque = deque(maxlen=200)  # derniers messages, pour les tests et le diagnostic


def send(to: str, subject: str, body: str) -> bool:
    """Renvoie False si le serveur SMTP n'a pas accepté le message."""
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.mail_from, to, subject
    msg.set_content(body)
    outbox.append(msg)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=5) as smtp:
            smtp.send_message(msg)
        return True
    except OSError as exc:
        log.warning("mail non envoyé à %s : %s", to, exc)
        return False


def alert_mail(to: str, escalated: bool, reminder: bool = False) -> bool:
    url = get_settings().public_url
    if reminder:
        subject = "[Vigie] Rappel : alerte toujours non prise en charge"
    elif escalated:
        subject = "[Vigie] Alerte non prise en charge – garde"
    else:
        subject = "[Vigie] Alerte à traiter"
    body = ("Une alerte de télésurveillance cardiaque attend une action.\n"
            f"Connectez-vous à Vigie pour la consulter : {url}\n\n"
            "Ce message ne contient volontairement aucune donnée médicale.")
    return send(to, subject, body)
