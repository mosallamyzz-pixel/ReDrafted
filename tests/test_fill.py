"""Offline tests of filling the memory from the user's own AI: the prompt, reading the answer, and what is offered.
Run:  python tests/test_fill.py      (no network, your memory is not touched)"""
import os, re, sys, tempfile, unittest
sys.dont_write_bytecode = True
os.environ.setdefault('REWRITE_STATE', tempfile.mkdtemp(prefix='rw-fill-'))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine as e
import fill

TIDY = """```
REDRAFTED MEMORY

## NAMES
- Sara Lindqvist
- ACT = Acme Trading
- Zed Payments

## HOW I WRITE
- Short sentences, the request first
- Never uses exclamation marks

## WHO I WRITE TO
- Managers (Sara, Tom): brief and formal

## LANGUAGES
- الرسائل الرسمية بالعربية الفصحى

## WRITING TO AI
- Projects: Zed, Harbour
END
```"""
WANT = dict(names=['Sara Lindqvist', 'ACT = Acme Trading', 'Zed Payments'], style=['Short sentences, the request first', 'Never uses exclamation marks'],
            people=['Managers (Sara, Tom): brief and formal'], languages=['الرسائل الرسمية بالعربية الفصحى'], prompts=['Projects: Zed, Harbour'])


def notes(**texts):
    return [dict(id=k, title=k, use='all' if k == 'names' else 'style', text=v) for k, v in texts.items()]


def offered(box, *lines, **have):
    return fill.offer({box: list(lines)}, notes(**have))


class ThePrompt(unittest.TestCase):
    def test_it_asks_for_every_box_and_names_nobody(self):
        for _, heading in fill.BOXES: self.assertIn('## ' + heading, fill.ASK)
        self.assertNotIn('mosallamy', fill.ASK.lower())
        self.assertLess(len(fill.ASK), 3000)

    def test_every_box_exists_in_the_memory(self):
        self.assertEqual({b for b, _ in fill.BOXES}, {n['id'] for n in e.BLANK}); self.assertEqual(set(fill.ROOM), {n['id'] for n in e.BLANK})


class ReadingTheAnswer(unittest.TestCase):
    def refused(self, text, says):
        with self.assertRaises(e.Problem) as p: fill.read(text)
        self.assertIn(says, str(p.exception))

    def test_a_tidy_answer(self):
        self.assertEqual(fill.read(TIDY), WANT)

    def test_the_same_answer_copied_in_other_ways(self):
        bare = TIDY.replace('```', '').replace('## ', '').replace('- ', '')
        ways = dict(crlf=TIDY.replace('\n', '\r\n'), dots=TIDY.replace('\n- ', '\n• '), stars=TIDY.replace('\n- ', '\n* '), bare=bare, spaced=bare.replace('\n', '\n\n'), indented=TIDY.replace('\n- ', '\n   - '),
                    bold=re.sub('## (.*)', r'**\1**', TIDY), colons=re.sub('## (.*)', r'\1:', TIDY), numbered=re.sub('## (.*)', r'### 1. \1', TIDY), lower=TIDY.replace('HOW I WRITE', 'How I write'),
                    you=TIDY.replace('HOW I WRITE', 'How you write').replace('WHO I WRITE TO', 'Who you write to').replace('WRITING TO AI', 'When you write to AI'),
                    no_start=TIDY.replace('REDRAFTED MEMORY\n', ''), no_end=TIDY.replace('END\n', ''), nbsp=TIDY.replace('- ', '-\xa0'), bold_lines=re.sub(r'- (.*)', r'- **\1**', TIDY))
        for how, text in ways.items():
            with self.subTest(how): self.assertEqual(fill.read(text), WANT)

    def test_chat_around_it_is_ignored(self):
        for text in ('Sure! Here is what I know about you:\n\n' + TIDY + '\n\nLet me know if you want changes.', 'Of course.\n' + TIDY.replace('END\n', '') + '\nI left out private things.\n- Want more?'):
            self.assertEqual(fill.read(text), WANT)

    def test_names_only(self):
        got = lambda s: fill.read(f'REDRAFTED MEMORY\n## NAMES\n{s}\n## HOW I WRITE\n- Short')['names']
        for line, name in (('- Sara: Finance Manager', ['Sara']), ('- Sara – my manager', ['Sara']), ('- Acme Trading (ACT)', ['Acme Trading = ACT']), ('- Tom Reed (Finance Manager)', ['Tom Reed']),
                           ('- Jean-Luc', ['Jean-Luc']), ('- ACT = Acme Trading (a client)', ['ACT = Acme Trading']), ('Sara, Tom, Zed', ['Sara', 'Tom', 'Zed']), ('- سارة', ['سارة']),
                           # what Claude really wrote
                           ('- نواة (Nawat Works) = my company', ['نواة = Nawat Works']), ('- Laura Bianchi = consultant', ['Laura Bianchi']), ('- AutoCAD, Primavera = tools I use', ['AutoCAD', 'Primavera']),
                           ('- Ingrid = me', ['Ingrid']), ('- FLL = Fjordline: my company', ['FLL = Fjordline']), ('- ReDrafted', []), ('- iPad = tablet', ['iPad']), ('- acme', ['acme']), ('- ACT = Acme Trading, my client', ['ACT = Acme Trading'])):
            with self.subTest(line): self.assertEqual(got(line), name)

    def test_nothing_known_is_not_a_note(self):
        for s in ('None', '- None', '- N/A', '- (none)', '(nothing known)', '- Nothing known', '- Unknown.', '- لا يوجد', '-', "- I don't have any information about this", '- No information'):
            with self.subTest(s): self.assertEqual(fill.read(f'REDRAFTED MEMORY\n## NAMES\n- Sara\n## LANGUAGES\n{s}\nEND')['languages'], [])
        self.assertEqual(fill.read('REDRAFTED MEMORY\n## NAMES\n- Sara\n## HOW I WRITE\n- None of my emails start with "Hope you are well"\nEND')['style'], ['None of my emails start with "Hope you are well"'])

    def test_the_tool_itself_is_not_a_note(self):
        self.assertEqual(fill.read('REDRAFTED MEMORY\n## HOW I WRITE\n- Short\n## WRITING TO AI\n- Uses ReDrafted to rewrite messages\nEND')['prompts'], [])

    def test_wrong_text_says_what_to_do(self):
        self.refused(fill.ASK, 'still the prompt'); self.refused(fill.ASK.replace('\n', '\r\n'), 'still the prompt'); self.refused('  ' + fill.ASK[:900], 'still the prompt')
        for t in ('', None, '   \n'): self.refused(t, 'Nothing is copied')
        for t in ('Hi Tom,\n\nThe names are attached.\n\nRegards', 'https://example.com', '## NAMES', 'Pancakes\n- 2 eggs\n- Milk', 'x' * 300000): self.refused(t, 'not look like the answer')

    def test_an_ai_that_knows_nothing(self):
        self.refused('REDRAFTED MEMORY\n' + '\n'.join('## ' + h for _, h in fill.BOXES) + '\nEND', 'knows nothing')

    def test_the_prompt_quoted_before_the_answer(self):
        """The whole chat was copied, not only the answer."""
        self.assertEqual(fill.read(fill.ASK + '\n\n' + TIDY), WANT)


class WhatIsOffered(unittest.TestCase):
    def test_only_new_lines(self):
        have = 'Sara, ACT = Acme Trading, Harbour.\nSpell them this way.'
        self.assertEqual([x['text'] for x in offered('names', 'sara', 'Acme Trading = ACT', 'Acme Trading', 'Zed', 'zed', 'Harbour = HB', names=have)], ['Zed', 'Harbour = HB'])
        self.assertEqual([x['text'] for x in offered('style', 'short and direct', 'Uses exclamation marks', style='Short and direct. Request first.\nNever uses exclamation marks.')], ['Uses exclamation marks'])

    def test_a_line_that_is_in_another_box_is_still_offered(self):
        self.assertEqual(len(offered('people', 'Short', style='Short')), 1)

    def test_private_lines_have_no_tick(self):
        for t in ('Salary is reviewed in March', 'Wifi password is on the board', 'The rent is SAR 5,000', 'Budget of 40,000 USD', 'Pays $300 a month', 'Reach Tom at tom@example.com', 'Phone +44 20 7946 0958', 'Has a medical condition', 'الراتب ينزل يوم 25', 'His wife is Anna'):
            with self.subTest(t): self.assertTrue(offered('style', t)[0]['why'])

    def test_ordinary_lines_have_one(self):
        for t in ('Contractors: formal, "we"', 'SAR before the amount, with thousands separators', 'Dates as 29 December', 'Season greetings are short', 'Tom and Sara: first names', 'Writes "Kindly" to vendors', 'Uses 3 bullets at most', 'أسلوب رسمي مع المقاولين'):
            with self.subTest(t): self.assertEqual(offered('style', t)[0]['why'], '')

    def test_long_lines_and_full_boxes(self):
        self.assertTrue(offered('style', 'word ' * 50)[0]['why']); self.assertTrue(offered('names', 'A name ' * 12)[0]['why'])
        self.assertTrue(offered('languages', 'Formal in Arabic emails', languages='x' * 395)[0]['why'])
        many = offered('style', *[f'Habit number {i} is quite a specific habit of theirs' for i in range(60)])
        self.assertEqual(len(many), 40); self.assertLessEqual(sum(len(x['text']) + 1 for x in many if not x['why']), fill.ROOM['style'])

    def test_nothing_new(self):
        self.assertEqual(offered('names', 'Sara', names='Sara'), [])


if __name__ == '__main__':
    unittest.main()
