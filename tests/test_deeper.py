"""Offline tests of "Deeper prompt": AI prompt, plus what the writer did not think of, always apart from what they wrote.
Run:  python tests/test_deeper.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import AI, e, memory
import prompts

SRC = 'i want a page for my bakery , people order cakes for pickup but no online payment , open from 7 to 9'
OWN = "Build a page for my bakery. People order cakes for pickup, but no online payment. It is open from 7 to 9."
MORE = '\n@@COVER\n- What happens when a cake is ordered too late\n- Allergens for each cake\n@@ASK\n- How many days before pickup must a cake be ordered?\n- Which languages should it be in?'
DONE = OWN + '\n\nAlso cover:\n- What happens when a cake is ordered too late\n- Allergens for each cake\n\nBefore you start, ask me:\n- How many days before pickup must a cake be ordered?\n- Which languages should it be in?'


class Deeper(unittest.TestCase):
    def ask(self, src, *replies):
        w = e.Writer(memory(), AI(*replies))
        return w.run(e.BY_ID['deep'], src, 'claude.exe'), w.ai

    def test_the_message_first_and_the_rest_apart(self):
        out, ai = self.ask(SRC, OWN + MORE)
        self.assertEqual((out, len(ai.systems)), (DONE, 1)); self.assertIn('@@COVER', ai.systems[0])

    def test_what_they_wrote_is_checked_as_strictly_as_before(self):
        """A lost limit is not excused by a "no" further down, in a suggestion."""
        bad = OWN.replace(', but no online payment', '') + '\n@@COVER\n- What to do when there is no stock\n@@ASK\n- Which cakes are not for pickup?'
        out, ai = self.ask(SRC, bad, OWN + MORE)
        self.assertEqual((out, len(ai.systems)), (DONE, 2)); self.assertIn('not good enough', ai.systems[1])

    def test_its_own_ideas_do_not_slip_into_the_message(self):
        """What it answered on 29 Dec 2026: the flashcards were its idea, under the writer's name."""
        src = 'make me a plan to learn spanish i have 20 min a day and i always forget the words'
        good = 'Make me a plan to learn Spanish. I have 20 minutes a day, and I always forget the words.\n@@ASK\n- What level are you at now?'
        out, ai = self.ask(src, 'Create a Spanish learning plan:\n1. Study 20 minutes each day.\n2. Use spaced-repetition flashcards to review vocabulary and combat forgetting.\n3. Include short listening or speaking practice each session.\n@@ASK\n- What level are you at now?', good)
        self.assertEqual((out, len(ai.systems)), ('Make me a plan to learn Spanish. I have 20 minutes a day, and I always forget the words.\n\nBefore you start, ask me:\n- What level are you at now?', 2))

    def test_an_honest_rewrite_is_not_taken_for_ideas(self):
        for src, out in (('i want a website for my bakery , people can see the menu and order cakes for pickup but they pay in the shop not online , and i need to change the prices myself from my phone', 'Build a website for my bakery:\n1. People can see the menu and order cakes for pickup, but they pay in the shop, not online.\n2. I need to change the prices myself from my phone.'),
                         ('help me plan 4 days in istanbul in april its me and my wife and a 5 year old , we hate museums and he gets tired fast so not too much walking , budget 150 dollars a day without the hotel', 'Plan a 4-day itinerary in Istanbul for April for me, my wife, and a 5-year-old, avoiding museums and limiting walking. The budget is $150 per day not including the hotel.'),
                         ('i need a sign up form for our football day , name and age and if they have allergies , max 40 kids , dont ask for payment there', 'Create a sign-up form for our football day with these fields: name, age, and allergies. Limit entries to a maximum of 40 kids. Do not include a payment request.'),
                         ('hey so basically the search in the app is not working good , i type the name and it gives me other names , sometimes it gives nothing at all , can you see whats the problem with it ?', "Find out what's wrong with the search in the app. When I type a name, it gives me other names, or sometimes nothing at all.")):
            self.assertEqual(prompts.ideas(src, out), [], out)

    def test_invented_numbers_and_names_are_dropped(self):
        out, _ = self.ask(SRC, OWN + '\n@@COVER\n- Orders close 48 hours before pickup\n- Allergens for each cake\n- A page for Paylane\n@@ASK\n- Is the budget 5000?\n- Which languages should it be in?')
        self.assertEqual(out, OWN + '\n\nAlso cover:\n- Allergens for each cake\n\nBefore you start, ask me:\n- Which languages should it be in?')

    def test_empty_talk_is_dropped(self):
        out, _ = self.ask(SRC, OWN + '\n@@COVER\n- A modern, user-friendly design\n- Allergens for each cake')
        self.assertEqual(out, OWN + '\n\nAlso cover:\n- Allergens for each cake')

    def test_never_a_long_list(self):
        out, _ = self.ask(SRC, OWN + '\n@@COVER\n' + '\n'.join(f'- Point {c}' for c in 'abcdefg') + '\n@@ASK\n' + '\n'.join(f'- Which {c}?' for c in 'abcdefg'))
        self.assertEqual((out.count('- Point'), out.count('- Which')), (4, 3))

    def test_a_long_message_with_nothing_added_is_asked_again(self):
        out, ai = self.ask(SRC, OWN, OWN + MORE); self.assertEqual((out, len(ai.systems)), (DONE, 2))

    def test_a_short_follow_up_stays_short(self):
        out, ai = self.ask('fix the second one too', 'Fix the second one too.'); self.assertEqual((out, len(ai.systems)), ('Fix the second one too.', 1))

    def test_arabic_gets_arabic_headings(self):
        out, _ = self.ask('ابغى صفحة للمخبز و الناس تطلب الكيك بس بدون دفع', 'أبغى صفحة للمخبز، والناس تطلب الكيك، بس بدون دفع.\n@@COVER\n- مسببات الحساسية في كل كيكة\n@@ASK\n- كم يوم قبل الاستلام؟')
        self.assertEqual(out, 'أبغى صفحة للمخبز، والناس تطلب الكيك، بس بدون دفع.\n\nغطِّ أيضًا:\n- مسببات الحساسية في كل كيكة\n\nقبل أن تبدأ، اسألني:\n- كم يوم قبل الاستلام؟')

    def test_pasted_material_stays_word_for_word(self):
        src = 'make a chart from this , only the totals\nBranch\tTotal\nNorth\t215\nSouth\t181\nEast\t217'
        out, _ = self.ask(src, 'Make a chart from this. Only the totals.\n[[2-5]]\n@@ASK\n- Which kind of chart?')
        self.assertEqual(out, 'Make a chart from this. Only the totals.\n\nBranch\tTotal\nNorth\t215\nSouth\t181\nEast\t217\n\nBefore you start, ask me:\n- Which kind of chart?')

    def test_the_marks_never_reach_the_user(self):
        for raw in (OWN + '\n**@@COVER**\n* Allergens\n@@ASK:\n1. Which languages?', OWN + '\n@@ASK\n- Which languages?\n@@COVER\n- Allergens'):
            out, _ = self.ask(SRC, raw); self.assertNotIn('@@', out); self.assertIn('- Allergens', out); self.assertIn('- Which languages?', out)


class Beside(unittest.TestCase):
    def test_ai_prompt_adds_no_points_or_questions(self):
        w = e.Writer(memory(), AI(OWN)); self.assertEqual(w.run(e.BY_ID['prompt'], SRC), OWN); self.assertNotIn('@@COVER', w.ai.systems[0])

    def test_every_number_key_does_what_it_did(self):
        """The rows with a key of their own do not count: 1 to 9 and 0 stay where people know them."""
        self.assertEqual([o['id'] for o in e.OPTIONS if not o.get('key')], ['prompt', 'proofread', 'rewrite', 'friendly', 'professional', 'concise', 'summary', 'points', 'table', 'translate'])
        self.assertEqual([(o['id'], o['key']) for o in e.OPTIONS if o.get('key')], [('deep', 'Shift+1')]); self.assertEqual(e.OPTIONS[1]['id'], 'deep')

    def test_it_is_a_prompt_like_the_other(self):
        """So it is not kept as a recent rewrite, and is never answered in the other language."""
        self.assertTrue(e.BY_ID['deep']['prompt'])


if __name__ == '__main__':
    unittest.main()
