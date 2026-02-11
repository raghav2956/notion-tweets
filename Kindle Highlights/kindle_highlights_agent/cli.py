import argparse
import json
import os
from .parsers import parse_clippings, parse_amazon_notebook_html
from .organizer import organize_and_summarize


def load_highlights(path):
    """Load highlights from file (auto-detect format)."""
    if path.endswith('.txt'):
        return parse_clippings(path)
    elif path.endswith('.html'):
        return parse_amazon_notebook_html(path)
    else:
        raise ValueError(f"Unknown file type: {path}")


def main():
    ap = argparse.ArgumentParser(description='Kindle Highlights Organizer')
    ap.add_argument('--input', '-i', required=True, help='Path to My Clippings.txt or HTML')
    ap.add_argument('--clusters', '-k', type=int, default=5, help='Number of themes')
    ap.add_argument('--output', '-o', help='Write JSON output to file')
    args = ap.parse_args()

    if not os.path.exists(args.input):
        print(f'Error: {args.input} not found')
        return 1

    highlights = load_highlights(args.input)
    if not highlights:
        print('No highlights found')
        return 1

    print(f'Found {len(highlights)} highlights, organizing into {args.clusters} themes...\n')
    clusters = organize_and_summarize(highlights, n_clusters=args.clusters)

    # Print results
    for i, c in enumerate(clusters, 1):
        print(f'[Theme {i}] {c["theme"]}')
        print(f'  {len(c["highlights"])} highlights\n')
        for h in c['highlights'][:3]:
            preview = h['text'][:100].replace('\n', ' ').strip()
            print(f'    - {preview}...\n')

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as fh:
            json.dump(clusters, fh, ensure_ascii=False, indent=2)
        print(f'\nWrote JSON output to {args.output}')

    return 0


if __name__ == '__main__':
    exit(main())
