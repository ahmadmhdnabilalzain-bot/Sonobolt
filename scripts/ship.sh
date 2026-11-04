#!/bin/bash
# Sync branch with main, push, open a PR if none is open, enable auto-merge.
# usage: scripts/ship.sh "PR title" "PR body"
set -e
cd "$(git rev-parse --show-toplevel)"
B=$(git branch --show-current); R=ahmadmhdnabilalzain-bot/djai-engine
git fetch -q origin main
git -c user.name="Claude" -c user.email="noreply@anthropic.com" merge -q --no-edit origin/main
git push -q -u origin "$B"
AHEAD=$(gh api repos/$R/compare/main...$B --jq .ahead_by)
[ "$AHEAD" = "0" ] && { echo "nothing to ship"; exit 0; }
N=$(gh api "repos/$R/pulls?state=open&head=ahmadmhdnabilalzain-bot:$B" --jq '.[0].number // empty')
if [ -z "$N" ]; then
  N=$(gh api repos/$R/pulls -f title="${1:-Lean pipeline update}" -f head="$B" -f base=main \
      -f body="$(printf '%s\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n' "${2:-Lean pipeline update; see commits.}")" --jq .number)
fi
gh pr merge "$N" -R $R --auto --merge && echo "PR #$N auto-merge on"
