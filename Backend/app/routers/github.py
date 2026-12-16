from pydantic import BaseModel, Field
from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..core.auth import auth
from ..core.db import get_db
from ..models.user import User
from ..schemas.github import GithubCodeDto, IndexResponse, PullResponse, RepoResponse
from ..schemas.job import JobResponse
from ..schemas.user import TokenResponse, UserResponse
from ..services import analysis, github_service, job_service
from ..services.agent import code_index

router = APIRouter(prefix="/github", tags=["GitHub"])


@router.get("/callback", include_in_schema=False)
def github_callback(request: Request):
    query = request.url.query
    target = github_service.FRONTEND_CALLBACK_URL
    return RedirectResponse(f"{target}?{query}" if query else target, status_code=303)


@router.post("/login", response_model=TokenResponse)
def github_login(data: GithubCodeDto, db: Session = Depends(get_db)):
    token = github_service.login(db, data.code)
    return TokenResponse(access_token=token)


@router.post("/connect", response_model=UserResponse)
def github_connect(data: GithubCodeDto, user: User = Depends(auth), db: Session = Depends(get_db)):
    return github_service.connect(db, user, data.code)


@router.get("/repos", response_model=list[RepoResponse])
def repos(response: Response, user: User = Depends(auth)):
    unavailable = []
    result = github_service.get_repos(user, unavailable)
    if unavailable:
        response.headers["X-Unavailable-Accounts"] = ", ".join(unavailable)
    return result


@router.get("/repos/{owner}/{name}/pulls", response_model=list[PullResponse])
def pulls(owner: str, name: str, user: User = Depends(auth)):
    return github_service.get_pulls(user, f"{owner}/{name}")


@router.get("/repos/{owner}/{name}/index", response_model=IndexResponse)
def index_status(owner: str, name: str, user: User = Depends(auth), db: Session = Depends(get_db)):
    return IndexResponse(chunks=code_index.count_chunks(db, user, f"{owner}/{name}"))


@router.post("/repos/{owner}/{name}/index", response_model=JobResponse)
def index_repo(owner: str, name: str, background: BackgroundTasks, user: User = Depends(auth), db: Session = Depends(get_db)):
    repo = f"{owner}/{name}"

    return job_service.start_job(db, user, background, "Indexing", repo, {})


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1200, pattern=r"\S")


@router.get("/repos/{owner}/{name}/analysis")
def analyze(owner: str, name: str, user: User = Depends(auth), db: Session = Depends(get_db)):
    return analysis.overview(db, user, f"{owner}/{name}")


@router.post("/repos/{owner}/{name}/ask", response_model=JobResponse)
def ask(owner: str, name: str, data: Question, background: BackgroundTasks,
        user: User = Depends(auth), db: Session = Depends(get_db)):
    return job_service.start_job(db, user, background, "Question", f"{owner}/{name}", data.model_dump())
