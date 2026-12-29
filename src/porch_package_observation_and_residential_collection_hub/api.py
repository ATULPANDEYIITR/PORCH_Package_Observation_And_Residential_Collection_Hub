"""Versioned FastAPI routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from .domain import PackageStatus
from .models import AuditEvent, CollectionRecord, NotificationOutbox
from .repositories import AuditRepository
from .schemas import (
    AuditResponse,
    CollectionCreate,
    CollectionResponse,
    NotificationResponse,
    PackageCreate,
    PackageResponse,
    TerminalStatusUpdate,
)
from .security import Actor, role_dependency
from .service import ProjectService as _LegacyProjectService
from .services import ConflictError, NotFoundError, PackageService, analytics_summary


def _package_view(package, actor: Actor) -> dict:
    data = PackageResponse.model_validate(package).model_dump()
    if actor.role == "collector":
        data["recipient_contact"] = None
    return data


def build_api_router(session_dependency, actor_dependency) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    admin_or_concierge = role_dependency(actor_dependency, "admin", "concierge")
    package_reader = role_dependency(actor_dependency, "admin", "concierge", "collector")
    collector_or_above = role_dependency(actor_dependency, "admin", "concierge", "collector")
    admin_only = role_dependency(actor_dependency, "admin")

    @router.post("/packages", response_model=PackageResponse, status_code=status.HTTP_201_CREATED)
    def create_package(payload: PackageCreate, session: Session = Depends(session_dependency), actor: Actor = Depends(admin_or_concierge)):
        try:
            package = PackageService(session).create_package(payload.model_dump(), actor=actor.subject)
            session.commit()
            session.refresh(package)
            return package
        except ConflictError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            session.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="A package with this tracking_code already exists") from exc

    @router.get("/packages", response_model=list[PackageResponse])
    def list_packages(
        package_status: PackageStatus | None = Query(default=None, alias="status"),
        unit_number: str | None = Query(default=None, min_length=1, max_length=32),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=100),
        session: Session = Depends(session_dependency),
        actor: Actor = Depends(package_reader),
    ):
        items = PackageService(session).list_packages(status=package_status.value if package_status else None, unit_number=unit_number, offset=offset, limit=limit)
        return [_package_view(package, actor) for package in items]

    @router.get("/packages/{package_id}", response_model=PackageResponse)
    def get_package(package_id: str, session: Session = Depends(session_dependency), actor: Actor = Depends(package_reader)):
        try:
            return _package_view(PackageService(session).get_package(package_id), actor)
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/packages/{package_id}/notifications/acknowledge", response_model=PackageResponse)
    def acknowledge_notification(package_id: str, session: Session = Depends(session_dependency), actor: Actor = Depends(admin_or_concierge)):
        try:
            package = PackageService(session).mark_notified(package_id, actor=actor.subject)
            session.commit()
            session.refresh(package)
            return _package_view(package, actor)
        except NotFoundError as exc:
            session.rollback()
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except StaleDataError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="Package was modified concurrently; reload and retry") from exc
        except ValueError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/packages/{package_id}/collections", response_model=PackageResponse)
    def collect_package(package_id: str, payload: CollectionCreate, session: Session = Depends(session_dependency), actor: Actor = Depends(collector_or_above)):
        try:
            package = PackageService(session).collect_package(
                package_id,
                actor=actor.subject,
                recipient_name=payload.recipient_name,
                verification_method=payload.verification_method.value,
                verification_note=payload.verification_note,
            )
            session.commit()
            session.refresh(package)
            return package
        except NotFoundError as exc:
            session.rollback()
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except StaleDataError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="Package was modified concurrently; reload and retry") from exc
        except ValueError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.get("/packages/{package_id}/collections", response_model=list[CollectionResponse])
    def list_collections(package_id: str, session: Session = Depends(session_dependency), actor: Actor = Depends(package_reader)):
        try:
            PackageService(session).get_package(package_id)
        except NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        statement = select(CollectionRecord).where(CollectionRecord.package_id == package_id).order_by(CollectionRecord.handed_over_at.desc())
        return list(session.scalars(statement))

    @router.post("/packages/{package_id}/status", response_model=PackageResponse)
    def update_terminal_status(package_id: str, payload: TerminalStatusUpdate, session: Session = Depends(session_dependency), actor: Actor = Depends(admin_or_concierge)):
        try:
            package = PackageService(session).change_terminal_status(package_id, target_status=payload.status.value, actor=actor.subject, reason=payload.reason)
            session.commit()
            session.refresh(package)
            return package
        except NotFoundError as exc:
            session.rollback()
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except StaleDataError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="Package was modified concurrently; reload and retry") from exc
        except ValueError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.get("/notifications/outbox", response_model=list[NotificationResponse])
    def list_notification_outbox(limit: int = Query(default=100, ge=1, le=500), session: Session = Depends(session_dependency), actor: Actor = Depends(admin_or_concierge)):
        statement = select(NotificationOutbox).where(NotificationOutbox.status == "pending").order_by(NotificationOutbox.created_at).limit(limit)
        return list(session.scalars(statement))

    @router.get("/notifications/outbox/failed", response_model=list[NotificationResponse])
    def list_failed_notifications(
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=500),
        session: Session = Depends(session_dependency),
        actor: Actor = Depends(admin_only),
    ):
        statement = (
            select(NotificationOutbox)
            .where(NotificationOutbox.status == "failed")
            .order_by(NotificationOutbox.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(session.scalars(statement))

    @router.post("/notifications/outbox/{notification_id}/retry", response_model=NotificationResponse)
    def retry_failed_notification(
        notification_id: str,
        session: Session = Depends(session_dependency),
        actor: Actor = Depends(admin_only),
    ):
        notification = session.scalar(
            select(NotificationOutbox)
            .where(NotificationOutbox.id == notification_id)
            .with_for_update()
        )
        if notification is None:
            raise HTTPException(status_code=404, detail="Notification was not found")
        if notification.status != "failed":
            raise HTTPException(status_code=409, detail="Only failed notifications can be retried")

        previous_attempts = notification.attempts
        previous_error = notification.last_error
        try:
            AuditRepository(session).record(
                actor=actor.subject,
                action="notification.retry_requested",
                resource_type="notification",
                resource_id=notification.id,
                details={
                    "previous_attempts": previous_attempts,
                    "previous_error": previous_error,
                },
            )
            notification.status = "pending"
            notification.attempts = 0
            notification.processing_at = None
            notification.next_attempt_at = None
            notification.last_error = None
            notification.sent_at = None
            session.commit()
            session.refresh(notification)
            return notification
        except Exception:
            session.rollback()
            raise

    @router.get("/analytics/summary")
    def get_analytics(session: Session = Depends(session_dependency), actor: Actor = Depends(admin_or_concierge)):
        return analytics_summary(session)

    @router.get("/audit", response_model=list[AuditResponse])
    def list_audit_events(
        resource_id: str | None = None,
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=500),
        session: Session = Depends(session_dependency),
        actor: Actor = Depends(admin_only),
    ):
        statement = select(AuditEvent).order_by(AuditEvent.created_at.desc()).offset(offset).limit(limit)
        if resource_id:
            statement = statement.where(AuditEvent.resource_id == resource_id)
        return list(session.scalars(statement))

    return router


_legacy_service = _LegacyProjectService()


def create_record(payload: dict) -> dict:
    """Create a process-local legacy record; use /api/v1/packages for new integrations."""
    return _legacy_service.create(payload)


def get_record(record_id: str) -> dict:
    """Get a process-local legacy record; use GET /api/v1/packages/{id} for new integrations."""
    return _legacy_service.get(record_id)
