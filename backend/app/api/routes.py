from __future__ import annotations

from fastapi import APIRouter

from . import admin, audit, auth, cases, dashboard, screenings, training

router = APIRouter()
router.include_router(admin.router)
router.include_router(auth.router)
router.include_router(screenings.router)
router.include_router(cases.router)
router.include_router(dashboard.router)
router.include_router(audit.router)
router.include_router(training.router)
