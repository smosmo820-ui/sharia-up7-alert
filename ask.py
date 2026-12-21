# On-demand stock analysis via the news bot: AQ sends a ticker (e.g. ARQQ) and gets Shariah status, trend, volume, latest news.
# Secrets: FINVIZ_TOKEN, NEWS_TG_TOKEN, TG_CHAT, ANTHROPIC_API_KEY (optional, labels the news). Offset kept in sent/ask_offset.txt.
import csv, io, os, re, json, urllib.request
FV = os.environ['FINVIZ_TOKEN']; TG = os.environ['NEWS_TG_TOKEN']; CHAT = str(os.environ['TG_CHAT'])
def get(u): return urllib.request.urlopen(u, timeout=60).read().decode('utf-8', 'replace')
def tg(method, **kw):
    req = urllib.request.Request(f'https://api.telegram.org/bot{TG}/{method}', json.dumps(kw).encode(), {'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=90).read())
os.makedirs('sent', exist_ok=True); OFF = 'sent/ask_offset.txt'
off = int(open(OFF).read()) if os.path.exists(OFF) else 0
ups = tg('getUpdates', offset=off, timeout=int(os.environ.get('ASK_POLL', '0')))['result']
def scr(v, t):
    rows = list(csv.DictReader(io.StringIO(get(f'https://elite.finviz.com/export/screener?type=stocks&v={v}&t={t}&auth={FV}'))))
    return rows[0] if rows else None
def f(x):
    try: return float(str(x).strip('%'))
    except Exception: return None
BAD = ['Banks','Insurance','Credit Services','Mortgage','Capital Markets','Asset Management','Financial Conglomerates','Gambling','Casinos','Wineries','Brewers','Tobacco','Shell Companies','Financial Data']
CHECK = ['REIT','Aerospace & Defense','Entertainment','Lodging','Restaurants','Beverages - Non-Alcoholic','Grocery','Discount Stores','Biotechnology']
def sharia(o, v, fn):
    ind = o['Industry']; pb = f(v['P/B']); pc = f(v['P/Cash']); de = f(fn['Total Debt/Equity'])
    debt = de / pb if (de is not None and pb) else None; cash = 1 / pc if pc else None; why = []
    if any(b in ind for b in BAD): return '❌ غير متوافق', 'نشاط محرم: ' + ind
    st = '✅ متوافق (تقريبي)'
    if pb is not None and pb < 0: st = '⚠️ يحتاج مراجعة'; why.append('حقوق ملكية سالبة')
    if debt is not None and debt >= 0.30: st = '❌ غير متوافق'; why.append(f'الديون {debt*100:.0f}% من القيمة السوقية')
    if cash is not None and cash >= 0.30: st = '❌ غير متوافق'; why.append(f'النقد {cash*100:.0f}% من القيمة السوقية')
    if not st.startswith('❌') and (debt is None or cash is None): st = '⚠️ يحتاج مراجعة'; why.append('بيانات ناقصة')
    if st.startswith('✅') and any(c in ind for c in CHECK): st = '⚠️ يحتاج مراجعة'; why.append('راجع مصادر الدخل: ' + ind)
    extra = f"الديون {debt*100:.0f}% | النقد {cash*100:.0f}%" if debt is not None and cash is not None else ''
    return st, '; '.join(why) or extra
def news(t):
    rows = list(csv.DictReader(io.StringIO(get(f'https://elite.finviz.com/news_export.ashx?v=3&t={t}&auth={FV}'))))[:4]
    labels = {}
    if rows and os.environ.get('ANTHROPIC_API_KEY'):
        try:
            import anthropic
            lines = '\n'.join(f"{i}. {r['Title']}" for i, r in enumerate(rows))
            resp = anthropic.Anthropic().beta.messages.create(
                model='claude-opus-5-5', max_tokens=3000, output_config={'effort': 'low'},
                betas=['server-side-fallback-2026-07-01'], fallbacks='default',
                messages=[{'role': 'user', 'content': f"Label each headline about {t} as positive, negative or neutral for its share price "
                           "(offerings/dilution, reverse splits, delisting notices are negative). Reply with only a JSON array of "
                           '{"i": number, "label": "pos"|"neg"|"neu"}.\n\n' + lines}])
            if resp.stop_reason != 'refusal':
                txt = ''.join(b.text for b in resp.content if b.type == 'text')
                labels = {int(o['i']): o['label'] for o in json.loads(txt[txt.index('['): txt.rindex(']') + 1])}
        except Exception as e: print('AI failed', e)
    ic = {'pos': '🟢', 'neg': '🔴', 'neu': '⚪'}
    return '\n'.join(f"{ic.get(labels.get(i), '•')} {r['Date'][:10]} {r['Title']}" for i, r in enumerate(rows)) or 'لا أخبار حديثة'
def analyse(t):
    o = scr(111, t)
    if not o: return f"ما لقيت السهم {t} في Finviz. تأكد من الرمز."
    v = scr(121, t); fn = scr(161, t); p = scr(141, t); te = scr(171, t)
    st, why = sharia(o, v, fn)
    px = f(o['Price']); s20, s50, s200 = (f(te[k]) for k in ('20-Day Simple Moving Average', '50-Day Simple Moving Average', '200-Day Simple Moving Average'))
    def ab(x): return '⬆️ فوق' if x is not None and x > 0 else '⬇️ تحت' if x is not None else '?'
    trend = 'صاعد' if all(x is not None and x > 0 for x in (s20, s50, s200)) else 'هابط' if all(x is not None and x < 0 for x in (s20, s50, s200)) else 'متذبذب'
    mc = f(o['Market Cap'])
    return '\n'.join([
        f"📊 {t} | {o['Company']}",
        f"{o['Sector']} / {o['Industry']} | القيمة السوقية {mc:,.0f}M$" if mc else f"{o['Sector']} / {o['Industry']}",
        f"السعر {o['Price']} ({o['Change']} اليوم)", '',
        f"🕌 الشرعية: {st}" + (f"\n   {why}" if why else ''), '',
        f"📈 الاتجاه: {trend}",
        f"   متوسط 20: {ab(s20)} ({te['20-Day Simple Moving Average']}) | 50: {ab(s50)} ({te['50-Day Simple Moving Average']}) | 200: {ab(s200)} ({te['200-Day Simple Moving Average']})",
        f"   RSI {te['Relative Strength Index (14)']} | أداء أسبوع {p['Performance (Week)']} | شهر {p['Performance (Month)']}", '',
        f"🔊 الفوليم: اليوم {f(p['Volume']):,.0f} | المتوسط {f(p['Average Volume'])*1000:,.0f} | النسبي {p['Relative Volume']}x", '',
        '📰 آخر الأخبار:', news(t), '',
        'معلومة تعليمية، مو توصية شراء.'])
for u in ups:
    off = u['update_id'] + 1
    m = u.get('message') or {}
    if str(m.get('chat', {}).get('id')) != CHAT: continue
    txt = (m.get('text') or '').strip().upper().lstrip('$/')
    if txt == 'START': tg('sendMessage', chat_id=CHAT, text='أرسل رمز أي سهم (مثلاً ARQQ) وأرد عليك بتحليله.'); continue
    if not re.fullmatch(r'[A-Z]{1,5}([.-][A-Z])?', txt):
        tg('sendMessage', chat_id=CHAT, text='أرسل رمز السهم بس، مثلاً: ARQQ'); continue
    try: out = analyse(txt)
    except Exception as e: out = f"صار خطأ وأنا أحلل {txt}: {e}"
    tg('sendMessage', chat_id=CHAT, text=out, disable_web_page_preview=True)
open(OFF, 'w').write(str(off))
print(len(ups), 'updates')
