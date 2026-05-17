#!/usr/bin/env python3
"""Extract Figma auto-layout metadata for each screen and write
.figma-build/layouts/<screen>.json (v0.3.0 E5 artifact).

Output JSON shape:
{
  "fileKey": "...",
  "screen_node_id": "...",
  "frames": [
    {
      "node_id", "name", "type",
      "x", "y", "width", "height",
      "layoutMode",                     # NONE | HORIZONTAL | VERTICAL
      "primaryAxisAlignItems",          # MIN | CENTER | MAX | SPACE_BETWEEN
      "counterAxisAlignItems",
      "itemSpacing",
      "paddingLeft|Right|Top|Bottom",
      "implementation_hint",            # auto = Flex/Grid 強制 / absolute = NONE のみ許可
      "children_count"
    },
    ...
  ]
}
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

SCREENS = [
    ('onboarding', '1:98'),
    ('home',       '1:115'),
    ('detail',     '1:213'),
]
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / '.figma-build' / 'layouts'
OUT_DIR.mkdir(parents=True, exist_ok=True)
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


def http_get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS)) as r:
        return r.read()


def walk(node, screen_node_id, screen_origin, out):
    box = node.get('absoluteBoundingBox') or {}
    layout_mode = node.get('layoutMode', 'NONE')
    is_frame_like = node.get('type') in {'FRAME', 'GROUP', 'COMPONENT', 'INSTANCE'}

    if is_frame_like:
        ox, oy = screen_origin
        entry = {
            'node_id': node['id'],
            'name': node.get('name'),
            'type': node.get('type'),
            'x': round(box.get('x', 0) - ox, 2),
            'y': round(box.get('y', 0) - oy, 2),
            'width': round(box.get('width', 0), 2),
            'height': round(box.get('height', 0), 2),
            'layoutMode': layout_mode,
            'primaryAxisAlignItems': node.get('primaryAxisAlignItems'),
            'counterAxisAlignItems': node.get('counterAxisAlignItems'),
            'itemSpacing': node.get('itemSpacing'),
            'paddingLeft': node.get('paddingLeft'),
            'paddingRight': node.get('paddingRight'),
            'paddingTop': node.get('paddingTop'),
            'paddingBottom': node.get('paddingBottom'),
            'implementation_hint': 'absolute' if layout_mode == 'NONE' else 'auto (Flex/Grid required)',
            'children_count': len(node.get('children') or []),
        }
        out.append(entry)

    for child in (node.get('children') or []):
        walk(child, screen_node_id, screen_origin, out)


def main():
    ap = argparse.ArgumentParser(description='Extract Figma auto-layout metadata')
    ap.add_argument('--token', default=None, help='Figma PAT (env fallback, F38)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback, F38)')
    args = ap.parse_args()
    token, file_key = resolve_env(args)
    global HEADERS, FILE_KEY
    HEADERS = {'X-Figma-Token': token}
    FILE_KEY = file_key

    ids = ','.join(nid for _, nid in SCREENS)
    url = f'https://api.figma.com/v1/files/{FILE_KEY}/nodes?ids={ids}&depth=20'
    print(f'GET nodes?ids={len(SCREENS)} ids depth=20')
    data = json.loads(http_get(url))
    nodes = data['nodes']

    summary = {'total_frames': 0, 'auto_layout_frames': 0, 'absolute_frames': 0}

    for screen_name, screen_nid in SCREENS:
        node_entry = nodes.get(screen_nid) or nodes.get(screen_nid.replace('-', ':'))
        if not node_entry:
            print(f'  ! {screen_name}: not found')
            continue
        doc = node_entry['document']
        box = doc.get('absoluteBoundingBox') or {}
        origin = (box.get('x', 0), box.get('y', 0))
        frames = []
        walk(doc, screen_nid, origin, frames)

        # Skip the root screen frame to keep the focus on internal layout
        out_path = OUT_DIR / f'{screen_name}.json'
        out_path.write_text(json.dumps({
            'fileKey': FILE_KEY,
            'screen_node_id': screen_nid,
            'screen_name': screen_name,
            'frames': frames,
        }, indent=2, ensure_ascii=False))

        auto_count = sum(1 for f in frames if f['layoutMode'] != 'NONE')
        abs_count = len(frames) - auto_count
        summary['total_frames'] += len(frames)
        summary['auto_layout_frames'] += auto_count
        summary['absolute_frames'] += abs_count
        print(f'  {screen_name:12} frames={len(frames):3}  auto-layout={auto_count:3}  absolute={abs_count:3}  -> {out_path.name}')

    print(f'\ntotal: {summary}')


if __name__ == '__main__':
    main()
