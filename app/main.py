from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyCookie

from core.config import get_settings
from core.lifespan import lifespan
from routes.health import router as health_router
from routes.auth import router as auth_router
from routes.audit import router as audit_router
from routes.billing import router as billing_router
from routes.pilot import router as request_pilot


settings = get_settings()

# для Swagger UI — чтобы показывался замок "Authorize" с cookie
cookie_scheme = APIKeyCookie(name="session", auto_error=False)

app = FastAPI(
    title="Amazon Audit Service",
    description="Сквозной аудит товара: от запуска до первых продаж",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(audit_router)
app.include_router(billing_router)
app.include_router(request_pilot)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
    )
