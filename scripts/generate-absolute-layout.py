#!/usr/bin/env python3
"""v0.7.2 F33 enforcement: Figma の絶対座標を機械的に SCSS の `position: absolute` rules に変換する。

問題: agent が Figma の `layoutMode: NONE` Frame 内の child を「flex / gap でおおよそ並べる」素朴実装をすると、
画像が text に被ったり card からはみ出して見切れたりする。`rel_x/y/w/h` をそのまま CSS に出さないと崩れる。

解: REST API + classify-and-fetch-assets.py が作る artifact から、機械的に SCSS rule を生成。
agent は生成された rules をコピーするだけで「Figma 通りの絶対座標 layout」が組める。

注意 (v0.8.0): このスクリプトは **非繰り返しの固定装飾 / ヘッダー専用**。
繰り返し (注文リスト / カード一覧 等) は detect-repeats.py + @for で実装すること。
繰り返しまで絶対座標 div で焼くと P30 pixel-chasing-causes-hardcode に陥る。

Usage:
  set -a && source .env && set +a
  python3 scripts/generate-absolute-layout.py <screen_node_id> [<class_prefix>]
  # 例: python3 scripts/generate-absolute-layout.py 14:3 dash
  # v0.8.0 F38: env が読めない時:
  python3 scripts/generate-absolute-layout.py 14:3 dash --token figd_xxx --file-key KEY

出力:
  - `./.figma-build/generated-css/<screen>.scss` — そのまま SCSS に貼れる class 群
  - `./.figma-build/generated-css/<screen>.html-fragment.html` — 対応する HTML 骨組み
"""
import argparse
import json
import os
import sys
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.figma-build' / 'generated-css'
OUT.mkdir(parents=True, exist_ok=True)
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

# Node types に対する命名 prefix
TYPE_PREFIX = {
    'TEXT': 'txt',
    'RECTANGLE': 'rect',
    'ELLIPSE': 'ellipse',
    'VECTOR': 'vec',
    'FRAME': 'frame',
    'GROUP': 'group',
    'INSTANCE': 'inst',
    'LINE': 'line',
    'BOOLEAN_OPERATION': 'bool',
}


def http_get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS)) as r:
        return r.read()


def slug(name, fallback):
    if not name:
        return fallback
    s = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    return s or fallback


def has_image_fill(node):
    return any((f.get('type') == 'IMAGE' and f.get('imageRef'))
               for f in (node.get('fills') or []))


def is_renderable(node):
    """画面に visible な node かどうか。Skip すべき構造的 node を除外。"""
    t = node.get('type')
    if t in {'CANVAS', 'COMPONENT', 'COMPONENT_SET'}:
        return False
    if node.get('visible') is False:
        return False
    return True


def walk(node, screen_origin, parent_path, out):
    if not is_renderable(node):
        return
    box = node.get('absoluteBoundingBox') or {}
    if not box:
        for c in (node.get('children') or []):
            walk(c, screen_origin, parent_path, out)
        return
    ox, oy = screen_origin
    name = node.get('name', '')
    t = node.get('type', 'NODE')
    cls = f"{TYPE_PREFIX.get(t, 'node')}-{slug(name, node['id'].replace(':', '-'))}-{node['id'].replace(':', '-')}"

    entry = {
        'node_id': node['id'],
        'name': name,
        'type': t,
        'class': cls,
        'rel_x': round(box.get('x', 0) - ox, 2),
        'rel_y': round(box.get('y', 0) - oy, 2),
        'w': round(box.get('width', 0), 2),
        'h': round(box.get('height', 0), 2),
        'z_index': len(out),  # v0.7.3 F34: Figma children 順 = z-index (低→高)
        'children': [],
    }

    # Transform (rotation)
    rt = node.get('relativeTransform')
    if rt:
        # 2x3 matrix: [[a,c,e],[b,d,f]] → CSS transform
        a, c, e = rt[0]
        b, d, f = rt[1]
        # Detect rotation angle (assuming uniform scale)
        import math
        angle_deg = math.degrees(math.atan2(b, a))
        if abs(angle_deg) > 0.1:
            entry['rotation_deg'] = round(angle_deg, 2)

    # Classification (re-use of F31 logic)
    if has_image_fill(node):
        entry['asset_kind'] = 'png'
    elif t in {'ELLIPSE', 'VECTOR', 'LINE', 'STAR', 'REGULAR_POLYGON', 'BOOLEAN_OPERATION'}:
        entry['asset_kind'] = 'svg'

    out.append(entry)
    for c in (node.get('children') or []):
        walk(c, screen_origin, parent_path + [cls], out)


def _pct(v, base):
    return f'{round(v / base * 100, 3)}%' if base else '0%'


def emit_scss(entries, screen_class, mode='fixed', frame_w=414, frame_h=896, clips=True):
    """mode='fixed': 固定 px (画面最背面の固定装飾専用)。
       mode='percent' (v0.8.4 P44): 繰り返し 1 単位の内部用。基準 frame に対する
       % + aspect-ratio で出力 → grid セル幅に比例して構図ごと流動する。"""
    lines = []
    lines.append(f'// auto-generated from Figma — do not edit by hand')
    lines.append(f'// Run: python3 scripts/generate-absolute-layout.py <node-id> [prefix] --mode {mode}')
    lines.append('')
    lines.append(f'.{screen_class} {{')
    lines.append('  position: relative;')
    if mode == 'percent':
        # P44: 単位の外枠は幅 100% + 基準比保持。グリッドセル幅に追従。
        lines.append('  width: 100%;')
        lines.append(f'  aspect-ratio: {frame_w} / {frame_h};   // 基準比を保持 (固定 px にしない)')
    else:
        lines.append(f'  width: {frame_w}px;        // override if Figma frame is different')
        lines.append(f'  height: {frame_h}px;')
    lines.append(f'  overflow: {"hidden" if clips else "visible"};    // Frame.clipsContent')
    lines.append('}')
    lines.append('')
    for e in entries:
        lines.append(f'.{screen_class} .{e["class"]} {{')
        lines.append(f'  position: absolute;')
        if mode == 'percent':
            lines.append(f'  left: {_pct(e["rel_x"], frame_w)};')
            lines.append(f'  top: {_pct(e["rel_y"], frame_h)};')
            lines.append(f'  width: {_pct(e["w"], frame_w)};')
            # 高さは幅比で追従させ図形比を維持 (正方形/写真が機種幅で歪まない)
            ar = round(e["w"] / e["h"], 4) if e.get("h") else 1
            lines.append(f'  aspect-ratio: {ar} / 1;')
            lines.append(f'  height: auto;')
        else:
            lines.append(f'  left: {e["rel_x"]}px;')
            lines.append(f'  top: {e["rel_y"]}px;')
            lines.append(f'  width: {e["w"]}px;')
            lines.append(f'  height: {e["h"]}px;')
        if e.get('rotation_deg'):
            lines.append(f'  transform: rotate({e["rotation_deg"]}deg);')
        # v0.7.3 F34: Figma children 順を z-index に反映 (装飾 ring が bike の手前に来る等)
        lines.append(f'  z-index: {e["z_index"]};')
        if e.get('asset_kind') == 'png':
            lines.append(f'  /* asset_kind: png → use <img src="/assets/...png"> */')
        elif e.get('asset_kind') == 'svg':
            lines.append(f'  /* asset_kind: svg → use <img src="/icons/...svg"> */')
        lines.append('}')
        lines.append('')
    return '\n'.join(lines)


def emit_html(entries, screen_class):
    lines = [f'<!-- auto-generated HTML 骨組み — agent はここから text content / src を埋める -->']
    lines.append(f'<div class="{screen_class}">')
    for e in entries:
        tag = 'img' if e.get('asset_kind') else 'div'
        comment = e['name'] or e['type']
        if e.get('asset_kind') == 'png':
            lines.append(f'  <img class="{e["class"]}" src="/assets/__FILL__.png" alt="" /> <!-- {comment} -->')
        elif e.get('asset_kind') == 'svg':
            lines.append(f'  <img class="{e["class"]}" src="/icons/__FILL__.svg" alt="" /> <!-- {comment} -->')
        elif e['type'] == 'TEXT':
            lines.append(f'  <span class="{e["class"]}">__TEXT__</span> <!-- {comment} -->')
        else:
            lines.append(f'  <div class="{e["class"]}"></div> <!-- {comment} ({e["type"]}) -->')
    lines.append('</div>')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description='Generate absolute-position SCSS for fixed decoration only')
    ap.add_argument('screen', help='screen node id')
    ap.add_argument('class_prefix', nargs='?', default=None, help='CSS class prefix')
    ap.add_argument('--token', default=None, help='Figma PAT (env fallback, F38)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback, F38)')
    ap.add_argument('--mode', choices=['fixed', 'percent'], default='fixed',
                    help='fixed=固定装飾専用 / percent=繰り返し1単位の内部 (P44 流動化)')
    args = ap.parse_args()

    token, file_key = resolve_env(args)
    global HEADERS, FILE_KEY
    HEADERS = {'X-Figma-Token': token}
    FILE_KEY = file_key
    screen_id = args.screen
    class_prefix = args.class_prefix or slug(f'screen-{screen_id}', 'screen')

    url = f'https://api.figma.com/v1/files/{FILE_KEY}/nodes?ids={screen_id}&depth=10'
    print(f'GET {url}')
    data = json.loads(http_get(url))
    node_entry = data['nodes'].get(screen_id)
    if not node_entry:
        print(f'! {screen_id} not found')
        sys.exit(1)
    doc = node_entry['document']
    box = doc.get('absoluteBoundingBox') or {}
    origin = (box.get('x', 0), box.get('y', 0))
    frame_w = round(box.get('width', 414))
    frame_h = round(box.get('height', 896))
    clips = doc.get('clipsContent', True)

    entries = []
    for c in (doc.get('children') or []):
        walk(c, origin, [], entries)

    scss = emit_scss(entries, class_prefix, mode=args.mode,
                     frame_w=frame_w, frame_h=frame_h, clips=clips)
    html = emit_html(entries, class_prefix)

    (OUT / f'{class_prefix}.scss').write_text(scss)
    (OUT / f'{class_prefix}.html-fragment.html').write_text(html)

    print(f'  {len(entries)} renderable nodes')
    print(f'  -> {OUT / f"{class_prefix}.scss"}')
    print(f'  -> {OUT / f"{class_prefix}.html-fragment.html"}')
    print()
    print('Agent はこの SCSS を component.scss に貼り、HTML 骨組みの __TEXT__ / __FILL__ を埋めるだけで')
    print('Figma 通りの絶対座標 layout が完成する。')


if __name__ == '__main__':
    main()
