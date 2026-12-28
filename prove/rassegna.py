"""Stampa un riassunto degli eventi pubblicati, per controllarne la qualita' dai registri di GitHub."""
import json,collections
from pathlib import Path
d=json.loads((Path(__file__).parent.parent/'sito/eventi.json').read_text());E=[e for e in d['events'] if not e.get('nasc')]
for k in ('c','s','pos','v'): print(k,dict(collections.Counter(e[k] for e in E)))
print('dimensione KB',(Path(__file__).parent.parent/'sito/eventi.json').stat().st_size//1024);print('in attesa',d['attesa'],'citta',[(c['n'],c['al'],c['g']) for c in d['citta']])
for e in sorted(E,key=lambda e:(e['c'],-e['s'],-e['nf'])):
    print(('ITA ' if e.get('ita') else '')+('LOC ' if e.get('loc') else '')+f"#{e['s']} {e['c'][:5]} {e['iso'] or '--'}/{e['l'][:22]}/{e['pos'][:3]} n{e['nf']} m{e['m']} | {e['t'][:120]}"+(f" <<{e['o'][:120]}" if e.get('tr') else ''))
    if e['nf']>1 and not e.get('uff'):
        for s in e['src'][:9]: print('      ~',s['n'][:14],'|',s.get('t','')[:120])
