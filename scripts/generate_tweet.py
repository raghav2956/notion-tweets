#!/usr/bin/env python3
import os
import re
import sys
import json
import requests
from pathlib import Path
from dotenv import load_dotenv
import openai
from notion_client import Client

load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")
NOTION_PAGE_ID = os.getenv("NOTION_PAGE_ID")
SLACK_WEBHOOK = os.getenv("SLACK_WEBHOOK")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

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
        
        return ' '.join(content[:500])  # Limit to first 500 chars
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
    sent_file = Path('.sent_posts.json')
    if sent_file.exists():
        try:
            data = json.loads(sent_file.read_text())
            return set(data.get('sent_ids', []))
        except:
            return set()
    return set()


def save_sent_ids(sent_ids):
    """Save set of sent page IDs to file."""
    sent_file = Path('.sent_posts.json')
    sent_file.write_text(json.dumps({'sent_ids': list(sent_ids)}, indent=2))


def strip_tags(text: str) -> str:
    return re.sub(r'<[^>]+>', '', text or '')


def generate_draft(title: str, excerpt: str) -> str:
    client = openai.OpenAI(api_key=OPENAI_API_KEY)
    prompt = (
        "Write a single short Twitter post (max 280 characters) summarizing the following content. "
        "Keep the tone concise and engaging. Do NOT include any links.\n\n"
        f"Title: {title}\n\nContent:\n{strip_tags(excerpt)}"
    )

    resp = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=120,
        temperature=0.7,
    )

    tweet = resp.choices[0].message.content.strip()
    return tweet


def send_to_slack(webhook: str, drafts: list):
    """Send one or more draft tweets to Slack."""
    if not drafts:
        return
    
    # Format message with all drafts
    message = "📝 *New Tweet Drafts from Notion*\n\n"
    for i, draft in enumerate(drafts, 1):
        message += f"*{i}. {draft['title']}*\n{draft['tweet']}\n\n"
    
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

    sent_ids = load_sent_ids()
    drafts = []
    
    # Process all child pages
    for page in child_pages:
        page_id = page['id']
        
        if page_id in sent_ids:
            print(f"Skipping already-sent page: {page['title']}")
            continue
        
        title = page['title']
        content = extract_page_content(client, page_id)
        
        if not title or not content:
            continue
        
        try:
            tweet = generate_draft(title, content)
            drafts.append({'title': title, 'tweet': tweet})
            sent_ids.add(page_id)
        except Exception as e:
            print(f"Error generating tweet for '{title}': {e}")
    
    if drafts:
        send_to_slack(SLACK_WEBHOOK, drafts)
        save_sent_ids(sent_ids)
        print(f"Sent {len(drafts)} draft(s) to Slack")
    else:
        print("No new pages to process.")


if __name__ == '__main__':
    main()
