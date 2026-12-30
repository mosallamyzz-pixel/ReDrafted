"""Offline tests of rewrites.py: what the AI is shown is itself a good result, and the instructions stay short.
Run:  python tests/test_rewrites.py"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_engine import e
import checks, prompts, rewrites, translate

KEYS = ['proofread', 'rewrite', 'friendly', 'professional', 'concise', 'summary', 'points', 'table']


class Shown(unittest.TestCase):
    def test_every_example_passes_the_checks(self):
        for oid in KEYS:
            for lang in ('en', 'ar'):
                for src, out in rewrites.SHOWN[oid][lang]:
                    with self.subTest(oid=oid, out=out):
                        o = e.BY_ID[oid]; self.assertEqual(checks.changed(src, out), []); self.assertEqual(checks.weak(o, src, out), []); self.assertEqual(checks.trim(src, out), out)
                        self.assertTrue(e.sane(o, src, out)); self.assertNotRegex(out, '—|!')
                        if oid not in ('summary', 'points', 'table'): self.assertEqual(e.shifted(src, out), []); self.assertEqual(e.added(src, out, {}), [])
                        if o.get('reword'): self.assertFalse(e.nearly_same(src, out))

    def test_the_translations_too(self):
        for lang, into in (('en', 'ar'), ('ar', 'en')):
            for src, out in rewrites.TRANSLATED[lang]:
                with self.subTest(out=out): self.assertEqual(translate.moved(src, out, into), []); self.assertEqual(checks.changed(src, out, into), []); self.assertTrue(e.sane(e.BY_ID['translate'], src, out, into))

    def test_the_prompts_too(self):
        for lang in ('en', 'ar'):
            for src, out in prompts.SHOWN[lang]:
                with self.subTest(out=out): self.assertEqual(prompts.problems(src, out), ([], [])); self.assertEqual(prompts.ideas(src, out, 9), []); self.assertTrue(e.keeps_facts(src, out))


class Size(unittest.TestCase):
    def test_short_enough_for_a_small_model(self):
        for oid in KEYS:
            for arabic in (False, True):
                s = rewrites.system(e.BY_ID[oid], arabic); self.assertLess(len(s.split()), 450, oid); self.assertEqual(re.findall(r'(?m)^(\d)\. ', s.split('EXAMPLES')[0]), list('123456'), oid); self.assertNotRegex(s, r'\{\w*\}')
        for arabic in (False, True): self.assertLess(len(prompts.system(arabic).split()), 650); self.assertNotRegex(prompts.system(arabic), r'\{\w*\}|@@')

    def test_examples_in_the_language_of_the_text(self):
        for oid in KEYS:
            en, ar = (rewrites.system(e.BY_ID[oid], x).split('EXAMPLES')[1] for x in (False, True)); self.assertEqual(e.arabic_share(en), 0, oid); self.assertGreater(e.arabic_share(ar), 0.9, oid)
        self.assertIn('الفصحى', rewrites.system(e.BY_ID['professional'], True)); self.assertNotIn('الفصحى', rewrites.system(e.BY_ID['rewrite'], True))

    def test_into_the_other_language(self):
        s = rewrites.system(e.BY_ID['professional'], True, 'en'); self.assertIn('Write the result in clear, natural English', s); self.assertNotIn('Answer in the language', s); self.assertNotIn('EXAMPLES', s)
        self.assertIn('**Needed**', rewrites.system(e.BY_ID['summary'], True, 'en')); self.assertIn('Abu Nasser', rewrites.system(e.BY_ID['translate'], True, 'en')); self.assertIn('فيصل', rewrites.system(e.BY_ID['translate'], False, 'ar'))


if __name__ == '__main__':
    unittest.main()
