"""Supplement actual sufficient-data materialization, separately from guard responses."""
import argparse,csv,hashlib,json,subprocess,time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from uuid import uuid4
from tools.quality.performance import ROOT,connection,login,request,start_fixture,stats,stop_fixture

def financial_snapshot(database,month):
    month=month.replace('-','')
    queries={
      'month':'SELECT * FROM budget_months WHERE id=? ORDER BY id',
      'expenses':'SELECT * FROM budget_expenses WHERE budget_month_id=? ORDER BY id',
      'plans':'SELECT * FROM budget_plans WHERE budget_month_id=? ORDER BY id',
      'allocations':'SELECT a.* FROM budget_allocations a JOIN budget_plans p ON p.id=a.plan_id WHERE p.budget_month_id=? ORDER BY a.id',
      'tasks':'SELECT t.* FROM assigned_expense_tasks t JOIN budget_allocations a ON a.id=t.allocation_id JOIN budget_plans p ON p.id=a.plan_id WHERE p.budget_month_id=? ORDER BY t.id',
      'records':'SELECT * FROM expense_records WHERE budget_month_id=? ORDER BY id',
    }
    with connection(database) as c:return {k:hashlib.sha256(json.dumps(c.execute(sql,(month,)).fetchall(),default=str).encode()).hexdigest() for k,sql in queries.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--port',type=int,default=5003);a=p.parse_args()
    out=a.output.resolve();assert out.is_relative_to((ROOT/'instance').resolve());out.mkdir(parents=True,exist_ok=False)
    source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip();started=datetime.now(timezone.utc).isoformat();rows=[];samples=[];preconditions=[]
    for size in [100,1000]:
        folder=out/f'records-{size}';folder.mkdir();proc,ready=start_fixture(folder,size,10,a.port)
        try:
            fixture=json.loads(Path(ready['fixture']).read_text());database=fixture['database'];base=ready['url']
            for user in fixture['users']:
                client,csrf=login(base,user)
                for category in ['Synthetic category B','Synthetic category C']:
                    status,_,_,_=request(client,base+'/expenses/records',{'budget_month_id':user['month'],'title':category,'category':category,'priority':'P2','amount':'19','expense_date':'2026-11-30','idempotency_key':uuid4().hex,'csrf_token':csrf});assert status in {302,303}
                with connection(database) as c:task=c.execute("SELECT t.id FROM assigned_expense_tasks t JOIN budget_allocations a ON a.id=t.allocation_id JOIN budget_plans p ON p.id=a.plan_id JOIN budget_expenses e ON e.id=a.budget_expense_id WHERE p.budget_month_id=? AND e.expense_name='Food' AND t.assigned_date='2026-11-01'",(user['month'].replace('-',''),)).fetchone()[0]
                status,_,_,_=request(client,base+'/expenses/tasks/'+str(__import__('uuid').UUID(task))+'/checkin',{'action':'actual','amount':'100000','title':'Synthetic sufficient-data signal','expense_date':'2026-11-01','idempotency_key':uuid4().hex,'csrf_token':csrf});assert status in {302,303}
                status,body,_,_=request(client,base+'/recommendations/completeness?month=2026-11');checks=json.loads(body);assert status==200 and checks['status']=='SUFFICIENT',checks
                preconditions.append({'initial_history':size,'records_after_qualified_seed':size+3,'complete_transactions':checks['complete_transaction_count'],'categories':checks['category_count'],'coverage_days':checks['coverage_days'],'completeness_rate':checks['completeness_rate'],'status':checks['status']})
            for concurrency in [1,5,10]:
                users=fixture['users'][:concurrency]
                def worker(user,warmup):
                    client,csrf=login(base,user);nonce=uuid4().hex
                    # Change source evidence before timing, so each POST materializes fresh guidance.
                    status,_,_,_=request(client,base+'/expenses/records',{'budget_month_id':user['month'],'title':'Synthetic generation revision '+nonce,'category':'Synthetic category B','priority':'P2','amount':'23','expense_date':'2026-11-30','idempotency_key':nonce,'csrf_token':csrf});assert status in {302,303}
                    before=financial_snapshot(database,user['month'])
                    status,body,headers,elapsed=request(client,base+'/recommendations/generate',json.dumps({'month':'2026-11'}).encode(),{'Content-Type':'application/json','X-CSRFToken':csrf})
                    result=json.loads(body);unchanged=financial_snapshot(database,user['month'])==before
                    actual=result.get('status')=='GENERATED' and result.get('created_count',0)>0 and bool(result.get('recommendations'))
                    read_only=all(r['proposed_changes'].get('mode')=='READ_ONLY' and r['proposed_changes'].get('changes')==[] for r in result.get('recommendations',[]))
                    return {'dataset_initial_records_per_account':size,'qualified_seed_records_per_account':size+3,'concurrency':concurrency,'warmup':warmup,'status':status,'business_status':result.get('status'),'created_count':result.get('created_count'),'completeness':result.get('completeness',{}).get('status'),'semantic_success':status==201 and actual and unchanged and read_only,'financial_snapshot_unchanged':unchanged,'http_ms':elapsed,'server_ms':float(headers['X-Quality-Server-Ms']),'query_count':int(headers['X-Quality-Queries']),'timestamp_utc':datetime.now(timezone.utc).isoformat()}
                with ThreadPoolExecutor(max_workers=concurrency) as pool:warm=list(pool.map(lambda u:worker(u,True),users))
                t=time.perf_counter()
                with ThreadPoolExecutor(max_workers=concurrency) as pool:measured=list(pool.map(lambda u:worker(u,False),users))
                wall=time.perf_counter()-t;samples+=warm+measured
                row={'dataset_initial_records_per_account':size,'qualified_seed_records_per_account':size+3,'concurrency':concurrency,'endpoint':'recommendation_materialization','phase':'metadata_write_sufficient','samples':len(measured),'successful':sum(x['semantic_success'] for x in measured),'failed':sum(not x['semantic_success'] for x in measured),'warmup_samples':len(warm),'warmup_failures':sum(not x['semantic_success'] for x in warm),'wall_seconds':wall,'operation_throughput_per_second':len(measured)/wall,'database':'SQLite','source_sha':source}
                row.update({'http_'+k+'_ms':v for k,v in stats([x['http_ms'] for x in measured]).items()});row['query_count_mean']=sum(x['query_count'] for x in measured)/len(measured);rows.append(row)
                (out/'partial.json').write_text(json.dumps({'summary':rows,'samples':samples,'preconditions':preconditions},indent=2),encoding='utf-8');print(json.dumps(row),flush=True)
        finally:stop_fixture(proc,ready)
    result={'source_sha':source,'started_at_utc':started,'finished_at_utc':datetime.now(timezone.utc).isoformat(),'executor':'Codex automated local HTTP execution','summary':rows,'samples':samples,'preconditions':preconditions,'method':'Main benchmark uses one-category insufficient-data guard. This separate run adds three real canonical purchases (two new categories and one planned overspend), then requires actual201 GENERATED/created rows under unchanged F18 gates. Each warmup/measured materialization has a new source purchase before its timer. Financial snapshots before/after generation must match; only Recommendation metadata may change. Approximate100/1000 records are103/1003 after qualifying seed and grow slightly with source revisions. Throughput includes authentication/source preparation/snapshot overhead. No production requests.'}
    (out/'RECOMMENDATION-GENERATION-PERFORMANCE.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    with (out/'RECOMMENDATION-GENERATION-PERFORMANCE.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps({'measured':sum(r['samples'] for r in rows),'failed':sum(r['failed'] for r in rows)},indent=2))
if __name__=='__main__':main()
