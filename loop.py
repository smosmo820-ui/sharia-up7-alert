# Runs all GitHub bots in one long job (GitHub's own cron only fires about hourly).
# ask: long-poll every ~50s; up7: every 5 min; news: every 10 min. Commits sent/ after changes.
import subprocess, time, datetime as dt, os
START = time.time(); LIMIT = 5 * 3600 + 40 * 60      # stay under the 6h job limit
def run(script):
    r = subprocess.run(['python3', script], capture_output=True, text=True, timeout=300)
    print(dt.datetime.utcnow().strftime('%H:%M:%S'), script, (r.stdout + r.stderr).strip()[-300:], flush=True)
def push():
    subprocess.run('git add sent && git commit -qm "bot state" && (git pull -q --rebase || true) && git push -q', shell=True)
last = {'up7.py': 0, 'news.py': 0}
EVERY = {'up7.py': 300, 'news.py': 600}
while time.time() - START < LIMIT:
    h = dt.datetime.utcnow().hour
    if not (h >= 10 or h < 1): break                      # window 10:00-01:00 UTC
    for s in ('up7.py', 'news.py'):
        if time.time() - last[s] >= EVERY[s]:
            last[s] = time.time()
            try: run(s)
            except Exception as e: print(s, 'error', e, flush=True)
    try:
        os.environ['ASK_POLL'] = '50'; run('ask.py')
    except Exception as e: print('ask error', e, flush=True)
    push()
