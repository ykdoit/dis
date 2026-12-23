"""应用入口。

启动方式（在 backend 目录下）：
    uvicorn app.main:app --reload --port 8000
注意：一期约定单 worker，不要加 --workers，否则后台任务与进程内限流会失效。
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import admin_ext
from app.api.v1 import admin as admin_api
from app.api.v1 import auth as auth_api
from app.api.v1 import files as files_api
from app.api.v1 import health as health_api
from app.api.v1 import models as models_api
from app.api.v1 import public as public_api
from app.api.v1 import scenarios as scenarios_api
from app.api.v1 import sim as sim_api
from app.core.config import settings
from app.core.db import init_db
from app.core.errors import register_exception_handlers
from app.core.middleware import RequestIDMiddleware
from app.services.seed import bootstrap


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    bootstrap()
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestIDMiddleware)

app.include_router(auth_api.router, prefix=settings.api_prefix)
app.include_router(health_api.router, prefix=settings.api_prefix)
app.include_router(public_api.router, prefix=settings.api_prefix)
app.include_router(admin_ext.public_router, prefix=f"{settings.api_prefix}/public")
app.include_router(admin_api.router, prefix=settings.api_prefix)
app.include_router(files_api.router, prefix=f"{settings.api_prefix}/files")
app.include_router(models_api.router, prefix=settings.api_prefix)
app.include_router(scenarios_api.router, prefix=settings.api_prefix)
app.include_router(sim_api.router, prefix=settings.api_prefix)

# 本地文件直接由静态目录暴露：瓦片、影像、推演结果、视频
app.mount("/files", StaticFiles(directory=str(settings.data_dir)), name="files")


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.app_name}
