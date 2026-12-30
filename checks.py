"""What other words can do to a text without anyone noticing: a "maybe" that is gone, "before Thursday" that became "by Thursday".
Every check here comes from a reply a model really sent. changed(): the meaning is not the same, so the reply is never used. weak(): not what the key is for, worth another try."""
import difflib, re

from translate import DIGITS, fold

# ---------------------------------------------------------------- the meaning

# "I was thinking maybe we can..." is a way to begin, not a doubt.
FILLER = re.compile(r"\b(?:(?:i\s+(?:was|am)|i['’]?m|was|just)\s+thinking\s+(?:that\s+|of\s+)?(?:maybe\s+)?|(?:maybe|i\s+think)\s+(?:we|you|u)\s+(?:can|could|should|need)\b|(?:could|can|would)\s+(?:you|u|we|i)\b)", re.I)
MAYBE = re.compile(r"\b(?:maybe|perhaps|possibly|might|not\s+sure|i\s+think|im\s+thinking|i\s+guess|probably)\b", re.I)
MAYBE_AR = re.compile(r'(?<!\w)و?(?:يمكن|ربما|احتمال|يحتمل|اعتقد|اظن|(?:مو|مب|مش|لست|غير)\s+متاكده?)(?!\w)')
UNSURE = re.compile(r"\b(?:maybe|perhaps|possib\w+|might|may|could|(?:not|n['’]t)\s+(?:\w+\s+)?(?:sure|certain|know)|unsure|uncertain|unclear|think|believe|guess|suspect|assume|probabl\w+|likely|seems?|appears?|or\s+(?:more|longer|later|so)|if\s+(?:you\s+can|possible)|potential\w*|suggest\w*)\b", re.I)
UNSURE_AR = re.compile(r'(?<!\w)[وف]?(?:يمكن|ممكن|ربما|قد|لعل\w*|احتمال|محتمل|يحتمل|اعتقد|نعتقد|اظن|(?:مو|مب|مش|لست|غير)\s+متاكد\w*|او\s+(?:اكثر|اطول)|اذا\s+(?:امكن|تقدر))(?!\w)')
BEFORE = re.compile(r"\bbefor[e]?\s+((?:the\s+|next\s+|this\s+)?(?:\d[\d:.]*|mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?|sun)(?:day)?)", re.I)
DAY_AR = dict(الاحد='sunday', الاثنين='monday', الثلاثاء='tuesday', الاربعاء='wednesday', الخميس='thursday', الجمعه='friday', السبت='saturday')
MONEY = {'$': r'\$|dollar|usd|دولار', '€': r'€|euro|يورو', '£': r'£|pound|gbp|جنيه', 'dollars': r'\$|dollar|usd|دولار', 'euros': r'€|euro|يورو'}
MINE = re.compile(r"\b(?:i|we)\s+(?:will\s+|can\s+|could\s+|must\s+|should\s+|have\s+to\s+|need\s+to\s+|then\s+|also\s+)?([a-z]{4,})", re.I)
NOT_AN_ACT = set('need want think guess will have like know hope mean just also dont cant wont didnt could would should must been were then'.split())


# ---- found on the first day of 2.1
# A short form in small letters is only looked for when it is a known one: "frm" is just a typing mistake.
SHORT = r'pr|po|kpis?|boq|rfq|rfp|nda|sla|vat|cctv|hvac|erp|pos|crm|qr|sku|pdf|grn|loi|mou|sop|mep|(?<!\d )(?<!\d)hr'
NOT_SHORT = set('AM PM OK ASAP FYI BTW TBH IMO LOL PLS PLZ THX SAR SR KSA USA US UK UAE EU I A NOT ALL NO YES ONLY NEVER MUST DO DONT AND OR THE FOR BUT NOW TODAY STOP HELP NEW TO IN ON IS IT BE WE YOU MY ME ANY BOTH URGENT'.split())
ASKED = re.compile(r'\b(?:(?:could|can|would|will)\s+(?:you|u)|please|pls|plz|kindly)\b|(?<!\w)(?:ممكن\s+[تن]\w+|لو\s+سمحت\w*|من\s+فضلك\w*|يا\s?ليت)', re.I)
ASKS_NICELY = re.compile(r'[?؟]|\b(?:could|would|can\s+you|please|kindly|grateful|appreciate)\b|(?<!\w)[وف]?(?:ممكن|لو\s+سمحت\w*|من\s+فضلك\w*|يا\s?ليت|[ان]رجو|رجاء|يرجى|تكرم\w*|تقدر\w*)', re.I)
# "Nora sent it" is about Nora, "Nora please check" speaks to Nora.
ABOUT = (r'(?:is|was|has|had|said|sent|told|gave|came|went|took|got|made|paid|wrote|left|brought|bought|cant|can[\'’]t|did(?!\s+(?:you|u)\b)|will(?!\s+(?:you|u)\b)|(?:can|could|would)(?!\s+(?:you|u)\b)|may|might'
         r'|(?!need\b)\w{2,}ed|(?!thanks|this|yes|as|its)\w{2,}s)\b')
DAY = re.compile(r'\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b', re.I)
NOBODY = set("""so and but ok okay yes no hi hello hey dear also thanks please pls kindly then now today tomorrow tonight yesterday first when how what where who why if maybe once again just basically actually really
    i we you they he she it this that there here anyone someone somebody everybody nobody anybody all guys team everyone both folks sir madam attached below after before until morning well sure sorry which or as""".split())
CALLED = re.compile(r"\s*(?:(?:(?:hi|hello|hey|dear|good\s+(?:morning|afternoon|evening))\s+)([A-Za-z][\w'’-]+)\s*(?:[,\n]|\s(?:could|can|would|will)\s+(?:you|u)\b)|([A-Za-z][\w'’-]+(?:\s+and\s+[A-Za-z][\w'’-]+)?)\s*,?\s+(?:could|can|would|will)\s+(?:you|u)\b)", re.I)


def count(s):
    return len(s.split())


def called(src):
    """The person the text speaks to by name, as the writer typed it, or ''."""
    m = CALLED.match(src)
    name = (m[1] or m[2]) if m else ''
    return '' if set(name.lower().split()) - {'and'} & NOBODY or name.lower().startswith('and ') else name


def short_lost(src, out):
    """A short form that became something else: the PR became the purchase order."""
    big = [] if src.upper() == src else [w for w in re.findall(r'\b[A-Z]{2,5}\b', src) if w not in NOT_SHORT]
    return next((w for w in big + re.findall(rf'\b(?:{SHORT})\b', src, re.I) if not re.search(rf'\b{w}(?:s|\b)', re.sub(r'(?<=[A-Z])\.', '', out), re.I)), '')


def doubt_lost(src, out):
    """The word of doubt the writer used, when nothing of it is left."""
    a, b = FILLER.sub(' ', src), re.sub(r'\b(?:could|may|can|would)\s+(?:(?:you|we|i)\b|\w+\s+please\b)', ' ', out, flags=re.I)
    word = MAYBE.search(a) or MAYBE_AR.search(fold(a))
    return word[0] if word and not UNSURE.search(b) and not UNSURE_AR.search(fold(b)) else ''


def changed(src, out, into=''):
    """What does not mean the same any more, in words the model can act on."""
    why, a, b = [], src.translate(DIGITS), out.translate(DIGITS)
    word = doubt_lost(a, b)
    if word:
        why.append(f'It lost the writer\'s doubt ("{word.strip()}"). It must stay uncertain')
    days = [m[1].lower() for m in BEFORE.finditer(a)] + [en for ar, en in DAY_AR.items() if into == 'en' and re.search(rf'(?<!\w)قبل\s+(?:يوم\s+)?{ar}(?!\w)', fold(a))]
    for d in days:
        day = re.escape(re.sub(r'^(?:the|next|this)\s+', '', d))
        if re.search(rf'\bby\s+(?:the\s+|next\s+|this\s+)?{day}', b, re.I) and not re.search(rf'\bby\s+(?:the\s+|next\s+|this\s+)?{day}', a, re.I):
            why.append(f'"before {d}" is not "by {d}". Keep "before"')
    if re.search(r'\bonly\s+(?:if|when|after)\b', a, re.I) and not into and not re.search(r"\b(?:only|unless|provided|condition\w*|not\s+\w+\s+until|as\s+long\s+as)\b", b, re.I):
        why.append('It lost "only if"')
    for verb in {m[1].lower() for m in MINE.finditer(a)} - NOT_AN_ACT:
        stem = re.escape(verb[:max(4, len(verb) - 2)])
        if not into and re.search(rf'\byou\s+(?:\w+\s+){{0,2}}{stem}', b, re.I) and not re.search(rf'\b(?:you|u)\s+(?:\w+\s+){{0,2}}{stem}', a, re.I) and not re.search(rf"\b(?:i|we)(?:['’]\w+)?\s+(?:\w+\s+){{0,2}}{stem}", b, re.I):
            why.append(f'The writer says "I" about themselves ("I {verb}"). It must not become "you"')
    short = '' if into else short_lost(a, b)
    if short:
        why.append(f'"{short.upper()}" became something else. Keep these letters, you do not know what they stand for')
    for verb in re.findall(r'\bneed(?:s|ed)?\s+(?:(?:it|this|that|them|these)\s+)?to\s+([a-z]{3,})', a, re.I):
        doing = rf"\b(?:i|we)(?:['’](?:m|re)|\s+am|\s+are)\s+{re.escape(verb.lower().rstrip('e'))}\w?ing\b"
        if not into and re.search(doing, b, re.I) and not re.search(doing, a, re.I) and not re.search(r'\b(?:so|need\w*)\b', b, re.I):
            why.append(f'"I need it to {verb}" is not "I am doing it". Keep that it is needed first')
    for sign, same in MONEY.items():
        if re.search(re.escape(sign), b, re.I) and not re.search(same, a, re.I):
            why.append(f'The writer did not name this currency: {sign}')
    return why


# ---------------------------------------------------------------- what the key is for

GULF = re.compile(r'(?<!\w)[وفب]?(?:ا?ب[يغ]ى?|ابغى|تبي|يبي|نبي|تبغى|يبغى|نبغى|يبون|تبون|وش|ايش|ليش|وين|مو|مب|بس|الحين|دحين|كذا|عشان|علشان|زين|اللي|شي|لين|بكره|بيجي\w*|يجي|يمديني|يمدي|مره|خربان\w*|لسه|حق|راح|هالـ?\w+|جيب|مين|بي\w+ون|بي(?:صير|كون|روح)|وحده)(?!\w)')
NOT_GULF = re.compile(r'(?<!\w)(?:[تاينب]?بعت(?:لي|وا)?|ما\s+\w{3,}ش|متنسا\w*)(?!\w)|(?<!\w)[وفب]?(?:ابعت\w*|هيك|هلا?ق|هلا[أا]|شو|كتير|منيح\w*|عنا|بدي|بدك|بدنا|بدو|ليه|ازاي|عايز\w*|عاوز\w*|فين|دلوقتي|كده|احنا|مش|لسا|عم)(?!\w)')
OPENING = re.compile(r"\b(?:(?:just\s+)?(?:wanted|writing|would\s+like)\s+to\s+(?:let|reach|inform|tell|say)|reach(?:ing)?\s+out|please\s+be\s+(?:advised|informed)|in\s+order\s+to)\b|(?<!\w)حبيت\s", re.I)
SLANG = re.compile(r"\b(?:guys|gonna|wanna|gotta|kinda|tho|tbh|mad|asap|u|ur|pls|plz)\b", re.I)
# Mistakes that small models leave standing. Only what is wrong in any sentence.
GRAMMAR = re.compile(r"(?:^|[.;,!?]\s+|\b(?:and|but|so|because)\s+)me\s+and\s+\w+|\b(?:is|are|isn['’]t|aren['’]t)\b(?:\s+(?!that\b|because\b)[\w'’]+){0,3}\s+since\s+(?:\w+day|yesterday|last|january|february|march|april|june|july|august|september|october|november|december|\w+\s+(?:days?|weeks?|months?|years?))\b|\b(?:didn|don|doesn)['’]?t\s+(?:came|went|found|got|saw|did|sent|told|knew|took|gave)\b|(?:^|[.;,]\s+|\b(?:and|but|because|when)\s+)(?:he|she|it)\s+(?:don['’]?t|have|need|want|make|work)\b|\bif\s+(?:he|she|it|they|you|we)\s+(?:don|didn|doesn|haven|hasn)['’]?t\s+\w+\s+(?:\w+\s+)?until\b|\binformations\b", re.I)
# A text that asks for something is only friendlier when it asks nicely.
ASKS = re.compile(r"\b(?:need|send|bring|call|choose|check|tell|give|don['’]?t|must|please|reply|confirm)\b|(?<!\w)[وف]?(?:ارسل\w*|جيب\w*|لا|لازم|ابي|ابغي|نبي|رد|اتصل\w*)(?!\w)", re.I)
WARM = re.compile(r"[?؟]|\b(?:(?:could|can|would|mind|if)\s+you|you['’]?(?:re|\s+are)\s+welcome|you\s+(?:can|could)|let['’]?s|let\s+me|we\s+(?:can|could)|happy|feel\s+free|no\s+(?:worries|rush)|would\s+be\s+(?:great|good|lovely)|when\s+you\s+(?:can|get))\b|(?<!\w)[وف]?(?:ممكن|ياليت|يا\s+ليت|لو|تقدر\w*|تكرم\w*|حياك\w*|خلنا|خلونا|الله\s+يعافي\w*)(?!\w)", re.I)
# Words that nearly always end in ة. A final ه can also mean "him", so only words that are safe.
WRONG = re.compile(r'(?<!\w)(?:ال|وال|بال|لل|و|ب)?(?:العملا|ناقصه|خربانه|جاهزه|موجوده|كبيره|صغيره|جديده|قديمه|سنه|الاولى|الثانيه|الساعه|الفاتوره|الدفعه|الشركه|القهوه|الصفحه|البضاعه|قطعه|الموافقه|موافقه|المدرسه|السياره|صفحه|رساله)(?!\w)|(?<!\w)(?:ان شاءالله|انشاءالله)(?!\w)')


def words(s):
    return re.findall(r'\w+', fold(s))


def dialect_lost(src, out):
    """Gulf Arabic that came back as formal Arabic, or as the Arabic of another country."""
    a, b = fold(src), fold(out)
    foreign = [w for w in dict.fromkeys(m[0] for m in NOT_GULF.finditer(b)) if w not in a]
    if foreign and not NOT_GULF.search(a) and GULF.search(a):
        return 'It is in the dialect of another country (' + '، '.join(foreign[:4]) + '). Keep the dialect of the writer, in their own words'
    had = {m[0] for m in GULF.finditer(a)}
    return 'It lost the dialect and became formal Arabic. Keep the everyday words of the writer: ' + '، '.join(sorted(had)[:6]) if len(had) > 1 and len({m[0] for m in GULF.finditer(b)}) < 0.34 * len(had) else ''


BULLET = re.compile(r'(?m)^\s*(?:[-*•]|\d+[.)])\s+')
DID = re.compile(r"\bI\s+(?:(?:have|already|just)\s+)*(told|asked|said|sent|gave|paid|called|checked|approve|approved|agreed|promised|informed)\b", re.I)
SELF = re.compile(r"\b(?:I|I['’](?:ve|m|ll|d)|me|my|we|our|us)\b", re.I)


STATE = re.compile(r'\b(?:closed|sold out|out of (?:service|stock)|cancell?ed|not available|unavailable|broken|empty|full)\b|(?<!\w)(?:مقفل\w*|مغلق\w*|ملغي\w*|خربان\w*|فاضي\w*)(?!\w)', re.I)


def letters(src, out):
    """A letter that a model typed twice in a word of the writer ("بككرة"): Gemini did it twice in 26 replies."""
    have = {fold(w) for w in re.findall('[ء-ي]+', src)}
    def once(m):
        w = m[0]
        if fold(w) in have: return w
        for i in range(1, len(w)):
            if w[i] == w[i - 1] and fold(short := w[:i] + w[i + 1:]) in have | {re.sub('ه$', 'ة', h) for h in have}: return short
        return w
    return re.sub('[ء-ي]{4,}', once, out)


ARABIC_FOR = dict(sh='ش', kh='خ', th='[ثذ]', gh='غ', dh='[ذضظ]', ch='(?:تش|[شكخ])', ph='ف', b='ب', c='[كسق]', d='[دضذ]', f='ف', g='[جغقك]', h='[هح]?', j='ج', k='[كق]', l='ل', m='م', n='ن', p='ب', q='[قك]', r='ر', s='[سصز]', t='[تطة]', v='ف', w='و?', x='(?:كس|كز|[سز])', y='ي?', z='[زظ]')


def name_lost(src, out):
    """The person who is greeted has another name in the Arabic translation: Huda became هند."""
    m = re.match(r'\s*(?:hi|hello|hey|dear|good \w+)\s+([A-Za-z]{3,})\b(?=\s*(?:,|\s[A-Z][a-z]+\s*,))', src, re.I)
    if not m or m[1].lower() in ('all', 'everyone', 'team', 'guys', 'there', 'both', 'sir', 'madam', 'dear', 'mister', 'abu', 'umm', 'folks'):
        return ''
    name, vowels = re.sub(r'([a-z])\1', r'\1', m[1].lower()), '[اأإآءئؤويىةهع]*'
    like = vowels + ''.join((vowels if x in 'aeiou' else ARABIC_FOR[x] + vowels) for x in re.findall('sh|kh|th|gh|dh|ch|ph|[a-z]', name))
    return '' if any(re.fullmatch(like, w) for w in re.findall('[ء-ي]+', re.sub(r'(.)\1', r'\1', re.sub('[ً-ْـ]', '', out)))) else f'The name {m[1]} became another name. Write it as it sounds'


def no_empty_heading(out):
    """A summary with a heading and nothing under it."""
    out = re.sub(r'(?m)^(\s*[-*]\s+)(?:Nobody|No one):', r'\1Someone:', out)      # who has to do it is not known; nobody has to is something else
    return re.sub(r'\n+[ \t]*\*\*[^*\n]+\*\*:?[ \t]*(?=\s*(?:\n[ \t]*\*\*|$))', '', out.rstrip()).strip()


SMALL = set('about after again also because been before could from have into just like maybe need only please really should some that their them then there they think thinking this today tomorrow very want were what when where which will with would your'.split())


def half_gone(src, out):
    """A short text of which one half left no word behind: "can I buy coffee, I could use a break after that meeting" without the break and the meeting."""
    w, out = re.findall(r"[a-z'’]+", src.lower()), out.lower()
    if not 12 <= len(w) <= 40 or count(out) > 0.7 * len(w):
        return False
    return any(len(part) > 1 and not any(x[:max(4, len(x) - 2)] in out for x in part) for part in ([x for x in h if len(x) > 3 and x not in SMALL] for h in (w[:len(w) // 2], w[len(w) // 2:])))


def weak(option, src, out):
    """Where the reply is not what this key is for."""
    oid, why, a, b = option['id'], [], words(src), words(out)
    if oid not in ('professional', 'translate', 'table') and dialect_lost(src, out):
        why.append(dialect_lost(src, out))
    if oid == 'concise':
        opening = OPENING.search(out)
        if len(a) >= 20 and len(b) > 0.85 * len(a) or len(a) >= 12 and opening:
            why.append('It must be clearly shorter' + (f', without "{opening[0].strip()}"' if opening else '') + '. Keep every fact')
    if oid == 'summary' and len(a) >= 25 and difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() > 0.8:
        why.append('It is a copy of the text. Say in one or two sentences what it comes down to, then only what is needed and what is open')
    if oid == 'friendly' and ASKS.search(fold(src)) and not WARM.search(fold(out)):
        why.append('It is not friendlier than the text. Ask instead of ordering ("Could you...?"), and say it the way a kind colleague would')
    if oid in ('rewrite', 'friendly', 'professional') and ASKED.search(src) and not ASKS_NICELY.search(fold(out)):
        why.append('The writer asks politely ("' + ASKED.search(src)[0] + '"). It must stay a polite request')
    if oid in ('rewrite', 'friendly', 'professional'):
        who = [n for n in re.findall(rf"(?:^|[,.;]\s+|\b(?:and|but|because|that)\s+)([A-Z][a-z'’-]{{2,}})\s+(?={ABOUT})", src) if n.lower() not in NOBODY and not n.lower().startswith(('its', 'it’', "it'")) and n.lower() not in out.lower()]
        if who:
            why.append(f'It lost who did it. Keep the name {who[0]}, who is not the reader')
        if half_gone(src, out):
            why.append('It is much shorter than the text, so it left something out. Say everything the text says, also the reason and the remark at the end')
        early = re.search(r'\b(?:these|those|both)\s+(?:days|dates)\b', out, re.I)
        if early and DAY.search(src) and DAY.search(out) and DAY.search(out).start() > early.start():
            why.append(f'"{early[0]}" comes before the reader knows which days. Name the days there')
    if oid in ('proofread', 'rewrite', 'friendly', 'professional', 'concise') and len(BULLET.findall(out)) > 1 and not BULLET.search(src):
        why.append('It became a list. Write sentences, as the text does')
    lost = [m[0] for m in STATE.finditer(src) if fold(m[0])[:4].lower() not in fold(out).lower()] if oid == 'table' else []
    if lost:
        why.append('It left out that something is ' + ', '.join(lost) + '. Put it in the cell in words')
    did = DID.search(src)
    if did and oid != 'table' and not SELF.search(out):
        why.append(f'"{did[0]}" is something the writer did. Keep that it was the writer')
    if oid == 'proofread' and GRAMMAR.search(out):
        said = GRAMMAR.search(out)[0].strip(' .;,!?'); low = said.lower()
        hint = 'Write "by" and not "until", as in "if they haven\'t called by Friday"' if 'until' in low else 'With "since" it is "has been" or "has not been"' if 'since' in low else 'Write "Sara and I", not "me and Sara"' if re.search(r'\bme and\b', low) else ''
        why.append(f'The grammar of "{said}" is not corrected' + (f'. {hint}' if hint else ''))
    if WRONG.search(out):
        why.append('The spelling is not corrected: ' + '، '.join(dict.fromkeys(m[0] for m in WRONG.finditer(out))))
    if oid == 'professional' and SLANG.search(out):
        why.append(f'"{SLANG.search(out)[0]}" is too casual')
    if oid in ('points', 'table'):
        have = {re.sub(r'\D', '', n) for n in re.findall(r'\d[\d,.:]*', out.translate(DIGITS))}
        gone = [n for n in dict.fromkeys(re.findall(r'\d[\d,.:]*\d|\d', src.translate(DIGITS))) if len(re.sub(r'\D', '', n)) > 1 and re.sub(r'\D', '', n) not in have]
        if gone:
            why.append('It left out ' + ', '.join(gone))
    return why


# ---------------------------------------------------------------- what is around the reply

LEAD = re.compile(r"^\s*(?:(?:sure|certainly|of course|okay|ok)[!,.:]?\s*)?(?:(?:here(?:['’]s|\s+is|\s+are)|below\s+is|this\s+is)\s+(?:the|a|an|your|my)?\s*|(?=(?:rewritten|corrected|revised|improved)\s))[^\n:]{0,40}?\b(?:rewritten|rewrite|corrected|revised|improved|polished|translat\w+|text|message|version|summary|prompt)\b[^\n:]{0,40}:\s*\n+|^\s*(?:إليك|اليك|هذا هو|تفضل)[^\n:]{0,50}:\s*\n+", re.I)


def trim(src, out):
    """The reply without what some models put around it: an introduction, a fence, quotation marks, tags for italics."""
    out = LEAD.sub('', out, count=1).strip()
    for wrap in (r'```(?:markdown|text|md)?[ \t]*\n(.*?)\n```', r'<(i|b|em|p|result|text)>(.*)</\1>', r'["“](.*)["”]'):
        m = re.fullmatch(wrap, out, re.S)
        if m and not re.search('```' if wrap[0] == '`' else r'["“]' if wrap[0] == '[' else '<', src) and not re.search(r'["“”]' if wrap[0] == '[' else r'(?!)', m[m.lastindex]):
            out = m[m.lastindex].strip()
    return out
