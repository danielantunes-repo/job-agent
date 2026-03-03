import re
import yaml

from ..storage.db import application_exists_for_url, insert_application, insert_log
from ..storage.models import Application, Job

FOOTER_PT = (
    "\n\nAtenciosamente,\nDaniel Antunes\n\n"
    "P.S. Esta candidatura foi enviada via meu agente autônomo de aplicações — "
    "um projeto pessoal em Python. Código disponível em github.com/danielantunes-repo/job-agent."
)
FOOTER_EN = (
    "\n\nBest regards,\nDaniel Antunes\n\n"
    "P.S. This application was sent via my personal autonomous job application agent — "
    "a Python project. Code available at github.com/danielantunes-repo/job-agent."
)

PORTUGUESE_MARKERS = [
    "desenvolvedor", "vaga", "empresa", "experiência", "requisitos",
    "habilidades", "benefícios", "salário", "contratação", "oportunidade",
]


def detect_language(text: str) -> str:
    """Return 'pt' or 'en' based on job description content."""
    text_lower = text.lower()
    pt_hits = sum(1 for m in PORTUGUESE_MARKERS if m in text_lower)
    return "pt" if pt_hits >= 2 else "en"


def _match_projects(job: Job, profile: dict) -> list[dict]:
    """Return candidate projects whose stack overlaps with the job's mentioned stack."""
    job_tech = set(t.lower() for t in job.stack_mentioned)
    job_text = job.description.lower()

    matched = []
    for project in profile.get("projects", []):
        proj_stack = [t.lower() for t in project.get("stack", [])]
        if any(t in job_tech or t in job_text for t in proj_stack):
            matched.append(project)

    return matched


def _build_prompt(job: Job, profile: dict, language: str) -> str:
    candidate = profile.get("candidate", {})
    stack = profile.get("stack", {})
    experience = profile.get("experience", [])
    matched_projects = _match_projects(job, profile)
    tone = candidate.get("tone", "direto, sem clichês, máximo 250 palavras")

    if language == "pt":
        lang_instruction = "Escreva em português brasileiro."
        greeting = f"Olá time da {job.company},"
        footer = FOOTER_PT
    else:
        lang_instruction = "Write in English."
        greeting = f"Hello {job.company} team,"
        footer = FOOTER_EN

    projects_text = ""
    if matched_projects:
        projects_text = "\n\nPROJETOS RELEVANTES DO CANDIDATO:\n" if language == "pt" else "\n\nCANDIDATE'S RELEVANT PROJECTS:\n"
        for p in matched_projects[:2]:
            highlights = "\n".join(f"  - {h}" for h in p.get("highlights", []))
            projects_text += f"- {p['name']} ({', '.join(p.get('stack', []))})\n{highlights}\n"

    exp_text = ""
    if experience:
        exp_text = "\n\nEXPERIÊNCIA:\n" if language == "pt" else "\n\nEXPERIENCE:\n"
        for e in experience[:2]:
            highlights = "\n".join(f"  - {h}" for h in e.get("highlights", []))
            exp_text += f"- {e['role']} @ {e['company']} ({e['period']})\n{highlights}\n"

    prompt = f"""Você é um assistente especialista em cartas de apresentação para desenvolvedores de software.

{lang_instruction}

PERFIL DO CANDIDATO:
- Nome: {candidate.get('name')}
- Stack principal: {', '.join(stack.get('core', []))}
- Stack adjacente: {', '.join(stack.get('adjacent', [])[:8])}
- LinkedIn: {candidate.get('linkedin')}
- GitHub: {candidate.get('github')}
- Portfólio: {candidate.get('portfolio')}
{exp_text}{projects_text}

VAGA:
- Título: {job.title}
- Empresa: {job.company}
- Localização: {job.location or 'Não informado'}
- Tecnologias mencionadas: {', '.join(job.stack_mentioned) or 'Não informado'}
- Descrição completa:
{job.description[:2000]}

INSTRUÇÕES:
- Tom: {tone}
- Inicie com: "{greeting}"
- Conecte explicitamente a experiência/projetos do candidato com as necessidades da vaga
- Mencione tecnologias específicas da vaga que o candidato domina
- Seja direto e concreto, evite clichês como "sou apaixonado" ou "tenho muito a contribuir"
- Máximo 250 palavras no corpo da carta (NÃO inclua assinatura ou P.S. — será adicionado automaticamente)
- Foque em valor concreto que o candidato entrega

Escreva APENAS o corpo da carta, sem assinatura:"""

    return prompt


def generate_letter(job: Job, profile_path: str = "config/profile.yaml", settings_path: str = "config/settings.yaml") -> Application | None:
    """Generate a cover letter for a job. Returns Application object or None if cached."""
    if application_exists_for_url(job.url):
        insert_log("INFO", "letter.cached", f"Letter already exists for {job.url}")
        return None

    with open(profile_path) as f:
        profile = yaml.safe_load(f)
    with open(settings_path) as f:
        settings = yaml.safe_load(f)

    language = detect_language(job.description)
    footer = FOOTER_PT if language == "pt" else FOOTER_EN
    prompt = _build_prompt(job, profile, language)

    llm_cfg = settings.get("llm", {})
    provider = llm_cfg.get("provider", "anthropic")
    model = llm_cfg.get("model", "claude-haiku-4-5-20251001")
    max_tokens = llm_cfg.get("max_tokens", 800)

    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic()
        message = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        letter_body = message.content[0].text.strip()
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")

    full_letter = letter_body + footer

    app = Application(
        job_id=job.id or 0,
        job_url=job.url,
        job_title=job.title,
        company=job.company,
        cover_letter=full_letter,
        status="pending",
    )
    app_id = insert_application(app)
    app.id = app_id

    insert_log("INFO", "letter.generated", f"{job.title} @ {job.company} (lang={language})")
    return app


def generate_letters_for_jobs(jobs: list[Job], **kwargs) -> list[Application]:
    """Generate letters for a list of qualifying jobs."""
    apps: list[Application] = []
    for job in jobs:
        try:
            app = generate_letter(job, **kwargs)
            if app:
                apps.append(app)
        except Exception as exc:
            insert_log("ERROR", "letter.generation_failed", f"{job.url}: {exc}")
            print(f"  [erro] {job.title} @ {job.company}: {exc}")
    return apps
