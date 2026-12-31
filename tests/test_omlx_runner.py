from __future__ import annotations

import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from assistant import omlx_runner
from assistant.ollama_runner import ModelUnavailable, Stopped
from assistant.omlx_runner import MODEL_NAME, OmlxModel, plain_tokenizer, prepare_home


def stream(*texts: str, finish: str | None = "stop") -> bytes:
    events = [{"choices": [{"text": t, "finish_reason": None}]} for t in texts]
    if finish:
        events.append({"choices": [{"text": "", "finish_reason": finish}]})
    return b": keep-alive\n\n" + "".join(f"data: {json.dumps(e)}\n\n" for e in events).encode() + b"data: [DONE]\n\n"


class OmlxModelTest(unittest.TestCase):
    def setUp(self) -> None:
        self.model = OmlxModel("http://127.0.0.1:1", "anahtar")

    def answer(self, *replies: bytes | Exception) -> str:
        left = list(replies)
        self.sent: list = []

        def reply(request: object, **_k: object) -> io.BytesIO:
            self.sent.append(request)
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(answer)

        with mock.patch.object(omlx_runner.urllib.request, "urlopen", reply), mock.patch.object(omlx_runner.time, "sleep"):
            return self.model.generate_text("istem")

    def test_stream_is_joined_and_prompt_is_sent_unchanged(self) -> None:
        self.assertEqual(self.answer(stream("Mer", "haba")), "Merhaba")
        body = json.loads(self.sent[0].data)
        self.assertEqual((body["prompt"], body["temperature"], body["repetition_penalty"]), ("istem", 0.0, 1.0))
        self.assertEqual(self.sent[0].get_header("Authorization"), "Bearer anahtar")

    def test_error_event_and_cut_stream_are_tried_again(self) -> None:
        self.assertEqual(self.answer(b'data: {"error": {"message": "x"}}\n\n', stream("yarim", finish=None), stream("Tamam")), "Tamam")

    def test_failure_is_reported(self) -> None:
        with self.assertRaisesRegex(ModelUnavailable, "bellek"):
            self.answer(*[stream(finish=None)] * 3)

    def test_memory_refusal_is_tried_again_and_other_bad_requests_are_not(self) -> None:
        def refusal(text: bytes) -> urllib.error.HTTPError:
            return urllib.error.HTTPError("http://x", 400, "Bad Request", None, io.BytesIO(text))  # type: ignore[arg-type]

        full = b'{"error": {"message": "Prefill would require ~6.55 GB peak but the prefill limit is 6.40 GB. Close other apps to free RAM"}}'
        self.assertEqual(self.answer(refusal(full), stream("Tamam")), "Tamam")
        with self.assertRaisesRegex(ModelUnavailable, "bellek"):
            self.answer(*[refusal(full) for _ in range(3)])
        with self.assertRaises(urllib.error.HTTPError):
            self.answer(refusal(b'{"error": {"message": "bad stop"}}'))

    def test_stop(self) -> None:
        asked = iter([False, False, True])
        self.model.stopped = lambda: next(asked)
        with self.assertRaises(Stopped):
            self.answer(stream("a", "b", "c"))


class PrepareHomeTest(unittest.TestCase):
    def test_private_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base, adapter, home = Path(tmp, "base"), Path(tmp, "ek"), Path(tmp, "ev")
            base.mkdir(), adapter.mkdir()
            (base / "config.json").write_text("{}")
            (base / "model.safetensors").write_text("agirlik")
            (base / "tokenizer.json").write_text(json.dumps({"post_processor": {"type": "x"}, "added_tokens": []}))
            with self.assertRaises(FileNotFoundError):
                prepare_home(home, base, adapter)
            (adapter / "adapters.safetensors").write_text("ek")
            for _ in range(2):  # a second start rebuilds the folder
                prepare_home(home, base, adapter)
            folder = home / "models" / MODEL_NAME
            self.assertTrue((folder / "model.safetensors").is_symlink())
            self.assertIsNone(json.loads((folder / "tokenizer.json").read_text())["post_processor"])
            self.assertIsNotNone(json.loads((base / "tokenizer.json").read_text())["post_processor"])
            settings = json.loads((home / "model_settings.json").read_text())["models"][MODEL_NAME]
            self.assertEqual(settings["lora_adapter"], str(adapter.resolve()))
            self.assertTrue(json.loads((home / "settings.json").read_text())["cache"]["hot_cache_only"])

    def test_tool_markers_stay_visible(self) -> None:
        tokens = [{"content": "<tool_call>", "special": True}, {"content": "<|im_end|>", "special": True}]
        changed = plain_tokenizer({"added_tokens": tokens})["added_tokens"]
        self.assertEqual([t["special"] for t in changed], [False, True])


if __name__ == "__main__":
    unittest.main()
