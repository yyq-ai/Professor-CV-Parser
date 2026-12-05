# tools/env.sh —— 把项目内 Node 加进当前 shell 的 PATH
#
# 用法（bash / Git Bash / MSYS）：
#   source tools/env.sh
#   node -v && npm -v
#
# 只在当前 shell 有效，不修改系统环境变量。

CV_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if [ ! -x "$CV_ROOT/.tools/node/node.exe" ]; then
  echo "env.sh: 找不到 $CV_ROOT/.tools/node/node.exe" >&2
  echo "       请确认便携版 Node 已解压到 .tools/node" >&2
  return 1 2>/dev/null || exit 1
fi

export PATH="$CV_ROOT/.tools/node:$PATH"

# npm 的缓存必须落在工作区内：沙箱不允许写 C:\Users\<name>\AppData\Local\npm-cache。
# node.exe 是 Windows 程序，所以路径要转成 Windows 形式。
if command -v cygpath >/dev/null 2>&1; then
  export npm_config_cache="$(cygpath -w "$CV_ROOT/.tools/npm-cache")"
else
  export npm_config_cache="$CV_ROOT/.tools/npm-cache"
fi

unset CV_ROOT
