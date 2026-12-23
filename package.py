from pathlib import Path
import shutil,sys,subprocess,os
src=Path(__file__).resolve().parent
payload=Path(sys.argv[1]).resolve()
assert payload.name=='payload' and (payload/'jdk/bin/javac.exe').exists()
for n in ['desktop.py','compiled_debug.py','debugger.py','board.html','example-bank.json','logo.svg','README.md','BUILD.md','CodeMirror-LICENSE.txt','THIRD_PARTY.md']:
 shutil.copyfile(src/n,payload/n)
for n in ['logo.ico','setup.nsi']:shutil.copyfile(src/n,payload.parent/n)
paths=list(payload.rglob('*'))
assert all(f.name not in ('userdata','offline.json','data.json','records.db','__pycache__') and f.suffix!='.db' for f in paths)
with (payload.parent/'uninstall.nsh').open('w',encoding='utf-8-sig') as out:
 for f in sorted(paths,key=lambda f:-len(f.parts)):
  rel=str(f.relative_to(payload)).replace('$','$$')
  out.write(('RMDir' if f.is_dir() else 'Delete')+' "$INSTDIR\\'+rel+'"\n')
subprocess.run([str(Path(sys.argv[2]).resolve()),'/V2','setup.nsi'],cwd=payload.parent,check=True)
