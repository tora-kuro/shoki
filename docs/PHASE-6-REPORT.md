# Phase 6: 引き継ぎとレポート

> SKILL.md の Phase ナビゲーション表から参照される詳細手順。
> 必須 enforcement (空欄不可 / artifact 義務) は SKILL.md 本文を参照。
>
> **v0.8.0 B1**: success metric の主軸は **実運用品質**。pixel diff% は補助指標。
> 完了報告は ①データ駆動 ②再利用 ③保守性 ④interaction ⑤a11y を必須項目化する。

1 画面または全画面終了時に出力する。

---

## 完了レポート テンプレート

```markdown
## サマリ
- 画面数: N
- 共通コンポーネント追加: K 個 / 拡張: L 個 / Code Connect マッピング: J 個

## 実運用品質チェック (必須・空欄不可・主軸)
- データ駆動: [{screen, repeat_group, figma_count, component, rendered_via_@for: bool}]
  例: Cart / Order List / 3 / OrderItem / true (固定 div ではない)
- 再利用: [{component, used_in_screens: [...], hardcoded_text: false}]
- 保守性: model+mock 分離 [{model, mock_path}] / 型エラー数 / lint 数 / 最大 component 行数
  - **単一画面も model+mock 分離 (U9/P35)**: detail / profile 等も [{screen, model_path, mock_path}] を列挙。テキスト直書き 0
- shared store (U10/P36): [{store, appears_in_screens:[...], 全画面が store を購読: bool}]
  例: CartStore / [Home,Detail,Cart] / true (badge は cartStore.count() を全画面購読)
- spec カバレッジ (U11/P37): [{logic_component_or_store, spec_path, tests:[N描画,computed追従,境界値]}]
  ロジック保有 component / store で spec 欠落が 1 件でもあれば合格不可
- interaction: [{screen, element, kind(qty|nav|toggle), 効果}]
  例: Cart / qty stepper / qty / signal で実増減 + computed 合計反映
- a11y: セマンティック要素使用 (`<button>/<ul>/<nav>/<h1>`) の有無、`div+click` 濫用なし

## pixel 補助指標 (降格・参考値)
- component 単体 diff%: [{component, diff_pct}]  (目安 ≤ 3%)
- 画面合成は **データ次第で件数可変のため閾値判定しない** (目視所見を記述)

## カバレッジ (必須・空欄不可)
- state_coverage:    [{screen, state, looped: bool}]
- viewport_coverage: [{screen, viewport, looped: bool}]
- element_count_check 残差: [{screen, group, figma_n, app_n}]
- number_mismatch 残差:     [{screen, context, figma_value, app_value}]

## 残差あり画面の詳細
- 画面 X: データ駆動 OK だが interaction 未実装、原因、推奨対応

## 次にやること
- リリース前ゲート用の Visual Regression baseline を Playwright で承認・保存
  → playwright-lackeyjb Skill で `toHaveScreenshot()` のベースライン生成を依頼

## スコープ宣言 (v0.8.7 必須・空欄不可)
> 本成果物は **Figma 忠実な UI 実装 + データ窓口 (ReadingsService 等の seam)**
> である。「見た目が完成」≠「出荷可能」。本番化には別途以下が必要:
- [ ] 実 API 実装 (service の `of(MOCK_*)` を `http.get` に差し替え)
- [ ] 認証 / ガード / インターセプタ
- [ ] `environment` の実値 (apiBase 等)
- [ ] グローバル `ErrorHandler` / ロギング / 監視
- [ ] e2e / CI / lint・format パイプライン
- (フロント完結状態 — タブ/選択/入力/トグル — は本成果物で**実装済み**であること)
```

---

## 完了チェックリスト（空欄不可で必須）

- **データ駆動**: 全繰り返し group が `@for` + 配列で描画 (固定 div 0 件 / P30)
- **再利用**: 繰り返し単位が 1 component 化、ハードコードテキスト 0
- **保守性**: model+mock 分離済み (繰り返し + 単一画面とも / U9・P35)、型エラー / lint 0、component ≤ 200 行
- **shared store (U10/P36)**: 画面横断状態が `@Injectable` store + signal、全画面が購読 (画面ごと mock リテラル埋め 0)
- **store 消費 + 画面跨ぎ spec (P48)**: consumer 画面が store から読む (自前 mock 迂回 0)、未消費 computed 0、producer→consumer 反映を画面跨ぎ spec で実証
- **データ窓口 (P51)**: store/component の `*.mock.ts` 直 import 0 (mock は service のみ)、service は async 契約、store は data/loading/error 3 状態、`environment.apiBase` + `provideHttpClient()` 常設、フロント完結状態は実装済み
- **ナビ実在 (P49)**: tab/router 遷移先が全て実ルート (デッドリンク 0、`**` 握り潰し 0)
- **コメント衛生 (P50)**: 生成ソースに Skill 内部語 (`P##`/`U##`/`reg約`/enforcement 番号/`Figma 本家`) 0
- **spec カバレッジ (U11/P37)**: ロジック保有 component / store すべてに `*.spec.ts` (N 描画 / computed 追従 / 境界値)。欠落 0
- **テスト実行 green (P52・必須)**: テストコマンドが **実際に走って全 green** (suites/tests の実数を inline、例: `4 suites / 11 tests passed`)。ランナーは stack の枯れた標準、lock commit 済み。「spec を書いた/静的に妥当」を完了主張に使うの禁止。Bash 全面 deny 時のみ P43 静的代替で **未実行と明示**し green と偽らない
- **interaction**: 数量 +/- / ボタン / トグルが実際に動く (P33)
- **背景装飾 (U12/P38)**: 画面最背面の斜線 / blob / テクスチャ Vector が SVG で再現済み (単色背景は CSS background-color)
- **繰り返し内部座標 (U13/P39)**: カードからはみ出す装飾画像が Figma 座標通り (1 instance に generate-absolute-layout.py)
- **a11y**: セマンティック HTML 使用
- `state_coverage` / `viewport_coverage`: 全件ループ済みか
- `element_count_check` / `number_mismatch` 残差: 0 でなければ理由を記録
- pixel: component 単体 diff% (補助)、画面合成は閾値判定しない旨を明記

---

## 関連 Failure Pattern

- LEDGER.md `P30`: pixel-chasing-causes-hardcode（繰り返しを固定 div で焼く）
- LEDGER.md `P32`: no-data-model（model+mock 未分離）
- LEDGER.md `P33`: static-only-no-interaction（interaction 未実装）
- LEDGER.md `P35`: single-screen-no-model（単一画面のテキスト直書き / U9）
- LEDGER.md `P36`: no-shared-state（画面横断状態を画面ごとに mock / U10）
- LEDGER.md `P37`: logic-without-spec（ロジック component に spec 無し / U11）
- LEDGER.md `P38`: fullsize-vector-misread-as-bg（背景装飾 Vector の取りこぼし / U12）
- LEDGER.md `P39`: repeat-unit-internal-coords-drift（繰り返し 1 単位の内部座標ずれ / U13）
- LEDGER.md `P5`: vague-completion-report（「だいたい合ってる」完了報告の禁止）
- LEDGER.md `P7`: subagent-no-artifact-list（サブ完了報告に artifact path リスト必須）
