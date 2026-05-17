# figma-app-builder セットアップ手順

本 Skill を新規環境で動かすために必要な依存と、その入れ方をまとめたものです。`SKILL.md` の前提セクションに対応します。

---

## 1. 依存 MCP サーバー

### 1-1. Figma MCP（必須）

公式リモート MCP を `figma` という登録名で user スコープに追加します。
登録名は `figma` 固定にしてください。Skill 内で `mcp__figma__*` を直接呼んでいるためです。

```bash
claude mcp add --transport http figma https://mcp.figma.com/mcp -s user
```

追加後、Claude Code を再起動し、`/mcp` コマンドから `figma` を選び **Authenticate** で OAuth を完了します。
**Figma の Dev または Full seat（有料プラン）が必要**です。無料プランでは認証は通っても主要ツールがエラーになります。

確認:
```bash
claude mcp list | grep figma
# figma: https://mcp.figma.com/mcp (HTTP) - ✓ Connected
```

### 1-2. chrome-devtools MCP（必須・スクショ比較ループ用）

Google 公式の chrome-devtools-mcp を user スコープに追加します。

```bash
claude mcp add chrome-devtools 'npx -y chrome-devtools-mcp@latest' -s user
```

Chrome / Chromium がローカルにインストールされている必要があります。
WSL2 の場合、Windows 側の Chrome を呼び出す形になります。Linux ネイティブの場合は `sudo apt install chromium` などで導入してください。

確認:
```bash
claude mcp list | grep chrome
# chrome-devtools: npx -y chrome-devtools-mcp@latest - ✓ Connected
```

### 1-3. (代替) playwright MCP

chrome-devtools MCP が動かない環境（WSL2 で Chrome がない、CI 環境など）では、playwright MCP で代替できます。bundled Chromium を持つため、追加の Chrome インストールが不要です。

```bash
claude mcp add playwright 'npx -y @playwright/mcp@latest' -s user
```

#### Skill 内のツール名読み替え表

Phase 5-B のスクショ比較ループは chrome-devtools 前提で書かれているので、playwright 代替時は次のように読み替えてください。

| Skill 記載 (chrome-devtools) | 代替 (playwright) | 備考 |
|---|---|---|
| `mcp__chrome-devtools__navigate_page` | `mcp__playwright__browser_navigate` | url 引数を渡す |
| `mcp__chrome-devtools__resize_page` | `mcp__playwright__browser_resize` | width / height を渡す |
| `mcp__chrome-devtools__take_screenshot` | `mcp__playwright__browser_take_screenshot` | filename / fullPage を渡す |
| `mcp__chrome-devtools__console_messages` | `mcp__playwright__browser_console_messages` | デバッグ時 |
| `mcp__chrome-devtools__network_requests` | `mcp__playwright__browser_network_requests` | デバッグ時 |

#### WSL2 で chrome-devtools MCP を動かす場合

`Failed to connect` になることが多いです。原因は WSL ネイティブ側に Chrome 実行ファイルが無いこと。回避策:

```bash
# Option A: WSL に Chromium を入れる
sudo apt update && sudo apt install -y chromium-browser

# Option B: Playwright bundled Chromium に向ける
npx playwright install chromium
# その後 chrome-devtools-mcp の起動コマンドに --channel=chromium を付ける形になります
```

それでも面倒な場合は、上記のとおり playwright MCP で代替する方が速いです。

---

## 2. プロジェクト側のセットアップ

Skill が実行されるプロジェクト（Angular なら `ng new` した直後の状態など）で、以下を準備します。

### 2-1. 差分計算スクリプト

本 Skill 同梱の `scripts/pixelmatch-diff.js` と `scripts/package.json` をプロジェクトの `scripts/` ディレクトリにコピーします。

```bash
cp -r ~/.claude/skills/figma-app-builder/scripts ./scripts
cd scripts && npm install && cd ..
```

または、プロジェクトの `devDependencies` に直接入れてもよいです:
```bash
npm install -D pixelmatch pngjs
```
この場合、`scripts/pixelmatch-diff.js` だけコピーすれば動きます。

### 2-2. スクショ保存ディレクトリ

```bash
mkdir -p .figma-build/{figma,app,diff}
```

### 2-3. `.gitignore` 推奨追記

```
.figma-build/
```

差分画像とスクショは履歴に乗せず、CI で必要なら別途アーティファクト管理してください。

---

## 3. 動作確認

Skill を呼び出す前に、最低限以下が通ることを確認してください。

| チェック | コマンド | 期待 |
|---|---|---|
| Figma MCP 認証 | `claude mcp list \| grep figma` | `✓ Connected` |
| chrome-devtools MCP | `claude mcp list \| grep chrome` | `✓ Connected` |
| Node.js | `node --version` | v20 以上推奨 |
| pixelmatch 動作 | `node scripts/pixelmatch-diff.js <a.png> <a.png> /tmp/d.png` | `diffPercent: "0.00"` |
| dev server | `curl -sI http://localhost:<port>/` | `HTTP/1.1 200` |

---

## 4. トラブルシュート

| 症状 | 原因と対処 |
|---|---|
| `figma: Needs authentication` | `/mcp` で再認証。Figma のプランが Dev/Full seat か確認 |
| `figma` のツール呼び出しが空配列を返す | nodeId のフォーマットを `1:2` に変換しているか確認（URL は `1-2`、ツールは `1:2`） |
| chrome-devtools MCP が起動しない | WSL2 なら Windows 側の Chrome を呼ぶための DISPLAY 設定確認。または playwright MCP に切り替え |
| `pixelmatch is not a function` | `pixelmatch` v6 は default export 形式。`require('pixelmatch').default` に書き換えるか v5 系を使う。同梱 `package.json` は v5 系で固定済み |
| Figma URL から nodeId が取れない | `node-id=1-2` の `-` を `:` に置換した `1:2` を `nodeId` に渡す |

---

## 5. 既知の制約

- **Figma 無料プランでは使えません**。Dev または Full seat が必要です。
- chrome-devtools MCP は同一マシン上の Chrome 制御に限定されます。リモート CI で動かす場合は playwright MCP を推奨。
- `mcp__figma__get_metadata` は大きいファイルで結果がトークン上限を超え、ファイル保存にフォールバックします。Skill 側はこのケースを許容してください。
