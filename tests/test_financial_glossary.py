"""Educational glossary and coach regression coverage."""
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.template import Context, Template
from django.contrib.sessions.backends.db import SessionStore

from guide.glossary import TERMS, find_term
from guide.service import answer_question
from guide.conversation import answer_in_conversation


class GlossaryTests(SimpleTestCase):
    def test_all_terms_have_plain_language_definition_and_example(self):
        self.assertGreaterEqual(len(TERMS), 20)
        for key, item in TERMS.items():
            with self.subTest(key=key):
                self.assertTrue(item.definition)
                self.assertTrue(item.example)
                self.assertTrue(item.category)

    def test_detects_standalone_concept_questions(self):
        self.assertEqual(find_term("What is an ETF?"), "etf")
        self.assertEqual(find_term("Explain compound interest"), "compound interest")
        self.assertEqual(find_term("Define expense ratio"), "expense ratio")
        self.assertEqual(find_term("What are P10/P90 quantiles?"), "p10")

    def test_personal_queries_are_not_replaced_by_dictionary_answer(self):
        self.assertIsNone(find_term("What is my monthly surplus?"))
        self.assertIsNone(find_term("Should I buy SPY?"))
        self.assertIsNone(find_term("Explain my investments"))

    def test_reusable_tag_escapes_label_and_has_focusable_button(self):
        html = Template('{% load glossary_tags %}{% define "etf" "<script>alert(1)</script>" %}').render(Context())
        self.assertIn('class="definition-term"', html)
        self.assertIn('role="tooltip"', html)
        self.assertNotIn("<script>", html)


class CoachEducationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "glossary-learner", password="test-password-abc"
        )

    def test_unauthenticated_glossary_but_protected_coach(self):
        response = self.client.get(reverse("guide:glossary"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Compound interest")
        self.assertContains(response, "Find a financial term")
        self.assertEqual(self.client.get(reverse("guide:home")).status_code, 302)

    def test_educational_concept_needs_no_profile_or_external_llm(self):
        answer = answer_question(self.user, "What is an ETF?")
        self.assertIn("Exchange-traded fund", answer.text)
        self.assertIn("collection", answer.text)
        self.assertFalse(answer.refused)
        self.assertIn("glossary", answer.sources[0].lower())

    def test_personal_finances_remain_grounded_without_guessing(self):
        answer = answer_question(self.user, "What is my surplus?")
        self.assertIn("No money snapshot", answer.title)

    def test_stock_selection_request_still_refused(self):
        answer = answer_question(self.user, "Which ETF should I buy?")
        self.assertTrue(answer.refused)

    def test_coach_glossary_prompt_fills_client_form_without_api_call(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("guide:home") + "?term=etf")
        self.assertContains(response, 'data-prompt="What is ETF?"')
        self.assertContains(response, "Browse financial glossary")

    def test_coach_definitions_and_followup_are_local(self):
        session = SessionStore()
        answer, history = answer_in_conversation(self.user, session, "What is diversification?")
        self.assertIn("Spreading investments", answer.text)
        self.assertEqual(history[-1]["provider_status"], "local")
        second, history = answer_in_conversation(self.user, session, "Explain more")
        self.assertIn("Spreading investments", second.text)
        self.assertEqual(len(history), 2)

    def test_dashboard_has_glossary_term_buttons(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("money:dashboard"))
        self.assertContains(response, "Financial glossary")
