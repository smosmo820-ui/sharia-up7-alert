# Telegram "7%" bot: alert when a Shariah stock ($30M-$2B list in universe.txt) is up >= 7% today.
# Runs every 5 min from GitHub Actions. Secrets: FINVIZ_TOKEN, TELEGRAM_TOKEN, TG_CHAT (env). Sent tickers kept in sent/<date>.txt.
import csv, io, os, json, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
UP = float(os.environ.get('UP_ALERT', '7'))
now = dt.datetime.now(ZoneInfo('America/New_York'))
m = now.hour * 60 + now.minute
FORCE = os.environ.get('FORCE') == '1'
if not FORCE and (now.weekday() >= 5) or not FORCE and not (570 <= m <= 965): print('market closed', now); raise SystemExit
# Market-open check from data: skip holidays, early closes and pre-open (latest IWM 5-min bar must be today and fresh)
if not FORCE:
    _b = urllib.request.urlopen('https://elite.finviz.com/quote_export.ashx?t=IWM&p=i5&auth=' + os.environ['FINVIZ_TOKEN'], timeout=60).read().decode().strip().split('\n')
    _reg = [l for l in _b[1:] if '09:30' <= l[11:16] < '16:00']
    _last = _reg[-1] if _reg else ''
    if not _last.startswith(now.strftime('%m/%d/%Y')): print('market closed today (holiday)'); raise SystemExit
    _lm = int(_last[11:13]) * 60 + int(_last[14:16])
    if m - _lm > 20: print('market closed (early close / no fresh bars)'); raise SystemExit
U = [l.strip() for l in open('universe.txt') if l.strip()]
url = ('https://elite.finviz.com/export/screener?type=stocks&v=141&f=ta_change_u7&t=' + ','.join(U)
       + '&auth=' + os.environ['FINVIZ_TOKEN'])
rows = list(csv.DictReader(io.StringIO(urllib.request.urlopen(url, timeout=60).read().decode('utf-8', 'replace'))))
os.makedirs('sent', exist_ok=True)
fn = f'sent/{now.date()}.txt'
sent = set(open(fn).read().split()) if os.path.exists(fn) else set()
new = []
for r in rows:
    try: chg = float(r['Change'].rstrip('%'))
    except Exception: continue
    if chg >= UP and r['Ticker'] not in sent:
        new.append((chg, r)); sent.add(r['Ticker'])
if new:
    new.sort(key=lambda x: -x[0])
    LF = f'sent/news_labels_{now.date()}.json'
    labs = json.load(open(LF)) if os.path.exists(LF) else {}
    def rv(r):
        try: return float(r['Relative Volume'])
        except Exception: return 0.0
    lines = [f"🚀 {r['Ticker']} {chg:+.1f}% | {r['Price']}$ | فوليم نسبي {rv(r):.1f}x" for chg, r in new]
    combo = [(chg, r) for chg, r in new if rv(r) >= 2 and 'pos' in labs.get(r['Ticker'], [])]
    for chg, r in combo:
        cm = (f"⭐ إشارة مجمّعة: {r['Ticker']}\n✅ مرتفع {chg:+.1f}% | ✅ فوليم {rv(r):.1f}x | ✅ خبر إيجابي اليوم\n"
              f"السعر {r['Price']}$\nثلاث إشارات بنفس اليوم، للمراقبة مو توصية.")
        urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
            json.dumps({'chat_id': os.environ['TG_CHAT'], 'text': cm}).encode(), {'Content-Type': 'application/json'}), timeout=30).read()
    msg = ('🧪 تجربة (بيانات آخر جلسة)\n' if FORCE else '') + f"7% ⏱ {now:%H:%M} نيويورك ({(now + dt.timedelta(hours=8)):%H:%M} الرياض)\n" + '\n'.join(lines) + '\nتنبيه فقط، مو توصية شراء.'
    data = json.dumps({'chat_id': os.environ['TG_CHAT'], 'text': msg}).encode()
    urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
                           data, {'Content-Type': 'application/json'}), timeout=30).read()
    if not FORCE: open(fn, 'w').write('\n'.join(sorted(sent)))
print(len(rows), 'matches,', len(new), 'new')
