"""Offline tests of the shape of a prompt: a short request is not cut into titled parts, and no part says again what another one says.
Run:  python tests/test_structure.py"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import AI, e, memory
import checks, prompts

# What came back on 30 Dec 2026: "lost its main meaning and structured in a way that doesnt make sense".
SRC = 'before preparing it for GitHub the prompt rewriting still needs work , check it  out fix then push it , and it should fall under version one'
BAD = ('Goal: check, fix, and push the prompt rewriting before preparing it for GitHub, falling under version one.\n\nWhat happens now: the prompt rewriting still needs work before preparing it for GitHub.\n\n'
       'Check it out, fix it, then push it under version one.')
GOOD = "The prompt rewriting still needs work, so don't prepare it for GitHub yet. Check it, fix it, then push it. It should fall under version one."
LONG = ('so the menu screen in the cafe , every time we change a price i have to call the company and wait 2 days , i want to change it myself from the laptop , dont touch the design its fine , and maybe we can add the photos later but not now')


def ask(src, *replies, oid='prompt'):
    w = e.Writer(memory(), AI(*replies)); return w.run(e.BY_ID[oid], src, 'claude.exe'), w


class Short(unittest.TestCase):
    def test_the_titles_go(self):
        self.assertEqual(ask(SRC, BAD)[0], 'The prompt rewriting still needs work before preparing it for GitHub.\n\nCheck it out, fix it, then push it under version one.')

    def test_a_good_one_is_taken_at_once(self):
        out, w = ask(SRC, GOOD); self.assertEqual((out, w.rejected), (GOOD, []))

    def test_a_goal_that_holds_something_of_its_own_is_asked_again(self):
        src = 'the search gives me other names when i type one , mostly in arabic , find out why'
        out, w = ask(src, 'Goal: the search finds the name I type.\n\nFind out why.', 'When I type a name, the search gives me other names, mostly in Arabic. Find out why.')
        self.assertEqual((out, len(w.ai.systems)), ('When I type a name, the search gives me other names, mostly in Arabic. Find out why.', 2)); self.assertIn('no title lines', w.ai.systems[1])

    def test_nothing_is_lost_with_the_goal_line(self):
        """Two recorded replies: without their first line, "they" is nobody and what the form is for is gone."""
        src = 'i need a form for the guests to tell us what they didnt like , short one because they are in a hurry , they scan it from the table , dont ask for there name'
        for out in ("Goal: make a short form for guests to share what they didn't like.\n\nWhat happens now: they are in a hurry, and they scan it from the table.\n\nMake a form for guests to tell us what they didn't like. Don't ask for their name.",
                    "Goal: a short table-scan form where guests tell us what they didn't like, without asking for their name.\n\nBuild the form:\n\n1. Keep it short because guests are in a hurry.\n2. Guests scan it from the table.\n3. Do not ask for their name."):
            self.assertEqual(prompts.untitled(src, out), out); self.assertTrue(any('no title lines' in x for x in prompts.problems(src, out)[1]))

    def test_only_a_goal_is_not_a_message(self):
        self.assertTrue(any('no title lines' in x for x in prompts.problems(SRC, 'Goal: check, fix and push the prompt rewriting before GitHub, under version one.')[1]))

    def test_the_writers_own_goal_stays(self):
        src = 'Goal: a faster page. it takes 15 seconds now , find out why'; self.assertEqual(prompts.untitled(src, 'Goal: a faster page.\n\nIt takes 15 seconds now. Find out why.'), 'Goal: a faster page.\n\nIt takes 15 seconds now. Find out why.')

    def test_arabic(self):
        src = 'قبل ما نطبع المنيو لسه فيه اخطاء ، شيك عليه و صلحها بعدين ارسله'
        self.assertEqual(prompts.untitled(src, 'الهدف: شيك على المنيو وصلح الأخطاء قبل ما نطبع.\n\nالحين: المنيو لسه فيه أخطاء قبل ما نطبع.\n\nشيك عليه وصلحها، بعدين أرسله.'), 'المنيو لسه فيه أخطاء قبل ما نطبع.\n\nشيك عليه وصلحها، بعدين أرسله.')

    def test_the_model_only_sees_the_shape_that_fits(self):
        s = ask(SRC, GOOD)[1].ai.systems[0]; self.assertNotIn('Goal: ...', s); self.assertNotIn('\nGoal:', s); l = prompts.system(False); self.assertIn('Goal: ...', l); self.assertIn('\nGoal:', l)

    def test_deeper_too(self):
        src = 'make me a checklist for closing the shop at night , the staff forget the lights and the back door , keep it one page'
        out = ask(src, 'Goal: a one-page checklist for closing the shop at night.\n\nMake me a one-page checklist for closing the shop at night. The staff forget the lights and the back door.\n@@COVER\n- Who has the keys\n@@ASK\n- Who closes the shop?', oid='deep')[0]
        self.assertTrue(out.startswith('Make me a one-page checklist')); self.assertIn('Who has the keys', out)


    def test_a_clear_short_request_may_stay_as_it_is(self):
        src = 'is it better to have one big file for all the sites or one for each site ? i update them every day and 3 other people read them'
        out = 'Is it better to have one big file for all the sites or one file for each site? I update them every day, and 3 other people read them.'
        self.assertEqual(ask(src, out)[1].rejected, []); src = 'make a plan for moving the office to the new building next month , we are 15 people and we cant stop working more than one day'
        self.assertEqual(ask(src, "Make a plan for moving the office to the new building next month. We are 15 people, and we can't stop working more than one day.")[1].rejected, [])

    def test_but_a_rambling_one_may_not(self):
        src = 'hey so basically the page for the staff is kinda slow when they open it in the morning so like can you look at it and tell me'
        self.assertTrue(ask(src, 'Hey, so basically the page for the staff is kinda slow when they open it in the morning, so like can you look at it and tell me?')[1].rejected)


class Long(unittest.TestCase):
    def test_if_possible_is_no_order(self):
        src = 'change the screens from my office , use what we have if its possible , and tell me the options'
        self.assertTrue(any('if possible' in x for x in prompts.problems(src, 'Change the screens from my office. Use only what we have, and tell me the options.')[1]))
        for ok in ('use what we have if possible', 'if you can, use what we have', 'where possible, use what we have', 'try to use what we have'): self.assertEqual(prompts.problems(src, f'Change the screens from my office, and tell me the options. For this, {ok}.')[1], [])

    def test_a_goal_that_says_the_request_again(self):
        bad = "Goal: change the prices on the cafe menu screen myself from the laptop instead of calling the company and waiting two days.\n\nWhat happens now: every time we change a price, I have to call the company and wait 2 days.\n\nLet me change the prices on the menu screen myself from the laptop. Don't touch the design. Maybe we can add the photos later, but not now."
        good = "Goal: update our menu without depending on anyone.\n\nWhat happens now: every time we change a price on the cafe's menu screen, I have to call the company and wait 2 days.\n\nShow me how I can change the prices myself from the laptop. Don't touch the design, it's fine. Maybe we can add the photos later, but not now."
        self.assertTrue(any('same thing twice' in x for x in prompts.problems(LONG, bad)[1])); self.assertEqual(prompts.problems(LONG, good), ([], []))


class Shown(unittest.TestCase):
    def test_every_example_has_the_shape_that_is_asked_for(self):
        for lang in ('en', 'ar'):
            for src, out in prompts.SHOWN[lang]:
                with self.subTest(out=out): self.assertEqual(prompts.untitled(src, out), out); self.assertEqual(prompts.problems(src, out), ([], [])); self.assertEqual(bool(prompts.TITLE.search(out)), not prompts.is_short(src)); self.assertLessEqual(e.alike(src, out), 0.95 if len(src.split()) > 12 else 1)


if __name__ == '__main__':
    unittest.main()
