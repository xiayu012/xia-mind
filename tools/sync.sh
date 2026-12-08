#!/bin/sh
# 把档案同步到 GitHub 私有仓库 xiayu012/xia-mind（异地备份 + 版本历史）。不含 secrets 和 vectors（可重建）。
set -e
SRC=/mnt/project-files/jimmy-mind
DST=/home/user/xia-mind
[ -d "$DST/.git" ] || git clone --depth 1 https://github.com/xiayu012/xia-mind "$DST"
cd "$DST" && git pull --rebase -q origin main || true
find "$DST" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +
(cd "$SRC" && tar cf - --exclude=./secrets --exclude=./vectors.jsonl .) | tar xf - -C "$DST"
printf 'secrets/\nvectors.jsonl\n' > .gitignore
git add -A
if git diff --cached --quiet; then echo "无变化"; exit 0; fi
git -c user.name="jimmy-mind archivist" -c user.email="noreply@anthropic.com" commit -q -m "每日归档 $(date -u +%F)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01VQFBUvfs4PUW8g8LW91JNd"
git -c push.negotiate=true push -q origin HEAD:main && echo "已推送"
