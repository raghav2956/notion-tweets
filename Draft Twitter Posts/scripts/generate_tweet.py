#!/usr/bin/env python3
import os
import re
import sys
import json
import random
import requests
from pathlib import Path
from dotenv import load_dotenv
import openai
from notion_client import Client

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = Path(os.getenv("SENT_POSTS_FILE", PROJECT_ROOT / ".sent_posts.json"))

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_PAGE_ID = os.getenv("NOTION_PAGE_ID")
SLACK_WEBHOOK = os.getenv("SLACK_WEBHOOK")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MAX_DRAFTS = 1

HYPE_WORDS = [
    "amazing",
    "awesome",
    "epic",
    "excited",
    "game-changing",
    "incredible",
    "insane",
    "mind-blowing",
    "revolutionary",
    "thrilled",
    "unbelievable",
]

if not NOTION_TOKEN or not NOTION_PAGE_ID or not SLACK_WEBHOOK or not OPENAI_API_KEY:
    print("Missing required environment variables.")
    print("Set: NOTION_TOKEN, NOTION_PAGE_ID, SLACK_WEBHOOK, OPENAI_API_KEY")
    sys.exit(1)


def get_notion_client():
    """Create and return a Notion client."""
    return Client(auth=NOTION_TOKEN)


def fetch_child_pages(client, parent_page_id: str):
    """Fetch all child pages from a parent Notion page."""
    try:
        response = client.blocks.children.list(parent_page_id)
        child_pages = []
        
        for block in response.get('results', []):
            if block['type'] == 'child_page':
                child_pages.append({
                    'id': block['id'],
                    'title': block['child_page'].get('title', 'Untitled')
                })
        
        return child_pages
    except Exception as e:
        print(f"Error fetching child pages: {e}")
        return []


def extract_page_content(client, page_id: str) -> str:
    """Extract text content from a Notion page."""
    try:
        blocks = client.blocks.children.list(page_id)
        content = []
        
        for block in blocks.get('results', []):
            text = extract_text_from_block(block)
            if text:
                content.append(text)
        
        combined = ' '.join(content)
        if len(combined) <= 500:
            return combined
        start = random.randint(0, len(combined) - 500)
        return combined[start:start + 500]
    except Exception as e:
        print(f"Error extracting content from page: {e}")
        return ''


def extract_text_from_block(block):
    """Extract text from a Notion block."""
    block_type = block.get('type')
    
    if block_type == 'paragraph':
        text_parts = []
        for rich_text in block['paragraph'].get('rich_text', []):
            text_parts.append(rich_text.get('plain_text', ''))
        return ''.join(text_parts)
    
    elif block_type == 'heading_1':
        text_parts = []
        for rich_text in block['heading_1'].get('rich_text', []):
            text_parts.append(rich_text.get('plain_text', ''))
        return ''.join(text_parts)
    
    elif block_type == 'heading_2':
        text_parts = []
        for rich_text in block['heading_2'].get('rich_text', []):
            text_parts.append(rich_text.get('plain_text', ''))
        return ''.join(text_parts)
    
    elif block_type == 'heading_3':
        text_parts = []
        for rich_text in block['heading_3'].get('rich_text', []):
            text_parts.append(rich_text.get('plain_text', ''))
        return ''.join(text_parts)
    
    elif block_type == 'bulleted_list_item':
        text_parts = []
        for rich_text in block['bulleted_list_item'].get('rich_text', []):
            text_parts.append(rich_text.get('plain_text', ''))
        return ''.join(text_parts)
    
    elif block_type == 'numbered_list_item':
        text_parts = []
        for rich_text in block['numbered_list_item'].get('rich_text', []):
            text_parts.append(rich_text.get('plain_text', ''))
        return ''.join(text_parts)
    
    return ''


def load_sent_ids():
    """Load set of already-sent page IDs from file."""
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text())
            sent_ids = data.get('sent_ids', [])
            if not isinstance(sent_ids, list):
                return set()
            # Keep only valid-looking Notion IDs and drop malformed historical entries.
            cleaned = set()
            for sent_id in sent_ids:
                if isinstance(sent_id, str) and re.fullmatch(r"[a-fA-F0-9-]{32,36}", sent_id):
                    cleaned.add(sent_id.replace("-", ""))
            return cleaned
        except Exception:
            return set()
    return set()


def save_sent_ids(sent_ids):
    """Save set of sent page IDs to file."""
    STATE_FILE.write_text(json.dumps({'sent_ids': sorted(sent_ids)}, indent=2))


def normalize_notion_id(value: str) -> str:
    """Return a normalized 32-char Notion ID for consistent dedupe checks."""
    return value.replace("-", "")


def strip_tags(text: str) -> str:
    return re.sub(r'<[^>]+>', '', text or '')


def remove_emojis(text: str) -> str:
    emoji_pattern = re.compile(
        "["
        "\U0001F300-\U0001F5FF"
        "\U0001F600-\U0001F64F"
        "\U0001F680-\U0001F6FF"
        "\U0001F700-\U0001F77F"
        "\U0001F780-\U0001F7FF"
        "\U0001F800-\U0001F8FF"
        "\U0001F900-\U0001F9FF"
        "\U0001FA00-\U0001FAFF"
        "\U00002700-\U000027BF"
        "\U00002600-\U000026FF"
        "]",
        flags=re.UNICODE,
    )
    return emoji_pattern.sub("", text)


def sanitize_tweet(text: str) -> str:
    cleaned = remove_emojis(text).replace("!", "")
    for word in HYPE_WORDS:
        cleaned = re.sub(rf"\b{re.escape(word)}\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -,:;")
    return trim_to_limit(cleaned, 280)


def trim_to_limit(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text

    clipped = text[: limit + 1]
    sentence_end = max(clipped.rfind("."), clipped.rfind("?"))
    if sentence_end >= int(limit * 0.5):
        return clipped[: sentence_end + 1].strip()

    word_end = clipped.rfind(" ")
    if word_end > 0:
        return clipped[:word_end].rstrip(" ,;:-")

    return clipped[:limit].rstrip()


def generate_draft(title: str, excerpt: str) -> str:
    client = openai.OpenAI(api_key=OPENAI_API_KEY)
    prompt = (
        "Write exactly one short tweet draft (max 280 characters) based on the content below. "
        "Tone: thoughtful, calm, and insightful. Avoid hype, exclamation marks, and marketing language. "
        "Focus on one non-obvious idea or implication from the topic. "
        "Do NOT include links, hashtags, emojis, or hype words. "
        "Do not restate the title verbatim. "
        "Ensure the output is a complete thought and does not end mid-sentence.\n\n"
        f"Title: {title}\n\nContent:\n{strip_tags(excerpt)}"
    )

    resp = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=120,
        temperature=0.3,
    )

    tweet = sanitize_tweet(resp.choices[0].message.content.strip())
    return tweet


def send_to_slack(webhook: str, drafts: list):
    """Send one or more draft tweets to Slack."""
    if not drafts:
        return
    
    # Format message with all drafts
    message = "*New Tweet Draft from Notion*\n\n"
    for i, draft in enumerate(drafts, 1):
        message += f"{i}. {draft['tweet']}\n\n"
    
    payload = {"text": message}
    r = requests.post(webhook, json=payload)
    r.raise_for_status()


def main():
    client = get_notion_client()
    
    # Fetch all child pages
    child_pages = fetch_child_pages(client, NOTION_PAGE_ID)
    if not child_pages:
        print("No child pages found in Notion page")
        return

    drafts = []

    random.shuffle(child_pages)

    # Process random pages until one draft is generated.
    for page in child_pages:
        page_id = normalize_notion_id(page['id'])

        title = page['title']
        content = extract_page_content(client, page_id)
        
        if not title or not content:
            continue
        
        try:
            tweet = generate_draft(title, content)
            drafts.append({'title': title, 'tweet': tweet})
            if len(drafts) >= MAX_DRAFTS:
                break
        except Exception as e:
            print(f"Error generating tweet for '{title}': {e}")
    
    if drafts:
        send_to_slack(SLACK_WEBHOOK, drafts)
        print(f"Sent {len(drafts)} draft(s) to Slack")
    else:
        print("No new pages to process.")


if __name__ == '__main__':
    main()
