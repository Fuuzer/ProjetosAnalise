import re
from lxml import etree
from openpyxl.utils import column_index_from_string as ci, get_column_letter as gl
NS='http://schemas.openxmlformats.org/spreadsheetml/2006/main'; N='{%s}'%NS
def split(a):
    m=re.match(r'([A-Z]+)(\d+)$',a); return m.group(1),int(m.group(2))
class Sheet:
    def __init__(self,path):
        self.path=path
        self.tree=etree.parse(path, etree.XMLParser(huge_tree=True, remove_blank_text=False))
        self.sd=self.tree.getroot().find(N+'sheetData')
        self.rows={int(r.get('r')):r for r in self.sd.findall(N+'row')}
        self.touched=set(); self.replaced_si=set()
    def row(self,r):
        if r in self.rows: return self.rows[r]
        new=etree.Element(N+'row'); new.set('r',str(r))
        later=[k for k in self.rows if k>r]
        if later: self.rows[min(later)].addprevious(new)
        else: self.sd.append(new)
        self.rows[r]=new; return new
    def cell(self,a,create=True):
        col,r=split(a); row=self.row(r)
        for c in row.findall(N+'c'):
            if c.get('r')==a: return c
        if not create: return None
        new=etree.Element(N+'c'); new.set('r',a)
        after=[c for c in row.findall(N+'c') if ci(split(c.get('r'))[0])>ci(col)]
        if after: after[0].addprevious(new)
        else: row.append(new)
        sp=row.get('spans')
        if sp:
            lo,hi=map(int,sp.split(':')); row.set('spans',f'{min(lo,ci(col))}:{max(hi,ci(col))}')
        return new
    def _clear(self,c):
        f=c.find(N+'f')
        if f is not None and f.get('t')=='shared' and f.get('ref'): self.replaced_si.add(f.get('si'))
        for ch in list(c): c.remove(ch)
        if 't' in c.attrib: del c.attrib['t']
    def set_formula(self,a,formula,value=None,style=None):
        c=self.cell(a); self._clear(c)
        if style is not None: c.set('s',str(style))
        f=etree.SubElement(c,N+'f'); f.text=formula.lstrip('=')
        if value is None: pass
        elif isinstance(value,str):
            c.set('t','str'); v=etree.SubElement(c,N+'v'); v.text=value
        elif isinstance(value,bool):
            c.set('t','b'); v=etree.SubElement(c,N+'v'); v.text='1' if value else '0'
        else:
            v=etree.SubElement(c,N+'v'); v.text=repr(float(value)) if not float(value).is_integer() else str(int(value))
        self.touched.add(a)
    def set_cached(self,a,value):
        c=self.cell(a,create=False); assert c is not None and c.find(N+'f') is not None, a
        for v in c.findall(N+'v'): c.remove(v)
        if 't' in c.attrib: del c.attrib['t']
        if isinstance(value,str): c.set('t','str')
        v=etree.SubElement(c,N+'v'); v.text=value if isinstance(value,str) else repr(float(value))
    def set_inline(self,a,text):
        c=self.cell(a); self._clear(c); c.set('t','inlineStr')
        is_=etree.SubElement(c,N+'is'); t=etree.SubElement(is_,N+'t'); t.text=text; self.touched.add(a)
    def clear(self,a):
        c=self.cell(a,create=False)
        if c is not None: self._clear(c); self.touched.add(a)
    def get_style(self,a):
        c=self.cell(a,create=False); return c.get('s') if c is not None else None
    def check_shared(self):
        bad=[]
        for c in self.sd.iter(N+'c'):
            f=c.find(N+'f')
            if f is not None and f.get('t')=='shared' and f.get('si') in self.replaced_si and c.get('r') not in self.touched:
                bad.append(c.get('r'))
        assert not bad, f'shared formula órfã em {self.path}: {bad[:10]}'
    def set_dimension(self,ref):
        d=self.tree.getroot().find(N+'dimension'); d.set('ref',ref)
    def save(self):
        self.check_shared()
        self.tree.write(self.path, xml_declaration=True, encoding='UTF-8', standalone=True)

def load_sst_index(path):
    idx={}
    for i,(ev,el) in enumerate(etree.iterparse(path,tag=N+'si')):
        idx.setdefault(''.join(el.itertext()),i); el.clear()
    return idx

def _set_value(self,a,v,sst=None,style=None):
    c=self.cell(a); self._clear(c)
    if style is not None: c.set('s',str(style))
    if v is None: self.touched.add(a); return
    if isinstance(v,str):
        if sst is not None and v in sst:
            c.set('t','s'); x=etree.SubElement(c,N+'v'); x.text=str(sst[v])
        else:
            c.set('t','inlineStr'); is_=etree.SubElement(c,N+'is'); t=etree.SubElement(is_,N+'t'); t.text=v
    else:
        x=etree.SubElement(c,N+'v'); f=float(v); x.text=str(int(f)) if f.is_integer() else repr(f)
    self.touched.add(a)
Sheet.set_value=_set_value

def rewrite_sheet(sh, rows, sst=None, start_row=1, ncols=None):
    """grava rows (lista de listas) a partir de start_row na coluna A; apaga o que sobrar abaixo/à direita."""
    ncols = ncols or max(len(r) for r in rows)
    last = start_row + len(rows) - 1
    for i,row in enumerate(rows):
        for j in range(ncols):
            v = row[j] if j < len(row) else None
            a = f'{gl(j+1)}{start_row+i}'
            if v is None:
                c = sh.cell(a, create=False)
                if c is not None: sh.clear(a)
            else:
                sh.set_value(a, v, sst=sst)
    # limpa linhas antigas abaixo
    for r, rowel in list(sh.rows.items()):
        if r > last:
            for c in list(rowel.findall(N+'c')):
                rowel.remove(c)
    sh.set_dimension(f'A1:{gl(ncols)}{last}')
