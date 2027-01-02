import raccogli as r, json
d=r.precedente()
for e in d['events']:
    if e.get('uff') or e['c'] not in('conflitto','politica') or e.get('loc'): continue
    if 'IR' in e.get('kk',[]) or e['iso']=='IR': print('@@'+json.dumps({k:e.get(k) for k in('id','c','iso','l','pos','w','agg','nf','m','t','o','tit','tv','kk','nfv','gv')}|{'src':[[s['n'],s['w'],s.get('t','')] for s in e['src']]},ensure_ascii=False))
