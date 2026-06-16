from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from aafep.api.routes import router as aafep_router


app = FastAPI(
    title="AAFEP - Attachment-Aware FIO Extraction Pipeline",
    version="0.1.0",
    description="Extract F.I.Sh. from main documents and referenced attachments.",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "service": "AAFEP - Attachment-Aware FIO Extraction Pipeline",
        "status": "running",
        "docs": "/docs",
        "health": "/health",
        "api_health": "/api/v1/health",
        "extract_fio": "/api/v1/extract-fio",
    }


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "AAFEP",
        "version": "0.1.0",
    }


app.include_router(aafep_router)