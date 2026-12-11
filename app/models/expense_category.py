import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.functions import FunctionElement

from app.extensions import db


class _LowerTrimmedName(FunctionElement):
    """``lower(trim(category_name))`` in each dialect's canonical spelling.

    PostgreSQL normalizes ``trim(x)`` to ``TRIM(BOTH FROM x)`` in the stored
    index expression, while SQLite rejects the ``BOTH FROM`` syntax. Compiling
    per dialect keeps ``alembic check`` in parity on both engines.
    """

    type = String()
    inherit_cache = True


def _column_argument(element):
    return list(element.clauses)[0]


@compiles(_LowerTrimmedName, "postgresql")
def _compile_lower_trimmed_name_postgresql(element, compiler, **kw):
    return "lower(TRIM(BOTH FROM %s))" % compiler.process(_column_argument(element), **kw)


@compiles(_LowerTrimmedName)
def _compile_lower_trimmed_name_default(element, compiler, **kw):
    return "lower(trim(%s))" % compiler.process(_column_argument(element), **kw)


class ExpenseCategory(db.Model):
    """A user-owned category, or a built-in category when user_id is NULL."""

    __tablename__ = "expense_categories"

    id = db.Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(
        Uuid(as_uuid=True), db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True, index=True,
    )
    category_name = db.Column(db.String(100), nullable=False)

    user = db.relationship("User", back_populates="expense_categories")
    budget_expenses = db.relationship(
        "BudgetExpense", back_populates="category", passive_deletes="all",
    )
    expense_records = db.relationship(
        "ExpenseRecord", back_populates="category", passive_deletes="all",
    )

    __table_args__ = (
        db.CheckConstraint(
            "length(trim(category_name)) > 0", name="category_name_nonempty",
        ),
        db.Index(
            "uq_expense_categories_owned_name", user_id,
            _LowerTrimmedName(category_name), unique=True,
            postgresql_where=user_id.is_not(None),
            sqlite_where=user_id.is_not(None),
        ),
        db.Index(
            "uq_expense_categories_builtin_name",
            _LowerTrimmedName(category_name), unique=True,
            postgresql_where=user_id.is_(None),
            sqlite_where=user_id.is_(None),
        ),
    )
