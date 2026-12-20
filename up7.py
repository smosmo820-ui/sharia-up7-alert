# Telegram "7%" bot: alert when a Shariah stock ($30M-$2B list in universe.txt) is up >= 7% today.
# Runs every 5 min from GitHub Actions. Secrets: FINVIZ_TOKEN, TELEGRAM_TOKEN, TG_CHAT (env). Sent tickers kept in sent/<date>.txt.
import csv, io, os, json, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
UP = float(os.environ.get('UP_ALERT', '7'))
now = dt.datetime.now(ZoneInfo('America/New_York'))
m = now.hour * 60 + now.minute
FORCE = os.environ.get('FORCE') == '1'
if not FORCE and (now.weekday() >= 5) or not FORCE and not (570 <= m <= 965): print('market closed', now); raise SystemExit
U = [l.strip() for l in open('universe.txt') if l.strip()]
url = ('https://elite.finviz.com/export/screener?type=stocks&v=111&f=ta_change_u7&t=' + ','.join(U)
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
    lines = [f"🚀 {r['Ticker']} {chg:+.1f}% | {r['Price']}$ | {r['Industry']}" for chg, r in new]
    msg = ('🧪 تجربة (بيانات آخر جلسة)\n' if FORCE else '') + f"7% ⏱ {now:%H:%M} نيويورك ({(now + dt.timedelta(hours=8)):%H:%M} الرياض)\n" + '\n'.join(lines) + '\nتنبيه فقط، مو توصية شراء.'
    data = json.dumps({'chat_id': os.environ['TG_CHAT'], 'text': msg}).encode()
    urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage",
                           data, {'Content-Type': 'application/json'}), timeout=30).read()
    if not FORCE: open(fn, 'w').write('\n'.join(sorted(sent)))
print(len(rows), 'matches,', len(new), 'new')
