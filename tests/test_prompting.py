"""Unit tests for prompt formatting, tool normalization, and Bilge tokenization."""

from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from assistant.prompting import (
    build_prompt,
    format_tool_calls,
    normalize_tools,
    parse_tool_calls,
)

BILGE_MODEL_PATH = Path(os.environ.get("ASSISTANT_MODEL", str(Path.home() / "models" / "bilge-9b-mlx-4bit")))


class TestPrompting(unittest.TestCase):
    def test_normalize_tools_variants(self) -> None:
        bfcl_tools = [
            {
                "name": "ornek.hesapla",
                "description": "Test",
                "parameters": {
                    "type": "dict",
                    "properties": {
                        "oran": {"type": "float"},
                        "ogeler": {"type": "tuple"},
                    },
                },
            }
        ]
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": "list_files",
                    "description": "Dosya listele",
                    "parameters": {"type": "object", "properties": {}},
                },
            }
        ]
        mcp_tools = [
            {
                "name": "read_text_file",
                "description": "Oku",
                "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}},
            }
        ]
        n1 = normalize_tools(bfcl_tools)
        self.assertEqual(n1[0]["parameters"]["type"], "object")
        self.assertEqual(n1[0]["parameters"]["properties"]["oran"]["type"], "number")
        self.assertEqual(n1[0]["parameters"]["properties"]["ogeler"]["type"], "array")

        n2 = normalize_tools(openai_tools)
        self.assertEqual(n2[0]["name"], "list_files")

        n3 = normalize_tools(mcp_tools)
        self.assertEqual(n3[0]["parameters"]["properties"]["path"]["type"], "string")

    def test_roundtrip_tool_calls(self) -> None:
        calls = [
            {"name": "list_files", "arguments": {"path": ".", "recursive": True}},
            {"name": "calculate", "arguments": {"expression": "10 + 5"}},
        ]
        formatted = format_tool_calls(calls)
        parsed = parse_tool_calls(formatted)
        self.assertEqual(parsed, calls)

    def test_malformed_tool_call_ignored_gracefully(self) -> None:
        bad = "<tool_call>{bozuk json</tool_call>\n<tool_call>{\"name\": \"ok\", \"arguments\": {\"a\": 1}}</tool_call>"
        self.assertEqual(parse_tool_calls(bad), [{"name": "ok", "arguments": {"a": 1}}])

    def test_bilge_tokenization_and_completions_dataset(self) -> None:
        if not BILGE_MODEL_PATH.exists() or importlib.util.find_spec("mlx_lm") is None:
            self.skipTest("needs mlx-lm (Apple Silicon only) and the Bilge MLX base model")
        from mlx_lm.tokenizer_utils import load as load_tokenizer
        from mlx_lm.tuner.datasets import CompletionsDataset

        tok = load_tokenizer(BILGE_MODEL_PATH)
        prompt = build_prompt(
            [{"role": "user", "content": "Dosyalari listele"}],
            tools=[{"name": "list_files", "description": "Listele", "parameters": {"type": "object", "properties": {}}}],
        )
        completion = format_tool_calls([{"name": "list_files", "arguments": {}}]) + "<|im_end|>"
        ds = CompletionsDataset(
            [{"prompt": prompt, "completion": completion}],
            tok,
            "prompt",
            "completion",
            True,
        )
        tokens, offset = ds.process(ds[0])
        self.assertGreater(offset, 10)
        self.assertEqual(tokens[-1], 1)  # <|im_end|>
        self.assertEqual(tok.decode(tokens[:offset]), prompt)
        self.assertEqual(tok.decode(tokens[offset:]), completion)
        self.assertEqual(tok.encode("<tool_call>", add_special_tokens=False), [6])
        self.assertEqual(tok.encode("</tool_call>", add_special_tokens=False), [7])


if __name__ == "__main__":
    unittest.main()
