"""Adapta o Frame ao formato em que o Smart View devolve as abas (grade pura: membros nas primeiras
colunas e meses em seguida), sem quebrar o painel.

uso: python adaptar_ao_retrieve.py <frame_atualizado_dir> <frame_referencia_dir> [--instrucoes]

<frame_atualizado_dir>: Frame em que as abas de dados já estão no formato do retrieve (é editado no lugar).
<frame_referencia_dir>: Frame no layout antigo (chaves A..F + meses), de onde saem as chaves e as fórmulas do painel.

O que faz:
  1. cria uma aba oculta de chaves por base (K_...), com as colunas-chave antigas (código da coop, cooperativa,
     conta...) NAS MESMAS LINHAS da aba de dados. O retrieve não mexe nelas;
  2. reescreve as fórmulas do painel: cooperativa/conta procuradas na aba K_, valor do mês lido na aba de dados,
     na coluna do mesmo mês (achada pelo cabeçalho de ano/mês);
  3. completa as abas que vieram sem números (ex.: Transfer bloqueado) com os valores do Frame de referência.
"""
import sys, os, re, html, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *

BASES = [  # aba, nome curto da aba de chaves, 1a linha de dado
    ('Balanço_25-26', 'K_Balanço_25-26', 4), ('DSP_25-26', 'K_DSP_25-26', 4), ('DSP COOPS', 'K_DSP COOPS', 5),
    ('Recursos Corporativos_26', 'K_RecCorp_26', 4), ('Recursos Corporativos 2_2026', 'K_RecCorp2_2026', 4),
    ('IL - Liquidez', 'K_IL', 4), ('Taxa média LCA_novo', 'K_TaxaLCA', 4),
    ('Poupança - Liquidez', 'K_Poupança', 4), ('LCA - Liquidez', 'K_LCA', 4), ('TRANSFER COOPS', 'K_TRANSFER', 5),
]
NS = ('xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
esc = lambda s: html.escape(str(s), quote=False)


def sheet_xml(rows, widths=None):
    """rows: {linha: {col: texto}} -> XML de planilha só com texto"""
    out = []
    for r in sorted(rows):
        cs = ''.join(f'<c r="{c}{r}" t="inlineStr"><is><t xml:space="preserve">{esc(v)}</t></is></c>'
                     for c, v in sorted(rows[r].items(), key=lambda kv: CI(kv[0])) if v not in (None, ''))
        if cs: out.append(f'<row r="{r}">{cs}</row>')
    cols = ''
    if widths: cols = '<cols>' + ''.join(f'<col min="{CI(c)}" max="{CI(c)}" width="{w}" customWidth="1"/>' for c, w in widths.items()) + '</cols>'
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet {NS}>{cols}<sheetData>{"".join(out)}</sheetData></worksheet>'


def add_sheet(B, nome, xml_text, hidden=False):
    """acrescenta uma aba NO FIM da pasta (não muda a posição das demais)"""
    wsd = os.path.join(B, 'xl', 'worksheets')
    n = max(int(re.findall(r'\d+', f)[0]) for f in os.listdir(wsd) if re.match(r'sheet\d+\.xml$', f)) + 1
    open(os.path.join(wsd, f'sheet{n}.xml'), 'w', encoding='utf8').write(xml_text)
    rp = os.path.join(B, 'xl', '_rels', 'workbook.xml.rels'); rel = open(rp, encoding='utf8').read()
    rid = 'rId' + str(max(int(x) for x in re.findall(r'Id="rId(\d+)"', rel)) + 1)
    rel = rel.replace('</Relationships>', f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{n}.xml"/></Relationships>')
    open(rp, 'w', encoding='utf8').write(rel)
    cp = os.path.join(B, '[Content_Types].xml'); ct = open(cp, encoding='utf8').read()
    ct = ct.replace('</Types>', f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
    open(cp, 'w', encoding='utf8').write(ct)
    wp = os.path.join(B, 'xl', 'workbook.xml'); wb = open(wp, encoding='utf8').read()
    sid = max(int(x) for x in re.findall(r'sheetId="(\d+)"', wb)) + 1
    st = ' state="hidden"' if hidden else ''
    wb = wb.replace('</sheets>', f'<sheet name="{esc(nome)}" sheetId="{sid}"{st} r:id="{rid}"/></sheets>')
    open(wp, 'w', encoding='utf8').write(wb)
    ap_ = os.path.join(B, 'docProps', 'app.xml')
    if os.path.exists(ap_):
        a = open(ap_, encoding='utf8').read()
        m = re.search(r'<TitlesOfParts><vt:vector size="(\d+)" baseType="lpstr">', a)
        if m:
            a = a.replace(m.group(0), f'<TitlesOfParts><vt:vector size="{int(m.group(1)) + 1}" baseType="lpstr">')
            a = re.sub(r'(<TitlesOfParts><vt:vector [^>]*>.*?)(</vt:vector></TitlesOfParts>)', lambda mm: mm.group(1) + f'<vt:lpstr>{esc(nome)}</vt:lpstr>' + mm.group(2), a, flags=re.S)
            a = re.sub(r'(<vt:lpstr>Planilhas</vt:lpstr></vt:variant><vt:variant><vt:i4>)(\d+)', lambda mm: mm.group(1) + str(int(mm.group(2)) + 1), a)
            a = re.sub(r'(<vt:lpstr>Worksheets</vt:lpstr></vt:variant><vt:variant><vt:i4>)(\d+)', lambda mm: mm.group(1) + str(int(mm.group(2)) + 1), a)
            open(ap_, 'w', encoding='utf8').write(a)
    return n


def adapta(U, R, log):
    smU = xl.sheetmap(U)
    existentes = set(smU)
    hdrU, hdrR, fcolR = {}, {}, {}
    for aba, kname, first in BASES:
        hdrU[aba], _ = source_headers(U, aba); hdrR[aba], _ = source_headers(R, aba)
        fcolR[aba] = CI(min(hdrR[aba], key=CI))
        # 1) aba de chaves
        if kname not in existentes:
            rows = load_rows(R, aba, f'A1:{L(fcolR[aba] - 1)}40000')
            krows = {r: {c: v for c, v in d.items()} for r, d in rows.items() if r >= first}
            krows[1] = {'A': f"Chaves fixas da aba '{aba}' (não editar: o painel procura a cooperativa e a conta aqui)"}
            add_sheet(U, kname, sheet_xml(krows), hidden=True)
        # 3) completa abas sem números
        invU = {v: k for k, v in hdrU[aba].items()}
        du = load_rows(U, aba, f'A1:{max(hdrU[aba], key=CI)}40000')
        temnum = sum(1 for r, d in du.items() if r >= first for k in hdrU[aba] if isinstance(d.get(k), (int, float)) or re.fullmatch(r'-?\d+(\.\d+)?(E-?\d+)?', str(d.get(k) or '')))
        if temnum == 0:
            dr = load_rows(R, aba, f'A1:{max(hdrR[aba], key=CI)}40000')
            sh = Sheet(xl.sheetmap(U)[aba]); n = 0
            for r, d in dr.items():
                if r < first: continue
                for kr, m in hdrR[aba].items():
                    if m in invU and d.get(kr) not in (None, ''):
                        try: sh.set_value(f'{invU[m]}{r}', float(d[kr])); n += 1
                        except ValueError: pass
            sh.save()
            log.append(f'{aba}: veio sem números do retrieve; preenchida com os valores do Frame de referência ({n} células, até {ym2str(max(hdrR[aba].values()))})')
    # 2) painel
    xl._ss = None
    P = xl.load(R, PANEL)
    smU = xl.sheetmap(U); ps = Sheet(smU[PANEL])
    nomes = {aba: k for aba, k, _ in BASES}
    n = 0; faltou = []
    for a, (f, v, t) in P.items():
        if not f or not any(("'" + aba + "'!") in f for aba in nomes): continue
        def tok(m):
            s = (m.group(1) or m.group(2) or '').replace("''", "'")
            if s not in nomes: return m.group(0)
            c1 = m.group(4); c2 = m.group(6) or c1; d1 = m.group(3); d2 = m.group(5) if m.group(5) is not None else d1
            if CI(c1) < fcolR[s]:                                   # coluna-chave -> aba K_
                return f"'{nomes[s]}'!{d1}{c1}:{d2}{c2}"
            mes = hdrR[s].get(c1)
            invU = {vv: kk for kk, vv in hdrU[s].items()}
            if mes is None or mes not in invU: faltou.append((a, s, c1)); return m.group(0)
            nc = invU[mes]
            return f"'{s}'!{d1}{nc}:{d2}{nc}"
        nf = REF.sub(tok, f)
        ps.set_formula(a, nf, style=ps.get_style(a)); n += 1
    # células do painel do usuário que ainda citam as abas mas não vieram da referência
    xl._ss = None
    PU = xl.load(U, PANEL)
    resto = [a for a, (f, v, t) in PU.items() if f and a not in P and any(("'" + aba + "'!") in f for aba in nomes)]
    ps.save()
    log.append(f'Painel: {n} fórmulas reescritas (chaves nas abas K_, meses pelo cabeçalho); sem mês correspondente: {len(faltou)}; '
               f'outras células citando as abas: {len(resto)}')
    return faltou, resto


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('frame_dir'); ap.add_argument('ref_dir')
    a = ap.parse_args(); log = []
    faltou, resto = adapta(a.frame_dir, a.ref_dir, log)
    print('\n'.join(log))
    if faltou: print('sem mês:', faltou[:10])
    if resto: print('restantes:', resto[:10])
