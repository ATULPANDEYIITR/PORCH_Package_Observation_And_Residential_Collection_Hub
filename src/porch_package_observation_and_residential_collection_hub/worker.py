"""CLI worker for dispatching durable notification outbox events."""
from __future__ import annotations

import argparse
import logging
import signal
from collections.abc import Callable
from threading import Event

from sqlalchemy.orm import Session

from .config import load_settings
from .db import build_engine, build_session_factory
from .gateways import WebhookNotificationGateway
from .notifications import NotificationGateway, OutboxDispatcher

LOGGER = logging.getLogger("porch.notification_worker")


def run_worker(
    session_factory: Callable[[], Session],
    gateway: NotificationGateway,
    *,
    batch_size: int = 50,
    poll_interval_seconds: float = 5.0,
    max_attempts: int = 5,
    once: bool = False,
    stop_event: Event | None = None,
) -> dict[str, int]:
    """Dispatch queued notifications until stopped or one batch is processed."""
    if not 1 <= batch_size <= 500:
        raise ValueError("batch_size must be between 1 and 500")
    if not 0.5 <= poll_interval_seconds <= 300.0:
        raise ValueError("poll_interval_seconds must be between 0.5 and 300")
    if not 1 <= max_attempts <= 20:
        raise ValueError("max_attempts must be between 1 and 20")

    stop = stop_event or Event()
    dispatcher = OutboxDispatcher(max_attempts=max_attempts)
    last_result = {"claimed": 0, "sent": 0, "retrying": 0, "failed": 0}
    while not stop.is_set():
        with session_factory() as session:
            last_result = dispatcher.dispatch_batch(session, gateway, batch_size=batch_size)
        LOGGER.info(
            "Notification batch: claimed=%d sent=%d retrying=%d failed=%d",
            last_result["claimed"],
            last_result["sent"],
            last_result["retrying"],
            last_result["failed"],
        )
        if once:
            return last_result
        if last_result["claimed"] == 0:
            stop.wait(poll_interval_seconds)
    return last_result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="PORCH notification outbox worker")
    parser.add_argument("--once", action="store_true", help="process one batch and exit")
    parser.add_argument("--batch-size", type=int, help="override the configured batch size")
    parser.add_argument("--poll-interval", type=float, help="override idle polling interval in seconds")
    args = parser.parse_args(argv)

    settings = load_settings()
    if not settings.notification_webhook_url or not settings.notification_webhook_token:
        parser.error(
            "set PORCH_NOTIFICATION_WEBHOOK_URL and PORCH_NOTIFICATION_WEBHOOK_TOKEN before starting the worker"
        )
    batch_size = (
        settings.notification_batch_size if args.batch_size is None else args.batch_size
    )
    poll_interval = (
        settings.notification_poll_interval_seconds
        if args.poll_interval is None
        else args.poll_interval
    )
    gateway = WebhookNotificationGateway(
        settings.notification_webhook_url,
        settings.notification_webhook_token,
        timeout_seconds=settings.notification_webhook_timeout_seconds,
    )
    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)
    stop = Event()

    def request_stop(_signal_number, _frame) -> None:
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    logging.basicConfig(
        level=getattr(logging, settings.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    LOGGER.info("Notification worker started")
    try:
        run_worker(
            session_factory,
            gateway,
            batch_size=batch_size,
            poll_interval_seconds=poll_interval,
            max_attempts=settings.notification_max_attempts,
            once=args.once,
            stop_event=stop,
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
