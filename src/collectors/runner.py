import time
from datetime import datetime

import yaml

from ..storage.db import init_db, insert_job, insert_log, job_url_exists
from ..storage.models import Job
from .base import BaseCollector
from .gupy import GupyCollector
from .indeed import IndeedCollector
from .infojobs import InfoJobsCollector
from .linkedin import LinkedInCollector
from .programathor import ProgramathorCollector
from .remoteok import RemoteOkCollector


def run_collection(sources_path: str = "config/sources.yaml") -> dict:
    init_db()
    with open(sources_path) as f:
        config = yaml.safe_load(f)

    sources_cfg = config.get("sources", {})
    collectors: list[BaseCollector] = []

    if sources_cfg.get("remoteok", {}).get("enabled"):
        cfg = sources_cfg["remoteok"]
        collectors.append(RemoteOkCollector(tags=cfg.get("tags", []), max_jobs=cfg.get("max_jobs", 10)))

    if sources_cfg.get("programathor", {}).get("enabled"):
        cfg = sources_cfg["programathor"]
        collectors.append(ProgramathorCollector(search_params=cfg.get("search_params", []), max_jobs=cfg.get("max_jobs", 10)))

    if sources_cfg.get("infojobs", {}).get("enabled"):
        cfg = sources_cfg["infojobs"]
        collectors.append(InfoJobsCollector(search_params=cfg.get("search_params", []), max_jobs=cfg.get("max_jobs", 10)))

    if sources_cfg.get("gupy", {}).get("enabled"):
        cfg = sources_cfg["gupy"]
        collectors.append(GupyCollector(search_params=cfg.get("search_params", []), max_jobs=cfg.get("max_jobs", 10)))

    if sources_cfg.get("indeed", {}).get("enabled"):
        cfg = sources_cfg["indeed"]
        collectors.append(IndeedCollector(
            search_params=cfg.get("search_params", []),
            location=cfg.get("location", "Brasil"),
            max_jobs=cfg.get("max_jobs", 10),
        ))

    if sources_cfg.get("linkedin", {}).get("enabled"):
        cfg = sources_cfg["linkedin"]
        collectors.append(LinkedInCollector(
            search_params=cfg.get("search_params", []),
            location=cfg.get("location", "Brasil"),
            max_jobs=cfg.get("max_jobs", 10),
        ))

    stats = {"total_found": 0, "total_new": 0, "total_skipped": 0, "by_source": {}}
    start = datetime.now()

    for collector in collectors:
        jobs = collector.collect()
        new = 0
        skipped = 0

        for job in jobs:
            if job_url_exists(job.url):
                skipped += 1
            else:
                insert_job(job)
                new += 1

        stats["total_found"] += len(jobs)
        stats["total_new"] += new
        stats["total_skipped"] += skipped
        stats["by_source"][collector.name] = {"found": len(jobs), "new": new, "skipped": skipped}

    duration = (datetime.now() - start).total_seconds()
    insert_log("INFO", "collection.run", f"Completed in {duration:.1f}s. New: {stats['total_new']}, Skipped: {stats['total_skipped']}")

    return stats
