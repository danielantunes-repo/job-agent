#!/usr/bin/env python3
"""
Job Application Agent
Autonomous job application pipeline with human-in-the-loop review.

Usage:
  python main.py --run          Collect jobs, score, and generate cover letters
  python main.py --review       Review pending applications before sending
  python main.py --send         Send all approved applications via Gmail
  python main.py --metrics      Show pipeline metrics and statistics
  python main.py --show-rejected Show auto-rejected jobs
  python main.py --export       Export applications to CSV
  python main.py --setup-gmail  Configure Gmail OAuth2 credentials
"""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel

console = Console()


def _check_gmail_credentials(settings_path: str = "config/settings.yaml") -> bool:
    import yaml
    try:
        with open(settings_path) as f:
            settings = yaml.safe_load(f)
        creds_path = Path(settings.get("gmail", {}).get("credentials_path", "config/gmail_credentials.json"))
        return creds_path.exists()
    except FileNotFoundError:
        return False


def cmd_run() -> None:
    console.print(Panel("[bold cyan]Iniciando coleta de vagas...[/bold cyan]", expand=False))

    from src.storage.db import init_db, get_pending_jobs
    from src.collectors.runner import run_collection
    from src.pipeline.filter import apply_filters
    from src.pipeline.scorer import score_and_filter
    from src.pipeline.letter import generate_letters_for_jobs
    import yaml

    init_db()

    # 1. Collect
    console.print("[dim]Coletando vagas das fontes...[/dim]")
    stats = run_collection()
    console.print(
        f"[green]Coleta concluída:[/green] "
        f"{stats['total_new']} novas, {stats['total_skipped']} duplicatas"
    )
    for source, s in stats["by_source"].items():
        console.print(f"  [dim]{source}:[/dim] {s['new']} novas, {s['skipped']} já existentes")

    # 2. Filter & Score pending jobs
    pending = get_pending_jobs()
    if not pending:
        console.print("[yellow]Nenhuma nova vaga para processar.[/yellow]")
        return

    console.print(f"\n[dim]Filtrando e pontuando {len(pending)} vagas...[/dim]")

    passing, pre_rejected = apply_filters(pending)
    console.print(f"  Pré-filtro: {len(passing)} passaram, {len(pre_rejected)} rejeitadas (senioridade)")

    with open("config/settings.yaml") as f:
        settings = yaml.safe_load(f)
    threshold = settings.get("scoring", {}).get("threshold", 40)

    qualifying, score_rejected = score_and_filter(passing, threshold=threshold)
    console.print(f"  Score: {len(qualifying)} qualificadas (>={threshold}), {len(score_rejected)} abaixo do threshold")

    if not qualifying:
        console.print("[yellow]Nenhuma vaga qualificada desta rodada.[/yellow]")
        return

    # 3. Generate cover letters
    console.print(f"\n[dim]Gerando cartas para {len(qualifying)} vagas...[/dim]")
    apps = generate_letters_for_jobs(qualifying)
    console.print(f"[green]{len(apps)} carta(s) gerada(s).[/green]")

    console.print(
        "\n[bold]Pronto para revisão.[/bold] Execute: [cyan]python main.py --review[/cyan]"
    )


def cmd_review() -> None:
    from src.storage.db import init_db
    from src.review.cli import run_review
    init_db()
    run_review()


def cmd_send() -> None:
    if not _check_gmail_credentials():
        console.print(
            "[red]Credenciais do Gmail não configuradas.[/red]\n"
            "Execute primeiro: [cyan]python main.py --setup-gmail[/cyan]"
        )
        sys.exit(1)

    from src.storage.db import init_db
    from src.delivery.email import send_all_approved
    init_db()

    console.print("[dim]Enviando candidaturas aprovadas...[/dim]")
    result = send_all_approved()
    console.print(
        f"[green]Enviadas: {result['sent']}[/green]  "
        f"[red]Falhas: {result['failed']}[/red]"
    )


def cmd_metrics() -> None:
    from src.storage.db import init_db
    from src.review.metrics import show_metrics
    init_db()
    show_metrics()


def cmd_show_rejected() -> None:
    from src.storage.db import init_db
    from src.review.metrics import show_rejected
    init_db()
    show_rejected()


def cmd_export() -> None:
    from src.storage.db import init_db
    from src.review.metrics import export_applications
    init_db()
    export_applications()


def cmd_setup_gmail() -> None:
    from src.delivery.email import setup_gmail
    setup_gmail()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Job Application Agent — autonomous pipeline with human review",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--run", action="store_true", help="Collect, filter, score, generate letters")
    parser.add_argument("--review", action="store_true", help="Review pending applications")
    parser.add_argument("--send", action="store_true", help="Send approved applications via Gmail")
    parser.add_argument("--metrics", action="store_true", help="Show pipeline metrics")
    parser.add_argument("--show-rejected", action="store_true", help="Show auto-rejected jobs")
    parser.add_argument("--export", action="store_true", help="Export applications to CSV")
    parser.add_argument("--setup-gmail", action="store_true", help="Configure Gmail OAuth2")

    args = parser.parse_args()

    if args.run:
        cmd_run()
    elif args.review:
        cmd_review()
    elif args.send:
        cmd_send()
    elif args.metrics:
        cmd_metrics()
    elif getattr(args, "show_rejected", False):
        cmd_show_rejected()
    elif args.export:
        cmd_export()
    elif getattr(args, "setup_gmail", False):
        cmd_setup_gmail()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
