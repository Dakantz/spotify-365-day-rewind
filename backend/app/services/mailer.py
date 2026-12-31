"""Transactional mail (reports, exports, goodbye) rendered from Jinja2 templates.

Templates live in ``backend/email-templates``. When ``SMTP_HOST`` is empty the message is only
logged, which is what development and the tests use.
"""

import logging
import mimetypes
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from typing import Any

import aiosmtplib
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import Settings, get_settings

log = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parents[2] / "email-templates"


def _number(value: float | int) -> str:
    """``12345.6`` -> ``12,346``."""
    return f"{round(value):,}"


class Mailer:
    def __init__(self, settings: Settings | None = None, template_dir: Path = TEMPLATE_DIR) -> None:
        self.settings = settings or get_settings()
        self.env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(["html"]),
        )
        self.env.filters["number"] = _number

    def render(self, template: str, context: dict[str, Any]) -> str:
        base = {"app_name": self.settings.smtp_name, "public_url": self.settings.public_url}
        return self.env.get_template(template).render({**base, **context})

    def build(
        self,
        to_name: str,
        to_email: str,
        subject: str,
        template: str,
        context: dict[str, Any],
        attachments: list[Path] | None = None,
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = formataddr((self.settings.smtp_name, self.settings.smtp_address))
        msg["To"] = formataddr((to_name, to_email))
        html = self.render(template, context)
        msg.set_content(f"{subject}\n\nPlease view this message in an HTML capable mail client.")
        msg.add_alternative(html, subtype="html")
        for path in attachments or []:
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            maintype, subtype = ctype.split("/", 1)
            msg.add_attachment(
                path.read_bytes(), maintype=maintype, subtype=subtype, filename=path.name
            )
        return msg

    async def send(
        self,
        to_name: str,
        to_email: str,
        subject: str,
        template: str,
        context: dict[str, Any],
        attachments: list[Path] | None = None,
    ) -> EmailMessage:
        msg = self.build(to_name, to_email, subject, template, context, attachments)
        await self.deliver(msg)
        return msg

    async def deliver(self, msg: EmailMessage) -> None:
        s = self.settings
        if not s.smtp_host:
            log.info("SMTP_HOST not set, not sending %r to %s", msg["Subject"], msg["To"])
            return
        implicit_tls = s.smtp_tls and s.smtp_port == 465
        await aiosmtplib.send(
            msg,
            hostname=s.smtp_host,
            port=s.smtp_port,
            username=s.smtp_user or None,
            password=s.smtp_pass or None,
            use_tls=implicit_tls,
            start_tls=s.smtp_tls and not implicit_tls,
            timeout=30,
        )
        log.info("mail %r sent to %s", msg["Subject"], msg["To"])
