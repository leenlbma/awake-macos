#!/bin/bash
# Awake macOS CLI -- managed-install-id: awake-cli-v1
HERE=$(cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
if [ -x "$HERE/awake" ]; then
  exec "$HERE/awake"
elif [ -x "$HOME/bin/awake" ]; then
  exec "$HOME/bin/awake"
else
  printf '找不到 awake。请保留压缩包内的文件结构，或先运行 install.sh。\n'
  read -r -p '按回车退出。' answer
  exit 1
fi
