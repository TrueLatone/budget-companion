"""Start/stop a fresh loopback browser dataset; credentials stay in ignored output."""
import argparse,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID
from tools.quality.performance import ROOT,connection,login,opener,request,start_fixture,stop_fixture,token

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);parser.add_argument('--port',type=int,default=5003);parser.add_argument('--stop',type=Path);a=parser.parse_args()
    if a.stop:
        file=a.stop.resolve();assert file.is_relative_to((ROOT/'instance').resolve())
        ready=json.loads(file.read_text(encoding='utf-8'));url=urlsplit(ready['url'])
        assert url.hostname=='127.0.0.1' and int(url.port) not in {5000,5001,5002}
        status,_,_,_=request(opener(),ready['url']+'/__quality__/stop',b'',{'X-Quality-Token':ready['stop_token']});assert status==200
        print('Stopped the independent disposable quality fixture only.');return
    if not a.output:parser.error('--output or --stop is required')
    out=a.output.resolve();assert out.is_relative_to((ROOT/'instance').resolve());out.mkdir(parents=True,exist_ok=False)
    proc,ready=start_fixture(out,100,1,a.port)
    try:
        fixture=json.loads(Path(ready['fixture']).read_text(encoding='utf-8'));owner=fixture['users'][0];client,_=login(ready['url'],owner)
        status,body,_,_=request(client,ready['url']+'/budget-periods/new?lang=en');assert status==200
        today=datetime.now(timezone(timedelta(hours=7))).date()
        status,_,_,_=request(client,ready['url']+'/budget-periods/new?lang=en',{'month':today.strftime('%Y-%m'),'available_vnd':'7000000','tracking_start_date':today.isoformat(),'tracking_start_day':str(today.day),'csrf_token':token(body)})
        assert status in {302,303},'Synthetic current draft period was not created'
        with connection(fixture['database']) as c:mid=c.execute('SELECT id FROM budget_months WHERE user_id=? AND month_start=?',(owner['owner'].replace('-',''),today.replace(day=1).isoformat())).fetchone()[0]
        ready['draft_month']=str(UUID(mid));file=out/'browser-ready.json';file.write_text(json.dumps(ready,indent=2),encoding='utf-8')
        print(json.dumps({'url':ready['url'],'ready_file':str(file),'data':'Synthetic100-record account and unconfirmed current period; private credentials not printed'},indent=2))
    except BaseException:stop_fixture(proc,ready);raise
if __name__=='__main__':main()
