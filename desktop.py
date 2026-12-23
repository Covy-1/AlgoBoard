import json, sqlite3, secrets, subprocess as sp, tempfile, webbrowser, os, sys, re
import urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
APP_VERSION='1.0.1'
root=Path(__file__).resolve().parent
appdata=Path(os.environ['LOCALAPPDATA'])/'Covy'
home=appdata/'Data'
old_home=Path(os.environ['LOCALAPPDATA'])/'AlgoBoard'/'Data'
home.mkdir(parents=True,exist_ok=True)
if old_home.exists() and not (home/'records.db').exists():
 try:
  import shutil
  for item in old_home.rglob('*'):
   target=home/item.relative_to(old_home)
   if item.is_dir():target.mkdir(parents=True,exist_ok=True)
   elif not target.exists():
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(item,target)
 except Exception:pass
db=home/'records.db'
jdk=root/'jdk'/'bin'
gcc=root/'w64devkit'/'bin'
os.environ['JAVA_HOME']=str(root/'jdk')
os.environ['PATH']=os.pathsep.join([str(jdk),str(gcc),os.environ['PATH']])
for key in ['JAVA_TOOL_OPTIONS','_JAVA_OPTIONS','JDK_JAVA_OPTIONS','CLASSPATH','GCC_EXEC_PREFIX','CPLUS_INCLUDE_PATH','CPATH','C_INCLUDE_PATH']:
 os.environ.pop(key,None)

with sqlite3.connect(db) as con:
 con.execute("create table if not exists runs(q,lang,code,result,t default (datetime('now','localtime')))")
 if 'input' not in [a[1] for a in con.execute('pragma table_info(runs)')]:
  con.execute("alter table runs add column input text default ''")
 con.execute("create table if not exists prefs(k primary key,v)")
 if 'round' not in [a[1] for a in con.execute('pragma table_info(runs)')]:
  con.execute("alter table runs add column round integer default 1")
 if 'elapsed_ms' not in [a[1] for a in con.execute('pragma table_info(runs)')]:
  con.execute('alter table runs add column elapsed_ms integer')
token=secrets.token_hex(24)
import html,threading
from urllib.parse import urlsplit
directory=home/'userdata'/'banks'
directory.mkdir(parents=True,exist_ok=True)
banklock=threading.RLock()
banks=[]
cache={}
def check(ok,msg):
 if not ok:raise ValueError(msg)
def clean_bank(src,key):
 check(isinstance(src,dict),'题库应为一个 JSON 对象')
 name=src.get('name','').strip()
 check(0<len(name)<=60,'请填写 1–60 字的题库名称')
 questions=src.get('questions')
 check(isinstance(questions,list) and 0<len(questions)<=3000,'每个题库需包含 1–3000 道题')
 items=[];bodies={}
 for i,r in enumerate(questions,1):
  err='第 %d 题：'%i
  check(isinstance(r,dict),err+'格式错误')
  num=str(r.get('id','')).strip()
  check(bool(re.fullmatch(r'[\w.-]{1,64}',num)),err+'缺少有效 ID')
  slug='local:'+key+':'+num
  check(slug not in bodies,err+'ID 重复')
  title=r.get('title','').strip();desc=r.get('description','').strip()
  check(title and desc,err+'缺少题目名称或描述')
  level={'easy':1,'medium':2,'hard':3,'简单':1,'中等':2,'困难':3,'1':1,'2':2,'3':3}.get(str(r.get('difficulty','easy')).lower())
  check(level,err+'难度应为 easy、medium 或 hard')
  url=r.get('url','').strip()
  check(not url or (urlsplit(url).scheme in ('http','https') and urlsplit(url).hostname),err+'原题链接应为 HTTP 或 HTTPS')
  def esc(s):return html.escape(s if isinstance(s,str) else json.dumps(s,ensure_ascii=False))
  body='<p style="white-space:pre-wrap">'+esc(desc)+'</p>'
  for j,ex in enumerate(r.get('examples',[]),1):
   check(isinstance(ex,dict) and 'input' in ex and 'output' in ex,err+'示例缺少输入或输出')
   body+='<strong>示例 %d</strong><pre>输入：%s\n输出：%s%s</pre>'%(j,esc(ex['input']),esc(ex['output']),'\n解释：'+esc(ex['explanation']) if ex.get('explanation') else '')
  for field,label in [('constraints','提示'),('tags','标签'),('frequency','频次'),('source','来源')]:
   v=r.get(field)
   if v:body+='<p><b>'+label+'</b>　'+(' / '.join(map(esc,v)) if isinstance(v,list) else esc(v))+'</p>'
  items.append([num,title,slug,level,r.get('category','').strip() or '未分类',url])
  bodies[slug]=body
 return dict(key=key,name=name,items=items,bodies=bodies,kind='topic',source=src)
def store_bank(i,b):
 path=directory/('%06d.json'%i)
 tmp=path.with_suffix('.tmp')
 tmp.write_text(json.dumps(b,ensure_ascii=False),encoding='utf8')
 tmp.replace(path)
 if i==len(banks):banks.append(b)
 else:banks[i]=b
 cache.update(b['bodies'])
for path in sorted(directory.glob('[0-9]'*6+'.json')):
 b=json.loads(path.read_text(encoding='utf8'))
 banks.append(b);cache.update(b['bodies'])
def catalog():
 return [dict(name=b['name'],key=b['key'],kind=b['kind'],local=b.get('local',False),hidden=b.get('hidden',False),items=b['items']) for b in banks]
def manage(x):
 with banklock:
  op=x['op'];key=x.get('key')
  i=next((j for j,b in enumerate(banks) if b['key']==key),len(banks))
  if key:check(i<len(banks),'题库不存在')
  old=banks[i] if key else {}
  if op=='read':return dict(ok=True,source=old['source'])
  if op=='archive':
   check(not old.get('local'),'个人原始题库已保护')
   b={**old,'hidden':not old.get('hidden')}
   check(b['hidden']==False or any(not a.get('hidden') and a!=old for a in banks),'请至少保留一个可用题库')
  elif op=='rename':
   b={**old,'name':x['name'].strip()}
   check(0<len(b['name'])<=60,'请输入有效题库名称')
   if 'source' in old:b['source']={**old['source'],'name':b['name']}
  else:
   check(op=='save' and not old.get('local'),'无法覆盖原始个人题库')
   b=clean_bank(x['source'],key or secrets.token_hex(10))
   if old:b['hidden']=old.get('hidden',False)
  check(not any(j!=i and z['name'].casefold()==b['name'].casefold() for j,z in enumerate(banks)),'已有同名题库，请修改名称或编辑已有题库')
  store_bank(i,b)
  return dict(ok=True,index=i,banks=catalog())
def statement(s):return cache[s]

from functools import lru_cache
import shutil
import time,threading
jobs={}
class Cancelled(Exception):pass
def terminate_job(job):
 job['stop']=True
 p=job.get('proc')
 if p and p.poll() is None:
  sp.run(['taskkill.exe','/PID',str(p.pid),'/T','/F'],creationflags=sp.CREATE_NO_WINDOW,capture_output=True)
  if p.poll() is None:p.kill()
def process(job,cmd,d,seconds,stdin=b'',env=None):
 if job.get('stop'):raise Cancelled()
 with tempfile.TemporaryFile() as out:
  start=time.perf_counter()
  p=sp.Popen(cmd,creationflags=sp.CREATE_NO_WINDOW,cwd=d,env=env,stdout=out,stderr=sp.STDOUT,stdin=sp.PIPE)
  job['proc']=p
  if job.get('stop'):terminate_job(job)
  try:p.communicate(stdin,timeout=seconds)
  except sp.TimeoutExpired:
   terminate_job(job)
   p.wait()
   job['stop']=False
   raise
  finally:
   job['proc']=None
   job['ms']=round((time.perf_counter()-start)*1000)
  if job.get('stop'):raise Cancelled()
  out.seek(0)
  return sp.CompletedProcess(cmd,p.returncode,out.read(64000))
def perform(x):
 key=x['job']
 job=jobs[key]={}
 try:
  result=run(x['lang'],x['code'],x.get('stdin',''),job,x.get('bundle'))
  return result,job.get('ms'),False
 except Cancelled:return '已停止运行',None,True
 finally:jobs.pop(key,None)

def compile_native(lang,code,d,job):
 cpp=lang=='C++'
 name='main.cpp' if cpp else 'main.c'
 Path(d,name).write_text(code,encoding='utf8')
 env=dict(os.environ,LANG='C')
 cmd=[str(gcc/('g++.exe' if cpp else 'gcc.exe')),'-std=gnu++17' if cpp else '-std=c17','-static',name,'-o','main.exe']
 helpers=[a.name for a in Path(d).glob('*.cpp' if cpp else '*.c') if a.name!=name and not re.search(r'\bmain\s*\(',a.read_text(encoding='utf8')) and a.name not in code]
 cmd[cmd.index(name)+1:cmd.index(name)+1]=helpers
 result=process(job,cmd,d,30,env=env)
 if result.returncode:
  raw=result.stdout[:64000]
  try:msg=raw.decode()
  except UnicodeDecodeError:msg=raw.decode('gb18030','replace')
  return '编译失败\n'+msg

def run(lang,code,stdin,job,bundle=None):
 with tempfile.TemporaryDirectory() as d:
  try:
   write_files(d,bundle)
   if lang in ('C','C++'):
    error=compile_native(lang,code,d,job)
    if error:return error
    cmd=[str(Path(d,'main.exe'))]
   elif lang in ('Python 3','Java'):
    py=lang=='Python 3'
    name='main.py' if py else 'Main.java'
    Path(d,name).write_text(code,encoding='utf8')
    if py:cmd=[str(root/'runtime/python.exe'),'-X','utf8','-c',"import sys,runpy;sys.path.insert(0,'.');runpy.run_path('main.py',run_name='__main__')"]
    elif len(list(Path(d).glob('*.java')))>1:
     build=process(job,[str(jdk/'javac.exe'),'-J-Dfile.encoding=UTF-8','-cp','.','-sourcepath','.','-encoding','UTF-8','Main.java',*[a.name for a in Path(d).glob('*.java') if a.name!='Main.java' and not re.search(r'\bclass\s+Main\b',a.read_text(encoding='utf8'))]],d,30)
     if build.returncode:return '编译失败\n'+build.stdout.decode('utf8','replace')
     cmd=[str(jdk/'java.exe'),'-Dfile.encoding=UTF-8','-cp','.','Main']
    else:cmd=[str(jdk/'java.exe'),'-Dfile.encoding=UTF-8',name]
   else:return '不支持的语言'
   try:result=process(job,cmd,d,10,stdin.encode())
   except sp.TimeoutExpired:return '运行超过 10 秒，已停止'
   return ('执行完成' if not result.returncode else '运行出错')+'\n'+result.stdout.decode('utf8','replace')
  except sp.TimeoutExpired:return '编译超时'
  except OSError as e:return str(e)
import threading
sessions={}
def finish_debug(key):
 session=sessions.pop(key,None)
 if session:
  proc,tmp,timer=session
  timer.cancel()
  if proc.poll() is None and 'compiled_debug.py' in str(proc.args):
   sp.run(['taskkill.exe','/PID',str(proc.pid),'/T','/F'],creationflags=sp.CREATE_NO_WINDOW,capture_output=True)
  proc.kill()
  proc.wait()
  try:tmp.cleanup()
  except OSError:pass
def debug(x):
 key=x['session']
 if x['action']=='stop':
  finish_debug(key)
  return {}
 if x['action']=='start':
  tmp=tempfile.TemporaryDirectory()
  write_files(tmp.name,x.get('bundle'))
  Path(tmp.name,'main.py').write_text(x['code'],encoding='utf8')
  proc=sp.Popen([root/'runtime/python.exe','-X','utf8',root/('debugger.py' if x.get('lang','Python 3')=='Python 3' else 'compiled_debug.py')],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,cwd=tmp.name,creationflags=sp.CREATE_NO_WINDOW)
  sessions[key]=[proc,tmp,threading.Timer(1,lambda:None)]
 if key not in sessions:return {'output':'调试已结束'}
 session=sessions[key]
 proc=session[0]
 def arm(seconds):
  session[2].cancel()
  session[2]=threading.Timer(seconds,finish_debug,args=(key,))
  session[2].daemon=True
  session[2].start()
 arm(35 if x["action"]=="start" else 10)
 try:
  proc.stdin.write((json.dumps(x)+'\n').encode())
  proc.stdin.flush()
  r=json.loads(proc.stdout.readline())
  if r.get('line'):arm(600)
  else:finish_debug(key)
  return r
 except Exception:
  finish_debug(key)
  return {'output':'调试已停止或运行超过 10 秒'}

import base64
with sqlite3.connect(db) as con:
 if 'bundle' not in [r[1] for r in con.execute('pragma table_info(runs)')]:
  con.execute('alter table runs add column bundle text')
def write_files(d,bundle):
 if not bundle:return
 for f in bundle['files']:
  name=f['name']
  if f['id']==bundle['active']:continue
  if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,55}\.(py|h|hpp|cpp|c|java)',name) or name.lower() in ('main.py','main.cpp','main.c','main.java'):continue
  if re.match(r'(?i)(con|prn|aux|nul|com\d|lpt\d)\.',name):continue
  Path(d,name).write_text(f['code'],encoding='utf8')
cols='q,lang,code,result,t,input,round,elapsed_ms,bundle'
def backup(c):
 return dict(format='Practice-v1',runs=c.execute('select '+cols+' from runs order by rowid').fetchall(),prefs=c.execute('select k,v from prefs').fetchall())
def restore(c,b):
 if b['format']!='Practice-v1' or not isinstance(b['runs'],list) or not isinstance(b['prefs'],list):raise ValueError()
 for row in b['runs']:
  if len(row)!=9 or not all(isinstance(i,str) for i in row[:6]) or not isinstance(row[6],int):raise ValueError()
  if row[7] is not None and not isinstance(row[7],int):raise ValueError()
  if row[8]:
   bundle=json.loads(row[8])
   if bundle and not isinstance(bundle.get('files'),list):raise ValueError()
 for k,v in b['prefs']:
  if not isinstance(k,str) or k in ('__proto__','constructor'):raise ValueError()
  value=json.loads(v)
  if k=='workspace' and (not isinstance(value,dict) or not isinstance(value.get('mode'),int) or not isinstance(value.get('last'),list)):raise ValueError()
  if k=='activeExam' and value is not None and (not isinstance(value,dict) or not value.get('questions')):raise ValueError()
  if k=='examReports' and not isinstance(value,list):raise ValueError()
 previous=backup(c)
 path=home/('before-restore-'+str(time.time_ns())+'.json')
 path.write_text(json.dumps(previous),encoding='utf8')
 with c:
  c.execute('delete from runs')
  c.execute('delete from prefs')
  c.executemany('insert into runs('+cols+') values(?,?,?,?,?,?,?,?,?)',b['runs'])
  c.executemany('insert into prefs values(?,?)',b['prefs'])
 return dict(ok=True)

class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self,b,typ):
  self.send_response(200)
  self.send_header('Content-Type',typ+'; charset=utf-8')
  self.send_header('Cache-Control','no-store')
  self.send_header('X-Frame-Options','DENY')
  self.end_headers()
  self.wfile.write(b.encode())
 def do_GET(self):
  if self.path!='/' or self.headers.get('Host')!=host:return self.send_error(403)
  self.reply((root/'board.html').read_text(encoding='utf8').replace('TOKEN',token).replace('DATASET',json.dumps(catalog()).replace('<',r'\u003c')),'text/html')
 def do_POST(self):
  if self.headers.get('X-Key')!=token or self.headers.get('Origin')!='http://'+host:return self.send_error(403)
  x=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
  q=x['q']
  with sqlite3.connect(db) as c:
   if self.path=='/window':r=save_window_bounds(x.get('value'))
   elif self.path=='/welcome':r=not (home/'welcome.seen').exists()
   elif self.path=='/acknowledge':
    (home/'welcome.seen').write_text('1')
    r=True
   elif self.path=='/debug':r=debug(x)
   elif self.path=='/backup':r=backup(c)
   elif self.path=='/restore':
    try:r=restore(c,x['backup'])
    except Exception:r=dict(ok=False)
   elif self.path=='/stats':r=c.execute('select q,t,elapsed_ms,lang from runs').fetchall()
   elif self.path=='/banks':
    try:r=manage(x)
    except ValueError as e:r=dict(ok=False,error=str(e))
    except Exception:r=dict(ok=False,error='题库格式错误或无法保存，请检查文件')
   elif self.path=='/template':r=json.loads((root/'example-bank.json').read_text(encoding='utf8'))
   elif self.path=='/counts':r=dict(c.execute('select q,count(*) from runs group by q'))
   elif self.path=='/stop':
    job=jobs.get(x['job'])
    if job is not None:terminate_job(job)
    r=job is not None
   elif self.path=='/body':
    try:r=statement(q)
    except Exception:r='<p>题面加载失败，请检查导入的文件。</p>'
   elif self.path=='/history':r=c.execute('select t,lang,code,result,input,rowid,round,elapsed_ms,bundle from runs where q=? order by rowid desc',(q,)).fetchall()
   elif self.path=='/done':r=[a[0] for a in c.execute('select distinct q from runs where round=?',(x['round'],))]
   elif self.path=='/prefs':r={k:json.loads(v) for k,v in c.execute("select k,v from prefs where k not like 'draft:%'")}
   elif self.path=='/draft':r=draft_pref(c,x)
   elif self.path=='/update':r=check_update()
   elif self.path=='/set':
    c.execute('insert or replace into prefs values(?,?)',(x['key'],json.dumps(x['value'])))
    r=True
   elif self.path=='/delete':
    c.execute('delete from runs where rowid=? and q=?',(x['id'],q))
    r=True
   elif self.path=='/calendar':r=dict(c.execute('select substr(t,1,10),count(*) from runs group by substr(t,1,10)'))
   elif self.path in ['/run','/submit']:
    r,ms,cancelled=perform(x)
    if ms!=None:r=r.split('\n',1)[0]+' · '+('编译耗时' if r.startswith('编译') else '运行耗时')+' '+str(ms)+' ms'+r[len(r.split('\n',1)[0]):]
    if self.path=='/submit' and not cancelled:
     c.execute('insert into runs(q,lang,code,result,input,round,elapsed_ms,bundle) values(?,?,?,?,?,?,?,?)',(q,x['lang'],x['code'],r,x.get('stdin',''),x['round'],x.get('elapsedMs'),json.dumps(x.get('bundle'))))
     c.execute('delete from prefs where k=?',('draft:'+q,))
     c.commit()
    r=dict(text=r,cancelled=cancelled)
   else:return self.send_error(404)
  self.reply(json.dumps(r),'application/json')
def draft_pref(c,x):
 action=x.get('action')
 slug=str(x.get('slug') or x.get('q') or '').strip()
 if not re.fullmatch(r'[\w:.-]{1,300}',slug):raise ValueError('题目标识无效')
 key='draft:'+slug
 if action=='get':
  row=c.execute('select v from prefs where k=?',(key,)).fetchone()
  return json.loads(row[0]) if row else None
 if action=='delete':
  c.execute('delete from prefs where k=?',(key,));c.commit();return True
 if action!='set':raise ValueError('草稿操作无效')
 value=x.get('value')
 if not isinstance(value,dict):raise ValueError('草稿格式错误')
 value={k:value.get(k) for k in ('code','language','bundle','stdin','mode','savedAt')}
 value['slug']=slug
 value['savedAt']=int(time.time()*1000)
 payload=json.dumps(value,ensure_ascii=False)
 if len(payload.encode('utf8'))>5*1024*1024:raise ValueError('草稿过大')
 c.execute('insert or replace into prefs values(?,?)',(key,payload));c.commit();return True

def _version_key(value):
 match=re.search(r'(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?',str(value or ''))
 if not match:return None
 major,minor,patch=map(int,match.group(1,2,3))
 return (major,minor,patch,0 if match.group(4) else 1,match.group(4) or '')

def check_update():
 result=dict(available=False,currentVersion=APP_VERSION)
 try:
  request=urllib.request.Request('https://api.github.com/repos/Covy-1/AlgoBoard/releases/latest',headers={'Accept':'application/vnd.github+json','User-Agent':'Covy/'+APP_VERSION})
  with urllib.request.urlopen(request,timeout=5) as response:
   release=json.loads(response.read().decode('utf8'))
  if release.get('draft') or release.get('prerelease'):return result
  tag=release.get('tag_name','')
  latest=_version_key(tag);current=_version_key(APP_VERSION)
  if not latest or not current or latest<=current:return result
  asset=next((a for a in release.get('assets',[]) if a.get('name')=='Covy-Setup-x64.exe'),None)
  if not asset:return result
  result.update(available=True,version=tag.lstrip('vV'),releaseUrl=release.get('html_url',''),downloadUrl=asset.get('browser_download_url',''),notes=(release.get('body') or '')[:1200])
 except Exception:
  pass
 return result

def _work_areas():
 import ctypes
 from ctypes import wintypes
 areas=[]
 try:
  class MONITORINFO(ctypes.Structure):
   _fields_=[('cbSize',wintypes.DWORD),('rcMonitor',wintypes.RECT),('rcWork',wintypes.RECT),('dwFlags',wintypes.DWORD)]
  callback_type=ctypes.WINFUNCTYPE(ctypes.c_bool,wintypes.HMONITOR,wintypes.HDC,ctypes.POINTER(wintypes.RECT),wintypes.LPARAM)
  def collect(monitor,dc,rect,data):
   info=MONITORINFO()
   info.cbSize=ctypes.sizeof(info)
   if ctypes.windll.user32.GetMonitorInfoW(monitor,ctypes.byref(info)):
    r=info.rcWork
    areas.append(dict(left=int(r.left),top=int(r.top),right=int(r.right),bottom=int(r.bottom)))
   return True
  callback=callback_type(collect)
  ctypes.windll.user32.EnumDisplayMonitors(None,None,callback,0)
 except Exception:
  pass
 if not areas:
  try:
   import ctypes
   from ctypes import wintypes
   r=wintypes.RECT()
   if ctypes.windll.user32.SystemParametersInfoW(0x0030,0,ctypes.byref(r),0):
    areas.append(dict(left=int(r.left),top=int(r.top),right=int(r.right),bottom=int(r.bottom)))
  except Exception:
   pass
 if not areas:
  areas.append(dict(left=0,top=0,right=1920,bottom=1040))
 return areas

def default_window_bounds():
 area=max(_work_areas(),key=lambda a:(a['right']-a['left'])*(a['bottom']-a['top']))
 avail_w=max(800,area['right']-area['left']);avail_h=max(600,area['bottom']-area['top'])
 width=min(avail_w,max(1100,int(avail_w*0.90)))
 height=min(avail_h,max(720,int(avail_h*0.90)))
 return dict(x=area['left']+(avail_w-width)//2,y=area['top']+(avail_h-height)//2,width=width,height=height,maximized=False,restore=None)

def _window_size(value):
 try:
  result={k:int(round(float(value[k]))) for k in ('x','y','width','height')}
 except Exception:
  return None
 if not (640<=result['width']<=10000 and 480<=result['height']<=10000):return None
 if not (-30000<=result['x']<=30000 and -30000<=result['y']<=30000):return None
 return result

def _window_visible(bounds):
 for area in _work_areas():
  overlap_x=min(bounds['x']+bounds['width'],area['right'])-max(bounds['x'],area['left'])
  overlap_y=min(bounds['y']+bounds['height'],area['bottom'])-max(bounds['y'],area['top'])
  if overlap_x>=80 and overlap_y>=40:return True
 return False

def saved_window_bounds():
 try:
  with sqlite3.connect(db) as con:
   row=con.execute("select v from prefs where k='windowBounds'").fetchone()
  if not row:return None
  state=json.loads(row[0])
  if not isinstance(state,dict):return None
  maximized=bool(state.get('maximized'))
  restore=_window_size(state.get('restore')) if maximized else None
  current=_window_size(state)
  if not current:return None
  if not _window_visible(current):
   current=default_window_bounds();maximized=False
  return dict(current,maximized=maximized,restore=restore)
 except Exception:
  return None

def save_window_bounds(value):
 try:
  current=_window_size(value)
  if not current:return False
  maximized=bool(value.get('maximized'))
  restore=_window_size(value.get('restore')) or current
  state=dict(current,maximized=maximized,restore=restore)
  with sqlite3.connect(db) as con:
   con.execute("insert or replace into prefs values('windowBounds',?)",(json.dumps(state),))
  return True
 except Exception:
  return False

def launch_window_args():
 state=saved_window_bounds() or default_window_bounds()
 geometry=state.get('restore') or state if state.get('maximized') else state
 args=['--window-position=%d,%d'%(geometry['x'],geometry['y']),'--window-size=%d,%d'%(geometry['width'],geometry['height'])]
 if state.get('maximized'):args.append('--start-maximized')
 return args

def open_server():
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
 server.daemon_threads=True
 return server

if __name__=='__main__':
 server=open_server()
 host='127.0.0.1:'+str(server.server_port)
 import threading
 edge=next((Path(os.environ[k])/'Microsoft/Edge/Application/msedge.exe' for k in ['ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'] if k in os.environ and (Path(os.environ[k])/'Microsoft/Edge/Application/msedge.exe').exists()),None)
 if not edge:
  threading.Thread(target=server.serve_forever,daemon=True).start()
  webbrowser.open('http://'+host)
  threading.Event().wait()
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  sp.run([str(edge),'--app=http://'+host,'--no-first-run','--disable-background-mode','--disable-sync','--proxy-bypass-list=127.0.0.1;localhost;[::1]','--user-data-dir='+str(appdata/'Edge')]+launch_window_args())
 finally:
  server.shutdown()

