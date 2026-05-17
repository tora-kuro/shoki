#!/usr/bin/env python3
"""Export specific Figma nodes as SVG via REST API.

v0.5.0 F9 enforcement: Figma の icon を Iconify CDN の汎用に代えるのではなく、
Figma 内の原寸 vector を `/v1/images/:key?ids=...&format=svg` で取得して使う。

Usage:
  python3 scripts/export-figma-svgs.py
  # v0.8.0 F38: env が読めない時:
  python3 scripts/export-figma-svgs.py --token figd_xxx --file-key KEY
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

HEADERS = {}    # populated in main() after env resolution
FILE_KEY = ''   # populated in main() after env resolution


def resolve_env(args):
    """v0.8.0 F38: env fallback (os.environ.get(...) or args.token)。"""
    token = os.environ.get('FIGMA_TOKEN') or args.token
    file_key = os.environ.get('FIGMA_FILE_KEY') or args.file_key
    if not token or not file_key:
        print('! FIGMA_TOKEN / FIGMA_FILE_KEY が env にも --token/--file-key にも無い', file=sys.stderr)
        sys.exit(2)
    return token, file_key

# Map of (output filename) -> (node_id) for icons we need.
ICONS = {
    'bottomnav-home':     '1:199',   # vuesax/bold/home (active = primary 色)
    'bottomnav-orders':   '1:206',   # Frame inside Orders item
    'bottomnav-bookmark': '1:202',   # Frame inside Bookmark item
    'bottomnav-profile':  '1:210',   # Frame inside Profile item
    'top-location-pin':   '1:121',   # ri:map-pin-5-line
    'top-arrow-drop':     '1:126',   # ri:arrow-drop-down-fill
    'top-bell':           '1:130',   # mdi:bell-notification-outline
    'search-magnifier':   '1:134',   # ri:search-line
    'search-equalizer':   '1:137',   # ri:equalizer-fill
    'place-star':         '1:179',   # Iconly/Bold/Star (use one of two instances)
}

OUT = Path(__file__).resolve().parent.parent / 'public' / 'icons'
OUT.mkdir(parents=True, exist_ok=True)


def http_get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS)) as r:
        return r.read()


def main():
    ap = argparse.ArgumentParser(description='Export Figma nodes as SVG')
    ap.add_argument('--token', default=None, help='Figma PAT (env fallback, F38)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback, F38)')
    args = ap.parse_args()
    token, file_key = resolve_env(args)
    global HEADERS, FILE_KEY
    HEADERS = {'X-Figma-Token': token}
    FILE_KEY = file_key

    ids = ','.join(ICONS.values())
    url = f'https://api.figma.com/v1/images/{FILE_KEY}?ids={ids}&format=svg'
    print(f'GET /v1/images?ids={len(ICONS)} format=svg')
    data = json.loads(http_get(url))
    images = data.get('images', {})

    for name, node_id in ICONS.items():
        svg_url = images.get(node_id)
        if not svg_url:
            print(f'  ! {name} ({node_id}): no URL — skipping')
            continue
        try:
            svg = http_get(svg_url)
            out_path = OUT / f'{name}.svg'
            out_path.write_bytes(svg)
            print(f'  {name:24} ({node_id}) -> public/icons/{name}.svg  {len(svg)} B')
        except Exception as e:
            print(f'  ! {name} failed: {e}')

    print(f'\ntotal: {len(list(OUT.glob("*.svg")))} svgs in public/icons/')


if __name__ == '__main__':
    main()
