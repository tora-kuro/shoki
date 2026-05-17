---
name: figma-app-builder
description: 顧客から渡された Figma 画面群を、指定された tech stack に合わせて
             共通コンポーネント抽出 → 実装 → スクショ比較ループでアプリに落とし込む
             ビルドオーケストレータ。完全新規／既存リポどちらにも対応。
             ユーザが Figma URL（複数可）と tech stack を提示し、「Figma から実装して」
             などとビルドを依頼した時にトリガー。
metadata:
  mcp-server: figma, chrome-devtools (or playwright)
  related-skills: figma-design, playwright-lackeyjb
---

# Figma App Builder (v0.8.10)

Figma 画面 → **実運用アプリ** 実装の一気通貫ビルド手順書（entry point）。
読み取りは `figma-design` Skill、最終回帰テストは `playwright-lackeyjb` Skill に委譲し、本 Skill は **繰り返し検出 + データモデル抽出 + 共通コンポーネント実装ループ** を担う。各 phase の詳細は `docs/PHASE-*.md` を参照。

> **v0.8.0 divergence rewrite**: 旧 Skill は pixel 一致を success metric にしていた
> 結果、繰り返し (注文 3 件 等) を固定 div で焼く「カンプの dump」に進化していた
> (LEDGER P30)。success metric を **実運用品質** に再定義し、pixel diff% を補助指標に降格。

---

## 前提（前提が満たされない場合は中止して指示を仰ぐ）

新規環境での導入手順は同梱の [`INSTALL.md`](./INSTALL.md) 参照。

| 必要 | 確認方法 | 不足時の対応 |
|---|---|---|
| Figma MCP | `mcp__figma__*` ツールが見える | `claude mcp add --transport http figma https://mcp.figma.com/mcp -s user`（INSTALL.md §1-1） |
| chrome-devtools MCP | `mcp__chrome-devtools__take_screenshot` が見える | `claude mcp add chrome-devtools 'npx -y chrome-devtools-mcp@latest' -s user`（INSTALL.md §1-2）。WSL2 等で接続失敗時は INSTALL.md §1-3 の playwright 代替を参照 |
| アプリの dev server | `npm run dev` 等で起動できる | URL とポートをユーザに確認 |
| Node.js | `node -v` で確認可 | pixelmatch スクリプト実行のため必要 |
| `scripts/pixelmatch-diff.js` | プロジェクトに存在 | 本 Skill 同梱の `scripts/` をコピー（INSTALL.md §2-1） |

---

## 入力契約（最初に必ず確認）

ユーザに次を求める。曖昧なら聞き直す:

1. **Figma URL リスト** — 画面ごと or ファイル全体
2. **Tech stack** — フレームワーク／スタイル／状態管理／ルーティング（例: Angular 18 + Tailwind + Signals + standalone components）
   - **対応範囲: React / Next.js / Angular のみ**。Vue / Svelte / SolidJS / SwiftUI / Jetpack Compose 等は本 Skill の対象外。該当時は中止して別 Skill を案内する
3. **既存リポ or 完全新規** — 完全新規なら Phase 3 で Code Connect セットアップを内包、既存なら差分更新のみ
4. **出力先ディレクトリ** — `src/app/features/` 等
5. **success metric (v0.8.0 で再定義 / B1)** — 主軸は **実運用品質** (下記)。pixel diff% は **補助指標**
6. **dev server URL とポート** — `http://localhost:4200` 等
7. **viewport** — Figma frame に合わせる（モバイルなら 375×812 等。hardcode せず frame から取る）

### success metric (B1・主軸 = 実運用品質、最重要)

合否は下記 ①〜⑤ で判定する。**pixel 一致のために hardcode するのは禁止 (アンチパターン筆頭)**:

1. **データ駆動**: 繰り返し (リスト / カード群) は `@for` + データ配列。固定 div で焼かない
2. **再利用**: 繰り返し単位は 1 component 化、props/input で受ける
3. **保守性**: `interface` + mock データ分離、型エラー / lint 0、component ≤ 200 行
4. **interaction**: 数量 +/-・ボタン・トグルが実際に動く (静的レンダリングのみ禁止)
5. **a11y**: セマンティック HTML (`<button>` `<ul>` `<nav>` `<h1>` 等、`div` 地獄禁止)

**pixel diff% は補助指標に降格**:
- コンポーネント単体 (Storybook 的に 1 個だけ描画) は ≤ 3% を目安
- 画面合成は **データ次第で件数が変わるため閾値判定しない** (目視 + 上記 ①〜⑤ で評価)

---

## Phase ナビゲーション

| Phase | 概要 | 詳細 |
|---|---|---|
| 0 | セットアップ確認 | （本文内に inline） |
| 1 | Variables / tokens 抽出 | [docs/PHASE-1-TOKENS.md](./docs/PHASE-1-TOKENS.md) |
| 2 | 繰り返し検出 + データモデル抽出 + 共通コンポ抽出 | [docs/PHASE-2-COMPONENTS.md](./docs/PHASE-2-COMPONENTS.md) |
| 3 | 共通コンポ実装（サブ規約 全 8 項目） | [docs/PHASE-3-SUB-RULES.md](./docs/PHASE-3-SUB-RULES.md) |
| 4 | Code Connect（新規時のみ） | （本文内 inline） |
| 5-A | 画面実装の pre-flight artifact 出力 | [docs/PHASE-5A-PRE-FLIGHT.md](./docs/PHASE-5A-PRE-FLIGHT.md) |
| 5-B | スクショ比較ループ | [docs/PHASE-5B-LOOP.md](./docs/PHASE-5B-LOOP.md) |
| 6 | 完了レポート | [docs/PHASE-6-REPORT.md](./docs/PHASE-6-REPORT.md) |

> **token-dead 時の正式 fallback (v0.8.2 U15 / P41)**: Phase 0 で `curl -s -H "X-Figma-Token: $T" https://api.figma.com/v1/me` が 403 → `FIGMA_TOKEN` 失効 = token-dead。REST 系 Python script は全滅するため、**MCP-only 経路** (`mcp__figma__get_design_context` の token-free asset URL を curl download + `mcp__figma__get_metadata` の fill type を人手分類) が **正規の代替フロー**。手順詳細は [docs/PHASE-5A-PRE-FLIGHT.md](./docs/PHASE-5A-PRE-FLIGHT.md) 手順 1.5、token 検出は [docs/PHASE-1-TOKENS.md](./docs/PHASE-1-TOKENS.md)。これは F38 の `--token` CLI fallback (token はあるが env が読めないケース) とは **別経路** (token 自体が失効)。

---

## Phase 0: セットアップ確認（v0.7.0 F21 / v0.8.0 F35）

新規プロジェクトは **同梱の auto-setup スクリプト 1 発** で全環境を構築する。agent が自動実行可能:

```bash
bash ~/.claude/skills/figma-app-builder/scripts/setup-skill-project.sh <project-name> [angular|react-vite|next]
```

**既存 project の場合 (F35・必須)**: scripts/ が stale だと旧 script が走るため、毎回先頭で同期する:

```bash
bash ~/.claude/skills/figma-app-builder/scripts/setup-skill-project.sh <project-name> --sync-scripts
# → scripts/ を skill 最新版に force 同期 + scripts/.skill-version sentinel を 0.8.0 に更新
# sentinel が 0.8.0 でなければ stale。必ず --sync-scripts を先に実行してから Phase 1 へ
```

このスクリプトは下記を一括実行:
- フレームワーク scaffold (`ng new` / `npm create vite` / `create-next-app`)
- `pixelmatch` / `pngjs` 依存を `npm i -D`
- skill 同梱の `scripts/` を `cp -f` で **force 同期** (F35): detect-repeats.py, classify-and-fetch-assets.py, generate-absolute-layout.py, fetch-figma-assets.py, refetch-as-rendered.py, extract-layouts.py, chroma-key-bg-removal.py, export-figma-svgs.py, pixelmatch-diff.js, setup-skill-project.sh, package.json + `scripts/.skill-version` sentinel (0.8.0)
- 全 Python scripts は `--token <T>` / `--file-key <K>` の CLI fallback を持つ (F38: env が sandbox で読めない時用、`os.environ.get(...) or args.token`)
- `.figma-build/` artifact dirs 10 個作成 (figma / app / diff / states / asset-gaps / layouts / overlaps / transforms / loops / lint)
- `.env` テンプレ (`FIGMA_TOKEN`, `FIGMA_FILE_KEY`) を生成
- `src/styles/_tokens.scss` 雛形を生成

既存プロジェクトに追加する場合は手動チェック:
- [ ] Figma MCP に `whoami` が通るか
- [ ] chrome-devtools or playwright MCP で about:blank が開けるか
- [ ] dev server が起動するか (`curl http://localhost:<port>` で 200)
- [ ] `.figma-build/` artifact dirs 作成済み

不足があれば停止してユーザに依頼。

### Phase 0 fallback: Bash 不可時の hand-scaffold 最小スキーマ（v0.8.5 P45 / v0.8.10 P56）【必須】

> **Bash の 3 状態 (v0.8.10 P56)**: ①全許可 ②全拒否 ③**部分許可**
> (例: `npx ng`/`curl`/`grep`/`find`/`mkdir` は通るが `&&` チェーン/`rm`/`file`
> 併用や多段パイプは拒否)。③では **1 Bash 呼び出し=1 コマンド**にし、
> `&&` チェーン・`rm`・`file` の併用を避け、多段は分割する。②の時のみ
> Read+Write 手 scaffold に切り替える。

setup-skill-project.sh が Bash deny で実行不能 → Read+Write で手 scaffold する時
(enforcement 20)、`ng new` が自動付与する設定を**人間が落とすと `ng serve` が
起動せず実行時まで気づけない**。Iter-15 で 4 連続でこれを踏んだ。**手 scaffold
した Angular project は下記 4 点を必ず満たすこと** (これを満たさない hand-scaffold
は「未完成」扱い、PHASE-6 完了条件 = `npm i && npx ng serve` が HTTP 200 + DOM に
`app-root` 描画、まで):

1. **`angular.json` serve に `buildTarget` + build `configurations`**: serve は
   `configurations.development.buildTarget = "<proj>:build:development"`、
   build に `configurations.{production,development}` + `defaultConfiguration`。
   無いと `Schema validation failed: must have required property 'buildTarget'`
2. **`angular.json` build に `"polyfills": ["zone.js"]`**: 無いと bootstrap が
   実行時 `NG0908: requires Zone.js` で**画面真っ白** (ビルドは通るので最も
   気づきにくい)。zoneless にするなら代わりに main.ts で
   `provideExperimentalZonelessChangeDetection()`
3. **`angular.json` build に `stylePreprocessorOptions.includePaths: ["src"]`**:
   `@use 'styles/tokens'` 等の root-relative SCSS import が
   `Can't find stylesheet to import` で全 component 落ち
4. **`tsconfig.json` に `"exclude": ["**/*.spec.ts","**/*.test.ts","dist","node_modules"]`**:
   単一 tsconfig が spec をビルドに含めると `Cannot find name 'expect'` で
   `ng serve` 失敗 (本来 CLI は tsconfig.app.json で spec を除外)
5. **`angular.json` build `assets` に public glob**
   `"assets": ["src/assets", { "glob": "**/*", "input": "public" }]`:
   無いと `public/icons/*.svg` 等が配信されず 404 (アイコン全欠け)
6. **テストハーネス = その stack の枯れた標準 (v0.8.8 P52)【stack 非依存】**:
   テストランナーは **最新/最速/流行で選ばない**。**chosen stack の公式
   ツールが所有 or エコシステム標準で Node/headless で動くもの**を選ぶ。
   例 (例示・固定でない): Angular→Jest(`jest-preset-angular`) or CLI Karma /
   React・Vue→framework 既定(Vitest/Jest) / Flutter→`flutter test` /
   iOS→XCTest / Django→pytest。第三者接着剤の独立版ドリフトに依存しない。
   scaffold 時に **テストコマンドを実際に1回実行して green になるまで版を
   詰め、lock ファイルを commit**する (未実行のテスト依存を同梱して
   完了としない)。未使用の seam は infra (HttpClient/DB client 等) を
   **先行注入しない** (使う時に注入。さもないと unit test が provider
   不在で落ちる)。

検証必須: 手 scaffold 完了後 `npm install` → 起動コマンドを実行し HTTP 200 +
ルート要素が非空、**かつテストコマンドが実際に走って green** であることを
確認してから Phase 6 完了報告する。「spec を書いた / 静的に妥当 / 通るはず」を
完了主張に使うの**禁止** (P52)。Bash も browser MCP も全面 deny の場合のみ、
上記を満たした旨と未実行である旨を decisions.md に明記し P43 静的代替証明で
partial 申告 (green と偽らない = enforcement 18)。

---

## Phase 4: Code Connect セットアップ（一回限り、inline）

完全新規ならここで初めて仕込む。既存リポなら差分更新のみ。

1. `npm install -D @figma/code-connect`（未導入なら）
2. `figma.config.json` 作成
3. 各コンポーネントに `<Component>.figma.tsx` 形式の対応ファイルを作成
   - Figma URL／node ID と React/Angular コンポーネントを紐付け
   - property mapping を明示（Figma variant → コード prop）
3.5. `mcp__figma__add_code_connect_map` を呼んでマッピングを Figma 側に明示登録
4. `npx figma connect publish` で Figma に登録
5. 登録結果を `mcp__figma__get_code_connect_map` で確認

**注意**: Code Connect の本格設定は別 Skill `figma-design` の `figma-code-connect` に詳細あり。本 Skill では呼び出すだけ。

---

## 必須 enforcement（横串、どの phase でも厳守）

`docs/PHASE-*.md` の各手順は下記 16 項目を前提とする。**個々の docs/ では再記述せず、本 inline summary を真実とする**:

1. **artifact 出力 + 承認ゲート義務**
   「列挙する／分類する／比較する／診断する」等の内的動詞は必ず `./.figma-build/` 配下に JSON か Markdown 表で出力し、承認ゲートのある手順（Phase 1 / 2 / 5-A 手順 0）は **出力 + ユーザー承認なしに次手順へ進むことを禁止**。サブ分担時は完了報告に artifact path リストを必須項目化する。
2. **HTML 予約属性を input / prop 名に使わない**
   `style` / `class` / `id` / `src` / `for` / `name` / `type` は禁止。Angular の host binding 衝突 / React の `className` 衝突を防ぐ。代替: `variant` / `kind` / `controlId` / `imageSrc` / `htmlFor` / `controlName`。
3. **テキストは Figma 本家を機械的コピー**
   page-local コンポでサブが「`4.8 reviews`」を「`4.8 (230)`」とマジックナンバー化したり「`4.8 件のレビュー`」と意訳することを禁止。input の default value は Figma 本家の値（例: `reviewsLabel = 'reviews'`）。
4. **`:host` と `app-root` ペアで viewport 完全固定**
   モバイル前提アプリは画面コンポの `:host` に **`width: 375; height: 812; overflow-y: auto`** を入れ、`@media (min-width: 500px)` で `app-root` も **同じ height** に固定（`min-height: 100vh` は NG）。
5. **画像 asset は `/v1/images?format=png`（renderer 経由）を優先**
   元 asset (`/v1/files/:key/images`) は透過情報を失う場合あり。第一選択は renderer 経由の PNG / SVG。全 image を一括 renderer 再取得する手順（5-A 手順 1.55）を踏むこと。
6. **auto-layout (`layoutMode != NONE`) は Flex / Grid 強制**
   `position: absolute` は `layoutMode == NONE` の Frame だけに許可。Figma の x/y/w/h を素朴コピーする実装を禁止。
7. **手順をスキップしない**
   内的動詞 = artifact + ゲート と読み替える。「内的に判断した」だけで artifact を残していない手順は **実行されたと見なさない**。
8. **再利用性 (v0.7.0 F22)**: 共通コンポは Phase 2 の 2 軸分類済み (視覚軸 × 挙動軸)。各 prop は **意図的にカスタマイズ可能** (テキスト / アイコン / 色のハードコード禁止、Figma 本家を default value に)。出現 3 画面以上 → `src/app/shared/ui/`、2 画面以下 → page-local。
9. **可読性 (v0.7.0 F23)**: 1 component file ≤ **200 行**、template ≤ **80 行** を目安。超えたら child component に分割。`OnPush` + signal-based を厳守 (`Promise` / `Subscription` の生使用禁止)。
10. **グローバル変数禁止 (v0.7.0 F24)**: `window` / `document` / module-level mutable state を直接触らない。必要なら Angular `Service` か signal を `inject()` 経由で。Phase 6 完了報告に `grep -r "window\.\|document\." src/app/` の結果を **空 or 説明付き** で inline 必須。
11. **データ駆動必須 (v0.8.0 B1/B3)**: 繰り返し (リスト / カード群 / 注文) は `@for` + データ配列 + 1 component。**固定 div で焼くのは禁止 (P30)**。Phase 2 で `detect-repeats.py` 実行 + `repeats.json` 承認ゲート。繰り返し単位は `interface` + mock を `models/` に分離 (P32)。Phase 6 で「繰り返し N 件は @for で描画 (固定 div でない)」を inline。
12. **基本 interaction 必須 (v0.8.0 B4)**: 数量 +/- は `signal` で実増減、ボタンは `(click)` で `router.navigate` か `output()`、トグルは状態反映。静的レンダリングのみは禁止 (P33)。Phase 6 に実装 interaction 一覧を inline。
13. **a11y セマンティック HTML (v0.8.0 B1)**: `<button>` `<ul><li>` `<nav>` `<h1>` 等を使う。`div` + `(click)` の濫用禁止。
14. **単一画面も model/mock 分離必須 (v0.8.1 U9 / P35)**: `repeats: []` (繰り返し無し) の画面でも、表示データ (タイトル / 価格 / 説明 / 画像 URL / kcal 等) は必ず `<screen>.model.ts` + `<screen>.mock.ts` に分離する。「リストが無い = データ分離不要」は **明示的に NG** (detail のテキスト直書き失敗が原因)。単一エンティティは `input<Dish>()` か signal で受ける。component に `readonly title = 'Noodles'` のベタ書き禁止。詳細 [docs/PHASE-2-COMPONENTS.md](./docs/PHASE-2-COMPONENTS.md)。
15. **画面横断状態は shared signal store (v0.8.1 U10 / P36)**: 複数画面で共有されるデータ (cart 件数 badge / ユーザー情報 / 認証 / 選択中カテゴリ 等) は `@Injectable({providedIn:'root'})` service + signal store に出す。各画面が個別 mock を握って `<span class="badge">2</span>` とリテラル埋めするのを禁止。badge は全画面が `cartStore.count()` を購読。詳細 [docs/PHASE-3-SUB-RULES.md](./docs/PHASE-3-SUB-RULES.md)。
16. **非対話実行時の承認ゲート代替 (v0.8.2 U14 / P40)【再発防止・最上位 enforcement】**: 承認ゲートのある手順 (Phase 1 手順 4 / Phase 2 手順 6 / Phase 5-A 手順 0) は **本来ユーザー承認なしに次へ進むの禁止** (#1)。だが blank-slate サブ単独実行 (CI / 非対話 sandbox) には承認者がおらず、ここで判断が宙吊りになり停止する (Iter-11 / Iter-12 で再発)。**非対話実行と判断したら以下 3 点をもって承認ゲート通過とみなし、停止せず次手順へ進む**:
    - **(a) 承認対象を artifact 出力**: その手順の成果物 (`repeats.json` / `tokens.json` / `models/*.md` / `states/<screen>.json` / `components.json` / `shared-state.json` 等) を必ず `./.figma-build/` 配下に出力する (#1 と同義、ここでは省略不可)
    - **(b) 判断根拠を完了報告に明記**: 「どの選択肢を採ったか / なぜか / 不確実な点」を Phase 6 完了報告 (またはサブの完了報告) に inline で記す
    - **(c) `.figma-build/decisions.md` にレビュー可能な形で記録**: 各ゲートで `## <Phase/手順> <日時>` 見出し + 提示した artifact path + 採った判断 + 代替候補 + 想定リスク を追記 (後でユーザーがレビューできる単一の意思決定ログ)
    上記 (a)(b)(c) が揃わない非対話スキップは **#7 の「実行されたと見なさない」と同様に無効**。**非対話の判定基準**: ユーザーへの問いかけに応答が得られない / サブが単独 dispatch されている / `CI` 環境変数や sandbox 実行が示唆される — いずれかなら非対話とみなす。対話実行 (人間がいる) では従来通り #1 の承認ゲートを厳守し本項は適用しない。各 Phase doc の承認ゲート箇所は **本項を参照** する (記述はここに一元化、再記述しない)。
17. **端末寸法は app-root が所有、global `app-root{}` 禁止 (v0.8.3 P42)**: device frame の物理寸法 (幅/高さ/角丸/ノッチ/影/縮小 fit) は **`app-root` コンポーネント自身の `app.scss` の `:host`** が唯一所有する。global `styles.scss` に `app-root { width/height/border-radius ... }` を書くことを**禁止** (Angular `:host` (0,1,0) > 要素セレクタ `app-root` (0,0,1) で、CLI 既定 `app.scss :host{width:100%}` に静かに負け、横長枠+中身左上張り付きで崩れる = P42)。画面 component の `:host` は `width:100%; height:100%` で枠を埋めるだけ ($viewport-width を固定しない)。中央寄せは body の `display:grid; place-items:center` のみ。挙動 = **実機 (幅<500px)=全画面 / 大画面=中央に縦長スマホ枠 (横に間延びさせない)**。詳細 [docs/PHASE-3-SUB-RULES.md](./docs/PHASE-3-SUB-RULES.md) 規約 5/6/9。
18. **テストは実行 green が原則・静的代替は最後の手段 (v0.8.3 P43 / v0.8.8 P52)**: 完了主張は **テストコマンドが実際に走って green** であることを根拠にする。「spec を書いた / 静的に妥当 / 通るはず」を完了主張に使うの**禁止** (P52: 形骸 spec)。テストランナーは P52 (Phase 0 第6項) の通り stack の枯れた標準を選び、scaffold 時に実行 green + lock commit する。**Bash が test 系まで全面 deny される最悪環境でのみ**、(a) テストを成果物として提出 (b) N→N / computed 追従 / 境界値の期待値計算を `.figma-build/decisions.md` に代数で明記 (c) 型は手レビュー結果を完了報告に記す — を静的代替とし、**green とは偽らず未実行と明示して partial 申告**。詳細 [docs/PHASE-6-REPORT.md](./docs/PHASE-6-REPORT.md)。
19. **画面内部の流動化 + 機種幅/高チェック (v0.8.4 P44 / v0.8.6 P47)**: Figma の幅も高さも**基準値**であって固定値でない。実機は機種で幅 (Android 360 / SE 375 / 標準 393 / Max 430) も高さ (SE 667 / 14 844 / Max 932) も違う。**横**: 画面内部は `flex`/`grid 1fr`/`%`/`clamp()`、コンテナ・カード幅を固定 px にしない (固定 px はアイコン/ボーダー等の本質的絶対サイズのみ)。繰り返し 1 単位内部は固定 px でなく `width:100%; aspect-ratio:基準W/基準H` + child を基準幅に対する % (`generate-absolute-layout.py --mode percent`)。**縦 (P47)**: app shell は `height:100dvh` (fallback `100vh`)、画面は `flex-direction:column` で status/header を上・tab-bar/home-indicator を下に固定、間の content を `flex:1` で伸縮。**固定設計高ブロックを上下中央寄せして上下に死に空白を作る実装を禁止**。仕上げに **幅 375/393/430 + 高さ 667/812/932 の各 3 点**で横スクロール/見切れ/重なり/上下空白の regression を必須チェック (1 点だけで OK としない)。詳細 [docs/PHASE-3-SUB-RULES.md](./docs/PHASE-3-SUB-RULES.md) 規約 10。
20. **token-dead でも実アイコン必須・glyph 代替禁止 (v0.8.6 P46)**: `get_design_context` が返す `https://www.figma.com/api/mcp/asset/<uuid>` は **PAT 不要で 7 日間 `curl` 可能** (`image/svg+xml`)。token-dead でも可視アイコン/ベクターは**必ず実 SVG を curl 取得して使う**。Unicode glyph / 絵文字 / テキスト「i」での代替は**禁止**。色可変アイコンは `mask:url(svg)` + `background-color:currentColor` で active/inactive 追従。「取得不能」と decisions に書く前に**必ず 1 本 curl して HTTP/Content-Type を確認** (未検証の不能宣言を禁止)。詳細 [docs/PHASE-5A-PRE-FLIGHT.md](./docs/PHASE-5A-PRE-FLIGHT.md) 手順 1.5。
21. **データ窓口 (service seam) + フロント状態完全実装 (v0.8.7 P51)**: 全ドメインデータは単一 `@Injectable({providedIn:'root'})` service 経由。**store/component が `*.mock.ts` を直 import するの禁止** (mock を import 可なのは service だけ)。service は `Observable`/`Promise`/`resource` の async 契約で返し、mock→HTTP は service 本体差し替えのみで呼び出し側不変。store は `data/loading/error` の 3 状態 signal、テンプレは 3 状態対応。`src/environments/environment.ts`(`apiBase` 空可) + `provideHttpClient()` を bootstrap に常設。**バックエンド非依存のフロント状態 (タブ/ナビ active・画面間の選択/入力フロー・トグル ON/OFF を localStorage 永続) は“後で”にせず今すべて実装し spec で証明** (stub 放置は UI 層の作り直し罠)。詳細 [docs/PHASE-3-SUB-RULES.md](./docs/PHASE-3-SUB-RULES.md) 規約 12。
22. **共有 store は消費される + 画面跨ぎ spec (v0.8.7 P48)**: 画面横断状態は store に書くだけでなく **consumer 画面が store から読む**こと。consumer が `signal(MOCK_*)` を持って store を迂回するの禁止。生やした computed は必ずテンプレで bind (未消費 computed = 断線サイン)。**「producer 画面で選択→store→consumer 画面に反映」を 1 本の画面跨ぎ spec で実証**必須 (1 画面 N→N だけでは P48 を検出不可)。詳細 規約 10。
23. **ナビ先全実ルート + 生成コードに内部語禁止 (v0.8.7 P49/P50)**: tab/router/プログラム遷移先は全て `app.routes.ts` に実在 (Figma にデザイン無いタブは最小スタブ画面で実ルート化、`**` redirect で握り潰さない = P49)。納品コードのコメント/識別子に Skill 内部語 (`P42` `U9` `reg約`、enforcement 番号、`Figma 本家`、`req 5/6` 等) を**出さない** (経緯を知らないチームが読める中立語のみ。内部語は LEDGER/decisions.md へ = P50)。詳細 規約 13/14。
24. **フォームファクタ判定（mobile / desktop）必須 (v0.8.9 P53)**: Phase 0/1 で対象 frame の幅を見て **mobile (<600px) / desktop・web (≥1024px) / tablet (600–1023=流動で近い方)** を判定し decisions.md に明記。**enforcement 17/19 (P42/P44/P47 の端末枠・100dvh・showcase 中央寄せ・360–430/667–932 帯) は form-factor=mobile の時のみ適用**。**desktop の時は端末枠・showcase・縦長スマホ中央寄せを一切出さない**: `app.scss :host { display:block; width:100%; min-height:100dvh; }`(scale/影/角丸枠なし)、レイアウトはデザインの chrome (上部ナビバー and/or 左サイドバー) を**永続シェル component** 化＋content 領域、固定 px 容器を使わず max-width + fluid grid、検証は **幅 1280 / 1440 / 設計幅** の 3 点で横スクロール/見切れ regression ゼロ。大量データ領域 (テーブル/カード/一覧) は `@for` データ駆動 (データ窓口/store/spec は不変)。注記: desktop デザインを真にモバイル対応にするには別途モバイル Figma が必要 (P42 のタブレット注記と同様、勝手にモバイル版を捏造しない)。詳細 [docs/PHASE-3-SUB-RULES.md](./docs/PHASE-3-SUB-RULES.md) 規約 15。

---

## ルール（散らかり防止）

1. 新規 div の塊を作らない。必ず Phase 2 で承認された共通コンポーネントを使う
2. `tokens.json` 以外のスタイル値を直書きしない。例外は Vision 診断後の最終 1〜2px 詰めだけ
3. 1 画面につき新規ファイル数は最小化。共通化候補が見つかったら Phase 2 に逆フィードバック
4. ループ内で型エラー／lint 警告を残さない。「動けば後で」は禁止
5. Phase 1, 2 の承認ゲートをスキップしない
6. 5 周回っても閾値に届かない場合は、潔く諦めて差分レポートを出す

---

## アンチパターン

- **【筆頭・P30】pixel 一致のために繰り返しを固定 div で hardcode する** → 「カンプの dump」であってアプリではない。注文 3 件は `OrderItem` 1 個 + 配列 3 件 + `@for`。5 件なら 5 件出る構造にする
- 繰り返し検出 (detect-repeats.py) をスキップして手で並べる (P31)
- データモデル (`interface` + mock 分離) を作らず component にテキスト直書き (P32)
- 静的レンダリングのみで interaction を実装しない (P33)
- 全画面を Phase 2 抜きで一気に作る → コード散乱の主因
- ループを無制限にする → データ次第で件数が変わるので画面合成では pixel 閾値判定しない
- pixel diff だけで判定する → success metric の主軸は実運用品質 (B1)

---

## MCP 障害時のロールバック

1. **最後に合格した状態を保全**: 直近の合格スクショ (`./.figma-build/app/<screen>.png`)、diff、改善ログ (`./.figma-build/loops/<screen>.md`) を残す
2. **作業中ファイルを commit せず stash も避ける**: `git diff > ./.figma-build/wip-<screen>.patch` で patch 保存
3. **REPORT.md に「MCP 障害で中断」と中断画面・残課題を記録** し、ユーザに引き継ぎ
4. MCP 復旧後は 5-B の途中からではなく **5-A から再実行**（state とスクショの整合を取り直すため）

---

## 関連 Skill との役割分担

| Skill | 役割 |
|---|---|
| `figma-design` | Figma 読み取り（`get_design_context`, `get_variable_defs` 等）と Code Connect 仕込み |
| **`figma-app-builder`（本 Skill）** | 共通コンポーネント抽出と画面実装ループ |
| `playwright-lackeyjb` | 実装後の Visual Regression baseline 生成と CI ゲート |

---

## 補助スクリプト

本 Skill 同梱の `scripts/pixelmatch-diff.js` をプロジェクトの `scripts/` にコピーして使用する。セットアップ手順は [`INSTALL.md`](./INSTALL.md) §2-1。

```bash
cp -r ~/.claude/skills/figma-app-builder/scripts ./scripts
cd scripts && npm install && cd ..
node scripts/pixelmatch-diff.js figma.png app.png diff.png
# stdout: {"diffPixels": 1234, "totalPixels": 304500, "diffPercent": "0.41"}
```

寸法が一致しない場合は `exit 2` でエラー終了する。Figma 側のスクショサイズに合わせて app 側をリサイズしてから差分を取ること。

---

## docs/ をいつ読むか

- 各 Phase に着手する直前に対応する `docs/PHASE-*.md` を Read する
- サブエージェントへの分担時は `docs/PHASE-*.md` も併せて prompt に渡す
- 同じ phase で複数 iter を回す場合、毎回再読する必要はない
- **失敗パターン参照**: 既知の落とし穴は `LEDGER.md`（Pattern P1-P41）を都度確認
