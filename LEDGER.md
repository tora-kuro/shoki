# figma-app-builder Failure Pattern Ledger

empirical-prompt-tuning Skill 規約に従って維持する **per-target-prompt** の failure pattern ledger。
新しい iter で `General Fix Rule` が既存エントリと一致したら、まず「なぜ前回の fix が
recurrence を防がなかったか」を investigate してから新エントリを作る。

---

## P1: internal-verb skip (内的動詞による暗黙スキップ)

- **Example**: Iter-1 で Phase 5-A 手順 0 に「画面の state 一覧化: ... 列挙してから実装計画を立てる」と書いた。サブは「state は無いと判断した」と内的に処理し、artifact を残さず手順 1 へ進んだ。結果: Dropdown を TagPill 3 つで実装するなど **state 不在による誤実装**。
- **General Fix Rule**: 内的動詞 (「列挙する」「分類する」「比較する」「診断する」「判定する」) は **artifact 出力 + ユーザー承認ゲート** に書き換える。「無い」と判断した場合も "default 1 件" や "該当なし" を明示記録させ、条件付きスキップを封じる。
- **Seen in**: Iter-2 (originally Iter-1 で挿入されたが効かなかった)
- **Iter-2 fix**: E1 / E2 / E3 / E5 で同パターンを一括対処 (artifact path + スキーマ + ゲートの 4 点セット)

---

## P2: renderer-as-truth (画面 renderer 出力を真実と看做す)

- **Example**: Welcome 画面の "baking-cheese" 背景写真は `get_screenshot` で表示されるが、REST API では `fills:[]` (空)。renderer の見た目を信用して download を試みても asset が取れず、Welcome の pixel diff が 65-76% で高止まり。
- **General Fix Rule**: 「Figma renderer (`get_screenshot`)」と「REST API (`/v1/files/:key/nodes` の `fills`)」は別系統。**両者を必ず cross-check** し、空 fills の image node を artifact に列挙させる。renderer のみでの判断を禁止。
- **Seen in**: Iter-2 (welcome は Iter-1 でも観測、Skill には反映できていなかった)
- **Iter-2 fix**: E3 (Phase 5-A 手順 1.5 として `asset-gaps/<screen>.json` を artifact 化)

---

## P3: shape-only component classification (見た目だけのコンポーネント分類)

- **Example**: Fried Rice 画面の "Additions" を、Phase 2 で TagPill (outline / filled variant) と分類した。実際は **Dropdown (single select, "Meer ▼")**。視覚的には pill 形だがインタラクションは全然違う。
- **General Fix Rule**: Phase 2 で **視覚軸 × 挙動軸の 2 軸** で分類。挙動軸 (`static` / `toggle` / `dropdown` / `modal` / `accordion` / `tab` / `form-control` / `link`) は `get_metadata` の `componentSet` / `variantProperties` / `interactions` を参照して判定。
- **Seen in**: Iter-2
- **Iter-2 fix**: E2 (Phase 2 手順 2 を 2 軸出力に置換)

---

## P4: literal-coords-everywhere (座標素朴コピー)

- **Example**: Fried Rice の Ingredients 4 枚を、Figma の x/y/width/height を `position: absolute` で素朴に再現。結果: 4 枚が均等配置にならず、間隔がバラバラに見える。
- **General Fix Rule**: Frame の `layoutMode` / `primaryAxisAlignItems` / `counterAxisAlignItems` / `itemSpacing` / `padding*` を artifact に出力させ、`layoutMode != NONE` は CSS Flex/Grid を強制。`layoutMode == NONE` のときのみ絶対座標を許可。
- **Seen in**: Iter-2
- **Iter-2 fix**: E5 (Phase 5-A 手順 1.6 として `layouts/<screen>.json` を artifact 化)

---

## P5: vague-completion-report (「だいたい合ってる」完了報告)

- **Example**: 画面実装後の Vision review で「ぱっと見 OK」「だいたい合ってる」で済ませ、Figma にあるが App に無い要素 (Latest Reviews, hero chip, Description 長文の一部) を見逃す。
- **General Fix Rule**: Vision diff レポートを **固定 JSON スキーマ** で出力させる (`missing_in_app` / `extra_in_app` / `text_mismatch` / `number_mismatch` / `element_count_check` / `layout_mismatch` / `order_mismatch` / `interaction_mismatch`)。`missing_in_app` と `element_count_check` に diff が残る限り「合格」を宣言不可。
- **Seen in**: Iter-2
- **Iter-2 fix**: E4 (Phase 5-B 手順 6 を固定スキーマに置換)

---

## P6: mode-ambiguous-metric (比較モード未宣言の閾値)

- **Example**: pixel diff% が「下絵 overlay 方式」では 2% でも合格、「本物 asset 実装」では Figma renderer に背景写真があると 20-80% でも正常。どちらのモードか宣言せずにループに入ると閾値が破綻。
- **General Fix Rule**: ループ開始時に `loops/<screen>.md` 冒頭 YAML で `mode (overlay|real-asset) / threshold_pct / layout_tolerance_px` を必ず宣言。未宣言ループ禁止。Phase 6 サマリに `mode × threshold` 内訳を必須記載。
- **Seen in**: Iter-2 (Iter-1 で「asset 欠落で 5%」とは書いたが、「現モードを宣言する手順」が無かった)
- **Iter-2 fix**: E6 (Phase 5-B 手順 0 を artifact + スキーマ化)

---

## P7: subagent-no-artifact-list (サブ完了報告に artifact path が含まれない)

- **Example**: 並列サブエージェントに画面実装を分担させると、各サブは「実装した」で完了報告するが artifact path リスト (新規 state.json, asset-gaps.json, layouts.json) を返さない。メインは検証手段がない。
- **General Fix Rule**: サブ dispatch 時の prompt に「完了報告に **作成した artifact path リスト** と **各 artifact のサマリ (件数 / 主要キー)** を必須項目化する」を明記。メインはそのリストを集計して Phase 6 サマリに反映。
- **Seen in**: Iter-2
- **Iter-2 fix**: R7 (ルール節 項目 7 として artifact 義務を明文化、サブ prompt の要求を含む)

---

## メタ規則 (ledger 自体の運用)

1. 新 iter で `General Fix Rule` が既存エントリと一致 → 「前回 fix が recurrence を防げなかった理由」を investigate してから新エントリを作る
2. 3 回以上 recurrence する pattern は **Divergence 兆候**。patch 続行ではなく Skill の構造書き換えに escalate
3. ledger は **per-target-prompt** (`figma-app-builder` 固有)。他 Skill との共有禁止
4. iter 番号は CHANGELOG.md の version と対応

---

## P8: vector / non-image asset 取りこぼし (E3 IMAGE-only バイアス)

- **Example**: FreshGo Detail 画面の地図上に表示される **緑の delivery route line (Figma node 1:220, type=VECTOR, 178.5×324)** が App に欠落。E3 の fills 乖離チェックは `fills[].type == 'IMAGE'` のみを走査しているため VECTOR を見逃した。
- **General Fix Rule**: E3 (fills 乖離チェック) を **IMAGE fill only** から **visible non-text node 全般** (VECTOR / BOOLEAN_OPERATION / LINE / REGULAR_POLYGON / IMAGE) に拡張する。または「Figma renderer の見た目で visible なすべてのレイヤーが App に再現されているか」のチェックリストにする。
- **Seen in**: Iter-3
- **v0.4.0 fix**: E3 拡張 (F5)

---

## P9: OS chrome diff 計上 (real-asset mode の本質的問題)

- **Example**: FreshGo 3 画面で pixel diff% が 5-22% と算出されたが、その主因の 5-10pt は **Status Bar (時刻 9:41 + signal/wifi/battery icons)** の意図的欠落。OS chrome は実機 OS が描画するためアプリ側では再現すべきでない要素。
- **General Fix Rule**: real-asset mode の pixel diff 評価で **mask_regions** を宣言できるようにする。デフォルトで Status Bar (top 0..44px) と Home Indicator (bottom 778..812px) を除外領域として扱う。pixelmatch スクリプトに座標範囲を渡せる機能拡張も必要。
- **Seen in**: Iter-3
- **v0.4.0 fix**: E4 / E6 に `mask_regions` フィールド追加 (F4)

---

## P10: REST API 0 件 fallback path 欠如 (Community duplicate)

- **Example**: FreshGo は Component instance を多用しているが `/v1/files/:key/components` と `/component_sets` が **0 件** を返す。Community duplicate は Components がローカル import されていないため。E2 の自動挙動判定 (dropdown / modal / etc.) が機能せず、手動推測 + `unknown` フォールバックに頼った。
- **General Fix Rule**: E2 自動判定の代替経路を Skill 本文に明示する。具体的には:
  1. 各 instance node の `componentId` を取得 (REST API or `get_metadata`)
  2. `componentId` を元 file (Community origin) から逆引き
  3. variantProperties / interactions を辿る
  4. 上記が全部 fail なら手動推測 + `unknown` (現状)
- **Seen in**: Iter-3
- **v0.4.0 fix**: E2 に代替経路を追加 (F1)

---

## P11: overlay-eats-image (overlay が image を暗くする)

- **Example**: FreshGo Home Banner の `.overlay { inset: 0; mix-blend-mode: multiply; opacity: 0.25 }` がアイス画像にも被って **画像が一律暗く** なる。CSS stacking で overlay が image より上にきていた (image に z-index 明示が無いと負ける)。
- **General Fix Rule**: overlay / mix-blend-mode を含む Banner / Card 内では:
  1. image の z-index を明示的に **overlay より上** にする (例: image=2, overlay=0)
  2. overlay の inset を **image 領域に被らない部分だけ** に絞る (`inset: 0 50% 0 0` 等)
  3. Vision diff の `blend_mode_check` で `image_visible: false` を検出
- **Seen in**: Iter-4
- **v0.5.0 fix**: F10 (Phase 5-B Vision diff に `blend_mode_check` 追加)

---

## P12: iconify-cdn-approximation (Iconify CDN は雰囲気止まり)

- **Example**: BottomNav の Home / Orders / Bookmark / Profile を Iconify CDN (`api.iconify.design/mdi:cart-outline.svg` 等) で代用したが、Figma の original icon は形が違う。Cart, Bookmark, 顔 (Profile) の差異が顕著。
- **General Fix Rule**: Phase 5-A 手順 1.7 として **Figma original icon を SVG export して使う義務**。Iconify / Material Icons / FontAwesome 等の汎用 library は最終手段。
- **Seen in**: Iter-4
- **v0.5.0 fix**: F9 (Phase 5-A 手順 1.7 新設、`scripts/export-figma-svgs.py` 同梱)

---

## P13: implicit-asset-usage (実装と manifest の乖離無検出)

- **Example**: assets-manifest.json には正しい src が書かれているが、実装の `<img src="/assets/xxx.png">` が別のハッシュを参照していても気付かれない。
- **General Fix Rule**: Phase 5-A 手順 1.8 として **lint-asset-usage.py** で実装内の `<img src>` と manifest を突合。Vision diff スキーマに `image_src_check` 欄を追加 (ok / wrong_asset / missing)。
- **Seen in**: Iter-4
- **v0.5.0 fix**: F7

---

## P14: gap-padding-drift (auto-layout の値が CSS と乖離)

- **Example**: `layouts.json` には Figma の auto-layout が `itemSpacing: 8 / paddingLeft: 16` 等で記録されているが、実装側で CSS `gap: 12px` のように値ズレが起きても気付かれない。
- **General Fix Rule**: Phase 5-A 手順 1.8 として **lint-gap-padding.py** で実装 SCSS の値と layouts.json を突合。
- **Seen in**: Iter-4
- **v0.5.0 fix**: F8

---

## P15: screen-wide-diff-only (局所差が画面全体 diff で隠れる)

- **Example**: Home 画面全体の pixel diff は 21.91% だったが、その主因は OS chrome 領域。Banner / BottomNav / Place card の局所差は画面全体平均に埋もれて見えない。
- **General Fix Rule**: 共通コンポーネントごとに bbox crop して per-component pixel diff を出す。`scripts/per-component-diff.py` を Phase 5-B 手順 7 として追加。画面 diff 5% 以下でも特定コンポの diff が 20% 等突出していたら局所修正対象。
- **Seen in**: Iter-4
- **v0.5.0 fix**: F11

---

## P16: transform-and-pattern-dropped (Figma の transform と背景 pattern を取りこぼし)

- **Example**: FreshGo Banner で `1:145 image-6OdsMgrVr-transformed 1` が Figma 上で `-scale-y-100 rotate-180` (= 左右反転) されている + 背景に `1:140 Pattern` (緑の柄画像、mix-blend-screen) が乗っている。App は **どちらも実装せず**、結果としてアイス画像が反対向き + 単色 gradient 背景になった。
- **General Fix Rule**: image / vector node を `<img src>` で配置するだけでなく:
  1. **`relativeTransform`** (Figma REST API の 2×3 matrix) または design_context の Tailwind class (`-scale-*` `rotate-*` `skew-*`) を読み取って CSS `transform` に反映
  2. **1 frame 内に複数の image layer (背景 pattern + 前景 object)** がある場合、両方を実装。`position: absolute; z-index` で重ね順を明示
  3. Vision diff の `transform_check` と `background_layer_check` で機械的検証
  4. 共通コンポ (Banner / Card / Hero 等) には `imageFlipped` / `patternSrc` / `imageTransform` の input を持たせる
- **Seen in**: Iter-4.5
- **v0.5.1 fix**: F12 (Phase 5-A 手順 1.65 + Vision diff schema 2 欄追加)

---

## P17: mobile-only-viewport-on-desktop (`:host` width 未固定で widget 広がり)

- **Example**: FreshGo の home/onboarding/detail 画面はすべて `:host { display: block }` のみで width 未指定。デスクトップブラウザ (1280px) で開くと、`<app-root>` がブラウザ全幅まで広がり、Top Categories や Banner などの flex 要素も同様に広がってバラバラに見える。
- **General Fix Rule**:
  1. **各画面の `:host` に必ず `width: $viewport-width` (375px 等) を入れる**。モバイル前提アプリの基本
  2. styles.scss に **desktop showcase mode の media query** を入れる: `@media (min-width: 500px) { body { background: #f5f5f5; } app-root { width: 375px; box-shadow: 0 0 24px rgba(0,0,0,.08); } }`
  3. 業界標準で Storybook viewport plugin / Chromatic などと同じ思想 (モバイル UI を左寄せ + 余白で見せる)
- **Seen in**: Iter-5
- **v0.5.2 fix**: F13

---

## P18: fixed-vs-sticky-for-bottom-nav (BottomNav の `position: fixed` で全幅化)

- **Example**: Home 画面の BottomNav と Home Indicator を `position: fixed; bottom: 0; left: 50%; transform: translateX(-50%)` で実装。desktop showcase mode (app-root が左寄せ 375 幅) でも、`fixed` は **viewport (ブラウザ全幅)** 基準のため、画面の中央 = ブラウザ中央に広がってアプリと整合しない。
- **General Fix Rule**:
  1. BottomNav / Home Indicator / モーダルなど "常に下/上に貼り付く" 要素は **`position: sticky`** を第一選択
  2. `sticky` は親 (この場合 `:host` = app-root) 基準で動くため、左寄せされたアプリにも追従
  3. `fixed` を使うのは「ブラウザ全幅 viewport を意図的に占めたい」場合のみ (例: 通知バー)
- **Seen in**: Iter-5
- **v0.5.2 fix**: F14

---

## P19: gradient-direction-guess (Figma の `to-b` / `to-r` を CSS angle に勘で変換)

- **Example**: Figma の `bg-gradient-to-b from-[#5dcb6a] to-[#4faf5a]` (= 上から下、180deg) を、CSS で `linear-gradient(135deg, ...)` (斜め) と書いてしまった。結果、Banner に縦帯のような濃淡が出て Figma と違う見た目に。
- **General Fix Rule**: Tailwind / Figma の direction keyword を CSS angle に正確にマッピング:
  - `to-t` = 0deg / `to-tr` = 45deg / `to-r` = 90deg / `to-br` = 135deg / `to-b` = **180deg** / `to-bl` = 225deg / `to-l` = 270deg / `to-tl` = 315deg
  - Phase 5-A 手順 1.65 (transform 抽出) と同じく、gradient 方向も「素朴な実装で `135deg` をデフォルトに置かない」を Skill 規約化
- **Seen in**: Iter-5
- **v0.5.2 fix**: F15

---

## P20: image-api-wrong-endpoint (元 asset と renderer 経由を混同)

- **Example**: FreshGo の Banner illustration (1:145) を `/v1/files/:key/images` で取得 → **緑背景込みの RGB PNG** が返る。Figma 上では透明背景で見えるのに、App ではアイスの周りに緑のハロー (縁) が浮く。
- **原因**: Figma REST API には 2 経路ある:
  - `/v1/files/:key/images` → **アップロードされた元 asset の S3 URL** (元画像のまま、Figma の演出未適用)
  - `/v1/images/:key?ids=:nodeId&format=png` → **Figma renderer がレンダリングした PNG** (RGBA、blend mode + 透過適用済み)
- **General Fix Rule**: 画像 asset 取得は **renderer 経由 (`/v1/images`)** を第一選択。`/v1/files/:key/images` は元 asset を直接欲しい場合 (CDN 配信向け等) のみ使う。
- **Seen in**: Iter-6
- **v0.5.3 fix**: F18 (Phase 5-A 手順 1.5 の優先順位を改訂、`fetch_rendered_images()` を同梱スクリプトに追加)

---

## P21: overlapping-elements-flattened (重なる要素を flex / grid に展開してしまう)

- **Example**: Figma で Slide Indicator (1:146 top=301) が Banner (1:139 top=191 h=142) の **内側下端** (y=110 in Banner) に重なって配置されている。App では Banner と Slide Indicator を flex column で並べてしまい、Slide が Banner の **外** (下) に出る。
- **General Fix Rule**: Phase 5-A 手順 1.67 として **overlapping elements 抽出義務** を新設:
  1. 各画面の top-level node の bbox を総当たり比較
  2. 座標が重複する組を `./.figma-build/overlaps/<screen>.json` に列挙
  3. 実装側は親に `position: relative`、子に `position: absolute + z-index` で重ねる
  4. **flex/grid で平坦化しない**
- **Seen in**: Iter-6
- **v0.5.3 fix**: F17

---

## P22: magic-number-in-page-local-text (Figma 本家テキストをマジックナンバー / 独自文言に置換)

- **Example**: Figma Place Card の "4.8 reviews" を、Phase 5-A のサブが page-local 実装するときに `reviewsCount = '230'` の input + `({{ reviewsCount() }})` template で「`4.8 (230)`」と表示した。`230` はサブが Figma 構造から推測した架空の数 (= マジックナンバー)。Figma 本家には数字なし、`reviews` という単語だけ。
- **General Fix Rule**: page-local コンポの表示テキストはサブが勝手に意訳しない:
  - Figma 本家のテキストを `get_design_context` の出力から **機械的にコピー**
  - 変数化したい場合は input の default value に **Figma 本家の値** を入れる (例: `reviewsLabel = 'reviews'`)
  - マジックナンバー (230 / 100 / 等のサブが勝手に決めた数値) を template にハードコードしない
- **Seen in**: Iter-3 で発見 (F6)、Iter-7 で正式 fix
- **v0.5.4 fix**: Phase 3 サブ規約に「テキストは Figma 本家を機械的コピー」を明記

---

## P23: host-height-unbounded + app-root-stretches (`:host` と `app-root` がペアで height 未固定)

- **Example**:
  1. (P23-a) FreshGo Home の `:host { width: 375 }` のみで height 未指定 → `.screen` の min-height 100vh 由来で `:host` が 812 を超えて伸び、下に余白
  2. (P23-b) `:host { height: 812 }` を入れても、`styles.scss` の **`app-root { min-height: 100vh }`** が残っていると、デスクトップ高さまで app-root が伸びて :host (812) との差が下余白として残る
- **General Fix Rule**: **`:host` と `app-root` の両方** を `$viewport-height-base` (812) に固定する。片方だけは不十分:
  ```scss
  // 画面コンポーネント
  :host { width: $viewport-width; height: $viewport-height-base; overflow-y: auto; }
  // global styles.scss
  @media (min-width: 500px) {
    app-root { width: $viewport-width; height: $viewport-height-base; overflow: hidden; }
  }
  ```
  - BottomNav / Home Indicator は `:host` の中に置き、`position: sticky` で下に貼り付かせる
- **Seen in**: Iter-7 (両ケース)
- **v0.5.4 fix**: F20 (両方含む)

---

## P24: skill-md-bloat-without-modularization (累積反映で SKILL.md が膨張、サブの cognitive load 急増)

- **Example**: figma-app-builder v0.2.0 → v0.5.4 で 9 iter 累積反映、SKILL.md が 200 行 → 350 行、Phase 5-A は 10 手順、サブ規約は 8 項目に肥大。blank-slate サブが読む時の cognitive load が増大し、新規 unclear point が出続けて convergence しない。
- **General Fix Rule**: 累積 6 iter 程度を超えたら **モジュール化**:
  1. SKILL.md は entry point (200 行以内) に絞る
  2. Phase-specific 詳細は `docs/PHASE-*.md` に分割
  3. **必須 enforcement (横串)** は SKILL.md に inline 残置
  4. 各 docs/ への参照表 (ナビゲーション) を SKILL.md に置く
  5. サブへの分担 prompt では「対応する `docs/<phase>.md` も Read」を明示
- **Seen in**: Iter-8
- **v0.6.0 fix**: Variant exploration による structural refactor

---

## P25: vector-type-not-detected-needs-svg-export (ELLIPSE/VECTOR を PNG で取って形が崩れる)

- **Example**: FreshGo / Foodly の onboarding decorative ring (5:33 / 5:34 / 5:35、type=ELLIPSE で内側透過の環) を `/v1/images?format=png` で取得 → bbox の中だけが PNG に焼き付けられて **ring の一部 (半円)** しか出ない。Figma renderer は表示するが、app では「緑半円が浮いてる」状態に。
- **Cause**: agent が node の `type` を見ずに「全部 PNG renderer で OK」と判断する。`ELLIPSE` / `VECTOR` は **内側 transparent + 外側 clip** が前提のため SVG でないと再現不能。
- **General Fix Rule**: REST API の `type` フィールドを **機械的に分類** して自動振り分け:
  - `IMAGE` fill 持ち → PNG renderer (`/v1/images?format=png&scale=2`)
  - `ELLIPSE` / `VECTOR` / `LINE` / `STAR` / `REGULAR_POLYGON` / `BOOLEAN_OPERATION` / `RECTANGLE`(no IMAGE) → SVG export (`/v1/images?format=svg`)
  - Skill 同梱の `scripts/classify-and-fetch-assets.py` で agent が自動実行可
- **Seen in**: Iter-2 (真の Iter-2、v0.7.0 で見落とした enforcement)
- **v0.7.1 fix**: F31 (Phase 5-A 手順 1.5 を type 機械分類 + 自動取得に書き換え)

---

## P26: image-position-flex-instead-of-absolute (画像の絶対座標を flex/gap で並べてしまう)

- **Example**: Foodly Popular card の Hotdog / Donut / Fries 画像が Figma で `rel=(250, 202) 144×144` のような **絶対座標** で配置されている (card 右上にはみ出す)。Iter-1 サブは card 内で flex / gap で並べたため、画像がテキストに被ったり card 中央に縮小されたりした。
- **Cause**: Phase 5-A の layouts.json は親 Frame の auto-layout を記録するが、**個別 IMAGE/VECTOR の絶対座標は記録していなかった**。実装側に「絶対座標を使え」という指示がない。
- **General Fix Rule**: `asset-classified.json` の `rel_x / rel_y / w / h` を **そのまま CSS `position: absolute` で使う** ことを義務化。
- **Seen in**: Iter-2
- **v0.7.1 fix**: F30 (Phase 5-A 手順 1.5 の出力に座標を含める + 実装ルール明示)

---

## P29: z-index-ignored (Figma children 順を z-index に反映してない)

- **Example**: Foodly Onboarding で 3 つの ring (緑/黄/赤、Figma z-8/9/10) が bike illustration (Figma z-6) よりも **layer order で上** なのに、App では bike が手前にきて ring が C 字に欠ける。
- **Cause**: `generate-absolute-layout.py` が `position: absolute` を出すが、**Figma の children index (= z-order)** を z-index に変換していなかった。agent は z-index を任意に decide してしまい、結果として overlay 関係が崩れる。
- **General Fix Rule**: `generate-absolute-layout.py` に **children walk 時の出現順を `z_index` として記録 + 出力 SCSS に `z-index: N` を含める** を追加。Figma の layer order をそのまま CSS z-index に焼く (1 対 1 対応)。
- **Seen in**: Iter-2 続き
- **v0.7.3 fix**: F34 (generate-absolute-layout.py 改修、`z_index` フィールド追加)

---

## P28: rough-placement-trap (agent が手で「flex / gap でおおよそ並べる」素朴実装)

- **Example**: Foodly dash の Popular card 内 Hot Dog 画像 (Figma 絶対座標 `rel=(231,369) 199x199 + rotate(15.56deg)`) を、agent が「card の中で flex 配置 + 画像は右側」と素朴に組んだ。結果、画像が text に被って "frankfurter" の上に Hot Dog 画像が重なる。
- **Cause**: Phase 5-A 手順 1.5 で artifact (asset-classified.json) に rel 座標は出ているが、**「これを CSS にどう落とすか」の機械的手順** が Skill に無く、agent の解釈に任されていた。
- **General Fix Rule**: Skill 同梱の `scripts/generate-absolute-layout.py` を実行して、**SCSS rules と HTML 骨組みを機械的に生成**する義務を Phase 5-A 手順 1.53 として明文化。agent は出力された rule をコピーするだけで Figma 通りの絶対座標が当たる。「rel_x/y を flex / gap で並べる」を Skill レベルで禁止。
- **Seen in**: Iter-2 続き
- **v0.7.2 fix**: F33 (Phase 5-A 手順 1.53 + `scripts/generate-absolute-layout.py` 同梱)

---

## P27: clips-content-ignored (Figma の `clipsContent: false` を実装で再現してない)

- **Example**: Popular card は Figma で `clipsContent: false` (= 画像が card からはみ出てよい)。Iter-1 サブは card 全体に `overflow: hidden` を当てて画像を card 内に閉じ込めた。
- **General Fix Rule**: layouts.json に `clipsContent: bool` を追加抽出し、実装側は `clipsContent: false` なら `overflow: visible` を CSS で適用。
- **Seen in**: Iter-2
- **v0.7.1 fix**: F32 (Phase 5-A 手順 1.6 に clipsContent 追加)

---

## P30: pixel-chasing-causes-hardcode (pixel 一致を追って繰り返しを固定 div で焼く)

- **Example**: Cart 画面の注文 3 件 (Noodles / Fruits Salad / Curry) を **3 個の固定 div** で
  絶対座標焼き付け実装。`generate-absolute-layout.py` が「228 個の固定 div」を出す方向に
  Skill が進化していた。pixel 一致には効くが「デザインカンプの dump」であって実運用アプリ
  ではない。運用者の指摘「ただのハードコーディング、アプリで使えない」。
- **Cause (divergence)**: success metric が pixel diff% だったため、Skill 全体が
  「見た目を 1:1 で写経する」最適化に収束した。3 回以上の recurrence + 設計方向の誤り =
  divergence。patch でなく **構造書き換え (v0.8.0)** に escalate。
- **General Fix Rule (v0.8.0 divergence rewrite)**:
  1. success metric を **実運用品質** (データ駆動 / 再利用 / 保守性 / interaction / a11y) に再定義
  2. pixel diff% を補助指標に降格 (component 単体 ≤3%、画面合成は閾値判定しない)
  3. 繰り返しは **1 component + データ配列 + `@for`**。固定 div で焼くのを Skill レベルで禁止
  4. 「pixel 一致のために hardcode」をアンチパターン筆頭に明記
- **Seen in**: Iter-1〜Iter-10 で累積進行 (v0.7.x で頂点)
- **v0.8.0 fix**: B1 (success metric 再定義) / F40 (Phase 2 全面改稿) / 構造書き換え

---

## P31: repeats-not-detected (繰り返しパターンを検出せず手で並べる)

- **Example**: Phase 2 が「2 軸分類」だけで、画面内の繰り返し (注文リスト / カード群) を
  機械検出する手順が無かった。agent は繰り返しを「内的に判断」して全部手で並べ、
  結果として固定 div の羅列になった (P30 の上流原因)。
- **General Fix Rule**: Phase 2 手順 1 に `scripts/detect-repeats.py` 実行を必須化。
  name 連番 / 子 type 構成 / bbox 等間隔のヒューリスティックで繰り返し group を機械検出し
  `.figma-build/repeats.json` に出力 + 承認ゲート。「繰り返し無し」も `repeats: []` を明示記録
  (内的スキップ封じ、P1 と同型)。
- **Seen in**: Iter-10 で divergence 分析中に判明
- **v0.8.0 fix**: F40 (Phase 2 手順 1 + `scripts/detect-repeats.py` 新規同梱)

---

## P32: no-data-model (データモデルを作らず component にテキスト直書き)

- **Example**: 繰り返し単位の差分 (title / price / image / qty) を `interface` 化せず、
  component template に Figma 本家のテキストを直書き。将来 API 差し替え不可、テスト不可、
  「5 件目を足す」が手作業のコピペになる。
- **General Fix Rule**: Phase 2 手順 2 で繰り返し単位の差分 = データフィールドを抽出し、
  `src/app/<feature>/models/<name>.model.ts` (interface) と `<name>.mock.ts` (Figma 本家値) を
  **分離生成**。component は `input<Model>()` で受け、テキスト/数値/画像をハードコードしない。
  分離理由: mock を将来 HTTP service / store に差し替える時 component と model を触らずに済む。
- **Seen in**: Iter-10 で divergence 分析中に判明
- **v0.8.0 fix**: B3 (Phase 2 手順 2 + Phase 3 規約 0)

---

## P33: static-only-no-interaction (静的レンダリングのみで interaction を実装しない)

- **Example**: 数量 +/- ボタン・ナビボタン・トグルを「見た目だけ」配置し、押しても
  何も起きない。Figma カンプの静止画を HTML 化しただけで、アプリとして操作できない。
- **General Fix Rule**: Phase 3 規約 0.5 で基本 interaction を必須化:
  数量 +/- は `signal` で実増減、ボタンは `(click)` で `router.navigate` / `output()`、
  トグルは状態反映、合計は `computed()` で追従。「静的レンダリングのみ」を禁止。
  Phase 6 完了報告に実装 interaction 一覧を inline 必須。
- **Seen in**: Iter-10 で divergence 分析中に判明
- **v0.8.0 fix**: B4 (Phase 3 規約 0.5 + Phase 6 必須項目)

---

## P34: scripts-not-synced (既存 project の scripts/ が stale なまま旧 script が走る)

- **Example (F35)**: `setup-skill-project.sh` が既存 project では何もせず abort していたため、
  v0.7.x で同梱した script が古いまま残り、Phase で旧ロジックが走る。どの version の
  script かも判別不能だった。
- **General Fix Rule (F35-F39 由来)**:
  - **F35**: 既存 project でも `cp -f` で skill scripts/ を毎回 force 同期 +
    `scripts/.skill-version` sentinel (0.8.0)。Phase 0 に `--sync-scripts` を明記
  - **F36**: `_tokens.scss` と `tokens.scss` 両方作る重複バグを解消 (`_tokens.scss` のみ正)
  - **F38**: 全 Python scripts に `--token` / `--file-key` CLI fallback
    (`os.environ.get(...) or args.token`、sandbox で env が読めない時用)
  - **F39**: clean は `rm -rf` でなく `find <dir> -type f -delete` ベース (sandbox 対応)
- **Seen in**: Iter-10 (v0.7.x 運用中の script 系欠陥)
- **v0.8.0 fix**: F35 / F36 / F38 / F39 (setup-skill-project.sh + 全 scripts 改修)

---

## P35: single-screen-no-model (単一画面の表示データをテキスト直書き)

- **Example**: v0.8.0 で home/cart は真にデータ駆動になったが、**detail 画面** は
  `<h1>Noodles</h1> <span>$12.5</span> <p>Spicy...</p>` をテンプレに直書きし
  model/mock を作らなかった。「繰り返しが無い = データ分離不要」と判断したのが原因。
  将来 API 差し替え不可・テスト不可・別商品表示が手作業コピペ。
- **Cause**: Phase 2 が「繰り返し検出 → データ駆動」に最適化された結果、
  `repeats: []` の単一画面は model 分離の対象外、という誤った二分法が生まれた。
  P32 (no-data-model) と同型だが「単一エンティティ」という抜け道で再発。
- **General Fix Rule**: `repeats: []` でも画面の表示データ (title/price/desc/image/kcal 等)
  を必ず `<screen>.model.ts` + `<screen>.mock.ts` に分離。「リストが無い = データ分離不要」
  を明示的に NG。単一エンティティは `input<Dish>()` か signal で受ける。
  component への `readonly title = 'Noodles'` ベタ書き禁止。
- **Seen in**: Iter-11 (独立コードレビュー)
- **v0.8.1 fix**: U9 (Phase 2 手順 2.5 + SKILL.md 必須 enforcement 14 番)

---

## P36: no-shared-state (画面横断状態を画面ごとに mock + リテラル埋め)

- **Example**: cart 件数 badge が Home / Detail / Cart の 3 画面に出るが、画面ごとに
  別々の mock を握り `<span class="badge">2</span>` とリテラル埋めしていた。
  Cart で qty を変えても他画面の badge が同期しない。ユーザー情報・選択カテゴリも同様。
- **Cause**: Phase 2 が「1 画面内の繰り返し」しか見ておらず、**複数画面で共有される
  同一データ** という横串の概念が無かった。各サブが画面単位で実装すると分断される。
- **General Fix Rule**: 複数画面共有データは `@Injectable({providedIn:'root'})` +
  signal store (`CartStore.items = signal([]); count = computed(...)`)。全画面が
  `inject(CartStore)` + `cartStore.count()` を購読。Phase 2 手順 5.5 で
  「複数画面に登場する同一データ」を `shared-state.json` に artifact 化 (検出義務)。
- **Seen in**: Iter-11 (独立コードレビュー)
- **v0.8.1 fix**: U10 (Phase 3 規約 10 + Phase 2 手順 5.5 + SKILL.md enforcement 15 番)

---

## P37: logic-without-spec (ロジック component に spec が無い、TDD 違反)

- **Example**: spec が cart 1 枚のみ。qty stepper / cart 集計 / 各画面 component に
  `*.spec.ts` が無く、`CLAUDE.md` global「TDD で開発する」に違反。データ駆動が
  機械的に検証されない (N 件 mock → N 描画 が回帰で守られない)。
- **Cause**: Phase 3 サブ規約 1 (TDD) が「最小テスト」止まりで、ロジック保有
  component への spec 必須が enforcement 化されていなかった。
- **General Fix Rule**: `computed()`/signal `update`/ハンドラを持つ component・store は
  `*.spec.ts` 必須。最低 3 観点 (①N mock→N 描画 ②computed 追従 ③境界値)。
  presentational component は任意。Phase 6 完了条件に spec カバレッジ集計を追加。
- **Seen in**: Iter-11 (独立コードレビュー、CLAUDE.md TDD 違反)
- **v0.8.1 fix**: U11 (Phase 3 規約 11 + Phase 6 完了条件)

---

## P38: fullsize-vector-misread-as-bg (full-size 装飾 Vector を背景と誤認しスキップ)

- **Example**: Detail 画面の背景にある **斜め装飾 Vector** (画面いっぱいの斜線 /
  blob / テクスチャ) が `classify-and-fetch-assets.py` の「full-size = ただの背景色
  だからスキップ」ヒューリスティックで拾われず、App で平坦な単色背景になった。
- **Cause**: 背景か装飾かを **node の大きさ (full-size か否か)** で判定していた。
  full-size でも VECTOR / BOOLEAN_OPERATION は装飾であり SVG 化が必要。
- **General Fix Rule**: 背景か装飾かは **fill type で機械判定** (size で判定しない):
  RECTANGLE+SOLID単色 → 単色背景 skip / RECTANGLE+GRADIENT|IMAGE → 背景画像 PNG /
  VECTOR・BOOLEAN_OPERATION → full-size でも装飾 SVG export。
  `classify-and-fetch-assets.py` を fill type ベースに改修、size ヒューリスティック削除。
- **Seen in**: Iter-11 (独立コードレビュー)
- **v0.8.1 fix**: U12 (classify-and-fetch-assets.py + Phase 5-A 手順 1.5)

---

## P39: repeat-unit-internal-coords-drift (繰り返し 1 単位の内部座標ずれ)

- **Example**: 繰り返し component (OrderItem 等) の内部で **dish 画像が card 左上から
  飛び出す装飾配置** が Figma 通りにならず、card 中央に縮小されたり text に被ったり。
  v0.8.0 で「generate-absolute-layout.py は非繰り返しのみ」と書いた設計の穴。
- **Cause**: 「繰り返しは `@for` で並べる」を **外側 (リストコンテナ) だけ** でなく
  カード内部にも適用してしまい、内部のはみ出し装飾の絶対座標が機械的に取られなかった。
  P28 (rough-placement-trap) が繰り返しカード内部で再発。
- **General Fix Rule**: 外側 (リストコンテナ) は `@for` + flex/grid。**繰り返しの
  1 単位 (カード) の内部** は `generate-absolute-layout.py` を **その 1 instance の
  node id に対して実行**して絶対座標を正確に取り、出力をカード component の `.scss`
  に貼る。「container には当てない / 1 カード内部には当てる」を node 種別で区別。
- **Seen in**: Iter-11 (独立コードレビュー)
- **v0.8.1 fix**: U13 (Phase 2 手順 3.5 + 手順 4 明確化)

---

## P40: approval-gate-blocks-noninteractive (承認ゲートが非対話実行で詰まる)

- **Example**: SKILL.md 必須 enforcement #1 / Phase 1 手順 4 / Phase 2 手順 6 /
  Phase 5-A 手順 0 は「ユーザー承認なしに次手順へ進むの禁止」と無条件に書く。
  blank-slate サブ単独実行 (CI / 非対話 sandbox) には承認者がいないため、
  サブはここで判断が宙吊りになり停止する。
- **Cause (なぜ v0.8.1 で再発を防げなかったか)**: 3 観点で調査:
  1. **代替記述が docs 深部にすらない** — `非対話` / `noninteractive` / `自走` /
     `decisions.md` という語が SKILL.md・docs 全体に **1 つも存在しなかった**。
     位置が下すぎる以前に **記述自体が無い**。Skill は完全に対話前提でしか
     書かれていなかった (Iter-1 の O2/O3 自走メモは v0.6.0 modular rewrite で消失)
  2. **条件文の弱さではない** — 「非対話なら代替」という弱い wording すら無く、
     無条件の「進むの禁止」だけが存在した
  3. **empirical の checklist が承認ゲートを一度もテストしていない** —
     ITER-11.md / ITER-12.md の requirements に非対話承認の項目が無いため、
     U9-U13 (code 品質) の修正中に承認ゲートを触る理由が発生しなかった。
     = patch でなく **構造 (最上位 enforcement への一元化 + checklist 追加)**
     で焼かないと再発し続ける systemic gap
- **General Fix Rule**: 非対話実行時は (a) 承認対象を artifact 出力
  (b) 判断根拠を完了報告に明記 (c) `.figma-build/decisions.md` にレビュー可能な
  形で記録 — の 3 点をもって承認ゲート通過とみなす。これを SKILL.md 本文の
  **最上位 enforcement (16 番)** に一元明文化し、各 Phase doc の承認ゲート箇所
  からはそこを参照させる (記述を一箇所に集約、位置を最上位へ)。empirical の
  checklist にも非対話承認の critical 項目を追加 (テストされない限り再発する)。
- **Seen in**: Iter-11, Iter-12 (**再発**: Iter-11 で同一指摘が出たが v0.8.1 で
  反映されず、上記 Cause の通り「記述自体が無い」+「checklist 未テスト」が原因)
- **v0.8.2 fix**: U14 (SKILL.md enforcement 16 番 + Phase 1/2/5-A 承認ゲート箇所を
  参照に統一 + ITER-13.md critical 追加)

---

## P41: token-dead-mcp-fallback-not-proceduralized (token 失効時の MCP-only fallback が手順化されていない)

- **Example**: `FIGMA_TOKEN` が 403 で失効すると REST 系 Python script
  (`classify-and-fetch-assets.py` 等) が全滅。Iter-12 サブは MCP の
  `get_design_context` が返す token-free asset URL を curl + `get_metadata` の
  各 node から fill type を手動 classify することで凌いだが、Skill は
  PHASE-5A 手順 1.5 で「分類が漏れたら手動追記可」止まりで、この MCP-only 経路が
  **正規手順になっていなかった** (最終手段の手動追記としてしか書かれていない)。
- **Cause**: F38 の `--token` CLI fallback は「**token は有効だが** env が読めない」
  ケース用で、REST 経路はそのまま使える。token-dead は「**token そのものが 403**」で
  REST 経路が CLI fallback でも復旧不能 — 両者が混同され、token-dead 専用の正規
  代替フロー (MCP-only) が存在しなかった。
- **General Fix Rule**: PHASE-1 (token 取得箇所) に token-dead 判定
  (`curl /v1/me` が 403) を明記。PHASE-5A 手順 1.5 に正式 fallback 4 ステップ:
  ①403 検出で token-dead 判定 ②`get_design_context` の token-free URL を
  curl download ③fill type は `get_metadata` の各 node から v0.8.1 U12 の
  分類ロジック (SOLID単色→skip / GRADIENT|IMAGE→png / VECTOR|BOOLEAN→svg) を
  人手適用 ④`asset-classified.json` を手動構築 — を「正規の代替フロー」と明記
  (「最終手段の手動追記」から格上げ)。F38 と token-dead は別経路と明示区別。
- **Seen in**: Iter-12
- **v0.8.2 fix**: U15 (PHASE-1 token-dead 判定節 + PHASE-5A 手順 1.5 の正式
  fallback 4 ステップ + SKILL.md Phase ナビ近くに 1 行参照 + ITER-13.md critical 追加)

### P42: showcase-host-specificity-trap (device frame を global `app-root` 要素セレクタに書き `:host` に負ける)

- **Example**: ユーザーが PC ブラウザのスクショで「横長 iPad 状の巨大ラウンド枠の
  左上に幅 400px の中身が張り付く」崩れを発見。サブは「規約 9 (place-items:center
  + device frame) で修正済み」と自己申告していたが実描画は崩れたまま
  (empirical の鉄則「サブの自己申告 ≠ 実態」の実例)。
- **Cause**: device frame の寸法を global `styles.scss` の `app-root { width:... }`
  (**要素セレクタ = 特異度 (0,0,1)**) に書いていた。Angular CLI 生成の `app.scss`
  既定 `:host { width:100%; height:100% }` (**特異度 (0,1,0)**) が常に勝ち、
  `app-root` は全幅 (横長) のまま。競合しない `border-radius`/`box-shadow`/
  `::before`/`overflow` だけ適用され全幅横長枠が描かれ、画面 component の
  `:host{width:$viewport-width}` で中身だけ 400px 縦列が左上に固定。
  規約 5 (F20) は「画面 component の :host」を想定し、**app-root 自身の app.scss
  の :host との特異度衝突を想定していなかった** = 設計階層が逆 (端末寸法を
  画面側に固定し枠を app-root に当てていた)。
- **General Fix Rule**: 端末の物理寸法 (幅/高さ/角丸/ノッチ/影/縮小 fit) は
  **app-root コンポーネント自身の `app.scss` の `:host`** が唯一所有する。
  global `styles.scss` に `app-root { ... }` を書くことを**禁止** (必ず `:host`
  に書く = 同一要素・同一特異度で競合が原理的に起きない)。画面 component の
  `:host` は `width:100%; height:100%` で枠を埋めるだけ ($viewport-width を
  固定しない)。中央寄せは body の `display:grid; place-items:center` のみ。
- **Seen in**: Iter-14 (ユーザー実機スクショで発見)
- **v0.8.3 fix**: 規約 5 を「端末寸法は app-root が所有、画面は枠を埋めるだけ」に
  全面改稿 + 特異度トラップ (`:host` (0,1,0) > `app-root` (0,0,1)) を明記。
  規約 6/9 を `app.scss :host` 参照に統一、global `app-root{}` 禁止を明文化

### P43: test-harness-fully-denied-no-static-proof (Vitest 実行まで不能な最悪環境の代替証明手順が無い)

- **Example**: Iter-14 hold-out で Bash が test 系まで全面 deny され、Vitest /
  ng build / lint が機械実行不能。spec.ts は完全作成済みだが「green を実証」
  できず critical #9/#11 を partial 申告。
- **Cause**: Skill は「Bash test 系**以外** deny 時は Vitest を primary proof」
  までは想定 (B1) するが、**test 系まで deny される最悪ケースの静的代替証明**
  (spec を成果物として提出 + computed の代数を decisions に明記) が PHASE 群に無い。
- **General Fix Rule**: 非対話 checklist / PHASE-6 に「test 実行不能時は
  (a) spec.ts を成果物として提出 (b) N→N / computed 追従 / 境界値の期待値計算を
  decisions.md に代数で明記 (c) 型は手レビュー結果を報告」を静的代替証明として
  明記。Skill 欠陥というより環境制約だが手順化で partial→○ に収束。
- **Seen in**: Iter-14
- **v0.8.3 fix**: PHASE-6-REPORT.md と非対話 enforcement に静的代替証明節を追記

### P44: reference-width-frozen-no-phone-band-fluidity (Figma 幅を固定値扱いし機種幅差で崩れる)

- **Example**: ユーザーが「iPhone で機種ごとにサイズが違う。500px 以下なら
  自動対応されるくらいの柔軟性はある?」と確認。調査すると freshgo の
  `special-card` が `.sc-frame { width:171px; height:244px }` と**基準幅 400px
  前提の固定 px** で、内部 child も全て固定 px。grid セルは伸縮するのにカード
  だけ 171px 固定 → 広い機種 (430) で隙間、狭い機種 (360) ではみ出し。
- **Cause**: 規約 / U13 (繰り返し 1 単位の内部を絶対座標で再現) と
  `generate-absolute-layout.py` が **固定 px のみ** を出力していた。Figma 幅を
  「固定値」として扱い、「基準値 (機種帯 360〜430 で流動すべき)」という観点が
  Skill に無かった。showcase (規約 9) は機種クラス間 (PC/タブレット) のみ論じ、
  **スマホ機種内の幅差**は誰も担保していなかった。
- **General Fix Rule**: Figma 幅は**基準値**。画面内部は flex/grid 1fr/%/clamp
  で組み、コンテナ幅を固定 px にしない (固定 px は本質的絶対サイズ要素=
  アイコン/ボーダー等のみ)。繰り返し 1 単位の内部は固定 px でなく
  **`width:100%; aspect-ratio:基準W/基準H` + child を基準幅に対する %** で出す
  (`generate-absolute-layout.py --mode percent`)。仕上げに **幅 375/393/430 の
  3 点スクショ** で横スクロール/見切れ/重なり regression を必須チェック
  (1 幅だけで OK としない)。
- **Seen in**: Iter-14 (ユーザー確認質問から発覚)
- **v0.8.4 fix**: PHASE-3 規約 10 (画面内部の流動化 + 機種幅チェック) 新設、
  `generate-absolute-layout.py` に `--mode percent` 追加、PHASE-2 手順 3.5
  (U13) を percent mode 参照に更新、SKILL.md enforcement 19 追加、
  freshgo `special-card` を % + aspect-ratio に改修し 375/393/430 で実証

### P45: hand-scaffold-not-ng-serve-valid (Bash不可で手組みした angular.json/tsconfig が CLI 既定の最小スキーマを欠き起動しない)

- **Example**: Iter-15 で完成した meter-app を実際に `npm i && ng serve` した所、
  4 連続で起動失敗: ①serve `buildTarget`/build `configurations` 欠落で
  `Schema validation failed: must have required property 'buildTarget'` ②
  `tsconfig` が spec をビルド除外せず `Cannot find name 'expect'` ③
  `stylePreprocessorOptions.includePaths:["src"]` 欠落で
  `@use 'styles/tokens'` が `Can't find stylesheet to import` ④
  `polyfills:["zone.js"]` 欠落で実行時 `NG0908: requires Zone.js` = **画面真っ白**
  (ビルドは通るので最も発見が遅れた)。
- **Cause**: Skill Phase 0 は setup-skill-project.sh (内部で `ng new`) が走る
  前提で、`ng new` が自動付与する angular.json/tsconfig の必須設定を列挙して
  いなかった。enforcement 20 (Bash deny → Read+Write 手 scaffold) は許容しつつ
  「手 scaffold が満たすべき最小スキーマ」を未定義 → サブは TS/SCSS は正しく
  書けても **CLI 既定の足回り設定を落とし、しかも token-dead+browser MCP 無しで
  起動検証ができず partial で素通り**。Skill「自己申告 ≠ 実態」の構造的死角。
- **General Fix Rule**: 手 scaffold した Angular project は (1)serve buildTarget+
  build configurations (2)polyfills zone.js (3)stylePreprocessorOptions.
  includePaths (4)tsconfig の spec exclude の 4 点を必須とし、**完了条件を
  「`npm i && ng serve` が HTTP 200 + DOM に `app-root` 描画」** に格上げ。
  Bash も browser MCP も全面 deny の時のみ 4 点充足を decisions.md に明記し
  partial (enforcement 18 準拠)。ビルド通過 ≠ 起動成功を明文化。
- **Seen in**: Iter-15 (実起動で発覚、ユーザーが「みせて」と要求し parent が
  実際に serve したことで判明 = 実運用検証の価値の実例)
- **v0.8.5 fix**: SKILL.md Phase 0 に「Bash 不可時の hand-scaffold 最小スキーマ」
  節 (4 点 + 起動検証完了条件) を新設。meter-app で 4 修正を適用し
  `:4205` で HTTP 200 + 描画を実証済み
- **v0.8.5 追補 (P45 拡張)**: hand-scaffold angular.json は **public/ asset glob**
  (`{"glob":"**/*","input":"public"}`) も必須 (無いと `/icons/*.svg` 等が 404)。
  Phase 0 最小スキーマ節の 4 点目に追記 (= 実質 5 点)

### P46: token-dead-glyph-fallback-when-icons-actually-fetchable (token失効を理由に実アイコンを諦め glyph 代替で出荷)

- **Example**: Iter-15 の meter-app で TabBar 4 アイコン・info「i」・月リストが
  全て Unicode glyph (◷🧾💳☰/≣/"i") 代替。decisions.md は
  「token-dead blocks REST SVG export; MCP CDN urls are 7-day, uncurlable」と記載。
  ユーザーがスクショで「アイコンが違う、引いてこれるよね?」と指摘。parent が
  `get_design_context` の `https://www.figma.com/api/mcp/asset/<uuid>` を
  `curl` した所 **HTTP 200 / `image/svg+xml` で普通に取得でき**、glyph 代替は
  完全に不要だった。
- **Cause**: サブが「token-dead = アイコン取得不可」と誤って一般化し、
  さらに「MCP asset URL は uncurlable」と未検証の思い込みで decisions.md に
  記録 → glyph 代替を「許容される fallback」として正当化。Skill の PHASE-5A
  token-dead fallback は写真/装飾の分類は手順化していたが、**「MCP asset URL
  (token 不要・7日有効) は curl 可能であり、アイコンも実ベクターで取得必須」**
  を明記していなかった。「自己申告 ≠ 実態」+ 未検証の不能宣言。
- **General Fix Rule**: `get_design_context` が返す `figma.com/api/mcp/asset/...`
  は **PAT 不要で 7 日間 curl 可能**。token-dead でもアイコン/ベクターは
  **必ず実 SVG を curl 取得して使う**。Unicode glyph / 絵文字 / テキスト「i」
  等での代替は **禁止** (背景装飾が無くても、可視アイコンは実物必須)。
  色可変が要るアイコンは `mask: url(svg)` + `background-color: currentColor`
  で active/inactive を追従。「取得不能」と書く前に必ず 1 本 curl して
  HTTP/Content-Type を確認 (未検証の不能宣言を禁止)。
- **Seen in**: Iter-15 (ユーザーがスクショ指摘 → parent が curl 検証で判明)
- **v0.8.6 fix**: PHASE-5A 手順 1.5 に「MCP asset URL は token 不要で curl 可、
  アイコンは glyph 代替禁止・実 SVG 必須」を明記。SKILL.md enforcement 20 追加。
  meter-app の TabBar/info-i/month-list を実 SVG (mask+currentColor) に差し替え
  実証

### P47: vertical-fluidity-fixed-design-height-gaps (設計高さ固定で機種高差に上下空白)

- **Example**: ユーザーが「812 で書いてるが iPhone 14 だと上下に空白が空く。
  上に詰めるのが普通?」と指摘。app shell が `height:100vh` で、`100vh` は
  モバイルブラウザの動的 chrome を含まず端末高差で隙間/ズレ。
- **Cause**: P44 (横の流動化) は規約化したが **縦の流動化** が未規約。
  設計の固定高 (812) を基準に `100vh` で組むと、機種高さ (SE 667 / 14 844 /
  Max 932) で上下に死に空白が出る。中央寄せで固定高ブロックを置く実装も同類。
- **General Fix Rule**: app shell は `height:100dvh` (fallback `100vh`)。
  画面は `display:flex; flex-direction:column`、status/header を上に、
  tab-bar/home-indicator を下に固定、間の content 領域を `flex:1` で伸縮
  (overflow は content がスクロール)。**固定設計高ブロックを上下中央寄せして
  上下に空白を作る実装を禁止**。余剰高は content 領域が吸収 (短い画面で
  下タブ上に空きが出るのは正常。上下分断の死に空白とは別)。仕上げに
  **高さ 667 / 812 / 932 の 3 点**でも横同様に regression チェック。
- **Seen in**: Iter-15 (ユーザー指摘)
- **v0.8.6 fix**: PHASE-3 規約 10 を「横 + 縦の流動化」に拡張 (100dvh /
  flex-column / 上下固定 / content flex / 高さ 3 点チェック)、SKILL.md
  enforcement 19 を更新。meter-app app.scss を `100dvh` 化し iPhone 14
  (390×844) で上下空白解消を実証

### P48: shared-store-created-but-not-consumed (store は作るが消費側が握り潰す)

- **Example**: 独立 Angular レビューで meter-app の `ReadingsStore` が
  `pickedValue`/`pickedDelta` を computed しているが **どのテンプレートからも
  読まれず**、Check 画面が `signal(MOCK_CHECK_*)` を直注入して store を迂回。
  upload で選んだ値が Check に反映されない (画面間フロー断線)。
- **Cause**: U10 (shared store) は「store を `@Injectable` で作る」までしか
  規約化しておらず、「**consumer 画面が store から読む**」「未消費 computed
  禁止」「**画面跨ぎ spec で producer→consumer を実証**」が抜けていた。
  spec も 1 画面の N→N (規約 11) のみで、画面跨ぎ断線を検出できなかった。
- **General Fix Rule**: producer は store に書き consumer は store から読む
  (自前 mock 迂回禁止)。生やした computed は必ずテンプレ bind。
  「producer 画面で選択→store→consumer 画面に反映」を 1 本の画面跨ぎ spec
  で必須実証。
- **Seen in**: Iter-15 後 (独立レビューで判明)
- **v0.8.7 fix**: 規約 10 に P48 節追加、SKILL enforcement 22、PHASE-6
  完了チェックに「store 消費 + 画面跨ぎ spec」追加

### P49: dead-nav-targets (ナビ先がルート未定義で wildcard 握り潰し)

- **Example**: meter-app `tab-bar` が `/receipts /payments /account` に
  link するが `app.routes.ts` に未定義。`** → readings` で 4 タブ中 3 つが
  無言で Readings に戻る (ユーザーは壊れたと感じる)。
- **Cause**: Figma に該当画面デザインが無いタブの扱いが未規約。wildcard
  redirect が欠落ルートを隠蔽。
- **General Fix Rule**: 全ナビ遷移先を実ルート化。デザイン無しは最小
  スタブ画面 (status/nav(title)/「準備中」/tab/home-indicator) で実在させる。
  `**` で握り潰さない。
- **Seen in**: Iter-15 後
- **v0.8.7 fix**: 規約 13 新設、SKILL enforcement 23、PHASE-6 チェック追加

### P50: skill-vocabulary-leaks-into-delivered-source (Skill 内部語が納品コードに漏れる)

- **Example**: meter-app ソースに `Figma 本家` `reg約` `req 5/6` `P42` `U9`
  等 Skill 工程語のコメントが多数。経緯を知らないチームには意味不明のノイズ。
- **Cause**: Skill が pattern ID/enforcement 番号で自己言及する文化が、
  生成コードのコメントにそのまま転写されることを禁じていなかった。
- **General Fix Rule**: 納品コードのコメント/識別子はドメイン中立語のみ。
  pattern ID・`reg約`・enforcement 番号・`Figma 本家`・`req N` を出さない
  (内部語は LEDGER/CHANGELOG/decisions.md に書く)。
- **Seen in**: Iter-15 後
- **v0.8.7 fix**: 規約 14 新設、SKILL enforcement 23、PHASE-6 チェック追加

### P51: rebuild-trap-no-data-seam (mock 直読み・async 不在で後から作り直し)

- **Example**: 独立レビュー判定「store が `MOCK_*` 直 import、HTTP/async/
  loading/error 皆無 = 本番準備度 3/10。見た目は出荷可能に見えるが UI 殻」。
  後でデータ層を足すと UI 側ごと作り直しになる構造。
- **Cause**: Figma にバックエンドが無いのは当然だが、Skill は「後で処理層を
  足すときに 0 から作り直しにならない足場」を規約化していなかった。
  かつ PHASE-6 が「UI 殻である」スコープを正直に宣言せず誤認を招いた。
- **General Fix Rule**: 全データを単一 service 経由 (store/component の
  mock 直 import 禁止)、service は async 契約、store は 3 状態、
  `environment`+`provideHttpClient()` 常設。フロント完結状態は今完全実装。
  PHASE-6 に「UI 殻 + 窓口。本番には実 API/認証/env/CI/e2e が別途必要」の
  スコープ宣言 + 本番ギャップ表を必須出力。
- **Seen in**: Iter-15 後 (独立レビュー)
- **v0.8.7 fix**: 規約 12 新設、SKILL enforcement 21、PHASE-6 にスコープ
  宣言節 + チェック追加

### P52: hollow-test-harness (spec を書くが一度も実行せず出荷 / 流行ランナーを選び版マトリクスで自滅)

- **Example**: meter-app の spec 群は内容は妥当だったが、scaffold が
  `@analogjs/vitest-angular` を**版固定も lock も実行検証もせず**同梱。
  実際に走らせると ①ESM config を CJS require で死亡 ②analog 最新が Vite6
  API 参照で vitest1.6(Vite5) と major 不整合 ③jsdom 欠落 ④analog builder が
  schema.json 欠落で起動不能 ⑤"No test suite found" — と**多段で全滅し、
  テストが一度も走っていなかった**。従来「spec は静的に妥当」と完了報告して
  いたものは中身が空 (U11/P43/P48 の spec 必須は土台が無く形骸)。
- **Cause**: (a) テストランナーに**最も尖った/速い**ものを選び、Skill/
  framework が所有しない第三者接着剤の独立版ドリフトに依存。(b) scaffold が
  「spec を書く」で止まり**一度も実行せず lock もしない**ため `npm i` が
  非互換 latest に流れる。(c) 完了判定が「spec が存在/静的に妥当」を許容し
  実行 green を要求していなかった。(d) 副次: 未使用の seam が infra
  (HttpClient 等) を**先行注入**し、unit test が provider 不在で落ちる。
- **General Fix Rule (言語非依存・抽象)**:
  1. **テストランナーは“その stack の枯れた標準”を選ぶ**(stack の公式
     ツールが所有 or エコシステム標準で Node/headless で動くもの)。
     最新/最速/流行を既定にしない。例(あくまで例示): Angular→Jest
     (jest-preset-angular) or CLI Karma / React・Vue→framework 既定
     (Vitest/Jest) / Flutter→`flutter test` / iOS→XCTest /
     Django→pytest。**stack に対する標準を選ぶ**。
  2. **「書いた」でなく「実行して green」で検証**。scaffold 時に
     テストコマンドを**実際に1回実行し green になるまで版を詰め、
     lock ファイルを commit**して二度と浮かせない。未実行のテスト依存を
     同梱して完了としない。
  3. **PHASE-6 完了ゲート**: テストコマンドが**実際に走って green** で
     あること。「spec を書いた / 静的に妥当 / 通るはず」を完了主張に
     使うの禁止。Bash 全面 deny で実行不能な時のみ P43 の静的代替
     証明を使い、**green と偽らない**。
  4. 未使用の seam は infra を先行注入しない(使う時に注入)。
- **検証済み known-good (Angular18, 例示用)**: `jest@^29` +
  `jest-preset-angular@^14` + `@types/jest@^29`、`jest.config.js`
  (preset / setupFilesAfterEnv / jsdom / moduleNameMapper でパスエイリアス
  / transform に tsconfig.spec.json) / `tsconfig.spec.json`
  (extends, types:[jest,node], include spec, exclude:[]) /
  `setup-jest.ts` = `import {setupZoneTestEnv} from
  'jest-preset-angular/setup-env/zone'; setupZoneTestEnv();` /
  package.json `"test":"jest"`。vitest/analog は不使用。
  → meter-app で **4 suites / 11 tests 全 green** を実証
  (画面跨ぎ P48 spec 含む)。
- **Seen in**: Iter-15 後 (独立レビュー → 実テスト実行で多段顕在化)
- **v0.8.8 fix**: SKILL Phase 0 の hand-scaffold 節を stack 非依存の
  「枯れた標準ランナー + 実行 green 検証 + lock commit」に改稿、
  PHASE-6 に「テスト実行 green 必須・静的妥当を完了主張に使うの禁止」
  ゲート追加、enforcement 18 を「実行 green」に強化

### P53: form-factor-not-detected (モバイル前提ルールをデスクトップ Figma に誤適用)

- **Example**: HRMS (Human Resource Management) の **1728px 幅デスクトップ**
  Figma を渡された。Skill v0.8.x は端末枠 `:host`(P42)・`100dvh` phone
  シェル(P47)・showcase 中央縦長枠・幅 360–430 帯チェック(P44) を全画面に
  無条件適用しており、デスクトップ業務アプリ (上部ナビ + プロフィール
  バナー + Quick Actions + カードグリッド) に「縦長スマホ枠で中央寄せ」を
  かけると致命的に崩れる。
- **Cause**: Skill が food/UIキット/検針/EC/OTP と **すべてモバイル**で
  鍛えられ、フォームファクタという観点自体が無かった。規約 5/6/9
  (P42/P44/P47) が「モバイル時のみ」ではなく無条件ルールになっていた。
- **General Fix Rule**: Phase 0/1 に **フォームファクタ preflight** を新設。
  対象 frame 幅で **mobile (<600) / desktop・web (≥1024) / tablet
  (600–1023=流動で近い方)** を判定し decisions.md に明記。規約 5/6/9 を
  **form-factor=mobile でゲート**。desktop ブランチ: 端末枠/showcase/
  100dvh-phone/縦長中央寄せを一切出さず、`:host{width:100%;
  min-height:100dvh}`、デザインの chrome (上部ナビ and/or 左サイドバー) を
  永続シェル component 化＋content 領域、固定 px 容器禁止 (max-width +
  fluid grid)、検証は幅 1280/1440/設計幅 の 3 点。データ駆動/データ窓口/
  store/spec/実アイコン/内部語禁止/PHASE-6 正直化は form-factor 非依存で
  不変。**desktop→真モバイル対応は別 Figma 必須** (P42 タブレット注記と
  同様、モバイル版を捏造しない)。
- **Seen in**: Iter-15 後 (ユーザーがデスクトップ HRMS を投入)
- **v0.8.9 fix**: SKILL enforcement 24 新設 + 17/19 を「mobile 時」に明確化、
  PHASE-1 にフォームファクタ preflight、PHASE-3 規約 15 (desktop シェル) 新設、
  CHANGELOG v0.8.9。hrms-app で desktop ブランチを実装し実証

### P54: desktop-file-mixes-multiple-chromes (1 ファイルに複数の chrome があり単一シェル前提が崩れる)

- **Example**: HRMS desktop で Dashboard/Leave は**上部ナビ**、Employee
  Management/Details は**ダーク左サイドバー＋上部検索バー**＝実質2つの
  コンソールデザインが1ファイルに同居。規約 15「デザインの chrome を
  永続シェルに」は単一 chrome 前提だった。サブは2シェルを作りかけ、
  enforcement 24 のシェル永続と衝突しかけた。
- **Cause**: 規約 15 が「chrome は1つ」を暗黙前提にしていた。
- **General Fix Rule**: desktop Figma が複数 chrome を含む時は、(a) ビルド
  指示で**永続シェルにする chrome を1つ designate** (b) ログイン後の全
  content をその1シェル内の `<router-outlet>` に入れる (c) 他 chrome の
  ナビ項目は**実ルート/スタブ**として表に出す (d) この分岐を decisions.md
  に記録。2シェルを作らない (シェル永続を壊す)。
- **Seen in**: Iter-15 後 (HRMS desktop)
- **v0.8.10 fix**: 規約 15 に「複数 chrome 時は単一永続シェルを designate」
  節を追記

### P55: cross-page-spec-needs-real-routes (producer の router.navigate が provideRouter([]) で unhandled rejection)

- **Example**: 画面跨ぎ spec (P48) で producer が `router.navigate([...])`
  する action を `provideRouter([])` でテストすると、同期 store assertion は
  通るが Vitest 「Unhandled Rejection: Cannot match any routes」が出て
  flake 要因に。
- **Cause**: P48 spec ガイダンスが `provideRouter([])` を例示し、producer の
  遷移先ルート未登録だった。
- **General Fix Rule**: 画面跨ぎ spec は producer が navigate する**全 path に
  最小実ルート** (`{ path, component: DummyHost }`) を登録する。
  `provideRouter([])` は producer が遷移しない場合のみ。
- **Seen in**: Iter-15 後 (HRMS)
- **v0.8.10 fix**: 規約 11 (spec) に画面跨ぎ spec のルート登録注記を追加

### P56: bash-partial-allowlist-third-state (P45 が「全許可/全拒否」の二値前提)

- **Example**: hand-scaffold 環境で `npx ng`/`curl`/`grep`/`find`/`mkdir` は
  許可されたが `&&` チェーン/`rm`/`file` 併用や多段パイプは拒否され、
  コマンド分割が必要だった。P45 は Bash「全許可 or 全拒否」の二値前提。
- **Cause**: P45 fallback が部分許可リストという第3状態を想定せず。
- **General Fix Rule**: P45 に「**部分許可**」第3状態を明記。1 Bash 呼び出し
  =1コマンド、`&&` チェーン/`rm`/`file` の併用を避け、多段は分割する。
- **Seen in**: Iter-15 後 (HRMS)
- **v0.8.10 fix**: SKILL Phase 0 P45 節に部分許可注記を追記

---

## Iter 履歴

- **Iter-1 (v0.2.0)**: operator 8 件 + structural review 10 件 = 18 件反映。Failure pattern は未抽出 (ledger 未作成)
- **Iter-2 (v0.3.0)**: 運用での enforcement gap 6 件 + Iter-2 新規盲点 8 件 = 14 件反映。Pattern P1-P7 を ledger に登録
- **Iter-3 (v0.4.0)**: FreshGo (3 画面) で v0.3.0 enforcement を verify。E5 (auto-layout Flex) は完全成功。新 findings F1 / F4 / F5 を反映、Pattern P8-P10 を ledger に追加
- **Iter-4 (v0.5.0)**: FreshGo Home の細部 (Banner overlay / icon / asset 紐付け / gap 値 / per-component diff) で 5 つの新 finding F7-F11 を発見。Pattern P11-P15 を ledger に登録。`scripts/export-figma-svgs.py` を同梱して F9 を実体化
- **Iter-4.5 (v0.5.1)**: Banner で「アイス画像の左右反転」「背景 Pattern」が取りこぼしと判明。F12 (transform / pattern 抽出義務) を反映、Pattern P16 を追加。Banner コンポに `imageFlipped` / `patternSrc` input を拡張
- **Iter-5 (v0.5.2)**: モバイル前提アプリのデスクトップ表示問題が浮上。F13 (desktop showcase mode) / F14 (sticky vs fixed) / F15 (gradient 方向) を反映、Pattern P17-P19 を追加。`styles.scss` の media query パターンを Skill 規約化
- **Iter-6 (v0.5.3)**: Figma 上では透明背景なのに App では緑背景が出る問題が浮上。REST API の取得経路 (`/v1/files/:key/images` vs `/v1/images?format=png`) の違いを判明。F18 / F17 を反映、Pattern P20-P21 を追加。`fetch_rendered_images()` / `chroma-key-bg-removal.py` を同梱スクリプトに追加
- **Iter-7 (v0.5.4)**: 「他の image も同じ問題」「`(230)` マジックナンバー」を指摘。F19 (全 image renderer 再取得) + F6 解消 (Figma 本家 text 機械コピー) を反映。Pattern P22 を追加。`scripts/refetch-as-rendered.py` を同梱
- **Iter-9 (v0.7.0 / 真の Iter-1)**: scenarios + checklist 事前固定 + blank-slate サブ dispatch の正攻法を初実施。accuracy 86.7%、critical 11/12。F25-F29 (sandbox-cwd / shared 閾値 / manifest producer / threshold matrix / cleanliness check) を発見
- **Iter-2 (v0.7.1)**: ユーザーが「ELLIPSE / VECTOR を見落とすのが根本原因」と指摘。F30 (image-positions artifact) / F31 (type 機械分類 + SVG 自動振り分け) / F32 (clipsContent 抽出) を反映。Pattern P25-P27 を追加。`scripts/classify-and-fetch-assets.py` を新規同梱
- **Iter-2 続き (v0.7.2)**: ユーザーが「Popular card 内画像が text に被る、Skill 自体に手法を焼け」と再指摘。F33 (絶対座標 SCSS の機械生成) を反映、Pattern P28 を追加。`scripts/generate-absolute-layout.py` を新規同梱。agent は SCSS rule の生成を機械化、解釈の余地ゼロに
- **Iter-2 続き 2 (v0.7.3)**: ring が bike の下に隠れる問題が浮上。F34 (Figma children 順 → z-index 自動変換) を反映、Pattern P29 を追加。generate-absolute-layout.py が `z-index: N` を出すよう改修
- **Iter-8 (v0.6.0)**: SKILL.md が累積で 350 行に肥大、blank-slate サブの cognitive load が convergence を阻害。Variant exploration として **structural refactor** を実施。SKILL.md を 200 行以内に圧縮 + `docs/PHASE-*.md` 6 ファイルに分割 + 横串 enforcement 7 項目を inline 残置。Pattern P24 を追加
- **Iter-10 → Iter-11 (v0.8.0 / divergence-level rewrite)**: 運用者が「Cart の注文 3 件を 3 個の固定 div で焼いた、ただのハードコーディングでアプリで使えない」と指摘。設計方向そのものの誤り (pixel 一致を success metric にしてきた) と判明 → **patch でなく構造書き換え**。B1 (success metric を実運用品質に再定義 / pixel% 補助降格) / F40 (Phase 2 を繰り返し検出 + データモデル抽出に全面改稿) / B3 (model+mock 分離) / B4 (基本 interaction 必須) / F35-F39 (script 系欠陥) / F41 (device frame mockup)。Pattern P30-P34 を追加。`scripts/detect-repeats.py` を新規同梱。`empirical/ITER-11.md` で実運用品質中心の checklist を固定
- **Iter-11 → Iter-12 (v0.8.1 / 構造的欠陥 6 件の規約化)**: Iter-11 の独立コードレビューで判明した 6 件 (detail テキストハードコード / 画面横断状態バラバラ / spec が cart 1 枚のみ TDD 違反 / Detail 背景斜め装飾 Vector 取りこぼし / 繰り返し component 内部の dish 画像位置ずれ / iPad で左上に小さく) を root cause レベルで規約化。U9 (単一画面も model/mock 分離) / U10 (画面横断 = shared signal store) / U11 (ロジック component に spec 必須) / U12 (full-size VECTOR を fill type で機械判定、背景誤認しない) / U13 (繰り返し 1 単位の内部を 1 instance node の絶対座標で正確に) / F41+ (showcase mode 中央寄せ強化)。Pattern P35-P39 を追加。`classify-and-fetch-assets.py` を fill type ベースに改修。`empirical/ITER-12.md` を作成
- **Iter-12 → Iter-13 (v0.8.2 / 非対話・token-dead 実行環境の fallback 正式化)**: Iter-12 で 2 件の unclear が表面化。承認ゲートが非対話実行で詰まる問題は **Iter-11 でも同一指摘が出た再発** で、調査の結果「非対話の代替記述が SKILL.md・docs 全体に 1 つも無い (Iter-1 の自走メモが v0.6.0 rewrite で消失)」+「empirical checklist が承認ゲートを一度もテストしていない」が root cause と判明 → 最上位 enforcement への一元化 + checklist 追加で焼く。U14 (非対話承認ゲート代替を SKILL.md enforcement 16 番に一元化、Phase 1/2/5-A を参照に統一) / U15 (token-dead 時の MCP-only fallback を PHASE-1 token-dead 判定 + PHASE-5A 手順 1.5 の正式 4 ステップに格上げ、F38 と別経路と明示区別)。Pattern P40 (Seen in: iter11, iter12)・P41 (Seen in: iter12) を追加。`empirical/ITER-13.md` を作成 (scenario 同一、checklist 28+critical 2 = critical 15 で immutable 固定)
- **Iter-13 → Iter-14 (v0.8.3 / showcase 特異度トラップの構造修正)**: Iter-13 は new-unclear 0 で clear (critical 15/15 ○)。Iter-14 を overfitting hold-out として **別 Figma `Xhf6YtbJU07DKCIeKBgs9f` (393×852、別 node 体系) を新規 project にゼロ実装** → 過学習 **なし** (固有前提依存 none、viewport frame 駆動・token-dead MCP-only・非対話 enforcement#16 が未知ファイルで汎化、accuracy 87.5% は -9.2pt で -15pt 以内)。並行してユーザーが PC 実機スクショで **showcase の :host 特異度衝突** を発見 (サブは「規約 9 で修正済み」と自己申告も実描画は崩れたまま = empirical「自己申告≠実態」の実例)。root cause = device frame を global `app-root` 要素セレクタ (0,0,1) に書き Angular CLI 既定 `app.scss :host` (0,1,0) に静かに負ける + 端末寸法を画面側に固定する設計階層の逆転。P42 (showcase-host-specificity-trap, Seen in: iter14)・P43 (test-harness-fully-denied-no-static-proof, Seen in: iter14) を追加。規約 5 を「端末寸法は app-root の app.scss :host が唯一所有、画面は width/height:100% で枠を埋めるだけ」に全面改稿、規約 6/9 を `:host` 参照に統一し global `app-root{}` 禁止を明文化。ユーザー確定方針「モバイル専用Web + PC中央スマホ枠」を規約 9 に明記
- **Iter-14 後 (v0.8.4 / 機種幅差の流動化)**: ユーザー確認質問から P44 (reference-width-frozen-no-phone-band-fluidity) 発覚。Figma 幅を固定値扱いし機種帯 (360〜430) で崩れる。PHASE-3 規約 10 (画面内部流動化 + 375/393/430 の 3 幅チェック) 新設、`generate-absolute-layout.py --mode percent` 追加 (% + aspect-ratio)、PHASE-2 手順 3.5 を percent mode 参照に更新、SKILL.md enforcement 19 追加。freshgo special-card を % 化し 375/430 実測で右端切れ解消を確認 (実測 396→345px)。**副次発見**: freshgo に過去 iter 再利用由来の重複 component tree (`app/screens/*` routed vs `app/{home,cart,detail}/*` shared) があり、最初に dead copy を編集して「修正が反映されない」を一度踏んだ → project 再利用時の重複検出を運用上注意 (新規 scaffold では発生せず、Skill 規約化は不要と判断)
- **Iter-15 (v0.8.4 / 新規ドメイン real-use 検証)**: 全く別ドメイン Figma `WCpjaU7pESST8rB5TRvQN4` (Electricity Meter Readings App) を新規 project にゼロ実装。**critical 15/15 ○、accuracy 97.5%、new-unclear 0、過学習痕跡 none** (cart/dish/order 等の食デリバリ固有語彙の漏れ無し、MonthCard/picker/toggle に汎化)。背景装飾は当該 file に存在せず (全 SOLID) → U12/P38 リスク非発生を確認。token-dead + Bash deny + browser MCP 無しの三重制約下で enforcement 16/17/18/19 が全て機能。**観測 (defect でない・非再発エッジ)**: token-dead かつ curl 不能環境では MCP CDN の icon-vector SVG が保存不能 → glyph 代替で対応 (背景装飾が無い file なら許容)。再発したら pattern 化を検討、現時点では ledger 記録のみ。収束: new-unclear Iter-13(0)/Iter-14(1→v0.8.3/4 fix)/Iter-15(0)、v0.8.4 は 3 ドメイン (food / hold-out UI kit / 検針) で汎化を実証 = **実質収束**
- **Iter-15 後 (v0.8.5 / hand-scaffold 起動可能性)**: ユーザーが「みせて/URL で」と要求し parent が meter-app を実際に `npm i && ng serve` した所、hand-scaffold の angular.json/tsconfig が CLI 既定の最小スキーマを欠き 4 連続で起動失敗 (P45)。**「ビルド通過 = 完成」ではなく「実際に起動して描画」までを完了条件にすべき**という構造的死角が、実運用検証 (ユーザーが見たがったこと) で初めて顕在化。4 点を root cause として SKILL.md Phase 0 に「hand-scaffold 最小スキーマ」節を新設、meter-app で `:4205` HTTP 200 + 描画を実証。教訓: empirical の blank-slate 検証は環境制約 (browser MCP 無し) で「起動」を踏めず partial 素通りし得る → **収束後も実機起動 (parent or ユーザー) を最終ゲートにする**
- **Iter-15 後 (v0.8.6 / 実アイコン必須 + 縦の流動化)**: meter-app をユーザーがスクショで 3 点指摘 — ①TabBar/「i」/月リストが Unicode glyph・絵文字代替 ②iPhone 14 で上下空白。parent が `get_design_context` の `figma.com/api/mcp/asset/<uuid>` を curl した所 **PAT 不要・HTTP 200・image/svg+xml** で取得でき、サブの「token-dead で SVG 不可・MCP CDN は uncurlable」は**未検証の誤った不能宣言**だった (P46)。縦は P44 で横のみ規約化し縦が抜けていた (P47)。PHASE-5A に「MCP asset は PAT 不要 curl 可・glyph 代替禁止・不能宣言前に必ず 1 本 curl 検証」、PHASE-3 規約 10 を縦 (100dvh/flex-column/上下固定/content flex/高さ 3 点) に拡張、SKILL enforcement 19 拡張 + 20 新設。meter-app を実 SVG (mask+currentColor) + 100dvh 化し iPhone 14 で実証。教訓: **「取れない/できない」と書く前に必ず最小 1 コマンドで実証する** (未検証の不能宣言が glyph 出荷の真因)。ユーザーの実機目視が 3 連続で実運用欠陥を炙り出しており、**実機レビューが最強の empirical チャネル**であることを再確認
- **Iter-15 後 (v0.8.7 / 本番準備度・作り直し防止)**: 「Angular プロ」のみ指示した白紙サブで meter-app を独立本番レビュー → 判定 **本番準備度 3/10 (プロトタイプ 8/10)**: store が mock 直読み・async/loading/error 皆無・Check が store 迂回で画面間フロー断線・タブ 3 本デッドリンク・Skill 内部語コメント漏れ。スコープ起因 (バックエンド不在は Figma の責務外) と真の構造欠陥を切り分け、後者を P48 (store 未消費)/P49 (デッドナビ)/P50 (内部語漏れ)/P51 (作り直し罠=データ窓口/3状態/env 不在 + PHASE-6 がスコープ非宣言) として規約化。規約 10 拡張 + 規約 12/13/14 新設、SKILL enforcement 21/22/23、PHASE-6 にスコープ宣言節 + 本番ギャップ表 + 5 チェック追加。教訓: **独立 blank-slate レビューは「見た目完成」の裏の構造欠陥 (作り直し罠) を炙り出す。Skill は“見た目≠出荷可能”を PHASE-6 で正直に宣言し、フロント完結状態は完全実装・データ供給だけ seam で差し替え可能にすべき**。meter-app への適用実証 + 白紙サブ検証 (ITER-16) は次工程
- **Iter-15 後 (v0.8.8 / 形骸テストハーネスの根絶)**: v0.8.7 の P48/P51 を meter-app に実装し、**実際にテストを走らせて検証しようとした所、テストが一度も実行できないと判明** (P52)。scaffold 同梱の vitest/analog が版固定/lock/実行検証なしで ESM・Vite メジャー・jsdom・builder schema 欠落と多段全滅。「spec は静的に妥当」という従来の完了報告が形骸だったと露見。ユーザー指摘「vitest でなくてもよいのでは」を受け、**stack 非依存の抽象規約**として「テストランナーは chosen stack の枯れた標準を選ぶ／scaffold 時に実行 green + lock commit／完了主張は実行 green が根拠で静的妥当を禁止」を P52 に規約化 (SKILL Phase 0 第6項・enforcement 18 強化・PHASE-6 ゲート)。検証: meter-app を Jest(jest-preset-angular) に置換し **4 suites/11 tests 全 green** (画面跨ぎ P48 spec・autoUpload 永続含む) を実機確認。併せて P48 (Check が store 消費)/P51 (ReadingsService 窓口・3状態・env・provideHttpClient)/P49 (受領/支払/アカウントを実スタブ route 化)/P50 (内部語コメント全除去) を実装し build green + ブラウザで画面跨ぎフロー実証。教訓: **「spec を書いた」は「テストが通る」では断じてない。流行ランナーより stack の枯れた標準。完了主張は必ず実行 green を根拠にし、未検証の不能/成功宣言を二重に禁ずる** (P45/P46 と同根の「実証してから言う」原則のテスト版)**
