# Kindle Highlights Slack Agent

A Slack bot that organizes Kindle highlights thematically and sends them via email.

## Features

- Parse Kindle highlights from `My Clippings.txt` or exported Amazon notebook HTML
- Organize highlights into themes using TF-IDF clustering
- Access via Slack commands
- Send organized highlights to Gmail

## Quick Start

### 1. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Test CLI

```bash
python -m kindle_highlights_agent.cli --input examples/sample_clippings.txt --clusters 3
```

### 3. Slack Bot Setup

1. Create a Slack app at https://api.slack.com/apps
2. Under "Event Subscriptions", subscribe to `app_mention` events
3. Add "Bot Token Scopes": `app_mentions:read`, `chat:write`, `files:read`
4. Install the app to your workspace
5. Copy the Bot User OAuth Token and App-Level Token

### 4. Gmail Setup

1. Enable Gmail API: https://developers.google.com/gmail/api/quickstart/python
2. Download credentials.json and place in project root
3. Create a `.env` file with your tokens

### 5. Run Slack Bot

```bash
python -m kindle_highlights_agent.slack_bot
```

Then in Slack: `@bot organize /path/to/file 5 recipient@gmail.com`

## Usage

```
organize /path/to/My\ Clippings.txt [num_clusters] recipient@gmail.com
```

This organizes highlights into themes and emails them.

## Files

- `parsers.py` — Parse My Clippings.txt and HTML notebooks
- `organizer.py` — TF-IDF + KMeans clustering
- `gmail_sender.py` — Gmail API integration
- `slack_bot.py` — Slack bot handler
- `cli.py` — CLI interface
