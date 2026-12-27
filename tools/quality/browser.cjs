// Genuine Chrome/Edge observations via existing Node WebSocket/CDP; no dependency install.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {spawn,execFileSync}=require('node:child_process');
const options={};for(let i=2;i<process.argv.length;i+=2)options[process.argv[i].replace(/^--/,'')]=process.argv[i+1];
for(const key of ['ready','output','browser'])if(!options[key])throw Error('Required --'+key);
const root=path.resolve(__dirname,'../..'),out=path.resolve(options.output);fs.mkdirSync(out,{recursive:true});
if(!out.startsWith(path.join(root,'instance')+path.sep))throw Error('Use private instance output');
const ready=JSON.parse(fs.readFileSync(options.ready,'utf8')),fixture=JSON.parse(fs.readFileSync(ready.fixture,'utf8')),user=fixture.users[0];
if(new URL(ready.url).hostname!=='127.0.0.1'||['5000','5001','5002'].includes(new URL(ready.url).port))throw Error('Only independent disposable loopback fixture allowed');
const wait=ms=>new Promise(r=>setTimeout(r,ms));
class CDP{
 constructor(url){this.ws=new WebSocket(url);this.id=0;this.pending=new Map();this.open=new Promise((r,j)=>{this.ws.onopen=r;this.ws.onerror=j;});this.ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){const p=this.pending.get(m.id);if(p){clearTimeout(p.timer);this.pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result);}}else this.onEvent?.(m);};}
 async send(method,params={}){await this.open;const id=++this.id;return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{this.pending.delete(id);reject(Error('CDP timeout: '+method));},20000);this.pending.set(id,{resolve,reject,timer});this.ws.send(JSON.stringify({id,method,params}));});}
 async eval(expression){const r=await this.send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||'Browser evaluation failed');return r.result.value;}
}
async function main(){
 const profile=fs.mkdtempSync(path.join(out,'profile-'));const args=['--headless=new','--disable-gpu','--no-sandbox','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'];
 const proc=spawn(options.browser,args,{windowsHide:true,stdio:'ignore'});let c;const observations=[],timings=[],screenshots=[],errors=[];let version;
 const start=new Date().toISOString();
 try{
  const marker=path.join(profile,'DevToolsActivePort');for(let i=0;i<100&&!fs.existsSync(marker);i++)await wait(100);if(!fs.existsSync(marker))throw Error('Browser did not start');
  const port=fs.readFileSync(marker,'utf8').split('\n')[0],pages=await(await fetch('http://127.0.0.1:'+port+'/json')).json();c=new CDP(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
  await c.send('Page.enable');await c.send('Runtime.enable');await c.send('Network.enable');version=await c.send('Browser.getVersion');
  const vendor=options.assets?path.resolve(options.assets):null;const assets=vendor?JSON.parse(fs.readFileSync(path.join(vendor,'DEPENDENCY-SOURCES.json'),'utf8')):[];
  for(const a of assets)if(crypto.createHash('sha256').update(fs.readFileSync(path.join(vendor,a.file))).digest('hex')!==a.sha256)throw Error('Cached vendor hash changed');
  c.onEvent=m=>{if(m.method==='Runtime.exceptionThrown')errors.push({type:'JavaScript exception',description:m.params.exceptionDetails.text});if(m.method==='Fetch.requestPaused'){
    const {requestId,request}=m.params,a=assets.find(x=>x.url===request.url);
    if(a)c.send('Fetch.fulfillRequest',{requestId,responseCode:200,responseHeaders:[{name:'Content-Type',value:a.file.endsWith('.css')?'text/css':'application/javascript'}],body:fs.readFileSync(path.join(vendor,a.file)).toString('base64')}).catch(()=>{});
    else c.send('Fetch.failRequest',{requestId,errorReason:'BlockedByClient'}).catch(()=>{});
  }};
  if(vendor)await c.send('Fetch.enable',{patterns:[{urlPattern:'https://cdn.jsdelivr.net/*'},{urlPattern:'https://fonts.googleapis.com/*'},{urlPattern:'https://fonts.gstatic.com/*'}]});
  async function navigate(route){
    const target=new URL(route,ready.url);target.searchParams.set('_quality_nav',crypto.randomBytes(5).toString('hex'));await c.send('Page.navigate',{url:target.href});
    for(let i=0;i<300;i++){await wait(50);if(await c.eval('location.href==='+JSON.stringify(target.href)+'&&document.readyState==="complete"')){await wait(50);return c.eval('performance.getEntriesByType("navigation")[0].toJSON()');}}
    throw Error('Navigation did not complete: '+target.pathname);
  }
  await c.send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  await navigate('/login?lang=en');await c.eval(`document.querySelector('#email').value=${JSON.stringify(user.email)};document.querySelector('#password').value=${JSON.stringify(user.password)};document.querySelector('form').requestSubmit();`);
  let signed=false;for(let i=0;i<200;i++){await wait(50);if(await c.eval('location.pathname==="/account"&&document.readyState==="complete"')){signed=true;break;}}if(!signed)throw Error('Actual browser login did not complete');
  for(let i=0;i<4;i++){const t=await navigate('/dashboard?budget_month_id='+user.month+'&lang=en');if(!await c.eval('!!document.querySelector("[data-db-value]")'))throw Error('Authenticated Dashboard data absent');timings.push({warmup:i===0,viewport:'1440x1000',locale:'en',dom_content_loaded_ms:t.domContentLoadedEventEnd,load_event_ms:t.loadEventEnd,duration_ms:t.duration,ttfb_ms:t.responseStart,transfer_bytes:t.transferSize});}
  const routes=[['dashboard','/dashboard?budget_month_id='+user.month],['budget-setup','/budget/'+ready.draft_month],['expense-checkin','/expenses?budget_month_id='+user.month+'&view=day&date=2026-11-30']];
  for(const width of [1440,360])for(const locale of ['en','vi'])for(const [name,route] of routes){
    await c.send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width===360});await navigate(route+(route.includes('?')?'&':'?')+'lang='+locale);
    if(name==='expense-checkin'){
      const opened=await c.eval(`(()=>{const b=document.querySelector('[data-bs-target="#checkin${user.task}"]')||document.querySelector('[data-bs-target^="#checkin"]');if(!b)return false;b.click();return true;})()`);if(!opened)throw Error('No actual check-in control');await wait(350);
    }
    const detail=await c.eval(`(()=>{const visible=e=>!!(e.offsetWidth||e.offsetHeight||e.getClientRects().length);const form=[...document.querySelectorAll('input,select,textarea')].filter(e=>visible(e)&&!['hidden','submit','button'].includes(e.type));return {path:location.pathname,document_language:document.documentElement.lang,width:innerWidth,client_width:document.documentElement.clientWidth,scroll_width:document.documentElement.scrollWidth,modal_open:!!document.querySelector('.modal.show'),modal_scroll_width:document.querySelector('.modal.show .modal-body')?.scrollWidth,modal_client_width:document.querySelector('.modal.show .modal-body')?.clientWidth,visible_form_controls:form.length,controls_without_label:form.filter(e=>!(e.labels?.length||e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||e.getAttribute('title'))).map(e=>({tag:e.tagName,type:e.type,id:e.id})),aria_labels:[...document.querySelectorAll('[aria-label]')].filter(visible).map(e=>e.getAttribute('aria-label')),text_status_labels:[...document.querySelectorAll('.badge,[role="status"],.schedule-value small')].filter(visible).slice(0,12).map(e=>e.textContent.trim()),synthetic_marker:document.body.innerText.includes('Synthetic quality seed')};})()`);
    observations.push({screen:name,viewport_width:width,locale,...detail,captured_at_utc:new Date().toISOString()});
    if((width===360&&locale==='en')||(width===1440&&locale==='vi')){const image=await c.send('Page.captureScreenshot',{format:'png',captureBeyondViewport:false,fromSurface:true});const file=name+'-'+width+'-'+locale+'.png';fs.writeFileSync(path.join(out,file),Buffer.from(image.data,'base64'));screenshots.push({file,sha256:crypto.createHash('sha256').update(fs.readFileSync(path.join(out,file))).digest('hex'),source:'Genuine headless browser capture, synthetic disposable data',captured_at_utc:new Date().toISOString()});}
  }
  await c.send('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape'});await c.send('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape'});
  const keyboard=[];for(let i=0;i<5;i++){await c.send('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});await c.send('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});keyboard.push(await c.eval('({tag:document.activeElement.tagName,name:document.activeElement.getAttribute("aria-label")||document.activeElement.textContent.trim().slice(0,80)})'));}
  const record={started_at_utc:start,finished_at_utc:new Date().toISOString(),source_sha:execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim(),fixture_source_sha:ready.source_sha,browser:{product:version.product,userAgent:version.userAgent,jsVersion:version.jsVersion},environment:'Windows; headless engine, emulated viewport; not physical mobile OS',vendor_assets:vendor?'Existing exact-hash app-declared Bootstrap5.3.3 cached locally; remote fonts blocked, fallback fonts. No internet/CDN performance inference.':'Actual app-declared external CDN/font requests; record network conditions separately. Not comparable to cached offline timings.',timings,observations,keyboard,JavaScript_errors:errors,screenshots,status:'COMPLETED'};
  fs.writeFileSync(path.join(out,'browser-observations.json'),JSON.stringify(record,null,2));console.log(JSON.stringify({browser:version.product,observations:observations.length,screenshots:screenshots.length,horizontal_overflow:observations.filter(x=>x.scroll_width>x.client_width).map(x=>({screen:x.screen,width:x.viewport_width,locale:x.locale})),JavaScript_errors:errors.length}));
 }catch(e){fs.writeFileSync(path.join(out,'browser-failure.json'),JSON.stringify({started_at_utc:start,error:e.message,observations,timings,screenshots,errors},null,2));throw e;}
 finally{try{await c?.send('Browser.close');}catch{}c?.ws.close();proc.kill();}
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
