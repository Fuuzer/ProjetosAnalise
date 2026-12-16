"""Converte as abas de dados do Frame para o formato que o Smart View atualiza (retrieve).

uso: python preparar_retrieve.py <frame_dir> [--ate mm/aaaa]

Para cada aba do Smart View (Balanço_25-26, DSP_25-26, DSP COOPS, Recursos Corporativos_26,
Recursos Corporativos 2_2026, IL - Liquidez, Taxa média LCA_novo, Poupança - Liquidez, LCA - Liquidez, TRANSFER COOPS):
  - as colunas-chave originais (A..antes do 1º mês: código da coop, cooperativa, conta...) ficam NAS MESMAS LETRAS,
    como fórmulas de texto fixo (="0902"): o retrieve não mexe nelas e o painel continua achando a cooperativa/conta;
  - logo depois vêm as colunas de membro do Smart View (uma por dimensão, como na planilha de teste);
  - depois os meses, do primeiro mês da aba até --ate (padrão: dezembro do ano corrente), já com os valores atuais;
  - removem-se o cache antigo do Smart View, o autofiltro e os nomes antigos da aba (o Conectar recria a conexão).
As fórmulas que citam essas abas (o painel) têm as colunas de mês deslocadas pelo nº de colunas de membro inseridas.
"""
import sys, os, re, html, argparse, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame_lib import *

TRANSF = [
    ('Poupança - Liquidez', 'PlnView / _Transf_', 'EssbaseCluster-1', ['B', 'C'], ['v_original_poup', 'Realizado', 'Saldo Médio'], [], 'full', 4),
    ('LCA - Liquidez',      'PlnView / _Transf_', 'EssbaseCluster-1', ['B', 'C'], ['v_original_lca', 'Realizado', 'Saldo Médio'], [], 'full', 4),
    ('TRANSFER COOPS',      'PlnView / _Transf_', 'EssbaseCluster-1', ['B', 'C'], ['v_original_poup', 'Realizado'], ['Saldo Médio'], 'full', 5),
]
SPECS = CONSULTA + TRANSF
N = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
esc = lambda s: html.escape(str(s), quote=False)


def cell_str(ref, text, s=None):
    st = f' s="{s}"' if s else ''
    return f'<c r="{ref}"{st} t="inlineStr"><is><t xml:space="preserve">{esc(text)}</t></is></c>'


def cell_num(ref, v, s=None):
    st = f' s="{s}"' if s else ''
    f = float(v); t = str(int(f)) if f.is_integer() else repr(f)
    return f'<c r="{ref}"{st}><v>{t}</v></c>'


def cell_fconst(ref, text, s=None):
    st = f' s="{s}"' if s else ''
    lit = str(text).replace('"', '""')
    return f'<c r="{ref}"{st} t="str"><f>{esc(chr(34) + lit + chr(34))}</f><v>{esc(text)}</v></c>'


def converte(B, spec, fim, log):
    name, cubo, server, keys, pov, extra, estilo, first = spec
    sm = xl.sheetmap(B); path = sm[name]
    H, yrow = source_headers(B, name)
    fcol = min(H, key=CI); nkey = CI(fcol) - 1           # colunas-chave originais A..
    nk = len(keys)
    ini = min(H.values()); meses = list(range(ini, fim + 1))
    xl._ss = None
    allc = xl.load(B, name)
    rows = collections.defaultdict(dict); style = {}
    for a, (f, v, t) in allc.items():
        m = re.match(r'([A-Z]+)(\d+)', a); rows[int(m.group(2))][m.group(1)] = v
    # estilos de referência
    x = open(path, encoding='utf8').read()
    def sty(ref):
        m = re.search(r'<c r="%s"( s="(\d+)")?' % ref, x); return m.group(2) if m and m.group(2) else None
    s_hdr = sty(f'{fcol}{yrow + 1}'); s_key = sty(f'B{first}') or sty(f'A{first}'); s_num = sty(f'{fcol}{first}')
    inv = {v: k for k, v in H.items()}
    nomes = {}
    for k, m0 in H.items(): nomes.setdefault(m0 % 12, rows[yrow + 1].get(k))
    c_mem0 = nkey + 1; c_m0 = nkey + nk + 1          # 1ª coluna de membro e 1ª coluna de mês (índices)
    hdr_rows = 3 + len(extra); maxr = max(r for r in rows if any(rows[r].get(c) not in (None, '') for c in keys)) if rows else first
    out = []; n = 0
    for r in range(1, maxr + 1):
        cs = []
        if r == 1:
            for i, mname in enumerate(pov): cs.append(cell_str(f'{L(c_m0 + i)}1', mname, s_hdr))
        elif r == 2:
            for j, m in enumerate(meses): cs.append(cell_str(f'{L(c_m0 + j)}2', str(m // 12), s_hdr))
        elif r == 3:
            for j, m in enumerate(meses):
                nm = month_name('full', m % 12) if cubo.startswith('PlnView') else (nomes.get(m % 12) or month_name(estilo, m % 12))
                cs.append(cell_str(f'{L(c_m0 + j)}3', nm, s_hdr))
        elif r <= hdr_rows:
            for j, m in enumerate(meses): cs.append(cell_str(f'{L(c_m0 + j)}{r}', extra[r - 4], s_hdr))
        elif r >= first:
            d = rows.get(r, {})
            vals = [d.get(k) for k in keys]
            if any(v is None or not isinstance(v, str) or not v.strip() for v in vals):
                continue
            for ci in range(1, nkey + 1):                       # chaves originais como texto fixo
                v = d.get(L(ci))
                if v not in (None, ''): cs.append(cell_fconst(f'{L(ci)}{r}', v, s_key))
            for i, v in enumerate(vals): cs.append(cell_str(f'{L(c_mem0 + i)}{r}', v, s_key))
            for j, m in enumerate(meses):
                oc = inv.get(m)
                if oc is None: continue
                v = d.get(oc)
                if v in (None, ''): continue
                try: cs.append(cell_num(f'{L(c_m0 + j)}{r}', float(v), s_num))
                except ValueError: pass
            n += 1
        if cs: out.append(f'<row r="{r}">' + ''.join(cs) + '</row>')
    sd = '<sheetData>' + ''.join(out) + '</sheetData>'
    x = re.sub(r'<sheetData>.*</sheetData>|<sheetData/>', lambda m: sd, x, count=1, flags=re.S)
    x = re.sub(r'<dimension ref="[^"]*"/>', f'<dimension ref="A1:{L(c_m0 + len(meses) - 1)}{maxr}"/>', x)
    x = re.sub(r'<autoFilter[^>]*/>|<autoFilter[^>]*>.*?</autoFilter>', '', x, flags=re.S)
    x = re.sub(r'<customProperties>.*?</customProperties>', '', x, flags=re.S)
    open(path, 'w', encoding='utf8').write(x)
    # remove partes de propriedade personalizada (cache e conexão antigos do Smart View)
    relp = os.path.join(os.path.dirname(path), '_rels', os.path.basename(path) + '.rels')
    if os.path.exists(relp):
        rel = open(relp, encoding='utf8').read()
        for m in re.finditer(r'<Relationship [^>]*Target="\.\./(customProperty\d+\.bin)"[^>]*/>', rel):
            p = os.path.join(B, 'xl', m.group(1))
            if os.path.exists(p): os.remove(p)
            ct = os.path.join(B, '[Content_Types].xml'); c = open(ct, encoding='utf8').read()
            open(ct, 'w', encoding='utf8').write(c.replace(f'<Override PartName="/xl/{m.group(1)}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.customProperty"/>', ''))
        rel = re.sub(r'<Relationship [^>]*customProperty\d+\.bin"[^>]*/>', '', rel)
        open(relp, 'w', encoding='utf8').write(rel)
    log.append(f'{name}: chaves A..{L(nkey)} fixas; membros {L(c_mem0)}..{L(c_mem0 + nk - 1)}; meses {L(c_m0)}..{L(c_m0 + len(meses) - 1)} '
               f'({ym2str(meses[0])} a {ym2str(meses[-1])}); {n} linhas; deslocamento dos meses = +{nk} colunas')
    return name, CI(fcol), nk


def remapeia(B, shifts, log):
    """desloca, nas fórmulas de todas as abas, as colunas de mês das abas convertidas"""
    total = 0
    for path in glob.glob(os.path.join(B, 'xl', 'worksheets', 'sheet*.xml')):
        x = open(path, encoding='utf8').read(); orig = x
        def fix_f(mf):
            f = mf.group(2); f0 = f
            for name, fci, nk in shifts:
                q = re.escape("'" + name.replace("'", "''") + "'")
                def sh(m, fci=fci, nk=nk):
                    def col(c):
                        d, letters = c.group(1), c.group(2)
                        return d + (L(CI(letters) + nk) if CI(letters) >= fci else letters)
                    return m.group(1) + re.sub(r'(\$?)([A-Z]{1,3})', col, m.group(2))
                f = re.sub(r"(%s!)((?:\$?[A-Z]{1,3}\$?\d*)(?::\$?[A-Z]{1,3}\$?\d*)?)" % q, sh, f)
            return mf.group(1) + f + mf.group(3) if f != f0 else mf.group(0)
        x = re.sub(r'(<f[^>]*>)([^<]*)(</f>)', fix_f, x)
        if x != orig:
            total += 1; open(path, 'w', encoding='utf8').write(x)
    log.append(f'Fórmulas ajustadas em {total} aba(s)')


def limpa_nomes(B, nomes, log):
    p = os.path.join(B, 'xl', 'workbook.xml'); x = open(p, encoding='utf8').read()
    n0 = len(re.findall(r'<definedName ', x))
    def keep(m):
        t = html.unescape(m.group(2))
        return '' if any(("'" + s + "'!") in t or (s + '!') in t for s in nomes) else m.group(0)
    x = re.sub(r'<definedName ([^>]*)>([^<]*)</definedName>', keep, x)
    x = x.replace('<definedNames></definedNames>', '')
    open(p, 'w', encoding='utf8').write(x)
    log.append(f'Nomes definidos removidos (autofiltro/grade antiga das abas convertidas): {n0 - len(re.findall(r"<definedName ", x))}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('frame_dir'); ap.add_argument('--ate')
    a = ap.parse_args(); B = a.frame_dir
    ult = ultimo_mes(B); last = max(v for v in ult.values() if v)
    fim = parse_ym(a.ate) if a.ate else ym(last // 12, 12)
    log = []; shifts = []
    for spec in SPECS: shifts.append(converte(B, spec, fim, log))
    remapeia(B, shifts, log)
    limpa_nomes(B, [s[0] for s in SPECS], log)
    print('\n'.join(log))
