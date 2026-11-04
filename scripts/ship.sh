#!/bin/bash
# Sync branch with main, push, open a PR if none is open, enable auto-merge.
set -e
cd /home/claude/djai-engine
B=$(git branch --show-current); R=ahmadmhdnabilalzain-bot/djai-engine
timeout 200 git fetch -q origin main
git -c user.name="Claude" -c user.email="noreply@anthropic.com" merge -q --no-edit origin/main || true
timeout 100 git push -q
AHEAD=$(gh api repos/$R/compare/main...$B --jq .ahead_by)
[ "$AHEAD" = "0" ] && { echo "nothing to ship"; exit 0; }
N=$(gh api "repos/$R/pulls?state=open&head=ahmadmhdnabilalzain-bot:$B" --jq '.[0].number // empty')
if [ -z "$N" ]; then
  printf '%s\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n\nhttps://claude.ai/code/session_01CnH9wsCyroF7qUr3t7B2oA\n' "${2:-Lean pipeline update; see commits.}" > /tmp/prbody.md
  N=$(gh api repos/$R/pulls -f title="${1:-Lean pipeline update}" -f head=$B -f base=main -F body=@/tmp/prbody.md --jq .number)
fi
sleep 3
gh api -X PUT repos/$R/pulls/$N/ccr/auto_merge -f merge_method=merge --jq '"PR #'$N' auto-merge: \(.enabled)"' 2>&1 || true
