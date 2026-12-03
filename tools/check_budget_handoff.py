from datetime import date
from html.parser import HTMLParser
from uuid import uuid4

from app import create_app
from app.extensions import db
from app.models import AssignedExpenseTask, BudgetMonth, ExpenseRecord, User
from app.modules.budgets import services as budgets


class CheckinForms(HTMLParser):
    def __init__(self):
        super().__init__()
        self.actions = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form' and attrs.get('method', '').lower() == 'post':
            self.actions.add(attrs.get('action'))


app = create_app({
    'TESTING': True,
    'SECRET_KEY': 'local-budget-planning-probe',
    'SQLALCHEMY_DATABASE_URI': 'sqlite://',
    'WTF_CSRF_ENABLED': False,
})
client = app.test_client()
with app.app_context():
    db.create_all()
    user = User(email='budget-probe@example.test', password_hash='test')
    db.session.add(user)
    db.session.flush()
    month = BudgetMonth(user_id=user.id, month_start=date(2026, 10, 1),
                        tracking_start_date=date(2026, 10, 1), available_vnd=7_000_000)
    db.session.add(month)
    db.session.commit()
    owner, period = user.id, month.id
with client.session_transaction() as session:
    session['user_id'] = str(owner)

root = f'/budget/{period}'
setup = {
    'suggestion': ['rent', 'electricity', 'water', 'food'],
    'rent_estimated_amount': '2000000', 'rent_due_day': '5',
    'electricity_estimated_amount': '300000', 'water_estimated_amount': '200000',
    'food_minimum_amount': '1200000', 'expense_name': 'Cinema',
    'priority': 'P2', 'allocation_frequency': 'WEEKLY',
}
assert client.post(root + '/plans/generate', data=setup).status_code == 302
with app.app_context():
    plan_id = next(p.id for p in budgets.list_plans(owner, period) if p.plan_type == 'BALANCED')
before = client.get(root + '/schedule', query_string={'lang': 'en'})
confirmation = client.post(f'{root}/plans/{plan_id}/confirm')
assert confirmation.status_code == 302
with app.app_context():
    task = next(t for t in db.session.scalars(db.select(AssignedExpenseTask))
                if t.assigned_date == date(2026, 10, 1)
                and t.allocation.budget_expense.expense_name == 'Food')
    task_id, original_limit = task.id, task.original_limit
    task.current_limit += 10_000
    current_limit = task.current_limit
    db.session.commit()

paths = [root + '/schedule', '/expenses']
results = {}
for path in paths:
    for locale in ('vi', 'en'):
        body = client.get(path, query_string={
            'view': 'day', 'date': '2026-10-01', 'lang': locale, 'budget_month_id': str(period)
        })
        labels = {name: f'<strong>{name}</strong>' in body.text for name in ('Tiền trọ', 'Rent', 'Cinema')}
        amounts = {n: any(f'<strong>{formatted}' in body.text or f'<span>{formatted}' in body.text
                          for formatted in (f'{n:,}', f'{n:,}'.replace(',', '.')))
                   for n in (original_limit, current_limit)}
        results[(path, locale)] = body
        print(path.replace(str(period), '<month>'), locale, body.status_code, labels, amounts)
for view in ('week', 'month'):
    print('original view', view, client.get(root + '/schedule', query_string={'view': view}).status_code)

action = f'/expenses/tasks/{task_id}/checkin'
forms = CheckinForms()
forms.feed(results[('/expenses', 'en')].text)
data = {'action': 'actual', 'amount': '12785', 'expense_date': '2026-10-01',
        'idempotency_key': 'budget-probe', 'view': 'day', 'date': '2026-10-01'}
assert action in forms.actions
posted = client.post(action, data=data)
replay = client.post(action, data=data)
not_found = client.post(f'/expenses/tasks/{uuid4()}/checkin', data=data)
with app.app_context():
    records = [r.amount for r in db.session.scalars(db.select(ExpenseRecord))]
    task = db.session.get(AssignedExpenseTask, task_id)
    limits = task.original_limit, task.current_limit
print('before-confirm original GET', before.status_code, 'confirm POST', confirmation.status_code)
print('real form check-in POST', posted.status_code, 'replay', replay.status_code,
      'unknown task', not_found.status_code, 'records', records, 'limits', limits)
assert posted.status_code == replay.status_code == 302 and not_found.status_code == 404
assert records == [12785] and limits == (original_limit, current_limit)
