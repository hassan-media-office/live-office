#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""يبني data.json من حالة وكلاء الفريق الحقيقية (tools tasks list) + آخر رسالة لكل وكيل (chat_events)."""
import json, re, sys
from datetime import datetime, timezone, timedelta

CAIRO = timezone(timedelta(hours=2))

# الخريطة: الشخص -> الوكيل الحقيقي اللي وراه (أو None لو مفيش وكيل)
ROSTER = [
    ("yasser",  "ياسر عبد الحميد", "مدير الشركة",      "agent-01MA5VGSXG2JX8JWNVPRMHX524"),
    ("hisham",  "هشام فتحي",       "التواصل",          "agent-01MA6K2T4HXAPXG3TRQTFNH6FB"),
    ("mai",     "مي عبد الله",     "الفريلانس",        "agent-01MA6Q94WDWV6C1Y0Y6FGYY0N8"),
    ("karim",   "كريم منصور",      "الميديا باير",     "agent-01MA74108AJ76ZDQK80G62AD31"),
    ("omar",    "عمر لطفي",        "الكاتب",           "agent-01MA6H6RFQY0D7GSKNZWJY956T"),
    ("mostafa", "مصطفى عادل",      "الفيديو",          "agent-01MA5VRGP90GBGQHW3VGY15SYZ"),
    ("salma",   "سلمى رشدي",       "الصور",            "agent-01MA5VREN7G1M4XNBC205EF2JX"),
    ("heba",    "هبة منير",        "مدير الصفحات",     "agent-01MA5VK9CFMC80DPEFP6SSE1KF"),
    ("khaled",  "خالد مسعود",      "الباحث",           "agent-01MA5VRK1BFAVRPS9WYT39D2V2"),
    ("eman",    "إيمان فؤاد",      "HR",               "agent-01MA5VKEF7A3HKQQHXKABXXR5S"),
    ("ziad",    "زياد حسن",        "الذاكرة",          "agent-01MA5VKBQ5N1QP7SJ6680MRDXY"),
    ("sherif",  "شريف عادل",       "عمليات العميل",    None),
    ("rana",    "رنا مجدي",        "الردود",           None),
    ("mona",    "منى حجازي",       "البوابة",          None),
    ("amir",    "أمير صابر",       "المحاسب",          None),
    ("yasmin",  "ياسمين نبيل",     "محلل البيانات",    None),
    ("samir",   "سمير الجندي",     "المستشار القانوني", None),
]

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
    return t

def last_said(text):
    """أول سطر عربي في آخر رسالة بعتها الوكيل."""
    if not text: return None
    i = text.find('--message-stdin')
    if i == -1:
        body = re.sub(r'```.*?```', '', text, flags=re.S)
    else:
        m = re.search(r"<<'?EOF'?\s*((?:\\+n)+)(.*)", text[i:], re.S)
        if not m: return None
        body = m.group(2)
    lines = re.split(r'(?:\\+n)+', body)
    first = None
    cand = None
    loose = None
    for ln in lines[:60]:
        c = clean_line(ln)
        if not c: continue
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
               "last": "", "last_at": None, "agent": None, "agent_id": aid}
        a = by_id.get(aid) if aid else None
        if not a:
            rec["last"] = "الدور متعرّف، ومفيش وكيل متسجّل عليه لسه."
            people[pid] = rec
            continue
        rec["agent"] = a.get('name')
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
        if last_at is None:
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
        elif title and len(ARABIC.findall(title)) >= 6:
            rec["last"] = title
        else:
            rec["last"] = "آخر تقرير كان بالإنجليزي — الدور: " + role
        rec["last_at"] = last_at.astimezone(CAIRO).isoformat() if last_at else None
        rec["open_todos"] = len(todos)
        people[pid] = rec

    out = {
        "generated_at": now.isoformat(),
        "generated_label": now.strftime('%Y-%m-%d %H:%M'),
        "source": "حالة وكلاء الفريق ومهامهم المفتوحة من المنصة (tools tasks + todos)",
        "people": people,
    }
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: (v['status'], v['last'][:60]) for k, v in people.items()}, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()

