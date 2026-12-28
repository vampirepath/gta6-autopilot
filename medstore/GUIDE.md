# Medical store Shorts: how to add scripts

The job "Medical Store Shorts" posts 3 a day (times in `slots.py`) to the YouTube channel Medical Store Guru (@medicalstoreguruji, called Bricks Clips until 28 Dec 2026). Each script in `scripts.json` is used once.
`state/state.json` holds what was posted: kind, title, hook, views. `new: 1` on a script = use it before the older ones.

## A script
`{"id":"c1229a","kind":"news|demo|faq|check|story|howto|myth|offer","title":"...","new":1,"beats":[["spoken text","scene",{...}], ...]}`
- 3-5 beats, first is `hook`. Spoken text 150-300 characters in total, Devanagari only, everyday Hindi. Spell out numbers; write "क्यू आर".
- Price, offer and phone number are added by themselves at the end. Never write them, except in kind `offer`.
- Headings `h`: up to about 40 characters, `*word*` = highlight colour.
- Scenes: hook{h,art,tag} num{h,n,b,src} lic{h,src} shut{h,st,src} cal{h,top,n,src} note{h,b,src} rows{h,i:[[icon,text]],num} cmp{h,l,r: heading + 3 short lines} chat{h,m:[[0 customer/1 shop,text]]} big{h} spot{h,art} qr{h} demo{h,v:[home,lic,ph,stock,find,visit]}
- icons: lic ph med qr ok x rs cal. art: counter team consult night day doctor.

## What must be true
- News only from a page you opened today or that is already in `facts`; put paper and date in `src`. Say hospital pharmacy when the story is about hospital pharmacies.
- Never: "everyone's licence will be cancelled", pretending to be the government or FSDA, promises the website does not keep, medical advice.
- What the website has: licence page, pharmacist page, medicine search with stock and rate, Rx mark, low-stock mark, Hindi/English button, address/phone/timing, owner photo, QR poster, 11 designs.
- Offer: ₹2,399, lifetime access, ready 12 hours after full details arrive. Phone 86966 40407.

## Check, then push
`pip install numpy scipy requests pyyaml python-dotenv playwright` ; `python -m medstore.check <new ids>` must print ALL OK. Look at the pictures. Commit only `medstore/scripts.json` to main.
