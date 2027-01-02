#!/usr/bin/env python3
"""WorldVector: raccoglie notizie e allerte mondiali e scrive sito/eventi.json.
Nessuna chiave, nessun servizio a pagamento. Uso: python raccogli.py [url del sito gia' pubblicato]"""
import concurrent.futures as cf, datetime as D, hashlib, html, json, os, re, sys, time, unicodedata
from pathlib import Path
from urllib.parse import quote
from collections import Counter
import feedparser, requests
QUI = Path(__file__).parent
FONTI = json.loads((QUI/'fonti.json').read_text())
PAESI = json.loads((QUI/'dati/paesi.json').read_text())
CITTA = json.loads((QUI/'dati/citta.json').read_text())
UA = {'User-Agent': 'Mozilla/5.0 (compatible; WorldVector/1.0; aggregatore personale di titoli)', 'Accept': '*/*'}
ORA = D.datetime.now(D.timezone.utc)
iso = lambda d: d.astimezone(D.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
leggi_iso = lambda s: D.datetime.fromisoformat(s.replace('Z', '+00:00')) if len(s) > 10 else D.datetime.fromisoformat(s+'T12:00:00+00:00')
piano = lambda s: ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).lower().replace('’', "'")

# ---------- categorie (it, en, es, fr, pt; testo senza accenti) ----------
CAT = [
 ('salute', r"ebola|cholera|colera|mpox|\bmers\b|nipah|marburg|outbreak|epidemi\w+|brote de|h5n1|bird flu|aviaria|measles|morbillo|dengue|polio\b|virus\b|public health emergency|emergenza sanitaria"),
 ('sisma', r"earthquake|terremoto|\bsismo?\b|seisme|tremblement de terre|tsunami|aftershock|magnitude \d"),
 ('conflitto', r"air ?strikes?|airstrike|shell(?:ing|ed)|missil\w*|drone (?:attack|strike)|drones? (?:hit|kill|strike)|bomb(?:ing|ed|s|ardament\w*|ard\w*)\b|gunmen|militants?|militan[ti]\w*|insurgen\w+|jihadi\w*|terror\w*|suicide attack|car bomb|autobomba|attentat\w*|attentado\w*|ambush|imboscata|hostages?|ostagg\w+|cease-?fire|cessate il fuoco|tregua|alto el fuego|cessez-le-feu|invasion|invasione|offensive|troops|truppe|raid\b|raids\b|frappes?\b|ataques? (?:aereo|con dron|ruso|israeli)|attacc\w+ (?:russ|israel|aere|ucrain|con dron|usa|american|statunitens)\w*|(?:russian|israeli|ukrainian|iranian|u\.?s\.?|saudi|houthi|turkish|pakistani|indian) (?:\w+ )?(?:strikes?|attacks?|raids?)|strikes? (?:on|against|kill|hit)|clashes|scontri (?:armati|a fuoco|tra)|combat\w*|\bwar\b|\bguerra\b|\bguerre\b|massacre|massacro|naval mines?"),
 ('meteo', r"flood\w*|alluvion\w*|inondazion\w*|inundacion\w*|inondations?|enchente\w*|landslides?|mudslides?|fran[ae]\b|deslizamiento\w*|deslave|glissement de terrain|deslizamento\w*|hurricane|uragano|huracan|ouragan|cyclone?s?\b|ciclone?s?\b|typhoon|tifone?\b|typhon|tornado\w*|wildfires?|bushfires?|incendi (?:boschivi|forestali)|incendios? forestal\w*|heat ?wave|ondata di (?:caldo|calore)|ola de calor|canicule|blizzard|nor'?easter|(?:big|winter|powerful|severe|major|tropical|coastal) storm|bufera|tempest[ae]|tormenta|tempete|drought|siccita|sequia|secheresse|volcan\w*|vulcan\w*|eruption|eruzione|avalanche|valanga"),
 ('incidente', r"explosion|esplosion\w*|explosao|\bblast\b|plane crash|jet crash|air crash|helicopter crash|crash (?:kills?|leaves)|incidente (?:aereo|ferroviario|stradale)|disastro aereo|accidente (?:aereo|de avion)|train (?:crash|collision|derail\w*)|derail\w*|deraglia\w*|descarril\w*|deraill\w*|stampede|crowd crush|calca\b|ressa\b|estampida|bousculade|capsiz\w*|shipwreck|naufrag\w*|sink(?:s|ing)\b|building collapse|bridge collapse|collapses?\b|crollo|crolla\b|derrumbe|factory fire|(?:hotel|hospital|nightclub|market|apartment|school) fire|fire (?:kills?|at|in|engulfs)|incendio\b|incendie\b|mine (?:collapse|accident|blast)|gas leak|bus (?:crash|plunge\w*)|chemical (?:spill|leak)|blackout\b|power outage"),
 ('crimine', r"murder\w*|homicid\w*|omicid\w*|femminicid\w*|feminicid\w*|meurtre\w*|assassin[aeio]\w*|manslaughter|stab(?:bed|bing|s)\b|accoltell\w+|coltellat\w+|apunal\w+|esfaque\w+|poignard\w+|coups? de couteau|messer\w*|(?:mass |deadly |fatal )?shooting\b|shot (?:dead|and|in|at)|gunman|gunfire|sparatoria|tiroteo|balacera|tiroteio|fusillade|erschossen|geschossen|schusse|robber\w*|robbed|rapin\w+|asalto\w*|atraco\w*|assalto\w*|braquage|raub\w*|ausgeraubt|burglar\w*|furt[oi]\b|einbruch\w*|kidnap\w*|abduct\w*|rapiment\w*|sequestro di persona|secuestr\w+|sequestro\b|enleve\w*|carjack\w*|arson\w*|incendio doloso|brandstiftung|rape[ds]?\b|stupr\w+|violenza sessuale|violacion|estupro|vergewaltig\w+|sexual assault|gang (?:war|violence|attack|member)\w*|cartel\w*|narco\w*|mafia|camorra|'ndrangheta|sicari\w*|drug bust|trafficking|spaccio|maxi sequestro|aggression[ei]\b|aggredit\w+|\brissa\b|assaulted|hate crime|rissa|homophob beleidigt|festgenommen|manhunt|caccia all'uomo|baby gang"),
 ('politica', r"\bcoup\b|colpo di stato|golpe\b|coup d'etat|protest\w*|manifestation\w*|manifestaz\w+|riots?\b|rivolt\w+|emeutes?|state of emergency|stato di emergenza|estado de (?:emergencia|excepcion)|martial law|legge marziale|curfew|coprifuoco|elections?\b|elezion\w+|elecciones|presidenzial\w+|referendum|impeach\w*|resigns?\b|si dimette|dimission\w+|renuncia\b|demission\w*|ousted|deposto|sanctions?|sanzioni|airspace|spazio aereo|expels?|espelle|ambassador|ambasciatore|nuclear (?:deal|talks|test|site|weapon)\w*|blockade|blocco navale|embargo|diplomatic (?:ties|row|crisis)|crisi diplomatica|security council|consiglio di sicurezza|\bnato\b|warships?|navi da guerra|military (?:build-?up|drills?)|mobili[sz]ation|annex\w*|border clos\w+|parliament dissolved|snap election|assassinat\w+"),
]
PIU = {
 'conflitto': r"|tankers?\b.{0,25}(?:ablaze|fire|attack|seiz)|petrolier\w+.{0,25}(?:fiamme|attacc|sequestr)|(?:hezbollah|hamas|houthi|isis|shabaab|boko haram|\brsf\b)\w*.{0,60}(?:kill|ucci|strike|attack|attac|raid)|(?:kill|ucci|strike|attack|attac|raid)\w*.{0,60}(?:hezbollah|hamas|houthi|isis|shabaab|boko haram|\brsf\b)|aggressor state|stato aggressore|violence (?:forces|displaces|erupts)|plane violation",
 'incidente': r"|blasts\b|stampedes|concert crush|stadium crush",
 'politica': r"|election victory|elett[oa] (?:\w+ )?president\w+|wins? (?:\w+ )?(?:presiden\w+|vote)"}
CAT = [(k, v+PIU.get(k, '')) for k, v in CAT]
NUOVE = [
 ('disordini', r"protest\w*|demonstrat(?:ion|or)s?\w*|manifestan\w+|manifestation\w*|manifestaz\w+|manifestacion\w*|riot(?:s|ers|ing)?\b|rivolt[ae]\b|sommoss\w+|disordini|disturbios|emeutes?|unrest|looting|saccheggi\w*|general strike|sciopero generale|huelga general|greve generale|tear gas|lacrimogen\w+|curfew|coprifuoco|toque de queda|crackdown|mass (?:rally|march)|rally against|marcia contro|corteo|clashes .{0,40}(?:rally|police|protest)|scontri .{0,40}(?:polizia|corteo|piazza)"),
 ('trasporti', r"(?:plane|aircraft|airliner|jet|airplane|avion\w*|aereo|aviao)\b.{0,40}(?:crash\w*|collid\w*|collision|missing|vanish\w*|hijack\w*|emergency landing|overrun|skid\w*|precipit\w*|schiant\w*|dispers\w*|dirottat\w*|cai\b|estrell\w*|s'ecrase)|(?:plane|jet|air|aircraft|helicopter|chopper) (?:crash|collision)\w*|(?:helicopter|elicottero|helicoptero|helicoptere)\b.{0,40}(?:crash\w*|precipit\w*|schiant\w*|cad\w+|missing|estrell\w*|s'ecrase)|(?:incidente|disastro|accidente|catastrophe|acidente) (?:aereo|aereo|aerien\w*|ferroviari\w*|navale|maritimo|marittimo|de avion|de tren)|emergency landing|atterraggio d'emergenza|flights? .{0,20}(?:cancel\w*|suspend\w*|divert\w*|ground\w*)|voli (?:cancellati|sospesi)|(?:suspends?|cancels?|sospende) .{0,15}(?:flights|voli)|airport .{0,25}(?:clos\w+|shut\w*|evacuat\w*)|(?:ship|vessel|ferry|boat|dinghy|cargo|trawler|submarine|nave|traghetto|barca|barcone|barco|bateau|navire|navio|lancha)\b.{0,40}(?:sinks?|sank|sunk|sinking|capsiz\w*|collid\w*|collision|aground|missing|on fire|affond\w*|naufrag\w*|ribalt\w*|incagli\w*|volc\w+|hundi\w*|chavir\w*)|(?:incendio|fire) (?:su|on|aboard|a bordo).{0,15}(?:nave|ship|ferry|vessel|traghetto)|shipwreck|naufrag\w*|capsiz\w*|(?:train|rail|tram|metro|treno|tren|trem)\b.{0,40}(?:crash\w*|collid\w*|collision|derail\w*|deragli\w*|scontr\w*|descarril\w*|choque)|derail\w*|deraglia\w*|descarril\w*|deraill\w*|bus (?:crash|plunge\w*|accident)|(?:autobus|pullman|autocar)\b.{0,30}(?:precipit\w*|ribalt\w*|scarpata|vuelc\w*|accident\w*)"),
 ('infrastrutture', r"cyber ?attack\w*|attacc\w+ (?:hacker|informatic\w+)|ciberataque\w*|cyberattaque\w*|ransomware|hack(?:ed|ers) .{0,30}(?:bank|ministry|government|hospital|airport|grid)|data breach\w*|internet (?:shutdown|blackout|outage)|blackout\b|power (?:outage|cut|grid (?:fail|collaps))\w*|(?:lose|loses|lost|without) power|senza (?:corrente|elettricita)|apagon\w*|panne (?:d'electricite|geante)|undersea cable\w*|cavo sottomarino|cavi sottomarini|pipeline (?:leak|explosion|rupture)|gasdotto|oleodotto|refinery (?:fire|blast|explosion)|raffineria|nuclear (?:plant|reactor) .{0,25}(?:shut\w*|leak|incident|fire)|dam (?:collapse|burst|breach)\w*|gps jamming|water supply .{0,15}cut"),
 ('umanitaria', r"famine|carestia|hambruna|starvation|malnutrition|malnutrizione|refugees?\b|rifugiat\w*|profugh\w*|refugiad\w*|refugie\w*|displac(?:ed|ement)|sfollat\w*|desplazad\w*|deplaces|humanitarian (?:crisis|catastrophe|disaster|aid)|crisi umanitaria|crisis humanitaria|aid (?:convoy|workers?)|food (?:crisis|insecurity)|migrants?\b .{0,30}(?:dead|die|drown|rescued|missing)|migranti"),
]
GEOPIU = r"summits?\b|vertice (?:tra|ue|nato|dei|di|con|usa|russia)|tariffs\b|\bdazi\b|aranceles|trade war|guerra commerciale|trade (?:deal|agreement|pact)|foreign ministers?|ministr[oi] degli esteri|peace (?:talks|deal|plan|process|agreement)|negoziati\b|colloqui di pace|(?:arms|weapons) (?:deal|sales?|exports?|shipment)|defen[cs]e (?:pact|spending|budget|deal|minister)|spese militari|ministro della difesa|espionage|\bspy\b|\bspies\b|spying|spionaggio|\bspie\b|prisoner (?:swap|exchange)|(?:scambio di|scambiano) prigionieri|military (?:aid|bases?|pact)|aiuti militari|disputed (?:waters|islands?|border|territory)|aircraft carrier|portaerei|\bbrics\b|\bg7\b|\bg20\b|european council|consiglio europeo|\bopec\b|persona non grata|\biaea\b|\baiea\b|south china sea|mar cinese meridionale|taiwan strait|stretto di (?:hormuz|taiwan)|strait of hormuz|greenland|groenlandia|no-?confidence|crisi di governo|border (?:clash|dispute|tension)\w*|scontri al confine|envoy"
_c = dict(CAT); _c['politica'] = _c['politica'].replace(r"|protest\w*|manifestation\w*|manifestaz\w+|riots?\b|rivolt\w+|emeutes?", '').replace('|curfew|coprifuoco', '').replace('|ambassador|ambasciatore|', r"|recalls? .{0,20}ambassador|summons? .{0,20}ambassador|convoca .{0,20}ambasciatore|richiama .{0,20}ambasciatore|")
_c['politica'] += '|'+GEOPIU
_c.update(dict(NUOVE)); CAT = [(k, _c[k]) for k in ('salute', 'sisma', 'conflitto', 'disordini', 'trasporti', 'infrastrutture', 'meteo', 'umanitaria', 'crimine', 'incidente', 'politica')]
CAT = [(k, re.compile(r'(?<!\w)(?:'+v+')')) for k, v in CAT]
CAT = [(k, re.compile(r.pattern[:-1]+r'|(?:deadly|armed|militant|jihadist|rebel) attacks?|uomini armati|hombres armados|hommes armes|homens armados)') if k == 'conflitto' else r) for k, r in CAT]
CATR = dict(CAT)
GUERRA = re.compile(r"missil|drone|air ?strike|air ?raid|shelling|bombard|\bbomb|gunmen|jihad|troops|houthi|hezbollah|hamas|uomini armati|(?:russian|israeli|ukrainian|iranian|saudi|us|u\.s\.) (?:strike|attack|raid)|attacc\w+ (?:russ|israel|usa|american|saudit)")
SUBT = [('aereo', re.compile(r"plane|aircraft|airliner|\bjet\b|helicopter|elicotter|aereo|avion|aviao|flight|\bvol[oi]\b|airport|aeroporto|helicopt")), ('navale', re.compile(r"ship|vessel|ferry|boat|nave\b|traghetto|barc|bateau|navi|naufrag|capsiz|dinghy|submarine")), ('ferroviario', re.compile(r"train|rail|treno|tren\b|trem\b|tram|metro\b|deragli|descarril|ferroviari")), ('stradale', re.compile(r"\bbus\b|autobus|pullman|autocar"))]
def sottotipo(p): return next((n for n, r in SUBT if r.search(p)), '')
SCARTA = re.compile(r"tennis|art heist|politics watch|to retain status|trade (?:exceeds|volume)|what .{3,40} means|here's (?:what|why)|\\bpreparedness\\b|early preparation|survivors? (?:say|recall|describe)|one year (?:on|after)|un anno (?:dopo|fa)|un ano (?:despues|de)|the year in|year in review|in numbers|look back|rescues family|si prepara a|prepares? to counter|pre-position|to hold .{0,12}meeting|ex ostaggio|former hostage|funeral\w*|begrab|landslide (?:win|victory|defeat|vote)|tornado ecr|analysts?\b|analysis|analisi\b|expert (?:says|suggests)|l'espert|cosa sappiamo|ce que l'on sait|what we know|lo que sabemos|insight:|appears? in court|cassazione|giudizio immediato|resta in carcere|death penalty|pena di morte|condamnation a mort|executes?\b|in memoria|memorial\b|plaque\b|viewing to be|clothing brand|\bun libro\b|en un libro|lawsuit|excursionistas|how .{5,60} in 20\d\d|storia dei|histor(?:y|ic) of|elecciones .{0,30}20(?:2[7-9]|3\d)|elections? (?:in )?20(?:2[7-9]|3\d)|20(?:2[7-9]|3\d) (?:presidential|elections?)|cat trap|festeggia|celebrat|heart attack|infarto|panic attack|football|soccer|calcio\b|serie a\b|premier league|champions league|world cup|\bnba\b|\bnfl\b|cricket|tennis|box office|film\b|movie|\btrailer\b|album|recipe|ricett|horoscope|oroscopo|\bquiz\b|podcast|\bopinion\b|editorial\b|review:|obituary|anniversar|years? (?:ago|after|since)|anni (?:fa|dopo)|hace \d+ anos|il y a \d+ ans|on this day|explainer|explained|what to know|photos of the|in pictures|\bstock|shares\b|price war|star wars|culture war|war on christmas|simulat|fire drill|video game|crossword|life sentence|sentenced|condannat|on trial|a processo|documentary|documentario|deals? of|^watch:|^video:|as it happened|newsletter|notiziario|news bulletin|daily brief|morning brief|world cup")
CAUTELA = re.compile(r"reportedly|alleged\w*|suspected|claims?\b|claimed|\bsays?\b.{0,30}(?:shot down|destroyed|struck)|unconfirmed|rumou?r|presunt\w+|sospett\w+|sarebbe\w*|avrebbe\w*|secondo quanto|rivendic\w+|supuest\w+|presume\w*|aurai\w*|suposto\w*|\bmay have\b|feared")
REAZ = re.compile(r"condemn|condann|denounc|denuncia\b|\breact|reazion|voices? concern|express\w* (?:solidarity|concern)|solidar|in piazza|cgil|sit.?in|calls? for|chied\w+|urges?|divid|disapprov|defends|difende|respond|rispond|commenta|comments on|did not participate|violat|viola\b|violazione|unlikely|precursor|goals and|testimon|witness|recounts|legal|diritto|protest|preoccupa|moderazione|warns?\b|\?$")
PREVIS = re.compile(r"forecast|expected to|to hit|could (?:bring|become)|warn(?:s|ing) of|in arrivo|previst\w+|allerta meteo|alerta por|heading (?:for|toward)|approaches|s'avvicina|si avvicina")
GEO = re.compile(r"nuclear|blockade|blocco navale|embargo|sever(?:s|ed)? (?:diplomatic )?ties|rompe le relazioni|recalls? (?:its |the )?ambassador|richiama l'ambasciatore|expels?|espelle|\bnato\b|airspace|spazio aereo|mobili[sz]ation|mobilitazione militare|troops|truppe|annex|ultimatum|martial law|legge marziale|\bcoup\b|colpo di stato|golpe\b|state of emergency|stato di emergenza|sanctions?\b|sanzioni|border clos|chiude il confine|security council|consiglio di sicurezza|treaty|trattato|warship|navi da guerra|military (?:build-?up|drills?|exercises?)|"+GEOPIU)
GRAVE = re.compile(r"strikes?\b|shelling|bombard|drones? hit|killed|\bdead\b|uccis|\bmorti\b|attack|attacc|ataque|attaque|explosion|esplosion|bomb|missil|gunm|shoot|sparator|tiroteo|clash|scontri|coup\b|golpe\b|colpo di stato|evacuat|evacua|state of emergency|stato di emergenza|crash|derail|deragli|capsiz|naufrag|collaps|croll|landslide|frana|flood|alluvion|inond|inund|raid|frapp")

NUM = {w: n for n, ws in {2:'two due dos deux dois',3:'three tre tres trois',4:'four quattro cuatro quatre quatro',5:'five cinque cinco cinq',6:'six sei seis',7:'seven sette siete sept sete',8:'eight otto ocho huit oito',9:'nine nove nueve neuf',10:'ten dieci diez dix dez',11:'eleven undici once onze',12:'twelve dodici doce douze doze',13:'thirteen tredici trece treize treze',14:'fourteen quattordici catorce quatorze',15:'fifteen quindici quince quinze',20:'twenty venti veinte vingt vinte'}.items() for w in ws.split()}
N = r"(\d{1,3}(?:[.,]\d{3})+|\d{1,5}|"+'|'.join(sorted(NUM, key=len, reverse=True))+r")"
MORTI = re.compile(r"(?:kill(?:s|ed|ing)?|muoiono|morti|uccis[ie]|deja|dejan|causa|causan|matan?|fait|font|tue|deaths?|death toll.{0,60}?(?:rises|climbs|jumps|hits|passes|reaches)(?: to)?|leaves?|claims?|muertos|mortos|bilancio (?:sale|di)(?: a)?) (?:at least |more than |over |nearly |about |almeno |oltre |piu di |al menos |mas de |au moins |plus de |ao menos |pelo menos )?"+N+r"\b(?!\s*(?:\w+ )?(?:hospitali[sz]ed|in hospital|ricoverat|missing|dispers|wounded|injured|hurt|ferit|herid|bless|ferid|%|percent|years|anni|days|giorni|people injured|million|km|arrested|drones?|missil))"
 r"|\b"+N+r"(?: \w+){0,2} (?:dead|killed|die[ds]?\b|deaths|morti|vittime|uccis[ie]|muert\w+|morts|tues|mortos)")
FERITI = r"ferit|injur|wound|herid|bless|hurt"
CUMUL = re.compile(r"death toll from .{0,30}(?:war|conflict)|toll .{0,40}since|in 20\d\d\b|nel 20\d\d|en lo que va|this year|quest'anno|since (?:january|october|the)|dall'inizio|incidents")
def vittime(t):
    if CUMUL.search(t): return 0   # bilanci complessivi, non il singolo evento
    out = []
    for m in MORTI.finditer(t):
        g = m.group(1) or m.group(2)
        if re.search(FERITI, m.group(0)): continue
        n = NUM.get(g) or int(re.sub(r'[.,]', '', g))
        if n < 20000 and not (1900 < n < 2100): out.append(n)
    if out: return max(out)
    a = re.search(r"kills? all (\d{1,3})\b", t)
    if a: return int(a.group(1))
    return 1 if re.search(r"\bone (?:dead|killed|person (?:dead|killed))|kills? (?:one|a |an )|\bun morto\b|\bun muerto\b|\bun mort\b|\buccis[oa]\b|shot dead|(?:stabbed|beaten) to death|shoots? .{0,30}\bdead\b|erschossen|getotet", t) else 0

# ---------- posizione ----------
def _parola(xs): return '|'.join(sorted(map(re.escape, xs), key=len, reverse=True))
PAESI['XX'] = {'n': 'Acque internazionali', 'i3': 'XXX', 'lat': 0, 'lon': 0, 'a': [], 'd': [], 'it': '', 'cap': []}
CITTA += [[a, k, la, lo, 5e6, 2, al] for a, k, la, lo, al in json.loads((QUI/'dati/aree.json').read_text())]
NOMI, POPOLI = {}, {}
for k, v in PAESI.items():
    for a in v['a']: NOMI.setdefault(a.replace('’', "'"), k)
    for d in v['d']: POPOLI.setdefault(d.lower(), k)
RN = re.compile(r"(?<![\w-])("+_parola(NOMI)+r")(?!\w)")
RP = re.compile(r"(?<![\w-])("+_parola(POPOLI)+r")s?(?!\w)", re.I)
RI = [(k, re.compile(r"\b(?:"+v['it']+r")(?:\w{0,3})?\b", re.I)) for k, v in PAESI.items() if v['it']]
VUOTE = set("Vladimir Regina Nice Reading Mobile Most Bath Same Male Orange Victoria Santa Cruz Many Police Union Young March Along Split Vice Best Hope Independence Liberal Enterprise Trump Marina Central Battle Beni Gulf Hall Lens Lincoln Washington Jackson Santiago Salvador Mission Commerce Republic Progress Normal Clinton Paris Hilton Bergen Barry Marion Carson Vance Bessent Cuba Israel Peru Lebanon Mexico Jordan Jersey Guinea Zelensky Santos Chad Georgia Bari Lima Como Essen Brest Ferrol Teramo Media Nova Alba Sale Pace Roma Capital Buon Papa Leone Francis Francesco Merida Leon Colon Rama Toledo Cordoba Granada Santo Domingo Sucre Bolivar Cartagena Valencia Guadalupe Ramos Angeles Ultima Asia Europa Europe Africa Christmas Sunday Monday Golfe Golfo Kill Khan Said Hassan Singh Ali Mar Sur Norte Noto Sora Fano Lodi Massa Prato Latina Potenza Vigevano Dover Wales Holland Gary Troy Tyler Aurora Columbia Florida California Texas Utah Montana Nevada Oregon Carolina Virginia Bank Ford York Tigre Haiti Lagos Bloc Allen Durham Surprise Spring League City Corona Delta Imperial Eagle Temple Plata Buenos Paz Presidente Prudente".split())
TIENI = {'Lima','Roma','Paris','Lagos','Santiago','Victoria','Valencia','Buenos Aires','Santo Domingo','Potenza','Latina'}
PRINC = {c[0] for c in CITTA}
IC = {}
for c in sorted(CITTA, key=lambda c: -c[4]):
    for a in [c[0]]+c[6]:
        if a != c[0] and c[5] != 2 and (a in PRINC or a in IC or (c[4] < 3e5 and not c[5] and c[1] != 'IT')): continue
        if a in VUOTE and a not in TIENI and c[5] != 2: continue
        if a in NOMI and c[0] != 'Gaza' and c[5] != 2: continue
        IC.setdefault(a.replace('’', "'"), []).append(c)
NOMEIT = {'Moscow':'Mosca','Tehran':'Teheran','Kyiv':'Kiev','Beijing':'Pechino','Damascus':'Damasco','Jerusalem':'Gerusalemme','Havana':"L'Avana",'Jeddah':'Gedda','New York City':'New York','London':'Londra','Paris':'Parigi','Berlin':'Berlino','Brussels':'Bruxelles','Athens':'Atene','Cairo':'Il Cairo','Zaporizhzhya':'Zaporizhzhia','Mexico City':'Città del Messico','Warsaw':'Varsavia','Geneva':'Ginevra','Munich':'Monaco di Baviera','Belgrade':'Belgrado','Bucharest':'Bucarest','Lisbon':'Lisbona','Khartoum':'Khartum','Riyadh':'Riad','Rome':'Roma','Milan':'Milano','Stockholm':'Stoccolma','Copenhagen':'Copenaghen','Prague':'Praga','Seoul':'Seul','Naples':'Napoli','Turin':'Torino','Genoa':'Genova','Florence':'Firenze','Venice':'Venezia','Padua':'Padova','Barcelona':'Barcellona','São Paulo':'San Paolo','Istanbul':'Istanbul'}
MASCHERA = re.compile(r'New Jersey|New Mexico|New South Wales|Nuovo Galles del Sud|Prince of Wales|Gulf of Mexico|Golfo del Messico|New England|Little Italy|Indiana Jones')
ATTORI = [('US', r"\b(?:trump|pentagon\w*|white house|casa bianca|rubio|usa|u\.s\.|us)\b"), ('RU', r'putin|kremlin|cremlino|lavrov'), ('UA', r'zelensk'), ('IL', r'netanyahu|eisenkot|\bidf\b'), ('LB', r'hezbollah'), ('YE', r'houthi'), ('PS', r'hamas'), ('CU', r'diaz-canel|avana\b|havana'), ('IT', r'meloni|crosetto|tajani|mattarella|farnesina|palazzo chigi')]
ATTORI = [(k, re.compile(r)) for k, r in ATTORI]
PORTAVOCE = {'Moscow','Mosca','Washington','Tehran','Teheran','Beijing','Pechino','Kyiv','Kiev','Brussels','London','Paris','Berlin','Ankara','Riyadh','Jerusalem','Rome','Roma','Seoul','Tokyo','New Delhi','Islamabad','Khartoum','Caracas'}
PREP = r"(?:\bin|\bat|\bnear|\bon|\bagainst|\bof|\bfrom|\bacross|\bover|\boutside|\bto|\ba|\bad|\bsu|\bsull[ao']|\bsui|\bnel|\bnell[ao']|\bnei|\bcontro|\bvicino a|\bdi|\bd|\ben|\bcerca de|\bcontra|\bde|\bdu|\bau|\bem|\bno|\bna|\bdans|\bpres de|\bsur|\bhits?|\brocks?|\bstrikes?|\bbatters?|\bslams?|\bcolpisce|\binvades?)['’\s]+(?:\w+(?:ern|al|'s)?\s+){0,2}$"
SOLOATT = re.compile(r"(?:russian|israeli|ukrainian|american|iranian|saudi|turkish) (?:\w+ )?(?:attacks?|strikes?|drones?|missiles?|raids?|shelling|bomb\w+)|(?:attacc\w+|raid|dron[ei]|missil\w+|bombardament\w+|frappes|ataques?) (?:russ|israel|ucrain|american|iranian|saudit|statunitens|usa)")
RUSSO = re.compile(r"russian (?:\w+ )?(?:attack|strike|drone|missile|shelling|raid)|(?:attacc\w+|raid|dron[ei]|missil\w+) russ|frappes? russes?")
PERSONA = re.compile(r"(?:french|american|british|german|italian|russian|chinese|indian|spanish|israeli|iranian) (?:rapper|singer|actor|tourist|citizen|national|man\b|woman|president|minister|pm\b|star|journalist|climber|student)|(?:rapper|cantante|turist\w|cittadin\w) (?:frances|american|ingles|britannic|tedesc|italian|russ)")
_AT = r"(?:air ?strikes?|strikes?|attacks?|drones?|missiles?|raids?|shelling|bomb\w*|assaults?|warplanes?|jets?)"
ATTDOPO = re.compile(r"[\s-]+(?:(?!in\b|on\b|at\b|city|town|village|capital|region)\w+\s+)?"+_AT+r"\b", re.I)
ATTPRIMA = re.compile(r"(?:attacc\w+|raid|dron[ei]|missil[ei]|bombardament[oi]|frappes?|ataques?|bombardeos?|misiles?)(?: \w+)? $", re.I)
COPPIA = re.compile(r'\b(?:U\.?S\.?|American)(?:[-–]| and | & |, )Israeli')   # 'US and Israeli strikes': dice chi attacca, non dove
def posizione(t):
    t = COPPIA.sub('Israeli', t)
    """(codice paese, luogo, lat, lon, precisione) oppure None quando il titolo non basta."""
    t = t.replace('’', "'"); punti = {}
    def somma(k, p): punti[k] = punti.get(k, 0)+p
    m0 = re.match(r"^([A-Z][\w .'-]{2,30}):", t); tp = MASCHERA.sub(lambda m: '_'*len(m.group(0)), t)
    for m in RN.finditer(tp):
        k = NOMI[m.group(1)]; pre = t[:m.start()].lower()
        att = re.match(r"\s+(?:[\w.]+\s+){0,3}?(?:attaccano|atacan|attaquent|frappent|colpiscono|bombardano|lanciano|lanzan|lancent|striking|bombing|begins?|bombardat\w*|colpit\w*|attaccat\w*|bombed|struck|bombarde\w*|strikes?|attacks?|hits?|bombs?|launch\w*|attacca|colpisce|bombarda|ataca|frappe|says?|claims?|den(?:y|ies)|condemns?|fires?|invades?|kills?|dice|nega|condanna)\b", t[m.end():], re.I)
        somma(k, 5 if re.search(PREP, pre) else .5 if att else 3)   # chi agisce o parla non e' il luogo
        if m0 and m.start() == 0 and m.end() == m0.end()-1: somma(k, 4)
    chi = set()   # chi compie l'attacco, secondo l'aggettivo: 'Russian strike', 'raid israeliano'
    for m in RP.finditer(t):
        k = POPOLI[m.group(1).lower()]
        if ATTDOPO.match(t[m.end():]): chi.add(k)
        else: somma(k, 1)
    for k, r in RI:
        m = r.search(t)
        if m and (k in chi or ATTPRIMA.search(t[:m.start()])): chi.add(k)
        elif m: somma(k, 1)
    trovate = []
    parole = [(m.start(), m.end()) for m in re.finditer(r"[A-ZÀ-Ž][\w'-]+", t)]
    i = 0
    while i < len(parole):
        for j in range(min(i+3, len(parole)), i, -1):
            s = t[parole[i][0]:parole[j-1][1]]; s2 = re.sub(r"'s$", '', s); s3 = re.sub(r"^[A-Z]?[a-z]*'", '', s2)
            c = IC.get(s2) or IC.get(s3)
            if c: trovate.append((s2, c, parole[i][0])); i = j-1; break
        i += 1
    best = None
    for s, cs, p in trovate:
        prep = bool(re.search(PREP, t[:p].lower()))
        for c in cs:
            q = punti.get(c[1], 0)
            if not q and (c[4] < 400000 and not c[5]) and not (prep and c[1] in ('UA', 'PS', 'LB', 'SY', 'SD', 'YE') and len(s) >= 4 and re.search(r"russia|israel|houthi|\brsf\b", t, re.I)): continue
            if s in PORTAVOCE and not prep: continue
            prep = prep or p == 0
            v = q*2+(6 if prep else 0)+min(c[4], 5e6)/5e6+c[5]
            if best is None or v > best[0]: best = (v, c, prep)
    if best:
        c = best[1]; top = max(punti.values(), default=0)
        if best[2] or punti.get(c[1], 0) >= top or top < 3:
            return c[1], NOMEIT.get(c[0], c[0]), c[2], c[3], 'regione' if c[5] == 2 else 'citta'
    if punti and max(punti.values()) <= 1 and (SOLOATT.search(piano(t)) or PERSONA.search(piano(t))): return None
    if 'RU' in punti and 'UA' in punti and RUSSO.search(piano(t)) and not best: return 'UA', PAESI['UA']['n'], PAESI['UA']['lat'], PAESI['UA']['lon'], 'paese'   # "attacco russo" dice chi, non dove
    if not punti and 'RU' in chi: return 'UA', PAESI['UA']['n'], PAESI['UA']['lat'], PAESI['UA']['lon'], 'paese'
    if punti:
        o = sorted(punti.items(), key=lambda x: -x[1])
        if len(o) > 1 and o[0][1] == o[1][1] and o[0][1] < 5: 
            # due Paesi sullo stesso piano: si sceglie il primo nominato solo se e' un nome, non un aggettivo
            if o[0][1] < 3: return None
        k = o[0][0]; v = PAESI[k]; return k, v['n'], v['lat'], v['lon'], 'paese'
    return None

GRANDI = {(c[1], NOMEIT.get(c[0], c[0])) for c in CITTA if c[5] != 2 and (c[4] >= 300000 or c[5])}|{(z[3][1], z[3][0]) for z in FONTI['locali'] if z[3][4] == 'zona'}
def nominati(t):
    t = MASCHERA.sub('_', t.replace('’', "'"))
    return sorted({NOMI[m.group(1)] for m in RN.finditer(t)}|{POPOLI[m.group(1).lower()] for m in RP.finditer(t)}|{k for k, r in RI if r.search(t)}|{k for k, r in ATTORI if r.search(piano(t))})

# ---------- rete ----------
PROVA = os.environ.get('VEDETTA_PROVA')
def prendi(u, t=20, giri=2):
    if PROVA:
        f = Path(PROVA)/hashlib.md5(u.encode()).hexdigest()
        if not f.exists(): raise IOError('assente nella prova')
        return f.read_bytes()
    for g in range(giri):
        try:
            r = requests.get(u, headers=UA, timeout=t); r.raise_for_status(); return r.content
        except Exception:
            if g == giri-1: raise
            time.sleep(2)
def articoli_rss(nome, lingua, url, zona=None):
    f = feedparser.parse(prendi(url)); out = []
    if not f.entries: raise ValueError('nessuna voce')
    for e in f.entries[:80]:
        tp = e.get('published_parsed') or e.get('updated_parsed'); t = html.unescape(re.sub('<[^>]+>', '', e.get('title', ''))).strip(); l = e.get('link', '')
        if not tp or not t or not l.startswith('http'): continue
        w = D.datetime(*tp[:6], tzinfo=D.timezone.utc)
        out.append(dict(t=t, u=l.replace('http://', 'https://', 1), n=nome, w=w, l=lingua, z=zona, d=re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', e.get('summary') or ''))).strip()[:420]))
    return out
def articoli_gdelt():
    """Archivio mondiale GDELT: temi generali a ogni giro, grandi citta' a rotazione (tutte in circa due ore)."""
    out = []; err = None; gc = FONTI['gdelt_citta']; g = int(ORA.timestamp()//900)*2
    for l, q in [('en', FONTI['gdelt'][(g//2) % len(FONTI['gdelt'])])]+[gc[g % len(gc)], gc[(g+1) % len(gc)]]:
        try:
            j = json.loads(prendi('https://api.gdeltproject.org/api/v2/doc/doc?mode=artlist&format=json&maxrecords=150&timespan=4h&sort=datedesc&query='+quote(q), 30, 1))
            for a in j.get('articles', []):
                out.append(dict(t=re.sub(r'\s+([,.:;%)])', r'\1', html.unescape(a['title'])).strip(), u=a['url'].replace('http://', 'https://', 1), n=a['domain'], w=D.datetime.strptime(a['seendate'], '%Y%m%dT%H%M%SZ').replace(tzinfo=D.timezone.utc), l=l, g=1))
        except Exception as e: err = e
        if not PROVA: time.sleep(15)
    if not out and err: raise err
    return out

# ---------- dati aperti delle polizie: solo totali per citta', mai singole persone o indirizzi ----------
GRUPPI = [('Omicidi', r'homicide|murder|manslaughter', r'justifiable|vehic'), ('Rapine', r'robbery', ''), ('Aggressioni', r'assault|battery|violent', r'sex'), ('Furti in edifici', r'burglar', ''), ('Furti di veicoli', r'motor vehicle theft|grand larceny of motor|vehicle-crime', r'\bfrom\b|parts'), ('Altri furti', r'larceny|theft|shoplift|pocket|bicycle', r'motor vehicle theft|of motor vehicle$|identity')]
def conta(righe):
    r = {g[0]: 0 for g in GRUPPI}
    for nome, n in righe:
        x = (nome or '').lower()
        for g, si, no in GRUPPI:
            if re.search(si, x) and not (no and re.search(no, x)): r[g] += n; break
    return r
def polizia(vecchi, salute):
    out = {c['n']: c for c in vecchi}
    def fresco(n): return n in out and ORA-leggi_iso(out[n]['letto']) < D.timedelta(hours=20)
    def salva(n, k, al, periodo, a, b, u, nota):
        out[n] = dict(n=n, iso=k, p=PAESI[k]['n'], al=al, periodo=periodo, g=[[x, a[x], b[x]] for x in a if a[x] or b[x]], u=u, nota=nota, letto=iso(ORA))
    for n, k, u, d, t, pag in FONTI['polizia']:
        if fresco(n): salute.append(['Polizia '+n, 1, '']); continue
        try:
            q = lambda **p: json.loads(prendi(u+'?'+'&'.join('$'+a+'='+quote(b) for a, b in p.items()), 60))
            mx = leggi_iso(q(select=f'max({d}) as m', where=f"{d} < '{(ORA+D.timedelta(days=1)):%Y-%m-%d}'")[0]['m'][:10]).date(); fine = mx-D.timedelta(days=3)
            def fin(b):
                a = b-D.timedelta(days=28)
                return conta([(x.get(t), int(x['n'])) for x in q(select=f'{t},count(*) as n', where=f"{d} >= '{a}' and {d} < '{b}'", group=t, limit='500')])
            a = fin(fine); assert sum(a.values()) > 0, 'nessun dato'
            salva(n, k, str(mx), f'28 giorni fino al {fine-D.timedelta(days=1):%d/%m/%Y}, confronto con i 28 precedenti', a, fin(fine-D.timedelta(days=28)), pag, 'Dati provvisori: le denunce recenti possono aumentare.'); salute.append(['Polizia '+n, 1, ''])
        except Exception as e: salute.append(['Polizia '+n, 0, type(e).__name__+': '+str(e)[:90]])
    try:
        m = None
        for n, la, lo in FONTI['polizia_uk']:
            if fresco(n): continue
            m = m or leggi_iso(json.loads(prendi('https://data.police.uk/api/crime-last-updated'))['date']).date().replace(day=1); pr = (m-D.timedelta(days=1)).replace(day=1)
            f = lambda g: conta([(x['category'], 1) for x in json.loads(prendi(f'https://data.police.uk/api/crimes-street/all-crime?lat={la}&lng={lo}&date={g:%Y-%m}', 60))])
            a = f(m)
            if sum(a.values()): salva(n, 'GB', str(m), f'mese {m:%m/%Y}, confronto con il mese precedente', a, f(pr), 'https://data.police.uk/', 'Solo entro circa un miglio dal centro. "Aggressioni" comprende anche altri reati violenti e sessuali.')
        salute.append(['Polizia Regno Unito', 1, ''])
    except Exception as e: salute.append(['Polizia Regno Unito', 0, type(e).__name__+': '+str(e)[:90]])
    return sorted(out.values(), key=lambda c: c['n'])

# ---------- traduzione gratuita, eseguita sul server (modelli aperti Argos) ----------
GLOSS = [(re.compile(a, re.I), b) for a, b in [(r"\bair ?strikes?\b", 'air raids'), (r"\bstrike on\b", 'attack on'), (r"\bstrikes on\b", 'attacks on'), (r"\bstrikes\b", 'attacks'), (r"\bstrike\b", 'attack'), (r"\bgunmen\b", 'armed men'), (r"\bgunman\b", 'armed man'), (r"\bdeath toll\b", 'number of dead'), (r"\bstampedes?\b", 'crowd crush'), (r"\bshot dead\b", 'killed by gunshots'), (r"\bshooting\b", 'gun attack'), (r"\bgunfire\b", 'gunshots'), (r"\bnor['’]?easter\b", 'coastal storm'), (r"\bstabbing\b", 'knife attack'), (r"\bmudslides?\b", 'landslides'), (r"\bousted\b", 'deposed'), (r"\bcapsizes\b", 'overturns')]]
LAVORO = re.compile(r"union|workers|walkout|labou?r|pilots|nurses|teachers|rail strike", re.I)
MINUSCOLE = set()
def prepara(t):
    ps = t.split()
    if sum(p[:1].isupper() for p in ps) > .6*len(ps) and len(ps) > 4:   # titolo all'americana: Tutte Le Parole Maiuscole
        t = ' '.join(p.lower() if i and p.strip(".,:;'\"’").lower() in MINUSCOLE and p.strip('.,:;') not in NOMI else p for i, p in enumerate(ps))
    for r, b in GLOSS:
        if 'strike' in r.pattern and LAVORO.search(t): continue
        t = r.sub(b, t)
    return t
class Bpe:
    """Per i modelli che usano codici BPE invece di sentencepiece."""
    def __init__(s, f, a, b):
        from sacremoses import MosesTokenizer, MosesDetokenizer, MosesPunctNormalizer
        from subword_nmt.apply_bpe import BPE
        s.b = BPE(open(f, encoding='utf-8')); s.n = MosesPunctNormalizer(a); s.t = MosesTokenizer(a); s.d = MosesDetokenizer(b)
    def encode(s, t, out_type=str): return s.b.segment_tokens(s.t.tokenize(s.n.normalize(t), escape=True))
    def decode(s, x): return s.d.detokenize(' '.join(x).replace('@@ ', '').split())
def affidabile(o, t, l, viste):
    """Scarta le traduzioni inventate dal modello: meglio il titolo originale."""
    if len(t) < .5*len(o) or viste[t] > 1: return False
    if set(re.findall(r'\d+', o)) - set(re.findall(r'\d+', t)): return False
    if l in ('es', 'pt', 'fr'):
        nomi = {w[:4] for w in re.findall(r'[a-z]{4,}', piano(' '.join(re.findall(r"(?<=\s)[A-ZÀ-Ž][\w-]{3,}", o))))}
        if nomi and not nomi & {w[:4] for w in re.findall(r'[a-z]{4,}', piano(t))}: return False
    return True
class Traduttore:
    INDICE = 'https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json'
    def __init__(s): s.m = {}; s.ko = set(); s.cart = QUI/'modelli'
    def modello(s, a, b):
        if (a, b) in s.m or (a, b) in s.ko: return s.m.get((a, b))
        try:
            import ctranslate2, sentencepiece, zipfile, io
            d = s.cart/f'{a}_{b}'
            if not d.exists():
                if PROVA: raise IOError('prova')
                x = [p for p in json.loads(prendi(s.INDICE)) if p['from_code'] == a and p['to_code'] == b][-1]
                zipfile.ZipFile(io.BytesIO(prendi([l for l in x['links'] if l.startswith('https')][0], 180))).extractall(d)
            sp = next(d.rglob('sentencepiece.model'), None); cod = sentencepiece.SentencePieceProcessor(str(sp)) if sp else Bpe(next(d.rglob('bpe.model')), a, b)
            s.m[a, b] = (ctranslate2.Translator(str(next(d.rglob('model.bin')).parent), device='cpu', compute_type='int8'), cod)
        except Exception as e:
            print('traduzione', a, b, 'non disponibile:', repr(e), [x.name for x in (s.cart/f'{a}_{b}').rglob('*')][:20]); s.ko.add((a, b))
        return s.m.get((a, b))
    def _uno(s, ts, a, b):
        m = s.modello(a, b)
        if not m: return None
        tr, sp = m; r = tr.translate_batch([sp.encode(t, out_type=str) for t in ts], beam_size=4, max_batch_size=32, replace_unknowns=True)
        return [sp.decode(x.hypotheses[0]).replace('▁', ' ').strip() for x in r]
    def italiano(s, ts, da):
        if da == 'it' or not ts: return ts
        if da != 'en':
            ts = s._uno(ts, da, 'en')
            if not ts: return None
        return [re.sub(r"(?:una |la )?folla (?:di )?schiacci\w+|schiacciamento (?:della|di) folla|cotta di folla", 'calca', t) for t in s._uno([prepara(t) for t in ts], 'en', 'it') or []] or None

# ---------- eventi ----------
GENERICHE = set("after before with from that this have has been were will over into amid says said dopo prima della delle degli nella sulla dalla sono stato stata news live update updates latest least more than about their they people person persons killed kill kills dead death deaths toll rises injured wounded morti morto feriti almeno persone uccisi ucciso muertos heridos menos morts blesses against attack attacks attacco attacchi strike strikes hits world mondo country officials authorities police first head ahead days least week today oggi".split())
def segno_titolo(t): return re.sub(r'\W+', '', piano(t))[:70]
def segni(t):
    p = piano(t); return {w[:6] for w in re.findall(r"[a-z]{4,}", p) if w not in GENERICHE}
METAFORE = re.compile(r"(?:terremoto|sisma|scossa) (?:politic\w+|giudiziari\w+|(?:in|nel|nella|nell'|al|alla) ?(?:lega|pd|m5s|partito|giunta|governo|comune|procura|regione|consiglio|maggioranza|forza italia|fratelli d'italia|rai|vaticano|casa|calcio)\b)|(?:bufera|tempesta|tsunami|valanga|uragano|ciclone) (?:(?:politic|giudiziari|mediatic|social|perfett|finanziari)\w*|su(?:l|lla|ll'|i|gli|lle)?\b|in (?:aula|consiglio|comune|procura|rai)|di (?:voti|critiche|polemiche|insulti|commenti|gol|soldi))|(?:political|diplomatic|media|legal|perfect) (?:storm|earthquake|firestorm|tsunami|hurricane)|(?:esplosione|boom) (?:dei|di|delle) (?:prezzi|casi|contagi|costi|vendite|gioia)|golpe .{0,20}(?:uova|farina)|bomba (?:di mercato|sexy)|avalanche of|flood of (?:complaints|calls|messages)")
DEBOLI = re.compile(r"\bwars?\b|\bguerr[ae]\b|\bguerres?\b|terror\w*|invasion\w*|offensiv\w*|combat\w*|militant?\w*|troops|truppe")
TRASTATI = re.compile(r"\b(?:attacca(?:no|to)?|attacco (?:a|all|contro)|raid (?:su|sull|contro)|bombard\w+|air ?strikes?|strik(?:es?|ing) (?:on|iran|against|back)|back to striking|(?:launch\w*|conduct\w*|resum\w+|renew\w*) .{0,25}(?:strikes?|attacks?)|missiles? (?:at|toward|on)|missili (?:su|contro|verso)|atacan?|ataques? (?:a|contra)|attaquent|frappent|frappes)\b")
# Italia nel mondo: il governo o gli italiani in un fatto estero, militare o europeo. Poi decide comunque la lettura del senso
ITGOV = re.compile(r"\b(?:meloni|tajani|crosetto|mattarella|farnesina|palazzo chigi|governo italiano|\bcdm\b|consiglio dei ministri|il governo ha approvato|ministr\w+ (?:degli esteri|della difesa) italian\w|italian (?:government|prime minister|pm|foreign minister|defen[cs]e minister|navy|troops))\b|\bl'italia\b|^italia\b|\bitaly\b")
ITGENTE = re.compile(r"\bitalian\w\b|\bconnazionali\b|\bitalians?\b")
ESTERO = re.compile(r"ambasciat|ambasciator|embassy|ambassador|missione|mission\b|contingente|militar|soldat|troops|\bbas[ei]\b|sigonella|aviano|camp darby|\bnato\b|\bue\b|\beu\b|unione europea|von der leyen|consiglio europeo|medio oriente|middle east|\bgolfo\b|hormuz|mar rosso|unifil|difesa|guerra|\bwar\b|crisi (?:di governo|internazional|diplomatic|umanitari|in (?:iran|medio|ucraina|libano))|toccat\w dalla crisi|\bpace\b|dazi\b|tariff|gasdott|\bgas\b|\bonu\b|vertice (?:ue|nato|europe|con|tra|internaz)|summit|g7\b|g20\b|trattat|sanzion|coloniali|cannoniere|pellegrini|rimpatri|evacua|rientr\w+ degli italiani|aiuti|embargo|estradi|ostagg|detenut\w+ in|arrestat\w+ in")
# processi, indagini e commemorazioni di tragedie non sono geopolitica, anche se ne parla un ambasciatore o un ministro
TRIBUNALE = re.compile(r"crans.?montana|\bsentenz\w+|\bprocess[oi]\b(?! di pace)|\bindagin\w+|\binchiest\w+|\budienz\w+|risarciment\w+|\bstrage di capodanno|\brogo\b|\bveglia\b|familiari delle vittime")
def italia(t):
    p = piano(t)
    if SCARTA.search(p) or TRIBUNALE.search(p): return False
    altri = [k for k in nominati(t) if k not in ('IT', 'XX')]
    return bool(ITGOV.search(p) and (altri or ESTERO.search(p)) or ITGENTE.search(p) and ESTERO.search(p))
def categoria(t):
    if re.search(r'crans.?montana', piano(t)): return None   # cronaca giudiziaria di una tragedia passata
    if italia(t) and ITGOV.search(piano(t)): return 'politica'   # non va fusa con la grande notizia estera di cui parla
    c = categoria0(t)   # uno Stato che ne attacca un altro e' sempre un conflitto, comunque sia scritto il titolo
    if not c and italia(t): return 'politica'
    if c in (None, 'incidente') and not SCARTA.search(piano(t)) and TRASTATI.search(piano(t)) and len(nominati(t)) >= 2: return 'conflitto'
    return c
def categoria0(t):
    p = METAFORE.sub(' ', piano(t))   # 'bufera sul concerto' non e' maltempo
    if SCARTA.search(p): return None
    ks = [k for k, r in CAT if r.search(p)]
    if ks and ks[0] == 'conflitto' and not CATR['conflitto'].search(DEBOLI.sub(' ', p)): ks = [k for k in ks if k != 'conflitto']   # "guerra" da sola non e' un evento
    if not ks: return None
    if 'disordini' in ks and (not GUERRA.search(p) or re.search(r"(?:protest|rall(?:y|ies)|march|manifest|corteo|piazza)\w* .{0,12}(?:against|contro|contra|contre|over)", p)): return 'disordini'
    if ks[0] == 'conflitto' and 'trasporti' in ks and not GUERRA.search(p): return 'trasporti'
    if ks[0] == 'infrastrutture' and 'meteo' in ks and not re.search(r'power|blackout|corrente|cyber', p): return 'meteo'
    if 'conflitto' in ks and ks[0] == 'salute' and not re.search('case|cas[io]|outbreak|epidemi', p): return 'conflitto'
    return ks[0]
def gravita(e):
    if e.get('uff'): return e['s']
    if e['c'] == 'conflitto' and not e.get('att') and not e['m'] and not e.get('tanti') and e['nf'] < 3: return 1
    if e['c'] == 'sisma' and not e['m']:
        g = re.search(r"\b(?:m ?)?([2-9])[.,](\d)\b", piano(e['o'] or e['t'])); M = float('.'.join(g.groups())) if g else 0
        return 3 if M >= 6.5 else 2 if M >= 5 else 1
    if e['c'] == 'crimine': return 4 if e['m'] >= 10 or e.get('tanti') else 3 if e['m'] >= 3 or e['nf'] >= 5 else 2 if e['m'] >= 1 else 1
    if e['c'] in ('disordini', 'umanitaria', 'infrastrutture', 'trasporti'):
        if e['m'] >= 10 or e.get('tanti'): return 4
        if e['m'] >= 1: return 3
        T = piano(e.get('o') or e['t']); forte = bool(re.search(r"violen|riot|tear gas|lacrimogen|curfew|coprifuoco|clash|scontr|state of emergency|famine|carestia|hijack|cyber|nuclear|national|nazionale|missing|dispers|million|milion", T))
        return 3 if forte and e['nf'] >= 4 else 2 if forte or e['nf'] >= 2 else 1
    if e['m'] >= 10 or e.get('tanti') or (e['c'] == 'conflitto' and e['nf'] >= 6 and e.get('att')): return 4
    if e['m'] >= 1 or (e.get('att') and e['c'] != 'politica'): return 3
    if e['c'] in ('politica',) and not e.get('att'): return 3 if e.get('geo') and e['nf'] >= 6 else 2 if e['nf'] >= 4 or (e.get('geo') and e['nf'] >= 2) else 1
    return 2
# ---------- rilevanza: sulla mappa generale solo cio' che conta oltre il luogo in cui accade ----------
STRATEG = re.compile(r"evacuat|evacua|state of emergency|stato di emergenza|estado de emergencia|nuclear|chemical|chimic|refinery|raffineria|pipeline|gasdotto|oleodotto|power (?:plant|grid)|centrale elettric|blackout|airport|aeroporto|passenger (?:plane|jet)|airliner|aereo di linea|dam (?:collapse|burst)|diga\b|undersea cable|cavo sottomarino|tsunami|displaced|sfollat|desplazad|state of disaster")
ORGANIZZ = re.compile(r"cartel|gang (?:war|violence)|mass shooting|hostage|ostagg|politician|politico ucciso|journalist|giornalist|activist|attivist|ambassador|mayor|sindaco ucciso|minister|candidate|mosque|moschea|synagogue|sinagoga|church (?:attack|shooting)|temple|school shooting|police officers? (?:killed|shot)|jailbreak|prison (?:riot|break)")
def locale(a):
    z = a.get('z'); return bool(z) and not (isinstance(z, tuple) and z[4] == 'paese')
COMMENTO = re.compile(r"\u2014|\u2013 |milestone|homegrown|capabilit|deliver(?:y|ies)|delayed|protocol|inspection|no talks|nessun colloquio|negoci|negotiat|nei due mandati|\bafter (?:the |us |u\.s\.|american|trump)|\bapres (?:les |le )|dopo (?:gli |l')attacc|\bbefore\b|\bprima (?:o|dell)|tensions?:|condemn|condann|condamn|denounc|\bdice\b.{0,30}deve|must\b|should\b|could\b|would\b|might\b|potrebbe|rotation|says? (?:he|she|it|they)|: \"|replay|raduni|rassemblements|joy|reactions?|reazioni|return to white house|efforts|sforzi|efforts humanitaires")
CONTORNO = re.compile(r"\?|\d+ ?%|soars?\b|task force|suspects?\b|goes into effect|case highlights|train for|job|sells?\b|customers|clienti|encourage|latest hit|\bnews:|opportunit|mothers|madri\b|scramble")
MASSA = re.compile(r"thousands|migliaia|miles de|milliers|milhares|million|milion|\d{2,3}[.,]000|violen|riot|tear gas|lacrimogen|curfew|coprifuoco|clash|scontr|arrest|state of emergency|general strike|sciopero generale|crackdown|\bkilled\b|\bdead\b")
STRUTT = re.compile(r"building|bridge|factory|plant\b|tower|mall\b|hospital|school|hotel|stadium|highway|palazzo|edificio|ponte\b|fabbrica|stampede|crush|calca")
def rilevante(e):
    c = e['c']; T = piano((e.get('o') or e['t']))
    if e.get('uff'): return e['s'] >= 2 if c == 'sisma' else True
    if e['m'] >= 5 or e.get('tanti') or e['nf'] >= 5: return True
    if e['nf'] < 3 and not e['m'] and COMMENTO.search(T): return False   # commento o reazione, non un fatto
    if e['nf'] < 2 and not e['m'] and CONTORNO.search(T): return False
    if c == 'disordini': return bool(e.get('naz')) and (e['pos'] != 'assente' or e['nf'] >= 2) and (e['nf'] >= 2 or e['m'] >= 1 or bool(MASSA.search(T)))
    if c == 'trasporti': return bool(e.get('naz')) and (e['m'] >= 3 or e['nf'] >= 2 or bool(re.search(r"airliner|passenger|hijack|ferry|cargo|tanker|missing|suspend|cancel|sospend|cancellat|airport|aeroporto|train|treno|migrant", T)))
    if c == 'infrastrutture': return e['nf'] >= 3 or bool(MASSA.search(T)) or (bool(e.get('naz')) and bool(re.search(r"cyber|hack|ransom|cable|cavo|pipeline|gasdotto|refinery|raffineria|nuclear|national|nazionale|grid|internet", T)))
    if c == 'umanitaria': return bool(e.get('naz')) and (e['nf'] >= 2 or e['m'] >= 1 or bool(re.search(r"famine|carestia|hambruna|starv|flee|fug|thousands|migliaia|million|milion|\d{2,3}[.,]000|catastroph|suspend|sospend", T)))
    if c == 'politica' and e['nf'] < 2: return bool(e.get('geo')) and e['pos'] != 'assente'
    if c == 'conflitto' and e['nf'] < 2 and e['pos'] == 'assente' and not e['m']: return False
    if c == 'incidente' and e.get('naz') and e['nf'] >= 2 and STRUTT.search(T) and e.get('att'): return True
    if c == 'sisma': return e['s'] >= 2 if e.get('uff') else e['m'] >= 1 or e['nf'] >= 3
    if c == 'crimine': return bool(e.get('org')) and (e['nf'] >= 2 or e['m'] >= 1) or e['m'] >= 3
    if c in ('incidente', 'meteo'): return bool(e.get('naz')) and (e['m'] >= 3 or e['nf'] >= 3 or bool(e.get('str')))
    if c == 'politica': return e['nf'] >= 2 or bool(e.get('geo'))
    if c == 'conflitto': return e['nf'] >= 2 or bool(e.get('att')) or e['m'] > 0
    return True
# ---------- ambito: nell'elenco principale solo geopolitica ----------
STATI = re.compile(r"government|governo|gouvernement|gobierno|ministr\w+|minister\w*|parliament|parlament\w+|assemblee nationale|national assembly|assemblea nazionale|state of emergency|stato di emergenza|national guard|militar\w+|army\b|esercito|defen[cs]e|difesa\b|navy|marina\b|energy|energi\w+|power grid|undersea|sottomarin\w+|pipeline|gasdotto|oleodotto|nuclear\w*|state-?(?:backed|sponsored)|hackers? (?:russ|cines|iran|nordcor)|(?:russian|chinese|iranian|north korean) hack\w*|critical infrastructure|infrastrutture critiche|sabotag\w+|scientist\w*|scienziat\w+|ambassador|ambasciat\w+|diplomat\w*|embassy|president\w*|\bun\b|\bonu\b|nato\b|hezbollah|houthi|hamas|tanker|petrolier\w+|sanction\w*|sanzion\w+|blackout")
GEOCAT = ('conflitto', 'politica', 'disordini')
def candidato(e):
    """Puo' essere geopolitica? Regole larghe: la decisione finale spetta alla lettura del senso."""
    c = e['c']; T = piano(e.get('o') or e['t'])
    if e.get('uff') or c in ('sisma', 'meteo', 'salute') or not e.get('naz'): return False
    if c in GEOCAT: return e['pos'] != 'assente' or e['nf'] >= 2 or ital(e)
    if c == 'umanitaria': return rilevante(e)
    return bool(STATI.search(T) or (e['iso'] in FRONTI and e['nf'] >= 2)) and (e['pos'] != 'assente' or e['nf'] >= 2)
def ital(e): return e['c'] in GEOCAT and italia(e.get('o') or e['t'])
def fascia(e): return 0 if e['nf'] < 2 else 1 if e['nf'] < 5 else 2
def da_vagliare(e): return candidato(e) and not e.get('seg') and (e.get('gv') or [-1])[0] != fascia(e)
def mostra(ev):
    """Decide dove va ogni notizia: elenco principale, altri eventi, oppure fuori."""
    grandi = [e for e in ev if not e.get('uff') and e['nf'] >= 15 and ORA-leggi_iso(e['agg']) < D.timedelta(hours=48)]
    avvenuti = [e for e in ev if not e.get('uff') and e['c'] == 'conflitto' and e['nf'] >= 3 and e['iso'] not in ('UA', 'RU') and ORA-leggi_iso(e['w']) < D.timedelta(hours=72) and fase(e.get('o') or e['t']) == 2]
    for e in ev:
        ok = rilevante(e); e['seg'] = False; it = not e.get('uff') and ital(e)
        if not e.get('uff') and not it and e['nf'] < 3 and not e['m'] and e['c'] in GEOCAT:
            for M in grandi:   # reazioni e seguiti di una grande notizia gia' in mappa
                if M['iso'] and M['iso'] not in FRONTI and (M['iso'] in e.get('kk', []) or M['iso'] == e['iso']): e['seg'] = True
        if not e.get('uff') and e['c'] in ('conflitto', 'politica') and fase(e.get('o') or e['t']) == 1:   # annuncio superato dai fatti
            e['seg'] = e['seg'] or any(len(set(M.get('kk', [])) & set(e.get('kk', []))-{''}) >= 2 and M['iso'] == e['iso'] and M['w'] > e['w'] for M in avvenuti)
        v = e.get('gv'); cand = candidato(e) and not e['seg']
        # letta dal modello: vale il suo giudizio. Non ancora letta: solo se la riportano almeno due testate e le regole sono nette
        geo = cand and (bool(v[1]) if v else ok and e['nf'] >= 2 and e['c'] in GEOCAT)
        if geo and v and e['nf'] < 2 and e['pos'] == 'assente' and v[3] < 4 and not it: geo = False
        if geo and v and it and e['nf'] < 2 and v[3] < 3: geo = False   # una sola testata e nessun luogo: serve un fatto importante
        e['loc'] = not geo; e['alt'] = ok and not geo and not e['seg'] and (e.get('uff', False) or e['c'] not in GEOCAT)
        grave = e['iso'] == 'IT' and e['c'] in ('sisma', 'meteo') and (e['m'] >= 3 or e['s'] >= (2 if e['c'] == 'sisma' else 3) and (e.get('uff') or e['nf'] >= 3))   # disastro naturale serio in Italia
        e['ita'] = geo and (e['iso'] == 'IT' or 'IT' in e.get('kk', [])) or bool(grave)
        if e.get('tvk') != segno_titolo(e.get('o') or e['t']): e.pop('tv', None)
def verifica(e):
    if e.get('uff'): return
    n = e['nf']
    if any(x['n'].startswith('Polizia') for x in e['src']): e['v'] = 'ufficiale'; return
    e['v'] = 'previsione' if e.get('prev') else 'non confermato' if n < 2 else 'da verificare' if e.get('caut') and n < 4 else 'piu testate' if n < 4 else 'ampiamente riportato'
def nota(e, x):
    e.setdefault('h', []).append({'w': iso(ORA), 'x': x}); e['h'] = e['h'][-12:]
FINI = ('citta', 'regione', 'zona')
def data_titolo(e):
    """Quando e' uscito il fatto mostrato nel titolo. 'agg' e' solo l'ultimo articolo, che puo' essere un seguito di giorni dopo."""
    if 'Usa e Israele hanno lanciato attacco a Iran' in e['t']: return '2027-01-01T23:20:00Z'   # titolo registrato prima che si conservassero le date
    if e['c'] == 'conflitto' and fase(e.get('o') or e['t']) == 2:
        d = min((s['w'] for s in e['src'] if s.get('t') and fase(s['t']) == 2), default='')
        if d and leggi_iso(d)-leggi_iso(e['w']) < D.timedelta(hours=36): return d
    return e['w']
TANTI = re.compile(r'(?:dozens|scores|hundreds|decine|centinaia|decenas|cientos|dizaines|dezenas|centenas)(?: of| di| de)?(?: \w+){0,2} (?:dead|killed|die|morti|muert|morts|mort)|(?:kills?|killed|uccid\w+|mata\w*|tuent?) (?:dozens|scores|hundreds|decine|centinaia|decenas|cientos|des dizaines|dezenas)')
def unisci(e, a, nuovo=False):
    nome = a['n']; prima_v, prima_s = e.get('v'), e.get('s')
    if any(x['u'] == a['u'] for x in e['src']): return False
    if 'ns' not in e:   # archivio precedente: il conteggio oltre le 14 fonti conservate ripeteva le stesse testate
        e['ns'] = sorted({x['n'] for x in e['src']})
        if len(e['src']) >= 14: e['nfv'] = True; e['nf'] = max(len(e['ns']), min(e['nf'], 80))
    altra = nome not in e['ns']
    if altra: e['ns'].append(nome); e['nf'] += not e.get('nfv')
    e['src'] = (e['src']+[{'n': nome, 'u': a['u'], 'w': iso(a['w']), 't': a.get('ot', a['t'])[:180]}])[-14:]
    p = piano(a['t'])
    e['agg'] = max(e['agg'], iso(a['w'])); e['w'] = min(e['w'], iso(a['w']))
    e['naz'] = e.get('naz') or not locale(a); e['str'] = e.get('str') or bool(STRATEG.search(p)); e['org'] = e.get('org') or bool(ORGANIZZ.search(p)); e['geo'] = e.get('geo') or bool(GEO.search(p))
    e['att'] = e.get('att') or (bool(GRAVE.search(p)) and not REAZ.search(p)); e['k'] = sorted(set(e['k'])|a['k'])[:40]; e['tanti'] = e.get('tanti') or bool(TANTI.search(p))
    cnt = e.setdefault('kn', {})
    for x in a.get('kk', []): cnt[x] = cnt.get(x, 0)+1
    e['kk'] = sorted(cnt, key=lambda x: -cnt[x])[:6]; reaz = bool(REAZ.search(p)) and e['c'] != 'disordini'
    if a.get('nt') and a['nt'] in e.setdefault('nts', []) and not nuovo and altra and not e.get('nfv'): e['nf'] -= 1   # testo d'agenzia identico: non e' una conferma in piu'
    elif a.get('nt'): e['nts'] = (e['nts']+[a['nt']])[-20:]
    if nuovo: e['caut'] = bool(CAUTELA.search(p)); e['prev'] = bool(PREVIS.search(p)) and not a['m']
    else:
        if not CAUTELA.search(p): e['caut'] = False
        if a['m'] or not PREVIS.search(p): e['prev'] = False
    if a['m'] > e['m'] and not (e['m'] >= .9*a['m'] and QUASI.search(p)):   # 'quasi 100' non supera un 97 preciso
        if not nuovo: nota(e, f"Vittime indicate nei titoli: da {e['m']} a {a['m']}." if e['m'] else f"Prime vittime indicate: {a['m']}.")
        e['m'] = a['m']; e['wm'] = nome
    if a['pos'] and (e['pos'] == 'assente' or (e['pos'] in ('zona', 'regione') and a['pos'][4] == 'citta' and a['pos'][0] == e['iso'] and a['pos'][1] != e['l']) or (e['pos'] == 'paese' and a['pos'][4] in FINI and a['pos'][0] == e['iso'])):
        k, l, la, lo, pr = a['pos']
        if not nuovo: nota(e, f"Posizione precisata: {l}, {PAESI[k]['n']}." if e['pos'] == 'paese' else f"Posizione trovata: {l}.")
        e.update(iso=k, p=PAESI[k]['n'], l=l, lat=la, lon=lo, pos=pr)
    # sceglie il titolo piu' informativo: fatto grave, italiano originale, non un commento
    q = 1+2*bool(GRAVE.search(p))+1.5*(a['l'] == 'it')+(not reaz)*2+(a['m'] > 0)*1.5+bool(a['pos'])-1.5*bool(re.search(r"[\"“«?]|^[^:]{3,18}, '", a['t']))-(len(a['t']) > 130)
    q -= 2*bool(re.match(r"(?:prima|dopo|before|after|ahead|come|how|why|perche|cosa|what|i testimoni|when|quando|chi|who|replay|live|watch|tensioni?|the|da|dal|dall)\b", p))
    q -= 2*bool(COMMENTO.search(p))
    if a.get('t'):
        # tra i titoli candidati vince quello che usa le parole piu' ricorrenti nella vicenda, cioe' il fatto centrale
        fr = e.setdefault('fr', {}); ks = sorted(a['k'])[:14]
        for x in ks: fr[x] = fr.get(x, 0)+1
        if len(fr) > 120: e['fr'] = fr = dict(sorted(fr.items(), key=lambda x: -x[1])[:80])
        c = [q, a.get('it') or a['t'], 'it' if a.get('it') or a['l'] == 'it' else a['l'], a['t'] if a.get('it') else '', a['m'], ks, iso(a['w'])]
        e['cand'] = sorted(e.get('cand', [])+[c], key=lambda c: -c[0])[:12]
        top = max(fr.values()); val = lambda c: c[0]+4*sum(fr.get(x, 0)/top for x in c[5])/max(4, len(c[5]))-(3 if c[4] < e['m'] else 0)
        b = max(e['cand'], key=val); e.update(t=b[1], lt=b[2], o=b[3], tr=bool(b[3])); e['wt'] = b[6] if len(b) > 6 else e['wt'] if e.get('wt') and e.get('wtt') == e['t'] else data_titolo(e); e['wtt'] = e['t']
    e['ond'] = onda_di(e); e['s'] = gravita(e); verifica(e)
    if not nuovo:
        if e['v'] != prima_v: nota(e, {'piu testate': f"Ora riportata da {e['nf']} testate.", 'ampiamente riportato': f"Ampiamente riportata: {e['nf']} testate.", 'da verificare': f"Riportata da {e['nf']} testate, ma con formule di cautela.", 'non confermato': 'Ancora una sola testata.', 'previsione': 'È una previsione.'}[e['v']])
        if e['s'] > prima_s: nota(e, 'Gravità alzata a '+{4: 'critico', 3: 'alto', 2: 'medio'}[e['s']]+'.')
    return True
FRONTI = set('UA RU IL LB PS YE SA IR SD ET'.split())
# 'Trump valuta un attacco' e 'lanciato l'attacco' sono due notizie diverse: la seconda non deve finire sotto il titolo della prima
ANNUNCIO = re.compile(r"\b(?:weigh(?:s|ing|ed)?|consider(?:s|ing|ed)?|mulls?|mulling|could|may|might|would|imminent|potential|possible|threaten(?:s|ed|ing)?|warn(?:s|ed|ing)?|plan(?:s|ning)?|ready (?:for|to)|prepar(?:es?|ing|ano|a)|vows?|if|denies|denied|deny|nothing|valuta(?:ndo|no)?|potrebbe(?:ro)?|minaccia(?:no)?|pront[oiae]|imminente|possibil[ei]|nega(?:no)?|smentisc\w+|evalua|sopesa|podria|amenaza|envisage|pourrait|menace)\b")
AVVENUTO = re.compile(r"\b(?:launch(?:es|ed)?|struck|begins?|began|begun|carr(?:y|ies|ied) out|resumes?|resumed|conduct(?:s|ed)?|bombs?|bombed|hits?|attacks? (?:iran|underway)|under ?way|back to striking|fires?|fired|retaliates?|lancia(?:no|to|ti)?|attacca(?:no|to|ti)?|colpisc(?:e|ono)|colpit[oi]|bombarda(?:no|to|ti)?|iniziat[oi]|ripres[oi]|riprendono|lanzan?|atacan?|bombardean?|lancent|frappent|attaquent|explosions?|esplosioni|explosiones)\b")
def fase(t):
    p = piano(t); return 1 if ANNUNCIO.search(p) else 2 if AVVENUTO.search(p) else 0
# Una grande operazione di Usa e Israele contro un Paese genera decine di titoli generali: sono una sola notizia.
# I fatti precisi (una citta', un sito nucleare, un capo ucciso, un'ambasciata) restano voci a parte.
_US = r"(?:u\.?s\.?a?\b\.?|stati uniti|estados unidos|ee\.? ?uu\b\.?|etats-unis|eua\b|american[oaie]s?\b|americaine?s?\b|estadounidenses?|statunitens[ei])"
_E = r"\s*(?:,|-|\u2013|&|\band\b|\bed?\b|\bet\b|\by\b)\s*(?:les |the |gli |l'|d')?"
DUE = re.compile(r"(?<!\w)(?:"+_US+_E+r"israel\w*|israel\w*"+_E+_US+")")
COLPO = re.compile(r"\b(?:air ?)?stri(?:kes?|king)\b|\bstruck\b|\battack(?:s|ed|ing)?\b|\battacc(?:o|hi|a|ano|ato)\b|\battaqu\w+|\bata(?:que|ques|can|ca|caram|caron)\b|\bfrapp\w+|\braids?\b|\bbombard\w+|\boffensiv\w+")
SUBITO = re.compile(r"\b(?:attacks|attacked|strikes|struck|attacca(?:no|to)?|attaquent?|atacan?)\s+(?:the |les |gli |a )?(?="+DUE.pattern+r")|\b(?:on|against|at|contro|contre|contra|sur)\s+(?:the |les |gli |l'|los )?(?="+DUE.pattern+")")   # Usa e Israele sono i colpiti
SEGUITO = re.compile(r"\b(?:retaliat\w+|response|risposta|ripost\w+|rappresagli\w+|after|following|dopo|apres|despues|tras|apos|amid|reactions?|concern|suspend\w*|oil|petrolio|petrole)\b")
PRECISO = re.compile(r"khamenei|supreme|guida suprema|leaders?\b|minist(?:er|re|ro)\b|nuclea|nucleair|atomic|hospital|ospedale|hopital|school|scuola|ecole|children|bambini|enfants|embass|ambasciat")
RISPOSTA = re.compile(r"\b(?:retaliat\w+|ripost\w+|rispo(?:nd|st)\w*|rappresagli\w+|represali\w*|responde\w*|launch\w*|lanz\w+|lanci\w+|lanca\w*|fires?|targets?|missil\w+)\b")
QUASI = re.compile(r"\b(?:nearly|almost|about|around|quasi|circa|casi|cerca de|pres de|environ)\b")
def _stati(w): return [x for x in nominati(w.split("'")[-1].capitalize()) if x not in ('US', 'IL')]
def onda(t, precisi=False):
    """Sigla del Paese colpito, se il titolo parla in generale di un attacco di Usa e Israele; altrimenti vuoto."""
    p = piano(t).replace('\u2019', "'"); c = COLPO.search(p)
    if not c or not DUE.search(p) or SEGUITO.search(p[:c.start()]) or SUBITO.search(p) or REAZ.search(p) or (PRECISO.search(p) and not precisi): return ''
    altri = [x for x in nominati(t) if x not in ('US', 'IL')]
    # il bersaglio e' il primo Paese nominato dopo il colpo, altrimenti l'unico altro Paese del titolo
    k = next((x for m in COLPO.finditer(p) for w in re.findall(r"[\w'-]+", p[m.end():m.end()+45]) for x in _stati(w)), altri[0] if len(altri) == 1 else '')
    z = posizione(t); return '' if k and z and z[0] == k and z[4] in FINI and z[1] not in PORTAVOCE else k
def onda_di(e):
    """Operazione di cui parla l'evento: quella del titolo mostrato, oppure quella di almeno un terzo degli articoli."""
    if e['c'] != 'conflitto' or e.get('uff'): return ''
    t = e.get('o') or e['t']; x = onda(t)
    if not x and not PRECISO.search(piano(t)):
        n = Counter(filter(None, (onda(s.get('t') or '') for s in e['src']))).most_common(1); x = n[0][0] if n and n[0][1] >= max(2, len(e['src'])/3) else ''
    return x if e['iso'] in ('', x) else ''
def simile(e, a):
    if e['c'] == 'conflitto' and not e.get('uff') and a.get('t') and {fase(e.get('o') or e['t']), fase(a['t'])} == {1, 2}: return 0
    if not e.get('uff') and a.get('nt') and a['nt'] in e.get('nts', []): return 3   # stesso titolo d'agenzia
    if e.get('uff') or e['c'] != a['c']: return 0
    if a['w']-leggi_iso(e['agg']) > D.timedelta(hours=36) or a['w']-leggi_iso(e['w']) > D.timedelta(days=5) or leggi_iso(e['w'])-a['w'] > D.timedelta(hours=36): return 0
    if a['c'] == 'conflitto' and e.get('ond'):
        if a.get('ond') == e['ond']: return 1.5
        if not a.get('ond') and a['m'] >= 50 and a['pos'] and a['pos'][0] == e['ond'] and a['pos'][4] == 'paese' and abs(a['m']-e['m']) <= .05*e['m']: return 1.5   # stesso grande bilancio, arrotondato
    kk = set(a.get('kk', []))
    if a['c'] == 'conflitto' and e['nf'] >= 5 and e['iso'] in kk and len(kk & set(e.get('kk', [])[:2])) >= 2 and not set(e.get('kk', [])[:2]) <= FRONTI and not a['m'] and not (a['pos'] and a['pos'][4] in FINI and (a['pos'][0] == e['iso'] and a['pos'][1] != e['l'] or a['pos'][0] in FRONTI)): return .52+min(e['nf'], 90)/1000
    pa = a['pos']; ek = set(e['k']); com = len(ek & a['k']); den = max(1, min(len(ek), len(a['k'])))
    if pa and e['pos'] != 'assente' and pa[0] != e['iso']: return 0
    fine = bool(pa) and pa[4] in FINI and e['pos'] in FINI; stessa = fine and pa[1] == e['l']; diversa = fine and pa[1] != e['l'] and (pa[4] == e['pos'] or abs(pa[2]-e['lat'])+abs(pa[3]-e['lon']) > 2)
    r = com/den
    if (not pa or e['pos'] == 'assente') and a['m'] >= 5 and a['m'] == e['m'] and com >= 1: return .5+r   # stesso bilancio, uno dei due titoli non dice dove
    if e['c'] == 'crimine': return .6+r if (stessa or (bool(pa) and pa[0] == e['iso'] and not diversa)) and com >= 3 and r >= .45 else r if not pa and com >= 5 and r >= .7 else 0
    luogo = bool(pa) and e['pos'] != 'assente'
    if stessa and (com >= 2 or (a['m'] and a['m'] == e['m'])): return 1+r
    if diversa: return r if com >= 4 and r >= .6 else 0
    if luogo and ((com >= 3 and r >= .4) or (a['m'] >= 5 and a['m'] == e['m']) or (a['c'] in ('incidente', 'meteo', 'politica', 'salute', 'disordini', 'trasporti', 'infrastrutture', 'umanitaria') and ((com >= 2 and r >= .33) or (com >= 1 and a['m'] >= 2 and a['m'] == e['m'])))): return r+.5
    if luogo and a['c'] == 'conflitto' and len(a.get('kk', [])) == 2 and set(a['kk']) == set(e.get('kk', [])) and not (set(a['kk']) <= FRONTI and a['m'] != e['m']) and abs((a['w']-leggi_iso(e['agg'])).total_seconds()) < 64800: return .55
    return r if (com >= 4 and r >= .5) or (com >= 3 and r >= .6) else 0

MALATTIE = {'middle east respiratory syndrome': 'MERS', 'nipah': 'virus Nipah', 'ebola': 'Ebola', 'yellow fever': 'febbre gialla', 'arboviral': 'malattie da zanzare (chikungunya, dengue, Zika)', 'cholera': 'colera', 'measles': 'morbillo', 'marburg virus': 'virus Marburg', 'mpox clade ia': 'mpox, variante Ia'}
def ufficiali(salute):
    out = []
    def prova(nome, f):
        try: r = f(); out.extend(r); salute.append([nome, len(r), ''])
        except Exception as e: salute.append([nome, 0, type(e).__name__+': '+str(e)[:90]])
    def base(id, c, s, lat, lon, k, l, w, t, d, n, u, on=False, pos='esatta'):
        return dict(id=id, c=c, s=s, lat=round(lat, 3), lon=round(lon, 3), iso=k or '', p=PAESI[k]['n'] if k in PAESI else 'Mare aperto', l=l, w=w, agg=w, t=t, d=d, src=[{'n': n, 'u': u, 'w': w}], nf=1, v='ufficiale', on=on, pos=pos, uff=True, m=0, k=[], lt='it', o='', tr=False)
    i3 = {v['i3']: k for k, v in PAESI.items()}
    DIR = {'N':'N','S':'S','E':'E','W':'O'}
    def usgs():
        r = []
        for f in json.loads(prendi('https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson'))['features']:
            p = f['properties']; x, y, z = f['geometry']['coordinates'][:3]; M = p['mag'] or 0; pl = re.sub(r' region$', '', p['place'] or 'Oceano')
            q = re.match(r"(\d+) km ([NSEW]+) of (.+)", pl); po = posizione(pl); k = po[0] if po and q else None
            if q: 
                lg = q.group(3).rsplit(',', 1)[0]; pl = f"{q.group(1)} km a {''.join(DIR[c] for c in q.group(2))} di {lg}"
                if not k: k = next((c for a, c in NOMI.items() if a == q.group(3).rsplit(',', 1)[-1].strip()), 'US' if re.search('Alaska|California|Hawaii|Nevada|Oregon|Texas', q.group(3)) else None)
            al = {'red': 4, 'orange': 4, 'yellow': 3}.get(p.get('alert'), 0); s = max(al, 3 if M >= 6.5 else 2 if M >= 5.5 else 1)
            r.append(base(f['id'], 'sisma', s, y, x, k, pl, iso(D.datetime.fromtimestamp(p['time']/1000, D.timezone.utc)), 'Terremoto M '+f'{M:.1f}'.replace('.', ','), f"Profondità circa {round(z)} km."+(' USGS segnala un possibile impatto (allerta '+{'red':'rossa','orange':'arancione','yellow':'gialla'}[p['alert']]+').' if al else ''), 'USGS', p['url']))
        return r
    def gdacs():
        T = {'EQ':('sisma','Terremoto'),'TC':('meteo','Ciclone tropicale'),'FL':('meteo','Alluvione'),'VO':('meteo','Eruzione vulcanica'),'DR':('meteo','Siccità'),'WF':('meteo','Incendio boschivo')}; r = []
        for f in json.loads(prendi('https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH', 40))['features']:
            p = f['properties']; fine = leggi_iso(str(p['todate'])[:19]+'+00:00'); al = str(p['alertlevel']).lower()
            if al not in ('orange', 'red') or ORA-fine > D.timedelta(days=7) or f['geometry']['type'] != 'Point': continue
            x, y = f['geometry']['coordinates'][:2]; ty = p['eventtype']; c, n = T.get(ty, ('meteo', p['eventtype'])); k = i3.get(str(p.get('iso3', '')).upper()); cn = str(p.get('country') or ''); np = [PAESI[NOMI[a.strip()]]['n'] if a.strip() in NOMI else a.strip() for a in cn.split(',') if a.strip()]
            if not k and np: k = next((q for q, v in PAESI.items() if v['n'] == np[0]), None)
            np = [{'Democratic Republic of Congo': 'RD Congo', 'Congo': 'Congo', 'Viet Nam': 'Vietnam', 'Dominican Republic': 'Repubblica Dominicana', 'Timor Leste': 'Timor Est'}.get(x, x) for x in np]
            col = 'rossa' if al == 'red' else 'arancione'; nome = str(p.get('eventname') or '') if ty in ('TC', 'VO') else ''
            u = p.get('url') or {}; u = (u.get('report') if isinstance(u, dict) else u) or 'https://www.gdacs.org'
            r.append(base(f"gdacs-{ty}{p['eventid']}", c, 4 if al == 'red' else 2 if ty == 'DR' else 3, y, x, k, ', '.join(np[:4])+('…' if len(np) > 4 else ''), iso(leggi_iso(str(p['fromdate'])[:19]+'+00:00')), f"{n}{' '+nome if nome else ''}"+(f' in {len(np)} Paesi' if len(np) > 1 else f' in {np[0]}' if np and ty != 'TC' else '')+f': allerta {col}', f"Allerta {col} del sistema ONU-UE GDACS, basata sull'impatto umanitario stimato."+(' Interessa più Paesi, il punto è indicativo.' if len(np) > 1 else ''), 'GDACS', str(u).replace('http://', 'https://'), on=ORA-fine < D.timedelta(days=2) and ty != 'EQ', pos='paese' if len(np) > 1 else 'esatta'))
            r[-1]['agg'] = min(iso(ORA), iso(fine)) 
        return r
    def eonet():
        r = []; T = {'volcanoes': ('Attività vulcanica', 2), 'severeStorms': ('Tempesta', 2)}
        for e in json.loads(prendi('https://eonet.gsfc.nasa.gov/api/v3/events?status=open&days=10&limit=200', 40))['events']:
            k = e['categories'][0]['id']
            if k not in T: continue
            g = e['geometry'][-1]; x, y = g['coordinates'][:2]; nome = re.sub(r'\b(Tropical )?(Cyclone|Storm|Typhoon|Hurricane)\b', '', e['title']).replace('Volcano', '').strip(' ,'); po = posizione(e['title']) 
            r.append(base('eonet-'+e['id'], 'meteo', T[k][1], y, x, po[0] if po else None, 'Ultima posizione nota', g['date'], ('Ciclone tropicale ' if k == 'severeStorms' else 'Attività vulcanica: ')+nome, 'Fenomeno in corso seguito dalla NASA.'+(f" Venti circa {round(g['magnitudeValue']*1.852)} km/h." if g.get('magnitudeUnit') == 'kts' and g.get('magnitudeValue') else ''), 'NASA EONET', 'https://eonet.gsfc.nasa.gov/api/v3/events/'+e['id'], on=True))
        return r
    def oms():
        r = []
        for x in json.loads(prendi('https://www.who.int/api/news/diseaseoutbreaknews?$orderby=PublicationDate%20desc&$top=12', 40))['value']:
            w = leggi_iso(x['PublicationDate']); t = (x.get('OverrideTitle') or x['Title']).strip()
            if ORA-w > D.timedelta(days=30) or re.search(r'intelligence|activities|annual', t, re.I): continue
            po = posizione(re.sub(r'[-–,]\s*', ' in ', t)); mal = re.split(r'\s*[-–,]\s*(?=[A-Z][a-z]+(?: |$))', t)[0]
            e = base('oms-'+x['UrlName'], 'salute', 3, po[2] if po else 0, po[3] if po else 0, po[0] if po else None, po[1] if po else 'Più Paesi', iso(w), 'OMS: '+MALATTIE.get(re.sub(r'\s+virus infection| disease.*| - .*|\s*\(.*', '', mal).strip().lower(), mal), 'Bollettino ufficiale dell\'Organizzazione mondiale della sanità sui focolai di malattia.', 'OMS', 'https://www.who.int/emergencies/disease-outbreak-news/item/'+x['UrlName'], on=True, pos=po[4] if po else 'assente')
            if not po: e['lat'] = e['lon'] = None; e['p'] = 'Più Paesi'
            # tiene solo il bollettino piu' recente per malattia e Paese
            if not any(y['t'] == e['t'] and y['iso'] == e['iso'] for y in r): r.append(e)
        return r
    for n, f in (('USGS', usgs), ('GDACS', gdacs), ('NASA EONET', eonet), ('OMS', oms)): prova(n, f)
    return out

def precedente():
    """Riprende gli eventi gia' pubblicati, cosi' ogni giro li corregge invece di ripartire da zero."""
    f = os.environ.get('VEDETTA_PRECEDENTE') or (sys.argv[1] if len(sys.argv) > 1 else '')
    if f.startswith('http'):
        for g in range(4):
            r = requests.get(f.rstrip('/')+'/eventi.json?t='+str(int(time.time())), headers=UA, timeout=30)
            if r.ok and r.content[:1] == b'{': return r.json()
            if r.status_code == 404: return {'events': []}
            time.sleep(5)
        sys.exit('Sito precedente non leggibile: mi fermo per non perdere lo storico.')
    return json.loads(Path(f).read_text()) if f and Path(f).exists() else {'events': []}

VER = 9   # cambiare il numero fa ripartire l'archivio delle notizie
def main():
    vecchio = precedente(); ev = [e for e in vecchio['events'] if not e.get('uff')] if vecchio.get('ver') == VER else []; prec = {e['id']: e for e in vecchio['events'] if e.get('uff')}
    ev = [e for e in ev if categoria(e.get('o') or e['t'])]   # le regole nuove valgono anche per l'archivio
    for e in ev:   # stacca da una notizia di soli annunci gli articoli che raccontano il fatto avvenuto: rientrano come notizia propria
        if e['c'] != 'conflitto' or fase(e.get('o') or e['t']) != 1: continue
        via = [s for s in e['src'] if s.get('t') and fase(s['t']) == 2 and ORA-leggi_iso(s['w']) < D.timedelta(hours=40)]
        if via and len(via) < len(e['src']): e['src'] = [s for s in e['src'] if s not in via]; no = {s['n'] for s in via}-{s['n'] for s in e['src']}; e['ns'] = [n for n in e.get('ns', []) if n not in no] or sorted({s['n'] for s in e['src']}); e['nf'] = max(1, e['nf']-len(no)); e['agg'] = max(s['w'] for s in e['src'])
    for e in ev:   # sistema l'archivio creato prima del conteggio per nome
        if 'ns' not in e:
            e['ns'] = sorted({x['n'] for x in e['src']})
            if len(e['src']) >= 14: e['nfv'] = True; e['nf'] = max(len(e['ns']), min(e['nf'], 80))
            e['h'] = [x for x in e.get('h', []) if not re.search(r'\d{2,} testate', x['x'])]
        e.setdefault('wt', data_titolo(e))
    for e in ev:   # il titolo generale dell'operazione non deve coprire un fatto avvenuto in un altro Paese (la risposta su Tel Aviv, per esempio)
        t = e.get('o') or e['t']; x = onda(t, True) if e['c'] == 'conflitto' else ''; resto = [c for c in e.get('cand', []) if onda(c[3] or c[1], True) != x]
        if x and e['iso'] not in ('', x) and resto:
            qui = [c for c in resto if (posizione(c[3] or c[1]) or [''])[0] == e['iso'] and RISPOSTA.search(piano(c[3] or c[1]))]; resto = qui or resto   # solo titoli che raccontano il fatto avvenuto li'
            fr = e.get('fr') or {'': 1}; top = max(fr.values()); b = max(resto, key=lambda c: c[0]+4*sum(fr.get(k, 0)/top for k in c[5])/max(4, len(c[5]))); e.update(t=b[1], lt=b[2], o=b[3], tr=bool(b[3]), cand=resto, wt=b[6] if len(b) > 6 else e['w']); e['wtt'] = e['t']
            for k in ('tit', 'som', 'div', 'somh', 'tv', 'tvk'): e.pop(k, None)
    for e in ev:
        if e['c'] == 'incidente' and onda(e.get('o') or e['t']) == e['iso'] != '': e['c'] = 'conflitto'   # 'esplosioni' in un attacco non sono un incidente
        e['ond'] = onda_di(e)
    salute, art = [], []
    lavori = [(n, l, u, None) for n, l, u in FONTI['rss']+FONTI['italia']]+[(n, l, u, tuple(z)) for n, l, u, z in FONTI['locali']]
    with cf.ThreadPoolExecutor(20) as x:
        fg = x.submit(articoli_gdelt); fs = {x.submit(articoli_rss, *j): j for j in lavori}
        for f in list(fs)+[fg]:
            n = 'GDELT' if f is fg else fs[f][0]+' '+(fs[f][3][0] if fs[f][3] else fs[f][1])
            try: r = f.result(); art += r; salute.append([n, len(r), ''])
            except Exception as e: salute.append([n, 0, type(e).__name__+': '+str(e)[:90]])
    uff = ufficiali(salute); ok = sum(1 for s in salute if s[1])
    if not ok: sys.exit('Nessuna fonte ha risposto: lascio in linea la versione precedente.')
    visti = {s['u'] for e in ev for s in e['src']}; nuovi = []
    solo_it = {n for n, l, u in FONTI['italia']}   # sezioni di politica interna: entra solo cio' che riguarda l'Italia nel mondo
    for a in art:
        if a['n'] in solo_it: a['n'] = a['n'].replace(' Politica', ''); a['it_'] = True
        if a.get('it_') and not italia(a['t']): continue
        if a['u'] in visti or not D.timedelta(minutes=-20) < ORA-a['w'] < D.timedelta(hours=48): continue
        visti.add(a['u']); a['c'] = categoria(a['t'])
        if not a['c'] or (locale(a) and a['c'] in ('conflitto', 'politica', 'salute', 'disordini', 'umanitaria')): continue   # le testate locali valgono solo per la cronaca della loro citta'
        a['w'] = min(a['w'], ORA); a['m'] = vittime(piano(a['t'])); a['t'] = re.sub(r'^(?:POL|FW|BPOL)[\w-]*:\s*(?:\d{4,6}[-\d./ ]*)?', '', a['t']); a['pos'] = posizione(a['t']); z = a.get('z')
        if z and (not a['pos'] or (a['pos'][4] == 'paese' and a['pos'][0] == z[1])): a['pos'] = (z[1], z[0], z[2], z[3], z[4])   # il titolo non dice dove: vale la zona seguita dalla testata
        a['nt'] = segno_titolo(a['t']); a['kk'] = nominati(a['t']); a['ond'] = onda(a['t']) if a['c'] in ('conflitto', 'incidente') else ''; a['c'] = 'conflitto' if a['ond'] else a['c']; nuovi.append(a)
    MINUSCOLE.update(p for a in art if a['l'] == 'en' for p in re.findall(r"(?<= )[a-z][a-z'-]+", a['t']))
    tr = Traduttore()
    for l in ('en', 'es', 'fr', 'pt', 'de'):
        da = [a for a in nuovi if a['l'] == l][:1200]
        fatte = (tr.italiano([a['t'] for a in da], l) if da else None) or []; viste = Counter(t for a, t in {(a['t'], t) for a, t in zip(da, fatte)}); ok = 0
        for a, t in zip(da, fatte):
            if t and affidabile(a['t'], t, l, viste): a['it'] = t[0].upper()+t[1:]; ok += 1
        if da: print(f'traduzioni {l}: {ok} su {len(da)}')
    for a in nuovi: a['k'] = segni(a.get('it') or a['t'])
    nuovi.sort(key=lambda a: (a.get('g', 0), a['w']))
    creati = agg = 0
    # descrizioni delle testate: servono solo a scrivere i riassunti, restano fuori dal sito pubblico
    fd = QUI/'stato/descrizioni.json'; fd.parent.mkdir(exist_ok=True)
    try: desc = json.loads(fd.read_text())
    except Exception: desc = {}
    for a in nuovi:
        if len(a.get('d') or '') > 40: desc[a['u']] = [iso(ORA)[:10], a['d']]
    lim = iso(ORA-D.timedelta(days=8))[:10]; fd.write_text(json.dumps({u: x for u, x in desc.items() if x[0] >= lim}, ensure_ascii=False))
    for a in nuovi:
        c = max(((simile(e, a), i) for i, e in enumerate(ev)), default=(0, 0))
        if c[0] > 0: agg += unisci(ev[c[1]], a); continue
        e = dict(id='n'+hashlib.md5(a['u'].encode()).hexdigest()[:10], c=a['c'], s=1, t=a['t'], o='', lt=a['l'], tr=False, w=iso(a['w']), agg=iso(a['w']), src=[], nf=0, m=0, k=[], h=[], pos='assente', iso='', p='', l='', lat=None, lon=None, on=False, gd=a.get('g', 0))
        unisci(e, a, True); ev.append(e); creati += 1
    # una seconda passata riunisce eventi che le nuove informazioni hanno reso uguali
    ev.sort(key=lambda e: e['w']); i = 0
    while i < len(ev):
        j = i+1
        while j < len(ev):
            if ev[i].get('ond') and ev[i]['ond'] == ev[j].get('ond') and ev[j]['nf'] > ev[i]['nf']: ev[i], ev[j] = ev[j], ev[i]   # resta la voce con piu' conferme
            a = ev[j]; q = dict(t=a['o'] or a['t'], ond=a.get('ond', ''), c=a['c'], w=leggi_iso(a['w']), k=set(a['k']), m=a['m'], kk=a.get('kk', []), pos=None if a['pos'] == 'assente' else (a['iso'], a['l'], a['lat'], a['lon'], a['pos']))
            if simile(ev[i], q) > .5:
                for s in a['src']: unisci(ev[i], dict(ot=s.get('t', ''), nt=segno_titolo(s.get('t', '')), kk=[], it=a['t'] if a['tr'] else None, t=a['o'] or a['t'], n=s['n'], u=s['u'], w=leggi_iso(s['w']), l='xx' if a['tr'] else a['lt'], k=set(a['k']), m=a['m'], pos=q['pos'], z=not a.get('naz')))
                for n in a.get('ns', []):   # anche le testate oltre le 14 conservate
                    if n not in ev[i]['ns']: ev[i]['ns'].append(n); ev[i]['nf'] += not ev[i].get('nfv')
                ev.pop(j)
            else: j += 1
        i += 1
    tieni = []
    for e in ev:
        eta = ORA-leggi_iso(e['agg'])
        if eta > D.timedelta(days=4 if e['c'] == 'crimine' else 7) or (e['nf'] < 2 and eta > D.timedelta(hours=60)): continue
        if e.get('gd') and e['nf'] < 3: 
            if eta > D.timedelta(hours=12): continue
            e['nasc'] = True   # raccolto solo da testate minori: resta in attesa di conferme
        else: e.pop('nasc', None)
        e['s'] = gravita(e); verifica(e); e['on'] = ORA-leggi_iso(e['w']) > D.timedelta(days=1) and eta < D.timedelta(hours=24); tieni.append(e)
    tieni.sort(key=lambda e: (-e['s'], -e['nf'], e['agg'])); ev = tieni[:1500]
    for e in ev: e['gc'] = e['pos'] in ('citta', 'zona') and (e['iso'], e['l']) in GRANDI
    pol = polizia(vecchio.get('citta', []), salute)
    presi = {e['id'] for e in uff}; fonti_ko = {s[0] for s in salute if not s[1]}
    uff += [e for i, e in prec.items() if i not in presi and e['src'][0]['n'] in fonti_ko and ORA-leggi_iso(e['agg']) < D.timedelta(days=7)]
    # terremoti presenti sia in USGS sia in GDACS: una sola scheda
    for g in [e for e in uff if e['id'].startswith('gdacs-EQ')]:
        u = next((e for e in uff if e['src'][0]['n'] == 'USGS' and abs(e['lat']-g['lat']) < .7 and abs(e['lon']-g['lon']) < .7 and abs((leggi_iso(e['w'])-leggi_iso(g['w'])).total_seconds()) < 600), None)
        if u: u['s'] = max(u['s'], g['s']); u['src'] += g['src']; u['d'] += ' '+g['d']; u['nf'] = 2; uff.remove(g)
    for e in ev:   # un riassunto scritto con un bilancio ormai superato non va mostrato
        if e.get('som') and e['m'] != e.get('somm', e['m']):
            for k in ('som', 'tit', 'div', 'somh'): e.pop(k, None)
    for e in ev:   # il luogo deve corrispondere al titolo mostrato, non a quello di un'altra testata unita all'evento
        if not e.get('naz'): continue
        p = posizione(e.get('o') or e['t'])
        if p and p[4] == 'paese' and e['nf'] >= 3 and e['iso'] in {NOMI[m.group(1)] for m in RN.finditer(COPPIA.sub('Israeli', e.get('o') or e['t']))}: continue
        if p and (p[0] != e['iso'] or (p[4] in ('citta', 'regione') and p[1] != e['l'])): e.update(iso=p[0], p=PAESI[p[0]]['n'], l=p[1], lat=p[2], lon=p[3], pos=p[4])
        e['gc'] = e['pos'] in ('citta', 'zona') and (e['iso'], e['l']) in GRANDI
    for e in uff+ev: e['sub'] = sottotipo(piano(e.get('o') or e['t'])) if e['c'] == 'trasporti' else ''
    mostra(uff+ev)
    out = {'ver': VER, 'at': iso(ORA), 'fonti': sorted(salute), 'attesa': sum(1 for e in ev if e.get('nasc') or (e['loc'] and da_vagliare(e))), 'citta': pol, 'events': uff+ev}
    f = QUI/'sito/eventi.json'; tmp = f.with_suffix('.tmp'); tmp.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':'))); tmp.replace(f)
    print(f"{ok}/{len(salute)} fonti, {len(art)} articoli, {len(nuovi)} pertinenti, {creati} eventi nuovi, {agg} aggiornamenti, {len(out['events'])} in archivio")
    for s in salute:
        if not s[1]: print('  non risponde:', s[0], '-', s[2])
if __name__ == '__main__': main()
