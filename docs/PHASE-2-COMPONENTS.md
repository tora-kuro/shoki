# Phase 2: 繰り返し検出 + データモデル抽出 + 共通コンポーネント抽出

> SKILL.md の Phase ナビゲーション表から参照される詳細手順。
> 必須 enforcement (artifact 出力 / ユーザー承認ゲート) は SKILL.md 本文を参照。
>
> **v0.8.0 divergence rewrite**: 旧 Phase 2 は「2 軸分類」だけだった。pixel 一致を
> 追い続けた結果、繰り返し (注文 3 件 等) を **固定 div で焼く** 失敗が再発した
> (LEDGER P30)。Phase 2 の主軸を **繰り返し検出 + データモデル抽出** に転換する。

---

## このフェーズのゴール

「Figma の見た目を 1:1 で写経する」ではなく、**実運用アプリの骨格を抽出する**:

1. 画面内で繰り返す構造 → **1 component + データ配列 + `@for`**
2. 繰り返し単位の差分 → **データモデル (`interface`) + mock データ**
3. **繰り返しが無い単一画面 (detail 等) も表示データを model/mock に分離** (U9/P35)
4. 複数画面で共有される状態 (cart 件数 等) → **shared signal store** (U10/P36、Phase 3 で実装)
5. 固定の装飾 / ヘッダーだけ → 絶対座標 OK (繰り返しの 1 単位の内部も絶対座標、U13/P39)
6. 視覚軸 × 挙動軸の component 分類 (再利用判断)

**繰り返しを固定 div で焼くと「カンプの dump」であってアプリではない** (P30)。
「Noodles / Fruits Salad / Curry の 3 個の div」ではなく
「`OrderItem` 1 個 + `orders: OrderItem[]` 3 件 + `@for`」が正。5 件注文なら 5 件出る構造。

---

## 標準フロー (全手順 artifact + 承認ゲート)

### 手順 0: 全画面コンテキスト取得

全画面に対し `mcp__figma__get_design_context` + `mcp__figma__get_metadata` を並列実行。
出力を `.figma-build/figma/<screen>.context.json` に保存 (artifact)。

### 手順 1【新・必須】繰り返しパターン検出

同梱スクリプトを実行する (内的判断で済ませない、P31 防止):

```bash
set -a && source .env && set +a
python3 scripts/detect-repeats.py <screen_id>[,<screen_id>...]
# env が sandbox で読めない時 (F38):
python3 scripts/detect-repeats.py 4:28 --token "$FIGMA_TOKEN" --file-key "$FIGMA_FILE_KEY"
```

検出ヒューリスティック (スクリプトが機械実行、厳密でなくてよい):
- name 連番パターン (`Group 10/11/12`, `Rectangle 17/18/19`)
- 兄弟 node の **子 type 構成 (構造ハッシュ) が一致**
- bbox が **等間隔** に並ぶ (y / x の等差)

出力 `.figma-build/repeats.json`:
```json
{ "repeats": [
  { "screen": "4:28", "container": "<parent_id>", "container_name": "Order List",
    "instances": ["4:73-grp","4:77-grp","4:78-grp"], "count": 3,
    "detected_by": "struct+spacing",
    "varying_fields": ["title","price","image","desc"],
    "suggested_component": "OrderItem",
    "suggested_model": { "id":"string", "title":"string", "price":"string",
                         "image":"string", "desc":"string", "qty":"number" } }
]}
```

**「繰り返しは無い」と判断した画面も `repeats: []` を明示記録** (内的スキップ封じ、P1/P31)。
スクリプト検出が漏らした繰り返し (例: 視覚的に明らかなのに未検出) は手動で
`repeats.json` に追記してよい。逆に誤検出 (装飾の連番等) は承認ゲートで除外。

### 手順 2【新・必須】データモデル抽出

各繰り返し単位の **差分 = データフィールド**。
例: Cart 画面の Noodles / Fruits Salad / Curry を見比べて差分を取る:

| 単位 | title | desc | price | image | qty |
|---|---|---|---|---|---|
| 1 | Noodles | Spicy noodles... | $12.5 | noodles.png | 2 |
| 2 | Fruits Salad | Fresh fruits... | $8.0 | salad.png | 1 |
| 3 | Curry | Chicken curry... | $14.0 | curry.png | 1 |

→ 下記 2 ファイルを生成 (将来 API 差し替え可能にするため model と mock を分離):

`src/app/<feature>/models/<name>.model.ts`:
```ts
export interface OrderItem {
  id: string;
  title: string;
  desc: string;
  price: string;   // Figma 本家表記をそのまま (例: '$12.5')
  image: string;
  qty: number;
}
```

`src/app/<feature>/models/<name>.mock.ts`:
```ts
import { OrderItem } from './order-item.model';
// Figma 本家の値を機械的にコピー (意訳 / マジックナンバー禁止 — P22)
export const MOCK_ORDERS: OrderItem[] = [
  { id: 'noodles', title: 'Noodles',      desc: 'Spicy noodles...', price: '$12.5', image: '/assets/noodles.png', qty: 2 },
  { id: 'salad',   title: 'Fruits Salad', desc: 'Fresh fruits...',  price: '$8.0',  image: '/assets/salad.png',   qty: 1 },
  { id: 'curry',   title: 'Curry',        desc: 'Chicken curry...', price: '$14.0', image: '/assets/curry.png',   qty: 1 },
];
```

artifact: 抽出した model 表を `.figma-build/models/<name>.md` にも残す (承認ゲート用)。
model / mock を分離する理由: 将来 mock を HTTP service / store に差し替える時に
component と model 定義を触らずに済む (P32 防止)。

### 手順 2.5【新・必須・U9】単一画面も model/mock 分離 (P35 防止)

**`repeats: []` (繰り返し無し) でも、画面の表示データは必ず model/mock に分離する**。
「リストが無い = データ分離不要」という判断は **明示的に NG** とする (これは
v0.8.0 で detail 画面がテキストハードコードのまま放置された失敗の root cause)。

対象: detail / profile / single-product など **1 エンティティだけ表示する画面**。
表示する title / price / 説明 / 画像 URL / kcal / rating 等は **すべて**
`src/app/<feature>/models/<screen>.model.ts` (interface) +
`<screen>.mock.ts` (Figma 本家値) に分離する:

```ts
// dish-detail.model.ts
export interface Dish {
  id: string; title: string; desc: string;
  price: string; image: string; kcal: number; rating: string;
}
// dish-detail.mock.ts
import { Dish } from './dish-detail.model';
export const MOCK_DISH: Dish = {
  id: 'noodles', title: 'Noodles', desc: 'Spicy noodles...',
  price: '$12.5', image: '/assets/noodles.png', kcal: 320, rating: '4.8',
};
```

- component に `readonly title = 'Noodles'` のような **ベタ書きを禁止** (P32 と同型)
- 単一エンティティは `input<Dish>()` (Angular signal input) か signal で受ける。
  画面が `MOCK_DISH` を入れ替えるだけで別商品を表示できる構造にする
- artifact: 単一画面の model 表も `.figma-build/models/<screen>.md` に残す (承認ゲート用)

> **NG 例 (detail の失敗)**: `<h1>Noodles</h1> <span>$12.5</span> <p>Spicy...</p>`
> をテンプレに直書きし model/mock を作らなかった。将来 API 差し替え不可・テスト不可。

### 手順 3: 1 繰り返し単位 → 1 component

各 `repeats[]` エントリにつき component を 1 個作る (詳細実装は Phase 3):
- component は `input<Model>()` (Angular) / `props: Model` (React) を 1 つ受ける
- テキスト / 数値 / 画像を component にハードコードしない (Figma 本家の値は mock に入れる)
- 画面側が mock 配列を `@for (x of items(); track x.id)` (Angular) /
  `items.map(x => <Item key={x.id} {...x}/>)` (React) で描画

#### 手順 3.5【新・必須・U13】繰り返し 1 単位の内部は絶対座標で正確に (P39 防止)

v0.8.0 で「`generate-absolute-layout.py` は **非繰り返しのみ**」と書いたが、これは
**設計の穴**。繰り返しカード component の内部レイアウト
(特に「カードからはみ出す装飾画像」: dish 画像が card 左上から飛び出す等) が
ずれて見える原因になっていた。**ここで規約として訂正する**:

- 「繰り返しは `@for` で並べる」のは **外側 (リストコンテナ)** だけ
- **繰り返しの 1 単位 (カード component) の内部レイアウト** は
  `generate-absolute-layout.py` を **その 1 単位の node id に対して実行**して
  絶対座標を正確に取る (リスト全体の node ではなく、1 instance の node id):

```bash
set -a && source .env && set +a
# 繰り返し container 全体ではなく、1 instance の node id を渡す。
# 内部は必ず --mode percent (v0.8.4 P44): 固定 px でなく
# width:100% + aspect-ratio + child を基準幅に対する % で出力 →
# grid セル幅に比例して構図ごと流動し、機種幅差 (360〜430) に追従する。
python3 scripts/generate-absolute-layout.py <repeat_instance_node_id> orderitem --mode percent
```

- 出力 SCSS を **カード component の `.scss`** に貼り、`@for` で並べる外側は
  flex/grid のまま。内側は機械生成された **% + aspect-ratio** を信用する
  (固定 px で貼らない = P44。固定 px mode は画面最背面の固定装飾専用)
- 特に「カードからはみ出す装飾画像」(dish が card 左上から飛び出す / 右上に被る等)
  を Figma 座標通りに再現すること。`clipsContent: false` なら `overflow: visible`
- v0.8.0 で「generate-absolute-layout は非繰り返しのみ」と書いた全箇所を
  **「非繰り返し全体 + 繰り返しの 1 単位の内部」** に読み替える

### 手順 4: 非繰り返し要素の扱い

固定のヘッダー / 装飾 / 1 回しか出ない要素は従来通り:
- `layoutMode != NONE` → Flex/Grid
- `layoutMode == NONE` の固定装飾だけ `scripts/generate-absolute-layout.py` を適用
- **generate-absolute-layout.py を繰り返し container (リスト全体) に当てない**
  (P30 再発防止: リスト全体を 1 個の絶対座標 div 群で焼くのが NG)
- ただし **繰り返しの 1 単位 (カード) の内部** には手順 3.5 の通り
  `generate-absolute-layout.py` を **その 1 instance の node id に対して**
  適用してよい (P39 防止)。「リスト全体に当てない」と「1 カードの内部に当てる」は
  両立する — 適用対象 node が container か instance かで区別する

### 手順 5: 視覚軸 × 挙動軸の 2 軸分類 (再利用判断)

繰り返し component も固定 component も、下記 2 軸で `components.json` に分類:
- **視覚軸**: Button / Input / Card / Pill / Chip / Header / Footer / ListRow / OrderItem 等
- **挙動軸**: `static` / `toggle` / `dropdown` / `modal` / `accordion` / `tab` / `form-control` / `link`

判定経路 (上から順に試し、fail なら次へ):
1. `mcp__figma__get_metadata` の `componentSet` / `variantProperties` / `interactions`
2. REST API `/v1/files/:key/components` と `/component_sets` (PAT がある時)
3. instance 経由の代替経路 (Community duplicate で 1,2 が 0 件の時):
   - 各 instance の `componentId` を取得 → 元 file から逆引き (3-hop でも可)
   - node ID の `I` prefix (`I1:105;8:14174`) は instance、`;` 以降が source component id
4. すべて fail → `unknown` と記録し承認ゲートで質問

共通化閾値:
- 3 画面以上で出現 → `src/app/shared/ui/`
- 2 画面以下 → page-local (`src/app/<feature>/components/`)
- 後から 3 画面目に出たら昇格

### 手順 5.5【新・必須・U10】画面横断状態を shared store 候補として artifact 化 (P36 防止)

component 分類と並行して、**複数画面に登場する同一データ** を検出する:

- 例: cart 件数 badge が Home / Detail / Cart の 3 画面に出る、ユーザー名が
  Profile / Home のヘッダーに出る、選択中カテゴリが Home / List に効く
- これらは「画面ごとに mock を握る」のではなく **shared signal store 候補**。
  `.figma-build/shared-state.json` に列挙する:

```json
{ "shared_state": [
  { "name": "CartStore", "data": "order items + count",
    "appears_in": ["2:2 Home","2:7 Detail","4:28 Cart"],
    "store_path": "src/app/shared/state/cart.store.ts",
    "signals": ["items: signal<OrderItem[]>([])", "count: computed(() => items().length)"] }
]}
```

実装は Phase 3 規約 10 (shared signal store) で行う。Phase 2 では **検出 + artifact 化**
までが責務。「複数画面に登場する同一データ」を 1 件も見つけられなかった場合も
`shared_state: []` を明示記録 (内的スキップ封じ、P1 と同型)。

### 手順 6: ユーザー承認ゲート

下記を提示し合意を得るまで Phase 3 へ進まない:
- `repeats.json` (検出した繰り返し / count / suggested_component)
- 抽出した data model 一覧 (`.figma-build/models/*.md`) — **単一画面の model も含む (U9)**
- `shared-state.json` (画面横断状態の shared store 候補、U10)
- `components.json` (2 軸分類 + 共通/page-local 振り分け)

> **非対話実行時 (CI / blank-slate サブ単独)**: SKILL.md 本文 必須 enforcement
> **16 番 (非対話承認ゲート代替)** に従う。承認者がいないため停止せず、上記 artifact
> 出力 + 判断根拠を完了報告に明記 + `.figma-build/decisions.md` への記録の
> 3 点をもって本ゲート通過とみなす (記述は SKILL.md に一元化、ここでは再記述しない)。

成果物 (artifact path リストを完了報告に必須):
- `.figma-build/repeats.json`
- `.figma-build/models/<name>.md` (繰り返し単位 + 単一画面の表示データ両方)
- `src/app/<feature>/models/<name>.model.ts` + `.mock.ts` (繰り返し / 単一画面とも)
- `.figma-build/shared-state.json`
- `.figma-build/components.json`

---

## アンチパターン (Phase 2 固有)

- **繰り返しを固定 div で焼く** (P30) — 筆頭禁止。pixel 一致のための hardcode は禁止
- **繰り返しを検出せず全部手で並べる** (P31) — detect-repeats.py を必ず実行
- **データモデルを作らず component にテキスト直書き** (P32)
- **「リストが無いから model 分離不要」と単一画面をテキスト直書き** (P35 / U9) —
  detail / profile も model+mock 必須
- **画面横断状態を画面ごとに mock + リテラル埋め** (P36 / U10) — shared store 必須
- **繰り返しの 1 単位の内部を絶対座標で取らず手で並べる** (P39 / U13) —
  はみ出し装飾画像がずれる原因。1 instance node に generate-absolute-layout.py
- 見た目だけで component 分類 (P3) — 必ず挙動軸も判定

---

## 関連 Failure Pattern

- LEDGER.md `P30`: pixel-chasing-causes-hardcode (繰り返しを固定 div で焼く)
- LEDGER.md `P31`: repeats-not-detected (繰り返し検出をスキップ)
- LEDGER.md `P32`: no-data-model (model+mock を作らずハードコード)
- LEDGER.md `P35`: single-screen-no-model (単一画面の表示データをテキスト直書き)
- LEDGER.md `P36`: no-shared-state (画面横断状態を画面ごとに mock)
- LEDGER.md `P39`: repeat-unit-internal-coords-drift (繰り返し 1 単位の内部座標ずれ)
- LEDGER.md `P3`: shape-only component classification
- LEDGER.md `P10`: REST API 0 件 fallback path 欠如 (Community duplicate)
