#!/bin/bash
# ============================================================
# push-to-github.sh
# Run this script to push the ARIA Mission Control project
# to your GitHub repository.
#
# Usage:
#   chmod +x push-to-github.sh
#   ./push-to-github.sh
# ============================================================

set -e

# Load from environment or prompt if empty
GITHUB_TOKEN="${GITHUB_TOKEN:-}"
GITHUB_USERNAME="${GITHUB_USERNAME:-}"

echo "🚀 ARIA Mission Control — GitHub Push Script"
echo "=============================================="
echo ""

if [ -z "$GITHUB_TOKEN" ]; then
  read -sp "Enter your GitHub Personal Access Token (PAT): " GITHUB_TOKEN
  echo ""
fi

if [ -z "$GITHUB_USERNAME" ]; then
  read -p "Enter your GitHub Username: " GITHUB_USERNAME
fi

# ── Step 1: Find GitHub username and available repos ──────────────────────────
echo "🔍 Fetching your GitHub repos..."
REPOS=$(curl -s \
  -H "Authorization: token $GITHUB_TOKEN" \
  -H "User-Agent: ARIA-Push-Script" \
  "https://api.github.com/user/repos?type=all&per_page=30" \
  | python3 -c "
import sys, json
repos = json.load(sys.stdin)
print('Your repositories:')
for r in repos:
    print(f'  - {r[\"full_name\"]} [{\"private\" if r[\"private\"] else \"public\"}]')
")

echo "$REPOS"
echo ""

# ── Step 2: Prompt for repo or auto-detect ────────────────────────────────────
read -p "Enter the FULL repo name to push to (e.g. Himanshu1110/Al-Agent-Demo): " TARGET_REPO

if [ -z "$TARGET_REPO" ]; then
  echo "❌ No repo name provided. Exiting."
  exit 1
fi

REMOTE_URL="https://${GITHUB_USERNAME}:${GITHUB_TOKEN}@github.com/${TARGET_REPO}.git"

# ── Step 3: Set remote ────────────────────────────────────────────────────────
echo ""
echo "⚙️  Setting up git remote..."
git remote remove github 2>/dev/null || true
git remote add github "$REMOTE_URL"

# ── Step 4: Check current branch ─────────────────────────────────────────────
BRANCH=$(git branch --show-current)
echo "📌 Current branch: $BRANCH"

# ── Step 5: Push ─────────────────────────────────────────────────────────────
echo ""
echo "⬆️  Pushing to github.com/$TARGET_REPO (branch: $BRANCH)..."
git push github "$BRANCH" --force

echo ""
echo "✅ Successfully pushed to: https://github.com/$TARGET_REPO"
echo ""
echo "📋 Next steps:"
echo "   1. Visit: https://github.com/$TARGET_REPO"
echo "   2. Go to Settings → Pages to enable GitHub Pages (optional static demo)"
echo "   3. Share the repo link with others!"
echo ""
