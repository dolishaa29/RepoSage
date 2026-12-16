import os
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .routers import fix, github, job, notification, review, stats, user, webhook
from .services.job_service import recover
from .services.sync_service import sync_forever

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5174")
SYNC_EVERY_MINUTES = int(os.getenv("SYNC_EVERY_MINUTES", "3"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    if SYNC_EVERY_MINUTES > 0:
        threading.Thread(target=sync_forever, args=(SYNC_EVERY_MINUTES,), daemon=True).start()
    stop = threading.Event()
    threading.Thread(target=recover, args=(stop,), daemon=True).start()
    try:
        yield
    finally:
        stop.set()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Unavailable-Accounts"],
)

app.include_router(user.router)
app.include_router(github.router)
app.include_router(review.router)
app.include_router(fix.router)
app.include_router(stats.router)
app.include_router(notification.router)
app.include_router(job.router)
app.include_router(webhook.router)


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}
