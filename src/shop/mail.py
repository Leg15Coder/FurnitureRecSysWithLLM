import logging
import smtplib
from email.mime.text import MIMEText

from . import config

logger = logging.getLogger("shop.mail")


def send_email(to: str, subject: str, text: str):
    if config.SMTP_HOST:
        try:
            msg = MIMEText(text, "plain", "utf-8")
            msg["Subject"] = subject
            msg["From"] = config.SMTP_FROM
            msg["To"] = to
            with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
                server.starttls()
                if config.SMTP_USER:
                    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.sendmail(config.SMTP_FROM, [to], msg.as_string())
            logger.info(f"Письмо отправлено на {to}: {subject}")
        except Exception as e:
            logger.error(f"Не удалось отправить письмо на {to}: {e}")
    else:
        logger.info(f"[DEV-MAIL] -> {to} | {subject}\n{text}")


def build_confirmation_link(token: str) -> str:
    return f"{config.SITE_URL}/auth/confirm?token={token}"


def send_confirmation_email(to: str, name: str, token: str) -> str:
    link = build_confirmation_link(token)
    text = (
        f"Здравствуйте, {name}!\n\n"
        f"Добро пожаловать в наш мебельный магазин. "
        f"Для завершения регистрации подтвердите адрес электронной почты:\n\n{link}\n\n"
        f"Ссылка действительна в течение {config.CONFIRM_TTL_HOURS} часов.\n"
        f"Если вы не регистрировались, просто проигнорируйте это письмо."
    )
    send_email(to, "Подтверждение регистрации", text)
    return link
