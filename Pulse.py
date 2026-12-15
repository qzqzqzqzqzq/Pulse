import json,os,secrets,time,subprocess,webbrowser
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
root=Path(os.getenv('CODEX_HOME',Path.home()/'.codex'))
config=Path(os.getenv('LOCALAPPDATA',Path.cwd()))/'PulseCodex'/'billing-v2.json'
import sqlite3, tempfile
from contextlib import closing
from collections import Counter

def names(ids):
    titles={};projects={};assigned={};dirs={}
    def norm(path):return os.path.normcase(os.path.normpath(path.removeprefix('\\\\?\\')))
    try:
        state=json.loads((root/'.codex-global-state.json').read_bytes())
        for k,p in state.get('local-projects',{}).items():
            projects[k]=p['name']
            for folder in p.get('rootPaths',[]):dirs[norm(folder)]=k
        for i,link in state.get('thread-project-assignments',{}).items():
            if i in ids and isinstance(link,dict):assigned[i]=link.get('projectId')
        for i in state.get('projectless-thread-ids',[]):assigned[i]=''
    except (OSError,ValueError,KeyError,TypeError):pass
    try:
        with (root/'session_index.jsonl').open('rb') as f:
            for line in f:
                try:
                    x=json.loads(line)
                    if x['id'] in ids and x.get('thread_name'):titles[x['id']]=x['thread_name']
                except (ValueError,KeyError,TypeError):pass
    except OSError:pass
    for file in sorted(root.glob('state_*.sqlite'),key=lambda f:len(f.name),reverse=True):
        try:
            with closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True,timeout=.25)) as db:
                try:
                    for k,n,path in db.execute('select projects.id,name,path from projects join project_roots on project_id=projects.id'):
                        projects[k]=n;dirs[norm(path)]=k
                except sqlite3.Error:pass
                for i in ids:
                    row=db.execute('select name,substr(title,1,85),cwd,project_id from threads where id=?',(i,)).fetchone()
                    if row:
                        titles[i]=row[0] or titles.get(i) or row[1]
                        folder=norm(row[2] or '.')
                        if row[3] in projects:assigned[i]=row[3]
                        elif assigned.get(i) not in projects and assigned.get(i)!='':
                            assigned[i]=next((dirs[norm(str(d))] for d in [Path(folder)] if norm(str(d)) in dirs),'')
            break
        except sqlite3.Error:continue
    clean={i:' '.join((titles.get(i) or '').split())[:85] or '未命名对话' for i in ids}
    count=Counter(clean.values())
    labels={i:('['+i[-8:]+'] ' if count[n]>1 else '')+n for i,n in clean.items()}
    return dict(titles=labels,projects={i:projects.get(assigned.get(i),'') for i in ids})

def load():
    if config.exists():return json.loads(config.read_text(encoding='utf8'))
    legacy=config.with_name('rates.json');r=json.loads(legacy.read_text()) if legacy.exists() else [2.5,.25,15,.3]
    return dict(plans={'base':dict(name='原有费率' if legacy.exists() else '示例 · 0.3×',mode='token',rates=r),'full':dict(name='示例 · 1×',mode='token',rates=[2.5,.25,15,1]),'sub':dict(name='订阅 · 无额外费用',mode='sub',rates=[0,0,0,0])},default='base',bindings={},groups={},dark=False,rev=0)

def save(v):
    def require(ok):
        if not ok:raise ValueError('Invalid settings')
    plans=v['plans'];require(0<len(plans)<=300 and v['default'] in plans)
    for k,p in plans.items():
        require(k.isalnum() and p['mode'] in ('token','flat','sub') and 0<len(p['name'].strip())<=40)
        require(len(p['rates'])==4 and all(type(x) in (int,float) and 0<=x<=1000000 for x in p['rates']))
    require(all(k in plans for k in v['bindings'].values()) and all(isinstance(k,str) and len(k)<=40 for k in v['groups'].values()))
    config.parent.mkdir(exist_ok=True,parents=True)
    with sqlite3.connect(config.with_suffix('.lock'),timeout=2) as lock:
        lock.execute('BEGIN IMMEDIATE')
        require(v['rev']==load()['rev']);v['rev']+=1
        with tempfile.NamedTemporaryFile(dir=config.parent,delete=False) as f:f.write(json.dumps(v).encode())
        os.replace(f.name,config)
    return v

import compression.zstd as zstd,threading
cache={}; progress=[0,0]; pending=True

from conversation import Transcript

def readlog(path, chat=None):
    stat=path.stat();packed=path.suffix=='.zst';key=(stat.st_size,stat.st_mtime_ns)
    if chat is None and path in cache and cache[path][0]==key:return cache[path][1]
    rows=[];tid=path.name.split('.jsonl')[0][-36:];model='未知';last=None;errors=0
    with (zstd.open(path,'rb') if packed else path.open('rb')) as f:
        for line in f:
            if not line.endswith(b'\n') and not packed:break
            head=line[:210]
            if not (b'session_meta' in head or b'token_count' in head or b'turn_context' in head):
                if chat is None or not (b'"message"' in head or b'event_msg' in head):continue
            try:
                e=json.loads(line);p=e['payload']
                if chat is not None:chat.feed(e)
                if e['type']=='session_meta':tid=p.get('id') or tid;continue
                if e['type']=='turn_context':model=p.get('model') or '未知';continue
                if p.get('type')!='token_count' or not p.get('info'):continue
                i=p['info'];t=i.get('total_token_usage');a=i.get('last_token_usage')
                if not a or (t and t==last):continue
                stamp=int(datetime.fromisoformat(e['timestamp']).timestamp()*1000)
                x,c,y=int(a['input_tokens']),int(a.get('cached_input_tokens',0)),int(a['output_tokens'])
                if not 0<=c<=x or y<0:raise ValueError()
                if x+y:
                    rows.append([stamp,model,x,c,y,tid])
                    if chat is not None:chat.feed(e, rows[-1])
                last=t
            except (ValueError,KeyError,TypeError,AttributeError):errors+=1
    entry=(tid,rows,errors);cache[path]=(key,entry);return entry

def files():return [f for k in ['sessions','archived_sessions'] for f in (root/k).rglob('*.jsonl*') if f.name.endswith(('.jsonl','.jsonl.zst'))]

def warm():
    global pending
    try:
        paths=files();progress[1]=len(paths);store=config.parent/'usage-v4.sqlite';store.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(store,timeout=8)) as db:
            db.execute('create table if not exists logs (path text primary key, size integer, stamp integer, data blob)')
            for j,path in enumerate(paths):
                try:
                    st=path.stat();key=(st.st_size,st.st_mtime_ns)
                    if path.suffix=='.zst':
                        hit=db.execute('select data from logs where path=? and size=? and stamp=?',(str(path),*key)).fetchone()
                        if hit:cache[path]=(key,json.loads(hit[0]))
                        else:db.execute('insert or replace into logs values(?,?,?,?)',(str(path),*key,json.dumps(readlog(path)).encode()))
                    else:readlog(path)
                except (OSError,zstd.ZstdError,EOFError,ValueError):pass
                progress[0]=j+1
                if j%50==0:db.commit()
            db.commit()
    finally:pending=False

def scan():
    result=[];errors=0;ids=set();arch=set();order={};agents=set()
    for path in files():
        try:
            tid,rows,n=readlog(path);ids.add(tid);result.extend(rows);errors+=n
            if 'archived_sessions' in path.parts:arch.add(tid)
            if rows:order[tid]=max(order.get(tid,0),rows[-1][0])
        except (OSError,zstd.ZstdError,EOFError):errors+=1
    for file in sorted(root.glob('state_*.sqlite'),reverse=True):
        try:
            with closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True,timeout=.5)) as db:
                for i,ts,ar,src in db.execute('select id,updated_at,archived,source from threads'):
                    ids.add(i);order[i]=max(order.get(i,0),ts*1000)
                    if ar:arch.add(i)
                    if 'subagent' in src:agents.add(i)
            break
        except sqlite3.Error:continue
    try:
        with (root/'session_index.jsonl').open('rb') as f:
            for l in f:
                try:ids.add(json.loads(l)['id'])
                except (KeyError,ValueError,TypeError):pass
    except OSError:pass
    result.sort();unique=[]
    for r in result:
        if not unique or r!=unique[-1]:unique.append(r)
    return dict(rows=unique,errors=errors,ids=sorted(ids,key=lambda i:(-order.get(i,0),i)),arch=sorted(arch),agents=sorted(agents),**names(ids))

key='/'+secrets.token_hex(20)+'/'
def conversation(tid):
    # Resolve only IDs already indexed by Pulse. Never accept client paths.
    turns=[]; seen=set(); found=False
    for path,(_,entry) in list(cache.items()):
        if entry[0]!=tid or not path.is_file():continue
        chat=Transcript()
        actual,_,_=readlog(path,chat)
        if actual!=tid:continue
        found=True
        for t in chat.finish():
            identity=(t['id'],t['start'])
            if identity not in seen:
                seen.add(identity)
                turns.append(t)
    if not found:raise FileNotFoundError()
    return sorted(turns,key=lambda t:t['start'])

def page():
    base=Path(__file__).parent
    return (base/'index.html').read_bytes().replace(b'<!--conversation-->',(base/'conversation.html').read_bytes())

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()
    def log_message(self,*args):pass
    def reply(self,data,html=False):
        b=data if html else json.dumps(data).encode();self.send_response(200);self.send_header('Content-Type',('text/html' if html else 'application/json')+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.headers.get('Host')!=host:return self.send_error(403)
        if self.path==key:self.reply(page(),True)
        elif self.path==key+'data':
            if pending:return self.reply(dict(progress=progress))
            try:self.reply(dict(**scan(),billing=load()))
            except (OSError,ValueError):self.send_error(500)
        else:self.send_error(404)
    def do_POST(self):

        if self.headers.get('Origin')!='http://'+host or self.headers.get('Host')!=host:return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<2000000:raise ValueError()
            v=json.loads(self.rfile.read(n))
            if self.path==key+'billing':self.reply(save(v))
            elif self.path==key+'conversation' and isinstance(v,str):
                try:self.reply(conversation(v))
                except FileNotFoundError:self.send_error(404)
            else:self.send_error(404)
        except Exception:self.send_error(400)
if __name__=='__main__':
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:'+str(server.server_port);url='http://'+host+key
        threading.Thread(target=warm,daemon=True).start()
        exe=Path(__file__).with_name('shell')/'PulseWindow.exe'
        app=subprocess.Popen([str(exe),url]);server.timeout=.6
        while app.poll() is None:server.handle_request()
        if app.returncode==2:
            server.timeout=180
            while True:
                start=time.monotonic();server.handle_request()
                if time.monotonic()-start>=179:break
