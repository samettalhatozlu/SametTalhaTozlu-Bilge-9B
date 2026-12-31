"""Prompt formatting, tool schema normalization, and tool-call parsing for SametTalhaTozlu-Bilge-9B."""

from __future__ import annotations

import json
import re
from typing import Any

IM_START = "<|im_start|>"
IM_END = "<|im_end|>"
TOOL_CALL_OPEN = "<tool_call>"
TOOL_CALL_CLOSE = "</tool_call>"

DEFAULT_SYSTEM_PROMPT = (
    "Sen Turkce konusan, guvenli ve yardimci bir yapay zeka ajanisin. "
    "Sana verilen araclari yalnizca gercekten gerektiginde ve gerekli tum parametreler "
    "kullanici tarafindan saglandiginda cagir. Parametre degerlerini asla uydurma; "
    "eksik zorunlu bilgi varsa arac cagirmadan kullaniciya sor. "
    "Uygun arac yoksa arac cagirma ve durumu Turkce acikla."
)

TOOL_INSTRUCTION_BLOCK = (
    "\n\n# Araclar (Tools)\n"
    "Bir veya birden fazla arac cagirmak icin her cagriyi ayri bir "
    "<tool_call>...</tool_call> blogu icinde gecerli JSON olarak yaz:\n"
    "<tool_call>\n"
    '{"name": "arac_adi", "arguments": {"parametre": "deger"}}\n'
    "</tool_call>\n"
    "Kullanilabilir arac tanimlari (JSON):\n"
)

_BFCL_TYPE_MAP = {
    "dict": "object",
    "float": "number",
    "tuple": "array",
    "any": "string",
}

_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", flags=re.DOTALL)


def _normalize_schema_node(node: Any) -> Any:
    if isinstance(node, dict):
        out: dict[str, Any] = {}
        for k, v in node.items():
            if k == "type" and isinstance(v, str):
                out[k] = _BFCL_TYPE_MAP.get(v, v)
            else:
                out[k] = _normalize_schema_node(v)
        return out
    if isinstance(node, list):
        return [_normalize_schema_node(x) for x in node]
    return node


def normalize_tools(tools: Any) -> list[dict[str, Any]]:
    """Normalize OpenAI, bilalabic, BFCL, or MCP tool definitions into a canonical list."""
    if tools is None:
        return []
    if isinstance(tools, str):
        tools = tools.strip()
        if not tools:
            return []
        tools = json.loads(tools)
    if not isinstance(tools, list):
        raise ValueError("tools must be a list or JSON list string")

    normalized: list[dict[str, Any]] = []
    for item in tools:
        if not isinstance(item, dict):
            continue
        if "function" in item and isinstance(item["function"], dict):
            fn = item["function"]
        else:
            fn = item

        name = fn.get("name", "")
        if not name:
            continue
        desc = fn.get("description", "") or ""
        params = fn.get("parameters")
        if params is None:
            params = fn.get("inputSchema")
        if params is None:
            params = {"type": "object", "properties": {}}
        if isinstance(params, str):
            params = json.loads(params)
        params = _normalize_schema_node(params)
        if isinstance(params, dict) and "type" not in params:
            params = {"type": "object", **params}

        normalized.append(
            {
                "name": name,
                "description": desc,
                "parameters": params,
            }
        )
    return normalized


def format_tool_calls(calls: list[dict[str, Any]]) -> str:
    """Format one or more tool calls into canonical <tool_call> JSON blocks."""
    blocks: list[str] = []
    for call in calls:
        if "function" in call and isinstance(call["function"], dict):
            fn = call["function"]
            name = fn.get("name", "")
            raw_args = fn.get("arguments", {})
        else:
            name = call.get("name", "")
            raw_args = call.get("arguments", {})

        if isinstance(raw_args, str):
            raw_args = json.loads(raw_args) if raw_args.strip() else {}
        if not isinstance(raw_args, dict):
            raw_args = {}

        payload = json.dumps({"name": name, "arguments": raw_args}, ensure_ascii=False)
        blocks.append(f"{TOOL_CALL_OPEN}\n{payload}\n{TOOL_CALL_CLOSE}")
    return "\n".join(blocks)


def parse_tool_calls(text: str) -> list[dict[str, Any]]:
    """Extract valid {"name", "arguments"} tool calls from model output."""
    calls: list[dict[str, Any]] = []
    for block in _TOOL_CALL_RE.findall(text):
        candidate = block.strip()
        if not candidate:
            continue
        try:
            obj = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        items = obj if isinstance(obj, list) else [obj]
        for item in items:
            if not isinstance(item, dict):
                continue
            if "name" not in item and isinstance(item.get("function"), dict):
                item = item["function"]
            name = item.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            args = item.get("arguments", item.get("parameters", {}))
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            if not isinstance(args, dict):
                args = {}
            calls.append({"name": name.strip(), "arguments": args})
    return calls


def plain_text(content: str, keep_tool_tags: bool = False) -> str:
    """Control tokens inside a message, file or web text would open a new turn; as [im_end] they are only words."""
    content = re.sub(r"<\|([^|<>]{1,60})\|>", r"[\1]", content)
    return content if keep_tool_tags else re.sub(r"<(/?)tool_call>", r"[\1tool_call]", content)


def build_prompt(
    messages: list[dict[str, Any]],
    tools: Any = None,
    add_generation_prompt: bool = True,
) -> str:
    """Render messages and optional tools into Bilge ChatML prompt string."""
    norm_tools = normalize_tools(tools)
    sys_msg: str | None = None
    conv: list[dict[str, Any]] = []

    for msg in messages:
        role = msg.get("role", "user")
        if role == "system" and sys_msg is None:
            sys_msg = (msg.get("content") or "").strip() or DEFAULT_SYSTEM_PROMPT
        else:
            conv.append(msg)

    if sys_msg is None:
        sys_msg = DEFAULT_SYSTEM_PROMPT

    if norm_tools:
        tools_json = json.dumps(norm_tools, ensure_ascii=False)
        sys_content = f"{sys_msg}{TOOL_INSTRUCTION_BLOCK}{tools_json}"
    else:
        sys_content = sys_msg

    parts: list[str] = [f"{IM_START}system\n{sys_content}{IM_END}\n"]

    for msg in conv:
        role = msg.get("role", "user")
        content = plain_text(msg.get("content") or "", keep_tool_tags=role == "assistant")
        if role == "assistant":
            tool_calls = msg.get("tool_calls")
            if tool_calls:
                tc_text = format_tool_calls(tool_calls)
                body = f"{content}\n{tc_text}".strip() if content.strip() else tc_text
            else:
                body = content
            parts.append(f"{IM_START}assistant\n{body}{IM_END}\n")
        elif role == "tool":
            parts.append(f"{IM_START}tool\n{content}{IM_END}\n")
        else:
            parts.append(f"{IM_START}{role}\n{content}{IM_END}\n")

    if add_generation_prompt:
        parts.append(f"{IM_START}assistant\n")

    return "".join(parts)
