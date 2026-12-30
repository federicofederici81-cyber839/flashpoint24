#!/usr/bin/env python3
"""Scrive un breve riassunto in italiano per gli eventi in mappa, confrontando le testate che ne parlano.
Usa un modello aperto eseguito sul server di GitHub (llama-server su localhost). Se qualcosa non torna, l'evento resta senza riassunto."""
import json, os, re, time, urllib.request
import raccogli as r
SERVER = os.environ.get('MODELLO_URL', 'http://127.0.0.1:8080')
MINUTI = float(os.environ.get('RIASSUNTI_MINUTI', '20')); MASSIMO = int(os.environ.get('RIASSUNTI_MAX', '70'))
F = r.QUI/'sito/eventi.json'
try: DESC = json.loads((r.QUI/'stato/descrizioni.json').read_text())
except Exception: DESC = {}
SISTEMA = """Sei un redattore di un'agenzia di stampa italiana. Ricevi titoli e brevi estratti di più testate sullo stesso evento, in varie lingue. Confrontali e rispondi SOLO con un oggetto JSON con tre campi:
"titolo": titolo in italiano corretto e naturale, massimo 85 caratteri, che dice il fatto principale e dove è avvenuto;
"sommario": 2 o 3 frasi in italiano semplice, massimo 60 parole: che cosa è successo, dove, quando se indicato, conseguenze, e chi lo afferma se la notizia non è confermata;
"divergenze": una frase se le testate danno numeri o versioni diverse, altrimenti stringa vuota. Non segnalare come divergenza un fatto diverso, avvenuto altrove o in un altro momento.
Precisa sempre chi ha compiuto l'azione e chi l'ha subita, senza scambiarli. Il fatto principale deve stare nella prima frase. Non parlare delle testate nel sommario. Non scrivere l'anno. Evita frasi vaghe come "ha causato vittime" o "alcune fonti riportano": scrivi il numero e, se cambia tra le testate, scrivi "tra 12 e 28 morti". Se qualcosa è solo minacciato o previsto, non presentarlo come avvenuto. Una calca è una calca, non "una folla".
Regole: usa solo fatti presenti nei testi; non aggiungere nulla di tuo, nemmeno contesto storico; non copiare frasi intere, riscrivi con parole tue; attribuisci le affermazioni di parte a chi le fa; se i testi parlano di fatti diversi, considera solo quello indicato come principale. Tono neutro, nessun commento. "strike" in contesto militare significa attacco o raid, mai sciopero."""
SCHEMA = {'type': 'object', 'properties': {k: {'type': 'string', 'maxLength': m} for k, m in (('titolo', 110), ('sommario', 520), ('divergenze', 240))}, 'required': ['titolo', 'sommario', 'divergenze'], 'additionalProperties': False}
def chiedi(testo, temp):
    b = json.dumps({'messages': [{'role': 'system', 'content': SISTEMA}, {'role': 'user', 'content': testo}], 'temperature': temp, 'max_tokens': 420, 'response_format': {'type': 'json_schema', 'json_schema': {'name': 'r', 'strict': True, 'schema': SCHEMA}}, 'chat_template_kwargs': {'enable_thinking': False}}).encode()
    q = urllib.request.Request(SERVER+'/v1/chat/completions', b, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(q, timeout=240) as x: return json.loads(json.loads(x.read())['choices'][0]['message']['content'])
def materiale(e):
    """Titoli ed estratti di al massimo otto testate: quelli piu' vicini al fatto principale, non i seguiti della vicenda."""
    base = r.segni(e.get('o') or e['t'])|r.segni(e['t']); ult = max(s['w'] for s in e['src']); lim = r.leggi_iso(ult)-r.D.timedelta(hours=40); cand = []
    for s in e['src']:
        t = s.get('t') or ''
        if not t or r.leggi_iso(s['w']) < lim: continue
        d = (DESC.get(s['u']) or ['', ''])[1][:330]; tt = t+' '+d; kk = r.nominati(tt); v = len(base & r.segni(tt))+2*bool(r.piano(e['l']) in r.piano(tt))+bool(d)+2*bool(e['m'] and r.vittime(r.piano(t)) == e['m'])
        if e['iso'] and e['iso'] != 'XX' and kk and e['iso'] not in kk and r.piano(e['l']) not in r.piano(tt): continue
        cand.append((v, s['w'], s['n'], t, d))
    visti, out = set(), []
    for v, w, n, t, d in sorted(cand, reverse=True):
        k = r.segno_titolo(t)
        if k in visti or n in {o[0] for o in out} or (out and v < 2): continue
        visti.add(k); out.append((n, w[:16].replace('T', ' '), t, d))
        if len(out) == 8: break
    return out
PAROLE = {'un': 1, 'una': 1, 'uno': 1, 'due': 2, 'tre': 3, 'quattro': 4, 'cinque': 5, 'sei': 6, 'sette': 7, 'otto': 8, 'nove': 9, 'dieci': 10, 'undici': 11, 'dodici': 12, 'tredici': 13, 'quattordici': 14, 'quindici': 15, 'venti': 20}
def numeri(t):
    p = r.piano(t); n = {re.sub(r'[.,](?=\d{3}\b)', '', x).rstrip('.,') for x in re.findall(r'\d[\d.,]*', p)}
    return {x.replace(',', '.') for x in n if x}|{str(v) for w, v in list(r.NUM.items())+list(PAROLE.items()) if v > 1 and re.search(r'\b'+w+r'\b', p)}
NOTI = {r.piano(w)[:4] for x in list(r.NOMEIT.values())+[a[0] for a in r.CITTA if a[5]] for w in x.split()}|{r.piano(w)[:4] for w in 'Stati Uniti Unione Europea Nazioni Unite Consiglio Sicurezza Organizzazione Mondiale Sanità Natale Capodanno Santo Stefano Casa Bianca Pentagono Cremlino Parlamento Senato Croce Rossa Medio Oriente America Latina Africa Asia Europa Nord Sud Est Ovest Mar Mare Oceano Golfo Stretto Costa Protezione Civile Guardia Costiera Difesa Esteri Interni Ministero Ministro Presidente Governo Esercito Marina Aeronautica Stato Repubblica Onu Oms Ue Nato Lago Primo Prima Regione Provincia'.split()}
AGG = {'RU': r'russ', 'UA': r'ucrain|ukrain', 'IL': r'israel', 'US': r'american|statunitens|stati uniti|united states|\bus\b|\busa\b|u\.s\.', 'SA': r'saudi', 'IR': r'irani', 'YE': r'houthi', 'ET': r'etiop|ethiop', 'SD': r'sudan', 'PK': r'pakistan|pachistan', 'IN': r'indian', 'TR': r'turk|turc'}
def attaccanti(t):
    """Chi attacca, secondo il testo: 'raid israeliano', 'Russian strikes', 'l'Ucraina ha colpito'."""
    p = r.piano(t).replace('-', ' '); A = r"(?:attacc\w*|raid|bombard\w*|dron[ei]|missil\w*|colpi\w*|incursion\w*|strikes?|struck|attacks?|drones?|shelling|frappes?|ataques?|bombs?|bombed|hit)"
    return {k for k, a in AGG.items() if re.search(r"\b(?:"+a+r")\w*(?: \w+){0,2} "+A+r"\b", p) or re.search(r"\b"+A+r"(?: (?:aere\w|missilistic\w|notturn\w|con|di|dei|degli|delle|d'|droni|missili)){0,3} (?:"+a+")", p)}
def controlla(x, fonti, e):
    """Respinge riassunti con numeri o nomi che non compaiono nelle fonti, troppo lunghi o copiati."""
    tutto = ' '.join(a+' '+t+' '+d+' '+w for a, w, t, d in fonti); som = x['sommario'].strip(); par = som.split()
    if not 10 <= len(par) <= 85 or not 12 <= len(x['titolo']) <= 115: return 'lunghezza'
    if not som.endswith(('.', '»', '"')): return 'troncato'
    # ogni Paese o popolo citato deve esserci anche nelle fonti: ferma errori come 'Svezia' al posto di 'Saudi'
    pf = set(r.nominati(tutto))|{e['iso']}|{c[1] for w in re.findall(r"[A-ZÀ-Ž][\w'-]+(?: [A-ZÀ-Ž][\w'-]+)?", tutto) for c in r.IC.get(w, [])[:1]}
    for k in r.nominati(x['titolo']+'. '+som+' '+x['divergenze']):
        if k not in pf: return 'Paese '+k
    af, ar = attaccanti(tutto), attaccanti(x['titolo']+'. '+som)
    if af and ar-af: return 'attaccante '+','.join(ar-af)
    amm = numeri(tutto)|({str(e['m'])} if e['m'] else set())
    mf = {e['m']}|{v for a, w, t, d in fonti for y in (t, d, t+' '+d) for v in [r.vittime(r.piano(y))]}|{int(n) for n in numeri(' '.join(re.findall(r'[^.;]*(?:dead|death|kill|mort|uccis|vittim|muert|die)[^.;]*', r.piano(tutto)))) if n.isdigit()}
    for y in (x['titolo'], som):
        v = r.vittime(r.piano(y))
        if v and v not in mf: return f'bilancio {v}'
    if re.search(r'schiantat|vittime di \d', r.piano(x['titolo']+' '+som)): return 'italiano'
    for n in numeri(x['titolo']+' '+som+' '+x['divergenze'])-amm:
        if n in ('2', '3') : continue
        return 'numero '+n
    base = {r.piano(w)[:4] for k in pf if k in r.PAESI for y in [r.PAESI[k]['n']]+r.PAESI[k]['a']+r.PAESI[k]['cap'] for w in y.split()}|{w[:4] for w in re.findall(r"[a-z0-9]{3,}", r.piano(tutto))}|NOTI
    for f in re.split(r'(?<=[.!?:])\s+', som):
        for w in re.findall(r"(?<=[\s'’(«\"])[A-ZÀ-Ž][\wÀ-ž-]{3,}", f):
            if r.piano(w)[:4] not in base: return 'nome '+w
    it = [r.piano(p).strip('.,;:«»"()') for p in par]
    fonte = ' '+' '.join(re.findall(r"[a-z0-9']+", r.piano(tutto)))+' '
    for i in range(len(it)-10):
        if ' '+' '.join(' '.join(it[i:i+11]).split())+' ' in fonte: return 'copiato'
    if re.search(r'\bscioper', r.piano(som)) and not re.search(r'scioper|general strike|huelga|greve|union|workers', r.piano(tutto)): return 'sciopero'
    return ''
def impronta(e): return f"{e['m']}|{e['pos']}|{e['l']}|{min(e['nf'], 3) if e['nf'] < 4 else len(bin(e['nf']))}|{e['v']}"
def main():
    d = json.loads(F.read_text()); t0 = time.time(); ok = no = 0
    da = [e for e in d['events'] if not e.get('uff') and not e.get('nasc') and (not e.get('loc') or e.get('ita')) and e.get('somh') != impronta(e)]
    da.sort(key=lambda e: (bool(e.get('som')), e['nf'] < 2, -e['s'], -e['nf']))
    print(f'{len(da)} eventi da riassumere')
    for e in da[:MASSIMO]:
        if time.time()-t0 > MINUTI*60: print('tempo esaurito'); break
        fonti = materiale(e)
        if not fonti or (len(fonti) == 1 and len(fonti[0][3]) < 60): continue   # un solo titolo: non c'e' nulla da riassumere
        testo = f"Fatto principale: {e.get('o') or e['t']}\nLuogo stimato: {e['l'] or 'non indicato'}, {e['p'] or 'non indicato'}\n\n"+'\n\n'.join(f'[{i+1}] {a}, {w}\nTitolo: {t}'+(f'\nEstratto: {x}' if x else '') for i, (a, w, t, x) in enumerate(fonti))
        motivo = ''
        for temp in (.2, .6):
            try: x = chiedi(testo, temp)
            except Exception as err: motivo = repr(err)[:80]; continue
            motivo = controlla(x, fonti, e)
            if not motivo: break
        if motivo: no += 1; print('  scartato:', motivo, '|', e['t'][:70], '|', (x['sommario'] if 'x' in dir() else '')[:200]); continue
        div = x['divergenze'].strip(); div = '' if len(div) < 15 or not re.search(r'\d|neg[ao]|smentis|accus|attribuis', div) or len(fonti) < 2 or re.search(r'nessun|non (?:ci sono|emergono|si rilevano|presentano)|concord', div.lower()) else div
        e.update(tit=x['titolo'].strip().rstrip('.'), som=x['sommario'].strip(), div=div, somh=impronta(e), somn=len(fonti), somm=e['m'], somw=r.iso(r.D.datetime.now(r.D.timezone.utc))); ok += 1
        if os.environ.get('RIASSUNTI_STAMPA'): print(f"  [{time.time()-t0:.0f}s] {e['t'][:80]}\n     T: {e['tit']}\n     S: {e['som']}\n     D: {e['div']}")
    F.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    print(f'riassunti scritti: {ok}, scartati: {no}, in {time.time()-t0:.0f} secondi')
if __name__ == '__main__': main()
