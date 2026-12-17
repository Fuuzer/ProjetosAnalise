"""Recalcula de forma independente (Python) as fórmulas SUMIFS / XLOOKUP / =célula do painel e compara com o valor
calculado pelo LibreOffice.  uso: painel_indep.py <frame_dir> <xlsm_recalculado> <coop>"""
import sys,re,zipfile,collections,json
sys.path.insert(0,'/home/user/ProjetosAnalise/skills/frame-liquidez-mensal/scripts')
from frame_lib import *
import xl
B,X,COOP=sys.argv[1],sys.argv[2],sys.argv[3]
P='Aux painel liquidez'
# valores calculados pelo LO
import openpyxl
wb=openpyxl.load_workbook(X,read_only=True,data_only=True,keep_vba=False)
lo={}
for row in wb[P].iter_rows(min_row=1,max_row=400):
    for c in row:
        if c.value is not None: lo[c.coordinate]=c.value
F=xl.load(B,P,'A1:BZ400')
cache={}
def coluna(sheet,col):
    k=(sheet,col)
    if k not in cache:
        d=load_rows(B,sheet,f'{col}1:{col}40000'); cache[k]={r:v.get(col) for r,v in d.items()}
    return cache[k]
def args(s):
    out=[];depth=0;q=False;cur=''
    for ch in s:
        if ch=="'" : q=not q
        if not q and ch=='(': depth+=1
        if not q and ch==')': depth-=1
        if ch==',' and depth==0 and not q: out.append(cur);cur=''
        else: cur+=ch
    out.append(cur); return [a.strip() for a in out]
RNG=re.compile(r"^(?:'((?:[^']|'')+)'|([^'!]+))!\$?([A-Z]+):\$?([A-Z]+)$")
CEL=re.compile(r"^(?:(?:'((?:[^']|'')+)'|([^'!]+))!)?\$?([A-Z]+)\$?(\d+)$")
def rng(a):
    m=RNG.match(a); 
    if not m: raise ValueError(a)
    return (m.group(1) or m.group(2)).replace("''","'"), m.group(3)
def val(a):
    if a.startswith('"'): return a.strip('"')
    try: return float(a)
    except ValueError: pass
    m=CEL.match(a)
    if not m: raise ValueError(a)
    sh=(m.group(1) or m.group(2) or P).replace("''","'")
    if sh!=P: raise ValueError(a)
    ad=f'{m.group(3)}{m.group(4)}'
    if ad=='B2': return COOP
    return lo.get(ad, F.get(ad,(None,None))[1])
def eq(a,b):
    if a is None or b is None: return False
    try: return abs(float(a)-float(b))<1e-9
    except (TypeError,ValueError): return str(a).strip().lower()==str(b).strip().lower()
def sumifs(a):
    s,c=rng(a[0]); soma=coluna(s,c); crit=[(rng(a[i]),val(a[i+1])) for i in range(1,len(a),2)]
    cols=[(coluna(*r),v) for r,v in crit]; t=0.0
    for r,v in soma.items():
        if all(eq(cc.get(r),vv) for cc,vv in cols): t+=cellnum(v)
    return t
def xlookup(a):
    k=val(a[0]); la=coluna(*rng(a[1])); ra=coluna(*rng(a[2]))
    for r in sorted(la):
        if eq(la[r],k): return cellnum(ra.get(r))
    return None
res=collections.Counter(); difs=[]; feitos=0
for ad,(f,v,t) in F.items():
    if not f: continue
    f=f.lstrip('=')
    m=re.match(r'^(SUMIFS|_xlfn\.XLOOKUP)\((.*)\)(\*100)?$',f)
    if not m: res['outras fórmulas (não recalculadas aqui)']+=1; continue
    try:
        a=args(m.group(2)); py=sumifs(a) if m.group(1)=='SUMIFS' else xlookup(a)
        if py is not None and m.group(3): py*=100
    except ValueError as e: res['não suportada']+=1; continue
    lv=lo.get(ad); feitos+=1
    if m.group(1)!='SUMIFS' and (lv is None or isinstance(lv,str)):
        res['XLOOKUP (LO não calcula): valor Python']+=1; continue
    lvn=cellnum(lv) if not isinstance(lv,str) else None
    if lvn is not None and py is not None and abs(lvn-py)<=max(0.01,1e-7*abs(py)): res['igual']+=1
    else: res['DIFERENTE']+=1; difs.append((ad,f[:120],lv,py))
print(COOP,dict(res))
for d in difs[:15]: print('   ',d)
json.dump({'coop':COOP,'res':dict(res),'difs':difs},open(X+'.indep.json','w'),ensure_ascii=False,default=str)
