#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني data.json من حالة وكلاء الفريق الحقيقية (tools tasks list) + آخر رسالة لكل وكيل (chat_events)."""
import json, re, sys
from datetime import datetime, timezone, timedelta

CAIRO = timezone(timedelta(hours=2))

# قائمة الروستر الرسمي: ٢٢ صفًا نشطًا بعد استبعاد الصفين المشطوبين.
# يتحدد الوكيل من الاسم الظاهر في قائمة الوكلاء؛ لا تُنشر معرّفات الوكلاء.
# أسماء الوكلاء غير المؤكدة أو الأدوار الموقوفة تظل كما في الروستر.
ROSTER = [
    ("yasser",  "كريم فتحي", "المدير",              "المدير"),
    ("mona",    "منى حجازي",       "البوابة",             "منى حجازي"),
    ("manal",   "منال رشاد",       "مسؤولة التدريب",             "منال رشاد"),
    ("khaled",  "خالد مسعود",      "مكتبة تعليم فريق اليوتيوب",      "خالد مسعود"),
    ("hisham",  "عمرو الشاذلي",       "موظف التواصل",         "موظف التواصل"),
    ("ahmeds",  "أحمد سامي", "مراجعة الميديا باير", None),
    ("amir", "أمير صابر", "الحساب والتسعير (مقترح)", None),
    ("nader",   "نادر شوقي",       "بناء المتاجر والمواقع",    None),
    ("omar",    "ياسمين قدري",        "موظف الكتابة",             "موظف الكتابة"),
    ("cover",   "فارس عبد النور",    "مسؤول العنوان والغلاف",     "مسؤول العنوان والغلاف"),
    ("salma",   "هبة سمير",       "موظف الصور",               "موظف الصور"),
    ("mostafa", "مينا عزيز",      "موظف الفيديو",             "موظف الفيديو"),
    ("iman", "إيمان فؤاد", "الموارد البشرية (مع المدير مؤقتًا)", None),
    ("heba",    "داليا منير",        "مدير الصفحات",      "مدير الصفحات"),
    ("yt",      "محمود السقا",     "مالك يوتيوب",       "مالك يوتيوب"),
    ("director","طارق سليم",          "مخرج قنوات الأطفال",        "مخرج قنوات الأطفال"),
    ("sherif",  "شريف حلمي",       "مهندس الصوت",               "شريف حلمي"),
    ("d3",      "موظف 3D",         "موظف 3D",            "موظف 3D"),
    ("sherifadel", "شريف عادل", "متدرب", None),
    ("rana", "رنا مجدي", "الردود (مقترح تروح لعمرو)", None),
    ("memory", "موظف الذاكرة", "سجل التعليمات", "موظف الذاكرة"),
    ("freelance", "موظف الفريلانس", "بروفايلات خمسات ومستقل", None),
]

NOTES = {}
NO_AGENT_EXPLANATIONS = {}
FROZEN = {"iman", "nader", "sherifadel", "rana", "freelance"}
UNCERTAIN = {"ahmeds", "amir"}

WORKING_MIN = 30
WAITING_MAX = 180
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
    # Public dashboard: replace account/session verification detail with a neutral work summary.
    if re.search(r'(?i)config-[a-z0-9]+|Hassan|حسن|My learning|كوكيز|جلسة|\bemail\b|إيميل|ايميل|البريد|عميل|customer|client|إرسال|ارسال|حساب|login|password|موافقة|verification|\bOTP\b|كود', cand):
        if re.search(r'(?i)كورسات|كورس|Udemy', cand):
            return "تم تسجيل كورسات تدريب مجانية"
        return None
    # Do not expose private meeting times or task text on the public dashboard.
    if re.search(r'(?i)محجوز|حجز|اجتماع|موعد|بكرة|غدًا|غدا|نص مهمة|مهمة العد|meeting|calendar|schedule|[0-9٠-٩]{1,2}[:٫.][0-9٠-٩]{2}\s*(?:ص|م|am|pm)|[0-9٠-٩]{1,2}\s*(?:ص|م|am|pm)', cand):
        return None
    if len(cand) > 105:
        cand = cand[:105].rsplit(' ', 1)[0] + '…'
    return cand

def main():
    if len(ROSTER) != 22 or len({row[0] for row in ROSTER}) != 22:
        raise SystemExit("Refusing to build data.json: roster count or keys are inconsistent.")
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

    def find_agent(agent_hint):
        if not agent_hint: return None
        matches = [a for a in agents if a.get('name') and a['name'].startswith(agent_hint)]
        return matches[0] if len(matches) == 1 else None
    now = datetime.now(CAIRO)
    people = {}
    for pid, name, role, agent_name in ROSTER:
        rec = {"name": name, "role": role, "status": "noagent",
               "last": "", "last_at": None, "note": NOTES.get(pid)}
        a = find_agent(agent_name)
        aid = a.get('agent_id') if a else None
        if not a:
            if pid in FROZEN:
                rec["status"] = "frozen"
                rec["last"] = "الدور موقوف."
            elif pid in UNCERTAIN:
                rec["status"] = "uncertain"
                rec["last"] = "مش متأكد."
            else:
                rec["status"] = "unknown"
                rec["last"] = "لا يوجد تحديث حديث."
            people[pid] = rec
            continue
        todos = a.get('linked_todos') or []
        last_at = parse_ts(a.get('last_active'))
        msg, msg_ts = said.get(aid, (None, None))
        if msg_ts and (last_at is None or msg_ts > last_at):
            last_at = msg_ts
        file_ts = parse_ts(files.get(aid)) if files else None
        if file_ts and (last_at is None or file_ts > last_at):
            last_at = file_ts
        age = max(0, (now - last_at).total_seconds()/60) if last_at else None
        if pid in FROZEN:
            rec["status"] = "frozen"
        elif pid in UNCERTAIN:
            rec["status"] = "uncertain"
        elif last_at is None:
            rec["status"] = "unknown"
        elif age < WORKING_MIN:
            rec["status"] = "working"
        elif age <= WAITING_MAX:
            rec["status"] = "waiting"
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
            safe_title = clean_line(title)
            if re.search(r'(?i)حساب|account|config-[a-z0-9]+|Hassan|حسن|My learning|كوكيز|جلسة|\bemail\b|إيميل|ايميل|البريد|عميل|customer|client|إرسال|ارسال|login|password|موافقة|verification|\bOTP\b|كود|محجوز|اجتماع|موعد|بكرة|غدًا|غدا|نص مهمة|مهمة العد|meeting|calendar|schedule|[0-9٠-٩]{1,2}[:٫.][0-9٠-٩]{2}\s*(?:ص|م|am|pm)|[0-9٠-٩]{1,2}\s*(?:ص|م|am|pm)', safe_title):
                safe_title = "متابعة الدور: " + role
            rec["last"] = safe_title
        else:
            rec["last"] = "آخر تقرير كان بالإنجليزي — الدور: " + role
        rec["last_at"] = last_at.astimezone(CAIRO).isoformat() if last_at else None
        people[pid] = rec

    out = {
        "generated_at": now.isoformat(),
        "people": people,
    }
    unexplained = [pid for pid, person in people.items()
                   if person["status"] == "noagent" and not NO_AGENT_EXPLANATIONS.get(pid)]
    if unexplained:
        raise SystemExit("Refusing to write data.json: noagent roles lack a recorded explanation: "
                         + ", ".join(unexplained))
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    counts = {}
    for person in people.values():
        counts[person["status"]] = counts.get(person["status"], 0) + 1
    print(json.dumps({"generated_at": now.isoformat(), "count": len(people), "status_counts": counts}, ensure_ascii=False))

if __name__ == '__main__':
    main()

