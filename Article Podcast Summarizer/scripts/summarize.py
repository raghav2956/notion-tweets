"""
Daily article & podcast summarizer.

Reads URLs from a Notion page, summarizes unprocessed ones with Claude,
and sends a digest to WhatsApp via Twilio.
"""
import os
import re
import json
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from notion_client import Client
from anthropic import Anthropic

from fetchers import fetch_content
from whatsapp import send_whatsapp

load_dotenv()

notion = Client(auth=os.environ['NOTION_TOKEN'])
anthropic_client = Anthropic(api_key=os.environ['ANTHROPIC_API_KEY'])

NOTION_PAGE_ID = os.environ['NOTION_SUMMARY_PAGE_ID']
WHATSAPP_TO = os.environ['WHATSAPP_TO']
PROCESSED_URLS_FILE = os.environ.get(
    'PROCESSED_URLS_FILE',
    str(Path(__file__).parent.parent / '.processed_urls.json'),
)

# Truncate content to keep token costs reasonable (~50k chars ≈ 12k tokens)
MAX_CONTENT_CHARS = 50_000


# ---------------------------------------------------------------------------
# State helpers
# ---------------------------------------------------------------------------

def load_processed_urls() -> set:
    p = Path(PROCESSED_URLS_FILE)
    if p.exists():
        with open(p) as f:
            return set(json.load(f))
    return set()


def save_processed_urls(urls: set) -> None:
    p = Path(PROCESSED_URLS_FILE)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, 'w') as f:
        json.dump(sorted(urls), f, indent=2)


# ---------------------------------------------------------------------------
# Notion URL extraction
# ---------------------------------------------------------------------------

URL_RE = re.compile(r'https?://[^\s\)\]\>\"\']+')
TEXT_BLOCK_TYPES = {
    'paragraph', 'bulleted_list_item', 'numbered_list_item',
    'heading_1', 'heading_2', 'heading_3', 'quote', 'callout',
}


def extract_urls_from_notion(page_id: str) -> list[str]:
    """Walk all text blocks in a Notion page and collect every URL."""
    seen: set[str] = set()
    urls: list[str] = []

    has_more = True
    cursor = None
    while has_more:
        kwargs: dict = {'block_id': page_id}
        if cursor:
            kwargs['start_cursor'] = cursor
        resp = notion.blocks.children.list(**kwargs)

        for block in resp['results']:
            btype = block['type']
            if btype not in TEXT_BLOCK_TYPES:
                continue
            rich_text = block[btype].get('rich_text', [])
            for span in rich_text:
                # Explicit hyperlink
                href = span.get('href')
                if href and href not in seen:
                    seen.add(href)
                    urls.append(href)
                # Plain-text URLs
                for url in URL_RE.findall(span.get('plain_text', '')):
                    if url not in seen:
                        seen.add(url)
                        urls.append(url)

        has_more = resp.get('has_more', False)
        cursor = resp.get('next_cursor')

    return urls


# ---------------------------------------------------------------------------
# Summarisation
# ---------------------------------------------------------------------------

TYPE_LABEL = {
    'youtube': 'YouTube video / podcast episode',
    'article': 'article',
    'audio': 'audio podcast',
}


def summarize(url: str, content_type: str, content: str) -> str:
    if not content:
        return f"_(Could not fetch content from {url})_"

    label = TYPE_LABEL.get(content_type, 'content')
    truncated = content[:MAX_CONTENT_CHARS]

    resp = anthropic_client.messages.create(
        model='claude-sonnet-4-6',
        max_tokens=400,
        messages=[{
            'role': 'user',
            'content': (
                f"Summarize this {label} in 3–5 concise bullet points.\n"
                "Capture the key insights and takeaways only.\n"
                "Each bullet should be one sentence. Start each with •\n\n"
                f"URL: {url}\n\n"
                f"Content:\n{truncated}"
            ),
        }],
    )
    return resp.content[0].text.strip()


# ---------------------------------------------------------------------------
# Digest formatting
# ---------------------------------------------------------------------------

def format_digest(summaries: list[dict]) -> str:
    today = datetime.now().strftime('%b %d, %Y')
    lines = [f"*Daily Digest — {today}*", '']

    for i, item in enumerate(summaries, 1):
        icon = '▶' if item['type'] == 'youtube' else '📄'
        lines.append(f"{icon} *{i}. {item['title']}*")
        lines.append(item['summary'])
        lines.append('')

    return '\n'.join(lines).strip()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(dry_run: bool = False) -> None:
    processed = load_processed_urls()
    all_urls = extract_urls_from_notion(NOTION_PAGE_ID)
    new_urls = [u for u in all_urls if u not in processed]

    print(f"Found {len(all_urls)} URL(s) on page, {len(new_urls)} unprocessed.")

    summaries = []
    for url in new_urls:
        print(f"\n→ {url}")
        result = fetch_content(url)

        if result['type'] == 'audio':
            print("  Skipping direct audio file (transcription not supported).")
            processed.add(url)
            save_processed_urls(processed)
            continue

        print(f"  Type: {result['type']}  |  Title: {result['title']}")
        print(f"  Content length: {len(result['content'])} chars")

        summary = summarize(url, result['type'], result['content'])
        summaries.append({
            'url': url,
            'title': result['title'],
            'type': result['type'],
            'summary': summary,
        })

        processed.add(url)
        save_processed_urls(processed)

    if not summaries:
        print("\nNo new content to summarize — skipping WhatsApp message.")
        return

    digest = format_digest(summaries)
    print(f"\n{'='*60}\n{digest}\n{'='*60}")

    if dry_run:
        print("\n[dry-run] WhatsApp message NOT sent.")
    else:
        send_whatsapp(digest, WHATSAPP_TO)
        print(f"\nDigest sent to WhatsApp ({WHATSAPP_TO}).")


if __name__ == '__main__':
    main(dry_run='--dry-run' in sys.argv)
