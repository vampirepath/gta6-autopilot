# Medical store Shorts: how to add scripts

The job "Medical Store Shorts" posts 3 a day (times in `slots.py`) to the YouTube channel Medical Store Guru (@medicalstoreguruji, called Bricks Clips until 28 Dec 2026). Each script in `scripts.json` is used once.
`state/state.json` holds what was posted: kind, title, hook, views. `new: 1` on a script = use it before the older ones.

## A script
`{"id":"c1229a","kind":"news|demo|faq|check|story|howto|myth|offer","title":"...","new":1,"beats":[["spoken text","scene",{...}], ...]}`
- 3-5 beats, first is `hook`. Spoken text 120-300 characters in total. LANGUAGE (owner, 28 Dec 2026): Hinglish + English. Spoken text in Roman Hinglish with the usual English words (website, licence, stock, ready); everything on the screen in Roman Hinglish or English, no Devanagari. Each beat has a 4th item: the same sentence in Devanagari, read only by the backup voice. Spell numbers out in words (battis, saat).
- Price, offer and phone number are added by themselves at the end. Never write them, except in kind `offer`.
- Headings `h`: up to about 40 characters, `*word*` = highlight colour.
- New: quiz{h,o:[3 options],a:index of the right one}: one beat asks, the next beat is the same quiz with r:1 and src and gives the answer.
- `end`/`endh` on a script = its own last sentence/heading (ask for a comment, a share or a subscribe). Without it one of `soft` is used. Only kinds offer and demo get the long price ending.
- PURPOSE (the owner's words, 28 Dec 2026): promotional videos that bring clients for website development. EVERY script sells the medical store website: a problem or a wish the owner knows -> show the website -> price -> WhatsApp. No quizzes, no general tips (he called those useless; they are kept in not_used_quiz.json, don't use them). News only as a reason to buy, at most 1 in 4. Price and number endings are added by themselves.
- wall{h} = all designs sliding past, scan{h,site} = phone scans the counter QR and the site opens; both may open a video. Show the website in every script. Never promise what the offer does not say (no 'no monthly fee', no fake customers or reviews).
- Scenes: hook{h,art,tag} num{h,n,b,src} lic{h,src} shut{h,st,src} cal{h,top,n,src} note{h,b,src} rows{h,i:[[icon,text]],num} cmp{h,l,r: heading + 3 short lines} chat{h,m:[[0 customer/1 shop,text]]} big{h} spot{h,art} qr{h} demo{h,v:[home,lic,ph,stock,find,visit]}
- icons: lic ph med qr ok x rs cal. art: counter team consult night day doctor.

## STORY ORDER (owner, 28 Dec 2026: never go straight to the promotion)
1. hook = the owner's problem 2. why the website is mandatory (the UP FSDA order, what it asks) 3. what happened to others (one sourced case) 4. our solution, website on screen 5. price 6. number. Every script has 1-4 (steps 2 and 3 may swap); 5 and 6 come by themselves. Spoken text 200-470 characters.

## What must be true
- Rules (Drugs Rules, GST) only when you read them on a government or law page or two good sources; put the rule number in `src` (starts with औषधि नियम or सरकारी).
- News only from a page you opened today or that is already in `facts`; put paper and date in `src`. Say hospital pharmacy when the story is about hospital pharmacies.
- Never: "everyone's licence will be cancelled", pretending to be the government or FSDA, promises the website does not keep, medical advice.
- What the website has: licence page, pharmacist page, medicine search with stock and rate, Rx mark, low-stock mark, Hindi/English button, address/phone/timing, owner photo, QR poster, 11 designs.
- Offer: ₹2,399, lifetime access, ready 12 hours after full details arrive. Phone 87966 40407.

## Check, then push
`pip install numpy scipy requests pyyaml python-dotenv playwright` ; `python -m medstore.check <new ids>` must print ALL OK. Look at the pictures. Commit only `medstore/scripts.json` to main.

## Voice
Viraj (ElevenLabs) first. If it fails for any reason, for example credits finished, `make.py` uses the free Kokoro voice (hm_omega) by itself and says so on Telegram. As soon as credits are back it returns to Viraj. The owner asked for this on 28 Dec 2026.
Owner's rule for the voice: no gaps between sentences, tempo 1.10x. Both voices do this; don't change it.

## Look
`style: violet` in scripts.json (Violet Story: light and dark violet, Poppins Hindi, blur-in captions) is the owner's choice since 28 Dec 2026. A script can carry its own `style`; empty = the first look in 7 colours.

The old Hindi scripts are in not_used_hindi.json; don't use them.

## Posting
Videos are made ahead: every run fills all open post times of the next 26 hours (slots.py) and YouTube publishes each at its exact time. GitHub's own timer is often hours late, so the nightly run also starts the job by hand: put the date and time in `medstore/kick.txt` and push it to main as the last commit.

## Lessons
(newest last, at most 15 lines; older ones get merged)
- 2026-12-28: first day, only p1a went public (19:40), 1 view after 2.5 hours, no video is a day old, so nothing to conclude. Base to compare with = p1a (hook with picture, about 28 s). Being tried, one change each: c1229a = new first line (notice has already come), c1229b = first picture is the phone scanning the QR, c1229c = shorter script.
- 2026-12-29: 26 views in all, too few to conclude. p3a (13:10, first line = 9 licences suspended) 16 in 9 hours, p1a 7 in 27 hours, p4a 2 in 3 hours, p2a (08:40) 1 in 14 hours. Only a hint: a real case with a number in the first line. Being tried against p3a: c1230a = other first line (6 stores checked, 0 websites), c1230b = first picture is the design wall, c1230c = title as a search question. "new" removed from p5a-p12a so that fresh scripts go first.
- 2026-12-30: 89 views in all, still too few to conclude. At least a day old: p3a 28, p1a 11, p4a 9, p2a 4. Younger: c1229a (notice has come, 08:40) 19 in 14 hours, c1229c (short, 19:40) 11 in 3 hours, c1229b (scan first) 7 in 9 hours. Hint again: a notice or suspension in the first line. Being tried against p3a: c1231a = other first line (2 ready, 10 got a notice), c1231b = shorter, c1231c = first line is a doubt (rule only for hospitals?). Rampur's 32 stores were inside AND outside hospitals (Amar Ujala, 22 Dec, page opened).
- 2026-12-31: 138 views in all, still too few to conclude. At least a day old: p3a 29, c1229a 26, c1229c 17 (short), p1a 13, p4a 10, c1229b 8 (scan first), p2a 4. Younger: c1230a (6 checked, 0 websites) 19 in 3 hours, the quickest start so far; c1230c 8 in 9 hours, c1230b (design wall first) 4 in 14 hours. Hint, third night: a real case or notice in the first line leads, scan or wall as first picture trails; no post time is clearly better. Being tried against p3a: c0101a = other first line (2 of 7 showed the licence, Jhansi), c0101b = first line is a date that has passed (31 Dec, only hospital pharmacies' rates; drop it after mid January), c0101c = first picture is the counter, first line a doubt.
- 2027-01-01: 258 views in all, still small numbers. At least a day old: p3a 33, c1229a 29, c1230a 24, c1229c 21, c1230c 17, p1a 13, p2a 12, p4a 10, c1229b 10, c1230b 3. Younger: c1231c (13:10, first line = the owner's own doubt "rule sirf hospital walon ke liye hai na?") 56 in 9 hours, the most of all; c1231a 19 in 3 hours, c1231b 11 in 14 hours. Hint: say the owner's doubt aloud, then answer it. Being tried against c1231c (same length and order): c0102a = other doubt (shop is on Google Map), c0102b = other doubt (nobody has inspected me) with the case before the order, c0102c = a question about one detail (pharmacist photo) with people as first picture. Kinds of 3 new scripts must differ from each other and from the last 2 posted, otherwise an old script goes first. Patrika, 26 Nov 2026 (Bareilly, page opened): 8 places checked in 3 days, 7 days to fix, website needs the pharmacist's name, registration number and photo. The num scene fits only one short line in b, or the caption covers it. No newer news than 22 Dec found.

## Is a video public, and its views?
YouTube can't be opened from Claude's own session. Put `check` and `views` on the two lines of `medstore/test_request.txt` (add a third line with the date so that the file changes) and push: the job makes no video and prints in its log for each video whether it is public, and its views. Extra video ids to watch: `medstore/state/watch.txt`.
