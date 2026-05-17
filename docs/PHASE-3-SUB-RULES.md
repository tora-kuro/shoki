# Phase 3: 共通コンポーネント実装 / サブ規約

> SKILL.md の Phase ナビゲーション表から参照される詳細手順。
> 必須 enforcement (artifact 義務 / HTML 予約属性禁止 等) は SKILL.md 本文を参照。
>
> **v0.8.0 divergence rewrite**: success metric は **実運用品質** (データ駆動 /
> 再利用 / 保守性 / interaction / a11y)。pixel 一致のための hardcode は禁止 (P30)。

**Code Connect の設定はここではしない（Phase 4 で実施）**。まずコードを動かす。

---

## 規約 0【最重要・B3】データ駆動で実装する (P30/P32 防止)

Phase 2 で抽出した繰り返し component は **必ず** 下記構造で実装する:

- component は `input<Model>()` (Angular signal input) / `props: Model` (React) を受け取る
- **テキスト / 数値 / 画像 src を component にハードコードしない**。
  Figma 本家の値は Phase 2 で作った `<name>.mock.ts` に入れる
- 画面側が mock 配列を繰り返しで描画:
  - Angular: `@for (item of items(); track item.id) { <app-order-item [item]="item" /> }`
  - React: `{items.map(it => <OrderItem key={it.id} {...it} />)}`
- 「Noodles / Fruits Salad / Curry を 3 個の固定 div」は **禁止** (P30)。
  1 component + 配列 3 件 + ループ。配列を 5 件にしたら 5 件出る構造であること

確認: 実装後 `grep` 等で繰り返し領域に同一構造の重複 markup が無いことを確認し、
Phase 6 完了報告に「繰り返し N 件は @for で M 件描画 (固定 div ではない)」を inline。

---

## 規約 0.5【最重要・B4】基本 interaction を必ず実装する (P33 防止)

「静的レンダリングのみ」を禁止。最低限の interaction を実装する:

- **数量 +/- ボタン**: `signal` で実際に増減する (`qty = signal(1); inc(){ this.qty.update(v=>v+1) }`)。
  表示だけの飾りボタンは不可
- **ボタン / ナビ**: `(click)` で `router.navigate(...)` か `output()` を emit。
  何も起きないボタンは不可
- **トグル / チェック / favorite**: 状態を `signal` に持ち、UI に反映する
- 合計金額など派生値は `computed()` で qty 変化に追従させる

Phase 6 完了報告に「実装した interaction 一覧 (要素 / 種別 / 効果)」を inline 必須。

---

## 規約 10【最重要・U10】画面横断状態 = shared signal store (P36 防止)

複数画面で共有されるデータ (cart 件数 badge / ユーザー情報 / 認証状態 /
選択中カテゴリ 等) は、**各画面が個別 mock を握ってリテラル埋めするのを禁止**する。
Angular の `@Injectable({providedIn:'root'})` service + signal store に出す。

Phase 2 手順 5.5 の `shared-state.json` に列挙された候補を実体化する:

```ts
// src/app/shared/state/cart.store.ts
import { Injectable, signal, computed } from '@angular/core';
import { OrderItem } from '../../cart/models/order-item.model';

@Injectable({ providedIn: 'root' })
export class CartStore {
  readonly items = signal<OrderItem[]>([]);
  readonly count = computed(() => this.items().length);
  readonly total = computed(() =>
    this.items().reduce((s, it) => s + it.qty * parsePrice(it.price), 0));

  add(item: OrderItem)    { this.items.update(v => [...v, item]); }
  setQty(id: string, q: number) {
    this.items.update(v => v.map(it => it.id === id ? { ...it, qty: q } : it));
  }
}
```

- **禁止**: 各画面が `<span class="badge">2</span>` のように件数をリテラル埋め、
  あるいは画面ごとに別々の mock 配列を持って badge をバラバラに表示すること
- **必須**: badge を出す全画面 (Home / Detail / Cart 等) が `inject(CartStore)` し、
  `cartStore.count()` を購読する。1 箇所変えれば全画面の badge が同期する
- store の値も初期 mock は Phase 2 の `*.mock.ts` を `CartStore` の初期 signal に
  流し込む形にし、model 定義は触らない (将来 HTTP service 差し替え可能に)

### v0.8.7 P48: store は「作る」だけでなく「消費される」こと【最重要】

store を `@Injectable` で用意しただけでは U10 を満たさない (形だけ合格)。
独立レビューで「`pickedValue`/`pickedDelta` を computed したが**どの
テンプレートからも読まれず**、消費側画面 (Check) が自前 mock を直注入して
store を握り潰し、producer→consumer フローが断線」という実害が出た。

- **producer 側** (選択/入力する画面) は結果を **store に書く** (`store.select(i)` 等)
- **consumer 側** (それを表示する画面) は **store から読む**。
  `signal(MOCK_*)` を component に持って store を迂回するのは **禁止**
  (これが「後で必ず作り直し」の罠)
- computed を生やしたら **必ずどこかのテンプレートで bind** する。
  未消費の computed は「繋がっていない」サイン → 即不具合
- **画面跨ぎ spec 必須**: 「producer 画面で値を選ぶ → store 更新 →
  consumer 画面のテンプレに反映」を 1 本の spec で実証する。
  1 画面内の N→N (規約 11) だけでは P48 を検出できない
- **画面跨ぎ spec のルート登録 (v0.8.10 P55)**: producer が
  `router.navigate([...])` する action をテストする時は、producer が
  遷移する**全 path に最小実ルート** (`{ path, component: DummyHost }`) を
  TestBed の `provideRouter([...])` に登録する。`provideRouter([])` だと
  同期 assertion は通っても「Unhandled Rejection: Cannot match any routes」
  が出て flake する。producer が遷移しない spec のみ `provideRouter([])` 可

---

## 規約 11【最重要・U11】ロジック component に spec 必須 (P37 防止)

`computed()` / signal `update` / イベントハンドラ等の **ロジックを持つ component
および store には `*.spec.ts` を必須生成**する (CLAUDE.md global「TDD で開発する」
の Skill 内再強調。テストを先に書く)。

対象: 数量 stepper / cart 集計 / shared store / `@for` でリスト描画する画面 component。
最低限テストする 3 観点:

1. **N mock → N 描画**: `MOCK_ORDERS` を 3 件渡したら DOM に 3 行出る。
   5 件にしたら 5 行 (固定 div でない = データ駆動の機械的証明)
2. **computed の追従**: `setQty` で qty を変えたら `total()` / `count()` が追従する
3. **境界値**: qty の min (1 未満にならない) / max、空配列で 0 件描画

```ts
// cart.store.spec.ts (例)
it('count follows items', () => {
  const s = TestBed.inject(CartStore);
  s.items.set(MOCK_ORDERS);            // 3 件
  expect(s.count()).toBe(3);
  s.items.update(v => v.slice(0, 1));  // 1 件
  expect(s.count()).toBe(1);
});
it('qty stepper does not go below 1', () => {
  fixture.componentInstance.dec();
  expect(fixture.componentInstance.qty()).toBe(1);
});
```

- 静的表示だけの presentational component (props を描画するだけ) は spec 任意
- **ロジック保有 component / store は spec 無しでマージ不可**。
  Phase 6 完了条件に「ロジック保有 component の spec カバレッジ」を集計 inline

---

## 規約 12【最重要・v0.8.7 P51】データ窓口 (service seam) + フロント状態完全実装

Figma にバックエンドは無いので成果物は UI 実装だが、**「後でデータ処理層を
足すとき 0 から作り直し」になる構造を出してはいけない**。独立レビューで
「store が mock 定数を直 import、async/loading/error 皆無 = 本番不可」と
判定された。これを構造で防ぐ:

1. **単一データ窓口 (service)**: 全ドメインデータは
   `@Injectable({providedIn:'root'})` な 1 個の service 経由。
   **store / component が `*.mock.ts` を直 import するのを禁止**。
   mock を import してよいのは **その service だけ**。
2. **async 契約で返す**: service メソッドは `Observable<T>` (or `Promise`/
   `resource`) を返す。今は `of(MOCK_*)`、後で `this.http.get(...)` に
   **本体差し替えのみ**で呼び出し側は不変。
3. **store は 3 状態**: `data` / `loading` / `error` の signal を持ち、
   テンプレートは 3 状態を扱う (今は loading/error が発火しなくても枠を置く)。
4. **環境設定の置き場**: `src/environments/environment.ts` に `apiBase`
   (空可)。`provideHttpClient()` を bootstrap に入れておく
   (後で HTTP 追加が bootstrap 変更にならないように)。
5. **フロント完結状態は“後で”にせず完全実装**: タブ/ナビ active 状態・
   画面間の選択/入力フロー・トグル ON/OFF (localStorage 永続) 等、
   **バックエンドに依存しない状態は今すべて正しく実装し spec で証明**。
   これを stub のまま残すと UI 層自体が後で作り直しになる
   (バックエンド不在とは別問題)。

「window から見えるデータは全部 service の裏」「フロント状態は完成品、
データ供給だけ差し替え可能」が合格形。

## 規約 13【v0.8.7 P49】ナビ先は全て実ルート (デッドリンク禁止)

`tab-bar` / `router-link` / プログラム遷移の **遷移先は全て
`app.routes.ts` に実在**させる。Figma に画面デザインが無いタブ
(例: Receipts/Payments/Account) は **最小スタブ画面**
(status-bar + nav-bar(title) + 「準備中」+ tab-bar + home-indicator) を
実ルートとして用意する。`{ path:'**', redirectTo }` で握り潰して
「押すと無言で別画面に戻る」を作らない (ユーザーは壊れたと感じる)。

## 規約 14【v0.8.7 P50】生成コードに Skill 内部語を漏らさない

納品コードのコメントは **ドメイン的に意味があり、書いた経緯を知らない
チームが読める中立な言葉**のみ。以下を生成ソースのコメント/識別子に
**出さない**: pattern ID (`P42` `U9` 等)、`reg約`、enforcement 番号参照、
`Figma 本家`、ビルド工程の日本語メモ、`req 5/6` 等。これらは Skill の
作業ログ (LEDGER/decisions.md) に書くものでソースには書かない。

---

## 規約 15【v0.8.9 P53】フォームファクタ: mobile / desktop

Phase 0/1 で対象 frame 幅から判定し decisions.md に明記:
- **mobile** (幅 < 600): 規約 5/6/9 (端末枠 :host・showcase 中央縦長枠・
  100dvh phone・360–430/667–932 帯チェック) を**適用**。
- **desktop / web** (幅 ≥ 1024、例: 1440 / 1728): 規約 5/6/9 を**適用しない**。
  - `app.scss :host { display:block; width:100%; min-height:100dvh; }`
    (scale / 影 / 角丸の端末枠なし、中央縦長寄せなし、`background` は
    デザインの地色)
  - レイアウト = デザインの chrome を**永続シェル component** に:
    上部ナビバー and/or 左サイドバー + `<router-outlet>` の content 領域。
    シェルはルート跨ぎで保持 (ナビ active 表示はルート連動)
  - content は固定 px 容器を使わず `max-width` + fluid grid/flex。
    1728 等の絶対座標を素朴に px 移植しない (横スクロール地獄になる)
  - 大量データ領域 (テーブル / カード / 一覧) は `@for` データ駆動
  - 検証: 幅 **1280 / 1440 / 設計幅** の 3 点で横スクロール・見切れ・
    重なり regression ゼロ (PHASE-6 に inline)
- **tablet** (600–1023): 流動で近い方に寄せる (専用版は作らない)
- 共通: データ駆動・データ窓口 (規約 12)・共有 store (規約 10)・spec
  (規約 11)・実アイコン・内部語禁止 (規約 14)・PHASE-6 正直化は
  **form-factor 非依存で不変**。
- 注記: desktop デザインを真にモバイル対応にするには**別途モバイル
  Figma が必要**。スマホ版を勝手に捏造しない (規約 9 タブレット注記と同様)。
- **複数 chrome (v0.8.10 P54)**: 1 つの desktop Figma が複数の chrome を
  混在 (例: 一部ページは上部ナビ、別ページはダーク左サイドバー) する場合、
  **永続シェルにする chrome を 1 つだけ designate** し、ログイン後の全
  content をその 1 シェル内の `<router-outlet>` に入れる。他 chrome の
  ナビ項目は**実ルート/スタブ**として表に出す。**2 シェルを作らない**
  (シェル永続=enforcement 24 を壊す)。どれを永続シェルにしたかを
  decisions.md に記録。

---

## サブ規約 全 8 項目（実装前に必読）

### 1. TDD
公開 API（props / inputs / outputs）を決めたら **テストを先に書き、その後実装**。`CLAUDE.md` global の「TDD で開発する」方針と整合させる。**ロジックを持つ component / store は規約 11 で spec 必須** (任意でない)。

### 2. HTML 予約属性を input / prop 名に使わない
`style` / `class` / `id` / `src` / `for` / `name` / `type` 等は禁止。

- Angular: 同名 `@Input()` は host binding と衝突して値が反映されない
- React: `className` 衝突、ref forwarding 不具合の原因

代替: `variant` / `kind` / `controlId` / `imageSrc` / `htmlFor` / `controlName` 等にリネーム。

### 3. token import パスは絶対 or プロジェクトルート相対

- 良い例: `@use 'src/styles/tokens' as t;` / `import { tokens } from '@app/styles/tokens';`
- 悪い例: `@use '../../../styles/tokens';`（階数誤記の温床、並列サブエージェントへ分担した時に高確率で破綻）
- tsconfig / vite / webpack の path alias を Phase 0 で設定済みである前提

### 4. テキストは Figma 本家を機械的コピー（v0.5.4 F6 解消）

page-local コンポの表示テキストはサブが勝手に言い換えない:

- 例: Figma 本家「`4.8 reviews`」をサブが「`4.8 (230)`」のように **マジックナンバー化** したり「`4.8 件のレビュー`」のように **意訳** したりするのは禁止
- Figma 本家のテキストを `get_design_context` の出力からコピペ
- **変数化したい場合は input の default value として Figma 本家の値を入れる**（例: `reviewsLabel = 'reviews'`）
- 一般的なパラメータ (placeholder 等) は input にしても OK だが、default は Figma 本家の値

### 5. 端末寸法は app-root が所有、画面は枠を埋めるだけ（v0.5.4 F20 / v0.8.3 P42）

**根本原則**: 「端末の物理寸法 (viewport 幅 / 高さ / 角丸 / ノッチ / 影)」は
**`app-root` コンポーネント自身のスタイルシート (`app.scss`) の `:host`** が**唯一**
所有する。画面コンポーネント (home / detail / cart 等) の `:host` は
**`width:100%; height:100%` で親 (= app-root の枠) を埋めるだけ**。
画面側に `$viewport-width` を固定してはいけない。

#### v0.8.3 P42: なぜ global `styles.scss { app-root { ... } }` が壊れるか【最重要】

Angular CLI が生成する `app.scss` には既定で
`:host { width:100%; height:100%; }` 等が入っていることがある。
**CSS 特異度は `:host` = (0,1,0) > 要素セレクタ `app-root` = (0,0,1)**。
よって global `styles.scss` に `@media{ app-root { width:$viewport-width } }`
と書いても、`app.scss` の `:host { width:100% }` に**静かに上書きされる**。

その結果:
- `app-root` は `width:100%` のまま (= ブラウザ全幅 = **横長 iPad 状**)
- だが競合しない `border-radius` / `box-shadow` / `::before` ノッチ / `overflow`
  は適用される → **全幅の横長ラウンド枠**が描かれる
- 画面 component の `:host{width:$viewport-width}` は効くので、**中身だけ
  幅 400px の縦列が枠の左上に張り付く** (P42 の典型崩れ)

→ **device frame / showcase の CSS を global `styles.scss` の `app-root` 要素
セレクタに書くことを禁止**。必ず `app.scss` の `:host` に書く (同一要素・
同一特異度なので競合が原理的に起きない)。

```scss
// === app.scss (app-root コンポーネント自身。端末寸法の唯一の所有者) ===
@use 'styles/tokens' as t;

:host {                              // 実機 (幅 < 500px): 全画面
  display: block;
  width: 100%;
  height: 100vh;
  overflow: hidden;
  background: t.$color-bg;
}

@media (min-width: 500px) {          // PC / タブレット: 中央にスマホ筐体枠
  :host {
    width: t.$viewport-width;        // 端末幅をここで固定 (画面側ではない)
    height: t.$viewport-height-base;
    margin: 0 auto;                  // grid 非対応 fallback でも水平中央
    border-radius: 38px;
    box-shadow: 0 12px 48px rgba(0,0,0,.18), 0 0 0 10px #111;
    position: relative;
    overflow: hidden;
    &::before {                      // ノッチ
      content: ''; position: absolute; top: 0; left: 50%;
      transform: translateX(-50%);
      width: 140px; height: 24px;
      background: #111; border-radius: 0 0 16px 16px; z-index: 9999;
    }
    transform: scale(min(1, calc((100vh - 40px) / #{t.$viewport-height-base})));
    transform-origin: center;
  }
}

// === 画面コンポーネント (home/detail/cart .component.scss) ===
:host {
  display: block;
  width: 100%;                       // ← 親 (app-root の枠) を埋めるだけ。
  height: 100%;                      //    $viewport-width を固定しない (P42)
  background: $color-bg;
  position: relative;
  overflow-y: auto;
  overflow-x: hidden;
  &::-webkit-scrollbar { width: 0; height: 0; }
  scrollbar-width: none;
}
```

`<app-root>` の親 (`html, body`) は規約 6 で中央寄せする。`min-height:100vh`
を `app-root` に**残さない** (内部に下余白を生む。寸法は上記 `:host` が唯一)。

### 6. desktop showcase mode（v0.5.2 F13 / v0.8.3 P42）

global `styles.scss` には **`body` の中央寄せだけ**を書く。
**`app-root { ... }` を styles.scss に書かない** (規約 5 P42: `:host` に負ける)。

```scss
// global styles.scss
@media (min-width: 500px) {
  body {
    background: #f5f5f5;
    display: grid;
    place-items: center;    // app-root (= :host で 400×800) を上下左右中央
    min-height: 100vh;
    margin: 0;
  }
}
@media (max-width: 499px) {
  body { margin: 0; }       // 実機は app.scss :host (100vw/100vh) が全画面
}
```

### 7. sticky vs fixed の使い分け（v0.5.2 F14）

BottomNav / Home Indicator / モーダルは **`position: sticky`** を使う。`fixed` は viewport 基準なので desktop showcase mode で画面全幅に広がる。

### 8. gradient 方向の正確な変換（v0.5.2 F15）

Figma `bg-gradient-to-X` を CSS angle に正確にマッピング:

- `to-t` = 0deg / `to-tr` = 45deg / `to-r` = 90deg / `to-br` = 135deg
- `to-b` = **180deg** / `to-bl` = 225deg / `to-l` = 270deg / `to-tl` = 315deg

勘で `135deg` を default にしない。

### 9. device frame mockup（v0.8.0 F41 / v0.8.1 F41+ / v0.8.3 P42）

desktop / iPad 等の大画面で「左上に小さく」でも「横長 iPad 状に間延び」でも
なく、**画面中央に縦長スマホ筐体枠** で見せる。

**実装の所有者は規約 5 に一本化済み**:
- 筐体枠 (幅 / 高さ / 角丸 / ノッチ / 影 / 縮小 fit) = **`app.scss` の `:host`**
  (`@media (min-width:500px)`)
- 中央寄せ = global `styles.scss` の **`body { display:grid; place-items:center }`**
  (規約 6)
- 画面 component の `:host` = `width:100%; height:100%` で枠を埋めるだけ

**禁止 (P42 再発防止)**:
- global `styles.scss` に `app-root { width / height / border-radius ... }` を
  書くこと (Angular `:host` (0,1,0) に負け、横長枠+左上張り付きで崩れる)
- 画面 component の `:host` に `$viewport-width` を固定すること
  (枠でなく中身が固定幅の縦列になる)

device frame の角丸 / 影 / ノッチは任意。だが
**「実機=全画面 / 大画面=中央に縦長スマホ枠 (横に間延びさせない)」は必須**。
これは「モバイル専用 Web を PC でも見やすく見せる showcase」の挙動
(ユーザー確定方針: モバイル専用Web + PC中央スマホ枠)。

> **注記**: これは「モバイル専用デザインを大画面で見やすく見せる」mockup で
> あって、**真のタブレット対応ではない**。iPad 等で要素を再配置するレスポンシブ
> レイアウトが要件なら、**タブレット用の別 Figma が必要** (スマホ幅デザインからの
> 自動変換は本 Skill の対象外)。要件にあればユーザーに別 Figma を依頼する。

### 10. 画面内部の流動化 + 機種幅/高チェック（v0.8.4 P44 / v0.8.6 P47）

Figma の幅 (375/393/400) **も高さ (812 等) も基準値であって固定値ではない**。
実機は機種で幅 (Android 360 / SE 375 / 標準 393 / Max 430) も
高さ (SE 667 / iPhone 14 844 / Max 932) も異なる。**幅 360〜430・
高さ 667〜932 の帯で破綻しない流動レイアウト**にする (機種ごとに別
レイアウトを作るのではなく、1 レイアウトを伸縮させる = モバイル標準)。

**ルール**:
- 画面ルート (`:host`) は規約 5 の通り `width:100%` (枠を埋める)。
- レイアウトの並び・余白は **`flex` / `grid 1fr` / `%` / `gap` / `clamp()`**
  で組む。**コンテナ幅を固定 px にしない**。
- 固定 px が許されるのは **本質的に絶対サイズな要素のみ** (アイコン 24px、
  バッジ、ボーダー、hairline 等)。レイアウト容器・カード幅・段組みは不可。
- **繰り返し 1 単位の内部 (規約 / U13 の絶対座標カード) は固定 px でなく
  `%` + `aspect-ratio` で出す**。単位の外枠を
  `width:100%; aspect-ratio: <基準W> / <基準H>` にし、内部 child の
  `left/top/width` を **基準幅に対する %** で表現する
  (`left: x/基準W*100%`, `top: y/基準H*100%`)。これで grid セル幅に比例して
  カード全体 (はみ出し装飾含む) が構図を保ったまま伸縮する。
  正方形要素は `width:%; aspect-ratio:1/1; height:auto` で正方形維持。
  → `generate-absolute-layout.py --mode percent` が repeat-unit 内部用に
  この % SCSS を機械生成する (固定 px mode は固定装飾専用)。
- 文字サイズは token の px で可 (幅に比例させない。可読性優先が標準)。

**縦の流動化 (v0.8.6 P47)**: 設計高 (812) を `100vh` 固定で組むと
機種高差で上下に死に空白が出る。**app shell (`app.scss :host`) は
`height:100dvh` (fallback `height:100vh` を直前行に併記)**。
画面 component は `display:flex; flex-direction:column` とし、
**status bar / header を上、tab-bar / home-indicator を下に固定、
間の content 領域を `flex:1 1 auto; overflow-y:auto` で伸縮**させる。
余剰高は content が吸収する (短い画面で下タブの上に空きが出るのは
正常 = 多くの実アプリと同じ。上下に分断された死に空白とは別物)。
**固定設計高ブロックを上下中央寄せして上下に空白を作る実装を禁止**
(`place-items:center` で固定高を中央置きするのは大画面 showcase の
app-root 枠だけ。実機の画面 component には適用しない)。

**検証 (必須・PHASE-5B / PHASE-6 と整合)**: 仕上げ時に
**幅 375/393/430 + 高さ 667/812/932 の各 3 点でスクショ**を撮り、
(a) 横スクロールバーが出ない (b) 要素が見切れ・重なり regression
しない (c) 繰り返しカードがセル幅に追従して伸縮する (d) 縦に
**上下分断の死に空白が出ない** (status は最上部・tab-bar は最下部に
密着) — を目視確認し PHASE-6 に inline。1 点だけで「OK」としない
(P44/P47: 基準幅・基準高固定の見落とし)。

---

## 実装手順

1. 1 コンポーネントずつ実装:
   - 公開 props を Figma の variant から導出
   - design tokens のみ使用（Phase 1 の `tokens.json`）
   - tech stack の規約を守る（Angular standalone、shadcn 流儀 等）
2. 各コンポーネントに最小テスト（レンダリング確認）。**ロジック保有 component /
   store は規約 11 に従い `*.spec.ts` 必須** (N 描画 / computed 追従 / 境界値)
3. Storybook があれば story を書く。なければ `/dev-preview` のような確認ページに並べる
4. 全コンポーネントが dev server で表示できることを確認

成果物: コンポーネント実装一式 + ロジック保有 component の `*.spec.ts`

---

## 関連 Failure Pattern

- LEDGER.md `P36`: no-shared-state (画面横断状態を画面ごとに mock / 規約 10)
- LEDGER.md `P37`: logic-without-spec (ロジック component に spec が無い / 規約 11)
- LEDGER.md `P30/P32`: 繰り返し hardcode / model 未分離 (規約 0)
- LEDGER.md `P33`: static-only-no-interaction (規約 0.5)
