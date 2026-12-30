"""Translation between Arabic and English: which way, what the AI is told, and what must survive on the way."""
import difflib, re

import prompts

DIGITS = {0x660 + d: str(d) for d in range(10)} | {0x66B: '.', 0x66C: ','}
LINKS = r'(?:https?://|www\.)\S+|[\w.+-]+@[\w-]+\.[\w.]+|\b[a-z]:\\\S+'
HURRY = r'as soon as possible|\basap\b|\burgent|\bimmediate|\bpromptly|earliest convenience|(?:اسرع|اقرب) وقت|عاجل|فورا'
FORBIDS = re.compile(r"\b(?:do not|dont|don['’]t|must not|mustn['’]?t|should not|shouldn['’]?t|never|without)\b|(?<!\w)(?:لا|بدون|دون)(?!\w)", re.I)


def arabic_share(s):
    letters = [c for c in s if c.isalpha()]
    return sum('؀' <= c <= 'ۿ' for c in letters) / len(letters) if letters else 0


def fold(s):
    """Lower case, and Arabic without the letters people mix up, so a corrected spelling still counts as the same word."""
    return re.sub('[ً-ْـ]', '', s).translate(str.maketrans('أإآىةؤئ', 'ااايهوي')).lower()


def other(text):
    """The language to translate into. Arabic is full of English names, so a Latin word with a capital says little about the language."""
    text = re.sub(LINKS, ' ', text, flags=re.I)
    arabic, latin = re.findall('[ء-ي]{2,}', text), re.findall(r'\b[A-Za-z]{2,}\b', text)
    said = sum(1 if x.islower() else 0.25 for x in latin)
    if latin and re.match(r'\W*[A-Z][a-z]', text) and len(arabic) < 2:      # "Hi محمد": the first word of a sentence always has a capital
        said += 0.75
    return 'en' if len(arabic) > said else 'ar'


# ---------------------------------------------------------------- what the AI is told

INTO = dict(en='clear, natural English', ar='clear, formal Modern Standard Arabic (الفصحى), with correct hamza and ta marbuta')
ASK = ('Translate it. Keep its tone, and how formal and how urgent it is. Do not improve, shorten or explain it: "before Thursday" does not become "by Thursday", "maybe" stays a doubt, "only" and "don\'t" stay, '
       'and who does what for whom stays as it was.')
CALLED = dict(en='English', ar='Arabic')
TASK = ' Write the result in {into}, not in the language of the text.'
LAST = '\n\nThe result must be in {into}, not in {other}.'
RULE = """- Write the whole result in {into}, whatever the language of the text, the notes or the examples. Translate what is meant, not word by word: dialect and set phrases become what a fluent writer would say.
- A greeting or sign-off that is there becomes the usual one in that language ("السلام عليكم" and "Hello", "تحياتي" and "Kind regards").
- Write every number in the digits 0-9, the way it is in the text: 4,500 stays 4,500, a time stays that time and a date stays that date.
"""
NAMES = dict(en="- Write names in Latin letters. When the notes about the writer have a name, spell it as they do.\n",
             ar="- Write people's names in Arabic letters. Names of companies, brands, products and files that are in Latin letters stay as they are.\n")


def last(into):
    return LAST.format(into=CALLED[into], other=CALLED['ar' if into == 'en' else 'en'])


def rule(into):
    return RULE.format(into=INTO[into]) + NAMES[into]


# ---------------------------------------------------------------- what must survive

DAYS = [('monday', 'الاثنين'), ('tuesday', 'الثلاثاء?'), ('wednesday', 'الاربعاء?'), ('thursday', 'الخميس'), ('friday', 'الجمعه'), ('saturday', 'السبت'), ('sunday', 'الاحد'),
        ('january', 'يناير'), ('february', 'فبراير'), ('march', 'مارس'), ('april', 'ابريل'), ('may', 'مايو'), ('june', 'يونيو'), ('july', 'يوليو'), ('august', 'اغسطس'), ('september', 'سبتمبر'),
        ('october', 'اكتوبر'), ('november', 'نوفمبر'), ('december', 'ديسمبر'), ('tomorrow', 'غدا|بكر[اه]|باكر|باجر'), ('yesterday', 'امس|البارح[اه]?'), ('today', 'اليوم')]
ALSO = dict(monday='both|two|pair', today='day|tonight', yesterday='last night')    # الاثنين is also "the two of them", and اليوم also "the day"
PREFIX = '(?<!\\w)(?:[وفبلك]|لل)?(?:ال)?'
NO = re.compile(r'(?<!\w)[وفب]?(?:لا|الا|ليس\w*|لم|لن|بدون|دون|غير|عدم|بلا|ممنوع|يمنع|يحظر|تجنب\w*|توقف\w*)(?!\w)')
ONLY = re.compile(r'فقط|سوي|حصرا|مجرد|(?<!\w)الا(?!\w)|يقتصر|تقتصر|اقتص')
SOON = r'\b(?:soon|quick\w*|hurry|now|right away|at once|today)\b|سريع|بسرعه|ضروري|مستعجل|الحين|الان|حالا'
PART = {'30': r'نص|نصف|\bhalf\b', '15': r'ربع|\bquarter\b', '45': r'ربع|\bquarter\b'}     # "three and a half" is 3:30
# English words that also stand in names. In a translation they may come from the text: فريق المبيعات is the Sales Team.
ORDINARY = set('''bank branch business center centre city client clients company contract customer customers department design development director engineering events finance food group head
hospital hotel house human international legal mall management manager maintenance market marketing meeting office operations park procurement project projects report resources retail sales
school security service services site store support team technical trading travel university'''.split())


def day(name, into, text):
    en, ar = name
    return re.search(rf'\b(?:{en}|{en[:3]}|{ALSO.get(en, en)})s?\b', text) if into == 'en' else re.search(PREFIX + f"(?:{ar.replace('ال', '', 1) if ar.startswith('ال') else ar})" + r'(?!\w)', text)


def moved(src, out, into):
    """What the translation lost or changed, in words the model can act on."""
    a, b, why = fold(src), fold(out), []
    said = lambda en, ar: re.search(rf'(?<!\w){"(?:و|ل|ب|ف)?"}(?:{ar})(?!\w)', a) if into == 'en' else en not in ('march', 'may') and re.search(rf'\b{en}\b', a)
    gone = [en for en, ar in DAYS if said(en, ar) and not day((en, ar), into, b)]
    if gone:
        why.append('Keep the day or month: ' + ', '.join(gone))
    if FORBIDS.search(a) and not (prompts.NO if into == 'en' else NO).search(b):
        why.append('It lost what must not happen ("' + FORBIDS.search(a)[0] + '")')
    if re.search(r'\bonly\b|فقط', a) and not (prompts.ONLY if into == 'en' else ONLY).search(b):
        why.append('It lost a limit ("only")')
    if re.search(r'\bbefore\b|(?<!\w)(?<!من )قبل(?!\w)', a) and not re.search(r'\b(?:before\w*|prior|ahead|until|first|earlier|ago)\b|قبل|مسبق|اولا|سابق', b):
        why.append('Keep "before"')
    if re.search(HURRY, b) and not re.search(HURRY + '|' + SOON, a):
        why.append('The writer did not say that it is urgent')
    return why


def spoken(out, into):
    """The reply really is in that language. Names and links in the other letters are fine."""
    out = re.sub(LINKS, ' ', out, flags=re.I)
    return other(out) == 'en' and arabic_share(out) > 0.2 if into == 'ar' else arabic_share(out) == 0


def marks(out, into):
    """Question marks and commas of the right language."""
    if into == 'en':
        return out.translate(str.maketrans('؟،؛', '?,;'))
    return re.sub('(?<=[ء-ي])[?,;]', lambda m: dict(zip('?,;', '؟،؛'))[m[0]], out)


LATIN = [('x', 'ks'), ('sh', 'x'), ('ch', 'x'), ('th', 't'), ('kh', 'k'), ('gh', 'k'), ('ph', 'f'), ('ck', 'k'), ('ce', 's'), ('ci', 's'), ('cy', 's')]
SOUNDS = {ord(c): to for to, letters in dict(b='bpبپ', t='tdتطثدضذ', k='kcqgjجغقكخگ', x='xشچ', s='szظزسص', f='fvفڤ', r='rر', l='lل', m='mم', n='nن').items() for c in letters}


def sound(word):
    """The consonants of a name, roughly, so that Kareem and كريم come out the same."""
    word = fold(word)
    for a, b in LATIN:
        word = word.replace(a, b)
    return re.sub('[^btkxsflmnr]', '', re.sub(r'(.)\1+', r'\1', word.translate(SOUNDS)))      # one sound written twice is one, but Layla has two


def heard(name, text):
    """The name, or something that sounds like it, is in the Arabic text."""
    want = sound(name)
    for word in re.findall('[ء-يپچڤگ]+', fold(text)):
        for w in {word, re.sub('^(?:[وفبلك]|لل)?(?:ال)?', '', word), re.sub('^[وفبلك]', '', word)}:
            have = sound(w)
            if want == have or min(len(want), len(have)) > 2 and difflib.SequenceMatcher(None, want, have).ratio() >= 0.75:
                return True
    return False


def taken(new, src, into):
    """Of the names and numbers that are not in the text: those that translating does not explain."""
    return [x for x in new if not (x in PART and re.search(PART[x], src, re.I) if x.isdigit() else into == 'en' and (x.lower() in ORDINARY or heard(x, src)))]
