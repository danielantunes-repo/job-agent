import re
import yaml

from ..storage.db import update_job
from ..storage.models import Job

CORE_STACK = [
    "react", "next.js", "nextjs", "typescript", "angular", "java", "python",
]
ADJACENT_STACK = [
    "javascript", "node.js", "nodejs", "vue", "vue.js", "html", "css",
    "tailwind", "vite", "jest", "docker",
]
JUNIOR_SIGNALS = [
    "júnior", "junior", "jr.", "jr ", "trainee", "estágio", "estagio",
    "entry level", "entry-level", "recém-formado", "recem-formado",
    "sem experiência", "0 anos", "primeiro emprego",
]
LEARNING_SIGNALS = [
    "mentoria", "mentorship", "onboarding", "squad", "crescimento",
    "aprendizado", "growth", "treinamento", "training",
]
LOCATION_SIGNALS = [
    "remoto", "remote", "home office", "anywhere", "híbrido", "hibrido", "hybrid",
    "vila velha", "vitória", "vitoria", "espírito santo", "espirito santo", r"\bes\b",
]

COMPILED_CORE = [(t, re.compile(rf"\b{re.escape(t)}\b", re.IGNORECASE)) for t in CORE_STACK]
COMPILED_ADJACENT = [(t, re.compile(rf"\b{re.escape(t)}\b", re.IGNORECASE)) for t in ADJACENT_STACK]
COMPILED_JUNIOR = [re.compile(re.escape(s), re.IGNORECASE) for s in JUNIOR_SIGNALS]
COMPILED_LEARNING = [re.compile(re.escape(s), re.IGNORECASE) for s in LEARNING_SIGNALS]
COMPILED_LOCATION = [re.compile(p, re.IGNORECASE) for p in LOCATION_SIGNALS]


def score_job(job: Job, settings: dict | None = None) -> tuple[int, dict]:
    if settings is None:
        try:
            with open("config/settings.yaml") as f:
                settings = yaml.safe_load(f)
        except FileNotFoundError:
            settings = {}

    weights = settings.get("scoring", {}).get("weights", {})
    w_core = weights.get("core_stack_match", 25)
    w_core_max = weights.get("core_stack_max", 50)
    w_junior = weights.get("junior_friendly", 20)
    w_remote = weights.get("remote_hybrid", 15)
    w_adjacent = weights.get("adjacent_stack", 10)
    w_learning = weights.get("learning_culture", 5)

    penalties = settings.get("scoring", {}).get("penalties", {})
    p_senior = penalties.get("senior_required", -50)
    p_stack_miss = penalties.get("stack_mismatch", -20)

    text = f"{job.title} {job.description} {' '.join(job.stack_mentioned)}"
    breakdown: dict = {}
    total = 0

    # Core stack match (capped)
    matched_core = [name for name, pat in COMPILED_CORE if pat.search(text)]
    core_score = min(len(matched_core) * w_core, w_core_max)
    breakdown["core_stack"] = {"matched": matched_core, "score": core_score}
    total += core_score

    # Junior-friendly signal
    junior_hit = any(p.search(text) for p in COMPILED_JUNIOR)
    if junior_hit:
        breakdown["junior_friendly"] = w_junior
        total += w_junior
    else:
        breakdown["junior_friendly"] = 0

    # Remote / hybrid / location
    location_text = f"{job.location or ''} {job.description}"
    remote_hit = job.remote or any(p.search(location_text) for p in COMPILED_LOCATION)
    if remote_hit:
        breakdown["remote_hybrid"] = w_remote
        total += w_remote
    else:
        breakdown["remote_hybrid"] = 0

    # Adjacent stack
    matched_adjacent = [name for name, pat in COMPILED_ADJACENT if pat.search(text)]
    if matched_adjacent:
        breakdown["adjacent_stack"] = {"matched": matched_adjacent[:3], "score": w_adjacent}
        total += w_adjacent
    else:
        breakdown["adjacent_stack"] = {"matched": [], "score": 0}

    # Learning culture
    learning_hit = any(p.search(text) for p in COMPILED_LEARNING)
    if learning_hit:
        breakdown["learning_culture"] = w_learning
        total += w_learning
    else:
        breakdown["learning_culture"] = 0

    # Penalty: no core stack match at all
    if not matched_core:
        breakdown["penalty_stack_mismatch"] = p_stack_miss
        total += p_stack_miss

    total = max(0, min(100, total))
    return total, breakdown


def score_and_filter(jobs: list[Job], threshold: int = 40) -> tuple[list[Job], list[Job]]:
    """Score all jobs, return (qualifying, rejected_by_score)."""
    qualifying: list[Job] = []
    rejected: list[Job] = []

    for job in jobs:
        score, breakdown = score_job(job)
        job.score = score
        job.score_breakdown = breakdown

        if job.id:
            if score < threshold:
                update_job(job.id, score=score, score_breakdown=breakdown,
                           status="rejected", rejection_reason="below_threshold")
                job.status = "rejected"
                job.rejection_reason = "below_threshold"
                rejected.append(job)
            else:
                update_job(job.id, score=score, score_breakdown=breakdown)
                qualifying.append(job)
        else:
            if score < threshold:
                job.status = "rejected"
                job.rejection_reason = "below_threshold"
                rejected.append(job)
            else:
                qualifying.append(job)

    return qualifying, rejected
