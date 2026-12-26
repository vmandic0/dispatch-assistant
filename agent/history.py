"""Eksperiment 1: kako se raniji pozivi alata upisuju u istoriju (promenljiva okruzenja HISTORY_FORMAT).

Podrazumevano (calling_tools) smolagents pise "Calling tools:\n[...]", sto je ujedno i stop sekvenca
(vidi docs/nalaz_prazni_odgovori.md). Sa json se poziv pise kao {"name": ..., "arguments": ...}, u obliku
koji smolagents ume da procita i ako ga model prepise. Menja se samo to; stop sekvence i uputstva ostaju.
"""
import json
import os

from smolagents import ActionStep, ChatMessage, MessageRole, ToolCallingAgent
from smolagents.models import get_tool_call_from_text, parse_json_if_needed

FORMATS = ("calling_tools", "json")
DEFAULT_FORMAT = "calling_tools"


def history_format():
    """Izabrani format; namerno se cita samo iz okruzenja, da .env ne bi neprimetno promenio merenje."""
    value = os.environ.get("HISTORY_FORMAT") or DEFAULT_FORMAT
    if value not in FORMATS:
        raise ValueError(f"nepoznat HISTORY_FORMAT: {value}; dozvoljeni: {', '.join(FORMATS)}")
    return value


def call_as_json(call):
    return json.dumps({"name": call.name, "arguments": parse_json_if_needed(call.arguments)},
                      ensure_ascii=False, default=str)


def _repeats_call(model_output, calls):
    """Da li je tekst modela sam taj poziv alata (procitan iz teksta), pa bi u istoriji stajao dvaput."""
    if len(calls) != 1 or not isinstance(model_output, str):
        return False
    try:
        written = get_tool_call_from_text(model_output, "name", "arguments").function
    except ValueError:
        return False
    return (written.name, written.arguments) == (calls[0].name, parse_json_if_needed(calls[0].arguments))


class JsonHistoryToolCallingAgent(ToolCallingAgent):
    """ToolCallingAgent koji ranije pozive alata prikazuje modelu kao JSON."""

    def write_memory_to_messages(self, summary_mode=False):
        messages = self.memory.system_prompt.to_messages(summary_mode=summary_mode)
        for step in self.memory.steps:
            own = step.to_messages(summary_mode=summary_mode)
            if isinstance(step, ActionStep) and step.tool_calls:
                text = "\n".join(call_as_json(call) for call in step.tool_calls)
                written = ChatMessage(role=MessageRole.TOOL_CALL, content=[{"type": "text", "text": text}])
                own = [written if m.role == MessageRole.TOOL_CALL else m for m in own]
                if _repeats_call(step.model_output, step.tool_calls):
                    own = [m for m in own if m.role != MessageRole.ASSISTANT]
            messages.extend(own)
        return messages
