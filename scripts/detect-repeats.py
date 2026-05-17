#!/usr/bin/env python3
"""v0.8.0 F40 enforcement: 画面内の「繰り返しパターン」を機械検出してデータモデルを提案する。

問題 (divergence): これまでの Skill は pixel 一致を success metric にしてきた結果、
Cart 画面の注文 3 件 (Noodles / Fruits Salad / Curry) を **3 個の固定 div** で焼く
方向に進化した。これは「デザインカンプの dump」であって実運用アプリではない。
本来は OrderItem コンポーネント 1 個 + orders: T[] 配列 + @for で「5 件なら 5 件出る」べき。

解: screen node tree の兄弟 node 群から
  - 構造が類似 (子の type 構成が同じ)
  - bbox が等間隔に並ぶ (y or x の等差)
  - name が連番パターン (Group 10/11/12, Rectangle 17/18/19 等)
のいずれか/組合せに合致する group を **繰り返し単位** として検出し、
1 繰り返し単位 → 1 component + データモデル (varying fields) を提案する。

検出ロジックは厳密でなくてよい (ヒューリスティック)。agent が承認ゲートで取捨選択する。

Usage:
  set -a && source .env && set +a
  python3 scripts/detect-repeats.py <screen_node_id>[,<screen_node_id>...]
  # env が sandbox で読めない時:
  python3 scripts/detect-repeats.py 4:28 --token figd_xxx --file-key KEY

出力:
  - `.figma-build/repeats.json`
    { "repeats": [
        { "screen", "container", "instances": [...], "count",
          "varying_fields": [...], "suggested_component", "suggested_model": {...} }
    ]}
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.figma-build' / 'repeats.json'


def resolve_env(args):
    """v0.8.0 F38: env が sandbox で読めない時の CLI fallback。
    os.environ.get(...) or args.token パターン。"""
    token = os.environ.get('FIGMA_TOKEN') or args.token
    file_key = os.environ.get('FIGMA_FILE_KEY') or args.file_key
    if not token or not file_key:
        print('! FIGMA_TOKEN / FIGMA_FILE_KEY が env にも --token/--file-key にも無い', file=sys.stderr)
        sys.exit(2)
    return token, file_key


def http_get(url, headers):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as r:
        return r.read()


def type_signature(node, depth=2):
    """子の type 構成を再帰的に signature 化 (構造ハッシュの簡易版)。"""
    t = node.get('type', '?')
    if depth <= 0:
        return t
    kids = node.get('children') or []
    if not kids:
        return t
    inner = ','.join(sorted(type_signature(c, depth - 1) for c in kids))
    return f'{t}[{inner}]'


def name_stem(name):
    """'Group 11' -> ('Group', 11) / 'Rectangle 17' -> ('Rectangle', 17) / それ以外 (name, None)。"""
    m = re.match(r'^(.*?)[ _-]?(\d+)\s*$', (name or '').strip())
    if m:
        return m.group(1).strip(), int(m.group(2))
    return (name or '').strip(), None


def collect_text_leaves(node, acc):
    """繰り返し単位内の TEXT / IMAGE-fill node を varying field 候補として収集。"""
    t = node.get('type')
    if t == 'TEXT':
        chars = node.get('characters', '')
        acc.append(('text', node.get('name') or 'text', chars))
    for f in (node.get('fills') or []):
        if f.get('type') == 'IMAGE':
            acc.append(('image', node.get('name') or 'image', None))
            break
    for c in (node.get('children') or []):
        collect_text_leaves(c, acc)


def looks_numeric(s):
    return bool(re.search(r'\d', s or '')) and bool(re.search(r'[\$€¥₹]|\d+[.,]\d|\bx?\d+\b', s or ''))


def infer_field_name(label, sample):
    """node 名 + サンプル値から TS フィールド名 / 型を推定 (ヒューリスティック)。"""
    base = re.sub(r'[^a-z0-9]+', ' ', (label or '').lower()).strip()
    base = re.sub(r'\b(text|label|copy|frame|group|rectangle)\b', '', base).strip()
    parts = base.split()
    if not parts:
        parts = ['field']
    camel = parts[0] + ''.join(p.capitalize() for p in parts[1:])
    if any(k in camel.lower() for k in ('price', 'amount', 'total', 'cost')):
        return camel or 'price', 'string'
    if any(k in camel.lower() for k in ('qty', 'quantity', 'count', 'num')):
        return camel or 'qty', 'number'
    if any(k in camel.lower() for k in ('image', 'img', 'photo', 'thumb', 'pic')):
        return camel or 'image', 'string'
    if sample is not None and looks_numeric(sample) and len(sample) <= 8:
        return camel or 'value', 'string'
    return camel or 'title', 'string'


def detect_in_container(container, screen_id):
    """1 つの親 node の直下 children から繰り返し group を検出。"""
    kids = [c for c in (container.get('children') or [])
            if c.get('visible') is not False]
    if len(kids) < 2:
        return None

    # --- signal 1: type signature が同一の連続群 ---
    sig_groups = {}
    for k in kids:
        sig_groups.setdefault(type_signature(k), []).append(k)

    # --- signal 2: name の stem 一致 + 連番 ---
    stem_groups = {}
    for k in kids:
        stem, num = name_stem(k.get('name'))
        if num is not None:
            stem_groups.setdefault(stem, []).append((num, k))

    candidates = []

    for sig, group in sig_groups.items():
        if len(group) >= 2:
            candidates.append(('struct', group))
    for stem, pairs in stem_groups.items():
        if len(pairs) >= 2:
            pairs.sort()
            candidates.append(('name', [p[1] for p in pairs]))

    best = None
    for kind, group in candidates:
        boxes = [g.get('absoluteBoundingBox') or {} for g in group]
        if any(not b for b in boxes):
            continue
        # bbox 等間隔チェック (y 優先、無ければ x)
        ys = sorted(b['y'] for b in boxes)
        xs = sorted(b['x'] for b in boxes)
        def even_spacing(vals):
            if len(vals) < 2:
                return False
            diffs = [round(vals[i + 1] - vals[i], 1) for i in range(len(vals) - 1)]
            if not diffs:
                return False
            avg = sum(diffs) / len(diffs)
            if avg <= 0:
                return False
            return all(abs(d - avg) <= max(6.0, avg * 0.25) for d in diffs)

        spaced = even_spacing(ys) or even_spacing(xs)
        score = len(group) + (3 if kind == 'struct' else 0) + (3 if spaced else 0)
        if best is None or score > best[0]:
            best = (score, kind, group, spaced)

    if best is None:
        return None
    score, kind, group, spaced = best
    if len(group) < 2:
        return None
    # struct でも name 連番でもなく spacing も無い → ノイズとして弾く
    if kind != 'struct' and not spaced:
        return None

    # --- varying fields 抽出: 各 instance の text/image leaf を集めて差分を取る ---
    per_instance = []
    for g in group:
        acc = []
        collect_text_leaves(g, acc)
        per_instance.append(acc)

    field_count = Counter()
    for acc in per_instance:
        for kind_l, name_l, _ in acc:
            field_count[(kind_l, name_l)] += 1

    n = len(group)
    varying = []
    model = {}
    seen_field_names = set()
    for (kind_l, name_l), cnt in field_count.most_common():
        # 各 instance に概ね 1 つずつ出る leaf = データフィールド候補
        if cnt < max(2, n - 1):
            continue
        samples = []
        for acc in per_instance:
            for k2, n2, v2 in acc:
                if (k2, n2) == (kind_l, name_l):
                    samples.append(v2)
                    break
        sample = next((s for s in samples if s), None)
        fname, ftype = infer_field_name(name_l if name_l not in ('text', 'image') else
                                        (sample or name_l), sample if kind_l == 'text' else None)
        if kind_l == 'image':
            fname, ftype = 'image' if 'image' not in seen_field_names else f'image{len(seen_field_names)}', 'string'
        # 値が全 instance で同一 = 固定装飾 (varying でない) → 除外
        non_null = [s for s in samples if s is not None]
        if kind_l == 'text' and non_null and len(set(non_null)) == 1:
            continue
        if fname in seen_field_names:
            fname = f'{fname}{len(seen_field_names)}'
        seen_field_names.add(fname)
        varying.append(fname)
        model[fname] = ftype

    # id は実運用 (@for track) で必須なので必ず足す
    model = {'id': 'string', **model}

    comp = guess_component_name(group, model)
    return {
        'screen': screen_id,
        'container': container.get('id'),
        'container_name': container.get('name'),
        'instances': [g['id'] for g in group],
        'count': n,
        'detected_by': kind + ('+spacing' if spaced else ''),
        'varying_fields': varying,
        'suggested_component': comp,
        'suggested_model': model,
    }


def guess_component_name(group, model):
    nm = (group[0].get('name') or '').strip()
    stem, _ = name_stem(nm)
    stem = re.sub(r'[^a-zA-Z0-9]', '', stem)
    if stem and stem.lower() not in ('group', 'rectangle', 'frame', 'instance'):
        base = stem[0].upper() + stem[1:]
        return base if base.endswith(('Item', 'Card', 'Row')) else base + 'Card'
    keys = set(model.keys())
    if {'price'} & keys or {'qty'} & keys:
        return 'OrderItem'
    if {'image'} & keys:
        return 'ListCard'
    return 'ListItem'


def walk_containers(node, screen_id, out, depth=0):
    """全 node を走査し、各 node を「繰り返しの親候補」として検査。"""
    if node.get('visible') is False:
        return
    res = detect_in_container(node, screen_id)
    if res:
        out.append(res)
        # 検出した親の中はそれ以上掘らない (instance 内の孫の連番を二重検出しない)
        return
    for c in (node.get('children') or []):
        walk_containers(c, screen_id, out, depth + 1)


def main():
    ap = argparse.ArgumentParser(description='Detect repeating node groups -> component + data model')
    ap.add_argument('screens', help='screen node id(s), comma-separated (env FIGMA_* or --token/--file-key)')
    ap.add_argument('--token', default=None, help='Figma PAT (env が読めない sandbox 用 fallback)')
    ap.add_argument('--file-key', default=None, help='Figma file key (env fallback)')
    args = ap.parse_args()

    token, file_key = resolve_env(args)
    headers = {'X-Figma-Token': token}
    screen_ids = [s.strip() for s in args.screens.split(',') if s.strip()]

    OUT.parent.mkdir(parents=True, exist_ok=True)

    ids_q = ','.join(screen_ids)
    url = f'https://api.figma.com/v1/files/{file_key}/nodes?ids={ids_q}&depth=20'
    print(f'GET /v1/files/.../nodes?ids={len(screen_ids)}')
    data = json.loads(http_get(url, headers))
    nodes = data.get('nodes', {})

    repeats = []
    for sid in screen_ids:
        entry = nodes.get(sid)
        if not entry:
            print(f'  ! skip {sid} (not found)')
            continue
        doc = entry['document']
        walk_containers(doc, sid, repeats)

    OUT.write_text(json.dumps({'fileKey': file_key, 'repeats': repeats},
                              indent=2, ensure_ascii=False))

    print(f'\n✓ {len(repeats)} repeat group(s) detected')
    for r in repeats:
        print(f'  [{r["screen"]}] {r["suggested_component"]}: '
              f'{r["count"]}x in {r["container_name"]} '
              f'(by {r["detected_by"]}) fields={r["varying_fields"]}')
    print(f'  manifest: {OUT}')
    print()
    print('次: agent は repeats.json を承認ゲートで提示し、各 group を')
    print('  1 component + interface <Model> + <name>.mock.ts に落とす (Phase 2 / docs/PHASE-2-COMPONENTS.md)。')
    print('  繰り返しを固定 div で焼くこと (P30 pixel-chasing-causes-hardcode) を禁止。')


if __name__ == '__main__':
    main()
