#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build public data.json from live activity plus validated written-status and private acknowledgement inputs."""
import json, re, sys
from datetime import datetime
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')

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
WORKING_MIN = 30
ACK_MAX_MIN = 90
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
        raise SystemExit('Refusing to build data.json: roster count or keys are inconsistent.')
    def load_optional(path, default):
        if not path:
            return default
        try:
            with open(path, encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print('warn: could not read input:', path, e, file=sys.stderr)
            return default
    agents = load_optional(sys.argv[1] if len(sys.argv) > 1 else None, {}).get('task_agents', [])
    msg_doc = load_optional(sys.argv[2] if len(sys.argv) > 2 else None, {})
    files = load_optional(sys.argv[3] if len(sys.argv) > 3 else None, {})
    if len(sys.argv) < 6:
        raise SystemExit('Required inputs: agents.json lastmsg.json files.json status-sources.json previous-data.json')
    status_sources = load_optional(sys.argv[4], None)
    previous_doc = load_optional(sys.argv[5], None)
    if status_sources is None or previous_doc is None:
        raise SystemExit('Refusing to build without status-sources.json and previous-data.json')
    acknowledgements = status_sources.get('employee_acknowledgements', {})
    written = status_sources.get('written_statuses', {})
    required_written = {'nader', 'rana', 'iman'}
    if not required_written.issubset(set(written) if isinstance(written, dict) else set()):
        raise SystemExit('Refusing to build without the current three written status sources.')
    previous = previous_doc.get('people', {})
    said = {}
    for aid, ts, text in msg_doc.get('rows', []):
        said[aid] = (last_said(text), parse_ts(ts))

    def find_agent(agent_hint):
        if not agent_hint:
            return None
        matches = [a for a in agents if a.get('name') and a['name'].startswith(agent_hint)]
        return matches[0] if len(matches) == 1 else None

    def safe_reason(value):
        if not isinstance(value, str):
            return None
        raw = value.strip()
        if not raw or re.search(r'(?i)https?://|www\.|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+|00)?[0-9٠-٩][0-9٠-٩\s().-]{8,}[0-9٠-٩]|agent-[A-Z0-9-]+|todo-[A-Z0-9-]+|config-[A-Za-z0-9]+', raw):
            return None
        cleaned = clean_line(raw)
        if not cleaned or len(cleaned.split()) > 5:
            return None
        return cleaned

    def record_time(record):
        return parse_ts(record.get('at') or record.get('recorded_at') or '') if isinstance(record, dict) else None

    def computed_status(last_at, now):
        if not last_at or last_at.astimezone(CAIRO).date() != now.date():
            return 'no_activity_today'
        age = max(0, (now - last_at.astimezone(CAIRO)).total_seconds() / 60)
        return 'working' if age < WORKING_MIN else 'active_today'

    now = datetime.now(CAIRO)
    people = {}
    for pid, name, role, agent_name in ROSTER:
        rec = {
            'name': name, 'role': role, 'status': 'no_activity_today',
            'computed_status': 'no_activity_today', 'status_source': 'activity',
            'status_source_label': 'محسوب من النشاط', 'status_at': None,
            'status_date': None, 'status_reason': None, 'waiting_for': None,
            'last': '', 'last_at': None, 'last_activity_at': None,
            'last_kind': None, 'note': NOTES.get(pid), 'ack_state': 'missing',
            'acknowledgement_at': None, 'acknowledgement_status': None
        }
        agent = find_agent(agent_name)
        aid = agent.get('agent_id') if agent else None
        old = previous.get(pid, {}) if isinstance(previous, dict) else {}
        activity_candidates = []
        if agent:
            task_ts = parse_ts(agent.get('last_active'))
            if task_ts:
                activity_candidates.append((task_ts, 'msg'))
        msg, msg_ts = said.get(aid, (None, None))
        if msg_ts:
            activity_candidates.append((msg_ts, 'msg'))
        file_ts = parse_ts(files.get(aid)) if isinstance(files, dict) else None
        if file_ts:
            activity_candidates.append((file_ts, 'file'))
        prev_ts = parse_ts(old.get('last_activity_at') or old.get('last_at')) if isinstance(old, dict) else None
        if prev_ts:
            activity_candidates.append((prev_ts, old.get('last_kind') or 'msg'))
        last_at, last_kind = max(activity_candidates, key=lambda item: item[0]) if activity_candidates else (None, None)
        rec['last_activity_at'] = last_at.astimezone(CAIRO).isoformat() if last_at else None
        rec['last_at'] = rec['last_activity_at']
        rec['last_kind'] = last_kind
        rec['computed_status'] = computed_status(last_at, now)
        rec['status'] = rec['computed_status']
        if msg:
            rec['last'] = msg
        elif isinstance(old, dict) and old.get('last'):
            rec['last'] = old['last']
        else:
            rec['last'] = 'لا يوجد تقرير حديث.'

        written_record = written.get(pid) if isinstance(written, dict) else None
        valid_written = None
        if isinstance(written_record, dict):
            written_state = written_record.get('status')
            written_reason = safe_reason(written_record.get('reason'))
            written_source = written_record.get('source_label')
            if written_state in {'paused_by_decision', 'waiting'} and written_reason and isinstance(written_source, str) and written_source.strip():
                valid_written = (written_state, written_reason, written_source.strip())
                rec['written_record_state'] = written_state
                rec['written_record_reason'] = written_reason
                rec['written_record_source_label'] = written_source.strip()
                rec['written_record_at'] = written_record.get('recorded_at')
                rec['written_record_date'] = written_record.get('decision_date')
            else:
                print('warn: ignored invalid written status for', pid, file=sys.stderr)

        ack = acknowledgements.get(pid) if isinstance(acknowledgements, dict) else None
        ack_ts = record_time(ack)
        if isinstance(ack, dict) and ack.get('at') and not ack_ts:
            rec['ack_state'] = 'missing_time'
        elif isinstance(ack, dict) and ack_ts:
            rec['acknowledgement_at'] = ack_ts.astimezone(CAIRO).isoformat()
            ack_status = ack.get('status')
            ack_reason = safe_reason(ack.get('reason'))
            waiting_for = safe_reason(ack.get('waiting_for')) if ack.get('waiting_for') else None
            invalid_wait = ack_status == 'waiting' and not waiting_for
            working_while_waiting = ack_status == 'working' and (waiting_for or re.search(r'(?i)wait|مستني|مستنية|انتظار', str(ack.get('reason') or '')))
            valid_status = ack_status in {'working', 'waiting'}
            if not valid_status or not ack_reason or invalid_wait or working_while_waiting:
                rec['ack_state'] = 'rejected'
            elif ack_ts.astimezone(CAIRO) > now:
                rec['ack_state'] = 'missing_time'
            else:
                age = max(0, (now - ack_ts.astimezone(CAIRO)).total_seconds() / 60)
                rec['acknowledgement_status'] = ack_status
                if age > ACK_MAX_MIN:
                    rec['ack_state'] = 'old'
                else:
                    rec['ack_state'] = 'current'
                    rec['status'] = ack_status
                    rec['status_source'] = 'employee_ack'
                    rec['status_source_label'] = 'إقرار الموظف'
                    rec['status_at'] = rec['acknowledgement_at']
                    rec['status_reason'] = ack_reason
                    rec['waiting_for'] = waiting_for
                    rec['last'] = ack_reason

        if rec['status_source'] != 'employee_ack' and valid_written:
            written_state, written_reason, written_source = valid_written
            rec['status'] = written_state
            rec['status_source'] = 'written_record'
            rec['status_source_label'] = written_source
            rec['status_reason'] = written_reason
            rec['waiting_for'] = safe_reason(written_record.get('waiting_for')) if written_record.get('waiting_for') else None
            rec['status_at'] = written_record.get('recorded_at')
            rec['status_date'] = written_record.get('decision_date')
            rec['last'] = written_reason

        if rec['status_source'] not in {'employee_ack', 'written_record'}:
            rec['status'] = rec['computed_status']
            rec['status_source'] = 'activity'
            rec['status_source_label'] = 'محسوب من النشاط'
            rec['status_at'] = rec['last_activity_at']
            rec['status_reason'] = None
        people[pid] = rec

    source_counts = {'employee_ack': 0, 'written_record': 0, 'activity': 0}
    status_counts = {}
    for person in people.values():
        source_counts[person['status_source']] += 1
        status_counts[person['status']] = status_counts.get(person['status'], 0) + 1
    out = {
        'generated_at': now.isoformat(),
        'timezone': 'Africa/Cairo',
        'summary': {
            'total_roles': len(people),
            'employee_ack_count': source_counts['employee_ack'],
            'written_record_count': source_counts['written_record'],
            'activity_count': source_counts['activity']
        },
        'people': people
    }
    with open('data.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({'generated_at': now.isoformat(), 'count': len(people), 'source_counts': source_counts, 'status_counts': status_counts}, ensure_ascii=False))

if __name__ == '__main__':
    main()
