"""Query-scaling and parity checks for the owned expense read boundary."""
from datetime import date
from uuid import uuid4
import pytest
from sqlalchemy import event
from app.extensions import db
from app.models import ExpenseRecord
from app.modules.expenses import services as svc
from app.modules.expenses.presentation import ExpenseRecordAdapter
from tests.test_expenses import setup,make_budget,schedule,actual,food_task,unexpected

def values(records):
    return [(r.id,r.amount,r.expense_date,r.priority,r.title,r.category_name,
             r.task.schedule_tag if r.task else None) for r in records]

@pytest.mark.parametrize('size',[5,200,1000])
def test_perf01_queries_do_not_grow_per_unexpected_record(app,setup,size):
    with app.app_context():
        first=svc.create_unexpected_record(setup['user'],unexpected(setup))
        row=svc.get_record(setup['user'],first.id).raw_record
        db.session.execute(db.insert(ExpenseRecord),[dict(id=uuid4(),budget_month_id=setup['month'],category_id=row.category_id,amount=i+1,expense_date=date(2026,10,20),record_type='UNEXPECTED',priority='P2',title='Synthetic batch row',idempotency_key=uuid4().hex) for i in range(size-1)])
        db.session.commit();db.session.remove();queries=[]
        def count(*args):queries.append(args[2])
        event.listen(db.engine,'before_cursor_execute',count)
        try:
            records=svc.list_records(setup['user'],date(2026,10,15),date(2026,10,31))
            assert len(records)==size and sum(r.amount for r in records)==123+sum(range(1,size))
            assert all(r.category_name and r.user_id==str(setup['user']) for r in records)
        finally:event.remove(db.engine,'before_cursor_execute',count)
        assert len(queries)<=8,'Proposed engineering regression budget, not an official NFR threshold'

def test_perf01_matches_legacy_values_order_filters_and_does_not_write(app,setup):
    with app.app_context():
        task=food_task(schedule(setup));actual(setup,task.id,'101',expense_date_raw='2026-10-15')
        svc.create_unexpected_record(setup['user'],unexpected(setup))
        def snapshot():return {t.name:list(db.session.execute(db.select(t).order_by(*t.primary_key.columns))) for t in db.metadata.sorted_tables}
        before=snapshot()
        ids=list(db.session.scalars(db.select(ExpenseRecord.id).order_by(ExpenseRecord.expense_date.desc(),ExpenseRecord.id.desc())))
        old=values([ExpenseRecordAdapter(svc._get_record(i,setup['user'])) for i in ids])
        db.session.remove()
        assert values(svc.list_records(setup['user'],date(2026,10,15),date(2026,10,31)))==old
        planned=svc.list_records(setup['user'],date(2026,10,15),date(2026,10,31),schedule_tag='DAILY')
        assert len(planned)==1 and planned[0].amount==101
        assert snapshot()==before

@pytest.mark.parametrize('damage',['foreign_category','foreign_task','cross_month_task','draft_task','bad_task_start','bad_record_date'])
def test_perf01_preserves_legacy_scope_rejections(app,setup,damage):
    with app.app_context():
        owned=food_task(schedule(setup));category=owned.allocation.budget_expense.category_id
        task=owned
        if damage in {'foreign_category','foreign_task'}:
            foreign=make_budget(setup['other']);task=food_task(schedule(foreign))
        elif damage=='cross_month_task':task=food_task(schedule(make_budget(setup['user'],'2026-11')))
        row=ExpenseRecord(budget_month_id=setup['month'],task_id=task.id,category_id=category,amount=19,expense_date=date(2026,10,15),record_type='PLANNED',priority='P1',idempotency_key=uuid4().hex)
        if damage=='foreign_category':row.category_id=task.allocation.budget_expense.category_id;row.task_id=owned.id
        if damage=='draft_task':owned.allocation.plan.status='GENERATED'
        if damage=='bad_task_start':owned.assigned_date=date(2026,10,1)
        if damage=='bad_record_date':row.expense_date=date(2026,11,1)
        db.session.add(row);db.session.commit();rid=row.id
        with pytest.raises((svc.NotFoundError,svc.ExpenseConflict,svc.ValidationError)) as legacy:svc._get_record(rid,setup['user'])
        db.session.remove()
        with pytest.raises(type(legacy.value)):svc.list_records(setup['user'],date(2026,10,1),date(2026,11,30))
