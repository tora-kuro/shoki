# Phase 5-A: 画面実装の pre-flight artifact 出力（手順 0 〜 1.8）

> SKILL.md の Phase ナビゲーション表から参照される詳細手順。
> 必須 enforcement (artifact 義務 / ユーザー承認ゲート) は SKILL.md 本文を参照。

**1 画面ずつ** 処理する。並列実行禁止（コンテキストとスクショが混ざる）。

---

## 画像 asset 取得のフォールバック

個別 image fill が `mcp__figma__get_design_context` 経由で取れない場合（`<image>` が `data:image/svg` placeholder のまま等）:

- **(a) Frame 全体スクショを下絵として使う**: `mcp__figma__get_screenshot` で frame ごと PNG を取得し、レイアウト構築用の背景画像として一時的に敷く。実装側は前景要素だけ HTML/CSS で組み、テクスチャ的な部分は背景画像で逃がす（後で個別 asset を差し替え）
- **(b) Figma REST API + PAT**: ユーザに Personal Access Token を発行してもらい `GET https://api.figma.com/v1/files/:fileKey/images` および `GET /v1/images/:fileKey?ids=:nodeId&format=png` で個別画像 URL を取得 → `curl` で `./.figma-build/assets/` に保存。PAT は `.env` に置き、commit しない

---

## 手順 0: state 列挙【必須・スキップ禁止・artifact 出力 + 承認ゲート】

`./.figma-build/states/<screen>.json` に画面 state を列挙する。

- スキーマ: `[{state, source_node_id, route_or_prop, default: bool}]`
- 1 件以上必須。state が無いと判断した場合も `"default"` 行を 1 件必ず記録する
- Figma の Variants / Component Set / Interactive states を `get_metadata` で確認
- ユーザー承認を得るまで手順 1 へ進むことを禁止
- **非対話実行時**: SKILL.md 本文 必須 enforcement **16 番 (非対話承認ゲート代替)**
  に従う。承認者がいないため停止せず、`states/<screen>.json` 出力 + 判断根拠を
  完了報告に明記 + `.figma-build/decisions.md` への記録の 3 点をもって
  本ゲート通過とみなす (記述は SKILL.md に一元化、ここでは再記述しない)。

---

## 手順 1: design_context 取得

`mcp__figma__get_design_context` で対象画面取得。

---

## 手順 1.5: visible-asset の **type 機械分類 + 自動取得**【必須】（v0.7.1 F30/F31）

**根本問題**: agent が node の `type` を見ずに素朴に PNG renderer で全部取ると、`ELLIPSE` / `VECTOR` 等の **装飾 ring / icon** が **bbox の中身だけ** で返り、内側透過と外側 clip が失われて形が崩れる (例: ring が半円になる)。

**解**: REST API の `type` を機械的に判定して **写真は PNG / 装飾は SVG** に自動振り分け。Skill 同梱の `scripts/classify-and-fetch-assets.py` を実行する:

```bash
set -a && source .env && set +a
python3 scripts/classify-and-fetch-assets.py <screen_node_id>[,<screen_node_id>...]
```

この script は:
- 全 node を `type` + `fills` で walk して機械的に分類 (v0.8.1 U12)
  - `IMAGE` / GRADIENT fill 持ち → **PNG renderer** (`/v1/images?format=png&scale=2`)
  - `ELLIPSE` / `VECTOR` / `LINE` / `STAR` / `REGULAR_POLYGON` / `BOOLEAN_OPERATION` → **SVG export** (`/v1/images?format=svg`)
  - `RECTANGLE` で **SOLID 単色 fill のみ** → 単色背景なので **skip** (CSS background-color で表現)
  - `RECTANGLE` で **GRADIENT / IMAGE fill** → 背景画像として PNG 化
  - `RECTANGLE` で **stroke のみ** → icon-rectangle として SVG
- 各 node の `absoluteBoundingBox` から **親 Frame 相対座標** (rel_x / rel_y / w / h) を計算
- 結果を `.figma-build/asset-classified.json` に出力 + `public/{assets,icons}/` に download

### v0.8.1 U12 (P38): 画面最背面の装飾レイヤーを取りこぼさない【必須】

旧 script は「full-size = ただの背景色だからスキップ」というヒューリスティックを
持っていた。これだと **Detail 背景の斜め装飾 Vector** (画面いっぱいの斜線 / blob /
テクスチャ) が「背景だからスキップ」され、App で平坦な単色背景になる失敗が起きた。

v0.8.1 で **背景か装飾かを node の大きさではなく `fill type` で機械判定** するよう
修正済み:

- `RECTANGLE` で **SOLID 単色のみ** → 真の単色背景。CSS `background-color` で表現、asset 不要
- `RECTANGLE` で **GRADIENT / IMAGE fill** → 背景画像として PNG 化 (skip しない)
- **`VECTOR` / `BOOLEAN_OPERATION` (斜めパターン / blob / テクスチャ) は full-size でも
  装飾として SVG export** (スキップ禁止)

「画面最背面の装飾レイヤー (斜線 / blob / テクスチャ) を取りこぼさない」。
script 検出が個別に漏れた場合は手動で `asset-classified.json` に追記し、最背面 SVG を
`z-index` 最下層 (`position:absolute; inset:0; z-index:0`) で敷くこと。
**`FIGMA_TOKEN` 失効で script 自体が全滅した場合は、下記
「token dead 時の正式 fallback 手順」が正規の代替フロー** (個別の手動追記とは別物)。

### v0.8.2 U15 (P41): token dead 時の正式 fallback 手順【正規の代替フロー】

`FIGMA_TOKEN` が 403 で失効すると、`classify-and-fetch-assets.py` を含む
**REST 系 Python script は全滅** する (Phase 1 の token-dead 判定参照)。
従来 Skill は「分類が漏れたら手動追記可」止まりだったが、これは **最終手段の手動追記**
であって正規フローではなかった。v0.8.2 で **MCP-only 経路を正規の代替フローに格上げ**
する。token-dead と判定したら以下 4 ステップを正規手順として実行する:

1. **token-dead 判定**: Phase 0 / Phase 1 で
   `curl -s -o /dev/null -w "%{http_code}" -H "X-Figma-Token: $FIGMA_TOKEN" https://api.figma.com/v1/me`
   が **403** → token-dead 確定 (REST script は CLI fallback でも復旧不能)
2. **asset download は MCP 経由**: `mcp__figma__get_design_context` が返す
   **token-free な asset URL** (Figma CDN の署名付き URL 等) を curl で取得:
   ```bash
   curl -s -o public/assets/<name>.png "<token-free-url-from-get_design_context>"
   curl -s -o public/icons/<name>.svg  "<token-free-url-from-get_design_context>"
   ```
3. **fill type は MCP の metadata から人手分類**: `mcp__figma__get_metadata` の
   各 node の `type` + `fills` を見て、**v0.8.1 U12 の fill-type 分類ロジックを人手適用**
   (script と同一基準、ロジックを変えない):
   - `RECTANGLE` で **SOLID 単色 fill のみ** → 単色背景なので **skip** (CSS background-color)
   - `RECTANGLE` で **GRADIENT / IMAGE fill** → 背景画像として **PNG** download
   - `IMAGE` fill 持ち node → **PNG** download
   - `VECTOR` / `BOOLEAN_OPERATION` / `ELLIPSE` / `LINE` / `STAR` /
     `REGULAR_POLYGON` → full-size でも装飾として **SVG** download
4. **`.figma-build/asset-classified.json` を手動構築**: 上記で決めた
   `node_id / name / type / classification (png|svg|skip) / rel_x / rel_y / w / h / src`
   を手で書き起こす。これを **「正規の代替フロー」** とみなす
   (「最終手段の手動追記」からの格上げ)。`decisions.md` に
   「token-dead のため MCP-only fallback で asset 取得・分類」を記録

> **F38 との区別 (混同禁止)**: F38 の `--token` / `--file-key` CLI fallback は
> 「**token は有効だが** sandbox で `.env` が読めない」ケース用 (REST 経路はそのまま使える)。
> token-dead は「**token そのものが 403**」で REST 経路が CLI fallback でも死ぬケース →
> 上記 MCP-only 4 ステップが唯一の正規フロー。両者を混同しないこと。

### v0.8.6 P46: token-dead でも実アイコン必須・glyph 代替禁止【必須】

`get_design_context` のレスポンス冒頭に列挙される asset 定数
(`const imgX = "https://www.figma.com/api/mcp/asset/<uuid>"`) は
**Figma の PAT が失効していても無関係に `curl` 可能**。サーバ保持 7 日間、
`HTTP 200` / `Content-Type: image/svg+xml` (ベクター) or `image/png` で返る。

```bash
curl -s -D - -o icon.svg "https://www.figma.com/api/mcp/asset/<uuid>" | grep -i 'HTTP/\|content-type'
# → HTTP/2 200 / content-type: image/svg+xml  (PAT 不要)
```

従って **token-dead は「アイコンが取れない」理由にならない**。
TabBar / info「i」/ list 等の**可視アイコンは必ず実 SVG を curl 取得して使う**。
**Unicode glyph (◷ ☰ ≣) / 絵文字 (🧾💳) / テキスト "i" での代替は禁止**
(背景装飾が無い file でも、アイコンは実物必須)。

- 色を active/inactive で変える必要があるアイコン (TabBar 等) は
  `<img>` でなく **CSS mask** で実装し色を `currentColor` 追従させる:
  ```scss
  .icon {
    width: 24px; height: 24px;
    background-color: currentColor;             // 親の color を継承
    -webkit-mask: url(/icons/x.svg) center / contain no-repeat;
    mask: url(/icons/x.svg) center / contain no-repeat;
  }
  .active { color: #007aff; }  // ← これだけで実アイコンが青に
  ```
- DL 先は `public/icons/` (Phase 0 最小スキーマ 5 点目: angular.json の
  public asset glob が無いと 404。必ず設定)
- **「取得不能」と decisions に書く前に必ず 1 本 curl して HTTP/Content-Type
  を確認**。未検証の不能宣言 (例:「MCP CDN は uncurlable」) を禁止。
  1 度でも 200 が返るなら全アイコンを実物で取得する

---

### 出力された artifact (`.figma-build/asset-classified.json`)

```json
{
  "fileKey": "...",
  "assets": [
    { "node_id": "5:33", "name": "Ellipse 9", "type": "ELLIPSE",
      "classification": "svg", "rel_x": 274, "rel_y": 72, "w": 111, "h": 111,
      "src": "/icons/ellipse-9-5-33.svg" },
    { "node_id": "18:389", "name": "Burger Isometric 2", "type": "RECTANGLE",
      "classification": "png", "rel_x": 250, "rel_y": 202, "w": 144, "h": 144,
      "src": "/assets/abc12345.png" }
  ]
}
```

### 実装側で守るルール（v0.7.1 F30）

`<img>` 配置は `asset-classified.json` の `rel_x / rel_y / w / h` を **そのまま `position: absolute` で使う**:

```scss
.ring--yellow {
  position: absolute;
  left: 274px;   // rel_x from asset-classified.json
  top: 72px;     // rel_y
  width: 111px;  // w
  height: 111px; // h
}
```

「Figma の絶対座標を gap / flex で素朴に並べる」は禁止。画像が text に被ったり card からはみ出たりする原因。

### fallback 優先順位（v0.5.3 F18、再掲）

`classify-and-fetch-assets.py` が使えない環境では手動で:
1. **`/v1/images/:key?ids=:nodeId&format=png`** (renderer、写真 / illustration)
2. **`/v1/images/:key?ids=:nodeId&format=svg`** (装飾 / icon、ELLIPSE / VECTOR)
3. `/v1/files/:key/images` (元 asset、最終手段、JPG/RGB 注意)

**`/v1/files/:key/images` の落とし穴**: アップロードされた **元画像のまま** 返るため、Figma 上で透明背景に見えていても **不透明な緑/白背景 PNG** が返ることがある。

「screenshot に見えているから OK」で実装することを禁止。`asset-classified.json` の `classification` が `null` (= 分類不能) のものはユーザー確認。

---

## 手順 1.53: 絶対座標 SCSS の機械生成【必須】（v0.7.2 F33）

`layoutMode: NONE` の Frame 内の child を **agent が手で「flex / gap でおおよそ並べる」のは禁止**。
画像が text に被ったり card からはみ出して見切れる原因。

Skill 同梱の `scripts/generate-absolute-layout.py` を実行し、SCSS rule と HTML 骨組みを **機械的に生成**する:

```bash
set -a && source .env && set +a
python3 scripts/generate-absolute-layout.py <screen_node_id> [<class_prefix>]
# 例: python3 scripts/generate-absolute-layout.py 14:3 dash
```

出力 (`.figma-build/generated-css/<prefix>.scss`):

```scss
.dash {
  position: relative;
  width: 414px;
  height: 896px;
  overflow: hidden;
}
.dash .rect-hot-dog-isometric-3-18-644 {
  position: absolute;
  left: 231px;
  top: 369px;
  width: 199px;
  height: 199px;
  /* asset_kind: png → use <img src="/assets/...png"> */
}
.dash .rect-fries-front-2-18-645 {
  position: absolute;
  left: 249px;
  top: 782px;
  width: 197px;
  height: 197px;
  transform: rotate(15.56deg);
  /* asset_kind: png → use <img src="/assets/...png"> */
}
/* ... 他全 node 同様 ... */
```

対応する HTML 骨組み (`.figma-build/generated-css/<prefix>.html-fragment.html`) も生成される。agent はこれを `component.scss` に貼り、`__TEXT__` / `__FILL__` を埋めるだけで Figma 通りの絶対座標 layout が完成する。

**「rel_x/y/w/h を素朴に flex で並べる」は禁止 (P26 / P28)**。常に generate-absolute-layout.py の出力を信用すること。

---

## 手順 1.55: 全 image を renderer 経由で再取得【必須】（v0.5.4 F19）

素朴な実装で「`/v1/files/:key/images` の元 asset」を使うと、Banner illustration だけでなく **全 image**（Top Categories の 4 円、Place Card のレストラン写真、food card の食事写真）も緑背景や白背景が混じる可能性がある。

- 手順 1.5 で乖離検出 → **全 image を renderer 経由で取り直す**（`/v1/images?ids=all_node_ids&format=png&scale=2`）
- 同梱 `scripts/refetch-as-rendered.py` を `set -a && source .env && set +a && python3 scripts/refetch-as-rendered.py` で実行
- `assets-manifest.json` の全 image fill node を一括 renderer 経由で再取得し、`public/assets/<hash>.png` を上書き
- これは Banner の 1 image だけでなく **画面の全 image に適用** する必要がある（現実の Figma file は 12-20 image 持つことが多い）

---

## 手順 1.6: auto-layout 抽出【必須】（v0.7.1 F32: `clipsContent` 追加）

`./.figma-build/layouts/<screen>.json` に各 Frame の auto-layout 情報を出力。

- `layoutMode` / `primaryAxisAlignItems` / `counterAxisAlignItems` / `itemSpacing` / `paddingLeft|Right|Top|Bottom` を抽出
- **v0.7.1 F32: `clipsContent: bool` を追加抽出**
  - `clipsContent: true` → CSS `overflow: hidden` (子要素がはみ出さない)
  - `clipsContent: false` → CSS `overflow: visible` (Figma で意図的にはみ出させてる、例: card 右上に画像が飛び出す等)
- `layoutMode != NONE` の Frame は **CSS Flex / Grid で実装し、`position: absolute` を禁止**
- `layoutMode == NONE` の場合のみ絶対座標（`position: absolute`）を許可
- 「Figma の x/y/width/height を素朴にコピー」する実装を禁止

---

## 手順 1.65: transform / pattern 抽出【必須】（v0.5.1 F12）

各 image / vector node の **`relativeTransform`** と **背景 pattern レイヤー** を artifact に列挙する。

- `get_design_context` の Tailwind class に `-scale-y-100` / `rotate-180` / `-scale-x-100` / `skew-*` 等があれば取りこぼし注意（素朴な `<img>` だけだと反転されない）
- REST API `/v1/files/:key/nodes` から `relativeTransform`（2×3 matrix）を取得して `transform: matrix(a,b,c,d,e,f)` に変換
- 1 frame 内に **複数の image / vector layer（= 背景 pattern + 前景 object）が存在** する場合、CSS では `position: absolute` + `z-index` で重ねる。前景 object の `transform` も独立に適用
- 出力: `./.figma-build/transforms/<screen>.json` に `[{node_id, name, transform_matrix, flip_x: bool, flip_y: bool, rotation_deg, parent_role}]`
- 「`<img src>` を素朴に配置するだけ」を禁止

---

## 手順 1.67: overlapping elements 抽出【必須】（v0.5.3 F17）

Figma で **要素 A の bounding box が要素 B の bounding box と重なる**（z-index で前後関係を成す）ケースを artifact に列挙。

- 例: Slide Indicator（1:146 top 301 h 20）が Banner（1:139 top 191 h 142）の **内側下端** に重なる（Slide top 301 = Banner 内 y 110）
- 検出方法: 各画面の top-level node を bbox で総当たり比較。座標が重複する組を `[{front_node, back_node, axis, overlap_bbox}]` に列挙
- 出力: `./.figma-build/overlaps/<screen>.json`
- 実装側は `position: absolute` + `z-index` で重ねる。**平坦な flex/grid 配置にしない**

---

## 手順 1.7: icon SVG export【必須】（v0.5.0 F9）

Iconify CDN や汎用 icon library を使う代わりに、**Figma 内の original icon を SVG として export して使う**。Iconify は "雰囲気一致" 止まりで Figma の pixel-perfect 再現にならない。

- 対象: `mcp__figma__get_metadata` で `type: VECTOR / FRAME (icon-sized 16-32px)` を列挙
- `Figma REST API /v1/images/:fileKey?ids=...&format=svg` で SVG を一括取得
- `./public/icons/<descriptive-name>.svg` に保存し、命名は **画面・用途・形状** から（例: `bottomnav-home.svg`, `top-bell.svg`）
- 実装側は `<img src="/icons/...">` または `inline SVG` で配置
- 同梱 `scripts/export-figma-svgs.py` を雛形に使う

---

## 手順 1.8: 実装後 lint【必須】（v0.5.0 F7 / F8）

実装完了後、以下の lint を実行して「assets-manifest と実装の食い違い」「auto-layout の itemSpacing と CSS gap の食い違い」を検出する。

- `scripts/lint-asset-usage.py`: 実装内の `<img src="/assets/...">` と `assets-manifest.json` の `src` 値を突合（F7）
- `scripts/lint-gap-padding.py`: 実装の SCSS `gap: Npx` / `padding: Npx Mpx` と `layouts/<screen>.json` の `itemSpacing` / `padding*` を突合（F8）
- 不一致は警告として `./.figma-build/lint/<screen>.json` に出力し、ユーザー判断ゲートに渡す

---

## 手順 2-3: 画面実装

2. Phase 2 の共通コンポーネントを使って画面を実装
   - 新規 div の塊は禁止。必ず承認済の共通コンポーネントを使う
   - `tokens.json` 以外のスタイル値は禁止
3. dev server で表示できることを確認
