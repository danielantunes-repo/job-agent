import subprocess
import sys
import webbrowser
from pathlib import Path

from prompt_toolkit.key_binding import KeyBindings
from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ..storage.db import (
    get_pending_applications,
    update_application_status,
)
from ..storage.models import Application

console = Console()

CURRICULUM_PATH = Path("src/curriculo/Daniel Antunes - curriculo.pdf")


def _render_job_panel(app: Application, current: int, total: int) -> Panel:
    table = Table(show_header=False, box=None, padding=(0, 1))
    table.add_column("Field", style="bold cyan", no_wrap=True)
    table.add_column("Value")

    table.add_row("Vaga", app.job_title)
    table.add_row("Empresa", app.company)
    table.add_row("URL", Text(app.job_url, style="link " + app.job_url))

    return Panel(
        table,
        title=f"[bold yellow]Candidatura {current}/{total}[/bold yellow]",
        border_style="yellow",
        expand=True,
    )


def _render_letter_panel(cover_letter: str) -> Panel:
    return Panel(
        cover_letter,
        title="[bold green]Carta de Apresentação[/bold green]",
        border_style="green",
        expand=True,
    )


def _copy_to_clipboard(text: str) -> bool:
    """Copy text to clipboard. Returns True on success."""
    try:
        if sys.platform == "win32":
            subprocess.run("clip", input=text.encode("utf-8"), check=True)
        elif sys.platform == "darwin":
            subprocess.run("pbcopy", input=text.encode("utf-8"), check=True)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode("utf-8"), check=True)
        return True
    except Exception:
        return False


def _open_url(url: str) -> None:
    webbrowser.open(url)


def _render_actions() -> str:
    return (
        "\n[bold]\[[A][/bold]provar  "
        "[bold]\[[C][/bold]opiar carta  "
        "[bold]\[[E][/bold]ditar carta  "
        "[bold]\[[R][/bold]ejeitar  "
        "[bold]\[[P][/bold]ular  "
        "[bold]\[[Q][/bold]uitar"
    )


def _edit_letter(current_text: str) -> str:
    """Open an inline multiline editor using prompt_toolkit."""
    console.print("\n[bold cyan]Edite a carta abaixo. Ctrl+D para salvar, Ctrl+C para cancelar.[/bold cyan]\n")

    from prompt_toolkit.lexers import SimpleLexer
    from prompt_toolkit.widgets import TextArea
    from prompt_toolkit import Application as PTApp
    from prompt_toolkit.layout import Layout
    from prompt_toolkit.layout.containers import HSplit, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.key_binding import KeyBindings

    result = {"text": current_text, "saved": False}

    text_area = TextArea(
        text=current_text,
        multiline=True,
        scrollbar=True,
        wrap_lines=True,
    )

    kb = KeyBindings()

    @kb.add("c-d")
    def save(event):
        result["text"] = text_area.text
        result["saved"] = True
        event.app.exit()

    @kb.add("c-c")
    def cancel(event):
        result["saved"] = False
        event.app.exit()

    layout = Layout(
        HSplit([
            Window(
                content=FormattedTextControl(text="[Ctrl+D salvar | Ctrl+C cancelar]"),
                height=1,
            ),
            text_area,
        ])
    )

    app = PTApp(layout=layout, key_bindings=kb, full_screen=False)
    app.run()

    if result["saved"]:
        return result["text"]
    return current_text


def run_review() -> None:
    applications = get_pending_applications()

    if not applications:
        console.print("[yellow]Nenhuma candidatura pendente de revisão.[/yellow]")
        return

    total = len(applications)
    idx = 0

    while idx < len(applications):
        app = applications[idx]
        current_num = idx + 1

        console.clear()
        console.print(
            Columns(
                [
                    _render_job_panel(app, current_num, total),
                    _render_letter_panel(app.cover_letter),
                ],
                equal=True,
                expand=True,
            )
        )
        console.print(_render_actions())

        key = input("\n> ").strip().lower()

        if key == "a":
            update_application_status(app.id, "approved")
            console.print(f"[green]✓ Aprovada: {app.job_title} @ {app.company}[/green]")
            _open_url(app.job_url)
            console.print(f"[dim]→ Vaga aberta no navegador[/dim]")
            console.print(f"[dim]→ Anexe seu currículo: {CURRICULUM_PATH.resolve()}[/dim]")
            input("Pressione Enter para continuar...")
            idx += 1

        elif key == "c":
            if _copy_to_clipboard(app.cover_letter):
                console.print("[green]✓ Carta copiada para o clipboard.[/green]")
            else:
                console.print("[red]Erro ao copiar. Verifique se 'clip' está disponível.[/red]")

        elif key == "e":
            new_letter = _edit_letter(app.cover_letter)
            update_application_status(app.id, "pending", cover_letter=new_letter)
            app.cover_letter = new_letter
            console.print("[green]Carta atualizada.[/green]")
            # Re-show the same application with updated letter

        elif key == "r":
            reason = input("Motivo (opcional, Enter para pular): ").strip() or None
            update_application_status(app.id, "rejected", rejection_reason=reason)
            console.print(f"[red]✗ Rejeitada: {app.job_title} @ {app.company}[/red]")
            idx += 1

        elif key == "p":
            console.print("[dim]Pulada.[/dim]")
            idx += 1

        elif key == "q":
            console.print("[dim]Saindo da revisão.[/dim]")
            break

        else:
            console.print("[red]Tecla inválida. Use A, C, E, R, P ou Q.[/red]")

    remaining = get_pending_applications()
    if remaining:
        console.print(f"\n[yellow]{len(remaining)} candidatura(s) ainda pendente(s).[/yellow]")
    else:
        console.print("\n[green]Fila de revisão concluída![/green]")
