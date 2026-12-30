"""接「一周工作台」。工作台有自己的数据库（任务.db）就直接读它：两个程序，同一个本子。
还没有数据库的，也不改它的网页，只把它存任务的地方换成这边的数据库。"""
import json,os,re,socket,sqlite3,sys,time
from datetime import date,datetime,timezone
_seen=[0,None]
DONE=('done','completed','complete','finished','isDone','isCompleted','checked','完成','已完成')
NAME=('title','name','text','task','content','taskName','任务名','任务','名称')
DUE=('due','date','deadline','dueDate','day','截止日期','日期')
DAY=('done_on','doneOn','done_day','doneDate','completedOn','done_at','doneAt','completed_at','completedAt','finishedAt')
PRI=('priority','pri','level','prio','优先级')
TYPES={'.html':'text/html','.js':'text/javascript','.css':'text/css','.jpg':'image/jpeg','.jpeg':'image/jpeg','.png':'image/png','.webp':'image/webp','.gif':'image/gif','.svg':'image/svg+xml','.woff2':'font/woff2'}
def desktops():
    if sys.platform=='win32':
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k: yield os.path.expandvars(winreg.QueryValueEx(k,'Desktop')[0])
        except OSError: pass
    for p in ('Desktop','OneDrive/Desktop','OneDrive/桌面','桌面'): yield os.path.join(os.path.expanduser('~'),p)
def usual():
    """第5课的工作台平时放在哪。只用来认出旧版自动接上时留下的记录，不会自动去接。"""
    for d in desktops():
        p=os.path.join(d,'AI成果','一周工作台')
        if os.path.exists(os.path.join(p,'index.html')): return p
    return ''
def note():
    """工作台在哪.txt 里写的文件夹。没有这个文件，就是还没接上。"""
    if 'TREE_BENCH' in os.environ: return os.environ['TREE_BENCH']
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'工作台在哪.txt'),'rb') as f: b=f.read()
    except OSError: return ''
    s=plain(b).replace('\ufeff','').strip().split('\n')[0].strip().strip('"\'').strip()
    if sys.platform=='win32': s=re.sub(r'^/(?:mnt/)?([a-zA-Z])/',r'\1:/',s)  # AI 有时写成 /c/Users/… 这种样子
    return os.path.normpath(os.path.expandvars(os.path.expanduser(s))) if s else ''
def plain(b):
    """Windows 上不同办法写出来的文字编码不一样，挨个认。"""
    if b[:2] in (b'\xff\xfe',b'\xfe\xff'): return b.decode('utf-16','ignore')
    if b'\0' in b: return b.decode('utf-16-le','ignore')
    for e in ('utf-8','gbk'):
        try: return b.decode(e)
        except ValueError: pass
    return b.decode('utf-8','ignore')
NOTE='';BENCH=None;LOST=False
def find():
    """看一眼接没接上。写好或删掉 工作台在哪.txt，一两秒内就生效，不用重开。"""
    global NOTE,BENCH,LOST
    p=note();ok=bool(p) and os.path.exists(os.path.join(p,'index.html'))
    if p!=NOTE: _seen[0]=0
    NOTE,BENCH,LOST=p,p if ok else None,bool(p) and not ok
    return BENCH
def switch(c):
    """接上、断开、换一个工作台：两边的编号会撞，先把原来那份的发水记录收好，换回来时再拿出来。"""
    r=c.execute("select value from settings where name='src'").fetchone()
    if r is None:
        old=usual() if c.execute("select 1 from earned").fetchone() and not c.execute("select 1 from tasks").fetchone() else ''
        c.execute("insert into settings values('src',?)",(old,))
    else: old=r[0]
    if old==NOTE: return
    c.execute("update earned set id=?||'|'||id where instr(id,'|')=0",(old,))
    c.execute("update earned set id=substr(id,?) where substr(id,1,?)=?",(len(NOTE)+2,len(NOTE)+1,NOTE+'|'))
    c.execute("update settings set value=? where name='src'",(NOTE,))
def source():
    with open(os.path.join(BENCH,'index.html'),encoding='utf-8-sig') as f: return f.read()
def code():
    """网页本身加上同文件夹里的 js：有的人把代码拆成了单独的文件。"""
    r=source()
    for n in sorted(os.listdir(BENCH)):
        if n.endswith('.js') and n!='飞书任务.js':
            with open(os.path.join(BENCH,n),encoding='utf-8-sig',errors='ignore') as f: r+=f.read()
    return r
def stamp():
    r=''
    for n in ('index.html','飞书任务.js'):
        try: r+=str(os.stat(os.path.join(BENCH,n)).st_mtime_ns)+'.'
        except OSError: pass
    return r
def asset(rel):
    """只递网页用得到的文件，出不了这个文件夹。"""
    root=os.path.realpath(BENCH);p=os.path.realpath(os.path.join(root,rel));ext=os.path.splitext(p)[1].lower()
    if not p.startswith(root+os.sep) or ext not in TYPES or not os.path.isfile(p) or any(x.startswith('.') for x in rel.split('/')): return None
    with open(p,'rb') as f: return f.read(),TYPES[ext]
def page(key):
    s=source();tag='<script>window.__k=%s</script><script src="/hook.js"></script>'%json.dumps(key)
    m=re.search(r'<head[^>]*>',s,re.I);return s[:m.end()]+tag+s[m.end():] if m else tag+s
# ---------- 工作台自己有数据库：直接用它的本子 ----------
find()
def book_file():
    """在工作台文件夹里找数据库，认出哪张表是任务表。返回（文件, 表名, 列名）。"""
    if not BENCH: return None
    if time.time()-_seen[0]<2: return _seen[1]
    found=None
    for n in sorted(os.listdir(BENCH)):
        if not n.lower().endswith(('.db','.sqlite','.sqlite3')): continue
        try:
            q=sqlite3.connect(os.path.join(BENCH,n),timeout=2)
            try:
                for (t,) in q.execute("select name from sqlite_master where type='table'").fetchall():
                    cols=[x[1:4] for x in q.execute('pragma table_info("%s")'%t.replace('"','""'))];names=[x[0] for x in cols]
                    if pick(names,NAME) and pick(names,DONE) and not t.startswith('sqlite_'): found=(os.path.join(BENCH,n),t,cols);break
            finally: q.close()
        except sqlite3.Error: continue
        if found: break
    _seen[:]=[time.time(),found];return found
def rows(f):
    q=sqlite3.connect(f[0],timeout=5);q.row_factory=sqlite3.Row
    try: return [dict(x) for x in q.execute('select rowid as _row,* from "%s"'%f[1])]
    finally: q.close()
_up=[0,False]
def running():
    """工作台自己的网址（8800）现在开着没有。"""
    if time.time()-_up[0]>3:
        with socket.socket() as k: k.settimeout(.2);_up[:]=[time.time(),k.connect_ex(('127.0.0.1',8800))==0]
    return _up[1]
def items(c):
    """不管任务存在哪，都整理成一个样子：id、text、done、due、day（哪天做完）。"""
    if LOST: return []
    f=book_file()
    if f: a=rows(f)
    elif BENCH: a=(tasks_in(c) or (0,0,[]))[2]
    else: a=[dict(id=x['id'],title=x['text'],done=bool(x['done_day']),done_on=x['done_day']) for x in c.execute("select * from tasks order by id")]
    out=[]
    for t in a:
        k=pick(t,DUE);d=next((due_day(t[x]) for x in DAY if t.get(x)),'')
        out.append({'id':tid(t),'text':str(t[pick(t,NAME)] or ''),'done':isdone(t),'due':due_day(t.get(k)) if k else '','day':d})
    return out
def tables(c):
    c.execute("create table if not exists book(name text primary key,value text,ver integer not null)")
    c.execute("create table if not exists earned(id text primary key,day text)")
    if 'text' not in [x[1] for x in c.execute("pragma table_info(earned)")]: c.execute("alter table earned add column text text not null default ''")
def due_like(x):
    """今天截止，照原来那条的写法写：有的只写日期，有的带钟点，有的是一串数字。"""
    end=datetime.now().replace(hour=23,minute=59,second=0,microsecond=0);today=end.date().isoformat()
    if isinstance(x,(int,float)) and not isinstance(x,bool): return int(end.timestamp()*(1000 if x>1e11 else 1))
    if isinstance(x,str) and re.match(r'\d{4}-\d\d-\d\d[T ]\d\d:\d\d',x):
        if x.endswith('Z'): return end.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        return today+x[10]+('23:59:00' if len(x)>=19 else '23:59')
    return today
def due_day(x):
    try:
        if isinstance(x,(int,float)) and not isinstance(x,bool) and x>1e8: return datetime.fromtimestamp(x/(1000 if x>1e11 else 1)).date().isoformat()
        x=str(x or '')
        if x.endswith('Z'): return datetime.fromisoformat(x[:-1]+'+00:00').astimezone().date().isoformat()
        return x[:10] if re.match(r'\d{4}-\d\d-\d\d',x) else ''
    except (ValueError,OSError,OverflowError): return ''
def pick(t,keys): return next((k for k in keys if k in t),None)
def tasks_in(c):
    """在工作台存的东西里找到那份任务表。返回（存的名字, 整份内容, 任务表）。"""
    best=None
    for name,value in c.execute("select name,value from book").fetchall():
        try: v=json.loads(value)
        except ValueError: continue
        for a in [v]+(list(v.values()) if isinstance(v,dict) else []):
            if isinstance(a,list) and a and all(isinstance(t,dict) and pick(t,NAME) for t in a) and any(pick(t,DONE) for t in a):
                if ':bad' not in name and (best is None or len(a)>len(best[2])): best=(name,v,a)
    return best
def tid(t): return str(t.get('id') or t.get('_row') or t.get('created') or t[pick(t,NAME)])
def isdone(t): k=pick(t,DONE);return bool(k and t[k] and str(t[k]).lower() not in ('0','false','no','未完成'))
def settle(c,get,put,today):
    """对账：新做完的给一滴水，点错取消的收回；已经浇掉的不收，再打勾也不重复给。"""
    first=not c.execute("select 1 from earned").fetchone()
    have=dict(c.execute("select id,day from earned").fetchall());n=int(get(c,'drops'))
    for t in items(c):
        i=t['id']
        if t['done'] and i not in have:
            # 工作台被复制、改名、挪走后，同一件事在原来那本里发过水：记录挪过来，不再发
            old=c.execute("select id from earned where text!='' and text=? and instr(id,'|')>0 and substr(id,instr(id,'|')+1)=?",(t['text'],i)).fetchone()
            if old: c.execute("update earned set id=? where id=?",(i,old[0]))
            else: c.execute("insert into earned(id,day,text) values(?,?,?)",(i,(t['day'] if t['day'] or first else today),t['text']));n+=1
        elif t['done'] and have[i]=='取消': c.execute("update earned set day=?,text=? where id=?",(today,t['text'],i))
        elif not t['done'] and i in have and have[i]!='取消':
            if n>0: c.execute("delete from earned where id=?",(i,));n-=1
            else: c.execute("update earned set day='取消' where id=?",(i,))
    put(c,'drops',n)
def listing(c,today):
    days=dict(c.execute("select id,day from earned").fetchall())
    a=[t for t in items(c) if not t['done'] or days.get(t['id'])==today]
    return sorted(({k:t[k] for k in ('id','text','done','due')} for t in a),key=lambda t:t['due'] or '9')
def between(c,a,b):
    """这段日子里做完了哪些事。"""
    return [x[0] for x in c.execute("select text from earned where day>=? and day<? and day!='取消' order by day,rowid",(a,b)) if x[0]]
def middle(vals,src):
    """新加的事默认用中间那档优先级，写法照工作台自己的。"""
    for m in ('mid','medium','中','normal'):
        if m in vals or re.search("['\"]%s['\"]"%m,src): return m
    return vals[-1] if vals else '中'
def change_book(f,act,d,today):
    """直接改工作台的数据库。"""
    file,table,cols=f;names=[x[0] for x in cols];T='"%s"'%table;now=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    q=sqlite3.connect(file,timeout=5);q.row_factory=sqlite3.Row
    try:
        with q:
            old=[dict(x) for x in q.execute('select * from %s'%T)];o=old[-1] if old else {}
            if act=='add':
                text=str(d['text']).strip()[:60]
                if not text: return '空的'
                v={}
                for k,kind,must in cols:
                    num='INT' in kind.upper() or 'REAL' in kind.upper()
                    if k==pick(names,NAME): v[k]=text
                    elif k==pick(names,DONE): v[k]=0
                    elif k==pick(names,DUE): v[k]=due_like(o.get(k))
                    elif k==pick(names,PRI): v[k]=o.get(k,2) if num else middle([x[k] for x in old],source())
                    elif k=='id':
                        if not num: v[k]='m%d'%(time.time()*1000)
                    elif re.search(r'creat|update',k,re.I): v[k]=int(time.time()*1000) if num else now
                    elif must and k not in DAY: v[k]=0 if num else ''
                    elif must: v[k]=''
                q.execute('insert into %s(%s) values(%s)'%(T,','.join('"%s"'%k for k in v),','.join('?'*len(v))),list(v.values()));return
            key='"id"' if 'id' in names else 'rowid'
            if act=='delete': n=q.execute('delete from %s where cast(%s as text)=?'%(T,key),(str(d['id']),)).rowcount
            else:
                on=bool(d['done']);v={pick(names,DONE):int(on)}
                for k,kind,must in cols:
                    if k in DAY: v[k]=(today if re.search('on|day|date',k,re.I) else now) if on else ('' if must else None)
                n=q.execute('update %s set %s where cast(%s as text)=?'%(T,','.join('"%s"=?'%k for k in v),key),[*v.values(),str(d['id'])]).rowcount
            return None if n else '这件事已经不在了'
    finally: q.close()
def write(c,name,v):
    c.execute("update book set value=?,ver=ver+1 where name=?",(json.dumps(v,ensure_ascii=False,separators=(',',':')),name))
def change(c,act,d):
    """从手机或桌面小窗改任务：照工作台自己的格式改回去。"""
    f=tasks_in(c)
    if not f: return '先在工作台里加第一件事'
    name,v,a=f;now=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z');today=date.today().isoformat()
    if act=='add':
        text=str(d['text']).strip()[:60]
        if not text: return '空的'
        o=a[-1];t={};ms=int(time.time()*1000);src=code()
        for k,x in o.items():
            if k in ('fid','from','source'): continue
            if k==pick(o,NAME): t[k]=text
            elif k==pick(o,DONE): t[k]=False
            elif k==pick(o,DUE): t[k]=due_like(x)
            elif k==pick(o,PRI): t[k]=next((m for m in ('mid','medium','中','normal') if isinstance(x,str) and re.search("['\"]?\\b%s\\b['\"]?\\s*[:'\"]"%m,src)),x)
            elif k=='id': t[k]=ms if isinstance(x,int) else 'm%d'%ms
            elif re.search(r'done|complete|finish',k,re.I): t[k]=None
            elif re.search(r'creat|time|update',k,re.I): t[k]=ms if isinstance(x,(int,float)) and not isinstance(x,bool) else now
            else: t[k]=False if isinstance(x,bool) else x
        if 'id' not in t and 'created' not in t: t['id']='m%d'%ms
        a.append(t)
    else:
        i=next((i for i,t in enumerate(a) if tid(t)==str(d['id'])),None)
        if i is None: return '这件事已经不在了'
        if act=='delete': a.pop(i)
        else:
            t=a[i];t[pick(t,DONE) or 'done']=bool(d['done'])
            for k in t:
                if k in ('doneAt','completedAt','finishedAt'): t[k]=now if d['done'] else None
                elif k in ('doneOn','doneDate','completedOn','completedDate'): t[k]=today if d['done'] else None
    write(c,name,v)
