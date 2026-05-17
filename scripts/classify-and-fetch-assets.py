#!/usr/bin/env python3
"""v0.7.1 F31 enforcement: Figma node の type を機械的に分類して
image / vector を適切な API で自動取得する。

問題: agent が「ELLIPSE / VECTOR」を見落として PNG renderer で取得すると
bbox の中身しか出ず装飾 ring / circle / blob の形が崩れる (内側透過と外側 clip が失われる)。

解: REST API の `type` + `fills` で機械的に振り分け:
  - `IMAGE` / GRADIENT fill 持ち (写真 / illustration / 背景画像) → PNG renderer (`/v1/images?format=png&scale=2`)
  - `ELLIPSE` / `VECTOR` / `LINE` / `STAR` / `REGULAR_POLYGON` /
    `BOOLEAN_OPERATION` (装飾 / ring / icon / 斜線パターン) → SVG export (`/v1/images?format=svg`)
  - `RECTANGLE` で SOLID 単色 fill のみ → **単色背景** (CSS background-color、asset 不要、skip)
  - `RECTANGLE` で GRADIENT / IMAGE fill → 背景画像として PNG 化
  - `RECTANGLE` で stroke のみ (no fill) → icon-rectangle として SVG
  - その他 (`FRAME` / `GROUP` / `INSTANCE` / `TEXT`) → スキップ

v0.8.1 U12 (P38): 「画面最背面 / full-size = ただの背景色だからスキップ」という
ヒューリスティックを **削除**。full-size でも VECTOR / BOOLEAN_OPERATION
(斜めパターン / blob / テクスチャ) は装飾として SVG export する (スキップ禁止)。
背景か否かは **fill type で機械判定** (size では判定しない)。

出力:
  - `.figma-build/asset-classified.json` — 各 node の type / classification / src を列挙
  - `public/assets/<short_hash>.png` — PNG renderer 経由 raster
  - `public/icons/<descriptive-name>.svg` — SVG export 経由 vector

Usage:
  set -a && source .env && set +a
  python3 scripts/classify-and-fetch-assets.py <screen_node_id>[,<screen_node_id>...]
  # v0.8.0 F38: env が sandbox で読めない時:
  python3 scripts/classify-and-fetch-assets.py 4:28 --token figd_xxx --file-key KEY
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / 'public' / 'assets'
ICONS_DIR = ROOT / 'public' / 'icons'
OUT = ROOT / '.figma-build' / 'asset-classified.json'


def resolve_env(args):
    """v0.8.0 F38: env fallback (os.environ.get(...) or args.token)。"""
    token = os.environ.get('FIGMA_TOKEN') or args.token
    file_key = os.environ.get('FIGMA_FILE_KEY') or args.file_key
    if not token or not file_key:
        print('! FIGMA_TOKEN / FIGMA_FILE_KEY が env にも --token/--file-key にも無い', file=sys.stderr)
        sys.exit(2)
    return token, file_key

# SVG-class type: 装飾 / icon / 形状で内側透過が必要。
# v0.8.1 U12: full-size でも装飾なので skip しない (背景判定は fill type で行う)
SVG_TYPES = {
    'ELLIPSE', 'VECTOR', 'LINE', 'STAR', 'REGULAR_POLYGON',
    'BOOLEAN_OPERATION', 'POLYGON',
}
# PNG-class type: 写真 / illustration (IMAGE / GRADIENT fill 持ち)
# RECTANGLE は fill type で分岐 (classify() 参照)
SKIP_TYPES = {'FRAME', 'GROUP', 'INSTANCE', 'CANVAS', 'TEXT', 'COMPONENT', 'COMPONENT_SET'}


HEADERS = {}    # populated in main() after env resolution
FILE_KEY = ''   # populated in main() after env resolution


def http_get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS)) as r:
        return r.read()


GRADIENT_FILL = {'GRADIENT_LINEAR', 'GRADIENT_RADIAL', 'GRADIENT_ANGULAR', 'GRADIENT_DIAMOND'}


def visible_fills(node):
    """visible == False / opacity 0 を除いた fill 配列。"""
    out = []
    for f in (node.get('fills') or []):
        if f.get('visible') is False:
            continue
        if f.get('opacity') == 0:
            continue
        out.append(f)
    return out


def has_image_fill(node):
    for f in visible_fills(node):
        if f.get('type') == 'IMAGE' and f.get('imageRef'):
            return True
    return False


def has_gradient_fill(node):
    for f in visible_fills(node):
        if f.get('type') in GRADIENT_FILL:
            return True
    return False


def is_solid_only(node):
    """visible fill がすべて SOLID 単色 (= 単色背景。asset 不要)。"""
    fills = visible_fills(node)
    return bool(fills) and all(f.get('type') == 'SOLID' for f in fills)


def has_stroke(node):
    for s in (node.get('strokes') or []):
        if s.get('visible') is not False:
            return True
    return False


def classify(node):
    """v0.8.1 U12 (P38): full-size でも type + fill で機械判定。
    「画面最背面 / full-size = 単色背景だから skip」というヒューリスティックは削除。
    背景か装飾かは **fill type** で決める (node の大きさでは決めない)。"""
    t = node.get('type')
    if t in SKIP_TYPES:
        return None
    # IMAGE / GRADIENT fill 持ち (写真 / illustration / 背景画像) → PNG
    # full-size でも GRADIENT/IMAGE なら背景画像として asset 化する
    if has_image_fill(node) or has_gradient_fill(node):
        return 'png'
    # VECTOR / BOOLEAN_OPERATION / ELLIPSE 等 (斜めパターン / blob / テクスチャ / ring)
    # → full-size でも装飾として SVG export (スキップ禁止)
    if t in SVG_TYPES:
        return 'svg'
    if t == 'RECTANGLE':
        # SOLID 単色のみ → 単色背景。CSS background-color で表現、asset 不要
        if is_solid_only(node):
            return None
        # stroke のみ (fill 無し) → icon-rectangle として SVG
        if has_stroke(node):
            return 'svg'
        # fill も stroke も無い透明 RECTANGLE → asset 不要
        return None
    return None  # その他は skip


def walk(node, screen_id, screen_origin, out):
    cls = classify(node)
    if cls:
        box = node.get('absoluteBoundingBox') or {}
        ox, oy = screen_origin
        out.append({
            'node_id': node['id'],
            'name': node.get('name'),
            'type': node.get('type'),
            'classification': cls,
            'screen': screen_id,
            'rel_x': round(box.get('x', 0) - ox, 2),
            'rel_y': round(box.get('y', 0) - oy, 2),
            'w': round(box.get('width', 0), 2),
            'h': round(box.get('height', 0), 2),
        })
    for child in (node.get('children') or []):
        walk(child, screen_id, screen_origin, out)


def slugify(name, node_id):
    base = ''.join(c if c.isalnum() else '-' for c in (name or '').lower()).strip('-')
    return f"{base or 'icon'}-{node_id.replace(':', '-')}"


def main():
    ap = argparse.ArgumentParser(description='Classify Figma nodes -> png/svg and fetch')
    ap.add_argument('screens', help='screen node id(s), comma-separated')
    ap.add_argument('--token', default=None, help='Figma PAT (env fallback, F38)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback, F38)')
    args = ap.parse_args()

    token, file_key = resolve_env(args)
    global HEADERS, FILE_KEY
    HEADERS = {'X-Figma-Token': token}
    FILE_KEY = file_key
    screen_ids = args.screens.split(',')

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    # 1. Fetch screen trees (depth=20)
    ids_q = ','.join(screen_ids)
    url = f'https://api.figma.com/v1/files/{FILE_KEY}/nodes?ids={ids_q}&depth=20'
    print(f'GET /v1/files/.../nodes?ids={len(screen_ids)}')
    nodes = json.loads(http_get(url))['nodes']

    # 2. Walk + classify
    all_assets = []
    for sid in screen_ids:
        entry = nodes.get(sid)
        if not entry:
            print(f'  ! skip {sid} (not found)')
            continue
        doc = entry['document']
        box = doc.get('absoluteBoundingBox') or {}
        walk(doc, sid, (box.get('x', 0), box.get('y', 0)), all_assets)

    png_nodes = [a for a in all_assets if a['classification'] == 'png']
    svg_nodes = [a for a in all_assets if a['classification'] == 'svg']
    print(f'  png nodes: {len(png_nodes)}')
    print(f'  svg nodes: {len(svg_nodes)}')

    # 3. Batch fetch URLs
    def batch_urls(node_ids, fmt):
        if not node_ids:
            return {}
        ids_q = ','.join(node_ids)
        scale = '&scale=2' if fmt == 'png' else ''
        url = f'https://api.figma.com/v1/images/{FILE_KEY}?ids={ids_q}&format={fmt}{scale}'
        return json.loads(http_get(url)).get('images', {})

    png_urls = batch_urls([a['node_id'] for a in png_nodes], 'png')
    svg_urls = batch_urls([a['node_id'] for a in svg_nodes], 'svg')

    # 4. Download each
    for a in png_nodes:
        u = png_urls.get(a['node_id'])
        if not u:
            a['src'] = None
            continue
        # 短い hash 名
        hash8 = u.split('/')[-1][:8]
        local = ASSETS_DIR / f'{hash8}.png'
        local.write_bytes(http_get(u))
        a['src'] = f'/assets/{hash8}.png'

    for a in svg_nodes:
        u = svg_urls.get(a['node_id'])
        if not u:
            a['src'] = None
            continue
        name = slugify(a['name'], a['node_id'])
        local = ICONS_DIR / f'{name}.svg'
        local.write_bytes(http_get(u))
        a['src'] = f'/icons/{name}.svg'

    OUT.write_text(json.dumps({'fileKey': FILE_KEY, 'assets': all_assets}, indent=2, ensure_ascii=False))

    print(f'\n✓ {len(all_assets)} assets classified + downloaded')
    print(f'  manifest: {OUT}')
    print(f'  png:      {ASSETS_DIR}')
    print(f'  svg:      {ICONS_DIR}')


if __name__ == '__main__':
    main()
