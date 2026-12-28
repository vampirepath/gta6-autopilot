"""Which post times in the next 26 hours still have no video? Videos are made ahead and YouTube makes them public at the exact time,
so it doesn't matter that GitHub's timer is often hours late. Prints how many are open."""
import json
from datetime import datetime,timedelta,timezone
from pathlib import Path
TIMES=['08:40','13:10','19:40']      # <- change the three post times here (India time)
IST=timezone(timedelta(hours=5,minutes=30));S=Path(__file__).resolve().parent/'state'/'state.json'
def open_slots(st,now=None):
    now=now or datetime.now(IST);done=set(st.get('slots',[]));out=[]
    for d in (0,1,2):
        for t in TIMES:
            k=(now+timedelta(days=d)).strftime('%Y-%m-%dT')+t;w=datetime.fromisoformat(k).replace(tzinfo=IST)
            if now+timedelta(minutes=5)<w<now+timedelta(hours=26) and k not in done: out.append(k)
    return out
if __name__=='__main__': print(len(open_slots(json.loads(S.read_text()) if S.exists() else {})))
