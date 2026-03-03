import base64
import json
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import yaml
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from ..storage.db import insert_log, update_application_status
from ..storage.models import Application

SCOPES = ["https://mail.google.com/"]


def _load_credentials(settings: dict) -> Credentials:
    gmail_cfg = settings.get("gmail", {})
    creds_path = Path(gmail_cfg.get("credentials_path", "config/gmail_credentials.json"))
    token_path = Path(gmail_cfg.get("token_path", "config/gmail_token.json"))

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not creds_path.exists():
                raise FileNotFoundError(
                    f"Gmail credentials not found at {creds_path}.\n"
                    "Run: python main.py --setup-gmail"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(creds_path), SCOPES)
            creds = flow.run_local_server(port=0)

        token_path.write_text(creds.to_json())

    return creds


def _build_email(app: Application, sender_name: str, sender_email: str) -> MIMEMultipart:
    to_addr = app.email_to or ""

    subject_pt = f"Candidatura: {app.job_title} — {app.company}"
    subject_en = f"Application: {app.job_title} — {app.company}"
    is_english = "best regards" in app.cover_letter.lower() or "dear " in app.cover_letter.lower()
    subject = subject_en if is_english else subject_pt

    html_body = "<br>".join(app.cover_letter.replace("\n\n", "\n<p>\n").split("\n"))

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{sender_name} <{sender_email}>"
    msg["To"] = to_addr

    msg.attach(MIMEText(app.cover_letter, "plain", "utf-8"))
    msg.attach(MIMEText(f"<html><body><p>{html_body}</p></body></html>", "html", "utf-8"))

    return msg


def send_application(app: Application, settings_path: str = "config/settings.yaml") -> bool:
    with open(settings_path) as f:
        settings = yaml.safe_load(f)

    gmail_cfg = settings.get("gmail", {})
    sender_name = gmail_cfg.get("sender_name", "Daniel Antunes")

    try:
        creds = _load_credentials(settings)
    except FileNotFoundError as exc:
        insert_log("ERROR", "email.credentials_missing", str(exc))
        print(f"[erro] {exc}")
        return False

    # Get sender email from credentials token
    sender_email = "dap.junioruvv@gmail.com"
    try:
        token_data = json.loads(Path(gmail_cfg.get("token_path", "config/gmail_token.json")).read_text())
        sender_email = token_data.get("client_id", sender_email)
    except Exception:
        pass

    to_addr = app.email_to
    if not to_addr:
        insert_log("ERROR", "email.no_recipient", f"Application {app.id} has no email_to")
        print(f"[erro] Candidatura {app.id} não tem email de destino. Defina manualmente.")
        return False

    msg = _build_email(app, sender_name, sender_email)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(sender_email, creds.token)
            smtp.sendmail(sender_email, [to_addr], msg.as_string())

        update_application_status(app.id, "sent", sent_at=datetime.now())
        insert_log("INFO", "email.sent", f"{app.job_title} @ {app.company} → {to_addr}")
        return True

    except smtplib.SMTPException as exc:
        insert_log("ERROR", "email.smtp_error", str(exc))
        print(
            f"[erro] Falha ao enviar para {app.company}: {exc}\n"
            "A candidatura permanece como 'approved'. Tente novamente com: python main.py --send"
        )
        return False


def send_all_approved(settings_path: str = "config/settings.yaml") -> dict:
    from ..storage.db import get_approved_applications

    applications = get_approved_applications()
    if not applications:
        print("Nenhuma candidatura aprovada para enviar.")
        return {"sent": 0, "failed": 0}

    sent = 0
    failed = 0
    for app in applications:
        success = send_application(app, settings_path)
        if success:
            sent += 1
            print(f"[✓] Enviado: {app.job_title} @ {app.company}")
        else:
            failed += 1

    return {"sent": sent, "failed": failed}


def setup_gmail(settings_path: str = "config/settings.yaml") -> None:
    """Guide user through first-time Gmail OAuth2 setup."""
    print("""
╔══════════════════════════════════════════════════════════╗
║         Configuração do Gmail OAuth2                     ║
╚══════════════════════════════════════════════════════════╝

Passos:

1. Acesse: https://console.cloud.google.com/
2. Crie um novo projeto (ou selecione um existente)
3. Vá em "APIs e Serviços" → "Biblioteca"
4. Ative a "Gmail API"
5. Vá em "APIs e Serviços" → "Credenciais"
6. Clique em "Criar Credenciais" → "ID do cliente OAuth 2.0"
7. Tipo de aplicativo: "Aplicativo para computador"
8. Faça o download do JSON de credenciais
9. Salve como: config/gmail_credentials.json

Após salvar o arquivo, execute novamente:
  python main.py --send

O navegador abrirá para você autorizar o acesso.
""")

    with open(settings_path) as f:
        settings = yaml.safe_load(f)

    creds_path = Path(settings.get("gmail", {}).get("credentials_path", "config/gmail_credentials.json"))
    if creds_path.exists():
        print(f"[✓] Arquivo de credenciais encontrado em: {creds_path}")
        print("Execute: python main.py --send para autorizar e enviar candidaturas.")
    else:
        print(f"[!] Arquivo não encontrado ainda: {creds_path}")
