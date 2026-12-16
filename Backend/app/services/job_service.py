import logging
import threading
from datetime import datetime, timedelta, timezone

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.orm import Session

from ..core.db import SessionLocal
from ..models.job import Job
from ..models.user import User
from .notification_service import add_notification

MAX_JOB_TIME = timedelta(minutes=45)
MAX_ERROR_IN_NOTIFICATION = 200
MAX_JOBS_PER_HOUR = 20


def start_job(db: Session, user: User, background: BackgroundTasks, kind: str, repo: str, payload):
    one_hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
    jobs_this_hour = db.query(Job).filter(Job.user_id == user.id, Job.created_at > one_hour_ago).count()
    if jobs_this_hour >= MAX_JOBS_PER_HOUR:
        raise HTTPException(status_code=429, detail=f"You can start {MAX_JOBS_PER_HOUR} AI jobs per hour. Please try again later")

    job = Job(user_id=user.id, kind=kind, status="queued", result={"repo": repo, "data": payload})
    db.add(job)
    db.commit()
    background.add_task(run_job, job.id)
    return to_response(job)


def execute(db, user, kind, repo, data):
    from ..schemas.fix import FixDto, FixResponse
    from ..schemas.review import ReviewResponse
    from .agent import code_index
    from .review import review_service
    from .fix import fix_service
    if kind == "Indexing":
        return {"chunks": code_index.index_repo(db, user, repo)}
    if kind == "Review":
        review = review_service.review_pr(db, user, repo, data["pr_number"])
        return ReviewResponse.model_validate(review).model_dump(mode="json")
    if kind == "Fix":
        dto = FixDto.model_validate(data)
        fix = fix_service.make_fix(db, user, repo, dto.pr_number, dto.finding)
        return FixResponse.model_validate(fix).model_dump(mode="json")
    if kind == "Question":
        from .analysis import answer
        return answer(user, repo, data["question"])
    raise ValueError("Unsupported job")


def recover(stop: threading.Event):
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                cutoff = datetime.now(timezone.utc) - MAX_JOB_TIME
                db.query(Job).filter(Job.status.in_(["queued", "running"]), Job.created_at < cutoff).update(
                    {"status": "failed", "error": "Job timed out", "result": None}, synchronize_session=False)
                db.commit()
                queued = db.query(Job.id).filter_by(status="queued").order_by(Job.id).limit(20).all()
            for (job_id,) in queued:
                if stop.is_set():
                    return
                run_job(job_id)
        except Exception:
            logging.error("Job recovery failed", exc_info=False)
        stop.wait(30)


def run_job(job_id: int):
    db = SessionLocal()
    try:
        job = db.query(Job).filter_by(id=job_id, status="queued").with_for_update().first()
        if job is None:
            return
        user_id, kind, request = job.user_id, job.kind, job.result
        repo = request["repo"]
        job.status, job.result = "running", None
        db.commit()
        try:
            result = execute(db, db.get(User, user_id), kind, repo, request["data"])
            status = "done"
            error = None
        except HTTPException as e:
            db.rollback()
            result = None
            status = "failed"
            error = str(e.detail)
        except Exception as exc:
            logging.error("Job %s failed (%s)", job_id, type(exc).__name__)
            db.rollback()
            result = None
            status = "failed"
            error = f"The {kind} job failed, please try again"

        job = db.query(Job).filter_by(id=job_id, status="running").with_for_update().first()
        if job is None:
            return
        job.status = status
        job.result = result
        job.error = error
        if status == "failed":
            add_notification(db, user_id, "job_failed", f"{kind} failed in {repo}: {error[:MAX_ERROR_IN_NOTIFICATION]}", repo)
        db.commit()
    finally:
        db.close()


def get_job(db: Session, user: User, job_id: int):
    job = db.query(Job).filter(Job.id == job_id, Job.user_id == user.id).with_for_update().first()
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    created = job.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    if job.status in ("running", "queued") and datetime.now(timezone.utc) - created > MAX_JOB_TIME:
        job.result = None
        job.status = "failed"
        job.error = "This job stopped, please try again"
        db.commit()
    return to_response(job)


def to_response(job: Job):
    if job.status == "queued":
        return {"job_id": job.id, "status": "running"}
    return {"job_id": job.id, "status": job.status, "result": job.result, "error": job.error}
