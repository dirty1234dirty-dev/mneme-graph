<div align="center">
  <img src="docs/assets/hero.png" alt="MnemeGraph — 本地优先的上下文引擎" width="100%">
</div>

<h1 align="center">MnemeGraph</h1>

<p align="center"><strong>用最小的上下文，说清楚这次改动。</strong><br>
本地代码图谱、分层项目记忆与硬性 Token 预算，封装在一个 MCP 服务器与一个 CLI 里。</p>

<p align="center">
  <a href="#快速开始">快速开始</a> ·
  <a href="#以-github-action-使用">GitHub Action</a> ·
  <a href="#连接客户端">客户端设置</a> ·
  <a href="#基准测试">基准测试</a> ·
  <a href="#文档">文档</a> ·
  <a href="#赞助">赞助</a>
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.zh-TW.md">繁體中文</a> ·
  <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="https://github.com/dirty1234dirty-dev/mneme-graph/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/dirty1234dirty-dev/mneme-graph/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/dirty1234dirty-dev/mneme-graph/releases"><img alt="最新版本" src="https://img.shields.io/github/v/release/dirty1234dirty-dev/mneme-graph"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776AB">
  <img alt="零依赖" src="https://img.shields.io/badge/dependencies-0-48e0bf">
  <img alt="MCP stdio" src="https://img.shields.io/badge/MCP-9%20tools-48e0bf">
  <img alt="7 个客户端适配器" src="https://img.shields.io/badge/clients-7-ffb86b">
  <img alt="节省 92.5% Token" src="https://img.shields.io/badge/tokens-92.5%25%20fewer-48e0bf">
  <img alt="38 项测试" src="https://img.shields.io/badge/tests-38%20passing-48e0bf">
  <img alt="AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-9b8cff">
</p>

MnemeGraph 是给编码代理使用的本地优先上下文引擎。代理不再需要先 grep 整个仓库、再完整读取每个命中的文件；它只要调用一次，就能取得足以解释任务的最小 ranked 符号集合、调用链接与持久项目记忆。

它结合三个概念：

- **代码图谱** — 以 SQLite + FTS5 存储文件、符号、import 与调用边。
- **分层记忆** — episode、fact、decision、pattern、SOP；会去重、评分、合并与归档，而不是无限堆积。
- **上下文包** — 硬性 Token 预算，内含记忆、代码、图谱链接与页脚，回报的内容不会默默超标。

所有东西都在你的机器上运行。没有网络请求、没有 API key、没有遥测，也不依赖 Python 标准库以外的包。

---

## 为什么需要它

编码代理常常把最初的数千个 Token 花在“找出改动应该在哪里”：

1. 搜索一个词；
2. 打开每个命中的文件；
3. 读进大量无关内容；
4. 下一个会话又忘记同一个决定。

MnemeGraph 把顺序反过来：先建立索引、保留图谱、召回已沉淀的决定，再返回精确的 `file:line` 范围。代理拿到的是地图，不是草堆。

| 没有 MnemeGraph | 使用 MnemeGraph |
| --- | --- |
| grep 后完整读取多个文件 | 一次 `mneme_pack` 调用，取得 ranked 片段 |
| 每个会话重新探索 | 自动召回持久决定与事实 |
| 上下文一路膨胀到窗口上限 | 加入链接与页脚后仍强制遵守的 Token 预算 |
| 为每个客户端写粘合层 | 七个客户端的经验证设置写入器 |

---

## 基准测试

<div align="center">
  <img src="docs/assets/token-savings.png" alt="相对 grep + 完整读取的实测 Token 节省" width="100%">
</div>

在随附的 `mneme_graph` 包上测量：**12 个文件、140 个符号、28,203 个仓库 Token**、六个代表性任务、默认预算 **1,200 Token**。

| 任务 | MnemeGraph 上下文包 | grep + 读取 | 节省 | 调用数（pack / grep） |
| --- | ---: | ---: | ---: | ---: |
| Context pack | 1,114 | 13,429 | 91.7% | 1 / 7 |
| Index sync | 1,170 | 15,110 | 92.3% | 1 / 6 |
| Layered memory | 1,040 | 14,129 | 92.6% | 1 / 5 |
| Client install | 1,086 | 8,808 | 87.7% | 1 / 4 |
| Impact analysis | 1,141 | 16,241 | 93.0% | 1 / 6 |
| Symbol search | 1,171 | 22,163 | 94.7% | 1 / 7 |
| **合计** | **6,722** | **89,880** | **92.5%** | **6 / 35** |

- 平均上下文包大小：**1,120.3 Token**。
- 工具调用：比“grep + 完整读取每个命中文件”少 **82.9%**。
- Token 以 `ceil(字符数 / 4)` 估算，与 MnemeGraph 内部规则一致。这是透明近似值，不是特定 tokenizer 的精确计数。
- 基准会完整读取每个命中文件。更聪明的代理可能会读得更少，所以这些数字应视为上限比较，不是对所有仓库的固定保证。

复现方式：

```bash
python benchmarks/run_benchmark.py
python benchmarks/render_charts.py
```

完整方法与限制：[docs/BENCHMARKS.md](docs/BENCHMARKS.md)。

---

## 工作方式

<div align="center">
  <img src="docs/assets/context-flow.png" alt="从任务到受 Token 预算限制的上下文包" width="100%">
</div>

1. **Sync** — 比较大小与 mtime；只有文件变更时才计算哈希。未变更的文件直接跳过。
2. **Rank** — 以 FTS5 前缀查询搜索名称、qualified name、docstring、代码与路径，必要时退回 LIKE。
3. **Expand** — 在最佳种子周围加入一跳的 callers 与 callees。
4. **Recall** — 按层级权重、信心、标题/标签命中、新近度与使用次数为分层记忆评分。
5. **Budget** — 先保留记忆、图谱链接与页脚的空间，再挑选代码；必要时在换行处裁剪。
6. **Return** — 返回精确的 `file:line` 范围、链接、记忆与下一步建议。

Packer 把预算视为不变量，而不是建议值。加入链接与页脚后，它会持续移除尾端符号，直到最终估算 Token 数小于或等于请求的预算。默认值会被限制在 200–8,000 Token。

---

## 安装

### 方式 A — 直接从 clone 运行（免安装）

```bash
git clone https://github.com/dirty1234dirty-dev/mneme-graph.git
cd mneme-graph
python -m mneme_graph index
python -m mneme_graph pack "Fix budget overflow in ContextPacker.pack"
```

需要 Python 3.9 或更新版本。没有第三方依赖。

### 方式 B — 安装命令行入口

```bash
python -m pip install .
mneme index
mneme pack "Fix budget overflow in ContextPacker.pack"
mneme-mcp --root /path/to/repository
```

`pip install .` 会安装两个 console script：`mneme`（CLI）与 `mneme-mcp`（stdio 服务器）。安装器在 checkout 内会自动使用启动脚本；如果是已安装包，则退回 `python -m mneme_graph.mcp_server`。

### 指定仓库

在仓库根目录运行，或明确传入 root：

```bash
mneme --root /path/to/repo index
```

Root 解析顺序：

1. `--root`
2. `MNEME_ROOT`
3. 最近一个包含 `.mneme/` 或 `.git/` 的上层目录
4. 当前目录

索引位于 `.mneme/mneme.db`，并会在 `.mneme/` 内创建本地 `.gitignore`，因此默认不会被提交。

---

## 快速开始

```bash
# 建立或增量同步图谱
mneme index

# 生成一次受预算限制的上下文包
mneme pack "Fix budget overflow in ContextPacker.pack" --budget 1200

# 搜索与影响分析
mneme search "context pack" --limit 8
mneme impact ContextPacker --depth 2

# 持久项目记忆
mneme remember \
  --title "Packs reserve memory first" \
  --body "Each pack reserves about 25 percent of its budget for layered memory before code." \
  --kind decision \
  --tags context,budget,memory
mneme recall "budget memory" --limit 5

# 健康检查
mneme status
mneme doctor
```

相关命令支持 `--json`，可取得机器可读输出。`impact` 找不到符号时返回 exit code `2`；`forget` 找不到记忆 id 时也相同。

上下文包是纯 Markdown，例如：

```markdown
# MnemeGraph context pack
Task: Fix budget overflow in ContextPacker.pack
Repo: my-service | Budget: ~1200 tok | Retrieval: code graph + layered memory

## Memory
- [L2/decision] Packs reserve memory first

### `src/context/packer.py:15-191` — ContextPacker (class)
`class ContextPacker`

## Graph links
- Indexer.pack -> ContextPacker  (`src/context/graph.py:243`)

_2 symbols, ~457 tokens. Use mneme_impact for callers/callees and mneme_remember for decisions._
```

---

## 以 GitHub Action 使用

仓库根目录本身就是一个复合式 GitHub Action。它直接从 Action 的 checkout 运行 MnemeGraph，除了 Python 之外不需要安装任何东西；工作流可以建立索引、搜索，或生成受预算限制的 context pack，交给后续步骤使用。

```yaml
name: Context pack
on: [push]
permissions:
  contents: read
jobs:
  context:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - id: mneme
        uses: dirty1234dirty-dev/mneme-graph@v1.1.0
        with:
          command: pack
          query: token budget enforcement in the packer
          budget: "400"
      - name: Show the budget
        env:
          TOKENS: ${{ steps.mneme.outputs.tokens }}
          BUDGET: ${{ steps.mneme.outputs.budget }}
        run: echo "pack used $TOKENS of $BUDGET tokens"
```

| 输入 | 默认 | 用途 |
| --- | --- | --- |
| `command` | `pack` | `pack`、`index`、`search`、`impact` 或 `status`。 |
| `query` | — | `pack` 的任务、`search` 的查询，或 `impact` 的符号。 |
| `budget` | `1200` | Pack 的 Token 预算，100–32000。 |
| `depth` | `2` | `impact` 的调用深度，1–8。 |
| `limit` | `10` | `search` 的最大命中数，1–100。 |
| `working-directory` | `.` | 工作区内的仓库子目录。 |
| `python-version` | `3.12` | Action 使用的 Python，3.9 以上。 |

| 输出 | 内容 |
| --- | --- |
| `command` | 实际执行的命令。 |
| `result` | CLI 的完整 JSON 结果；`pack` 会在 `text` 中包含 Markdown pack。 |
| `tokens` | Pack 使用的 Token；其他命令为空。 |
| `budget` | 请求的 pack 预算；其他命令为空。 |

每次运行也会在工作流页面写入简短的 Markdown 摘要。索引位于工作区的 `.mneme/`；请将它加入 `.gitignore`，或在两次运行之间缓存。Action 只需要 `contents: read` 权限。

---

## 连接客户端

安装器会写入幂等条目、在编辑已有文件前创建时间戳备份、以原子写入保存，并在卸载时只移除自己的条目。它不会存储 Token 或密钥。

```bash
# 先预览
mneme install --target qoder --scope user --dry-run

# 连接单个客户端
mneme install --target claude --scope user

# 连接所有已存在设置的客户端
mneme install --target all --scope user

# 将服务器绑定到单个仓库
mneme install --target cursor --scope project --server-root /path/to/repo

# 只移除 MnemeGraph 条目
mneme uninstall --target claude --scope user
```

`--scope project` 写入当前目录的本地设置路径；`--scope user` 写入家目录。

| 客户端 | 用户设置 | 项目设置 | 条目格式 |
| --- | --- | --- | --- |
| Qoder | `~/.qoder/settings.json` | `.qoder/settings.json` | `mcpServers` + `alwaysAllow` 读取工具 |
| Claude Code | `~/.claude.json` | `.mcp.json` | `mcpServers` |
| Cursor | `~/.cursor/mcp.json` | `.cursor/mcp.json` | `mcpServers` |
| Gemini CLI | `~/.gemini/settings.json` | `.gemini/settings.json` | `mcpServers` |
| VS Code | `Code/User/mcp.json` | `.vscode/mcp.json` | `servers` + `type: stdio` |
| OpenCode | `~/.config/opencode/opencode.json` | `opencode.json` | `mcp` + `type: local`，命令数组 |
| Codex | `~/.codex/config.toml` | `.codex/config.toml` | 带标记的 `[mcp_servers.mneme-graph]` 区块 |
| 任何 MCP 客户端 | 你的配置文件 | 你的配置文件 | 标准 stdio command + args |

Windows 的 VS Code 用户范围会解析到 `%APPDATA%\Code\User\mcp.json`；macOS 与 Linux 使用 `~/.config/Code/User/mcp.json`。

如果使用自定义设置路径，传入 `--path`。如果客户端变更设置格式，先用 `--dry-run` 检查生成的条目，再手动调整。细节与故障排查：[docs/CLIENTS.md](docs/CLIENTS.md)。

<div align="center">
  <img src="docs/assets/client-integration.png" alt="七个第一方客户端适配器与任何 MCP 客户端" width="100%">
</div>

### 手动条目

如果你的客户端未被覆盖，使用标准 stdio 条目。以 clone 为例：

```json
{
  "mcpServers": {
    "mneme-graph": {
      "command": "python",
      "args": [
        "/absolute/path/to/mneme-graph/scripts/mneme_mcp.py",
        "--root",
        "/absolute/path/to/your/repo"
      ]
    }
  }
}
```

如果是已安装包，使用同一个 Python 解释器搭配 `["-m", "mneme_graph.mcp_server", "--root", "/path/to/repo"]` 即可。

---

## MCP 工具

服务器通过 stdio 使用 JSON-RPC 2.0，协商 MCP 协议版本 `2024-11-05`、`2025-03-26` 与 `2025-06-18`；除非设置 `--no-auto-sync` 或 `MNEME_AUTO_SYNC=0`，否则工具访问时会自动同步索引。

| 工具 | 只读 | 用途 |
| --- | --- | --- |
| `mneme_pack` | 是 | 为任务建立 ranked、受 Token 预算限制的上下文包。 |
| `mneme_search` | 是 | 按名称、doc、代码或路径搜索符号。 |
| `mneme_impact` | 是 | 查询最多四层的 callers、callees 与受影响文件。 |
| `mneme_remember` | 否 | 保存持久事实、决定、模式或 SOP。 |
| `mneme_recall` | 是 | 按查询、层级或两者召回记忆。 |
| `mneme_status` | 是 | 索引计数、语言、上次同步、FTS/auto-sync 标志与记忆统计。 |
| `mneme_index` | 否 | 强制或增量同步；通常不需要。 |
| `mneme_consolidate` | 否 | 合并重复标题，归档过期且低信心的 L1 事实。 |
| `mneme_forget` | 否 | 按 id 归档记忆；不做硬删除。 |

工具错误会以 MCP tool error（`isError: true`）返回，不会让服务器崩溃。只读工具带有 `readOnlyHint` 与 `openWorldHint: false`。

协议细节与原始示例：[docs/MCP.md](docs/MCP.md)。

若你的客户端支持 Agent Skills，[skills/mneme-graph/SKILL.md](skills/mneme-graph/SKILL.md) 会教它何时调用 pack、impact、remember 与 recall 工具。每次发布也会附上打包好的 `.skill` 压缩包。

---

## CLI

| 命令 | 功能 |
| --- | --- |
| `mneme index` / `mneme sync` | 建立或增量同步图谱。`--force` 重新解析全部文件。 |
| `mneme pack TASK...` | 建立上下文包。`--budget`、`--no-memory`、`--json`。 |
| `mneme search QUERY` | 搜索符号。`--limit`、`--json`。 |
| `mneme impact SYMBOL` | Callers、callees、受影响文件。`--depth 1..4`、`--json`。 |
| `mneme remember` | 保存记忆。`--title`、`--body`、`--kind`、`--layer`、`--tags`、`--confidence`、`--source`、`--supersedes`。 |
| `mneme recall QUERY` | 召回记忆。`--limit`、`--layer`、`--json`。 |
| `mneme status` | 索引与记忆状态。 |
| `mneme consolidate` | 合并重复项并归档过期事实。`--older-than-days`。 |
| `mneme forget ID` | 按 id 归档记忆。 |
| `mneme export` | 导出所有记忆，包含已归档记录。`--output`。 |
| `mneme install` / `uninstall` | 写入或移除客户端条目。`--target`、`--scope`、`--path`、`--server-root`、`--dry-run`、`--json`。 |
| `mneme mcp` | 从 CLI 启动 stdio 服务器。`--no-auto-sync`。 |
| `mneme doctor` | 显示路径、索引、记忆与客户端设置状态。`--scope`、`--json`。 |

所有命令都接受放在子命令之前的全局 `--root`：

```bash
mneme --root /path/to/repo pack "rename the cache key" --json
```

完整参考与 exit code：[docs/CLI.md](docs/CLI.md)。

---

## 记忆模型

<div align="center">
  <img src="docs/assets/memory-layers.png" alt="四层记忆与生命周期" width="100%">
</div>

| 层级 | 类型 | 权重 | 用途 |
| --- | --- | ---: | --- |
| `L3` | `sop`、`skill` | 4.0 | 代理应每次以相同方式执行的可重复流程。 |
| `L2` | `decision`、`pattern` | 3.2 | 代码库为何如此：取舍与惯例。 |
| `L1` | `fact` | 2.0 | 持久项目事实：路径、版本、不变量、负责人。 |
| `L0` | `episode` | 1.0 | 压缩后的事件，保留足以向下追查的证据。 |

- **去重** — `sha256(normalized body)`；完全相同的内容会合并标签、信心与来源，而不是新增第二行。
- **召回分数** — `层级权重 + 信心 × 2 + 标题/标签/正文命中 + 新近度 + log(1 + 使用次数)`。标题完全匹配会得到更大的加分。
- **合并** — 同一层级与类型中标题重复的项会合并；保留最强内容，并合并标签与来源。
- **只归档，不硬删** — `forget` 设置 `archived=1`；`export` 仍会包含已归档记录。过期规则：`L1`、使用次数为零、信心 `< 0.7`、默认超过 180 天。
- **可追溯** — 每条记录保留来源、信心、创建/更新时间、`supersedes` 与内容哈希。

默认上下文包约保留 25% 预算给记忆（`min(360, max(120, budget // 4))`），其余分配给代码、链接与页脚。记忆文本另有上限。

细节：[docs/MEMORY.md](docs/MEMORY.md)。

---

## 索引范围

| 输入 | 处理方式 |
| --- | --- |
| Python（`.py`、`.pyi`） | 标准库 `ast`；类、函数、方法、import 与调用点。 |
| JavaScript / TypeScript（`.js`、`.jsx`、`.mjs`、`.cjs`、`.ts`、`.tsx`、`.mts`、`.cts`） | 以安全启发式解析类、函数、箭头函数、import 与调用。 |
| Go、Rust、Java、Kotlin、C#、C、C++、Swift、Dart、Ruby、PHP、Lua、Elixir、Scala、Shell | 各语言的声明、import 与调用启发式。 |
| Markdown、RST 与文本（`.md`、`.mdx`、`.rst`、`.txt`） | 标题成为 section 符号。 |
| 配置与标记（`.toml`、`.yaml`、`.yml`、`.json`、`.jsonc`、`.ini`、`.cfg`、`.html`、`.css`、`.scss`、`.sql`） | 以文本符号/片段索引。 |

超过 **512 KiB** 的文件、二进制文件、压缩资产、lock 文件，以及常见 vendor/build 目录（`node_modules`、`.venv`、`dist`、`build`、`target`、`vendor`、缓存、IDE 目录）都会跳过。

解析刻意保持轻量：这些不是完整编译器或 language server。坏掉的文件只会产生警告，不会中止整个索引。调用解析会优先选择同文件同名的符号，其次是 qualified-name 匹配；无法解析的外部调用会保留为图谱目标，但没有本地符号 id。

---

## 架构

<div align="center">
  <img src="docs/assets/architecture.png" alt="MnemeGraph 架构" width="100%">
</div>

```
Agents / IDE clients
        │  MCP stdio (JSON-RPC 2.0)          CLI
        ▼                                      ▼
┌──────────────────────────────────────────────────────┐
│  mneme_graph core (Python 3.9+, standard library)    │
│  code graph · context packer · layered memory        │
│  client installer · CLI · MCP server                 │
└──────────────────────────┬───────────────────────────┘
                           ▼
             SQLite WAL + FTS5 (LIKE fallback)
                    .mneme/mneme.db
```

关键实现特性：

- **可移植存储** — 单一 SQLite 文件、foreign key、哈希索引、WAL 模式，以及解释器支持时的 FTS5。
- **默认增量** — 比较大小与 mtime；只有变更时才哈希；删除已移除文件的行。
- **没有常驻守护进程** — 每个 MCP 会话运行一个进程；CLI 按需打开数据库。
- **没有隐藏服务** — 就地扫描，不上传、不建立仓库影子副本。
- **协议容忍** — 协商 MCP 版本、紧凑 JSON 响应、ping、空 resources/prompts，以及工具层错误。

更多细节：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

---

## 隐私与安全

- **纯本地** — 没有网络、API key、账号或遥测。
- **可审计** — 索引与记忆都是普通 SQLite，可用任何 SQLite 客户端检查。
- **默认被 gitignore** — `.mneme/` 与 `*.mneme-bak-*` 都会被忽略。
- **安装器安全** — 幂等条目、原子写入、时间戳备份，以及只移除 `mneme-graph` 的卸载。
- **MnemeGraph 不写入密钥**，但数据库会保存代码片段与记忆内容。请把 `.mneme/mneme.db` 视为敏感项目数据。
- **备份可能已含密钥** — 备份是客户端设置的完整副本，可能包含原本就存在的敏感信息。不再需要时请检查或删除 `*.mneme-bak-*`。
- **归档而非抹除** — `forget` 会让记忆不再被召回，但仍保留在导出中。若需物理擦除，请删除数据库或手动清除已归档行。

请通过 GitHub Security Advisories 私下报告漏洞。参见 [SECURITY.md](SECURITY.md)。

---

## 限制

- 基准测试只有一个语料库与六个任务。它展示机制，不保证每个仓库都有固定节省比例。
- Token 以 `ceil(字符 / 4)` 估算，不是模型 tokenizer。实际节省会因语言与内容而异。
- Python 以外的解析器是启发式，不是完整语法树。动态 import、生成代码与特殊语法可能被漏掉。
- 调用边以名称解析，并优先同文件匹配。重载与动态分派只是近似。
- 没有 embedding 或向量搜索。检索是词法搜索加图谱扩展，因此速度快且零依赖。
- 客户端设置格式会变化。安装器覆盖 v1.0.0 时本仓库所列的格式；客户端升级后请务必先 dry-run。
- 记忆以仓库 root 为范围。若项目之间不应共享记忆，请使用不同 root（或不同数据库）。

---

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 组件、数据流、schema、同步语义、取舍。 |
| [docs/CLI.md](docs/CLI.md) | 每个命令、标志、JSON 形状与 exit code。 |
| [docs/MCP.md](docs/MCP.md) | 协议协商、工具、原始 JSON-RPC、错误。 |
| [docs/MEMORY.md](docs/MEMORY.md) | 层级、评分、去重、合并、归档。 |
| [docs/CLIENTS.md](docs/CLIENTS.md) | 各客户端路径、条目格式、备份、故障排查。 |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | 语料、任务、Token 模型、结果、复现。 |
| [以 GitHub Action 使用](#以-github-action-使用) | Action 输入、输出与工作流示例。 |
| [CHANGELOG.md](CHANGELOG.md) | 版本记录。 |

README 另有 [English](README.md) 与 [繁體中文](README.zh-TW.md) 版本。

---

## 贡献与社区

- 开 PR 前请先读 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 参与本项目即表示同意 [Code of Conduct](CODE_OF_CONDUCT.md)。
- 使用 GitHub Issues 报告 bug 或提出功能需求；请附上 OS、Python 版本、客户端与最小复现。
- 基于网页的提交必须包含 Developer Certificate of Origin 签署（`Signed-off-by:`），与仓库要求的 sign-off 设置一致。
- 安全报告：[SECURITY.md](SECURITY.md)。
- 版本记录：[CHANGELOG.md](CHANGELOG.md)。

适合入门的贡献：某个语言边界情况的 parser fixture、带 fixture 的新客户端适配器、在公开仓库上新增基准任务，以及让安全模型更清楚的文档修正。

---

## 赞助

MnemeGraph 在公开环境中开发与维护。如果它帮你节省了上下文、时间或 Token，可以支持这份工作：

- [Buy Me a Coffee](https://buymeacoffee.com/dirty1234dj)
- [olithm.com/me](https://www.olithm.com/me) — 在 OLITHM 充值也算支持。

赞助不会换取优先处理、隐藏功能，或对安全模型的影响力。

---

## 许可

GNU Affero General Public License v3.0 或更新版本。参见 [LICENSE](LICENSE)。

如果你将修改版作为网络服务运行，AGPL 要求你向用户提供对应源代码。

---

## 搜索关键词

MnemeGraph、mneme graph、MCP 记忆服务器、Model Context Protocol、代码图谱 MCP、code index、context engineering、上下文包、Token 节省、减少 Token、代理记忆、AI 代理记忆、长期记忆、分层记忆、项目记忆、记忆合并、代码库记忆、本地 RAG、代码 RAG、SQLite FTS5、Python 代码图谱、Claude Code 记忆、Claude Code MCP、Cursor 记忆、Cursor MCP、Qoder MCP、Qoder 记忆、Codex MCP、OpenCode MCP、Gemini CLI MCP、VS Code MCP、GitHub Copilot MCP、编码代理工具、开发者生产力、仓库索引、符号搜索、影响分析、调用图、依赖图、AST 索引、离线编码助手、零依赖 MCP、AGPL 开发工具、GitHub Action、GitHub Marketplace、CI 上下文包、GitHub Actions 代码索引、SuperMemory 替代方案。

繁體中文關鍵字：代碼圖譜、代碼索引、智能體記憶、長期記憶、上下文壓縮、節省 Token、程式碼搜尋、MCP 記憶伺服器、本地優先。
