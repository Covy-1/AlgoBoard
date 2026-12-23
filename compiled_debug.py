import json,sys,subprocess as sp,os,re,base64
from pathlib import Path
x=json.loads(input())
lang=x['lang']
Path('input').write_text(x['stdin'],encoding='utf8')
def report(line=None,scope='',variables=None,error=''):
 global x
 out=Path('result')
 text=out.read_bytes()[-16000:].decode('utf8','replace') if out.exists() else ''
 print(json.dumps(dict(line=line,scope=scope,variables=variables,output=text+error)),flush=True)
 if line:x=json.loads(input())
def compile_cmd(cmd):
 r=sp.run(cmd,capture_output=True,creationflags=sp.CREATE_NO_WINDOW)
 if r.returncode:
  report(error='编译失败\n'+(r.stdout+r.stderr).decode('utf8','replace')[:8000]);sys.exit()
def launch(cmd):
 return sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,text=True,encoding='utf8',errors='replace',creationflags=sp.CREATE_NO_WINDOW)
def java():
 Path('Main.java').write_text(x['code'],encoding='utf8')
 compile_cmd([str(Path(__file__).resolve().parent/'jdk/bin/javac.exe'),'-J-Dfile.encoding=UTF-8','-cp','.','-sourcepath','.','-encoding','UTF-8','-g','Main.java',*[a.name for a in Path('.').glob('*.java') if a.name!='Main.java' and not re.search(r'\bclass\s+Main\b',a.read_text(encoding='utf8'))]])
 p=launch([str(Path(__file__).resolve().parent/'jdk/bin/java.exe'),'-Dfile.encoding=UTF-8','-cp',str(Path(__file__).parent),'BoardJDI'])
 while True:
  p.stdin.write(('*' if x['step'] else ','+','.join(map(str,x['points']))+',')+'\n');p.stdin.flush()
  variables={};error=''
  for row in p.stdout:
   if row.startswith('L '):_,n,scope=row.strip().split(' ')
   elif row.startswith('V '):
    _,k,v=row.rstrip('\n').split(' ',2);variables[k]=base64.b64decode(v).decode()
   elif row.strip()=='READY':break
   else:error+=row
  else:report(error=error);return
  report(int(n),scope,variables)
def native():
 path=Path(__file__).resolve().parent/'w64devkit'/'bin'
 os.environ['PATH']=str(path)+';'+os.environ['PATH']
 os.environ['LANG']='C'
 cpp=lang=='C++'
 name='main.cpp' if cpp else 'main.c'
 Path(name).write_text(x['code'],encoding='utf8')
 Path('io.h').write_text('#include <stdio.h>\n__attribute__((constructor)) static void board_io(void){freopen("input","r",stdin);freopen("result","w",stdout);setbuf(stdout,NULL);freopen("errors","w",stderr);}\n')
 compile_cmd([str(path/('g++.exe' if cpp else 'gcc.exe')),'-g','-O0','-static','-std=gnu++17' if cpp else '-std=c17','-include','io.h',name,'-o','main.exe'])
 p=launch([str(path/'gdb.exe'),'-nx','-q','main.exe'])
 def cmd(c):
  p.stdin.write(c+'\necho __BOARD_END__\\n\n');p.stdin.flush()
  text=''
  for row in p.stdout:
   if '__BOARD_END__' in row:return text.replace('(gdb) ','')
   text+=row
  raise RuntimeError(text)
 cmd('set confirm off\nset pagination off\nset print elements 30\nset print repeats 4\nset print pretty off')
 first=True
 while True:
  cmd('delete breakpoints')
  for n in x['points']:cmd('break '+name+':'+str(int(n)))
  if first and x['step']:cmd('tbreak main')
  status=cmd('run' if first else ('next' if x['step'] else 'continue'))
  first=False
  if 'exited' in status or 'signal' in status or 'terminated' in status:
   report(error=('' if 'exited normally' in status else status[-1500:])+(Path('errors').read_text(errors='replace') if Path('errors').exists() else ''));return
  frame=cmd('frame')
  m=re.search(r'main\.(?:cpp|c):(\d+)',frame)
  if not m:
   if 'No stack' in frame:report(error=status);return
   x['step']=False;continue
  local={}
  for row in cmd('info locals\ninfo args').splitlines():
   if ' = ' in row:
    k,v=row.split(' = ',1);local[k]=v[:300]
  report(int(m[1]),frame.split(' (')[0].replace('#0','').strip(),local)
try:
 if lang=='Java':java()
 else:native()
except Exception as e:report(error=str(e))
