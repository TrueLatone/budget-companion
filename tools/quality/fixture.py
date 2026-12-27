"""Instrument an unchanged app on loopback with a new disposable SQLite dataset."""
import argparse,json,os,secrets,subprocess,threading,time
from datetime import date
from pathlib import Path
from uuid import uuid4

os.environ.update(DATABASE_URL='sqlite://',PYTHON_DOTENV_DISABLED='1',FLASK_SKIP_DOTENV='1')
from flask import g,request
from flask_migrate import upgrade
from sqlalchemy import event
from werkzeug.serving import make_server
from app import create_app
from app.extensions import csrf,db
from app.models import ExpenseRecord
from app.modules.accounts.services import register_user
from app.modules.expenses import services as expenses
from tests.test_expenses import make_budget,schedule
from tools.database_safety import guard_sqlite_test_engine

ROOT=Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--records',type=int,default=100);p.add_argument('--users',type=int,default=10);p.add_argument('--port',type=int,default=5003);p.add_argument('--reuse',action='store_true');p.add_argument('--ready-name',default='ready.json');a=p.parse_args()
    assert 1<=a.records<=5000 and 1<=a.users<=10 and a.port not in {5000,5001,5002}
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);database=out/'quality.sqlite'
    assert out.is_relative_to((ROOT/'instance').resolve()),'Use ignored local instance output'
    if not a.reuse:assert not database.exists(),'Never overwrite an existing database'
    else:assert database.is_file() and (out/'private-fixture.json').is_file()
    app=create_app({'TESTING':False,'SECRET_KEY':secrets.token_hex(32),'SQLALCHEMY_DATABASE_URI':'sqlite:///'+database.as_posix(),'SQLALCHEMY_ENGINE_OPTIONS':{'pool_pre_ping':True},'WTF_CSRF_ENABLED':True,'SESSION_COOKIE_SECURE':False})
    with app.app_context():
        guard_sqlite_test_engine(db.engine,database)
        if not a.reuse:
            upgrade(directory=str(ROOT/'migrations'))
            users=[]
            for index in range(a.users):
                password=secrets.token_urlsafe(24);owner=register_user(f'quality-{index}@example.com',password)
                data=make_budget(owner.id,'2026-11');tasks=schedule(data)
                for task in tasks:expenses.checkin_task(owner.id,task.id,action='no_expense')
                initial=expenses.create_unexpected_record(owner.id,{'budget_month_id':str(data['month']),'title':f'Synthetic quality seed {index}','category':'Synthetic quality seed','priority':'P2','amount':'11','expense_date':'2026-11-01','idempotency_key':uuid4().hex})
                record=expenses.get_record(owner.id,initial.id)
                rows=[{'id':uuid4(),'budget_month_id':data['month'],'category_id':record.category_id,'amount':11+j%7,'expense_date':date(2026,11,1+j%30),'record_type':'UNEXPECTED','priority':'P2','title':f'Synthetic quality seed {index}','idempotency_key':uuid4().hex} for j in range(a.records-1)]
                if rows:db.session.execute(db.insert(ExpenseRecord),rows);db.session.commit()
                monthly=next(t for t in tasks if t.allocation.budget_expense.expense_name=='Rent')
                users.append({'email':owner.email,'password':password,'owner':str(owner.id),'month':str(data['month']),'task':str(monthly.id),'initial_records':a.records})
            fixture={'users':users,'records_per_account':a.records,'database':str(database),'seed_note':'Canonical registration/period/plans/confirmation/schedule/NO_EXPENSE and first unexpected purchase. Remaining history rows are bulk synthetic schema-valid records, not claimed workflow executions.'}
            (out/'private-fixture.json').write_text(json.dumps(fixture,indent=2),encoding='utf-8')
        else:fixture=json.loads((out/'private-fixture.json').read_text())
        local=threading.local()
        def query_count(*_):local.queries=getattr(local,'queries',0)+1
        event.listen(db.engine,'before_cursor_execute',query_count)
    @app.before_request
    def begin():g.quality_start=time.perf_counter();local.queries=0
    # Include existing authentication/CSRF before-request hooks in the timing.
    app.before_request_funcs[None].remove(begin)
    app.before_request_funcs[None].insert(0,begin)
    @app.after_request
    def measured(response):
        if hasattr(g,'quality_start'):response.headers['X-Quality-Server-Ms']=f'{1000*(time.perf_counter()-g.quality_start):.3f}';response.headers['X-Quality-Queries']=str(getattr(local,'queries',0))
        return response
    stop_token=secrets.token_urlsafe(32)
    server=make_server('127.0.0.1',a.port,app,threaded=True)
    @app.post('/__quality__/stop')
    @csrf.exempt
    def stop():
        if request.headers.get('X-Quality-Token')!=stop_token:return {'error':'not allowed'},403
        threading.Thread(target=server.shutdown,daemon=True).start();return {'stopping':True}
    ready={'url':f'http://127.0.0.1:{server.server_port}','pid':os.getpid(),'stop_token':stop_token,'fixture':str(out/'private-fixture.json'),'source_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip(),'restart':a.reuse}
    (out/a.ready_name).write_text(json.dumps(ready,indent=2),encoding='utf-8')
    try:server.serve_forever()
    finally:
        server.server_close()
        with app.app_context():db.session.remove();db.engine.dispose()
if __name__=='__main__':main()
