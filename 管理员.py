#!/usr/bin/env python3
"""后端（管理员）：收手机和电脑递来的单子，记进数据库（任务.db），再把最新的样子发回去。"""
import json,os,re,secrets,socket,sqlite3,sys,threading,webbrowser
from datetime import date,timedelta
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs,unquote
B=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,B)
import 工作台 as W
DB=os.environ.get('TREE_DB',os.path.join(B,'任务.db'));PORT=int(os.environ.get('TREE_PORT','8807'));LOCK=threading.Lock()
def db():
    c=sqlite3.connect(DB,timeout=5);c.row_factory=sqlite3.Row;return c
with db() as c:
    c.execute("create table if not exists tasks(id integer primary key autoincrement,text text not null,done_day text)")
    c.execute("create table if not exists settings(name text primary key,value text)")
    c.execute("insert or ignore into settings values('tree','樱花')")
    c.execute("insert or ignore into settings values('key',?)",(secrets.token_hex(4),))
    if 'earned' not in [r['name'] for r in c.execute("pragma table_info(tasks)")]:  # 旧本子：以前做完的事也补发水滴
        c.execute("alter table tasks add column earned integer not null default 0")
        c.execute("update tasks set earned=1 where done_day is not null")
        c.execute("insert or ignore into settings select 'drops',count(*) from tasks where earned=1")
    for k,v in (('drops','0'),('water','0'),('garden',''),('week',''),('gold','0')): c.execute("insert or ignore into settings values(?,?)",(k,v))
    W.tables(c)
    c.execute("create table if not exists garden(id integer primary key,week text,sp text,water integer,gold integer,tasks text)")  # 收进园子的树，一周一棵
    c.execute("create table if not exists quiz(id text primary key,day text)")  # 答对过的题
    for x in c.execute("select value from settings where name='garden'").fetchone()[0].split(','):  # 旧版收过的树搬过来
        if x: c.execute("insert into garden(week,sp,water,gold,tasks) values('',?,12,0,'[]')",(x,))
    c.execute("update settings set value='' where name='garden'")
    if not W.BENCH: c.execute("insert or ignore into earned(id,day,text) select id,coalesce(done_day,'取消'),text from tasks where earned=1")
    KEY=c.execute("select value from settings where name='key'").fetchone()[0]
FULL=12  # 喝到这么多滴就长成一棵，可以收进园子，再种一棵
def get(c,k): return c.execute("select value from settings where name=?",(k,)).fetchone()[0]
def put(c,k,v): c.execute("update settings set value=? where name=?",(str(v),k))
def lan():
    """找这台电脑在 Wi-Fi 里的地址。开着翻墙软件时系统会报一个假地址（198.18 开头），要跳过。"""
    import subprocess
    got=[]
    for i in range(8 if sys.platform=='darwin' else 0):  # 苹果电脑：挨个问网卡
        try: got.append(subprocess.run(['ipconfig','getifaddr',f'en{i}'],capture_output=True,text=True,timeout=2).stdout.strip())
        except (OSError,subprocess.SubprocessError): break
    try: got+=socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: pass
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try: s.connect(('10.255.255.255',1));got.append(s.getsockname()[0])
    except OSError: pass
    finally: s.close()
    for want in (r'192\.168\.',r'10\.',r'172\.(1[6-9]|2\d|3[01])\.'):
        for ip in got:
            if re.match(want,ip): return ip
    return '127.0.0.1'
def today(): return os.environ.get('TREE_TODAY') or date.today().isoformat()
def monday(d): d=date.fromisoformat(d);return (d-timedelta(d.weekday())).isoformat()
# ---------- 答题：答对解锁新树种，不给水。水只能靠做完事得到 ----------
def lessons():
    try:
        with open(os.path.join(B,'题库.json'),encoding='utf-8-sig') as f: return json.load(f)
    except (OSError,ValueError): return {}
def species():
    """树种.js 里有哪些树。一行一种，名字写在最前面。"""
    with open(os.path.join(B,'树种.js'),encoding='utf-8-sig') as f: return re.findall(r'^ (\S+?):\{',f.read(),re.M)
def quiz(c):
    """每课先答三道，全对就解锁那课的树；一周后再冒出一道旧课的题。"""
    ok=dict(c.execute("select id,day from quiz").fetchall());out=[];t=today()
    for n,L in lessons().items():
        ids=[f'{n}-{i}' for i in range(len(L['first']))];left=[i for i in ids if i not in ok]
        e={'n':n,'title':L['title'],'tree':L['tree'],'all':len(ids),'left':len(left),'ask':None}
        if left: e['ask']=dict(id=left[0],**{k:L['first'][int(left[0].split('-')[1])][k] for k in ('q','options')})
        else:
            more=[f'{n}-r{i}' for i in range(len(L.get('later',[])))];got=[ok[i] for i in more if i in ok];wait=[i for i in more if i not in ok]
            base=max([ok[i] for i in ids]+got)
            if wait and date.fromisoformat(t)-date.fromisoformat(base)>=timedelta(7): e['ask']=dict(id=wait[0],again=1,**{k:L['later'][int(wait[0].split('-r')[1])][k] for k in ('q','options')})
        out.append(e)
    return out
def locked(c): return {e['tree'] for e in quiz(c) if e['left']}
def crop(c,w,end):
    """这棵树记着哪些事：这段日子里做完的，减掉同一周先收走的树记过的。"""
    got=W.between(c,w,end)
    for r in c.execute("select tasks from garden where week=?",(w,)).fetchall():
        for x in json.loads(r[0]):
            if x in got: got.remove(x)
    return got
def this_week(c):
    w=get(c,'week');return crop(c,w,(date.fromisoformat(w)+timedelta(7)).isoformat())
def new_week(c):
    """到了新的一周：上周的树收进园子（没浇的水先浇上），种一棵新的。什么都没做的一周不收空盆。"""
    w,m=get(c,'week'),monday(today())
    if w and w<m:
        keep=min(int(get(c,'drops')),len(W.between(c,m,'9')))  # 这周才做完的，留给新树
        n,g=int(get(c,'water'))+int(get(c,'drops'))-keep,int(get(c,'gold'))
        if n or g:
            end=(date.fromisoformat(w)+timedelta(7)).isoformat()
            c.execute("insert into garden(week,sp,water,gold,tasks) values(?,?,?,?,?)",(w,get(c,'tree'),n,g,json.dumps(crop(c,w,end),ensure_ascii=False)))
            a=[x for x in species() if x not in locked(c) and x!='元旦'];  # 节日树只在点它时换上，不参加每周轮换
            i=a.index(get(c,'tree')) if get(c,'tree') in a else -1
            if a: put(c,'tree',a[(i+1)%len(a)])
            for k,v in (('water',0),('drops',keep),('gold',0)): put(c,k,v)
    if w!=m: put(c,'week',m)
def state(c):
    W.find();W.switch(c);t=today();W.settle(c,get,put,t);book=W.book_file()
    if get(c,'week')!=monday(t): new_week(c)
    return {'bench':('own' if W.running() else 'off') if book else 'here' if W.BENCH else 'lost' if W.LOST else '','sp':get(c,'tree'),'drops':int(get(c,'drops')),'water':int(get(c,'water')),'gold':int(get(c,'gold')),'full':FULL,'crop':this_week(c)[:FULL],'week':get(c,'week'),'today':t,
      'garden':[{'id':r['id'],'week':r['week'],'sp':r['sp'],'water':r['water'],'gold':r['gold'],'tasks':json.loads(r['tasks'])} for r in c.execute("select * from garden order by id desc")],'quiz':quiz(c),'locked':sorted(locked(c)),'tasks':W.listing(c,t)}
def state_now():
    with LOCK,db() as c: return state(c)
def qr():
    from qrcode.main import QRCode
    q=QRCode(border=2);q.add_data(f"http://{lan()}:{PORT}/?k={KEY}");q.make(fit=True);m=q.get_matrix();n=len(m)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h{n}v{n}H0z"/><path d="'+''.join(f'M{x} {y}h1v1h-1z' for y,r in enumerate(m) for x,v in enumerate(r) if v)+'"/></svg>'
# 搬家：任务原来锁在浏览器里，只有同一个浏览器打开的本机网页读得到。读出来，跳到这里存进数据库。
MOVE='''<!doctype html><meta charset="utf-8"><title>接上工作台</title><body style="font:20px/1.7 sans-serif;padding:12vh 10vw;background:#fdf3f0;color:#4a2c37"><div id="m">正在把工作台的任务搬进数据库…</div><script>
(async()=>{let o={};try{o=JSON.parse(decodeURIComponent(location.hash.slice(1)))}catch(e){}history.replaceState(0,'','/move');
const r=await(await fetch('/api/import',{method:'POST',headers:{'X-Key':KEY,'Content-Type':'application/json'},body:JSON.stringify({items:o})})).json(),go='/bench/?k='+KEY;
const m=document.querySelector('#m');m.textContent=r.tasks?'接好了，搬过来 '+r.tasks+' 件任务。':'这个浏览器里没找到旧任务。要是你平时用别的浏览器开工作台，用那个浏览器打开文件夹里的「搬家.html」。';
const a=document.createElement('a');a.href=go;a.textContent='打开工作台';a.style.cssText='display:inline-block;margin-top:20px;color:#c23a63';m.after(a);if(r.tasks)setTimeout(()=>location.replace(go),1500)})()</script>'''
def move_page():
    f=os.path.join(B,'搬家.html')
    with open(f,'w',encoding='utf-8') as h: h.write('<!doctype html><meta charset="utf-8"><script>const o={};for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);o[k]=localStorage.getItem(k)}location.replace("http://127.0.0.1:%d/move#"+encodeURIComponent(JSON.stringify(o)))</script>'%PORT)
    return f
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def out(self,code,body,kind='application/json'):
        b=body if isinstance(body,bytes) else (body if isinstance(body,str) else json.dumps(body,ensure_ascii=False)).encode()
        self.send_response(code);self.send_header('Content-Type',kind+('' if kind.startswith(('image/','font/')) else '; charset=utf-8'));self.cookie and self.send_header('Set-Cookie',f'treek={KEY}; Path=/bench/; HttpOnly; SameSite=Lax');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers()
        try: self.wfile.write(b)
        except ConnectionError: pass
    cookie=False
    def ok(self): return secrets.compare_digest(self.headers.get('X-Key',''),KEY)
    def do_GET(self):
        u=urlparse(self.path);p=unquote(u.path)
        if p=='/':
            if parse_qs(u.query).get('k',[''])[0]!=KEY: 
                if self.client_address[0]=='127.0.0.1' and self.headers.get('Host') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'):  # 就在这台电脑上打开的，直接放行
                    self.send_response(302);self.send_header('Location','/?k='+KEY);self.send_header('Content-Length','0');self.send_header('Cache-Control','no-store');self.end_headers();return
                return self.out(403,'这个网址少了钥匙。到电脑上打开树的网页，用手机扫右下角的二维码进来。','text/plain')
            return self.out(200,open(B+'/index.html','rb').read(),'text/html')
        if p in ('/three.min.js','/树种.js'): return self.out(200,open(B+p,'rb').read(),'text/javascript')
        if p=='/favicon.ico': return self.out(204,b'','image/png')
        if W.BENCH:
            if p=='/hook.js': return self.out(200,open(B+'/接上.js','rb').read(),'text/javascript')
            if p=='/move' and self.client_address[0]=='127.0.0.1': return self.out(200,MOVE.replace('KEY',json.dumps(KEY)),'text/html')
            if p.startswith('/bench/'):
                if parse_qs(u.query).get('k',[''])[0]==KEY: self.cookie=True
                elif not re.search(r'(^|; )treek=%s(;|$)'%KEY,self.headers.get('Cookie','')): return self.out(403,'要从树的页面点进来','text/plain')
                if p in ('/bench/','/bench/index.html'): return self.out(200,W.page(KEY),'text/html')
                a=W.asset(p[7:])
                return self.out(200,*a) if a else self.out(404,'没有这个文件','text/plain')
        if not self.ok(): return self.out(403,{'err':'钥匙不对'})
        if W.BENCH and p=='/api/book':
            with db() as c: rows=c.execute("select * from book").fetchall()
            if u.query: return self.out(200,{'files':W.stamp(),'vers':{r['name']:r['ver'] for r in rows}})
            return self.out(200,{'files':W.stamp(),'names':[r['name'] for r in rows if r['value'] is None],'book':{r['name']:[r['value'],r['ver']] for r in rows if r['value'] is not None}})
        if p=='/api/state': return self.out(200,state_now())
        if p=='/api/qr': return self.out(200,qr(),'image/svg+xml')
        self.out(404,{'err':'没有这个地方'})
    def do_POST(self):
        if not self.ok(): return self.out(403,{'err':'钥匙不对'})
        try:
            n=int(self.headers.get('Content-Length') or 0)
            act=self.path.rsplit('/',1)[-1]
            if n>(4000000 if act in ('book','import') else 4000): return self.out(413,{'err':'太长了'})
            d=json.loads(self.rfile.read(n))
            with LOCK,db() as c:
                if W.LOST and act in ('add','done','delete'): return self.out(400,{'err':'找不到工作台的文件夹'})
                if W.BENCH and act=='book':  # 工作台网页存东西：别人先改过就退回去，让它刷新再改
                    name=str(d['name']);r=c.execute("select ver from book where name=?",(name,)).fetchone();v=r['ver'] if r else 0
                    if v!=int(d['base']): return self.out(409,{'err':'别处刚改过'})
                    c.execute("insert or replace into book values(?,?,?)",(name,d['value'],v+1));return self.out(200,{'ver':v+1})
                elif W.BENCH and act=='import':  # 搬家：只在本子还空着时收，只收工作台网页自己用到的名字
                    src=W.code();got=0
                    if not c.execute("select 1 from book").fetchone():
                        for k,v in d['items'].items():
                            if k in src: c.execute("insert into book values(?,?,1)",(k,str(v)));got+=1
                    return self.out(200,{'got':got,'tasks':len((W.tasks_in(c) or (0,0,[]))[2])})
                elif W.BENCH and act in ('add','done','delete'):
                    f=W.book_file();e=W.change_book(f,act,d,today()) if f else W.change(c,act,d)
                    if e: return self.out(400,{'err':e})
                elif act=='add':
                    t=str(d['text']).strip()[:60]
                    if not t: return self.out(400,{'err':'空的'})
                    c.execute("insert into tasks(text) values(?)",(t,))
                elif act=='done': c.execute("update tasks set done_day=? where id=?",(today() if d['done'] else None,int(d['id'])))
                elif act=='water':
                    n,w=int(get(c,'drops')),int(get(c,'water'))
                    if n>0: put(c,'drops',n-1);put(c,'water',w+1)
                elif act=='harvest':  # 长成的树收进园子，种一棵新苗；多浇的水带过去
                    n=int(get(c,'water'))
                    if n>=FULL:
                        c.execute("insert into garden(week,sp,water,gold,tasks) values(?,?,?,?,?)",(get(c,'week'),get(c,'tree'),FULL,int(get(c,'gold')),json.dumps(this_week(c)[:FULL],ensure_ascii=False)))
                        put(c,'water',n-FULL);put(c,'gold',0)
                elif act=='answer':
                    i=str(d['id']);n,k=i.split('-');late=k[0]=='r';L=lessons()[n];Q=L['later' if late else 'first'][int(k.strip('r'))]
                    if i not in [(e['ask'] or {}).get('id') for e in quiz(c)]: return self.out(400,{'err':'这道题现在不用答'})
                    right=int(d['pick'])==Q['answer']
                    if right:
                        c.execute("insert into quiz values(?,?)",(i,today()))
                        if late: put(c,'gold',int(get(c,'gold'))+1)
                    return self.out(200,{'right':right,'why':Q['why'],'open':right and not late and L['tree'] not in locked(c) and L['tree'],'gold':right and late,'state':state(c)})
                elif act=='delete': c.execute("delete from tasks where id=?",(int(d['id']),))
                elif act=='tree':
                    if d['sp'] not in species() or d['sp'] in locked(c): return self.out(400,{'err':'这种树还没解锁'})
                    put(c,'tree',d['sp'])
                else: return self.out(404,{'err':'没有这个动作'})
            self.out(200,state_now())
        except (KeyError,ValueError,TypeError,IndexError): self.out(400,{'err':'单子写错了'})
def desk():
    """把树放到桌面上（目前只有苹果电脑）。"""
    import subprocess
    exe=os.path.join(B,'桌面小窗')
    if sys.platform=='darwin' and not os.path.exists(exe) and not subprocess.run(['xcode-select','-p'],capture_output=True).returncode:  # 装过苹果开发工具的，现场编译；没装过的用网页上的「钉在桌面上」
        subprocess.run(['swiftc','-O',exe+'.swift','-o',exe],capture_output=True)
    if sys.platform=='darwin' and os.path.exists(exe): return subprocess.Popen([exe],env=dict(os.environ,TREE_PORT=str(PORT),TREE_KEY=KEY))
if __name__=='__main__':
    from pathlib import Path
    ThreadingHTTPServer.allow_reuse_address=sys.platform!='win32'
    try: s=ThreadingHTTPServer(('0.0.0.0',PORT),H)
    except OSError:
        from urllib.request import ProxyHandler,Request,build_opener  # 不走系统代理
        try: build_opener(ProxyHandler({})).open(Request(f'http://127.0.0.1:{PORT}/api/state',headers={'X-Key':KEY}),timeout=4).close()
        except OSError: print(f'打不开：{PORT} 号门被别的程序占着，可能是另一个文件夹里的树。先关掉它的窗口，再双击一次。');sys.exit(1)
        print('已经开着了，直接打开网页。');webbrowser.open(f'http://127.0.0.1:{PORT}/?k={KEY}');sys.exit()
    s.daemon_threads=True
    print('开门了。电脑会自动打开；手机连同一个 Wi-Fi，扫屏幕上的二维码。关掉这个窗口就关门。',flush=True)
    w=None if '--不开桌面' in sys.argv else desk()
    if '--不开网页' not in sys.argv: webbrowser.open(f'http://127.0.0.1:{PORT}/?k={KEY}')
    if W.BENCH:
        with db() as c: empty=not c.execute("select 1 from book").fetchone()
        if empty and not W.book_file():
            f=move_page()
            if '--不开网页' not in sys.argv: threading.Timer(1,lambda:webbrowser.open(Path(f).as_uri())).start()
    try: s.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        if w: w.terminate()
