import csv
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table

from ..storage.db import get_all_applications, get_metrics, get_rejected_jobs

console = Console()


def show_metrics() -> None:
    data = get_metrics()

    console.print("\n[bold cyan]═══ Métricas do Agente de Candidaturas ═══[/bold cyan]\n")

    # Jobs by source
    t1 = Table(title="Vagas por Fonte", box=None, show_header=True, header_style="bold yellow")
    t1.add_column("Fonte")
    t1.add_column("Total", justify="right")
    for source, count in sorted(data["jobs_by_source"].items(), key=lambda x: -x[1]):
        t1.add_row(source, str(count))
    console.print(t1)

    # Jobs by status
    t2 = Table(title="\nVagas por Status", box=None, show_header=True, header_style="bold yellow")
    t2.add_column("Status")
    t2.add_column("Total", justify="right")
    for status, count in sorted(data["jobs_by_status"].items(), key=lambda x: -x[1]):
        t2.add_row(status, str(count))
    console.print(t2)

    # Applications by status
    t3 = Table(title="\nCandidaturas por Status", box=None, show_header=True, header_style="bold yellow")
    t3.add_column("Status")
    t3.add_column("Total", justify="right")
    for status, count in sorted(data["apps_by_status"].items(), key=lambda x: -x[1]):
        t3.add_row(status, str(count))
    console.print(t3)

    # Rejection reasons
    if data["rejection_reasons"]:
        t4 = Table(title="\nMotivos de Rejeição Automática", box=None, show_header=True, header_style="bold yellow")
        t4.add_column("Motivo")
        t4.add_column("Total", justify="right")
        for reason, count in sorted(data["rejection_reasons"].items(), key=lambda x: -x[1]):
            t4.add_row(reason, str(count))
        console.print(t4)

    # Response rate
    apps = data["apps_by_status"]
    sent = apps.get("sent", 0)
    console.print(f"\n[dim]Total enviado: {sent}[/dim]")


def show_rejected() -> None:
    jobs = get_rejected_jobs()

    if not jobs:
        console.print("[yellow]Nenhuma vaga rejeitada encontrada.[/yellow]")
        return

    table = Table(
        title=f"Vagas Rejeitadas Automaticamente ({len(jobs)})",
        show_header=True,
        header_style="bold red",
    )
    table.add_column("Título", max_width=35)
    table.add_column("Empresa", max_width=20)
    table.add_column("Fonte", max_width=12)
    table.add_column("Score", justify="right", max_width=7)
    table.add_column("Motivo", max_width=25)

    for job in jobs:
        score_str = str(job.score) if job.score is not None else "—"
        table.add_row(
            job.title[:35],
            job.company[:20],
            job.source,
            score_str,
            job.rejection_reason or "—",
        )

    console.print(table)


def export_applications() -> str:
    applications = get_all_applications()

    if not applications:
        console.print("[yellow]Nenhuma candidatura para exportar.[/yellow]")
        return ""

    Path("data").mkdir(exist_ok=True)
    filename = f"data/applications_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "id", "job_title", "company", "job_url", "status",
            "created_at", "sent_at", "email_to", "rejection_reason",
        ])
        writer.writeheader()
        for app in applications:
            writer.writerow({
                "id": app.id,
                "job_title": app.job_title,
                "company": app.company,
                "job_url": app.job_url,
                "status": app.status,
                "created_at": app.created_at.isoformat(),
                "sent_at": app.sent_at.isoformat() if app.sent_at else "",
                "email_to": app.email_to or "",
                "rejection_reason": app.rejection_reason or "",
            })

    console.print(f"[green]Exportado: {filename} ({len(applications)} registros)[/green]")
    return filename
