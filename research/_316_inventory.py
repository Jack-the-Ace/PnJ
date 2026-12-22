# 316. 자료는 옮기지 않고 상대경로 지문으로 파일별 묶음을 찾는다. 개인정보·검수·키 열람 금지.
from pathlib import Path
import os,csv,json,sys,re,hashlib,zipfile,tarfile,collections,stat
from research._186_corpus import external_root
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'.verification/second-01/inventory'
def key(s):return hashlib.sha256(s.encode()).hexdigest()
def family(n,local):
 p=n.split('/')
 if not local:return p[0]
 if len(p)>1 and p[0]=='external':return '/'.join(p[:3 if p[1]=='phase11-plus' else 2])
 if p[0]in ['processed','cache','models']:return '/'.join(p[:2])
 return n if p[0]=='pnj' else p[0]
def run():
 seen=set();errors=collections.Counter();groups=collections.defaultdict(collections.Counter)
 roots=[ROOT/'data',Path.home()/'Desktop/PnJ_DataSets',external_root()]
 with (out/'files.csv').open('x',encoding='utf-8-sig',newline='') as f,(out/'archives.csv').open('x',encoding='utf-8-sig',newline='')as g:
  w=csv.writer(f);w.writerow(['root','source','pathSHA','type','bytes','sha','result']);ar=csv.writer(g);ar.writerow(['archive','memberSHA','ext','bytes','status'])
  for root in roots:
   if root not in roots[:2] and root.resolve() not in [r.resolve()for r in roots[:2]]:continue
   local=root==roots[0]; stack=[root]
   while stack:
    d=stack.pop()
    try:
     st=d.lstat()
     if st.st_file_attributes&1024:errors['link']+=1;continue
     inode=(st.st_dev,st.st_ino)
     if inode in seen:continue
     seen.add(inode);files=list(os.scandir(d))
    except OSError:errors['dir']+=1;continue
    for e in files:
     p=Path(e.path);n=p.relative_to(root).as_posix();h=key(n);ext=p.suffix.lower();name=family(n,local)
     try:
      s=e.stat(follow_symlinks=False)
      if s.st_file_attributes&1024:errors['link']+=1;continue
      if stat.S_ISDIR(s.st_mode):stack.append(p);continue
     except OSError:errors['stat']+=1;continue
     c=groups[name];c['files']+=1;c['bytes']+=s.st_size;digest='';r='metadata'
     protected=re.search(r'(?i)sqlite|\.db\b|secret|session_token|\.env|password|credential|api.?key|review/|blind|human|seal|private|NOTE|zz',n)
     try:
      if protected:r='protected'
      elif ext in ('.zip','.jar','.docx','.xlsx','.pptx','.hwpx','.tar','.tgz','.gz','.7z','.rar','.xz','.bz2') or not ext and zipfile.is_zipfile(p):
       if zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as z:
         for i in z.infolist():
          status='encrypted' if i.flag_bits&1 else 'listed'
          if status!='listed':errors[status]+=1
          ar.writerow([h,key(i.filename),Path(i.filename).suffix[:16],i.file_size,status]);c['members']+=1
        r='zip-list'
       elif tarfile.is_tarfile(p):
        with tarfile.open(p) as z:
         for i in z:ar.writerow([h,key(i.name),Path(i.name).suffix[:16],i.size,'listed']);c['members']+=1
        r='tar-list'
       else:r='unsupported' if ext not in ('.zip','.jar')else 'damaged';errors[r]+=1
      elif local and n.startswith(('models/','pnj/')) and ext not in ('.db','.sqlite3'):
       with p.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
       r='hash'
      if not ext:c['extensionless']+=1
     except Exception as exc:r=type(exc).__name__;errors[r]+=1
     c[r]+=1;w.writerow(['project' if local else 'desktop',name,h,ext,s.st_size,digest,r])
 (out/'inventory.json').write_text(json.dumps(dict(groups=groups,errors=errors),ensure_ascii=False,indent=1),encoding='utf8')
 print(len(groups),sum(g['files'] for g in groups.values()),errors)
if __name__=='__main__':run()

