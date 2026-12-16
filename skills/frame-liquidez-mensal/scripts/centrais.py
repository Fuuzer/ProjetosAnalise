import sys,collections
sys.path.insert(0,'/home/user/ProjetosAnalise/skills/frame-liquidez-mensal/scripts')
from frame_lib import *
MAP={'1000':('01','02','03','04','05','06','26'),'2000':('20','21','22','23'),'7000':('07','30','45'),'8000':('08',),'9000':('09','39')}
def central_of(code):
    for c,ps in MAP.items():
        if code[:2] in ps: return c
SPECS={'Poupança - Liquidez':('K_Poupança','B','D',4),'LCA - Liquidez':('K_LCA','B','C',4),'TRANSFER COOPS':('K_TRANSFER','B','C',5),'Precificação':(None,'B','C',10)}
def analisa(B,aba,meses):
    ks,ce,cd,r0=SPECS[aba]
    H,_=source_headers(B,aba); inv={v:k for k,v in H.items()}
    last=max(inv[m] for m in meses if m in inv)
    D=load_rows(B,aba,f'A1:{last}3000'); K=load_rows(B,ks,'A1:F3000') if ks else D
    out={}
    for m in meses:
        if m not in inv: continue
        col=inv[m]; cen={}; soma=collections.defaultdict(float)
        for r,d in D.items():
            if r<r0: continue
            b=str(K.get(r,{}).get(ce) or ''); desc=K.get(r,{}).get(cd)
            v=cellnum(d.get(col))
            if b[:4] in MAP and not b[4:5].isdigit(): cen[(b[:4],desc)]=(r,v,d.get(col))
            elif is_coop(b) and central_of(b[:4]): soma[(central_of(b[:4]),desc)]+=v
        out[m]=(cen,soma,col)
    return out
if __name__=='__main__':
    B=sys.argv[1]
    for aba in SPECS:
        res=analisa(B,aba,[2026*12+8,2026*12+9,2026*12+10])
        for m,(cen,soma,col) in res.items():
            ok=sum(1 for k,(r,v,_) in cen.items() if abs(v-soma.get(k,0))<=max(0.01,1e-6*abs(v)))
            vazio=sum(1 for k,(r,v,raw) in cen.items() if raw in (None,'') )
            nz=sum(1 for k,(r,v,_) in cen.items() if v)
            print(f"{aba:22} {ym2str(m)} col {col}: centrais linhas {len(cen)}, = soma coops {ok}, não-zero {nz}, vazias {vazio}")
