import sys,collections
sys.path.insert(0,'/home/user/ProjetosAnalise/skills/frame-liquidez-mensal/scripts')
from frame_lib import *
B=sys.argv[1]
SP=[('Poupança - Liquidez','K_Poupança','B','D',4),('TRANSFER COOPS','K_TRANSFER','B','C',5),('LCA - Liquidez','K_LCA','B','C',4),('Precificação',None,'B','C',10)]
M=[2026*12+m for m in (7,8,9,10)]
for aba,ks,ec,dc,r0 in SP:
    H,_=source_headers(B,aba); inv={v:k for k,v in H.items()}
    D=load_rows(B,aba,f'A1:{inv[M[-1]]}40000'); K=load_rows(B,ks,'A1:F40000') if ks else D
    ct={}; s=collections.defaultdict(lambda:collections.defaultdict(float))
    for r in K:
        if r<r0: continue
        b=str(K[r].get(ec) or ''); ds=K[r].get(dc)
        for m in M:
            v=cellnum(D.get(r,{}).get(inv[m]))
            if b.startswith('Cooperativa Total'): ct.setdefault(ds,{})[m]=(r,v)
            elif is_coop(b): s[ds][m]+=v
    print('==',aba,'| linhas Cooperativa Total:',len(ct))
    for ds,mm in ct.items():
        st=['=' if abs(mm[m][1]-s[ds][m])<=max(0.5,1e-6*abs(s[ds][m])) else ('0!' if mm[m][1]==0 and s[ds][m] else 'x') for m in M]
        if any(x!='=' for x in st): print(f'   linha {mm[M[0]][0]:5} {str(ds)[:38]:38} ago/set/out/nov {st}  CT nov {mm[M[-1]][1]/1e6:9.2f} | soma coops nov {s[ds][M[-1]]/1e6:9.2f}')
