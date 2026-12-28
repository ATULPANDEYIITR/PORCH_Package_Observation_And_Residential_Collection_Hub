"""Create package custody, collection, notification and audit tables.

Revision ID: 0001_initial
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "packages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("tracking_code", sa.String(length=64), nullable=False),
        sa.Column("carrier", sa.String(length=80), nullable=False),
        sa.Column("sender", sa.String(length=120)),
        sa.Column("unit_number", sa.String(length=32), nullable=False),
        sa.Column("recipient_name", sa.String(length=120), nullable=False),
        sa.Column("recipient_contact", sa.String(length=160)),
        sa.Column("description", sa.String(length=240)),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notified_at", sa.DateTime(timezone=True)),
        sa.Column("collected_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tracking_code", name="uq_packages_tracking_code"),
        sa.CheckConstraint("length(tracking_code) BETWEEN 3 AND 64", name="ck_packages_tracking_code_length"),
        sa.CheckConstraint("length(unit_number) BETWEEN 1 AND 32", name="ck_packages_unit_number_length"),
        sa.CheckConstraint("status IN ('arrived', 'notified', 'collected', 'returned', 'lost')", name="ck_packages_status"),
    )
    op.create_index("ix_packages_status_received_at", "packages", ["status", "received_at"])
    op.create_index("ix_packages_unit_status", "packages", ["unit_number", "status"])
    op.create_table(
        "collection_records",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("package_id", sa.String(length=36), sa.ForeignKey("packages.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("collected_by", sa.String(length=80), nullable=False),
        sa.Column("recipient_name", sa.String(length=120), nullable=False),
        sa.Column("verification_method", sa.String(length=32), nullable=False),
        sa.Column("verification_note", sa.String(length=240)),
        sa.Column("handed_over_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("verification_method IN ('otp', 'id_check', 'resident_confirmation')", name="ck_collection_records_verification_method"),
    )
    op.create_index("ix_collection_records_package_handover", "collection_records", ["package_id", "handed_over_at"])
    op.create_table(
        "notification_outbox",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("package_id", sa.String(length=36), sa.ForeignKey("packages.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("destination", sa.String(length=160), nullable=False),
        sa.Column("template", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("processing_at", sa.DateTime(timezone=True)),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(length=240)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("attempts >= 0", name="ck_notification_outbox_attempts_nonnegative"),
        sa.CheckConstraint("status IN ('pending', 'processing', 'sent', 'failed')", name="ck_notification_outbox_status"),
        sa.CheckConstraint("channel IN ('in_app', 'email', 'sms')", name="ck_notification_outbox_channel"),
    )
    op.create_index("ix_notification_outbox_status_created", "notification_outbox", ["status", "created_at"])
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("actor", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=36), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_resource_created", "audit_events", ["resource_type", "resource_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_events_resource_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_notification_outbox_status_created", table_name="notification_outbox")
    op.drop_table("notification_outbox")
    op.drop_index("ix_collection_records_package_handover", table_name="collection_records")
    op.drop_table("collection_records")
    op.drop_index("ix_packages_unit_status", table_name="packages")
    op.drop_index("ix_packages_status_received_at", table_name="packages")
    op.drop_table("packages")
