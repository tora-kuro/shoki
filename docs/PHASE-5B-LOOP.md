# Phase 5-B: スクショ比較ループ（最大 5 周）

> SKILL.md の Phase ナビゲーション表から参照される詳細手順。
> 必須 enforcement (artifact 義務 / mode 宣言ゲート) は SKILL.md 本文を参照。

---

## 手順 0: 比較モード宣言【必須】

`./.figma-build/loops/<screen>.md` 冒頭に YAML frontmatter で:

```yaml
---
mode: "overlay" | "real-asset"   # overlay=Figma スクショを下絵に重ねる方式 / real-asset=本物 asset で実装
threshold_pct: 2 | 5              # overlay=2, real-asset=5 が標準
layout_tolerance_px: 8
states_to_loop: [default, ...]    # 5-A 手順 0 の states.json から
viewports: [{name, w, h}, ...]    # 単一画面なら 1 件
mask_regions:                     # 【必須・OS chrome 除外】pixel diff 評価から除外する矩形領域
  - { name: "status-bar",     x: 0, y: 0,   w: 375, h: 44 }
  - { name: "home-indicator", x: 0, y: 778, w: 375, h: 34 }
  # デフォルトで Status Bar / Home Indicator は除外 (real-asset mode で App が描画しない領域)
---
```

モード未宣言でループに入ることを禁止。`pixelmatch-diff.js` は `--mask-regions <json-path>` フラグで除外領域を受け取り、該当 px を diff 計算から除外する。

---

## 各反復で実行する手順

```
1. mcp__figma__get_screenshot       → ./.figma-build/figma/{screen}.png
2. mcp__chrome-devtools__navigate_page → 対象画面の URL (各 state / viewport)
3. mcp__chrome-devtools__resize_page → 宣言した viewport
4. mcp__chrome-devtools__take_screenshot → ./.figma-build/app/{screen}.png
5. node scripts/pixelmatch-diff.js → diff%, ./.figma-build/diff/{screen}.png
6. Vision diff レポートを固定スキーマで出力 (下記)
7. 修正コードを書く
8. 上記を繰り返す
```

---

## 手順 6: Vision diff レポート 固定スキーマ【必須】

`./.figma-build/loops/<screen>__iter<N>.json` に下記スキーマ（v0.5.0 で `blend_mode_check` / `image_src_check` を追加、v0.5.1 で `transform_check` / `background_layer_check` を追加）:

```json
{
  "missing_in_app":      [{"figma_element": "", "figma_node_id": "", "expected_text_or_value": ""}],
  "extra_in_app":        [{"app_element": "", "reason_guess": ""}],
  "text_mismatch":       [{"figma_text": "", "app_text": "", "node_id": ""}],
  "number_mismatch":     [{"figma_value": "", "app_value": "", "context": ""}],
  "element_count_check": [{"group": "", "figma_n": 0, "app_n": 0}],
  "layout_mismatch":     [{"element": "", "axis": "", "delta_px": 0}],
  "order_mismatch":      [{"group": "", "figma_order": [], "app_order": []}],
  "interaction_mismatch":[{"element": "", "figma_kind": "", "app_kind": ""}],
  "blend_mode_check":    [{"element": "", "figma_blend": "", "app_blend": "", "image_visible": true}],
  "image_src_check":     [{"node_id": "", "figma_imageRef": "", "app_src": "", "match": "ok|wrong_asset|missing"}],
  "transform_check":     [{"node_id": "", "figma_transform": "", "app_transform": "", "kind": "flip|rotate|scale|skew"}],
  "background_layer_check": [{"node_id": "", "figma_role": "pattern|gradient|solid", "app_implemented": true}]
}
```

- **`missing_in_app` と `element_count_check` に diff が残る限り「合格」を宣言することを禁止**
- **`blend_mode_check` で `image_visible: false`（overlay で写真が暗くなる等）も合格不可**
- 「ぱっと見 OK」「だいたい合ってる」で済ませることを禁止

---

## 手順 7: per-component pixel diff【任意】（v0.5.0 F11）

画面全体の diff% だけでは「どのコンポーネントがズレているか」が局所化できない。共通コンポーネントごとに領域 crop して per-component diff を出す。

- 対象コンポ: Button / Banner / SearchInput / BottomNav / SectionTitle 等
- `scripts/per-component-diff.py` で各コンポの bbox を `assets-manifest` / `layouts.json` から取得 → PIL で Figma スクショと App スクショを同じ bbox で crop → pixelmatch
- 出力: `./.figma-build/diff/<screen>__<component>.png` + JSON サマリ
- 画面 diff 全体が 5% 以下でも、特定コンポの diff が 20% 等突出していたら局所修正の対象

---

## 停止条件（いずれかで終了）

**評価順序（同時成立時の優先度、上から先勝ち）**: 閾値到達 > 改善ゼロ > 同所 3 回 > 5 周到達

| 条件 | 判定 |
|---|---|
| 差分 ≦ 閾値（既定 2%） | 合格、次の画面へ |
| 直前の周より差分が改善しない（改善ゼロ） | 残差レポート出して人間に引き継ぎ |
| 同じ箇所を 3 回直しても解消しない | 同上 |
| 5 周到達 | 同上 |

**注**: 既定 2% は画像 asset を完全取得できている前提。asset が欠落／差し替え未完了の場合は **閾値を 5% に緩める** か、ピクセル差ではなく **レイアウト一致（要素位置誤差 ≦ 8px）** で評価する。

最後の 1〜2px 詰めは人間に渡す。AI が無限に粘るより速い。

---

## Figma PNG の前処理（gAMA chunk 対策）

Figma が返す PNG は `gAMA` chunk を含んでおり、Chrome 等の描画と微妙にガンマが噛み合わず偽差分の原因になる。比較前に正規化する:

```python
# scripts/normalize-png.py 相当
from PIL import Image
img = Image.open('figma.png').convert('RGB')
img.save('figma.png', 'PNG', icc_profile=None, optimize=True)
```

または `pixelmatch` 呼び出し時に `--threshold 0.2` を許容する（同梱スクリプトは既定 0.1）。

---

## 複数 viewport 戦略

mobile (375×667) + desktop (1440×900) など複数 viewport が要求される場合:

- 5-B のループは **viewport ごとに独立反復**。`./.figma-build/{figma,app,diff}/<screen>__<viewport>.png` で保存先を分離
- 共通コンポーネントの修正は両 viewport に影響するので、片側合格しても他方を再評価する
- 全 viewport 合格で初めて当該画面を「合格」とする

成果物: 画面実装、`./.figma-build/diff/{screen}.png`（差分ヒートマップ）、改善ログ
