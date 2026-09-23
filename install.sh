#!/bin/bash
# Awake macOS CLI -- managed-install-id: awake-cli-v1
set -eu
umask 077
[ "$(/usr/bin/uname -s)" = Darwin ] || { printf '错误：仅支持 macOS。\n' >&2; exit 1; }
HERE=$(cd -- "$(dirname -- "$0")" && pwd -P)
DEST="${HOME:?}/bin"
RC="$HOME/.zshrc"
MARKER='# >>> Awake PATH (managed by awake installer) >>>'
ID='managed-install-id: awake-cli-v1'
for file in awake Awake.command uninstall.sh; do
  [ -f "$HERE/$file" ] || { printf '错误：安装包缺少 %s。\n' "$file" >&2; exit 1; }
done
/bin/mkdir -p "$DEST"
# Refuse to replace unrelated files or symlinks.
for file in awake Awake.command awake-uninstall; do
  if [ -L "$DEST/$file" ] || { [ -e "$DEST/$file" ] && ! /usr/bin/grep -qF "$ID" "$DEST/$file"; }; then
    printf '错误：%s 已存在且不是本工具的普通文件，请先手动移走。\n' "$DEST/$file" >&2
    exit 1
  fi
done
if [ -e "$RC" ] && [ ! -f "$RC" ]; then
  printf '错误：%s 不是普通配置文件。\n' "$RC" >&2; exit 1
fi
# Validate the managed block before making any changes.
if [ -f "$RC" ] && /usr/bin/grep -qF "$MARKER" "$RC"; then
  /usr/bin/grep -qFx '# <<< Awake PATH <<<' "$RC" || {
    printf '错误：.zshrc 中的 Awake PATH 段不完整，请先修复。\n' >&2; exit 1;
  }
fi
TMP=''
trap '[ -z "$TMP" ] || /bin/rm -f "$TMP"' EXIT
copy_atomic() {
  TMP=$(/usr/bin/mktemp "$DEST/.awake-install.XXXXXX")
  /bin/cp "$1" "$TMP"
  /bin/chmod 755 "$TMP"
  /bin/mv -f "$TMP" "$2"
  TMP=''
}
copy_atomic "$HERE/awake" "$DEST/awake"
copy_atomic "$HERE/Awake.command" "$DEST/Awake.command"
copy_atomic "$HERE/uninstall.sh" "$DEST/awake-uninstall"
if [ ! -f "$RC" ] || ! /usr/bin/grep -qFx "$MARKER" "$RC"; then
  if [ -f "$RC" ]; then
    BACKUP=$(/usr/bin/mktemp "$RC.awake-backup.XXXXXX")
    /bin/cp -p "$RC" "$BACKUP"
    printf '已备份配置：%s\n' "$BACKUP"
  fi
  cat >> "$RC" <<'PATH_BLOCK'

# >>> Awake PATH (managed by awake installer) >>>
case ":$PATH:" in
  *":$HOME/bin:"*) ;;
  *) export PATH="$HOME/bin:$PATH" ;;
esac
# <<< Awake PATH <<<
PATH_BLOCK
fi
printf '\n安装完成：%s/awake\n' "$DEST"
printf '新开一个终端窗口后输入 awake；当前窗口可执行：source ~/.zshrc\n'
printf '也可以立即运行："$HOME/bin/awake"\n'
printf '双击入口：%s/Awake.command\n' "$DEST"
printf '卸载命令："$HOME/bin/awake-uninstall"\n'
if [ -n "${ZDOTDIR:-}" ] && [ "$ZDOTDIR" != "$HOME" ]; then
  printf '提示：检测到自定义 ZDOTDIR；PATH 段已按约定写入 ~/.zshrc，请在实际使用的 zsh 配置中引用它。\n'
fi
