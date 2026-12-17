import sys,os,re,shutil,zipfile
src,coop,dst=sys.argv[1],sys.argv[2],sys.argv[3]
tmp=dst+'.d'; shutil.rmtree(tmp,ignore_errors=True); shutil.copytree(src,tmp)
p=os.path.join(tmp,'xl/worksheets/sheet2.xml'); x=open(p,encoding='utf8').read()
x,n=re.subn(r'<c r="C4"([^>]*?)(?: t="[^"]*")?(?:/>|>.*?</c>)',lambda m:f'<c r="C4"{re.sub(r" t=\"[^\"]*\"","",m.group(1))} t="inlineStr"><is><t>{coop}</t></is></c>',x,count=1)
assert n==1; open(p,'w',encoding='utf8').write(x)
files=sorted((os.path.relpath(os.path.join(r,f),tmp) for r,_,fs in os.walk(tmp) for f in fs),key=lambda f:(f!='[Content_Types].xml',f))
with zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as z:
    for f in files: z.write(os.path.join(tmp,f),f)
shutil.rmtree(tmp); print('ok',dst)
