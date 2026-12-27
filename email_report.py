import os
import smtplib
import subprocess
import sys
import argparse
from email.message import EmailMessage
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
REPORT_PATH = PROJECT_DIR / "REPORT.pdf"


def read_config(secrets=None):
    secrets = secrets or {}

    def value(name, default=""):
        try:
            secret_value = secrets[name]
        except (KeyError, AttributeError, TypeError):
            secret_value = None
        return os.getenv(name, secret_value if secret_value is not None else default)

    recipients = [
        address.strip()
        for address in str(value("ZIPPTO_REPORT_RECIPIENTS")).split(",")
        if address.strip()
    ]
    return {
        "host": value("ZIPPTO_SMTP_HOST"),
        "port": int(value("ZIPPTO_SMTP_PORT", "587")),
        "username": value("ZIPPTO_SMTP_USERNAME"),
        "password": value("ZIPPTO_SMTP_PASSWORD"),
        "sender": value("ZIPPTO_SMTP_FROM", value("ZIPPTO_SMTP_USERNAME")),
        "recipients": recipients,
        "subject": value("ZIPPTO_REPORT_SUBJECT", "Zippto Night Owl Report"),
        "use_ssl": str(value("ZIPPTO_SMTP_SSL", "false")).lower() == "true",
    }


def build_report():
    subprocess.run(
        [sys.executable, str(PROJECT_DIR / "report.py")],
        cwd=PROJECT_DIR,
        check=True,
    )
    if not REPORT_PATH.is_file():
        raise FileNotFoundError(f"Report was not generated: {REPORT_PATH}")


def send_report(config):
    if not config["host"]:
        raise RuntimeError("ZIPPTO_SMTP_HOST is not configured")
    if not config["recipients"]:
        raise RuntimeError("ZIPPTO_REPORT_RECIPIENTS is not configured")
    if not config["sender"]:
        raise RuntimeError("ZIPPTO_SMTP_FROM or ZIPPTO_SMTP_USERNAME is required")

    build_report()

    message = EmailMessage()
    message["Subject"] = config["subject"]
    message["From"] = config["sender"]
    message["To"] = ", ".join(config["recipients"])
    message.set_content(
        "Attached is the latest Zippto Night Owl PDF report."
    )
    message.add_attachment(
        REPORT_PATH.read_bytes(),
        maintype="application",
        subtype="pdf",
        filename=REPORT_PATH.name,
    )

    smtp_class = smtplib.SMTP_SSL if config["use_ssl"] else smtplib.SMTP
    smtp_port = config["port"]
    with smtp_class(config["host"], smtp_port, timeout=30) as smtp:
        if not config["use_ssl"]:
            smtp.starttls()
        if config["username"]:
            smtp.login(config["username"], config["password"])
        smtp.send_message(message)


def main():
    parser = argparse.ArgumentParser(description="Build and email the Zippto PDF report")
    parser.add_argument("--send", action="store_true", help="Email the report using configured SMTP settings")
    args = parser.parse_args()

    if args.send:
        try:
            config = read_config()
            send_report(config)
            print(f"Sent Zippto report to {', '.join(config['recipients'])}")
        except Exception as exc:
            print(f"Failed to send Zippto report: {exc}", file=sys.stderr)
            return 1
        return 0

    build_report()
    print(f"Built {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
