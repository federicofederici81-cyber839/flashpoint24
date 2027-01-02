"""Prova senza rete: tre giri con titoli di esempio, per controllare unione, conferme e correzioni."""
import hashlib,json,os,subprocess,sys,tempfile,datetime as D
from pathlib import Path
from xml.sax.saxutils import escape
Q=Path(__file__).parent.parent;F={n+l:u for n,l,u in json.loads((Q/'fonti.json').read_text())['rss']}|{n+z[0]:u for n,l,u,z in json.loads((Q/'fonti.json').read_text())['locali']};T=Path(tempfile.mkdtemp());now=D.datetime.now(D.timezone.utc)
def feed(k,xs):
    u=F[k];i=''.join(f"<item><title>{escape(t)}</title><link>https://{k.replace(' ','').lower()}.example/{hashlib.md5(t.encode()).hexdigest()}</link><pubDate>{(now-D.timedelta(hours=h)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate></item>" for t,h in xs)
    (T/hashlib.md5(u.encode()).hexdigest()).write_text('<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>'+i+'</channel></rss>')
def usgs():
    (T/hashlib.md5(b'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson').hexdigest()).write_text(json.dumps({'features':[{'id':'us1','properties':{'mag':5.3,'place':'43 km NW of Fry, Greece','time':int(now.timestamp()*1000)-9e6,'url':'https://earthquake.usgs.gov/x','alert':None},'geometry':{'coordinates':[26.53,35.644,10]}},{'id':'us2','properties':{'mag':6.6,'place':'South Sandwich Islands region','time':int(now.timestamp()*1000)-9e6,'url':'https://earthquake.usgs.gov/y','alert':'yellow'},'geometry':{'coordinates':[-27,-58,10]}}]}))
def giro():
    f=Q/'sito/eventi.json';e=dict(os.environ,VEDETTA_PROVA=str(T),VEDETTA_PRECEDENTE=str(f))
    print(subprocess.run([sys.executable,str(Q/'raccogli.py')],env=e,capture_output=True,text=True,check=True).stdout.split('\n')[0]);return json.loads(f.read_text())['events']
(Q/'sito/eventi.json').unlink(missing_ok=True)
usgs()
feed('Al Jazeeraen',[("At least nine killed in crowd crush in Cameroon",9),("Gunmen kill dozens in attack on village",5),("US launches strike against Cuba, Trump says",6),("Man dies of heart attack at football match",2)])
a=giro();c=[e for e in a if e['iso']=='CM'];assert len(c)==1 and c[0]['v']=='non confermato' and c[0]['pos']=='paese' and c[0]['s']==3,c
g=[e for e in a if 'Gunmen' in e['t']][0];assert g['pos']=='assente' and g['lat'] is None and g['s']==4
assert not any('football' in e['t'] for e in a)
feed('BBCen',[("At least 21 killed in stampede ahead of concert in Yaoundé, Cameroon",7),("US strikes Cuban military base in Havana",5)])
feed('Euronewsen',[("At least 21 killed in crowd crush outside stadium ahead of concert in Cameroon",6),("At least 17 dead in Ecuador after El Nino-linked floods and landslides",3)])
feed('Sky Newsen',[("El Nino-linked flooding, landslides kill 17 in Ecuador",3),("Russian strike on Kharkiv kills three",2)])
b=giro();c=[e for e in b if e['iso']=='CM'];assert len(c)==1,c;c=c[0];print(json.dumps(c,ensure_ascii=False,indent=1))
assert c['m']==21 and c['s']==4 and c['l']=='Yaoundé' and c['nf']==3 and c['v']=='piu testate'
assert len([e for e in b if e['iso']=='EC'])==1
assert '21' in c['t'] and any('Posizione precisata' in h['x'] for h in c['h'])
assert len([e for e in b if e['iso']=='CU'])==1
feed('ANSAit',[("Camerun, 21 morti nella calca allo stadio di Yaoundé prima del concerto",1),("Attacco russo a Zaporizhzhia, tre morti",1)])
feed('TrevisoTodayTreviso',[("Scossa di terremoto nell'Alta: 2.8 la magnitudo, epicentro a Grantorto",3),("Incendio in una casa a Treviso, due intossicati",2)])
feed('ANSALombardia',[("Rissa in corso Como a Milano, un ragazzo di 22 anni è grave in ospedale",4),("Rapina in una farmacia, due arrestati",3)])
feed('Times of IndiaMumbai',[("Two men stabbed near Andheri station",3),("Suspect arrested after robbery at jewellery shop",2)])
feed('ABC7 New YorkNew York',[("Man robbed at gunpoint in Brooklyn subway station",3),("Brooklyn subway station robbery: man robbed at gunpoint by two teens",2)])
feed('Polizia di BerlinoBerlino',[("Mit Messer und Reizstoff verletzt",3)])
feed('ABC7 ChicagoChicago',[("Man shot dead outside store on South Side",2),("Bears win again",1)])
C=json.loads((Q/'fonti.json').read_text())['polizia'][0]
import urllib.parse
sys.path.insert(0,str(Q))
d=giro()
z={e['t']:(e['c'],e['l'],e['pos'],e['s'],e['gc']) for e in d if e['c']=='crimine'};print(z)
assert z["Rapina in una farmacia, due arrestati"][:3]==('crimine','Lombardia','regione')
assert z["Rissa in corso Como a Milano, un ragazzo di 22 anni è grave in ospedale"][1]=='Milano'
assert z["Mit Messer und Reizstoff verletzt"]==('crimine','Berlino','zona',1,True)
assert z["Man shot dead outside store on South Side"][1]=='Chicago'
c=[e for e in d if e['iso']=='CM'];assert len(c)==1 and c[0]['lt']=='it' and c[0]['nf']==4 and c[0]['v']=='ampiamente riportato',c
u=[e for e in d if e['iso']=='UA'];assert len(u)==2,u
assert next(e for e in d if e['id']=='us1')['iso']=='GR'
for e in d: print(e['s'],e['c'],e['p'] or 'senza posizione',e['l'],e['v'],e['nf'],'|',e['t'])
L={e['t']:(e['loc'],e['alt']) for e in d};assert L['Rapina in una farmacia, due arrestati']==(True,False) and L['Terremoto M 5,3']==(True,False) and L['Terremoto M 6,6']==(True,True) and (c[0]['loc'],c[0]['alt'])==(True,True)
assert not next(e for e in d if e['iso']=='CU')['loc'] and all(e['loc'] for e in u),[(e['t'],e['loc'],e['nf']) for e in u]   # due testate: entra; una sola: aspetta il vaglio
import raccogli as r
for t in ("Nessun biglietto ai politici, bufera sul concerto di Capodanno","Terremoto nella Lega, Salvini commissaria 18 sezioni"): assert r.categoria(t) is None,t
assert r.categoria("Bufera di neve su Bologna, strade chiuse")=='meteo' and r.posizione("Uman hospital damaged in Russian attack")[0]=='UA'
# una grande operazione e' una sola notizia; i fatti precisi e gli attacchi contro Usa e Israele no
for t in ("U.S. and Israel Launch Airstrikes Against Iran","97 people killed in US-Israeli attacks on Iran","Attacchi Usa-Israele contro l'Iran","Les frappes israélo-américaines en Iran","US and Israel launch new strikes on Iran as Tehran fires back"): assert r.onda(t)=='IR',t
for t in ("US-Israeli strikes kill 12 in Tabriz, Iran","Khamenei killed in US-Israeli strikes on Iran","Iran attacks US and Israel","Iran attacks US and Israeli bases in Qatar","Iran fires missiles at Israel in retaliation to US-Israeli strikes","Explosions in Erbil after US-Israeli strikes on Iran","Russia strikes Ukraine, US and Israel condemn"): assert r.onda(t)=='',t
print('TUTTO A POSTO')
