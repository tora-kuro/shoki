#!/usr/bin/env bash
# v0.7.0 F21: agent が 1 コマンドで Figma → Angular プロジェクトを全環境 scaffold する自動化。
# v0.8.0 F35/F36/F39: 既存 project でも scripts/ を毎回 force 同期 + sentinel、
#                      _tokens.scss 重複バグ解消、clean を find -delete ベースに。
# Phase 0 のセットアップ確認手順の代替。
#
# Usage:
#   bash ~/.claude/skills/figma-app-builder/scripts/setup-skill-project.sh <project-name> [stack]
#   bash ~/.claude/skills/figma-app-builder/scripts/setup-skill-project.sh <project-name> --sync-scripts
#
# Args:
#   project-name   : ディレクトリ名 (例: freshgo-app, foodly-app)
#   stack          : angular (default) | react-vite | next
#   --sync-scripts : 既存 project の scripts/ だけを skill 最新版に force 同期して終了
# Env:
#   FIGMA_TOKEN     : .env に書き込まれる (なければ placeholder)
#   FIGMA_FILE_KEY  : .env に書き込まれる (なければ placeholder)

set -euo pipefail

SKILL_VERSION="0.8.0"
PROJECT_NAME="${1:?Usage: setup-skill-project.sh <project-name> [stack|--sync-scripts]}"
ARG2="${2:-angular}"
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# === F35: scripts/ を skill 最新版に force 同期する関数 (既存 project でも毎回呼ぶ) ===
sync_scripts() {
  local dest="$1/scripts"
  echo "[sync] force-syncing skill scripts/ -> $dest (skill v$SKILL_VERSION)"
  mkdir -p "$dest"
  # cp -f で毎回上書き同期 (F35)。サブディレクトリ node_modules は触らない
  for f in "$SKILL_DIR"/scripts/*.py "$SKILL_DIR"/scripts/*.js \
           "$SKILL_DIR"/scripts/*.sh "$SKILL_DIR"/scripts/package.json; do
    [ -e "$f" ] || continue
    cp -f "$f" "$dest/"
  done
  chmod +x "$dest"/*.sh "$dest"/*.py 2>/dev/null || true
  # F35: scripts/.skill-version sentinel (Phase 0 で stale 検出に使う)
  printf '%s\n' "$SKILL_VERSION" > "$dest/.skill-version"
  echo "[sync] wrote sentinel $dest/.skill-version = $SKILL_VERSION"
}

# === --sync-scripts モード: 既存 project の scripts だけ最新化して終了 (F35) ===
if [ "$ARG2" = "--sync-scripts" ]; then
  if [ ! -d "$PROJECT_NAME" ]; then
    echo "! '$PROJECT_NAME' が見つからない。--sync-scripts は既存 project 用。"
    exit 1
  fi
  sync_scripts "$PROJECT_NAME"
  echo "✅ scripts synced to v$SKILL_VERSION. (no scaffold performed)"
  exit 0
fi

STACK="$ARG2"

echo "── figma-app-builder auto-setup (skill v$SKILL_VERSION) ──"
echo "  project: $PROJECT_NAME"
echo "  stack:   $STACK"
echo "  skill:   $SKILL_DIR"
echo ""

# === 既存 project: scaffold は skip し scripts 同期のみ (F35: 毎回 force 同期) ===
if [ -d "$PROJECT_NAME" ]; then
  echo "! '$PROJECT_NAME' already exists — skipping scaffold, syncing scripts only."
  sync_scripts "$PROJECT_NAME"
  echo ""
  echo "既存 project のため scaffold は実行していない。"
  echo "scripts/ は skill v$SKILL_VERSION に force 同期済み。Phase 1 から続行可。"
  exit 0
fi

# === 1. Scaffold app project ===
case "$STACK" in
  angular)
    echo "[1/7] Scaffolding Angular project..."
    npx --yes @angular/cli@latest new "$PROJECT_NAME" \
      --routing --style=scss --skip-git --defaults
    ;;
  react-vite)
    echo "[1/7] Scaffolding React (Vite) project..."
    npm create vite@latest "$PROJECT_NAME" -- --template react-ts --yes
    cd "$PROJECT_NAME" && npm install && cd ..
    ;;
  next)
    echo "[1/7] Scaffolding Next.js project..."
    npx --yes create-next-app@latest "$PROJECT_NAME" \
      --typescript --tailwind --app --no-src-dir --import-alias '@/*' --no-git
    ;;
  *)
    echo "! Unknown stack '$STACK'. Use angular | react-vite | next."
    exit 1
    ;;
esac

cd "$PROJECT_NAME"

# === 2. Install dev deps (pixelmatch + pngjs) ===
echo "[2/7] Installing pixelmatch + pngjs..."
npm install -D pixelmatch@5 pngjs@7 >/dev/null

# === 3. Copy skill-bundled scripts/ (F35: force 同期 + sentinel) ===
echo "[3/7] Syncing skill scripts/ ..."
sync_scripts "$(pwd)"

# === 4. Create .figma-build dirs ===
echo "[4/7] Creating .figma-build/ artifact dirs..."
mkdir -p \
  .figma-build/figma \
  .figma-build/app \
  .figma-build/diff \
  .figma-build/states \
  .figma-build/asset-gaps \
  .figma-build/layouts \
  .figma-build/overlaps \
  .figma-build/transforms \
  .figma-build/loops \
  .figma-build/lint \
  .figma-build/models
mkdir -p public/assets public/icons

# === 5. .gitignore ===
echo "[5/7] Updating .gitignore..."
{
  echo ""
  echo "# figma-app-builder"
  echo ".figma-build/"
  echo ".env"
  echo "scripts/node_modules/"
} >> .gitignore

# === 6. .env template ===
echo "[6/7] Writing .env template..."
cat > .env << EOF
# Figma Personal Access Token (Settings → Security → Generate new token, scope: File content > Read only)
FIGMA_TOKEN=${FIGMA_TOKEN:-figd_PASTE_YOUR_TOKEN_HERE}
# Figma file key (URL の design/<this-part>/...)
FIGMA_FILE_KEY=${FIGMA_FILE_KEY:-PASTE_FIGMA_FILE_KEY_HERE}
EOF

# === 7. tokens.scss boilerplate (F36: _tokens.scss のみ。tokens.scss 重複を作らない) ===
echo "[7/7] Writing styles/_tokens.scss boilerplate..."
if [ "$STACK" = "angular" ]; then
  mkdir -p src/styles
  # F36: 過去 version が tokens.scss と _tokens.scss の両方を作っていた重複バグを解消。
  #      partial 規約に従い _tokens.scss のみを正とし、誤って残った tokens.scss は除去。
  if [ -f src/styles/tokens.scss ] && [ ! -f src/styles/_tokens.scss ]; then
    mv src/styles/tokens.scss src/styles/_tokens.scss
  elif [ -f src/styles/tokens.scss ]; then
    # F39: rm でなく find -type f -delete (sandbox 対応)
    find src/styles -maxdepth 1 -type f -name 'tokens.scss' -delete
  fi
  if [ ! -f src/styles/_tokens.scss ]; then
    cat > src/styles/_tokens.scss << 'TOK'
// Auto-generated by setup-skill-project.sh (v0.8.0)
// Phase 1 で Figma から抽出した tokens で上書きしてください

// Viewport (Figma frame に合わせて Phase 0 で確定)
$viewport-width: 375px;
$viewport-height-base: 812px;
$status-bar-height: 44px;
$home-indicator-height: 34px;

// Colors (placeholder)
$color-bg: #ffffff;
$color-text: #1d1d21;
$color-text-muted: #878787;
$color-primary: #000000;

// Typography
$font-family-base: system-ui, -apple-system, sans-serif;
$font-weight-regular: 400;
$font-weight-semibold: 600;
$font-size-sm: 14px;
$font-size-md: 16px;
TOK
  fi
fi

echo ""
echo "✅ Setup complete (skill v$SKILL_VERSION)."
echo ""
echo "Next steps (Agent でやる場合は SKILL.md Phase 1 から):"
echo "  1. Edit $PROJECT_NAME/.env"
echo "     - FIGMA_TOKEN: 'figd_…' を入れる (Figma Settings → Security → PAT)"
echo "     - FIGMA_FILE_KEY: Figma URL の /design/<this>/... 部分"
echo "  2. cd $PROJECT_NAME"
echo "  3. npm start (Angular) / npm run dev (Vite/Next)"
echo "  4. Phase 1 (tokens 抽出) から SKILL.md / docs/PHASE-1-TOKENS.md に沿って実装"
echo ""
