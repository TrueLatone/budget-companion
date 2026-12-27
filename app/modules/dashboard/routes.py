from datetime import date

from flask import Blueprint, g, render_template, request, url_for

from app.i18n import get_ui_language, translate

from app.modules.accounts.auth import login_required
from app.modules.budget_periods.services import list_budget_months
from app.modules.budgets import services as budgets
from app.modules.expenses import services as expenses
from app.modules.recommendations.services import RecommendationServiceError
from app.modules.dashboard import services
from app.workspace import select_month

bp = Blueprint("dashboard", __name__)


def _compact_money(amount):
    for unit, key in (
        (10**18, "quintillion"), (10**15, "quadrillion"), (10**12, "trillion"),
        (10**9, "billion"), (10**6, "million"), (10**3, "thousand"),
    ):
        if amount >= unit:
            whole, decimal = divmod((amount * 10 + unit // 2) // unit, 10)
            separator = "," if get_ui_language() == "vi" else "."
            number = f"{whole}{separator}{decimal}" if decimal else str(whole)
            return f"{number}{translate('dash_unit_' + key)}"
    return str(amount)


@bp.get("/dashboard")
@login_required
def index():
    user_id = g.current_user.id
    month = select_month(user_id)
    months = list_budget_months(user_id)
    progress_day = request.args.get("date", type=date.fromisoformat)
    history_offset = request.args.get("history_offset", type=int)
    if history_offset is None:
        history_offset = request.args.get("history_page", 0, type=int) * services.BALANCE_MONTHS
    trend_offset = request.args.get("trend_offset", 0, type=int)
    chart_tab = "breakdown" if request.args.get("chart") == "breakdown" else "trend"
    progress_tab = "day" if request.args.get("progress") == "day" else "month"
    view = services.build_dashboard(
        user_id, month.id, months=months, history_offset=history_offset, trend_offset=trend_offset,
        progress_day=progress_day,
    ) if month else None
    preference = g.current_user.preference if month else None
    payment_reminders = (
        services.list_payment_reminders(user_id, month, view["today"])
        if month and (preference is None or preference.payment_reminders_enabled)
        else None
    )

    def dashboard_url(anchor, **changes):
        parameters = {
            "budget_month_id": month.id,
            "chart": chart_tab,
            "progress": progress_tab,
            "date": view["progress_day"] if progress_tab == "day" else None,
            "history_offset": view["spending"]["history_offset"] or None,
            "trend_offset": view["spending"]["trend_offset"] or None,
            "lang": request.args.get("lang"),
        }
        return url_for("dashboard.index", _anchor=anchor, **(parameters | changes))

    return render_template(
        "pages/dashboard.html", month=month, months=months, view=view,
        chart_tab=chart_tab, progress_tab=progress_tab,
        dashboard_url=dashboard_url, compact_money=_compact_money,
        payment_reminders=payment_reminders,
        budget_alert=services.budget_alert(view, preference),
    )


@bp.get("/dashboard/trend")
@login_required
def trend():
    user_id = g.current_user.id
    month = select_month(user_id)
    if not month:
        raise budgets.BudgetNotFound("Budget month not found.")
    offset = request.args.get("offset", 0, type=int)
    return render_template(
        "dashboard/_monthly_chart.html", chart=services.build_trend_window(user_id, month, offset),
        kind="trend", compact_money=_compact_money,
    )


@bp.get("/dashboard/balance-window")
@login_required
def balance_window():
    user_id = g.current_user.id
    month = select_month(user_id)
    if not month:
        raise budgets.BudgetNotFound("Budget month not found.")
    offset = request.args.get("offset", 0, type=int)
    return render_template(
        "dashboard/_monthly_chart.html", chart=services.build_balance_window(user_id, month, offset),
        kind="same", compact_money=_compact_money,
    )


@bp.errorhandler(budgets.BudgetNotFound)
def not_found(error):
    return render_template("dashboard/error.html", message="live_month_not_found"), 404


@bp.errorhandler(budgets.BudgetError)
@bp.errorhandler(expenses.ValidationError)
@bp.errorhandler(expenses.NotFoundError)
@bp.errorhandler(RecommendationServiceError)
def invalid_data(error):
    return render_template("dashboard/error.html", message="live_data_error"), 409
