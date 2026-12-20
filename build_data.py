#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني data.json من حالة وكلاء الفريق الحقيقية (tools tasks list) + آخر رسالة لكل وكيل (chat_events)."""
import json, re, sys
from datetime import datetime, timezone, timedelta, date

CAIRO = timezone(timedelta(hours=2))

# الخريطة: ١٩ دور زي ما التيم واقف بعد إعادة هيكلة ٢٠ ديسمبر ٢٠٢٦.
# ٤ أدوار اتقفلت أو اتدمجت (HR، كوبونات يوديمي، دخول تليجرام، موظف 3D التاني)
# ومش على الخريطة، و٢ جداد (مالك الحساب والتقرير، الحساب والتسعير).
# الشخص -> الوكيل الحقيقي اللي وراه (أو None لو مفيش وكيل)
ROSTER = [
    ("yasser",  "كريم فتحي", "المدير",              "agent-01MA5VGSXG2JX8JWNVPRMHX524"),
    ("mona",    "منى حجازي",       "البوابة",             "agent-01MA7P34GWHM94149QZ5617Y41"),
    ("manal",   "منال رشاد",       "مسؤولة التدريب",             "agent-01MA7FSPADV7JPFS857RJN435R"),
    ("khaled",  "خالد مسعود",      "مكتبة تعليم فريق اليوتيوب",      "agent-01MA7M740KFPESNY67QZWD8RAH"),
    ("hisham",  "عمرو الشاذلي",       "موظف التواصل",         "agent-01MA6K2T4HXAPXG3TRQTFNH6FB"),
    ("owner",   "لينا مراد",     "مالك الحساب والتقرير",    "agent-01MA99Y6D4VSDQ058RMQ55WRHR"),
    ("pricing", "إيهاب رزق", "الحساب والتسعير",    "agent-01MA99Y71RFVCFGTK8VGFFBG4R"),
    ("nader",   "نادر شوقي",       "بناء المتاجر والمواقع",    "agent-01MA7FB65SH0ECRKYYV2E6V2TM"),
    ("omar",    "ياسمين قدري",        "موظف الكتابة",             "agent-01MA6H6RFQY0D7GSKNZWJY956T"),
    ("cover",   "فارس عبد النور",    "مسؤول العنوان والغلاف",     "agent-01MA7M4MD7ZRACTYP8NKNCEYGF"),
    ("salma",   "هبة سمير",       "موظف الصور",               "agent-01MA5VREN7G1M4XNBC205EF2JX"),
    ("mostafa", "مينا عزيز",      "موظف الفيديو",             "agent-01MA5VRGP90GBGQHW3VGY15SYZ"),
    ("motion",  "زياد الأنصاري",     "موظف الموشن",       "agent-01MA5WGKGZBCMRQ6M0DEKBG303"),
    ("heba",    "داليا منير",        "مدير الصفحات",      "agent-01MA5VK9CFMC80DPEFP6SSE1KF"),
    ("yt",      "محمود السقا",     "مالك يوتيوب",       "agent-01MA7M4GP8XN69ZQNPVNFHCGCY"),
    ("director","طارق سليم",          "مخرج قنوات الأطفال",        "agent-01MA79RJE118581203EM1XRZD6"),
    ("sherif",  "شريف حلمي",       "مهندس الصوت",               "agent-01MA7DBRQHSPESNZC2HG9PH3MC"),
    ("d3",      "وليد شاكر",         "موظف 3D",            "agent-01MA7MR22FZJANPTJA0MVQMZKB"),
    ("compliance","سلمى عبد الرحمن","مسؤول الامتثال",    "agent-01MA7M4R4BMESQC7C162BMWEV7"),
]

# ملاحظات ثابتة على الدور (بتتعرض كشارة على الكارت)
NOTES = {
    "owner":   "دور جديد",
    "pricing": "دور جديد",
    "d3":      "مجمّد بعد ٢٥ ديسمبر",
}

# أدوار بتتجمّد في تاريخ معيّن (مش بتتشال)
FROZEN = {"d3": date(2026, 12, 25)}

WORKING_MIN = 60      # نشاط خلال آخر ساعة = شغال
ARABIC = re.compile(r'[\u0600-\u06FF]')

def parse_ts(s):
    if not s: return None
    s = re.sub(r'\s+[A-Z]{2,5}$', '', s.strip())
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        pass
    for fmt in ("%A, %B %d, %Y, %I:%M:%S %p", "%A, %B %d, %Y, %I:%M %p"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=CAIRO)
        except Exception:
            continue
    return None

def clean_line(t):
    t = re.sub(r'^[\\"]+', '', t)
    t = re.sub(r'^[\w\-. ]+\.(png|jpg|jpeg|webp|mp4|mov|pdf|txt|md|csv|json)\s*[—–:\-]\s*', '', t)
    t = re.sub(r'[*_`#>]+', '', t)
    t = re.sub(r'^\s*[-–•\d\.\)]+\s*', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'^[:،,\.\-–—]+\s*', '', t)
    # الصفحة عامة: أي لينك (وأغلبه خاص) بيتقص عند أول http بدل ما يتنشر
    i = t.find('http')
    if i != -1:
        t = t[:i].rstrip(' -–—:،,·').strip()
    t = re.sub(r'(?i)\b[^\s"/]+\.(?:png|jpe?g|webp|mp4|mov|wav|mp3|pdf|txt|md|csv|json|docx|xlsx|pptx)\b', '', t)
    t = re.sub(r'(?i)\b(?:agent|todo|chatevent|ingressevent|phonemsg|imsgmsg|phonereact|wareact)-[A-Z0-9-]+\b', '', t)
    t = re.sub(r'\b[A-Za-z0-9_-]{11}\b', '', t)
    t = re.sub(r'\b[0-9a-f]{16,}\b', '', t, flags=re.I)
    t = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '', t)
    t = re.sub(r'(?<!\w)(?:\+|00)?[0-9٠-٩][0-9٠-٩\s().-]{8,}[0-9٠-٩](?!\w)', '', t)
    t = re.sub(r'(?i)\b(?:www\.)?[\w-]+(?:\.[\w-]+)+(?:/[^\s]*)?', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t

def last_said(text):
    """أول سطر عربي في آخر رسالة بعتها الوكيل."""
    if not text: return None
    i = text.find('--message-stdin')
    if i == -1:
        body = re.sub(r'```.*?```', '', text, flags=re.S)
    else:
        m = re.search(r"<<'?[A-Za-z0-9_]+'?\s*((?:\\+n)+)(.*)", text[i:], re.S)
        if not m: return None
        body = m.group(2)
    lines = re.split(r'(?:\\+n)+', body)
    first = None
    cand = None
    loose = None
    for ln in lines[:60]:
        c = clean_line(ln)
        if not c: continue
        if c.startswith('|') or re.fullmatch(r'[\|\-: ]+', c): continue
        if c.startswith('```'): continue
        if first is None: first = c
        ar = len(ARABIC.findall(c))
        if len(c) >= 15 and ar / max(len(c), 1) >= 0.5:
            cand = c
            break
        if loose is None and len(c) >= 10 and ar >= 6:
            loose = c
    if cand is None:
        cand = loose          # سطر عربي بس مش غالبيته عربي
    if not cand: return None
    if len(cand) > 105:
        cand = cand[:105].rsplit(' ', 1)[0] + '…'
    return cand

def main():
    agents = json.load(open(sys.argv[1]))['task_agents']
    said = {}
    files = {}
    if len(sys.argv) > 3:
        try:
            files = json.load(open(sys.argv[3]))
        except Exception as e:
            print('warn: no file-times file:', e, file=sys.stderr)
    try:
        rows = json.load(open(sys.argv[2]))['rows']
        for aid, ts, text in rows:
            said[aid] = (last_said(text), parse_ts(ts))
    except Exception as e:
        print('warn: no last-message file:', e, file=sys.stderr)

    by_id = {a['agent_id']: a for a in agents}
    now = datetime.now(CAIRO)
    people = {}
    for pid, name, role, aid in ROSTER:
        rec = {"name": name, "role": role, "status": "noagent",
               "last": "", "last_at": None, "note": NOTES.get(pid)}
        a = by_id.get(aid) if aid else None
        if not a:
            rec["last"] = "الدور متعرّف، ومفيش وكيل متسجّل عليه لسه."
            people[pid] = rec
            continue
        todos = a.get('linked_todos') or []
        last_at = parse_ts(a.get('last_active'))
        msg, msg_ts = said.get(aid, (None, None))
        if msg_ts and (last_at is None or msg_ts > last_at):
            last_at = msg_ts
        # الحالة من آخر شغل فعلي، مش من حالة التاسك: التاسك المستني أو المتعطل
        # ما بيغطّيش على رسالة أو تسليم أحدث منه.
        user_todos = [t for t in todos if t.get('owner') == 'user']
        waiting = bool(user_todos) and all(
            msg_ts is None or (parse_ts(t.get('owner_since')) or msg_ts) > msg_ts
            for t in user_todos)
        blocked = any((t.get('blocked_by_count') or 0) > 0 for t in todos)
        if blocked and last_at is not None:
            blocked = (now - last_at).total_seconds() / 60 > WORKING_MIN
        file_ts = parse_ts(files.get(aid)) if files else None
        if file_ts and (last_at is None or file_ts > last_at):
            last_at = file_ts
        age = (now - last_at).total_seconds()/60 if last_at else None
        if pid in FROZEN and now.date() >= FROZEN[pid]:
            rec["status"] = "frozen"
        elif last_at is None:
            rec["status"] = "unknown"
        elif waiting:
            rec["status"] = "waiting"
        elif blocked:
            rec["status"] = "blocked"
        elif age <= WORKING_MIN:
            rec["status"] = "working"
        else:
            rec["status"] = "idle"
        # نوع الدليل: آخر ملف سلّمه، ولا آخر رسالة بعتها
        if last_at is not None:
            if file_ts is not None and file_ts >= (msg_ts or file_ts):
                rec["last_kind"] = "file"
            else:
                rec["last_kind"] = "msg"
        else:
            rec["last_kind"] = None
        title = (todos[0].get('title') or "") if todos else ""
        if msg:
            rec["last"] = msg
        elif title and len(ARABIC.findall(clean_line(title))) >= 6:
            rec["last"] = clean_line(title)
        else:
            rec["last"] = "آخر تقرير كان بالإنجليزي — الدور: " + role
        rec["last_at"] = last_at.astimezone(CAIRO).isoformat() if last_at else None
        people[pid] = rec

    out = {
        "generated_at": now.isoformat(),
        "people": people,
    }
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: (v['status'], v['last'][:60]) for k, v in people.items()}, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()

