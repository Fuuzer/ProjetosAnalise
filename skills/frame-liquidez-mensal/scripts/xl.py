import re, sys, os
from lxml import etree
from openpyxl.formula.translate import Translator
from openpyxl.utils import range_boundaries, get_column_letter, column_index_from_string
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
_ss=None
def sst(base):
    global _ss
    if _ss is None:
        _ss=[]
        for ev,el in etree.iterparse(os.path.join(base,'xl/sharedStrings.xml'),tag=NS+'si'):
            _ss.append(''.join(el.itertext())); el.clear()
    return _ss
def sheetmap(base):
    wb=open(os.path.join(base,'xl/workbook.xml'),encoding='utf8').read()
    rels=open(os.path.join(base,'xl/_rels/workbook.xml.rels'),encoding='utf8').read()
    rmap={}
    for r in re.findall(r'<Relationship [^>]*/>',rels):
        rmap[re.search(r'Id="([^"]+)"',r).group(1)]=re.search(r'Target="([^"]+)"',r).group(1)
    out={}
    for m in re.finditer(r'<sheet [^>]*/>',wb):
        s=m.group(0)
        import html
        out[html.unescape(re.search(r'name="([^"]+)"',s).group(1))]=os.path.join(base,'xl',rmap[re.search(r'r:id="([^"]+)"',s).group(1)].lstrip('/').replace('xl/',''))
    return out
def load(base,sheet,rng=None):
    """returns dict addr->(formula,value,type)"""
    path=sheetmap(base)[sheet]
    ss=sst(base)
    if rng:
        c1,r1,c2,r2=range_boundaries(rng)
    shared={}
    cells={}
    for ev,el in etree.iterparse(path,tag=NS+'c'):
        a=el.get('r'); t=el.get('t')
        f=el.find(NS+'f'); v=el.find(NS+'v')
        form=None
        if f is not None:
            if f.get('t')=='shared':
                si=f.get('si')
                if f.text:
                    shared[si]=(a,'='+f.text); form='='+f.text
                else:
                    o,ft=shared[si]; form=Translator(ft,origin=o).translate_formula(a)
            elif f.text: form='='+f.text
            elif f.get('t')=='array': form='{array}'
        val=v.text if v is not None else None
        if t=='s' and val is not None: val=ss[int(val)]
        elif t=='inlineStr': val=''.join(el.itertext())
        keep=True
        if rng:
            m=re.match(r'([A-Z]+)(\d+)',a); c=column_index_from_string(m.group(1)); r=int(m.group(2))
            keep = c1<=c<=c2 and r1<=r<=r2
        if keep: cells[a]=(form,val,t)
        el.clear()
    return cells
