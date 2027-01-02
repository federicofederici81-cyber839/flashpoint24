import raccogli as r, json, subprocess, sys, os
prima=r.precedente()['events']
def righe(ev,tag):
    V=[e for e in ev if not e.get('uff') and not e.get('loc') and not e.get('nasc')]; print('@@',tag,'visibili',len(V),'totale',len(ev))
    for e in sorted(V,key=lambda e:-e['nf']):
        if e['iso'] in('IR','IL','SA','KW','QA','AE','BH','IQ') or 'IR' in e.get('kk',[]): print('@@',tag,e['id'],e['c'][:4],e['iso'],e['l'],'nf',e['nf'],len(e.get('ns',[])),'m',e['m'],'s',e['s'],e['w'][5:16],(e.get('wt') or '')[5:16],e['agg'][5:16],e.get('ond'),'|',(e.get('tit') or '')[:90],'|',e['t'][:110])
righe(prima,'PRIMA')
print(subprocess.run([sys.executable,'raccogli.py',sys.argv[1]],capture_output=True,text=True).stdout[-1500:])
dopo=json.load(open('sito/eventi.json'))['events']; righe(dopo,'DOPO')
ids={e['id'] for e in dopo}; p={e['id'] for e in prima}
for e in prima:
    if e['id'] not in ids and not e.get('uff') and not e.get('loc'): print('@@ SPARITA',e['id'],e['iso'],e['nf'],e['t'][:120])
for e in dopo:
    if e['id'] not in p and not e.get('uff') and not e.get('loc'): print('@@ NUOVA',e['id'],e['iso'],e['nf'],e['t'][:120])
for e in dopo:
    if e['id']=='n0e612aed75': print('@@ CAND',[(round(c[0],1),c[1][:100]) for c in e['cand']])
    if e['id']=='n1cf137c7dd': print('@@ KHAM',e['nf'],e.get('loc'),e.get('gv'),[s['t'] for s in e['src']])
