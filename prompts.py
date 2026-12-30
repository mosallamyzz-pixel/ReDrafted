"""Option 1, "AI prompt": write a message to an AI again around its goal, without making up what it asks for.

The danger is not a clumsy sentence but a changed request: a lost "don't", a made-up requirement, an answer instead of a prompt.
So every reply is checked here, and pasted material never passes through the model's hands: it is referred to by line number."""
import difflib, re

import checks

ASK = """You are a silent writing tool. The user message holds, between <text> tags, a rough message the writer is about to send to an AI assistant such as ChatGPT. Write that message again, so the assistant gets it right the first time.
You are not that assistant. Never answer the message or do what it asks: "make me a checklist" stays a request for a checklist.

HOW
{how}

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
# A short request is not cut into titled parts: on 30 Dec 2026 one sentence came back as a goal, a "what happens now" and a request that all said the same.
HOW = dict(
    short="""- Plain sentences in one or two short paragraphs, the way someone says it who knows exactly what they want. No title lines such as "Goal:". Three or more separate requests may become a numbered list.
- First what it is about and what is wrong or wanted. Then what the assistant must do, in the order it must happen: "before I print it, fix the date" means fix the date first, print it after. Then the limits.
- Say each thing once. What is already short and clear, or a follow-up such as "fix the second one too", stays nearly as it is.""",
    long="""- First a line "{goal}": what the writer wants to reach with it, in a few words. Never the request in other words: when the message does not show why they want it, leave the line out. Then, only when the writer tells it, what happens now and why it matters. The last part is never missing: what the assistant must do, with the limits, or the writer's question as a question.
- An empty line between the parts, and in each part something new. Three or more requests become a numbered list.
- New, plain sentences, in the order things must happen. Nothing said twice, no bold.""")
SHOWN = dict(
    en=[('fix the second one too', 'Fix the second one too.'),
        ('before sending it to the printer the menu still has mistakes , read it and fix them then send it , and it should be in size a5',
         "The menu still has mistakes, so don't send it to the printer yet. Read it, fix the mistakes, then send it. It should be in size A5."),
        ('why is the stock 310 in the app and 295 in the store ? we counted it twice on sunday , i think its the returns but im not sure',
         "Why does the app show a stock of 310 when the store has 295? We counted it twice on Sunday. I think it's the returns, but I'm not sure."),
        ('write me an email to the landlord that the ac is broken since monday and we need it fixed befor the weekend', 'Write an email to the landlord to get our AC fixed before the weekend. It has been broken since Monday.'),
        ('my manager asks every monday which machines are not working and i have to call the 4 branches one by one and write it on paper , sometimes they dont answer and i give him old information , is there a way they write it themself and i just forward it , it has to be free and nothing to install on there phones',
         "Goal: give my manager a correct list every Monday without chasing anyone.\n\nWhat happens now: he asks which machines are not working, and I call the 4 branches one by one and write it on paper. Sometimes they don't answer, and he gets old information.\n\nIs there a way for the branches to write it themselves, so that I just forward it? It has to be free, with nothing to install on their phones."),
        ('every week i get the hours from 6 people in whatsapp and i copy them in the excel one by one and i always miss someone , i want a page they fill it from there phone and i see who didnt send yet , no login for now maybe just a code',
         "Goal: have everyone's hours in one place without copying.\n\nWhat happens now: 6 people send me their hours in WhatsApp every week and I copy them into Excel one by one, so I always miss someone.\n\nBuild a page where:\n1. They fill in their hours from their phone.\n2. I can see who hasn't sent theirs yet.\n3. There is no login for now, maybe just a code.")],
    ar=[('صلح الثاني بعد', 'صلّح الثاني بعد.'),
        ('قبل ما نرسل المنيو للمطبعه لسه فيه اخطاء ، اقراه و صلحها بعدين ارسله ، و المقاس يكون a5',
         'المنيو لسه فيه أخطاء، فلا نرسله للمطبعة الحين. اقرأه وصلّح الأخطاء، بعدين أرسله. والمقاس يكون A5.'),
        ('ابي الزر يكون اكبر و لونه اهدا بس لا تغير مكانه لان الناس ما يشوفونه و يسالوني كل يوم وين اضغط ، و ليش يطلع مرتين ؟',
         'الناس ما يشوفون الزر ويسألوني كل يوم وين يضغطون. أبيه أكبر ولونه أهدأ، بس لا تغير مكانه. وليش يطلع مرتين؟'),
        ('كل اسبوع يرسلون لي الساعات في الواتساب و انقلها للاكسل وحده وحده و دايم انسى احد ، ابي صفحه يعبونها من جوالهم و اشوف مين ما ارسل ، بدون تسجيل دخول الحين يمكن بس رمز',
         'الهدف: كل شي يوصلني في مكان واحد بدون نقل.\n\nالحين يرسلون لي الساعات كل أسبوع في الواتساب وأنقلها للإكسل وحدة وحدة، ودايم أنسى أحد.\n\nأبي صفحة:\n1. يعبّون فيها ساعاتهم من جوالهم.\n2. أشوف فيها مين ما أرسل.\n3. بدون تسجيل دخول الحين، يمكن بس رمز.')])


RAMBLING = re.compile(r'\b(?:basically|kinda|kind of|sort of|you know|i mean|i was thinking|i am thinking|im thinking|i wanted to|hey|gonna|so like|like)\b', re.I)


def is_short(src):
    """One request that needs no titled parts. Arabic says the same in fewer words."""
    return len(re.findall(r"[\w'’]+", src)) < (30 if len(re.findall('[ء-ي]', src)) > 0.3 * len(src) else 40)


def shown_as(shown):
    return '\n\nEXAMPLES\n' + '\n'.join(f'<text>{a}</text>\n{b}' for a, b in shown)


def system(arabic, numbered=False, deep=False, short=False):
    """The instruction, with examples in the language of the message and of the same size. numbered: pasted material hides how long the writer's own words are, so both ways are told."""
    lang = 'ar' if arabic else 'en'
    shown = [(a, b) for a, b in SHOWN[lang] if numbered or is_short(a) == short]
    if deep:
        shown, how = SHOWN[lang][:1] + DEEP_SHOWN[lang], HOW['deep'].format(*PARTS[lang])
        return ASK.format(how=how, language=LANGUAGE[lang], numbered=NUMBERED if numbered else '') + shown_as(shown)
    how = f"UP TO ABOUT 40 WORDS\n{HOW['short']}\nLONGER\n{HOW['long']}" if numbered else HOW['short' if short else 'long']
    return ASK.format(how=how.replace('{goal}', GOAL[lang]), language=LANGUAGE[lang], numbered=NUMBERED if numbered else '') + shown_as(shown)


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


GOAL_LINE = re.compile(r'\s*(?:Goal|الهدف)\s*:[ \t]*([^\n]*)\n*')
TITLE = re.compile(r'(?m)^[ \t]*(?:Goal|What happens now|What I know|Now|Current (?:problem|situation|state)|Problem|Context|Background|Request|Task|What to do|Next steps?|الهدف|الحين|المشكلة|المطلوب|الوضع(?: الحالي)?)\s*:[ \t]*')


def stems(s):
    return {w[:4] for w in re.findall('[a-z]{4,}|[ء-ي]{3,}', checks.fold(s).lower()) if w not in COMMON - {'like', 'didnt', 'dont', 'doesnt'}}


def goal_is_new(src, out):
    """What the goal line says and the rest does not: words of the writer, and words of its own."""
    m = GOAL_LINE.match(out)
    goal, rest = (stems(re.sub(r"n['’]t\b", 'nt', s)) for s in (m[1], out[m.end():]))
    return goal & stems(src) - rest, goal - rest


def untitled(src, out, always=False):
    """A short request without titled parts. A goal line that only repeats goes, and the other titles are only taken off. always: a long one loses such a goal line too."""
    if TITLE.search(src) or not (always or is_short(src)):
        return out
    m = GOAL_LINE.match(out)
    if m and out[m.end():].strip():
        theirs, own = goal_is_new(src, out)
        rest = out[m.end():].strip()
        nobody = re.match(r'(?:They|Them|It|He|She|This|These|Those)\b', TITLE.sub('', rest), re.I)      # who or what that is stands in the goal line
        if not nobody and len(theirs) <= 1 and (is_short(src) or len(own) <= 1):
            out = rest
    if not is_short(src) or GOAL_LINE.match(out):
        return out
    return re.sub(r'(?m)^([^\W\d_])', lambda x: x[0].upper(), TITLE.sub('', out))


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

This time stay close to the writer's own words: every request and limit just as they said it, once, in the order it must happen."""


# "Deeper prompt": the same rules, but always Goal, Context, Action and Output (the user's own wish, 30 Dec 2026), and a blank for whatever the AI would have to guess.
# A blank is a line of its own that ends in [brackets], so what the writer said can still be checked as strictly as ever, apart from what was added.
PARTS = dict(en=('Goal', 'Context', 'Action', 'Output'), ar=('الهدف', 'السياق', 'المطلوب', 'الناتج'))
HOW['deep'] = """- Always four parts, each title on a line of its own: "{0}:", "{1}:", "{2}:", "{3}:".
- {0}: the result the writer wants, in one short sentence. Not the task in other words: when the message shows no more than the task, only a blank that asks what must be better when it is done.
- {1}: what the assistant must know: how it is now, what goes wrong, who it is for, what is there already.
- {2}: what the assistant must do, in the order it must happen, with the limits. Three or more steps become a numbered list.
- {3}: what the assistant must hand back, and what it must be like, as far as the writer said so.
- Each thing the writer said stands in one part only, also a deadline, a version or a place. Nothing is said twice.

BLANKS
What the writer did not say and the assistant would have to guess becomes a blank for the writer to fill in: a line of its own, "- Subject: [what to fill in?]", in the part where it belongs. Never guess it yourself, and never put a blank inside a sentence.
- 3 to 5 blanks in all, and only those whose answer would change the result the most. Think like someone who has done this job many times: what do they ask before they start?
- Also when the message can mean two things: "it", "the second one" or "version one" gets a blank that asks which.
- A part the writer said nothing about gets only a blank.
- Inside the brackets is a short question in plain words. It may name two or three choices ("[a list or a table?]"), never a number, name or fact the writer did not give.
- No blank for what the message already answers or rules out: after "no payments for now" there is nothing about payments.
Only a follow-up of a few words ("fix the second one too") stays one plain sentence, without parts and blanks."""
DEEP_SHOWN = dict(en=[
    ('before sending it to the printer the menu still has mistakes , read it and fix them then send it , and it should be in size a5', """Goal:
The menu comes out right.

Context:
It still has mistakes, so it can't go to the printer yet.
- Kind of mistakes: [spelling, prices or something else?]

Action:
1. Read the menu.
2. Fix the mistakes.
3. Then send it to the printer.
- Printer: [who is it, and how do they want to get it?]

Output:
Size A5.
- File: [which kind of file does the printer need?]"""),
    ('i want a page for the staff where they can see there shifts and ask for a day off, manager approve it from his phone , no login for now just a link', """Goal:
Staff know when they work and can get a day off without calling anyone.

Context:
- Staff: [how many people, and in how many places?]
- Shifts today: [where are they kept now?]

Action:
Build a page where:
1. The staff see their shifts and ask for a day off.
2. The manager approves it from his phone.
3. There is no login for now, just a link.
- Two people who want the same day: [who decides, and how?]

Output:
- Form: [a finished page, or a plan for one first?]""")], ar=[
    ('ابي صفحه للموظفين يشوفون فيها دوامهم و يطلبون اجازه و المدير يوافق من جواله ، بدون تسجيل دخول الحين بس رابط', """الهدف:
الموظف يعرف دوامه بدون ما يسأل أحد.

السياق:
- الموظفين: [كم واحد، وفي كم فرع؟]
- الدوام الحين: [وين مكتوب؟]

المطلوب:
أبي صفحة:
1. الموظفين يشوفون فيها جدولهم ويطلبون إجازة.
2. المدير يوافق من جواله.
3. بدون تسجيل دخول الحين، بس رابط.
- لو اثنين طلبوا نفس اليوم: [مين يقرر؟]

الناتج:
- الشكل: [صفحة جاهزة أو خطة أول؟]""")])
# For a part that came back empty, whichever model answered.
EMPTY = dict(en=('What this is for: [what should be better when it is done?]', 'What you need to know: [how is it now, and who is it for?]', '', 'Form: [a list, a table, a document or a finished file?]'),
             ar=('الغرض: [ما الذي سيتحسن بعد إنجازه؟]', 'ما يجب أن تعرفه: [ما الوضع الآن، ولمن هذا؟]', '', 'الشكل: [قائمة أو جدول أو مستند أو ملف جاهز؟]'))
STILL_OPEN = dict(en='If I left anything in [brackets], ask me about it before you start. Do not assume anything.', ar='إذا تركت شيئًا بين [قوسين]، اسألني عنه قبل أن تبدأ، ولا تفترض شيئًا.')
MARK = '\ue000'                                          # between the parts while they are checked as one text
PART_LINE = re.compile(r'(?mi)^[ \t]*[#*_ \t]*(' + '|'.join(PARTS['en'] + PARTS['ar']) + r')(?:[ \t]+format)?[ \t]*[*_]*[ \t]*(?:[:：][*_]*[ \t]*|$)')
BLANK = re.compile(r'\s*(?:[-*•]|\d+[.)])?\s*(?:([^\[\]\n]{1,80}?)\s*[:：][\s*_]*)?\[([^\[\]\n]*\w{2}[^\[\]\n]*)\][.\s]*')
PASTED = re.compile(r'(?m)^[ \t]*(?:\[\[[\d\s–,-]+\]\][ \t]*)+$')


def only_here(src, said, rest):
    """Words of the writer that would be lost without this sentence."""
    words = lambda s: {w[:5] for w in re.findall(r'\w+', checks.fold(s).lower())} - set('a an the i my me we it its is in on of for to and or be want need new'.split())
    return words(said) & words(src) - words(rest)


class Deep:
    """A reply of "Deeper prompt", taken apart. text: only what the writer said, the parts divided by MARK. blanks: for each part (subject, question)."""
    def __init__(self, src, raw):
        command = re.match(r'/[A-Za-z][\w:-]+', src)
        if command:                                      # it only works at the very start
            raw = re.sub(rf'{re.escape(command[0])}(?![\w:-])[ \t]*', '', raw)
        pasted = ' '.join(m.strip() for m in PASTED.findall(raw))
        found = PART_LINE.split(PASTED.sub('', raw))
        self.titled = len(found) > 1
        lead, own = found[0].strip() if self.titled else '', ['', '', '', '']
        for name, text in zip(found[1::2], found[2::2]):
            i = next(i for p in PARTS.values() for i, n in enumerate(p) if n == name.capitalize())
            own[i] = (own[i] + '\n' + text.strip()).strip()
        if not self.titled:
            own[2] = found[0].strip()
        elif not own[2] and '\n\n' in own[0]:            # it only gave the goal a title
            own[0], own[2] = (x.strip() for x in own[0].split('\n\n', 1))
        self.blanks = [[], [], [], []]
        for i, text in enumerate(own):
            keep = []
            for line in text.split('\n'):
                m = BLANK.fullmatch(line)
                if m and '[' + m[2] + ']' not in src and count(m[1] or '') <= 8:
                    self.blanks[i].append(((m[1] or '').strip(' *_:'), m[2].strip()))
                else:
                    keep.append(line)
            own[i] = '\n'.join(keep).strip()
        self.command = command[0] if command else ''
        self.text = ('\n\n' + MARK + '\n').join([(self.command + '\n' + lead).strip(), *own, pasted])

    def own(self, text=None):
        """What the writer said, by part: what stands before the goal, the four parts, the pasted lines."""
        return [x.strip() for x in (self.text if text is None else text).split(MARK)]

    def plain(self, text=None):
        return '\n\n'.join(x for x in self.own(text) if x)

    def pick(self, good):
        """The blanks that may stay: the first of each part goes before the second, five in all."""
        seen, left = set(), 5
        lists = [[b for b in part if good(b) and not (b in seen or seen.add(b))] for part in self.blanks]
        kept = [[], [], [], []]
        for turn in range(3):
            for i, part in enumerate(lists):
                if turn < len(part) and left:
                    kept[i].append(part[turn]); left -= 1
        self.blanks = kept

    def problems(self, src, text):
        """What is wrong with the form of it."""
        _, *own, _ = self.own(text)
        names = PARTS['ar' if len(re.findall('[ء-ي]', src)) > 0.3 * len(src) else 'en']
        if not self.titled:
            return [] if count(src) < 8 else ['It was not in four parts. Write the titles ' + ', '.join(f'"{n}:"' for n in names) + ', each on a line of its own, and blanks for what is missing']
        wrong = []
        if not own[2]:
            wrong.append(f'"{names[2]}:" does not say what to do')
        if any('[' in x and re.search(r'\[[^\[\]\n]*\w{2}[^\[\]\n]*\]', re.sub(r'\[\[.*?\]\]', '', x)) and '[' not in src for x in own):
            wrong.append('A blank in [brackets] stands on a line of its own, never inside a sentence')
        if not any(self.blanks):
            wrong.append('It had no blanks with a useful question for this request')
        lines = [[s for s in map(stems, re.split(r'\n|(?<=[.!?؟])\s', x)) if len(s) > 3] for x in own]
        if any(len(a & b) >= 0.8 * min(len(a), len(b)) for i in range(4) for j in range(i) for a in lines[i] for b in lines[j]):
            wrong.append('Two parts say the same thing. Say each thing once, in the part where it belongs')
        said = checks.fold(src).lower()
        often = [w for w in re.findall(r"[^\W\d_]{4,}", src) if w.lower() not in COMMON and len(re.findall(re.escape(checks.fold(w).lower()[:5]), said)) == 1
                 and sum(checks.fold(w).lower()[:5] in checks.fold(x).lower() for x in own) > 2]
        if len(set(often)) > 1 or any(re.search('[A-Z]', w) for w in often):      # what it is all about, such as "menu", may come back
            wrong.append('Said in three parts, once is enough: ' + ', '.join(dict.fromkeys(often)))
        return wrong

    def write(self, src, text, arabic):
        """The message as the writer gets it."""
        lead, *own, pasted = self.own(text)
        if not self.titled and count(self.plain(text)) < 12:
            return self.plain(text)
        lang, out = 'ar' if arabic else 'en', [lead]
        for i, most in ((0, 99), (3, 6)):                # a goal that is only the task again, an output such as "The page."
            rest = '\n'.join(own[:i] + own[i + 1:])
            again = i == 3 or any(len(a & stems(own[0])) >= 0.8 * min(len(a), len(stems(own[0]))) for a in map(stems, own[2].split('\n')) if len(a) > 3)
            if again and not self.blanks[i] and 0 < count(own[i]) <= most and not only_here(src, own[i], rest):
                own[i] = ''
        for name, said, blanks, empty in zip(PARTS[lang], own, self.blanks, EMPTY[lang]):
            lines = [f'- {a}: [{b}]' if a else f'- [{b}]' for a, b in blanks] or ([] if said or not empty else ['- ' + empty])
            out.append(f'{name}:\n' + '\n'.join(filter(None, [said, *lines])))
        return '\n\n'.join(filter(None, [*out, STILL_OPEN[lang], pasted]))


# Words any clear request may use; they bring nothing of their own.
PLAIN = set('create build make write plan give find show tell explain check with that this these those from into than then when where which while each does should must need needs want have has been being also following requirements features fields include includes including excluding limit limited maximum minimum request requests entries between because since their they them there through using collects lets allow allows avoiding limiting instead without cannot'.split())


def ideas(src, out, most=6):
    """Words in the message that the writer did not use, when there are so many that they must be ideas of the AI. Its place for those is below."""
    words = lambda s: list(dict.fromkeys(re.findall(r"[a-z]{4,}", s.lower())))
    have, mine = words(src), words(re.sub(r'(?m)^Goal:.*$|^What happens now:', '', out))      # the goal is what the writer implies, in new words
    new = [w for w in mine if w not in have and w not in PLAIN and not any(w[:4] == h[:4] for h in have) and not difflib.get_close_matches(w, have, 1, 0.75)]
    return new if len(new) > most and len(new) > 0.4 * len(mine) else []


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


def problems(src, out, deep=False):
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
        if not rule.search(out) and not (deep and rule is FIRST and re.search(r'(?m)^\s*2[.)]\s', out)):      # numbered steps are an order
            soft.append('It lost ' + what)
    if is_short(src) and TITLE.search(out) and not TITLE.search(src):
        soft.append('It is one short request, so no title lines such as "Goal:". Write plain sentences that say each thing once, in the order it must happen')
    elif GOAL_LINE.match(out) and not GOAL_LINE.match(src) and len(goal_is_new(src, out)[1]) <= 0.25 * len(stems(GOAL_LINE.match(out)[1])):
        soft.append('The goal line and the rest say the same thing twice. The goal is why the writer wants it, in a few words. If the message does not show that, leave the line out')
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
    if re.search(r"\bif\s+(?:(?:it['’]?s|it\s+is)\s+)?possible\b", src, re.I) and not re.search(r'\b(?:possible|possibly|if\s+(?:you|we|i|it)\s+(?:can|could)|ideally|preferably|try|maybe)\b', out, re.I):
        soft.append('It lost "if possible". A wish must not become an order')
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
    other = swapped(src, out) if count(src) < 12 and not deep else []      # a short one keeps its words; a longer one is written again
    if other:
        soft.append('The writer did not use these words, keep theirs: ' + '، '.join(other))
    if '—' in out and '—' not in src:
        soft.append('Use no em dashes')
    return hard, soft
