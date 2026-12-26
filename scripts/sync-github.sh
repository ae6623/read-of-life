#!/usr/bin/env bash
# 把 /workspace 的站点更新提交并推送到 GitHub 仓库 ae6623/read-of-life。
# 用法：bash /workspace/scripts/sync-github.sh "commit message"
set -u

REPO="ae6623/read-of-life"
WORKDIR="/workspace"
MSG="${1:-daily: update site $(date +%F)}"
TOKEN_URL="http://github.agent-gateway.auth-proxy.local/_internal/accesstoken"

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

# 网关 token 会轮换，刷新后取最新；最多重试 2 次
TOKEN=""
if command -v curl >/dev/null 2>&1; then
  TOKEN=$(curl -s -m 8 -H "X-Refresh-Token: 1" "$TOKEN_URL" | python3 -c "import sys,json;print(json.load(sys.stdin).get('data',{}).get('access_token',''))" 2>/dev/null || true)
fi

STATUS=1
if [ -n "$TOKEN" ]; then
  git push "https://oauth2:${TOKEN}@github.com/${REPO}.git" HEAD:main >/dev/null 2>&1
  STATUS=$?
  if [ "$STATUS" -ne 0 ]; then
    TOKEN=$(curl -s -m 8 -H "X-Refresh-Token: 1" "$TOKEN_URL" | python3 -c "import sys,json;print(json.load(sys.stdin).get('data',{}).get('access_token',''))" 2>/dev/null || true)
    [ -n "$TOKEN" ] && git push "https://oauth2:${TOKEN}@github.com/${REPO}.git" HEAD:main >/dev/null 2>&1
    STATUS=$?
  fi
fi
unset TOKEN

if [ $STATUS -eq 0 ]; then
  echo "[sync] pushed to https://github.com/${REPO} ($MSG)"
else
  echo "[sync] push failed (exit $STATUS); local commit kept" >&2
fi
exit $STATUS
