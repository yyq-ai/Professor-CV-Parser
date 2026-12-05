# tools/ —— 项目内 Node 工具链

本目录是「网页阶段」用的 Node 运行环境，和解析器的 `.venv/` 互不干扰。

## 装了什么

| 组件 | 版本 | 位置 |
|---|---|---|
| Node.js | **v26.14.0**（LTS，Lithium） | `.tools/node/node.exe` |
| npm | **11.21.3** | `.tools/node/npm.cmd` |
| npx | 11.21.3 | `.tools/node/npx.cmd` |

官方 zip 解压版，**没有管理员权限依赖，不写系统 PATH，删掉目录即可卸载**。

## 怎么用

```bash
# bash / Git Bash / MSYS
source tools/env.sh
node -v && npm -v
```

```powershell
# PowerShell
. .\tools\env.ps1
```

```bat
:: cmd
call tools\env.cmd
```

之后 `npm install` / `npm run dev` / `npx ...` 都用项目内这套，不碰系统环境。

## 两个必须知道的坑

**1. npm 缓存必须留在工作区内。**
默认缓存在 `C:\Users\<name>\AppData\Local\npm-cache`，沙箱会拒绝写入并报 `EPERM: mkdir`。
`tools/env.sh` / `env.ps1` 已通过 `npm_config_cache` 指到 `.tools/npm-cache`，
根目录的 `.npmrc` 也写了同样一行作兜底。

**2. `.npmrc` 只在它所在目录生效**，npm 不会向上层目录查找。
所以如果网页工程建在子目录（比如 `site/`），要在 `site/` 里也放一份 `.npmrc`，
或者始终用 `source tools/env.sh` 的方式启动（环境变量优先于所有 .npmrc）。

## 建议的 `.gitignore`（等初始化 git 之后）

```gitignore
.tools/node/
.tools/npm-cache/
node_modules/
```
