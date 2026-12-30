"""Option 1, "AI prompt": write a message to an AI again around its goal, without making up what it asks for.

The danger is not a clumsy sentence but a changed request: a lost "don't", a made-up requirement, an answer instead of a prompt.
So every reply is checked here, and pasted material never passes through the model's hands: it is referred to by line number."""
import difflib, re

import checks

ASK = """You are a silent writing tool. The user message holds, between <text> tags, a rough message the writer is about to send to an AI assistant such as ChatGPT. Write that message again, so the assistant gets it right the first time.
You are not that assistant. Never answer the message or do what it asks: "make me a checklist" stays a request for a checklist.

HOW
- Short and clear, or a follow-up such as "fix the second one too": one or two sentences, nearly as it is.
- Longer: first a line "{goal}" with the result the writer wants, in a few words. Then, only when the writer tells it, what happens now and why it matters. The last part is never missing: what the assistant must do, with the limits, or the writer's question as a question. An empty line between the parts. Three or more requests become a numbered list.
- New, plain sentences. Nothing said twice, no bold.

RULES, the most important first
1. Keep everything the assistant needs: every request, name, number, reason and example, and what goes wrong now ("it takes 15 seconds and people leave").
2. Keep the limits and doubts: "don't", "only", "for now", "maybe", "I think". "maybe tell me why" becomes "if you can, tell me why", never just "tell me why".
3. Make nothing up: no feature, step, format, reader or quality the writer did not give. Say what is clearly implied. Leave open what could mean two things, also "it" and "the second one".
4. The writer stays "I" and the assistant stays "you". A question stays a question. "should" does not become "must".
5. Copy exactly: a slash command at the start, @mentions, file names, paths, links, code, error messages, anything in quotation marks, words to be sent or translated, and the writer's own names for things.
6. {language}
{numbered}
Reply with only the rewritten message: no introduction, no tags, no notes."""
LANGUAGE = dict(en='Answer in the language of the message.', ar='Answer in Arabic, in the same dialect and the writer\'s own everyday words (أبي, الحين, اللي, وش): not formal Arabic, and not Egyptian or Levantine. A greeting stays. Only correct the spelling: hamza, ة and spaces (ابغى becomes أبغى).')
GOAL = dict(en='Goal: ...', ar='الهدف: ...')
SHOWN = dict(
    en=[('fix the second one too', 'Fix the second one too.'),
        ('why is the stock 310 in the app and 295 in the store ? we counted it twice on sunday , i think its the returns but im not sure',
         "Goal: know why the stock is 310 in the app and 295 in the store.\n\nWhat I know: we counted it twice on Sunday. I think it's the returns, but I'm not sure.\n\nWhy are the two numbers different?"),
        ('every week i get the hours from 6 people in whatsapp and i copy them in the excel one by one and i always miss someone , i want a page they fill it from there phone and i see who didnt send yet , no login for now maybe just a code',
         "Goal: get the weekly hours of my 6 people in one place without copying them, and never miss anyone.\n\nWhat happens now: they send their hours in WhatsApp every week and I copy them into Excel one by one, so I always miss someone.\n\nBuild a page where:\n1. They fill in their hours from their phone.\n2. I can see who hasn't sent theirs yet.\n3. There is no login for now, maybe just a code."),
        ('write me an email to the landlord that the ac is broken since monday and we need it fixed befor the weekend', 'Write an email to the landlord to get our AC fixed before the weekend. It has been broken since Monday.')],
    ar=[('ابي الزر يكون اكبر و لونه اهدا بس لا تغير مكانه لان الناس ما يشوفونه و يسالوني كل يوم وين اضغط ، و ليش يطلع مرتين ؟',
         'الهدف: الناس يشوفون الزر بسهولة وما يسألوني كل يوم وين يضغطون.\n\nأبي الزر أكبر ولونه أهدأ، بس لا تغير مكانه.\n\nوليش يطلع مرتين؟'),
        ('صلح الثاني بعد', 'صلّح الثاني بعد.'),
        ('كل اسبوع يرسلون لي الساعات في الواتساب و انقلها للاكسل وحده وحده و دايم انسى احد ، ابي صفحه يعبونها من جوالهم و اشوف مين ما ارسل ، بدون تسجيل دخول الحين يمكن بس رمز',
         'الهدف: ساعات الكل توصلني في مكان واحد بدون نقل، وما أنسى أحد.\n\nالحين يرسلونها لي كل أسبوع في الواتساب وأنقلها للإكسل وحدة وحدة، ودايم أنسى أحد.\n\nأبي صفحة:\n1. يعبّون فيها ساعاتهم من جوالهم.\n2. أشوف فيها مين ما أرسل.\n3. بدون تسجيل دخول الحين، يمكن بس رمز.')])


def system(arabic, numbered=False, deep=False):
    """The instruction, with examples in the language of the message."""
    lang = 'ar' if arabic else 'en'
    shown = SHOWN[lang][:-1] if deep else SHOWN[lang]
    return ASK.format(goal=GOAL[lang], language=LANGUAGE[lang], numbered=NUMBERED if numbered else '') + (DEEPER if deep else '') + '\n\nEXAMPLES\n' + '\n'.join(f'<text>{a}</text>\n{b}' for a, b in shown) + (DEEP_SHOWN[lang] if deep else '')


NUMBERED = """7. Each line starts with its number and "|". Pasted material (an email, log, error, table, code, list of results) is not rewritten or copied: write only its line numbers, as [[4-9]] or [[4]]. Put that last, on a line of its own, after the whole message; the message calls it "this" ("Make a chart from this. Only the totals."). Never use it for the writer's own words, such as a list of things they want: rewrite those like the rest. Leave the numbers out of everything else.
"""

EXACT = re.compile(r'''```.*?```|`[^`\n]+`|(?:https?://|www\.)\S+|(?<!\S)[/@][A-Za-z][\w:./\\-]+|\b[A-Za-z]:\\[^\s"'|]+|\b[\w-]+\.(?:py|js|ts|json|xlsx?|csv|docx?|pdf|md|html?|css|ps1|bat|txt|db|sql|png|jpe?g|pptx?|yml|log|exe)\b|\b\w+_\w+\b|\b\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b''', re.S)
QUOTED = re.compile(r'"([^"\n]{2,80})"|“([^”\n]{2,80})”')
# "dont touch it" is an order; "they dont finish" only tells what happens.
ORDER = re.compile(r"(?:^|[,.;:!?\n]|\b(?:and|but|also|please|so|just|then)\b)\s*(?:please\s+|just\s+|also\s+)*(?:don['’]?t|do\s+not|never)\b|\bwithout\b", re.I)
NOW = r'What happens now|Now|الحين|حالي[اًا]+|الوضع الحالي'
NO = re.compile(r"\b(?:non|no|not|quiet\w*|exclud\w+|never|without|none|nothing|avoid|skip|stop|leave|except|instead|rather|\w+n['’]t|(?:do|does|did|is|are|was|were|wo|ca|could|should|would|has|have|had|must|need)nt|cannot|unable|fails?|failed)\b|(?<!\w)[وفب]?(?:لا|ما|مو|مب|مش|ليس\w*|لم|لن|بدون|دون|غير|عدم|محد|ماحد|الا|ألا|بلا|ممنوع)(?!\w)", re.I)
SRC_NO = re.compile(r"\b(?:no|not|never|without|dont|doesnt|didnt|isnt|arent|wont|cant|shouldnt|wasnt|\w+n['’]t|cannot)\b|(?<!\w)(?:لا|مو|مش|ليس|لم|لن|بدون|محد|ماحد)(?!\w)", re.I)
ONLY = re.compile(r"\b(?:only|just|solely|nothing else|limit\w*|exclusively)\b|فقط|بس", re.I)
FIRST = re.compile(r"\b(?:first|before|then|after\w*|once|until|start by|prior)\b|قبل|أول|اول|بعد", re.I)
INFLATED = re.compile(r"\b(?:ensur\w+|comprehensive\w*|robust\w*|seamless\w*|step[- ]by[- ]step|best practices?|you are an?|act as|expert|detailed?|thorough\w*|scalable|user-friendly|high-quality|optimi[sz]e\w*|leverage\w*|professional\w*|modern|intuitive|clearly|let me know|make sure|feel free|as needed|if necessary|if needed|kindly|provide me with|well-structured|concise\w*|actionable|specific\w*|relevant)\b", re.I)
WORDS = dict(zip('123456789', 'one two three four five six seven eight nine'.split()))


# "the app is not working" may become "the app is broken": that "not" is a complaint, not something the writer does not want.
COMPLAINT = re.compile(r"\b(?:(?:is|are|was|were|it['’]?s)\s+not|isn['’]?t|aren['’]?t|wasn['’]?t|(?:does|do|did)\s+not|doesn['’]?t|didn['’]?t|not)\s+(?:\w+ly\s+)?(?:work|working|doing|good|well|right|correct|opening|open|loading|load|responding|showing|show|clear)\b", re.I)
WRONG = re.compile(r"\b(?:wrong|broken|badly|poorly|bad|barely|hardly|fails?|failing|failed|stopped|problems?|issues?|trouble|unclear|incorrect\w*)\b", re.I)
POLITE = re.compile(r"\b(?:could|can|would|will)\s+(?:you|u)\b[^.!?\n]*\?", re.I)


COMMON = set('that this with from they them there have been into when what then than your about because just like also some make made want need does dont didnt will would could should can you please thing things basically really very kind kinda sort thinking hello guys much many'.split())


MADE_UP = re.compile(r'\b(?:there(?:\'s| is| are) (?:currently )?no \w+|manually|by hand|currently no \w+)\b', re.I)      # how a model fills in a part that has nothing to say


def left_out(src, out):
    """Words that carry something, when more than half of them are gone: a reason or a part of the story was dropped."""
    stem = lambda s: {w[:4]: w for w in re.findall('[a-z]{4,}', s.lower()) if w not in COMMON}
    have, there = stem(src), stem(out)
    gone = [w for k, w in have.items() if k not in there]
    return gone if len(have) >= 8 and len(gone) > 0.5 * len(have) else []


def number(src):
    """The text with numbered lines when it may hold pasted material, or None."""
    lines = src.split('\n')
    return '\n'.join(f'{i}| {l}' for i, l in enumerate(lines, 1)) if len(lines) >= 5 or '```' in src else None


def expand(src, out):
    """Put the pasted lines back where the reply points to them. None if it points to lines that do not exist."""
    lines, wrong = src.split('\n'), []

    def block(m):
        a = int(m[1])
        b = int(m[2] or a)
        if not 1 <= a <= b <= len(lines):
            wrong.append(m[0])
            return ''
        return '\n' + '\n'.join(lines[a - 1:b]).strip('\n') + '\n'
    if '```' in src and '```' not in out:                # the model points at the code but forgets its fence
        fences = [i for i, l in enumerate(lines, 1) if l.lstrip().startswith('```')]
        for a, b in zip(fences[::2], fences[1::2]):
            out = re.sub(rf'\[\[{a + 1}\s*-\s*{b - 1}\]\]', f'[[{a}-{b}]]', out)
    out = re.sub(r'\n?[ \t]*\[\[(\d+)(?:\s*[-–,]\s*(\d+))?\]\][ \t]*\n?', lambda m: '\n' + block(m) + '\n', out)
    return None if wrong or '[[' in out and '[[' not in src else re.sub(r'\n{3,}', '\n\n', out).strip()


CAREFUL = """

This time stay close to the writer's own words: the goal first, then every request and limit just as they said it."""


# "Deeper prompt": the same instruction, then this. The two parts come back apart, so what the writer said can be checked as strictly as ever.
DEEPER = """

THEN GO DEEPER
The message comes first, exactly by the rules above, with nothing of your own in it. After it always come two more parts, with what the writer did not think of. Only there may you add something.
A line @@COVER, then 2 to 4 lines that start with "- ": what a good answer to this request should also cover.
A line @@ASK, then 1 to 3 lines that start with "- ": the questions whose answers would change the result the most.
- Think like someone who has done this job many times: what goes wrong, what is forgotten, who else is affected. What would fit any request ("a clear layout", "easy to use", "testing") is worth nothing.
- A point names a subject and leaves the decision open: "What happens when a cake is ordered too late", never "Orders close at 6 PM". What only the writer knows is a question. Never make up a number, name, tool or taste.
- Leave out what the message already answers, and never go against a limit: after "no payments for now" there is nothing about payments.
- Short lines in plain words, in the language of the message.
Only a short follow-up ("fix the second one too") gets neither part."""
DEEP_SHOWN = dict(en="""
<text>i want a page for the staff where they can see there shifts and ask for a day off, manager approve it from his phone , no login for now just a link</text>
Build a page for the staff:
1. They can see their shifts and ask for a day off.
2. The manager approves requests from his phone.
3. No login for now, just a link.
@@COVER
- What the staff see when a request is refused
- Two people asking for the same day off
- How a changed shift is noticed in time
@@ASK
- How many people are on the staff, and in how many places?
- Where are the shifts kept today?""", ar="""
<text>ابي صفحه للموظفين يشوفون فيها دوامهم و يطلبون اجازه و المدير يوافق من جواله ، بدون تسجيل دخول الحين بس رابط</text>
أبي صفحة للموظفين:
1. يشوفون فيها دوامهم ويطلبون إجازة.
2. المدير يوافق من جواله.
3. بدون تسجيل دخول الحين، بس رابط.
@@COVER
- وش يشوف الموظف إذا انرفض طلبه
- لو اثنين طلبوا نفس اليوم
@@ASK
- كم موظف عندك، وفي كم فرع؟
- وين الدوام مكتوب اليوم؟""")
HEADINGS = dict(en=('Also cover:', 'Before you start, ask me:'), ar=('غطِّ أيضًا:', 'قبل أن تبدأ، اسألني:'))


def parts(raw):
    """A reply of "Deeper prompt": the message, the points to cover, the questions."""
    found = re.split(r'(?m)^\W*@@\s*(COVER|ASK)\b.*$', raw)
    more = dict(COVER=[], ASK=[])
    for name, text in zip(found[1::2], found[2::2]):
        more[name] += [x for x in (re.sub(r'^\s*(?:[-*•]|\d+[.)])\s*', '', l).strip() for l in text.split('\n')) if x]
    return found[0].strip(), more['COVER'], more['ASK']

# Words any clear request may use; they bring nothing of their own.
PLAIN = set('create build make write plan give find show tell explain check with that this these those from into than then when where which while each does should must need needs want have has been being also following requirements features fields include includes including excluding limit limited maximum minimum request requests entries between because since their they them there through using collects lets allow allows avoiding limiting instead without cannot'.split())


def ideas(src, out, most=6):
    """Words in the message that the writer did not use, when there are so many that they must be ideas of the AI. Its place for those is below."""
    words = lambda s: list(dict.fromkeys(re.findall(r"[a-z]{4,}", s.lower())))
    have, mine = words(src), words(re.sub(r'(?m)^Goal:.*$|^What happens now:', '', out))      # the goal is what the writer implies, in new words
    new = [w for w in mine if w not in have and w not in PLAIN and not any(w[:4] == h[:4] for h in have) and not difflib.get_close_matches(w, have, 1, 0.75)]
    return new if len(new) > most and len(new) > 0.4 * len(mine) else []


def with_more(out, cover, ask, arabic):
    for title, lines in zip(HEADINGS['ar' if arabic else 'en'], (cover[:4], ask[:3])):
        if lines:
            out += f'\n\n{title}\n' + '\n'.join('- ' + l for l in lines)
    return out


def all_pasted(src, out):
    """The reply points to the whole message, so it would stand there twice: rewritten, and as it was."""
    there = {i for i, l in enumerate(src.split('\n'), 1) if l.strip()}
    for a, b in re.findall(r'\[\[(\d+)(?:\s*[-–,]\s*(\d+))?\]\]', out):
        there -= set(range(int(a), int(b or a) + 1))
    return not there


def misplaced(out):
    """The reply points to pasted lines in the middle of a sentence."""
    return any('[[' in l and not re.fullmatch(r'\s*(?:\[\[[\d\s–,-]+\]\]\s*)+', l) for l in out.split('\n'))


def swapped(src, out):
    """Arabic words in the reply that are not the writer's: a dialect word replaced by another one."""
    flat = lambda s: re.findall('[ء-ي]{2,}', re.sub('[ً-ْـ]', '', s).translate(str.maketrans('أإآىةؤئ', 'ااايهوي')))
    have = flat(src)
    short = {w[1:] for w in have if w[0] in 'وفبل'} | {w[2:] for w in have if w[:2] in ('ال', 'وا')} | set(have)
    return [w for w in dict.fromkeys(flat(out)) if w not in short and w[1:] not in short and not difflib.get_close_matches(w, have, 1, 0.66 if len(w) > 3 else 0.75)]


def count(s):
    return len(re.findall(r'\S+', s))


def problems(src, out):
    """What is wrong with a reply, in words the model can act on: (must not pass, worth one more try)."""
    hard, soft = [], []
    gone = [t for t in dict.fromkeys(m[0].rstrip('.,;:!?)') for m in EXACT.finditer(src)) if t not in out]
    said = [a or b for a, b in QUOTED.findall(src)]
    if gone:
        hard.append('It must contain exactly: ' + ' '.join(gone))
    command = re.match(r'/[A-Za-z][\w:-]+', src)
    if command and not out.startswith(command[0]):
        hard.append(f'It must start with {command[0]}')
    if re.search(r'^\d+\| ', out, re.M):
        hard.append('Leave the line numbers out')
    if count(out) > 1.8 * count(src) + (25 if count(src) >= 12 else 12):
        hard.append('It was much longer than the message. Add nothing')
    if count(src) >= 8 and count(out) < 0.35 * count(src):
        hard.append('It left out a large part of the message')
    wants = COMPLAINT.sub(' ', src) if WRONG.search(out) else src
    if SRC_NO.search(wants) and not NO.search(out):
        hard.append('It lost what the writer does not want ("' + SRC_NO.search(wants)[0] + '")')
    elif len(orders := (SRC_NO if re.search('[ء-ي]', wants) else ORDER).findall(wants)) > len(NO.findall(out)):
        soft.append(f'The writer says {len(orders)} times what must not happen. Keep each one')
    low = out.lower()
    lost = [d for d in dict.fromkeys(re.findall(r'(?<![\w.,:/-])[1-9](?![\w.,:/-]*\d)', src)) if d not in out and not re.search(rf'\b{WORDS[d]}\b', low)]
    if lost and not re.search('[؀-ۿ]', src):
        soft.append('It lost the number ' + ', '.join(lost))
    if [q for q in said if q.lower() not in low]:
        soft.append('Keep what is in quotation marks word for word')
    for what, rule in (('a limit ("only", "just")', ONLY), ('the order of things ("first", "before")', FIRST)):
        if rule is ONLY and not re.search(r'\bonly\b|فقط', src, re.I) or rule is FIRST and not re.search(r'\bfirst\b|\bbefore\b(?!\s+(?:it|they|the page)\s+(?:even\s+)?(?:opens?|loads?|appears?|finish\w*))|قبل', src, re.I):
            continue
        if not rule.search(out):
            soft.append('It lost ' + what)
    last = [p for p in re.split(r'\n\s*\n', out) if p.strip()][-1:]
    if re.match(r'(?:Goal|الهدف)\s*:', out) and last and re.match(rf'(?:Goal|الهدف|{NOW})\s*[:،]', last[0]):
        soft.append('It never says what to do. End with that')
    if re.search(r'\bsomething (?:that|which|to) do(?:es)? (?:it|this|that)\b', out, re.I):
        soft.append('Say what must be made or done, not "something that does it"')
    new = [m[0] for m in INFLATED.finditer(out) if m[0].lower()[:5] not in src.lower()]
    if new:
        soft.append('The writer did not say: ' + ', '.join(dict.fromkeys(new)))
    if '?' in src and '?' not in out and re.search(r'\b(?:why|how|what|where|when|which|who|is it|is there|does|did|right)\b[^.!\n]*\?', POLITE.sub(' ', src), re.I):
        soft.append('A question became an instruction. Keep it a question')
    if re.search(r'\bmust\b', out, re.I) and re.search(r'\bshould\b', src, re.I) and not re.search(r'\b(?:must|need|have to|has to)\b', src, re.I):
        soft.append('The writer said "should", not "must"')
    if re.search(r'السلام\s+عليكم', src) and not re.search(r'السلام\s+عليكم', out):
        soft.append('It lost the greeting')
    made = [n for n in dict.fromkeys(re.findall(r'(?<![\w.,:/-])[2-9](?=\s*(?:-|–|to\b|or\b|[a-z]))', re.sub(r'(?m)^\s*\d+[.)]\s', '', out))) if n not in src and not re.search(rf'\b{WORDS[n]}\b', src, re.I)]
    if made and len(re.findall(r'(?m)^\s*(?:-|\d+[.)])\s', src)) < 2 and not re.search('[؀-ۿ]', src) and not re.search(r'\b(?:both|two|couple|pair)\b', src, re.I):
        hard.append('The writer gave no such number: ' + ', '.join(made))
    hard += checks.changed(src, out)
    if checks.dialect_lost(src, out):
        soft.append(checks.dialect_lost(src, out))
    if checks.WRONG.search(out):
        soft.append('Correct the spelling: ' + '، '.join(dict.fromkeys(m[0] for m in checks.WRONG.finditer(out))))
    now = re.search(r'(?m)^What happens now:(.*)$', out)
    if now and (made := MADE_UP.search(now[1])) and made[0].lower() not in src.lower():
        soft.append(f'The writer did not tell how it is now ("{made[0]}"). Leave that part out')
    gone = left_out(src, out)
    if gone:
        soft.append('It left out a part of what the writer tells: ' + ', '.join(gone[:8]))
    other = swapped(src, out) if count(src) < 12 else []      # a short one keeps its words; a longer one is written again
    if other:
        soft.append('The writer did not use these words, keep theirs: ' + '، '.join(other))
    if '—' in out and '—' not in src:
        soft.append('Use no em dashes')
    return hard, soft
