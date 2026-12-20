# Telegram news bot: new Finviz headlines for the Shariah list (universe.txt), labeled positive/negative/neutral.
# Secrets: FINVIZ_TOKEN, NEWS_TG_TOKEN, TG_CHAT; optional ANTHROPIC_API_KEY (AI labels), else keyword rules.
import csv, io, os, re, json, urllib.request, datetime as dt
from zoneinfo import ZoneInfo
U = [l.strip() for l in open('universe.txt') if l.strip()]
FV = os.environ['FINVIZ_TOKEN']; TG = os.environ['NEWS_TG_TOKEN']; CHAT = os.environ['TG_CHAT']
txt = urllib.request.urlopen(f"https://elite.finviz.com/news_export.ashx?v=3&t={','.join(U)}&auth={FV}", timeout=60).read().decode('utf-8', 'replace')
items = [r for r in csv.DictReader(io.StringIO(txt)) if r.get('Url')]
os.makedirs('sent', exist_ok=True); SEEN = 'sent/news_seen.txt'
first = not os.path.exists(SEEN)
seen = open(SEEN).read().split('\n') if not first else []
sset = set(seen)
new = [r for r in items if r['Url'] not in sset]
new.sort(key=lambda r: r['Date'])
FORCE = os.environ.get('FORCE') == '1'
if FORCE: first = False; new = items[:3]

NEG = r"offering|dilut|reverse split|delist|nasdaq notice|non-?compliance|bankrupt|chapter 11|going concern|lawsuit|class action|investigat|downgrade|cuts? guidance|lowers? guidance|misses|net loss widen|resign|terminat|recall|halt|default|warrant|at-the-market|atm program|shelf|layoff|restat|fda (rejects|complete response)|crl\b|fails?|decline"
POS = r"contract|award|order|approv|partnership|agreement|acquire|record|beats?|raises? guidance|upgrade|launch|expan|patent|grant|clearance|wins?|selected|milestone|profit|surge|buyback|repurchase|dividend|strategic"
def kw(title):
    t = title.lower()
    n = bool(re.search(NEG, t)); p = bool(re.search(POS, t))
    if n and not p: return 'neg', ''
    if p and not n: return 'pos', ''
    return 'neu', ''

def ai(batch):
    import anthropic
    client = anthropic.Anthropic()
    lines = '\n'.join(f"{i}. [{r['Ticker']}] {r['Title']}" for i, r in enumerate(batch))
    prompt = ("You label stock news headlines for a small-cap trader. For each numbered headline, decide if it is likely "
              "positive, negative or neutral for that company's share price (offerings/dilution, reverse splits, delisting notices "
              "are negative). Give a short reason in Saudi Arabic (max 12 words). Reply with only a JSON array of objects "
              '{"i": number, "label": "pos"|"neg"|"neu", "why": string}.\n\n' + lines)
    resp = client.beta.messages.create(
        model='claude-opus-5-5', max_tokens=4000, output_config={'effort': 'low'},
        betas=['server-side-fallback-2026-07-01'], fallbacks='default',
        messages=[{'role': 'user', 'content': prompt}])
    if resp.stop_reason == 'refusal': raise RuntimeError('refusal')
    text = ''.join(b.text for b in resp.content if b.type == 'text')
    arr = json.loads(text[text.index('['): text.rindex(']') + 1])
    return {int(o['i']): (o['label'], o.get('why', '')) for o in arr}

if first:
    print('first run: marking', len(items), 'existing items as seen')
elif new:
    labels = {}
    if os.environ.get('ANTHROPIC_API_KEY'):
        try: labels = ai(new)
        except Exception as e:
            print('AI failed, using keywords:', e)
            if FORCE: raise
    icon = {'pos': '🟢 إيجابي', 'neg': '🔴 سلبي', 'neu': '⚪ محايد'}
    for i, r in enumerate(new):
        lab, why = labels.get(i) or kw(r['Title'])
        if not FORCE:
            day = dt.datetime.now(ZoneInfo('America/New_York')).date()
            LF = f'sent/news_labels_{day}.json'
            L = json.load(open(LF)) if os.path.exists(LF) else {}
            L.setdefault(r['Ticker'], []).append(lab); json.dump(L, open(LF, 'w'))
        msg = ('🧪 تجربة\n' if FORCE else '') + f"{icon.get(lab, '⚪ محايد')} | {r['Ticker']}\n{r['Title']}\n" + (f"💬 {why}\n" if why else '') + f"🕐 {r['Date']} نيويورك | {r['Source']}\n{r['Url']}"
        data = json.dumps({'chat_id': CHAT, 'text': msg, 'disable_web_page_preview': True}).encode()
        urllib.request.urlopen(urllib.request.Request(f'https://api.telegram.org/bot{TG}/sendMessage', data, {'Content-Type': 'application/json'}), timeout=30).read()
if FORCE: raise SystemExit
seen = (seen + [r['Url'] for r in (items if first else new)])[-3000:]
open(SEEN, 'w').write('\n'.join(x for x in seen if x))
print(len(items), 'items,', 0 if first else len(new), 'sent')
