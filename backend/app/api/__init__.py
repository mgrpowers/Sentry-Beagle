from fastapi import APIRouter

from app.api import audit, cases, upload

api_router = APIRouter()
api_router.include_router(cases.router, prefix="/cases", tags=["cases"])
api_router.include_router(upload.router, prefix="/cases", tags=["upload"])
api_router.include_router(audit.router, prefix="/cases", tags=["audit"])
