"""Prints the post time that is due now (India time), or nothing. GitHub's timer is often late, so the job wakes every 30 minutes and asks."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
TIMES=['08:40','13:10','19:40']      # <- change the three post times here
IST=timezone(timedelta(hours=5,minutes=30));F=Path(__file__).resolve().parent/'state'/'last_slot.txt'
def due(now=None,last=None):
    now=now or datetime.now(IST);last=F.read_text().strip() if last is None and F.exists() else (last or '')
    s=max(x for d in (now-timedelta(days=1),now) for t in TIMES if (x:=d.strftime('%Y-%m-%dT')+t)<=now.strftime('%Y-%m-%dT%H:%M'))
    # a slot missed by more than 4 hours is dropped, so posts never bunch up
    return s if s>last and now-datetime.fromisoformat(s).replace(tzinfo=IST)<timedelta(hours=4) else ''
if __name__=='__main__': print(due())
