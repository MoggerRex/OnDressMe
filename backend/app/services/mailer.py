"""Envío de correos. Con SMTP_HOST usa ese servidor; sin él, solo escribe el correo en el log.

El modo log es para desarrollo: el enlace con el token queda en la consola de la API.
`outbox` guarda los últimos correos en memoria para las pruebas.
"""

import logging
import smtplib
from collections import deque
from email.message import EmailMessage

from app.core.config import settings

log = logging.getLogger("ondressme.mail")
outbox: deque[EmailMessage] = deque(maxlen=50)


def send(to: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    outbox.append(message)
    if not settings.smtp_host:
        log.warning("SMTP_HOST vacío: correo no enviado.\nPara: %s\nAsunto: %s\n%s", to, subject, body)
        return
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)


def link(path: str, token: str) -> str:
    return f"{settings.app_base_url}{path}?token={token}"
