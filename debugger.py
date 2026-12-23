import sys,json,io,traceback,reprlib
inp,send=sys.stdin,sys.stdout
opts=json.loads(inp.readline())
sys.stdin=io.StringIO(opts['stdin'])
sys.stdout=sys.stderr=output=io.StringIO()
def report(**info):
 print(json.dumps(dict(info,output=output.getvalue()[-16000:])),file=send,flush=True)
def trace(f,event,arg):
 global opts
 if f.f_code.co_filename!='main.py':return None
 if event=='line' and (opts.get('step') or f.f_lineno in opts['points']):
  local={}
  for k,v in list(f.f_locals.items())[:100]:
   if not k.startswith('__'):
    try:local[k]=reprlib.repr(v)
    except Exception:local[k]='?'
  report(line=f.f_lineno,scope=f.f_code.co_name,variables=local)
  opts=json.loads(inp.readline())
 return trace
try:
 code=compile(opts['code'],'main.py','exec')
 sys.path.insert(0,'.')
 sys.settrace(trace)
 exec(code,{'__name__':'__main__','__file__':'main.py'})
except BaseException:
 traceback.print_exc()
finally:
 sys.settrace(None)
 report()
