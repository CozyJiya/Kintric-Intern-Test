"""Unit tests: python -m unittest discover -s tests   (no installs needed)

The model is replaced by FakeProvider, so these test OUR safety checks,
not any model's behaviour (that's what the evaluation is for).
"""

import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assistant.answer import CourseAssistant  # noqa: E402
from assistant.deadline import plan  # noqa: E402
from assistant.guide import load_guide  # noqa: E402
from assistant.retrieval import out_of_scope_topic  # noqa: E402


class FakeProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, 0

    def complete(self, system, question, schema):
        self.calls += 1
        if self.error:
            raise self.error
        return json.dumps(self.reply)


class GuideTests(unittest.TestCase):
    def test_six_sections_in_order(self):
        sections = load_guide()
        self.assertEqual([s.number for s in sections], [1, 2, 3, 4, 5, 6])
        self.assertEqual(sections[4].title, "Access and extensions")

    def test_module_list_kept_together(self):
        modules = load_guide()[1]
        self.assertTrue(any("Module 1:" in s and "Module 6:" in s for s in modules.sentences))


class OutOfScopeTests(unittest.TestCase):
    def test_flags_topics_the_brief_names(self):
        for q in ["How much does it cost?", "Can I get a refund?", "Is this worth university credit?",
                  "What is my mentor's name?", "Is the course free?"]:
            self.assertIsNotNone(out_of_scope_topic(q), q)

    def test_does_not_flag_normal_questions(self):
        for q in ["How long does the course take?", "Who marks the final project?",
                  "How quickly do mentors answer?", "What is the pass mark?"]:
            self.assertIsNone(out_of_scope_topic(q), q)


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.assistant = CourseAssistant()

    def test_answers_with_citation(self):
        result = self.assistant.ask("What is the pass mark for a quiz?")
        self.assertEqual(result.status, "answered")
        self.assertIn("70%", result.text)
        self.assertIn("(§3)", result.text)

    def test_declines_unknown_and_empty(self):
        for q in ["Is there a mobile app?", "   ", "What is the capital of France?"]:
            self.assertTrue(self.assistant.ask(q).declined, q)

    def test_extension_after_access_ended_includes_the_no(self):
        result = self.assistant.ask("My access ended, can I still get an extension?")
        self.assertIn("cannot be granted after access has ended", result.text)


class ModelSafetyTests(unittest.TestCase):
    def ask(self, reply=None, error=None, question="How long is the extension?"):
        provider = FakeProvider(reply, error)
        return CourseAssistant(provider=provider).ask(question), provider

    def test_good_answer_passes_through(self):
        result, _ = self.ask({"status": "answered", "answer": "You can extend once, by 4 weeks (§5).", "sections": [5]})
        self.assertEqual(result.status, "answered")
        self.assertEqual(result.mode, "llm:fake")

    def test_missing_citation_is_added(self):
        result, _ = self.ask({"status": "answered", "answer": "You get one 4-week extension.", "sections": [5]})
        self.assertTrue(result.text.endswith("(§5)"))

    def test_invented_number_falls_back_to_guide_text(self):
        # 12 + 4 = 16 is "helpful" arithmetic the guide never states.
        result, _ = self.ask({"status": "answered", "answer": "You get 16 weeks in total (§5).", "sections": [5]})
        self.assertNotIn("16", result.text)
        self.assertTrue(any("grounding" in n for n in result.notes))

    def test_number_from_uncited_section_is_rejected(self):
        result, _ = self.ask({"status": "answered", "answer": "The pass mark is 70% (§5).", "sections": [5]},
                             question="What is the pass mark?")
        self.assertTrue(any("grounding" in n for n in result.notes))

    def test_model_says_not_covered(self):
        result, _ = self.ask({"status": "not_covered", "answer": "", "sections": []})
        self.assertTrue(result.declined)

    def test_answer_without_valid_section_is_declined(self):
        result, _ = self.ask({"status": "answered", "answer": "Yes (§9).", "sections": [9]})
        self.assertTrue(result.declined)

    def test_model_failure_degrades_to_offline(self):
        result, _ = self.ask(error=TimeoutError("network down"))
        self.assertEqual(result.status, "answered")
        self.assertTrue(any("model call failed" in n for n in result.notes))

    def test_out_of_scope_never_reaches_the_model(self):
        result, provider = self.ask({"status": "answered", "answer": "It costs 5 (§1).", "sections": [1]},
                                    question="How much does the course cost?")
        self.assertTrue(result.declined)
        self.assertEqual(provider.calls, 0)


class DeadlineTests(unittest.TestCase):
    enrolled = date(2026, 10, 1)

    def test_access_is_12_weeks(self):
        p = plan(self.enrolled, today=date(2026, 10, 2))
        self.assertEqual(p.access_end, self.enrolled + timedelta(weeks=12))
        self.assertTrue(p.extension_available)

    def test_extension_adds_4_weeks_and_is_used_up(self):
        p = plan(self.enrolled, today=date(2026, 10, 2), extension_used=True)
        self.assertEqual(p.access_end, self.enrolled + timedelta(weeks=16))
        self.assertFalse(p.extension_available)

    def test_after_access_ended_no_extension(self):
        p = plan(self.enrolled, today=date(2027, 1, 30))
        self.assertEqual(p.status, "ended")
        self.assertFalse(p.extension_available)
        self.assertIn("cannot be granted", p.render())

    def test_behind_schedule_recommends_extension_before_end(self):
        p = plan(self.enrolled, today=date(2026, 12, 17), modules_passed=1)
        self.assertEqual(p.status, "at_risk")
        self.assertIn("BEFORE", p.render())

    def test_on_track_and_done(self):
        self.assertEqual(plan(self.enrolled, today=date(2026, 10, 8), modules_passed=1).status, "on_track")
        done = plan(self.enrolled, today=date(2026, 11, 1), modules_passed=6, project_passed=True)
        self.assertEqual(done.status, "done")

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            plan(self.enrolled, today=date(2026, 9, 1))
        with self.assertRaises(ValueError):
            plan(self.enrolled, today=date(2026, 10, 2), modules_passed=7)


if __name__ == "__main__":
    unittest.main()
