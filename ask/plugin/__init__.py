"""memory-kit-ask: retrieval for a zero-tool "ask memory" Hermes profile.

Before each model call this hook runs ask.py's context_block() for the user's question (wiki / daily notes /
memory full-text, plus funes over past conversations when configured) and returns the passages as turn
context, so a small model with no tools can answer with sources. Short follow-ups are searched together with
the previous question. Any failure returns a note instead of raising.
"""
import importlib.util
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)
ASK = Path(os.environ.get("MEMKIT_ASK_PY",
                          Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / "memory-kit" / "ask.py"))
_mod = None
_mtime = 0.0


def _ask():
    """Load ask.py, reloading it when the file changes so edits apply without a gateway restart."""
    global _mod, _mtime
    mtime = ASK.stat().st_mtime
    if _mod is None or mtime != _mtime:
        spec = importlib.util.spec_from_file_location("memory_kit_ask", ASK)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _mod, _mtime = mod, mtime
    return _mod


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):  # multimodal parts
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return ""


def _pre_llm_call(user_message=None, conversation_history=None, is_first_turn=True, **kwargs):
    question = _text(user_message).strip()
    if not question:
        return None
    if not is_first_turn and len(question) < 20:
        prev = [_text(m.get("content")) for m in (conversation_history or [])
                if isinstance(m, dict) and m.get("role") == "user"]
        prev = [p.strip() for p in prev if p.strip() and p.strip() != question]
        if prev:
            question = prev[-1][-200:] + " " + question
    try:
        return {"context": _ask().context_block(question)}
    except Exception as exc:
        logger.warning("memory-kit-ask: search failed: %s", exc)
        return {"context": "[ask-memory] The search failed this time; no passages are available. Say so plainly."}


def register(ctx):
    ctx.register_hook("pre_llm_call", _pre_llm_call)
