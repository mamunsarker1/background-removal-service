# MonikaKabirVideoBot — Free Cloud Deploy (Termux ছাড়া)

বট চলবে cloud-এ ২৪ ঘণ্টা, ফোনে Termux খোলা রাখতে হবে না।
Flow: Facebook post → Telegram channel join (যাচাই) → YouTube @PlayVerse-USA
Subscribe → দ্বিতীয় Telegram group join (যাচাই, `GROUP2` খালি থাকলে এই ধাপ বাদ) → **I will check / Done** →
video private chat-এ → **৩০ মিনিট পর auto delete**।

## কোনটা বেছে নিলাম: Railway (Free)
কারণ: card লাগে না, GitHub দিয়ে phone থেকেই deploy, প্রতি মাসে $5 usage
credit free (Dec 2026 থেকে; আগে $1 ছিল)। এই ছোট বটের খরচ মাসে
আনুমানিক $1-এরও কম, তাই $5 credit-এই চলার কথা।

### সৎ সীমাবদ্ধতা (আগেই জেনে নিন)
- Railway Free service ৫–১০ মিনিট কোনো traffic না থাকলে ঘুমিয়ে যায়;
  পরের message-এ জেগে ওঠে, প্রথম reply-তে কয়েক সেকেন্ড দেরি হতে পারে।
  বট polling করে বলে সাধারণত জেগে থাকে, তবু guarantee নেই।
- $5 credit শেষ হলে মাসের বাকি সময় বট বন্ধ থাকবে (card দেওয়া নেই বলে
  টাকা কাটার ভয় নেই)।
- Database (SQLite) cloud-এ অস্থায়ী: redeploy/restart-এ user step আর
  delete-schedule মুছে যেতে পারে। মানে restart-এর ঠিক আগে পাঠানো video
  ৩০ মিনিটে delete নাও হতে পারে। `protect_content` চালু আছে, তাই
  video forward/save করা যাবে না, কিন্তু screenshot/screen-record আটকানো যায় না।
- YouTube subscribe সত্যিই যাচাই করা যায় না (YouTube দেয় না) — Done বাটন
  honor-system। দুই Telegram join সত্যিই যাচাই হয়।
- Income: বট নিজে টাকা বানায় না। টাকা আসবে শুধু monetized group/ad
  network থেকে, যদি সেটা থাকে।

## আগে যা লাগবে
1. BotFather token (আছে: @MonikaKabirVideoBot) — chat-এ কাউকে পাঠাবেন না।
2. Telegram channel 1 আর group 2 — দুই জায়গাতেই বটকে **Admin** করুন
   (না হলে join যাচাই হবে না)। Public username থাকলে সহজ (@name)।
3. Video: সরাসরি mp4 link (VIDEO_URL) অথবা Telegram file_id
   (নিচে file_id পাওয়ার উপায় আছে)।
4. GitHub account (আছে: mamunsarker1)।

## ধাপে ধাপে — Railway (phone থেকে)
1. এই zip-এর ফাইলগুলো GitHub-এ একটা নতুন repo-তে তুলুন
   (repo নাম যেমন `monikakabir-video-bot`)। Muse-কে বললে Muse-ই
   repo-তে তুলে দেবে, আপনার শুধু approval tap লাগতে পারে।
2. Phone browser-এ **railway.com** → **Login with GitHub**।
3. **New Project → Deploy from GitHub repo** → ওই repo বেছে নিন।
4. Service তৈরি হলে **Variables** tab-এ এইগুলো বসান:
   - `BOT_TOKEN` = BotFather-এর পুরো token
   - `CHANNEL1` = `@MonikaKabir000`
   - `GROUP2` = `@আপনারgroup` (optional — খালি রাখলে দ্বিতীয় join ধাপ বাদ)
   - `VIDEO_URL` = video-র সরাসরি mp4 link
     (অথবা `VIDEO_FILE_ID`, নিচে দেখুন)
   - `DELETE_MINUTES` = `30`
5. **Deploy** চাপুন। Logs-এ `✅ বট চালু: @MonikaKabirVideoBot` দেখলেই হয়ে গেছে।
6. Telegram-এ বটে `/start` দিয়ে নিজে test করুন।
7. Facebook post-এ link দিন: `https://t.me/MonikaKabirVideoBot`

### VIDEO_FILE_ID পাওয়ার সহজ উপায়
বট চালু হওয়ার পর নিজের Telegram থেকে বটকে video-টা পাঠান। বট file_id
ফেরত দেবে। সেটা Railway Variables-এ `VIDEO_FILE_ID` বসিয়ে আবার Deploy
করুন। এতে আলাদা video hosting লাগে না, Telegram-ই video রাখে।

## বিকল্প: Render (Free)
একই repo Render-এ **New → Blueprint** দিয়ে deploy করা যায় (`render.yaml`
আছে)। সীমাবদ্ধতা বেশি: ১৫ মিনিট idle থাকলে ঘুম, জাগতে প্রায় ১ মিনিট —
প্রথম user-এর reply দেরি হবে, আর ঘুমের মধ্যে delete-schedule চলবে না।
তাই Railway-ই প্রথম পছন্দ।

## অন্য option গুলো কেন নয় (Dec 2026 যাচাই)
- **PythonAnywhere Free:** always-on task নেই, web app প্রতি মাসে renew
  করতে হয়, বাইরের site allowlist-এ সীমাবদ্ধ। Webhook বট সম্ভব, কিন্তু
  ৩০ মিনিটে delete-এর background কাজ চলে না।
- **Koyeb:** free instance আছে, কিন্তু নতুন account-এ এখন $29 Pro + card
  লাগে — free নয়।
- **Fly.io:** card ছাড়া মাত্র $1/৭ দিন, machine ৫ মিনিটে বন্ধ; card দিলে
  $5/মাস free, কিন্তু $5 পার হলেই পুরো মাসের bill — ঝুঁকি আছে।
- **Oracle Always Free:** সত্যিকারের ২৪ ঘণ্টার VM, কিন্তু signup-এ bank
  card লাগে আর server সেটআপ phone থেকে কঠিন।
- **BotFather Serverless:** Telegram-এর নিজের hosting, phone থেকেই edit
  করা যায়, কিন্তু JavaScript-এ আবার লিখতে হবে, দাম/quota এখনো docs-এ
  লেখা নেই — নতুন service, পরে দেখা যেতে পারে।

## ফাইলগুলো
- `bot.py` — বট (শুধু Python standard library, package লাগে না)
- `Dockerfile`, `railway.json` — Railway deploy
- `render.yaml`, `Procfile` — Render বিকল্প
- `.env.example` — কোন env লাগবে তার নমুনা (আসল token এখানে নয়!)

## Google Drive থেকে video/image (নতুন)
1. Video/image Google Drive-এ upload করুন।
2. File-এ **Share → General access → Anyone with the link** করুন
   (না হলে বট download করতে পারবে না)।
3. Share link-টা Railway Variables-এ বসান:
   - একটা হলে `VIDEO_URL` = Drive share link
   - একাধিক হলে `VIDEO_URLS` = comma দিয়ে সব Drive link
     (প্রতিবার complete হলে পরেরটা যাবে, rotation)
4. বট Drive link-কে direct download link-এ বদলে Telegram-এ পাঠায়;
   Telegram URL থেকে নিতে না পারলে বট নিজে download করে upload করে —
   **আসল Drive link user দেখতে পায় না**।
5. `protect_content` চালু: Telegram-এ forward/save বন্ধ।
6. **৩০ মিনিট পর শুধু Telegram message-টা delete হয়; Drive-এর আসল
   file delete হয় না**, আপনার Drive-এ থেকেই যায়।
7. সীমা: file সর্বোচ্চ 50MB (Telegram bot upload limit)।
