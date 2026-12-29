"""Filling the memory from the user's own AI: the prompt they send it, and reading its answer. Nothing here goes online or touches a file."""
import re

from engine import Problem, alike, arabic_share, fold, plain
from words import say

BOXES = [('names', 'NAMES'), ('style', 'HOW I WRITE'), ('people', 'WHO I WRITE TO'), ('languages', 'LANGUAGES'), ('prompts', 'WRITING TO AI')]
ROOM = dict(names=1200, style=800, people=800, languages=400, prompts=600)      # characters: every note goes along with a rewrite
MOST, LONG, LONG_NAME = 40, 200, 60

# The same for everyone. Example names are invented; share/build.py stops when one of them is a name from your own memory.
OPENING = 'I use ReDrafted, a small tool that rewrites my emails, chats and messages to AI.'
ASK = OPENING + """ Write its memory about me, so that what it writes sounds like me.

Use only what you really know about me: your saved memory, my instructions to you, my files, and our past chats if you can see them.

What goes under each heading
- NAMES: people, companies, places, products and projects I write about, spelled my way. Only the name: not who or what it is. Use = only when one thing has two names, such as a short form or another alphabet: ACT = Acme Trading
- HOW I WRITE: how my finished text should read, not habits I want to lose. Tone, sentence length, words I use or avoid, how I open and close, how I write dates and amounts.
- WHO I WRITE TO: groups of people and the tone for each, with names in brackets. Only where you know the tone. Example: Managers (Sara, Tom): brief and formal
- LANGUAGES: each language I write in, and how I use it. Example: Spanish: formal in emails, relaxed in chats
- WRITING TO AI: how I like to give instructions to an AI, and the names of tools and projects I mention to it.

Rules
- Never guess. If you know nothing for a heading, leave it empty.
- One fact per line, starting with "- ", 15 words at most. The most useful first. Up to 40 lines under NAMES, up to 8 under each other heading.
- Only what helps with writing. Leave out my tasks, plans, hobbies and opinions, and do not mention ReDrafted.
- Leave out everything private: pay, prices, contract terms, passwords, phone and account numbers, addresses, health, religion, politics and family.
- Keep the headings in English, exactly as below. The lines can be in any language.
- Answer with one code block that has this form, and nothing before or after it:

```
REDRAFTED MEMORY
""" + '\n'.join('## ' + h for _, h in BOXES) + '\nEND\n```'

HEADINGS = {h: b for b, h in BOXES} | {'NAME': 'names', 'HOW YOU WRITE': 'style', 'STYLE': 'style', 'WHO YOU WRITE TO': 'people', 'PEOPLE': 'people', 'LANGUAGE': 'languages',
                                       'WHEN I WRITE TO AI': 'prompts', 'WHEN YOU WRITE TO AI': 'prompts'}
HEADING = re.compile(r'^[\s#*_>]*(?:\d+[.)]\s*)?[*_]*(' + '|'.join(sorted(HEADINGS, key=len, reverse=True)) + r')[*_]*\s*(?::[*_]*\s*(.*)|[*_\s]*)$', re.I)
BULLET = re.compile(r'^\s*(?:[-*•‣◦·–]|\d+[.)])(?:\s+|$)')
NOTHING = re.compile(r"(?:none|n/?a|nil|empty|unknown|nothing(?: (?:known|saved|yet|here|to add))*|not (?:known|available|applicable|specified)|no (?:information|data|details)\b.*|i (?:do not|don['’]t) (?:know|have)\b.*|لا يوجد|لا شيء|غير معروف)", re.I)

MONEY = r'(?:sar|usd|eur|gbp|aed|egp|sr|[$€£]|ريال|دولار)'
PRIVATE = [(re.compile(rf'{MONEY}\s?\d|\d[\d,.]*\s?(?:k|m|million)?\s?{MONEY}(?!\w)', re.I), say('It has an amount in it.')),
           (re.compile(r'[\w.+-]+@[\w-]+\.\w|(?:\d[\s().-]{0,2}){8,}'), say('It has an address or a number in it.')),
           (re.compile(r'\b(?:salar(?:y|ies)|payroll|wages?|bonus(?:es)?|passwords?|passcodes?|iban|contracts?|lawsuits?|diagnos\w+|medical|medications?|illness|therapy|pregnan\w+|religio\w+|wife|husband|daughters?|sons?|kids?|children|divorced?)\b'
                       r'|راتب|رواتب|كلمة المرور|كلمة السر|الرقم السري|زوجت|مرض', re.I), say('It may be private.'))]


def tidy(line):
    return re.sub(r'\*\*|__|`', '', line).strip(' \t*')


def name(line):
    """Only the name. "Sara: Finance Manager" would make Finance a name too, and a rewrite that uses the word would be refused."""
    line = re.sub(r'(?::|\s[-–—])\s.*$', '', line)
    first, *more = line.split('=')
    alias = re.search(r'\(([^)]+)\)', first)            # "Acme Trading (ACT)" and "نواة (Nawat Works)" are two names; "Tom (Finance Manager)" is one
    if alias and (re.fullmatch(r'[A-Z][A-Z0-9&.]{1,7}', alias[1]) or arabic_share(alias[1]) != arabic_share(first.replace(alias[0], ''))):
        more.insert(0, alias[1])
    sides = [re.sub(r'\s*\([^)]*\)', '', s).strip(' .') for s in (first, *more)]
    called = [s for s in sides[1:] if re.search(r'\b(?!I\b)\w*[A-Z\u0600-\u06ff]', s) and not re.match(r'(?:my|our|a|an) ', s, re.I)]      # "= my company" says what it is
    return ' = '.join(sides[:1] + called)


def names(line):
    if '=' in line:
        line = name(re.sub(r'(=[^,;،]*)[,;،].*$', r'\1', line))
    return [line] if '=' in line else [name(x) for x in re.split('[,;،]', line)]


def read(answer):
    """The lines of an answer, by box. Copied from a page, it can arrive without its bullets, with bold headings, or with chat around it."""
    text = plain(answer or '')[:200_000].strip()
    if not text:
        raise Problem(say('Nothing is copied yet. Copy the answer of your AI first, then press Paste.'))
    head, asked = 'REDRAFTED MEMORY', text.startswith(OPENING[:40])
    if text.upper().count(head) > 1:                     # the whole chat was copied: the last one is the answer
        text = text[text.upper().rindex(head):]
    elif asked:
        raise Problem(say('This is still the prompt. Paste it into your AI, copy its answer, then press Paste.'))
    found, box, fenced = {}, None, False
    for line in text.split('\n'):
        h = HEADING.match(line)
        if h:
            box = HEADINGS[h[1].upper()]
            found.setdefault(box, [])
            line = h[2] or ''
        elif tidy(line) == 'END' or line.strip().startswith('```') and len(found) == len(BOXES):
            break
        if box and line.strip() and not line.strip().startswith('```'):
            found[box].append(line)
    if len(found) < (1 if head in text.upper() else 2):
        raise Problem(say('This does not look like the answer. Copy all of it, from REDRAFTED MEMORY to END, then press Paste.'))
    out = {}
    for box, _ in BOXES:
        lines = found.get(box, [])
        listed = [l for l in lines if BULLET.match(l)]
        lines = [tidy(BULLET.sub('', l)) for l in listed or lines]      # with bullets, anything without one is chat
        if box == 'names':
            lines = [x for l in lines for x in names(l)]
        out[box] = [l for l in lines if l and not NOTHING.fullmatch(l.strip(' .()')) and not re.fullmatch(r'\(.*\)', l) and 'redrafted' not in l.lower()]
    if not any(out.values()):
        raise Problem(say('Your AI knows nothing about how you write yet. Try one you have used for longer, or write your notes yourself.'))
    return out


def key(s):
    return ' '.join(re.findall(r'\w+', fold(s)))


def offer(found, notes):
    """What is not in the memory yet. why: the reason a line has no tick; the user can still add it."""
    out = []
    for box, _ in BOXES:
        have = next((n['text'] for n in notes if n['id'] == box), '')
        parts = [x for p in re.split(r'[,;،\n]' if box == 'names' else r'\n|(?<=[.!?؟])\s+', have) for x in (p.split('=') if box == 'names' else [p])]
        known, used, count = {key(p) for p in parts} - {''}, len(have), 0
        for line in found.get(box, []):
            sides = [key(x) for x in (line.split('=') if box == 'names' else [line])]
            if count == MOST:
                break
            if all(s in known for s in sides) or box != 'names' and any(alike(line, k) > 0.9 for k in known):
                continue
            known.update(sides)
            count += 1
            why = next((w for r, w in PRIVATE if r.search(line)), '') or (say('It is long.') if len(line) > (LONG_NAME if box == 'names' else LONG) else
                                                                       say('This box is nearly full.') if used + len(line) + 1 > ROOM[box] else '')
            used += 0 if why else len(line) + 1
            out.append(dict(box=box, text=line, why=why))
    return out
