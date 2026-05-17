# Phase 1: インベントリ（Figma 解析 / Variables / tokens 抽出）

> SKILL.md の Phase ナビゲーション表から参照される詳細手順。
> 必須 enforcement (artifact 出力 / ユーザー承認ゲート / HTML 予約属性禁止 等) は SKILL.md 本文を参照。

---

## 標準フロー

1. 各 Figma URL に対し `mcp__figma__get_metadata` で構造概要を取得
2. `mcp__figma__get_variable_defs` で全画面共通の design tokens を集約
   - color / spacing / typography / radius / shadow を別々に整理
3. tokens を tech stack の表現に変換した **対応案** を作成
   - 例: Tailwind なら `tailwind.config.js` の theme 拡張
   - 例: CSS 変数なら `:root { --color-primary-500: ... }`
4. **ユーザ承認ゲート**: 対応案を提示し、合意を得る
   - ここを飛ばすとスタイルが散らかる根本原因になる
   - **非対話実行時**: SKILL.md 本文 必須 enforcement **16 番 (非対話承認ゲート代替)** に従う。停止せず artifact 出力 + 完了報告明記 + `.figma-build/decisions.md` 記録の 3 点で通過とみなす

成果物: `./.figma-build/tokens.json`（決定済みトークン対応表）

---

## 既存トークン体系との衝突解消（既存リポのみ）

手順 3 の直後に実施:

- 既存 SCSS 変数 / Tailwind config / CSS 変数 / theme オブジェクトを `Grep` で棚卸し
- 名前衝突は **既存名を優先** し、Figma 由来トークンは `fig-` などの prefix を付けて吸収
- 値が異なる同名は **DECISIONS.md に変更前 → 変更後** を残す

---

## token-dead 判定（Phase 0 / token 取得時に必ず実施）（v0.8.2 U15 / P41）

Phase 1 着手前に `FIGMA_TOKEN` の生死を判定する。これは F38 の
「token はあるが env が読めない」CLI fallback とは **別経路** —
**token 自体が 403 で失効している** ケースの正規の代替フロー:

1. token 生死チェック:
   ```bash
   set -a && source .env && set +a
   curl -s -o /dev/null -w "%{http_code}" -H "X-Figma-Token: $FIGMA_TOKEN" https://api.figma.com/v1/me
   # 200 → token 生存 (通常フロー)。403 → token-dead
   ```
2. **403 = token-dead**: REST 系 Python script (`classify-and-fetch-assets.py` /
   `extract-layouts.py` / `generate-absolute-layout.py` / `refetch-as-rendered.py` 等)
   は **全滅する**。`--token` CLI fallback (F38) も token 自体が無効なので効かない
3. token-dead と判定したら Phase 5-A 手順 1.5 の
   **「token dead 時の正式 fallback 手順」** (MCP-only 経路) に従う。
   asset は `mcp__figma__get_design_context` が返す token-free URL を curl で download、
   fill type は `mcp__figma__get_metadata` の各 node から人手分類する
4. token-dead を `.figma-build/decisions.md` に記録し、完了報告に「token 失効のため
   MCP-only fallback を使用」と明記する

> **F38 との区別**: F38 (`--token` / `--file-key` CLI fallback) は
> 「token は有効だが sandbox で `.env` が読めない」ケース用。
> token-dead は「token そのものが 403 で死んでいる」ケースで、
> REST 経路は CLI fallback でも復旧不能 → MCP-only 経路が唯一の正規フロー。

---

## Variables が 0 件だった場合の代替フロー

`get_variable_defs` が空配列を返す Figma ファイル（Community コピー等）では:

1. 各画面の `get_design_context` から **生スタイル値** (hex / px / font-size 等) を抽出
2. 出現頻度を集計（例: `color: #FF5733 → 12 回`）
3. **2 回以上出現する値を token 候補** にし、命名 (`color.primary-500` 等) は人間に確認
4. 残りの一回限り値は `raw` として実装側にハードコードを許容（後で巻き取り）

---

## 関連 Failure Pattern

- LEDGER.md `P2`: renderer-as-truth (renderer 表示と REST API の `fills` 食い違い)
