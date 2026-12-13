"""Gửi email cảnh báo.

Bật/tắt gửi thật bằng biến EMAIL_SEND_REAL trong file .env:
  - false (mặc định): chỉ ghi log "đã gửi (giả lập)", trạng thái sự kiện là "simulated".
  - true: gửi thật qua SMTP, trạng thái là "sent" hoặc "failed".
"""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path

from ..config import EmailConfig

logger = logging.getLogger(__name__)


class EmailNotifier:
    def __init__(self, cfg: EmailConfig):
        self.cfg = cfg

    @property
    def mode(self) -> str:
        return "real" if self.cfg.send_real else "simulated"

    def build_message(self, to: str, subject: str, body: str, attachments: list[Path]) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = self.cfg.sender or self.cfg.smtp_user
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        for path in attachments:
            if path and Path(path).is_file():
                msg.add_attachment(Path(path).read_bytes(), maintype="image", subtype="jpeg",
                                   filename=Path(path).name)
        return msg

    def send(self, to: str, subject: str, body: str, attachments: list[Path] | None = None) -> str:
        """Trả về trạng thái: 'simulated' | 'sent' | 'failed' | 'no_recipient'."""
        if not self.cfg.send_real:
            logger.info("[GIẢ LẬP] Đã gửi email tới %s: %s (%d tệp đính kèm)", to or "<chưa đặt email nhận>",
                        subject, len(attachments or []))
            return "simulated"

        if not to:
            logger.warning("Chưa có email nhận cảnh báo (đặt trên giao diện hoặc ALERT_EMAIL_TO trong .env)")
            return "no_recipient"
        msg = self.build_message(to, subject, body, attachments or [])

        if not (self.cfg.smtp_user and self.cfg.smtp_password):
            logger.error("Thiếu SMTP_USER hoặc SMTP_PASSWORD trong .env, không thể gửi email thật")
            return "failed"
        try:
            with smtplib.SMTP(self.cfg.smtp_host, self.cfg.smtp_port, timeout=20) as server:
                server.starttls()
                server.login(self.cfg.smtp_user, self.cfg.smtp_password)
                server.send_message(msg)
            logger.info("Đã gửi email cảnh báo tới %s", to)
            return "sent"
        except Exception as exc:
            logger.error("Gửi email thất bại: %s", exc)
            return "failed"
