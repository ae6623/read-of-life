#!/usr/bin/env bash
# 把 /workspace 的站点更新提交并推送到 GitHub 仓库 ae6623/read-of-life。
# 用法：bash /workspace/scripts/sync-github.sh "commit message"
set -u

REPO="ae6623/read-of-life"
WORKDIR="/workspace"
MSG="${1:-daily: update site $(date +%F)}"
TOKEN_SCRIPT="/root/.codebuddy/skills/github-connector/scripts/get_token.sh"

cd "$WORKDIR" || exit 1

if [ ! -d .git ]; then
  echo "[sync] no .git in $WORKDIR, nothing to push" >&2
  exit 1
fi

git config user.name "workbuddy-cloud-luoyuJi"
git config user.email "workbuddy-cloud-luoyuJi@users.noreply.github.com"

git add -A
if git diff --cached --quiet; then
  echo "[sync] no changes to commit"
  exit 0
fi

git commit -m "$MSG" >/dev/null || exit 1

TOKEN=""
if [ -f "$TOKEN_SCRIPT" ]; then
  TOKEN=$(bash -c 'source "'"$TOKEN_SCRIPT"'" github >/dev/null 2>&1; printf "%s" "${GITHUB_TOKEN:-}"')
fi

if [ -n "$TOKEN" ]; then
  git push "https://oauth2:${TOKEN}@github.com/${REPO}.git" main >/dev/null 2>&1
else
  git push "https://github.com/${REPO}.git" main >/dev/null 2>&1
fi
STATUS=$?
unset TOKEN

if [ $STATUS -eq 0 ]; then
  echo "[sync] pushed to https://github.com/${REPO} ($MSG)"
else
  echo "[sync] push failed (exit $STATUS); local commit kept" >&2
fi
exit $STATUS
