"""Process one batch on demand with python -m app.features.projects.file_cleanup."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.features.projects import utils
from app.models.project_document import ProjectDocument
from app.models.project_file_deletion import ProjectFileDeletion


logger = logging.getLogger(__name__)
POLL_INTERVAL_SECONDS = 30
MAX_RETRY_SECONDS = 3600
BATCH_SIZE = 25


def _referenced_project_paths(db: Session, pending_paths: set[Path]) -> set[Path]:
    referenced = set()
    paths = db.query(ProjectDocument.file_path).yield_per(500)
    for (stored_path,) in paths:
        try:
            path = utils.resolve_project_file(stored_path)
        except HTTPException:
            continue
        if path in pending_paths:
            referenced.add(path)
            if referenced == pending_paths:
                break
    return referenced


def _schedule_retry(job: ProjectFileDeletion, error: Exception):
    job.attempts += 1
    delay = min(MAX_RETRY_SECONDS, POLL_INTERVAL_SECONDS * 2 ** min(job.attempts - 1, 7))
    job.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
    job.last_error = str(error)
    logger.warning("Project file deletion %s will be retried: %s", job.id, error)


def process_project_file_deletions(db: Session):
    jobs = (
        db.query(ProjectFileDeletion)
        .filter(ProjectFileDeletion.next_attempt_at <= func.now())
        .order_by(ProjectFileDeletion.next_attempt_at, ProjectFileDeletion.id)
        .limit(BATCH_SIZE)
        .with_for_update(skip_locked=True)
        .all()
    )
    pending = []
    for job in jobs:
        try:
            path = utils.resolve_project_file(job.file_path)
        except (OSError, HTTPException) as exc:
            _schedule_retry(job, exc)
        else:
            pending.append((job, path))

    if pending:
        try:
            referenced = _referenced_project_paths(db, {path for _, path in pending})
        except OSError as exc:
            # Keep all files if the reference check could not finish.
            for job, _ in pending:
                _schedule_retry(job, exc)
        else:
            for job, path in pending:
                try:
                    if path not in referenced:
                        path.unlink(missing_ok=True)
                except OSError as exc:
                    _schedule_retry(job, exc)
                else:
                    db.delete(job)
    db.commit()


def run_project_file_cleanup():
    try:
        with SessionLocal() as db:
            process_project_file_deletions(db)
    except Exception:
        logger.exception("Project file cleanup failed; pending jobs will be retried")


async def poll_project_file_cleanup(stop: asyncio.Event):
    while not stop.is_set():
        await asyncio.to_thread(run_project_file_cleanup)
        try:
            await asyncio.wait_for(stop.wait(), timeout=POLL_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass


if __name__ == "__main__":
    with SessionLocal() as session:
        process_project_file_deletions(session)
