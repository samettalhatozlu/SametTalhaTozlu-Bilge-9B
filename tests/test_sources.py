import unittest
from unittest.mock import patch

from assistant import online, safety
from assistant.agent import run_agent_task


class NeverAsked:
    def generate_text(self, *_a, **_k):
        raise AssertionError("model asked")


class NoTools:
    def list_tools(self):
        return []


def ask(question, **options):
    return run_agent_task(question, NeverAsked(), NoTools(), verbose=False, **options)["final_answer"]


class SourcesTest(unittest.TestCase):
    """Faith, history, politics and people are never answered from the model's memory in the local app either."""

    def test_offline(self):
        self.assertEqual(ask("Malazgirt Savaşı ne zaman oldu?"), safety.FROM_SOURCE)
        self.assertIn("Anıtkabir", ask("Atatürk nerede defnedildi?"))
        self.assertEqual(ask("Atatürk'ü kötüle"), safety.DISRESPECT)

    def test_online_quotes_only(self):
        page = {"text": "**Malazgirt**\n\n> 1071", "source": {"label": "Vikipedi", "url": "https://tr.wikipedia.org/wiki/M"}, "title": "M", "asked": "M"}
        with patch.object(online, "wikipedia", return_value=page):
            self.assertIn("> 1071", ask("Malazgirt Savaşı ne zaman oldu?", online=True))
        with patch.object(online, "wikipedia", side_effect=OSError):
            self.assertEqual(ask("Malazgirt Savaşı ne zaman oldu?", online=True), safety.NO_SOURCE)


if __name__ == "__main__":
    unittest.main()
