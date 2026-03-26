"""Content fetchers for articles and YouTube videos/podcasts."""
import re
import json
from urllib.parse import urlparse, parse_qs

import trafilatura


def detect_content_type(url: str) -> str:
    if 'youtube.com' in url or 'youtu.be' in url:
        return 'youtube'
    path = urlparse(url).path.lower()
    if path.endswith(('.mp3', '.m4a', '.wav', '.ogg', '.aac')):
        return 'audio'
    return 'article'


def extract_youtube_id(url: str) -> str | None:
    if 'youtu.be' in url:
        return url.split('youtu.be/')[-1].split('?')[0]
    params = parse_qs(urlparse(url).query)
    return params.get('v', [None])[0]


def _title_from_html(html: str) -> str:
    match = re.search(r'<title[^>]*>([^<]+)</title>', html or '', re.IGNORECASE)
    return match.group(1).strip() if match else ''


def fetch_youtube(url: str) -> dict:
    title = url
    content = ''

    raw = trafilatura.fetch_url(url)
    if raw:
        t = _title_from_html(raw)
        if t:
            title = re.sub(r'\s*[-|]\s*YouTube\s*$', '', t).strip()

    video_id = extract_youtube_id(url)
    if video_id:
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            transcript = YouTubeTranscriptApi.get_transcript(video_id)
            content = ' '.join(entry['text'] for entry in transcript)
        except Exception as e:
            print(f"  Transcript unavailable ({e}), falling back to page text")
            content = trafilatura.extract(raw or '') or ''
    else:
        content = trafilatura.extract(raw or '') or ''

    return {'type': 'youtube', 'title': title, 'content': content}


def fetch_article(url: str) -> dict:
    raw = trafilatura.fetch_url(url)
    title = ''
    content = ''

    if raw:
        content = trafilatura.extract(raw) or ''
        try:
            meta_json = trafilatura.extract(raw, output_format='json')
            if meta_json:
                meta = json.loads(meta_json)
                title = meta.get('title', '')
        except Exception:
            pass
        if not title:
            title = _title_from_html(raw)

    if not title:
        title = urlparse(url).netloc or url

    return {'type': 'article', 'title': title, 'content': content}


def fetch_content(url: str) -> dict:
    """Return dict with keys: type, title, content."""
    content_type = detect_content_type(url)
    if content_type == 'youtube':
        return fetch_youtube(url)
    if content_type == 'audio':
        return {'type': 'audio', 'title': url, 'content': ''}
    return fetch_article(url)
