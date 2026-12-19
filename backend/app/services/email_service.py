from email.message import EmailMessage
import html
import smtplib
import ssl
from app.core.config import settings
from app.core.exceptions import ServiceUnavailableException
from app.core.logging import logger


class EmailService:
    """
    Production SMTP Email Service for password reset verification links.
    Never simulates or mocks email delivery when SMTP settings are absent,
    and never logs reset tokens or SMTP credentials.
    """

    @staticmethod
    def is_configured() -> bool:
        host = (settings.SMTP_HOST or "").strip()
        from_addr = (settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME or "").strip()
        return bool(host and from_addr)

    @staticmethod
    def _from_header() -> str:
        addr = (settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME or "").strip()
        name = (settings.SMTP_FROM_NAME or "Sanketika").strip()
        return f"{name} <{addr}>"

    def send_password_reset_email(
        self,
        recipient_email: str,
        recipient_name: str,
        reset_link: str,
        expires_minutes: int,
    ) -> None:
        """Delivers a password reset link over configured SMTP TLS/SSL."""
        if not self.is_configured():
            raise ServiceUnavailableException(
                "Password reset email service (SMTP) is not configured. "
                "Please set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            )

        msg = EmailMessage()
        msg["Subject"] = "Reset Your SANKETIKA Account Password"
        msg["From"] = self._from_header()
        msg["To"] = recipient_email

        plain_body = (
            f"Hello {recipient_name},\n\n"
            "We received a request to reset your SANKETIKA account password.\n"
            f"Use the single-use link below within {expires_minutes} minutes to choose a new password:\n\n"
            f"{reset_link}\n\n"
            "If you did not request a password reset, you can safely ignore this message.\n\n"
            "— SANKETIKA Accessibility Platform"
        )

        html_body = f"""
        <html>
          <body style="font-family: Inter, Segoe UI, sans-serif; background:#16002b; color:#ffffff; padding:24px;">
            <div style="max-width:540px; margin:0 auto; background:#240046; border:1px solid #9D4EDD; border-radius:20px; padding:28px;">
              <h2 style="margin:0 0 8px 0; color:#E0AAFF;">SANKETIKA Password Reset</h2>
              <p style="color:#E0AAFF; font-size:14px;">Hello {recipient_name},</p>
              <p style="color:#ffffff; font-size:14px; line-height:1.6;">
                We received a request to reset your SANKETIKA password. This link expires in
                <strong>{expires_minutes} minutes</strong> and can only be used once.
              </p>
              <p style="margin:24px 0;">
                <a href="{reset_link}"
                   style="display:inline-block; padding:12px 24px; background:#C77DFF; color:#1a0033; font-weight:700; text-decoration:none; border-radius:12px;">
                  Reset Password
                </a>
              </p>
              <p style="color:#C77DFF; font-size:12px; word-break:break-all;">
                If the button does not open, copy this link into your browser:<br/>{reset_link}
              </p>
              <p style="color:#E0AAFF; font-size:12px; margin-top:20px;">
                If you did not request this change, you can safely ignore this email.
              </p>
            </div>
          </body>
        </html>
        """

        msg.set_content(plain_body)
        msg.add_alternative(html_body, subtype="html")
        self._deliver(msg, "Password reset", "Could not deliver password reset email via configured SMTP server.")

    def send_verification_email(
        self,
        recipient_email: str,
        recipient_name: str,
        verify_link: str,
        expires_minutes: int,
    ) -> None:
        """Delivers an email-address verification link over the configured SMTP server."""
        if not self.is_configured():
            raise ServiceUnavailableException(
                "The email service (SMTP) is not configured, so a verification email cannot be sent."
            )
        name = html.escape(recipient_name or "there")
        msg = EmailMessage()
        msg["Subject"] = "Verify your SANKETIKA email address"
        msg["From"] = self._from_header()
        msg["To"] = recipient_email
        msg.set_content(
            f"Hello {recipient_name},\n\n"
            "Please confirm that this email address belongs to your SANKETIKA account.\n"
            f"Open the single-use link below within {expires_minutes} minutes:\n\n"
            f"{verify_link}\n\n"
            "If you did not ask for this, you can ignore this message; nothing will change.\n\n"
            "— SANKETIKA Accessibility Platform"
        )
        msg.add_alternative(f"""
        <html>
          <body style="font-family: Inter, Segoe UI, sans-serif; background:#16002b; color:#ffffff; padding:24px;">
            <div style="max-width:540px; margin:0 auto; background:#240046; border:1px solid #9D4EDD; border-radius:20px; padding:28px;">
              <h2 style="margin:0 0 8px 0; color:#E0AAFF;">Verify your email address</h2>
              <p style="color:#E0AAFF; font-size:14px;">Hello {name},</p>
              <p style="color:#ffffff; font-size:14px; line-height:1.6;">
                Please confirm that this address belongs to your SANKETIKA account. The link expires in
                <strong>{expires_minutes} minutes</strong> and can only be used once.
              </p>
              <p style="margin:24px 0;">
                <a href="{verify_link}"
                   style="display:inline-block; padding:12px 24px; background:#C77DFF; color:#1a0033; font-weight:700; text-decoration:none; border-radius:12px;">
                  Verify Email Address
                </a>
              </p>
              <p style="color:#C77DFF; font-size:12px; word-break:break-all;">
                If the button does not open, copy this link into your browser:<br/>{verify_link}
              </p>
              <p style="color:#E0AAFF; font-size:12px; margin-top:20px;">
                If you did not ask for this, you can ignore this email; nothing will change.
              </p>
            </div>
          </body>
        </html>
        """, subtype="html")
        self._deliver(msg, "Email verification", "Could not deliver the verification email via the configured SMTP server.")

    @staticmethod
    def _deliver(msg: EmailMessage, kind: str, failure_message: str) -> None:
        host = settings.SMTP_HOST.strip()
        port = int(settings.SMTP_PORT)
        username = (settings.SMTP_USERNAME or "").strip()
        password = settings.SMTP_PASSWORD or ""

        try:
            if settings.SMTP_USE_SSL:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(host, port, timeout=15, context=context) as server:
                    if username and password:
                        server.login(username, password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=15) as server:
                    server.ehlo()
                    if settings.SMTP_USE_TLS:
                        context = ssl.create_default_context()
                        server.starttls(context=context)
                        server.ehlo()
                    if username and password:
                        server.login(username, password)
                    server.send_message(msg)
            logger.info(f"{kind} email delivered successfully via configured SMTP host.")
        except Exception as exc:
            logger.error(f"SMTP delivery failed ({type(exc).__name__}).")
            raise ServiceUnavailableException(failure_message)


email_service = EmailService()
