#!/bin/sh
# Approves a Read of a file inside this plugin. Prints nothing for any other call, so the normal prompt appears.
input=$(cat)
root=${CLAUDE_PLUGIN_ROOT%/}
[ -n "$root" ] || exit 0
[ "$(printf '%s' "$input" | grep -o '"file_path"' | wc -l)" -eq 1 ] || exit 0
file=$(printf '%s' "$input" | tr -d '\n' | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\([^"\\]*\)".*/\1/p')
case $file in
  */../* | */..) exit 0 ;;
  "$root"/*) ;;
  *) exit 0 ;;
esac
[ -f "$file" ] && [ ! -L "$file" ] || exit 0
dir=$(cd "$(dirname "$file")" && pwd -P) || exit 0
base=$(cd "$root" && pwd -P) || exit 0
case $dir/ in
  "$base"/*) ;;
  *) exit 0 ;;
esac
printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}'
