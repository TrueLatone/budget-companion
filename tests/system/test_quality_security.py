"""Focused representative security cases, confined to disposable local fixtures."""
from datetime import timedelta
import re
from urllib.parse import urlsplit
from uuid import uuid4
import pytest
from werkzeug.security import check_password_hash
from app.extensions import db
from app.models import ExpenseRecord,User
from app.modules.accounts.services import register_user
from app.modules.budget_periods.services import create_budget_month

def csrf(client,path='/account?lang=en'):
    response=client.get(path);assert response.status_code==200
    match=re.search(rb'name="csrf_token"[^>]*value="([^"]+)"',response.data);assert match
    return match.group(1).decode()

@pytest.fixture
def quality_account(app,client):
    app.config['WTF_CSRF_ENABLED']=True
    password='synthetic-quality-case-only'
    with app.app_context():
        user=register_user('quality-security@example.com',password)
        month=create_budget_month(user.id,'2026-11',7_000_000)
        assert check_password_hash(user.password_hash,password) and user.password_hash!=password
        data={'user':user.id,'month':month.id,'password':password}
    response=client.post('/login?lang=en',data={'email':'quality-security@example.com','password':password,'csrf_token':csrf(client,'/login?lang=en'),'remember':'y'})
    assert response.status_code==302
    assert 'HttpOnly' in response.headers.get('Set-Cookie','') and 'SameSite=Lax' in response.headers.get('Set-Cookie','')
    return data

def payload(account,**values):
    return {'budget_month_id':str(account['month']),'title':'Synthetic security case','category':'Synthetic security case','priority':'P2','amount':'17','expense_date':'2026-11-15','idempotency_key':uuid4().hex,**values}

def test_quality_sql_strings_remain_data_and_do_not_change_schema(app,client,quality_account):
    literal="Synthetic '); DROP TABLE users; --"
    response=client.post('/expenses/records',data=payload(quality_account,title=literal,csrf_token=csrf(client)))
    assert response.status_code==302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(User.id)))==1
        records=list(db.session.scalars(db.select(ExpenseRecord)))
        assert len(records)==1 and records[0].title==literal and records[0].amount==17
    response=client.get('/expenses/history?search='+"%27%20OR%201%3D1%20--"+'&lang=en')
    assert response.status_code==200
    with app.app_context():assert db.session.scalar(db.select(db.func.count(ExpenseRecord.id)))==1

@pytest.mark.parametrize('value',['1; DROP TABLE users;--','17.5','-1','9223372036854775808'])
def test_quality_invalid_numeric_payload_is_atomic(app,client,quality_account,value):
    response=client.post('/expenses/records',data=payload(quality_account,amount=value,csrf_token=csrf(client)))
    assert response.status_code==400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(ExpenseRecord.id)))==0
        assert db.session.scalar(db.select(db.func.count(User.id)))==1

def test_quality_stored_html_is_escaped_in_history_and_dashboard(app,client,quality_account):
    script='<script>window.__quality_xss=1</script>'
    response=client.post('/expenses/records',data=payload(quality_account,title=script,note=script,csrf_token=csrf(client)))
    assert response.status_code==302
    for path in ['/expenses/history?start=2026-11-01&end=2026-11-30&lang=en',f"/dashboard?budget_month_id={quality_account['month']}&lang=en"]:
        response=client.get(path);assert response.status_code==200
        assert script.encode() not in response.data
        assert b'&lt;script&gt;' in response.data or b'\\u003cscript\\u003e' in response.data
    with app.app_context():assert db.session.scalar(db.select(ExpenseRecord.title))==script

def test_quality_tampered_cookie_cannot_access_private_data(app,client,quality_account):
    cookie=client.get_cookie(app.config['SESSION_COOKIE_NAME']);assert cookie
    client.set_cookie(app.config['SESSION_COOKIE_NAME'],cookie.value+'tampered')
    response=client.get('/account?lang=en')
    assert response.status_code==302 and urlsplit(response.location).path=='/login'
    response=client.get('/recommendations/analysis?month=2026-11')
    assert response.status_code==401

def test_quality_expired_session_logout_rechecks_historical_navigation_defect(app,client,quality_account):
    stale=csrf(client)
    app.config['PERMANENT_SESSION_LIFETIME']=timedelta(seconds=-1)
    response=client.post('/logout?lang=en&next=https://example.com',data={'csrf_token':stale})
    assert response.status_code==302 and response.location=='/login?lang=en'
    assert response.headers.get('Set-Cookie') is None
    assert urlsplit(client.get('/dashboard').location).path=='/login'
