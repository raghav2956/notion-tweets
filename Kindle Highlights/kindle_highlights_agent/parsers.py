import re
from bs4 import BeautifulSoup


def parse_clippings(path):
    """Parse a Kindle "My Clippings.txt" file into highlights.
    
    Returns list of dicts: {'book': str, 'author': str, 'text': str}
    """
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()

    entries = [e.strip() for e in raw.split("==========") if e.strip()]
    highlights = []

    for e in entries:
        lines = [l.strip() for l in e.splitlines() if l.strip()]
        if len(lines) < 2:
            continue

        title_line = lines[0]
        content = "\n".join(lines[2:]) if len(lines) >= 3 else ""

        # Try to parse "Title (Author)" format
        m = re.match(r'^(?P<title>.+?)\s*\((?P<author>.+?)\)\s*$', title_line)
        if m:
            title = m.group('title').strip()
            author = m.group('author').strip()
        else:
            # Fallback: split on ' - ' if present
            if ' - ' in title_line:
                parts = title_line.split(' - ', 1)
                title = parts[0].strip()
                author = parts[1].strip()
            else:
                title = title_line
                author = ""

        highlights.append({'book': title, 'author': author, 'text': content.strip()})

    return highlights


def parse_amazon_notebook_html(path):
    """Parse an exported Amazon notebook HTML into highlights.
    
    Returns list of dicts: {'book': str, 'author': str, 'text': str}
    """
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        html = f.read()

    soup = BeautifulSoup(html, "lxml")

    # Extract book title
    title_tag = soup.find('h1') or soup.find('title')
    page_title = title_tag.get_text(strip=True) if title_tag else ''

    # Find highlight elements
    highlight_nodes = []
    class_patterns = ['highlight', 'noteText', 'kp-notebook-highlight', 'noteContent']
    for patt in class_patterns:
        found = soup.find_all(class_=re.compile(patt, re.I))
        if found:
            highlight_nodes.extend(found)

    if not highlight_nodes:
        for tag in soup.find_all(['span', 'div']):
            text = tag.get_text(strip=True)
            if text and 3 <= len(text.split()) <= 200:
                highlight_nodes.append(tag)

    highlights = []
    for node in highlight_nodes:
        txt = node.get_text(separator=' ', strip=True)
        if txt:
            highlights.append({'book': page_title, 'author': '', 'text': txt})

    # Deduplicate
    seen = set()
    uniq = []
    for h in highlights:
        if h['text'] not in seen:
            seen.add(h['text'])
            uniq.append(h)

    return uniq
