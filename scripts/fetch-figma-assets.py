#!/usr/bin/env python3
"""Fetch raw image-fill assets from a Figma file via REST API.

Reads FIGMA_TOKEN and FIGMA_FILE_KEY from environment (or .env via shell sourcing).
For each target screen node, walks the node tree, collects every imageRef used in
any fill, resolves those to S3 download URLs, downloads them into
public/assets/<screen>/<short_imageRef>.<ext>, and emits a manifest JSON mapping
node-id -> { screen, position(x,y,w,h), imageRef, local_path }.

Usage:
  python3 scripts/fetch-figma-assets.py
  # v0.8.0 F38: env が読めない時:
  python3 scripts/fetch-figma-assets.py --token figd_xxx --file-key KEY
"""
import argparse
import json
import os
import sys
import urllib.request
import urllib.parse
import time
from pathlib import Path

SCREENS = [
    ('onboarding', '1:98'),
    ('home',       '1:115'),
    ('detail',     '1:213'),
]

ROOT = Path(__file__).resolve().parent.parent
ASSETS_ROOT = ROOT / 'public' / 'assets'
MANIFEST_PATH = ROOT / '.figma-build' / 'assets-manifest.json'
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


def http_get(url, *, accept_redirects=True):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req) as r:
        return r.read()


def fetch_nodes(node_ids):
    ids_q = ','.join(node_ids)
    url = f'https://api.figma.com/v1/files/{FILE_KEY}/nodes?ids={urllib.parse.quote(ids_q)}&depth=10'
    print(f'  GET /v1/files/.../nodes?ids={len(node_ids)} ids')
    data = json.loads(http_get(url))
    return data['nodes']


def fetch_image_url_map():
    """Map imageRef -> ephemeral S3 URL for all image fills in this file.

    NOTE (v0.5.3 F18): This returns the **raw uploaded asset**, not the Figma-rendered
    image. If the upload was a JPG with a green background (etc.), you get the
    green-background JPG, not the transparent visual you see in Figma.
    For transparent / blend-mode-applied images, use `fetch_rendered_images(node_ids)`.
    """
    url = f'https://api.figma.com/v1/files/{FILE_KEY}/images'
    print('  GET /v1/files/.../images (raw uploaded assets)')
    return json.loads(http_get(url))['meta']['images']


def fetch_rendered_images(node_ids, scale=2):
    """v0.5.3 F18: /v1/images?ids=...&format=png で Figma renderer 経由の PNG を取得.

    透明背景 + blend mode 適用済みの結果が返る (Figma UI の見た目と一致)。
    image fill のうち「Figma 上では透過しているが元 asset は不透明」のケース (例:
    upload された JPG / RGB PNG) はこちらを使う。
    """
    ids = ','.join(node_ids)
    url = f'https://api.figma.com/v1/images/{FILE_KEY}?ids={ids}&format=png&scale={scale}'
    print(f'  GET /v1/images?ids={len(node_ids)} (renderer output, RGBA)')
    return json.loads(http_get(url))['images']


def walk_fills(node, screen_node_id, out, parent_offset=(0, 0)):
    """Recursively walk node tree, collecting IMAGE fills with absolute coords."""
    box = node.get('absoluteBoundingBox') or {}
    x = box.get('x', 0)
    y = box.get('y', 0)
    w = box.get('width', 0)
    h = box.get('height', 0)

    for fill in (node.get('fills') or []):
        if fill.get('type') == 'IMAGE' and fill.get('imageRef'):
            out.append({
                'screen': screen_node_id,
                'nodeId': node['id'],
                'name': node.get('name'),
                'x': x, 'y': y, 'width': w, 'height': h,
                'imageRef': fill['imageRef'],
                'scaleMode': fill.get('scaleMode'),
            })

    for child in (node.get('children') or []):
        walk_fills(child, screen_node_id, out)


def main():
    ap = argparse.ArgumentParser(description='Fetch raw image-fill assets from Figma')
    ap.add_argument('--token', default=None, help='Figma PAT (env fallback, F38)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback, F38)')
    args = ap.parse_args()
    token, file_key = resolve_env(args)
    global HEADERS, FILE_KEY
    HEADERS = {'X-Figma-Token': token}
    FILE_KEY = file_key

    ASSETS_ROOT.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)

    # 1. fetch every screen node tree
    node_ids = [nid for _, nid in SCREENS]
    nodes_data = fetch_nodes(node_ids)

    # Each screen's absolute origin so children can be re-anchored to (0,0)
    screen_origins = {}

    # 2. extract all IMAGE fills
    all_fills = []
    for screen_name, nid in SCREENS:
        api_key = nid.replace('-', ':')
        node_entry = nodes_data.get(api_key) or nodes_data.get(nid)
        if not node_entry:
            print(f'  ! skip {screen_name} ({nid}): not found in API response')
            continue
        doc = node_entry['document']
        box = doc.get('absoluteBoundingBox') or {}
        screen_origins[nid] = (box.get('x', 0), box.get('y', 0))

        before = len(all_fills)
        walk_fills(doc, nid, all_fills)
        print(f'  {screen_name:18} fills: {len(all_fills) - before}')

    # 3. resolve imageRef -> S3 URL (global, file-wide)
    image_url_map = fetch_image_url_map()

    # 4. download each (deduplicated) image
    unique_refs = sorted({f['imageRef'] for f in all_fills})
    print(f'\n=== downloading {len(unique_refs)} unique image refs ===')
    ref_to_local = {}

    for ref in unique_refs:
        url = image_url_map.get(ref)
        if not url:
            print(f'  ! no URL for {ref}')
            continue
        # Determine ext from URL/content type. Most Figma image fills are PNG/JPG.
        ext = '.png'
        if '.jpg' in url.lower() or '.jpeg' in url.lower():
            ext = '.jpg'
        local_rel = f'assets/{ref[:8]}{ext}'
        local_abs = ROOT / 'public' / local_rel
        local_abs.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = http_get(url)
            local_abs.write_bytes(data)
            ref_to_local[ref] = f'/{local_rel}'
            print(f'  {ref[:8]}  {len(data)//1024:>5} kB  -> {local_rel}')
        except Exception as e:
            print(f'  ! {ref[:8]} failed: {e}')

    # 5. emit manifest with per-screen, relative-coordinate fills
    manifest = {
        'fileKey': FILE_KEY,
        'screens': {},
    }
    screen_name_by_id = {nid: name for name, nid in SCREENS}
    for f in all_fills:
        screen_name = screen_name_by_id[f['screen']]
        ox, oy = screen_origins[f['screen']]
        entry = {
            'nodeId': f['nodeId'],
            'name': f['name'],
            'x': round(f['x'] - ox, 2),
            'y': round(f['y'] - oy, 2),
            'width': round(f['width'], 2),
            'height': round(f['height'], 2),
            'imageRef': f['imageRef'],
            'scaleMode': f['scaleMode'],
            'src': ref_to_local.get(f['imageRef']),
        }
        manifest['screens'].setdefault(screen_name, []).append(entry)

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f'\nmanifest -> {MANIFEST_PATH}')
    print('per-screen counts:')
    for name in (n for n, _ in SCREENS):
        print(f'  {name:18} {len(manifest["screens"].get(name, []))}')


if __name__ == '__main__':
    main()
