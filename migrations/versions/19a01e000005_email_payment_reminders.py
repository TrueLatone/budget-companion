"""Add opt-in email reminders and durable per-bill delivery claims."""

from alembic import op
import sqlalchemy as sa

revision = "19a01e000005"
down_revision = "19a01e000004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user_preferences", sa.Column(
        "email_reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.false(),
    ))
    op.add_column("user_preferences", sa.Column("email_reminder_locale", sa.String(2), nullable=True))
    op.create_table(
        "payment_reminder_deliveries",
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("reminder_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["task_id"], ["assigned_expense_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("task_id", "reminder_date"),
        sa.CheckConstraint(
            "status IN ('CLAIMED', 'SENT', 'REJECTED', 'UNCERTAIN')", name="payment_reminder_delivery_status_valid",
        ),
    )


def downgrade():
    op.drop_table("payment_reminder_deliveries")
    op.drop_column("user_preferences", "email_reminder_locale")
    op.drop_column("user_preferences", "email_reminders_enabled")
