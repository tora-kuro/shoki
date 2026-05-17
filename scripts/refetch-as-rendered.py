#!/usr/bin/env python3
"""Re-fetch all image-fill nodes via Figma renderer endpoint (`/v1/images`).

v0.5.3+ F18 enforcement: assets-manifest.json に列挙された全 image-fill node を
`/v1/images?ids=...&format=png&scale=2` で取り直し、`public/assets/<hash>.png` を
**Figma UI の見た目通り (RGBA, blend mode 適用済み)** で上書きする。

事前に `/v1/files/:key/images` (元 asset 経路) で取得した PNG が JPG/RGB のまま
不透明だった場合、これで透明背景に置き換わる。

Usage:
  python3 scripts/refetch-as-rendered.py
  # v0.8.0 F38: env が読めない時:
  python3 scripts/refetch-as-rendered.py --token figd_xxx --file-key KEY
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / '.figma-build' / 'assets-manifest.json'
ASSETS_DIR = ROOT / 'public' / 'assets'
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


def main():
    ap = argparse.ArgumentParser(description='Refetch image fills via Figma renderer')
    ap.add_argument('--token', default=None, help='Figma PAT (env fallback, F38)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback, F38)')
    args = ap.parse_args()
    token, file_key = resolve_env(args)
    global HEADERS, FILE_KEY
    HEADERS = {'X-Figma-Token': token}
    FILE_KEY = file_key

    if not MANIFEST_PATH.exists():
        print(f'! assets-manifest.json not found at {MANIFEST_PATH}')
        return

    manifest = json.loads(MANIFEST_PATH.read_text())
    all_nodes = []
    for screen, fills in manifest['screens'].items():
        for f in fills:
            all_nodes.append((f['nodeId'], f['src'], screen, f['name']))

    if not all_nodes:
        print('! no image fills in manifest')
        return

    # 1) Get renderer URLs in one batched call
    ids = ','.join(n[0] for n in all_nodes)
    url = f'https://api.figma.com/v1/images/{FILE_KEY}?ids={ids}&format=png&scale=2'
    print(f'GET /v1/images?ids={len(all_nodes)} renderer scale=2')
    data = json.loads(http_get(url))
    images = data.get('images', {})

    # 2) Download each and overwrite
    for node_id, src_path, screen, name in all_nodes:
        render_url = images.get(node_id)
        if not render_url:
            print(f'  ! {node_id} ({screen} / {name}): no renderer URL')
            continue
        if not src_path:
            continue
        # src_path is like "/assets/xxx.png" — strip leading "/" and join under ROOT/public
        local_abs = ROOT / 'public' / src_path.lstrip('/')
        try:
            data_bytes = http_get(render_url)
            local_abs.write_bytes(data_bytes)
            print(f'  {node_id:8} ({screen}/{name[:30]:30}) -> {src_path}  {len(data_bytes)//1024} kB')
        except Exception as e:
            print(f'  ! {node_id} failed: {e}')

    print('\nDone. All assets refetched via Figma renderer (RGBA, blend modes applied).')


if __name__ == '__main__':
    main()
