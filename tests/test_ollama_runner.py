from __future__ import annotations

import io
import unittest
from unittest import mock

from assistant import ollama_runner
from assistant.ollama_runner import ModelUnavailable, OllamaModel, Stopped

GOOD = {"response": "Merhaba<|im_end|>", "done_reason": "stop", "eval_count": 3}
EMPTY = {"response": "", "done": False}


class OllamaRunnerTest(unittest.TestCase):
    def run_with(self, replies: list[dict]) -> tuple[str, list[dict]]:
        sent: list[dict] = []
        left = list(replies)

        def post(_self: OllamaModel, body: dict) -> dict:
            sent.append(body)
            return {} if "keep_alive" in body else left.pop(0)

        with mock.patch.object(OllamaModel, "_post", post), mock.patch.object(ollama_runner.time, "sleep"):
            return OllamaModel("assistant-9b").generate_text("x"), sent

    def test_normal_answer(self) -> None:
        text, sent = self.run_with([GOOD])
        self.assertEqual((text, len(sent)), ("Merhaba", 1))

    def test_empty_answer_reloads_only_this_model(self) -> None:
        text, sent = self.run_with([EMPTY, GOOD])
        self.assertEqual(text, "Merhaba")
        self.assertEqual(sent[1], {"model": "assistant-9b", "keep_alive": 0})

    def test_answer_is_joined_from_the_stream_and_can_be_stopped(self) -> None:
        def reply(*_a: object, **_k: object) -> io.BytesIO:
            return io.BytesIO(b'{"response": "Mer"}\n{"response": "haba"}\n{"response": "", "done_reason": "stop", "eval_count": 2}\n')

        with mock.patch.object(ollama_runner.urllib.request, "urlopen", reply):
            model = OllamaModel("assistant-9b")
            self.assertEqual(model.generate_text("x"), "Merhaba")
            asked = iter([False, False, True])
            model.stopped = lambda: next(asked)
            with self.assertRaises(Stopped):
                model.generate_text("x")

    def test_broken_gpu_is_reported(self) -> None:
        with self.assertRaisesRegex(ModelUnavailable, "bellek"):
            self.run_with([EMPTY] * 3)


if __name__ == "__main__":
    unittest.main()
