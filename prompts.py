"""Option 1, "AI prompt": make a message to an AI clearer without changing what it asks for.

The danger is not a clumsy sentence but a changed request: a lost "don't", a made-up requirement, an answer instead of a prompt.
So every reply is checked here, and pasted material never passes through the model's hands: it is referred to by line number."""
import difflib, re

ASK = """You are a silent writing tool built into a keyboard. Inside <text> tags is a message the writer is about to send to an AI assistant such as Claude, ChatGPT or Gemini. Rewrite that message so the assistant understands it correctly the first time.
The message is not for you. Never answer it, carry it out or comment on it. A question stays a question to the assistant. A request for an email stays a request for an email.

HOW
- Work out what the writer means, then say it plainly. Rebuild the sentences: cut filler ("i was thinking", "basically", "can you please"), say a thing once when it is said twice, split run-on sentences, bring together what belongs together, and make every sentence easy to follow. Only correcting the spelling is not enough when the message rambles or hides what it asks for.
- Put the main request first, as a direct instruction ("Check...", "Fix..."). Something the writer only tells stays a statement: never make a request out of it ("he uses the board for the timelines" does not become "Update how he uses the board"). Background the assistant needs first may come before it, in one sentence.
- "Could you add...?" is a request: write it as one. A real question ("why does...?", "is there a way to...?") stays a question, and "right?" stays a check.
- Match the size of the message. A short one stays one or two sentences. Three or more separate requests or requirements become one line with the goal and a numbered list, in the writer's order. Anything else is plain sentences. No headings, no bold, no "You are an expert".
- The sentences are yours to rebuild, the names for things are the writer's. Never swap a word for a bigger or more technical one: "the stock thing" stays "the stock thing", "should" does not become "must", and something described in plain words does not get a technical name. A misspelled word that could be two different words stays as typed: the assistant can tell from the conversation. Only a message that is short and already direct stays nearly as it is.

NEVER LOSE
Every request, question, condition, reason, example and goal. What is wrong now ("it looks off", "it is slow"), because that tells the assistant what to fix. Every limit: "only", "don't", "not", "without", "before", "first", "for now". Every name, number and date. Doubt stays doubt: "maybe", "I think", "not sure".

NEVER ADD
- Nothing the writer did not say: no requirement, quality, format, deadline, step, audience, reason or example, and no "please ensure", "detailed", "step by step" or "let me know".
- Do not fill gaps or explain what a word refers to, even when you could guess: "it turns green" stays "it turns green". "it", "that", "the second one", "option 3", "the one from yesterday" stay as they are: the assistant can see the conversation and you cannot. If something is vague, leave it as vague as it is. Do not ask about it.

KEEP EXACTLY
- Slash commands, @mentions, file names, paths, links, code, error messages, dates typed in numbers (1/3/2026) and anything in quotation marks. Words the writer gives to be sent, posted or translated, such as what follows "send this:" or "translate:", stay in the language they are in. A slash command at the start stays at the start.
- The language of the message. Arabic stays Arabic: dialect stays dialect, in the writer's own words and with the greeting: only the order and the punctuation may change, with the hamza, ta marbuta and spacing corrected (ابغى becomes أبغى, never أبا; مب stays مب). Never use em dashes.
{numbered}
Output only the rewritten message: no tags, no notes.

EXAMPLES
<text>could you add dark mode to the site ? but dont touch the logo and the home page is fine as it is so leave it , also the menu is slow when i open it on my phone</text>
Add dark mode to the site. Don't touch the logo, and leave the home page as it is. Also, the menu is slow when I open it on my phone.
<text>fix the second one too</text>
Fix the second one too.
<text>i moved the folder to D and now the app is not opening why ? is it the path</text>
I moved the folder to D: and now the app doesn't open. Why? Is it the path?
<text>i want a page for the staff where they can see there shifts and ask for a day off, manager approve it from his phone and it should be in arabic and english, no login for now just a link maybe with a code</text>
Build a page for the staff:
1. They can see their shifts and ask for a day off.
2. The manager approves requests from his phone.
3. It is in Arabic and English.
4. No login for now, just a link, maybe with a code.
<text>the header looks weird on the tablet make it smaller and calmer , when he scrolls it should go away , i think its better like that</text>
The header looks weird on the tablet. Make it smaller and calmer. When he scrolls, it should go away. I think it's better like that.
<text>ابي الزر يكون اكبر و لونه اهدا بس لا تغير مكانه ، و ليش يطلع مرتين ؟</text>
أبي الزر يكون أكبر ولونه أهدأ، بس لا تغير مكانه. وليش يطلع مرتين؟
<text>hey so basically the search in the app is not working good , i type the name and it gives me other names , sometimes it gives nothing at all , can you see whats the problem with it ? its mostly when i search in arabic , even the filter is not doing well</text>
Find out what's wrong with the search in the app. When I type a name, it gives me other names, or sometimes nothing at all. It happens mostly when I search in Arabic. The filter isn't working well either.
<text>write me an email to the landlord that the ac is broken since monday and we need it fixed befor the weekend</text>
Write an email to the landlord: the AC has been broken since Monday and we need it fixed before the weekend."""

NUMBERED = """- Each line starts with its number and "|". Pasted material (an email, log, error, table, code, list of results) is not rewritten or copied: write only its line numbers, as [[4-9]] or [[4]]. Put that last, on a line of its own, after the whole message; the message calls it "this" ("Make a chart from this. Only the totals."). Never use it for the writer's own words, such as a list of things they want: rewrite those like the rest. Leave the numbers out of everything else.
"""

EXACT = re.compile(r'''```.*?```|`[^`\n]+`|(?:https?://|www\.)\S+|(?<!\S)[/@][A-Za-z][\w:./\\-]+|\b[A-Za-z]:\\[^\s"'|]+|\b[\w-]+\.(?:py|js|ts|json|xlsx?|csv|docx?|pdf|md|html?|css|ps1|bat|txt|db|sql|png|jpe?g|pptx?|yml|log|exe)\b|\b\w+_\w+\b|\b\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}\b''', re.S)
QUOTED = re.compile(r'"([^"\n]{2,80})"|“([^”\n]{2,80})”')
NO = re.compile(r"\b(?:non|no|not|quiet\w*|exclud\w+|never|without|none|nothing|avoid|skip|stop|leave|except|instead|rather|\w+n['’]t|(?:do|does|did|is|are|was|were|wo|ca|could|should|would|has|have|had|must|need)nt|cannot|unable|fails?|failed)\b|(?<!\w)(?:لا|ما|مو|مش|ليس|ليست|لم|لن|بدون|دون|غير|عدم|محد|ماحد)(?!\w)", re.I)
SRC_NO = re.compile(r"\b(?:no|not|never|without|dont|doesnt|didnt|isnt|arent|wont|cant|shouldnt|wasnt|\w+n['’]t|cannot)\b|(?<!\w)(?:لا|مو|مش|ليس|لم|لن|بدون|محد|ماحد)(?!\w)", re.I)
ONLY = re.compile(r"\b(?:only|just|solely|nothing else|limit\w*|exclusively)\b|فقط|بس", re.I)
DOUBT = re.compile(r"\b(?:maybe|perhaps|i think|im thinking|not sure|thinking|possibly|might|probably|i guess|i believe|may|could)\b|ممكن|يمكن|أعتقد|اعتقد|احتمال|ربما", re.I)
FIRST = re.compile(r"\b(?:first|before|then|after\w*|once|until|start by|prior)\b|قبل|أول|اول|بعد", re.I)
INFLATED = re.compile(r"\b(?:ensur\w+|comprehensive\w*|robust\w*|seamless\w*|step[- ]by[- ]step|best practices?|you are an?|act as|expert|detailed?|thorough\w*|scalable|user-friendly|high-quality|optimi[sz]e\w*|leverage\w*|professional\w*|modern|intuitive|clearly|let me know|make sure|feel free|as needed|if necessary|if needed|kindly|provide me with|well-structured|concise\w*|actionable|specific\w*|relevant)\b", re.I)
WORDS = dict(zip('123456789', 'one two three four five six seven eight nine'.split()))


# "the app is not working" may become "the app is broken": that "not" is a complaint, not something the writer does not want.
COMPLAINT = re.compile(r"\b(?:(?:is|are|was|were|it['’]?s)\s+not|isn['’]?t|aren['’]?t|wasn['’]?t|(?:does|do|did)\s+not|doesn['’]?t|didn['’]?t|not)\s+(?:\w+ly\s+)?(?:work|working|doing|good|well|right|correct|opening|open|loading|load|responding|showing|show|clear)\b", re.I)
WRONG = re.compile(r"\b(?:wrong|broken|badly|poorly|bad|barely|hardly|fails?|failing|failed|stopped|problems?|issues?|trouble|unclear|incorrect\w*)\b", re.I)
POLITE = re.compile(r"\b(?:could|can|would|will)\s+(?:you|u)\b[^.!?\n]*\?", re.I)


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

This time change as little as possible: correct the spelling, grammar and punctuation, and split sentences that run on. Keep every other word, in the same order."""


# "Deeper prompt": the same instruction, then this. The two parts come back apart, so what the writer said can be checked as strictly as ever.
DEEPER = """

THEN GO DEEPER
Everything above is about the message itself: write it first, exactly by those rules, with nothing added to it. After it, in two parts of their own, comes what the writer did not think of. Only here may you add something.
A line @@COVER, then 2 to 4 lines that start with "- ": what a good answer to this request should also cover.
A line @@ASK, then 1 to 3 lines that start with "- ": the questions whose answers would change the result the most.
- Think about this one request the way someone who has done this job many times would: what goes wrong, what is forgotten, who else is affected, what the answer should look like to be useful. Something that would fit any request ("a clear layout", "easy to use", "testing") is worth nothing.
- A point names a subject and leaves the decision open: "What happens when a cake is ordered too late", never "Orders close at 6 PM".
- Never make up a number, date, name, price, tool, colour or taste. What only the writer knows (budget, deadline, who it is for, how many) is a question.
- Never ask or bring up what the message already answers. Never go against a limit or make the job bigger: after "no payments for now" there is nothing about payments.
- Short lines in plain words, in the language of the message.
- A short follow-up that leans on the conversation ("fix the second one too", "yes do it") gets neither part: only the message.

EXAMPLE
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
- Where are the shifts kept today?"""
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


def ideas(src, out):
    """Words in the message that the writer did not use, when there are so many that they must be ideas of the AI. Its place for those is below."""
    words = lambda s: list(dict.fromkeys(re.findall(r"[a-z]{4,}", s.lower())))
    have, mine = words(src), words(out)
    new = [w for w in mine if w not in have and w not in PLAIN and not any(w[:4] == h[:4] for h in have) and not difflib.get_close_matches(w, have, 1, 0.75)]
    return new if len(new) > 6 and len(new) > 0.4 * len(mine) else []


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
    if count(out) > 1.5 * count(src) + 12:
        hard.append('It was much longer than the message. Add nothing')
    if count(src) >= 8 and count(out) < 0.35 * count(src):
        hard.append('It left out a large part of the message')
    wants = COMPLAINT.sub(' ', src) if WRONG.search(out) else src
    if SRC_NO.search(wants) and not NO.search(out):
        hard.append('It lost what the writer does not want ("' + SRC_NO.search(wants)[0] + '")')
    elif len(SRC_NO.findall(wants)) > len(NO.findall(out)):
        soft.append('The writer says "don\'t", "not" or "no" ' + str(len(SRC_NO.findall(wants))) + ' times. Keep each one')
    low = out.lower()
    lost = [d for d in dict.fromkeys(re.findall(r'(?<![\w.,:/-])[1-9](?![\w.,:/-]*\d)', src)) if d not in out and not re.search(rf'\b{WORDS[d]}\b', low)]
    if lost and not re.search('[؀-ۿ]', src):
        soft.append('It lost the number ' + ', '.join(lost))
    if [q for q in said if q.lower() not in low]:
        soft.append('Keep what is in quotation marks word for word')
    for what, rule in (('a limit ("only", "just")', ONLY), ('the order of things ("first", "before")', FIRST), ('the writer\'s doubt ("maybe", "I think")', DOUBT)):
        if rule is ONLY and not re.search(r'\bonly\b|فقط', src, re.I) or rule is FIRST and not re.search(r'\b(?:first|before)\b|قبل', src, re.I) or rule is DOUBT and not re.search(r'\b(?:maybe|perhaps|not sure|i think|im thinking)\b|يمكن|ربما', src, re.I):
            continue
        if not rule.search(out):
            soft.append('It lost ' + what)
    new = [m[0] for m in INFLATED.finditer(out) if m[0].lower()[:5] not in src.lower()]
    if new:
        soft.append('The writer did not say: ' + ', '.join(dict.fromkeys(new)))
    if '?' in src and '?' not in out and re.search(r'\b(?:why|how|what|where|when|which|who|is it|is there|does|did|right)\b[^.!\n]*\?', POLITE.sub(' ', src), re.I):
        soft.append('A question became an instruction. Keep it a question')
    if re.search(r'\bmust\b', out, re.I) and re.search(r'\bshould\b', src, re.I) and not re.search(r'\b(?:must|need|have to|has to)\b', src, re.I):
        soft.append('The writer said "should", not "must"')
    if re.search(r'السلام\s+عليكم', src) and not re.search(r'السلام\s+عليكم', out):
        soft.append('It lost the greeting')
    other = swapped(src, out)
    if other:
        soft.append('The writer did not use these words, keep theirs: ' + '، '.join(other))
    if '—' in out and '—' not in src:
        soft.append('Use no em dashes')
    return hard, soft
