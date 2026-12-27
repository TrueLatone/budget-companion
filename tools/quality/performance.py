"""Bounded real-HTTP measurements against guarded loopback SQLite only."""
import argparse,csv,hashlib,http.cookiejar,json,math,os,platform,re,secrets,sqlite3,statistics,subprocess,sys,time,urllib.error,urllib.parse,urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[2]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def opener():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),NoRedirect())
def request(client,url,data=None,headers=None):
    raw=urllib.parse.urlencode(data).encode() if isinstance(data,dict) else data
    start=time.perf_counter()
    try:response=client.open(urllib.request.Request(url,data=raw,headers=headers or {}),timeout=30)
    except urllib.error.HTTPError as error:response=error
    with response:body=response.read();status=response.status;head=dict(response.headers)
    return status,body,head,1000*(time.perf_counter()-start)
def token(body):
    m=re.search(rb'name="csrf_token"[^>]*value="([^"]+)"',body);assert m,'Missing actual CSRF token';return m.group(1).decode()
def login(base,user):
    client=opener();status,body,_,_=request(client,base+'/login?lang=en');assert status==200
    csrf=token(body);status,_,_,_=request(client,base+'/login?lang=en',{'email':user['email'],'password':user['password'],'csrf_token':csrf});assert status in {302,303}
    status,body,_,_=request(client,base+'/account?lang=en');assert status==200 and user['email'].encode() in body
    return client,token(body)
def connection(database):
    c=sqlite3.connect(database,timeout=5);c.execute('PRAGMA query_only=ON');return c
def finances(database):
    with connection(database) as c:
        tables=['budget_months','budget_expenses','budget_plans','budget_allocations','assigned_expense_tasks','expense_records']
        return {name:hashlib.sha256(json.dumps(c.execute(f'SELECT * FROM {name} ORDER BY id').fetchall(),default=str).encode()).hexdigest() for name in tables}
def stats(values):
    values=sorted(values);return {'minimum':min(values),'mean':statistics.mean(values),'p50':statistics.median(values),'p95':values[math.ceil(.95*len(values))-1],'maximum':max(values)}
def start_fixture(out,size,users,port,reuse=False):
    ready=out/('ready-restart.json' if reuse else 'ready.json');assert not ready.exists()
    log=(out/('restart.log' if reuse else 'server.log')).open('w',encoding='utf-8')
    args=[sys.executable,'-m','tools.quality.fixture','--output',str(out),'--records',str(size),'--users',str(users),'--port',str(port)]
    if reuse:args+=['--reuse','--ready-name',ready.name]
    env=os.environ.copy();env.update(PYTHON_DOTENV_DISABLED='1',FLASK_SKIP_DOTENV='1',DATABASE_URL='sqlite://',PYTHONDONTWRITEBYTECODE='1');env.pop('PYTHONPATH',None)
    proc=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));log.close()
    deadline=time.monotonic()+180
    while time.monotonic()<deadline and not ready.exists() and proc.poll() is None:time.sleep(.2)
    if not ready.exists():
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
        raise RuntimeError('Fixture did not become ready; inspect its private server log')
    return proc,json.loads(ready.read_text())
def stop_fixture(proc,ready):
    try:request(opener(),ready['url']+'/__quality__/stop',b'',{'X-Quality-Token':ready['stop_token']});proc.wait(timeout=15)
    finally:
        if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--records',type=int,nargs='+',default=[100,1000]);p.add_argument('--port',type=int,default=5003);a=p.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'instance').resolve());out.mkdir(parents=True,exist_ok=False)
    rows=[];raw=[];restarts=[];started=datetime.now(timezone.utc).isoformat()
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    for size in a.records:
        work=out/f'records-{size}';work.mkdir();proc,ready=start_fixture(work,size,10,a.port)
        assert urllib.parse.urlsplit(ready['url']).hostname=='127.0.0.1' and ready['source_sha']==revision
        fixture=json.loads(Path(ready['fixture']).read_text());database=fixture['database'];base=ready['url'];sequence=0
        try:
            for concurrency in [1,5,10]:
                accounts=fixture['users'][:concurrency]
                for endpoint,phase,count in [('dashboard','read',2),('budget_planning','read',2),('history_filter','read',2),('login','authentication',1),('expense_creation','write',1),('smart_checkin','write',1),('recommendation_generation','metadata_write',1)]:
                    def run(user,warmup=False):
                        client,csrf=login(base,user);samples=[]
                        for sample in range(1 if warmup else count):
                            nonce=uuid4().hex;url=base;data=None;headers={};expected_key=None;financial_before=None
                            if endpoint=='dashboard':url+='/dashboard?budget_month_id='+user['month']+'&lang=en'
                            elif endpoint=='budget_planning':url+='/budget/'+user['month']+'?lang=en'
                            elif endpoint=='history_filter':url+='/expenses/history?start=2026-11-01&end=2026-11-30&lang=en'
                            elif endpoint=='login':
                                client=opener();status,body,_,_=request(client,base+'/login?lang=en');assert status==200;csrf=token(body);url+='/login?lang=en';data={'email':user['email'],'password':user['password'],'csrf_token':csrf}
                            elif endpoint=='expense_creation':
                                expected_key=nonce;url+='/expenses/records';data={'budget_month_id':user['month'],'title':'Synthetic measured '+nonce,'category':'Synthetic quality seed','priority':'P2','amount':'17','expense_date':'2026-11-30','idempotency_key':nonce,'csrf_token':csrf}
                            elif endpoint=='smart_checkin':
                                expected_key=nonce;url+='/expenses/tasks/'+user['task']+'/checkin';data={'action':'actual','amount':'13','title':'Synthetic measured '+nonce,'expense_date':'2026-11-30','idempotency_key':nonce,'csrf_token':csrf}
                            else:
                                url+='/recommendations/generate';data=json.dumps({'month':'2026-11'}).encode();headers={'Content-Type':'application/json','X-CSRFToken':csrf}
                                with connection(database) as c:financial_before=c.execute('SELECT COUNT(*),SUM(amount) FROM expense_records WHERE budget_month_id=?',(user['month'].replace('-',''),)).fetchone()
                            attempt_start=time.perf_counter()
                            try:
                                status,body,head,elapsed=request(client,url,data,headers);semantic=False
                                if endpoint=='login':
                                    code,view,_,_=request(client,base+'/account?lang=en');semantic=status in {302,303} and code==200 and user['email'].encode() in view
                                elif expected_key:
                                    with connection(database) as c:record=c.execute('SELECT COUNT(*) FROM expense_records WHERE budget_month_id=? AND idempotency_key=?',(user['month'].replace('-',''),expected_key)).fetchone()[0]
                                    semantic=status in {302,303} and record==1
                                elif endpoint=='recommendation_generation':
                                    result=json.loads(body);semantic=status in {200,201} and result.get('status') in {'GENERATED','SKIPPED_INSUFFICIENT_DATA'} and result.get('budget_month_id',user['month'])==user['month']
                                    with connection(database) as c:after=c.execute('SELECT COUNT(*),SUM(amount) FROM expense_records WHERE budget_month_id=?',(user['month'].replace('-',''),)).fetchone()
                                    semantic=semantic and after==financial_before
                                elif endpoint=='dashboard':semantic=status==200 and user['month'].encode() in body and b'dashboard' in body and b'Synthetic quality seed' in body
                                elif endpoint=='budget_planning':semantic=status==200 and user['month'].encode() in body and b'bp-confirmed' in body
                                else:semantic=status==200 and b'Synthetic quality seed' in body and b'2026-11' in body
                                entry={'dataset_initial_records_per_account':size,'concurrency':concurrency,'endpoint':endpoint,'phase':phase,'warmup':warmup,'status':status,'semantic_success':semantic,'http_ms':elapsed,'server_ms':float(head['X-Quality-Server-Ms']) if 'X-Quality-Server-Ms' in head else None,'query_count':int(head['X-Quality-Queries']) if 'X-Quality-Queries' in head else None,'captured_at_utc':datetime.now(timezone.utc).isoformat()}
                            except Exception as error:entry={'dataset_initial_records_per_account':size,'concurrency':concurrency,'endpoint':endpoint,'phase':phase,'warmup':warmup,'status':0,'semantic_success':False,'http_ms':1000*(time.perf_counter()-attempt_start),'server_ms':None,'query_count':None,'exception_type':type(error).__name__,'captured_at_utc':datetime.now(timezone.utc).isoformat()}
                            samples.append(entry)
                        return samples
                    with ThreadPoolExecutor(max_workers=concurrency) as pool:
                        warm=[sample for group in pool.map(lambda user:run(user,True),accounts) for sample in group]
                    t=time.perf_counter()
                    with ThreadPoolExecutor(max_workers=concurrency) as pool:samples=[sample for group in pool.map(run,accounts) for sample in group]
                    wall=time.perf_counter()-t;raw+=warm+samples
                    elapsed=[s['http_ms'] for s in samples]
                    summary={'dataset_initial_records_per_account':size,'concurrency':concurrency,'endpoint':endpoint,'phase':phase,'samples':len(samples),'successful':sum(s['semantic_success'] for s in samples),'failed':sum(not s['semantic_success'] for s in samples),'unexpected_http_errors':sum(s['status']>=400 for s in samples),'transport_errors':sum(s['status']==0 for s in samples),'wall_seconds':wall,'operation_throughput_per_second':len(samples)/wall,'warmup_samples':len(warm),'warmup_failures':sum(not s['semantic_success'] for s in warm),'database':'SQLite','source_sha':revision}
                    summary.update({'http_'+k+'_ms':v for k,v in stats(elapsed).items()} if elapsed else {})
                    summary['unexpected_http_error_rate']=summary['unexpected_http_errors']/len(samples)
                    summary['transport_error_rate']=summary['transport_errors']/len(samples)
                    for key in ['server_ms','query_count']:
                        vals=[s[key] for s in samples if s.get(key) is not None]
                        if vals:summary[key+'_mean']=statistics.mean(vals);summary[key+'_maximum']=max(vals)
                    rows.append(summary)
                    (out/'partial-results.json').write_text(json.dumps({'summary':rows,'samples':raw},indent=2),encoding='utf-8')
                    print(json.dumps({k:summary[k] for k in ['dataset_initial_records_per_account','concurrency','endpoint','samples','successful','failed']}),flush=True)
        finally:stop_fixture(proc,ready)
        before=finances(database);proc,reopened=start_fixture(work,size,10,a.port,reuse=True)
        try:
            client,_=login(reopened['url'],fixture['users'][0]);status,body,_,_=request(client,reopened['url']+'/dashboard?budget_month_id='+fixture['users'][0]['month']);assert status==200
            assert finances(database)==before;restarts.append({'records':size,'status':'PASS','financial_table_snapshots_unchanged':True,'authenticated_HTTP_after_process_restart':True})
        finally:stop_fixture(proc,reopened)
    record={'started_at_utc':started,'finished_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha':revision,'executor':'Codex automated local HTTP execution','environment':{'python':platform.python_version(),'os':platform.platform(),'architecture':platform.machine(),'logical_CPUs':os.cpu_count(),'SQLite':sqlite3.sqlite_version,'server':'Werkzeug threaded development WSGI; not production Gunicorn','other_local_runtime_servers':'5001 and5002 remain running; background workloads can affect timings'},'method':{'p95':'Nearest rank ceil(0.95*n); small samples are descriptive only','server_ms':'Flask before_request to after_request, excludes WSGI transfer/client parsing; approximate app timing','http_ms':'urllib open+full body read, redirects disabled; includes loopback transfer; excludes semantic validation','operation_throughput':'Batch wall time includes authentication setup and database/HTTP semantic validation, not pure HTTP saturation capacity','warmup':'One excluded warmup operation per active account, endpoint and concurrency; reads2 measured/user, other operations1 measured/user','query_count':'SQLAlchemy before_cursor_execute events for each HTTP request, not inferred query counts','dataset':'Initial records per account,10 accounts. Writes add real synthetic transactions during subsequent groups. No production capacity inference.'},'summary':rows,'samples':raw,'restart_checks':restarts,'no_production_requests':True}
    (out/'PERFORMANCE-RESULTS.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with (out/'PERFORMANCE-RESULTS.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    print(json.dumps({'output':str(out),'measured':sum(r['samples'] for r in rows),'failures':sum(r['failed'] for r in rows),'restarts':restarts},indent=2))
if __name__=='__main__':main()
