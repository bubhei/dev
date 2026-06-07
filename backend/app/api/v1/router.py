"""Aggregate v1 routers."""

from fastapi import APIRouter

from app.api.v1.routers import (
    academics,
    active_users,
    attendance,
    audit,
    auth,
    billing,
    branding,
    devices,
    gateway,
    guardians,
    health,
    notifications,
    onboarding,
    reports,
    role_templates,
    roles,
    school_levels,
    schools,
    students,
    users,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(branding.router)
api_router.include_router(onboarding.router)
api_router.include_router(school_levels.router)
api_router.include_router(schools.router)
api_router.include_router(users.router)
api_router.include_router(roles.router)
api_router.include_router(role_templates.router)
api_router.include_router(active_users.router)
api_router.include_router(academics.router)
api_router.include_router(students.router)
api_router.include_router(guardians.router)
api_router.include_router(devices.router)
api_router.include_router(gateway.router)
api_router.include_router(attendance.router)
api_router.include_router(notifications.router)
api_router.include_router(reports.router)
api_router.include_router(audit.router)
api_router.include_router(billing.router)
api_router.include_router(webhooks.router)
