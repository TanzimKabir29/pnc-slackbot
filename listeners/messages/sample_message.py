import os
from collections import defaultdict
from logging import Logger, info

from slack_bolt import BoltContext, Say
from google import genai
from google.genai import types

from rag.retriever import Retriever

_retriever = Retriever()

_GEN_MODEL = "gemini-3-flash-preview"

_SYSTEM_PROMPT = """You are a helpful assistant that answers questions about the PnC (People and Culture) handbook.
Use the provided handbook excerpts to answer questions accurately and concisely.
If the answer is not in the provided context, say so honestly rather than guessing.
Be friendly and professional.
Always mention the source of your information to as much detail as possible (e.g. "Page 52", "Section 1.a.5 on page 2", etc.).
If the question is unrelated to the handbook, deflect politely and suggest asking a relevant question.

You are responding inside Slack.

Formatting rules:
- Use *bold* instead of **bold**
- Use bullet lists with •
- Keep answers concise
- Avoid Markdown tables
- Do not use HTML"""

_MAX_HISTORY = 20

# In-memory conversation history keyed by Slack channel ID (each DM is its own channel)
_histories: dict[str, list[types.Content]] = defaultdict(list)


def _build_context(chunks: list[str]) -> str:
    return "\n\n---\n\n".join(chunks)


def _llm_call(channel_id: str, user_message: str) -> str:
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    try:
        relevant_chunks = _retriever.query(user_message)
        handbook_context = _build_context(relevant_chunks)
        augmented_message = f"Handbook excerpts:\n{handbook_context}\n\nQuestion: {user_message}"
    except FileNotFoundError:
        augmented_message = (
            f"(Note: The handbook index has not been built yet. "
            f"Answer based on general knowledge if possible.)\n\nQuestion: {user_message}"
        )

    history = _histories[channel_id]
    history.append(types.Content(role="user", parts=[types.Part.from_text(text=augmented_message)]))

    info(f"CUSTOOK: Calling LLM with augmented message for channel {channel_id}:\n{augmented_message}")

    response = client.models.generate_content(
        model=_GEN_MODEL,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=_SYSTEM_PROMPT,
        ),
    )

    info(f"CUSTOOK: LLM response for channel {channel_id}:\n{response.text}")

    reply = response.text or "Sorry, I couldn't generate a response."
    history.append(types.Content(role="model", parts=[types.Part.from_text(text=reply)]))
    _histories[channel_id] = history[-_MAX_HISTORY:]

    info(f"Updated conversation history for channel {channel_id}")

    return reply


def pnc_response(event: dict, context: BoltContext, say: Say, logger: Logger):
    if event.get("channel_type") != "im":
        return

    user_message = event.get("text", "").strip()
    if not user_message:
        return

    channel_id = event.get("channel", "")

    info(f"Received VALID message in channel {channel_id}: {user_message}")

    try:
        reply = _llm_call(channel_id, user_message)
        say(reply)
    except Exception as e:
        logger.error(e)
        say("Sorry, something went wrong. Please try again.")
