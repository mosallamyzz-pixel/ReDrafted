"""A whole email from Rewrite, Friendly and Professional: a greeting, the message, and a closing line.
The AI writes the message and says who it speaks to. The greeting and the closing are put there in code, so they are right whatever the model sends back."""
import re

import checks
from translate import fold

PROGRAMS = {'olk.exe', 'outlook.exe', 'hxoutlook.exe', 'thunderbird.exe'}
BROWSERS = {'chrome.exe', 'msedge.exe', 'firefox.exe', 'brave.exe', 'opera.exe', 'vivaldi.exe', 'arc.exe'}
PAGE = re.compile(r'(?:^|[-–—|]\s)(?:Gmail|Outlook|(?:Yahoo|Proton|Zoho|iCloud) Mail)(?=\s*(?:$|[-–—|]|and \d+ more))')
OTHER_FIELD = re.compile(r'\b(?:subject|search|to|cc|bcc|recipients)\b|الموضوع|بحث|إلى|نسخة', re.I)      # in an email program, but not the message

HI = (r'(?:(?:hi|hello|hey|dear|good\s+(?:morning|afternoon|evening|day))\b|(?:و?عليكم\s+السلام|السلام\s+عليكم)(?:\s+ورحم[ةه]\s+الله(?:\s+وبركاته)?)?'
      r'|(?:مرحب[اًا]+|[أاه]هل[اًا]+(?:\s+وسهل[اًا]+)?|هلا(?:\s+والله)?|صباح\s+الخير|مساء\s+الخير|تحي[ةه]\s+طيب[ةه](?:\s+وبعد)?|عزيز(?:ي|تي))(?!\w))')
TITLE = r'(?:\s+(?:mr|mrs|ms|dr|eng|prof)\.)?'
GREETING = re.compile(rf'\s*({HI})(?:({TITLE}[^\n.?!؟,،:]{{0,45}})[,،:!.]?[ \t]*\n\s*|({TITLE}(?:\s+[^\s,،.?!؟]+){{0,4}}?)(?:\s*[,،]|\s+[-–—](?=\s))\s*)', re.I)
ONLY_NAME = re.compile(r'\s*([^\n.?!؟,،:]{2,40})\s*[,،]\s*')
CLOSING = (r'(?:(?:(?:best|kind|warm)\s+)?regards|sincerely|best|(?:many\s+)?thanks(?:\s+(?:and|&)\s+regards|\s+in\s+advance)?|thank\s+you(?:\s+in\s+advance)?'
           r'|(?:و?تفضلوا[^\n]{0,40})|مع\s+(?:خالص\s+|فائق\s+)?(?:الشكر|التحي[ةه]|التقدير|الاحترام)[^\n]{0,20}|تحياتي|و?شكر[اًا]+(?:\s+(?:لك|لكم|جزيل[اًا]+))?)')
END = re.compile(rf'(?:\n|(?<=[.?!؟])[ \t])\s*({CLOSING}[ \t]*[,،.!]?)[ \t]*((?:\n\s*[^\n.?!؟]{{1,40}}){{0,3}})\s*$', re.I)
THANKED = re.compile(r'(?:\bthanks|\bthank\s+you|\bthx|\bregards|شكر[اًا]*|تحياتي)\W*$', re.I)
EVERYBODY = {'all', 'team', 'everyone', 'everybody', 'guys', 'both', 'sir', 'madam', 'folks', 'جميعا', 'الجميع'}


def is_mail(exe, title):
    return exe in PROGRAMS or exe in BROWSERS and bool(PAGE.search(title))


def missing(text, before, after, field=''):
    """(greeting, closing): which of the two the selected text needs, from what stands before and after it in the same message. None: it is not a message."""
    if checks.count(text) < 6 or OTHER_FIELD.search(field):
        return None
    line = next((l.strip() for l in after.split('\n') if l.strip()), '')
    goes_on = bool(re.search(r'[.?!؟]$', line)) or checks.count(line) > 12 and not line.endswith(':')      # and not a signature, or the message that is answered
    return not before.strip(), not goes_on and not re.match(rf'{CLOSING}\s*[,،.!]?\s*$', line, re.I)


def speaks_to(name, src):
    """The name as it goes into the greeting, when the text really speaks to them."""
    text, people = fold(src).lower(), [p.strip() for p in re.split(r'\s+(?:and|&)\s+|\s+و\s*(?=\w{2})|\s*[,،&]\s*', name.strip(' ,،!'), flags=re.I) if p.strip()]
    for p in people:
        for w in re.findall(r'\w+', fold(p).lower()):
            if not re.search(rf'(?<!\w)و?{re.escape(w)}(?!\w)', text):
                return ''
        if re.search(rf'(?:\bme\s+and\s+{re.escape(p.lower())}|(?<!\w){re.escape(p.lower())}(?:[\'’]s|\s+{checks.ABOUT}))', src.lower()):
            return ''
    return ' '.join(w.lower() if w.lower() in EVERYBODY | {'and'} else w[0].upper() + w[1:] for w in name.strip(' ,،!').split())


def split(text, src=''):
    """(greeting word, who, message, closing). src: the writer's text, to know a name that stands alone."""
    text, hi, who = text.strip(), '', ''
    m = GREETING.match(text)
    if m:
        hi, who = m[1], (m[2] or m[3] or '').strip()
    elif src and (m := ONLY_NAME.match(text)) and (checks.called(src).lower() == m[1].strip().lower() or text[:m.end()].endswith('\n') and speaks_to(m[1], src)):
        who = m[1].strip()
    else:
        m = None
    body = text[m.end():] if m else text
    end = END.search(body)
    bye = (end[1] + re.sub(r'\n\s*', '\n', end[2])).strip() if end else ''
    body = (body[:end.start()] if end else body).strip()
    return hi, who, body[:1].upper() + body[1:] if m else body, bye


def letter(oid, src, parts, arabic, ends, into=''):
    """The email. parts: what split() made of the reply. ends: which of the greeting and the closing are missing."""
    hi, who, body, bye = parts
    own_hi, own_who, _, own_bye = split(src)
    who = '' if re.search(r'[\[\]<>{}]|^there$', who, re.I) else who if into else speaks_to(who, src) or checks.called(src) or speaks_to(own_who, src)
    who = 'all' if oid == 'professional' and who.lower() == 'guys' else who[:1].upper() + who[1:] if who.lower() not in EVERYBODY else who
    if own_hi and hi and not into and not (hi.startswith('عزيز') and 'عزيز' not in src):       # the writer's own way to say hello
        first = 'Hello' if oid == 'professional' and hi.lower() == 'hey' else hi[0].upper() + hi[1:]
    else:
        first = 'السلام عليكم' if arabic else 'Hello' if not who else 'Dear' if oid == 'professional' else 'Hi'
    comma = '،' if arabic else ','
    hello = f'{first} {who}'.strip() + comma if ends[0] or own_hi else ''
    if own_bye or THANKED.search(src):
        names = bye.split('\n')[1:]
        close = bye if not names or into or all(fold(n).strip().lower() in fold(src).lower() for n in names) else bye.split('\n')[0]
        close = close or ('' if THANKED.search(body) else own_bye if not into else '')
    else:
        close = ''
    if not close and ends[1] and not THANKED.search(body):
        close = ('مع التحية' if arabic else 'Best regards') + comma if oid == 'professional' else ('شكرًا' if arabic else 'Thank you') + comma
    return '\n\n'.join(filter(None, (hello, body, close)))
