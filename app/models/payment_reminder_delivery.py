from sqlalchemy import Uuid

from app.extensions import db


class PaymentReminderDelivery(db.Model):
    """Durable per-bill claim for a Vietnam reminder day."""

    __tablename__ = "payment_reminder_deliveries"

    task_id = db.Column(
        Uuid(as_uuid=True), db.ForeignKey("assigned_expense_tasks.id", ondelete="CASCADE"),
        primary_key=True,
    )
    reminder_date = db.Column(db.Date, primary_key=True)
    status = db.Column(db.String(10), nullable=False)
    claimed_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('CLAIMED', 'SENT', 'REJECTED', 'UNCERTAIN')", name="payment_reminder_delivery_status_valid",
        ),
    )
