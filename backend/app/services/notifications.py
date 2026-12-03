"""Notification interfaces with working console and SMTP transports."""

from __future__ import annotations

import asyncio
import logging
import re
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from app.config import settings

logger = logging.getLogger("aquaspa.notifications")


class NotificationTransport(Protocol):
    async def send(self, recipient: str, subject: str, message: str) -> None:
        """Deliver one notification."""


class ConsoleTransport:
    """Development transport that emits notifications to the application log."""

    async def send(self, recipient: str, subject: str, message: str) -> None:
        safe_message = re.sub(r"([?&]token=)[A-Za-z0-9_-]+", r"\\1[REDACTED]", message)
        logger.info(
            "notification_console recipient=%s subject=%s body=%s",
            _mask_recipient(recipient),
            subject,
            safe_message,
        )


@dataclass(frozen=True, slots=True)
class SMTPTransport:
    """SMTP email transport using STARTTLS when configured."""

    host: str
    port: int
    from_email: str
    username: str | None = None
    password: str | None = None
    use_tls: bool = True

    def _send_sync(self, recipient: str, subject: str, message: str) -> None:
        email = EmailMessage()
        email["From"] = self.from_email
        email["To"] = recipient
        email["Subject"] = subject
        email.set_content(message)
        with smtplib.SMTP(self.host, self.port, timeout=10) as client:
            if self.use_tls:
                client.starttls()
            if self.username and self.password:
                client.login(self.username, self.password)
            client.send_message(email)

    async def send(self, recipient: str, subject: str, message: str) -> None:
        await asyncio.to_thread(self._send_sync, recipient, subject, message)


def _mask_recipient(value: str) -> str:
    if "@" in value:
        local, domain = value.split("@", 1)
        return f"{local[:1]}***@{domain}"
    digits = value.replace("+", "")
    return f"+***{digits[-4:]}" if len(digits) >= 4 else "***"


class NotificationService:
    """Route SMS-like notifications to console and email to SMTP or console."""

    def __init__(self) -> None:
        self.console: NotificationTransport = ConsoleTransport()
        if settings.smtp_host and settings.smtp_from_email:
            self.email: NotificationTransport = SMTPTransport(
                host=settings.smtp_host,
                port=settings.smtp_port,
                from_email=settings.smtp_from_email,
                username=settings.smtp_username,
                password=settings.smtp_password,
                use_tls=settings.smtp_use_tls,
            )
        else:
            self.email = self.console

    async def notify_guest(
        self,
        *,
        phone: str,
        email: str | None,
        subject: str,
        message: str,
    ) -> None:
        await self.console.send(phone, subject, message)
        if email:
            await self.email.send(email, subject, message)


notification_service = NotificationService()
