#!/bin/bash
# Awake macOS CLI -- managed-install-id: awake-cli-v1
set -eu
umask 077
[ "$(/usr/bin/uname -s)" = Darwin ] || { printf '错误：仅支持 macOS。\n' >&2; exit 1; }
DEST="${HOME:?}/bin"
RC="$HOME/.zshrc"
STATE_DIR="$HOME/Library/Application Support/Awake"
ID='managed-install-id: awake-cli-v1'
owned() { [ -f "$1" ] && [ ! -L "$1" ] && /usr/bin/grep -qF "$ID" "$1"; }
# The installed tool verifies process identity before stopping its own background task.
if owned "$DEST/awake"; then
  /bin/bash "$DEST/awake" stop || { printf '无法停止后台任务，卸载已中止。\n' >&2; exit 1; }
elif [ -e "$STATE_DIR/background.pid" ]; then
  printf '错误：安装的 awake 缺失或已被替换，无法安全处理后台任务；请重新安装后卸载。\n' >&2
  exit 1
fi
TMP=''
trap '[ -z "$TMP" ] || /bin/rm -f "$TMP"' EXIT
if [ -f "$RC" ] && /usr/bin/grep -qFx '# >>> Awake PATH (managed by awake installer) >>>' "$RC"; then
  TMP=$(/usr/bin/mktemp "${TMPDIR:-/tmp}/awake-uninstall.XXXXXX")
  # Validate exact boundaries so a damaged block cannot truncate user configuration.
  /usr/bin/awk '
    $0 == "# >>> Awake PATH (managed by awake installer) >>>" { if (skip || seen) exit 2; skip=1; seen=1; next }
    $0 == "# <<< Awake PATH <<<" { if (!skip) exit 2; skip=0; closed=1; next }
    !skip { print }
    END { if (skip || !closed) exit 2 }
  ' "$RC" > "$TMP" || { printf '错误：.zshrc 中的 Awake 段有改动，未修改配置，请先修复标记。\n' >&2; exit 1; }
  BACKUP=$(/usr/bin/mktemp "$RC.awake-uninstall-backup.XXXXXX")
  /bin/cp -p "$RC" "$BACKUP"
  # Write through a possible user-owned symlink and retain the original file mode.
  /bin/cat "$TMP" > "$RC"
  /bin/rm -f "$TMP"; TMP=''
  printf '已移除 Awake PATH 段；原配置备份：%s\n' "$BACKUP"
fi
for file in awake Awake.command awake-uninstall; do
  if owned "$DEST/$file"; then /bin/rm -f "$DEST/$file";
  elif [ -e "$DEST/$file" ] || [ -L "$DEST/$file" ]; then printf '保留非本工具文件：%s\n' "$DEST/$file"; fi
done
# Remove only an empty state directory, never unrelated files.
/bin/rmdir "$STATE_DIR" 2>/dev/null || true
printf '已卸载 Awake。其他 caffeinate 和前台命令不会被停止。\n'
printf '配置备份已保留；新终端会应用 PATH 改动。解压的原始安装包可自行删除。\n'
