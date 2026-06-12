# PNC Chatbot

A Slack bot that answers questions about the People & Culture (PnC) handbook using RAG (Retrieval-Augmented Generation). Users DM the bot in Slack and get accurate, context-aware answers grounded in the handbook, with full conversation history per channel.

Built with [Bolt for Python](https://github.com/slackapi/bolt-python), [Google Gemini](https://ai.google.dev/), and Socket Mode.

---

## How it works

1. A handbook document (PDF, Markdown, or plain text) is ingested and split into chunks, which are embedded using `gemini-embedding-001` and saved to `rag/index.json`.
2. When a user DMs the bot, the message is embedded and the top-5 most relevant handbook chunks are retrieved via cosine similarity.
3. Those chunks are passed as context to `gemini-3-flash-preview` along with the conversation history (last 20 turns) and a system prompt that keeps the bot on-topic and Slack-formatted.
4. The bot replies directly in the DM.

---

## Prerequisites

- Python 3.11+
- A Slack app with Socket Mode enabled (see [Setup](#setup))
- A Google AI Studio API key with access to Gemini

---

## Setup

### 1. Create the Slack app

1. Go to [https://api.slack.com/apps/new](https://api.slack.com/apps/new) and choose **From an app manifest**.
2. Select your workspace and paste the contents of [manifest.json](./manifest.json).
3. Click **Create**, then **Install to Workspace**.
4. From **OAuth & Permissions**, copy the **Bot User OAuth Token** → `SLACK_BOT_TOKEN`.
5. From **Basic Information → App-Level Tokens**, create a token with the `connections:write` scope → `SLACK_APP_TOKEN`.

### 2. Configure environment variables

Copy the example file and fill in your values:

```sh
cp .env.example .env
```

```sh
# .env
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
GEMINI_API_KEY=...
```

### 3. Install dependencies

```sh
python3 -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate
pip install -r requirements.txt
```

---

## Ingest the handbook

Before the bot can answer questions, you need to build the RAG index from your handbook file:

```sh
python -m rag.ingest --file path/to/handbook.pdf
```

Supported formats: `.pdf`, `.md`, `.txt`

Options:

| Flag | Default | Description |
|------|---------|-------------|
| `--file` | *(required)* | Path to the handbook document |
| `--output` | `rag/index.json` | Where to save the index |
| `--chunk-size` | `500` | Words per chunk |
| `--overlap` | `50` | Overlap between consecutive chunks |

The index is saved to `rag/index.json`. Re-run this command whenever the handbook is updated.

---

## Running the bot

```sh
python3 app.py
```

The bot connects via Socket Mode — no public URL or ngrok needed. Once running, DM the bot in Slack to start asking questions.

---

## Development

### Linting & formatting

```sh
ruff check        # lint
ruff format       # format
```

### Tests

```sh
pytest .
```

---

## Project structure

```
app.py                      # Entry point — initialises Bolt and registers listeners
manifest.json               # Slack app manifest (scopes, bot name, Socket Mode config)
requirements.txt

listeners/
  messages/
    sample_message.py       # Core message handler — RAG retrieval + Gemini call + reply
  events/
    app_home_opened.py      # App Home tab
  actions/, commands/, shortcuts/, views/   # Stubs for future interactions

rag/
  ingest.py                 # CLI tool to chunk, embed, and index a handbook document
  retriever.py              # Cosine-similarity retriever over the saved index
  index.json                # Generated embedding index (git-ignored)
  sources/                  # Place handbook source files here (git-ignored)
```

---

## Key design decisions

- **Socket Mode** — no need to expose a public endpoint; works behind a firewall.
- **In-memory history** — conversation context is kept per Slack channel (DM) for up to 20 turns. History resets on bot restart.
- **Gemini for both embeddings and generation** — `gemini-embedding-001` for retrieval, `gemini-3-flash-preview` for answers.
- **Honest fallback** — if the index hasn't been built yet, the bot says so rather than hallucinating.
- **DM-only** — the bot only responds in direct messages (`channel_type == "im"`), not in channels or group DMs.

---

## Contributing

1. Fork and create a feature branch.
2. Run `ruff check` and `pytest .` before opening a PR.
3. Keep the RAG index (`rag/index.json`) and any source documents (`rag/sources/`) out of version control — they're already in `.gitignore`.
