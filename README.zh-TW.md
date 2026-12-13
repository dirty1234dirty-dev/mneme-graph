<div align="center">
  <img src="docs/assets/hero.png" alt="MnemeGraph — 本地優先的上下文引擎" width="100%">
</div>

<h1 align="center">MnemeGraph</h1>

<p align="center"><strong>用最小的上下文，說清楚這次改動。</strong><br>
本地程式碼圖譜、分層專案記憶與硬性 Token 預算，封裝在一個 MCP 伺服器與一個 CLI 裡。</p>

<p align="center">
  <a href="#快速開始">快速開始</a> ·
  <a href="#以-github-action-使用">GitHub Action</a> ·
  <a href="#連接客戶端">客戶端設定</a> ·
  <a href="#基準測試">基準測試</a> ·
  <a href="#文件">文件</a> ·
  <a href="#贊助">贊助</a>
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
  <img alt="零依賴" src="https://img.shields.io/badge/dependencies-0-48e0bf">
  <img alt="MCP stdio" src="https://img.shields.io/badge/MCP-9%20tools-48e0bf">
  <img alt="7 個客戶端轉接器" src="https://img.shields.io/badge/clients-7-ffb86b">
  <img alt="節省 92.5% Token" src="https://img.shields.io/badge/tokens-92.5%25%20fewer-48e0bf">
  <img alt="38 項測試" src="https://img.shields.io/badge/tests-38%20passing-48e0bf">
  <img alt="AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-9b8cff">
</p>

MnemeGraph 是給編碼代理使用的本地優先上下文引擎。代理不再需要先 grep 整個倉庫、再完整讀取每個命中的檔案；它只要呼叫一次，就能取得足以解釋任務的最小 ranked 符號集合、呼叫連結與持久專案記憶。

它結合三個概念：

- **程式碼圖譜** — 以 SQLite + FTS5 儲存檔案、符號、import 與呼叫邊。
- **分層記憶** — episode、fact、decision、pattern、SOP；會去重、評分、合併與封存，而不是無限堆積。
- **上下文包** — 硬性 Token 預算，內含記憶、程式碼、圖譜連結與頁尾，回報的內容不會默默超標。

所有東西都在你的機器上執行。沒有網路請求、沒有 API key、沒有遙測，也不依賴 Python 標準庫以外的套件。

---

## 為什麼需要它

編碼代理常常把最初的數千個 Token 花在「找出改動應該在哪裡」：

1. 搜尋一個詞；
2. 開啟每個命中的檔案；
3. 讀進大量無關內容；
4. 下一個工作階段又忘記同一個決定。

MnemeGraph 把順序反過來：先建立索引、保留圖譜、召回已沉澱的決定，再回傳精確的 `file:line` 範圍。代理拿到的是地圖，不是草堆。

| 沒有 MnemeGraph | 使用 MnemeGraph |
| --- | --- |
| grep 後完整讀取多個檔案 | 一次 `mneme_pack` 呼叫，取得 ranked 片段 |
| 每個工作階段重新探索 | 自動召回持久決定與事實 |
| 上下文一路膨脹到視窗上限 | 加入連結與頁尾後仍強制遵守的 Token 預算 |
| 為每個客戶端寫黏著層 | 七個客戶端的經驗證設定寫入器 |

---

## 基準測試

<div align="center">
  <img src="docs/assets/token-savings.png" alt="相對 grep + 完整讀取的實測 Token 節省" width="100%">
</div>

在隨附的 `mneme_graph` 套件上量測：**12 個檔案、140 個符號、28,203 個倉庫 Token**、六個代表性任務、預設預算 **1,200 Token**。

| 任務 | MnemeGraph 上下文包 | grep + 讀取 | 節省 | 呼叫數（pack / grep） |
| --- | ---: | ---: | ---: | ---: |
| Context pack | 1,114 | 13,429 | 91.7% | 1 / 7 |
| Index sync | 1,170 | 15,110 | 92.3% | 1 / 6 |
| Layered memory | 1,040 | 14,129 | 92.6% | 1 / 5 |
| Client install | 1,086 | 8,808 | 87.7% | 1 / 4 |
| Impact analysis | 1,141 | 16,241 | 93.0% | 1 / 6 |
| Symbol search | 1,171 | 22,163 | 94.7% | 1 / 7 |
| **合計** | **6,722** | **89,880** | **92.5%** | **6 / 35** |

- 平均上下文包大小：**1,120.3 Token**。
- 工具呼叫：比「grep + 完整讀取每個命中檔案」少 **82.9%**。
- Token 以 `ceil(字元數 / 4)` 估算，與 MnemeGraph 內部規則一致。這是透明近似值，不是特定 tokenizer 的精確計數。
- 基準會完整讀取每個命中檔案。更聰明的代理可能會讀得更少，所以這些數字應視為上限比較，不是對所有倉庫的固定保證。

重現方式：

```bash
python benchmarks/run_benchmark.py
python benchmarks/render_charts.py
```

完整方法與限制：[docs/BENCHMARKS.md](docs/BENCHMARKS.md)。

---

## 運作方式

<div align="center">
  <img src="docs/assets/context-flow.png" alt="從任務到受 Token 預算限制的上下文包" width="100%">
</div>

1. **Sync** — 比對大小與 mtime；只有檔案變更時才計算雜湊。未變更的檔案直接跳過。
2. **Rank** — 以 FTS5 前綴查詢搜尋名稱、qualified name、docstring、程式碼與路徑，必要時退回 LIKE。
3. **Expand** — 在最佳種子周圍加入一跳的 callers 與 callees。
4. **Recall** — 依層級權重、信心、標題/標籤命中、新近度與使用次數為分層記憶評分。
5. **Budget** — 先保留記憶、圖譜連結與頁尾的空間，再挑選程式碼；必要時在換行處裁剪。
6. **Return** — 回傳精確的 `file:line` 範圍、連結、記憶與下一步建議。

Packer 把預算視為不變量，而不是建議值。加入連結與頁尾後，它會持續移除尾端符號，直到最終估算 Token 數小於或等於請求的預算。預設值會被限制在 200–8,000 Token。

---

## 安裝

### 方式 A — 直接從 clone 執行（免安裝）

```bash
git clone https://github.com/dirty1234dirty-dev/mneme-graph.git
cd mneme-graph
python -m mneme_graph index
python -m mneme_graph pack "Fix budget overflow in ContextPacker.pack"
```

需要 Python 3.9 或更新版本。沒有第三方依賴。

### 方式 B — 安裝命令列入口

```bash
python -m pip install .
mneme index
mneme pack "Fix budget overflow in ContextPacker.pack"
mneme-mcp --root /path/to/repository
```

`pip install .` 會安裝兩個 console script：`mneme`（CLI）與 `mneme-mcp`（stdio 伺服器）。安裝器在 checkout 內會自動使用啟動腳本；若是已安裝套件，則退回 `python -m mneme_graph.mcp_server`。

### 指定倉庫

在倉庫根目錄執行，或明確傳入 root：

```bash
mneme --root /path/to/repo index
```

Root 解析順序：

1. `--root`
2. `MNEME_ROOT`
3. 最近一個包含 `.mneme/` 或 `.git/` 的上層目錄
4. 目前目錄

索引位於 `.mneme/mneme.db`，並會在 `.mneme/` 內建立本地 `.gitignore`，因此預設不會被提交。

---

## 快速開始

```bash
# 建立或增量同步圖譜
mneme index

# 產生一次受預算限制的上下文包
mneme pack "Fix budget overflow in ContextPacker.pack" --budget 1200

# 搜尋與影響分析
mneme search "context pack" --limit 8
mneme impact ContextPacker --depth 2

# 持久專案記憶
mneme remember \
  --title "Packs reserve memory first" \
  --body "Each pack reserves about 25 percent of its budget for layered memory before code." \
  --kind decision \
  --tags context,budget,memory
mneme recall "budget memory" --limit 5

# 健康檢查
mneme status
mneme doctor
```

相關命令支援 `--json`，可取得機器可讀輸出。`impact` 找不到符號時回傳 exit code `2`；`forget` 找不到記憶 id 時也相同。

上下文包是純 Markdown，例如：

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

儲存庫根目錄本身就是一個複合式 GitHub Action。它直接從 Action 的 checkout 執行 MnemeGraph，除了 Python 之外不需要安裝任何東西；工作流程可以建立索引、搜尋，或產生受預算限制的 context pack，交給後續步驟使用。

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

| 輸入 | 預設 | 用途 |
| --- | --- | --- |
| `command` | `pack` | `pack`、`index`、`search`、`impact` 或 `status`。 |
| `query` | — | `pack` 的任務、`search` 的查詢，或 `impact` 的符號。 |
| `budget` | `1200` | Pack 的 Token 預算，100–32000。 |
| `depth` | `2` | `impact` 的呼叫深度，1–8。 |
| `limit` | `10` | `search` 的最大命中數，1–100。 |
| `working-directory` | `.` | 工作區內的儲存庫子目錄。 |
| `python-version` | `3.12` | Action 使用的 Python，3.9 以上。 |

| 輸出 | 內容 |
| --- | --- |
| `command` | 實際執行的命令。 |
| `result` | CLI 的完整 JSON 結果；`pack` 會在 `text` 中包含 Markdown pack。 |
| `tokens` | Pack 使用的 Token；其他命令為空。 |
| `budget` | 要求的 pack 預算；其他命令為空。 |

每次執行也會在工作流程頁面寫入簡短的 Markdown 摘要。索引位於工作區的 `.mneme/`；請將它加入 `.gitignore`，或在兩次執行之間快取。Action 只需要 `contents: read` 權限。

---

## 連接客戶端

安裝器會寫入冪等條目、在編輯既有檔案前建立時間戳備份、以原子寫入保存，並在解除安裝時只移除自己的條目。它不會儲存 Token 或密鑰。

```bash
# 先預覽
mneme install --target qoder --scope user --dry-run

# 連接單一客戶端
mneme install --target claude --scope user

# 連接所有已存在設定的客戶端
mneme install --target all --scope user

# 將伺服器綁定到單一倉庫
mneme install --target cursor --scope project --server-root /path/to/repo

# 只移除 MnemeGraph 條目
mneme uninstall --target claude --scope user
```

`--scope project` 寫入目前目錄的本地設定路徑；`--scope user` 寫入家目錄。

| 客戶端 | 使用者設定 | 專案設定 | 條目格式 |
| --- | --- | --- | --- |
| Qoder | `~/.qoder/settings.json` | `.qoder/settings.json` | `mcpServers` + `alwaysAllow` 讀取工具 |
| Claude Code | `~/.claude.json` | `.mcp.json` | `mcpServers` |
| Cursor | `~/.cursor/mcp.json` | `.cursor/mcp.json` | `mcpServers` |
| Gemini CLI | `~/.gemini/settings.json` | `.gemini/settings.json` | `mcpServers` |
| VS Code | `Code/User/mcp.json` | `.vscode/mcp.json` | `servers` + `type: stdio` |
| OpenCode | `~/.config/opencode/opencode.json` | `opencode.json` | `mcp` + `type: local`，命令陣列 |
| Codex | `~/.codex/config.toml` | `.codex/config.toml` | 帶標記的 `[mcp_servers.mneme-graph]` 區塊 |
| 任何 MCP 客戶端 | 你的設定檔 | 你的設定檔 | 標準 stdio command + args |

Windows 的 VS Code 使用者範圍會解析到 `%APPDATA%\Code\User\mcp.json`；macOS 與 Linux 使用 `~/.config/Code/User/mcp.json`。

若使用自訂設定路徑，傳入 `--path`。若客戶端變更設定格式，先用 `--dry-run` 檢查產生的條目，再手動調整。細節與疑難排解：[docs/CLIENTS.md](docs/CLIENTS.md)。

<div align="center">
  <img src="docs/assets/client-integration.png" alt="七個第一方客戶端轉接器與任何 MCP 客戶端" width="100%">
</div>

### 手動條目

若你的客戶端未被涵蓋，使用標準 stdio 條目。以 clone 為例：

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

若是已安裝套件，使用同一個 Python 解譯器搭配 `["-m", "mneme_graph.mcp_server", "--root", "/path/to/repo"]` 即可。

---

## MCP 工具

伺服器透過 stdio 使用 JSON-RPC 2.0，協商 MCP 協定版本 `2024-11-05`、`2025-03-26` 與 `2025-06-18`；除非設定 `--no-auto-sync` 或 `MNEME_AUTO_SYNC=0`，否則工具存取時會自動同步索引。

| 工具 | 唯讀 | 用途 |
| --- | --- | --- |
| `mneme_pack` | 是 | 為任務建立 ranked、受 Token 預算限制的上下文包。 |
| `mneme_search` | 是 | 依名稱、doc、程式碼或路徑搜尋符號。 |
| `mneme_impact` | 是 | 查詢最多四層的 callers、callees 與受影響檔案。 |
| `mneme_remember` | 否 | 保存持久事實、決定、模式或 SOP。 |
| `mneme_recall` | 是 | 依查詢、層級或兩者召回記憶。 |
| `mneme_status` | 是 | 索引計數、語言、上次同步、FTS/auto-sync 旗標與記憶統計。 |
| `mneme_index` | 否 | 強制或增量同步；通常不需要。 |
| `mneme_consolidate` | 否 | 合併重複標題，封存過期且低信心的 L1 事實。 |
| `mneme_forget` | 否 | 依 id 封存記憶；不做硬刪除。 |

工具錯誤會以 MCP tool error（`isError: true`）回傳，不會讓伺服器崩潰。唯讀工具帶有 `readOnlyHint` 與 `openWorldHint: false`。

協定細節與原始範例：[docs/MCP.md](docs/MCP.md)。

若你的客戶端支援 Agent Skills，[skills/mneme-graph/SKILL.md](skills/mneme-graph/SKILL.md) 會教它何時呼叫 pack、impact、remember 與 recall 工具。每次發佈也會附上打包好的 `.skill` 壓縮檔。

---

## CLI

| 命令 | 功能 |
| --- | --- |
| `mneme index` / `mneme sync` | 建立或增量同步圖譜。`--force` 重新解析全部檔案。 |
| `mneme pack TASK...` | 建立上下文包。`--budget`、`--no-memory`、`--json`。 |
| `mneme search QUERY` | 搜尋符號。`--limit`、`--json`。 |
| `mneme impact SYMBOL` | Callers、callees、受影響檔案。`--depth 1..4`、`--json`。 |
| `mneme remember` | 保存記憶。`--title`、`--body`、`--kind`、`--layer`、`--tags`、`--confidence`、`--source`、`--supersedes`。 |
| `mneme recall QUERY` | 召回記憶。`--limit`、`--layer`、`--json`。 |
| `mneme status` | 索引與記憶狀態。 |
| `mneme consolidate` | 合併重複項目並封存過期事實。`--older-than-days`。 |
| `mneme forget ID` | 依 id 封存記憶。 |
| `mneme export` | 匯出所有記憶，包含已封存紀錄。`--output`。 |
| `mneme install` / `uninstall` | 寫入或移除客戶端條目。`--target`、`--scope`、`--path`、`--server-root`、`--dry-run`、`--json`。 |
| `mneme mcp` | 從 CLI 啟動 stdio 伺服器。`--no-auto-sync`。 |
| `mneme doctor` | 顯示路徑、索引、記憶與客戶端設定狀態。`--scope`、`--json`。 |

所有命令都接受放在子命令之前的全域 `--root`：

```bash
mneme --root /path/to/repo pack "rename the cache key" --json
```

完整參考與 exit code：[docs/CLI.md](docs/CLI.md)。

---

## 記憶模型

<div align="center">
  <img src="docs/assets/memory-layers.png" alt="四層記憶與生命週期" width="100%">
</div>

| 層級 | 類型 | 權重 | 用途 |
| --- | --- | ---: | --- |
| `L3` | `sop`、`skill` | 4.0 | 代理應每次以相同方式執行的可重複流程。 |
| `L2` | `decision`、`pattern` | 3.2 | 程式碼庫為何如此：取捨與慣例。 |
| `L1` | `fact` | 2.0 | 持久專案事實：路徑、版本、不變量、負責人。 |
| `L0` | `episode` | 1.0 | 壓縮後的事件，保留足以向下追查的證據。 |

- **去重** — `sha256(normalized body)`；完全相同的內容會合併標籤、信心與來源，而不是新增第二列。
- **召回分數** — `層級權重 + 信心 × 2 + 標題/標籤/內文命中 + 新近度 + log(1 + 使用次數)`。標題完全符合會得到更大的加分。
- **合併** — 同一層級與類型中標題重複的項目會合併；保留最強內容，並聯集標籤與來源。
- **只封存，不硬刪** — `forget` 設定 `archived=1`；`export` 仍會包含已封存紀錄。過期規則：`L1`、使用次數為零、信心 `< 0.7`、預設超過 180 天。
- **可追溯** — 每筆紀錄保留來源、信心、建立/更新時間、`supersedes` 與內容雜湊。

預設上下文包約保留 25% 預算給記憶（`min(360, max(120, budget // 4))`），其餘分配給程式碼、連結與頁尾。記憶文字另有上限。

細節：[docs/MEMORY.md](docs/MEMORY.md)。

---

## 索引範圍

| 輸入 | 處理方式 |
| --- | --- |
| Python（`.py`、`.pyi`） | 標準庫 `ast`；類別、函式、方法、import 與呼叫點。 |
| JavaScript / TypeScript（`.js`、`.jsx`、`.mjs`、`.cjs`、`.ts`、`.tsx`、`.mts`、`.cts`） | 以安全啟發式解析類別、函式、箭頭函式、import 與呼叫。 |
| Go、Rust、Java、Kotlin、C#、C、C++、Swift、Dart、Ruby、PHP、Lua、Elixir、Scala、Shell | 各語言的宣告、import 與呼叫啟發式。 |
| Markdown、RST 與文字（`.md`、`.mdx`、`.rst`、`.txt`） | 標題成為 section 符號。 |
| 設定與標記（`.toml`、`.yaml`、`.yml`、`.json`、`.jsonc`、`.ini`、`.cfg`、`.html`、`.css`、`.scss`、`.sql`） | 以文字符號/片段索引。 |

超過 **512 KiB** 的檔案、二進位檔、壓縮資產、lock 檔，以及常見的 vendor/build 目錄（`node_modules`、`.venv`、`dist`、`build`、`target`、`vendor`、快取、IDE 目錄）都會跳過。

解析刻意保持輕量：這些不是完整編譯器或 language server。壞掉的檔案只會產生警告，不會中止整個索引。呼叫解析會優先選擇同檔同名的符號，其次是 qualified-name 符合；無法解析的外部呼叫會保留為圖譜目標，但沒有本地符號 id。

---

## 架構

<div align="center">
  <img src="docs/assets/architecture.png" alt="MnemeGraph 架構" width="100%">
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

關鍵實作特性：

- **可攜式儲存** — 單一 SQLite 檔案、foreign key、雜湊索引、WAL 模式，以及解譯器支援時的 FTS5。
- **預設增量** — 比對大小與 mtime；只有變更時才雜湊；刪除已移除檔案的資料列。
- **沒有常駐守護程序** — 每個 MCP 工作階段執行一個程序；CLI 按需開啟資料庫。
- **沒有隱藏服務** — 就地掃描，不上傳、不建立倉庫影子副本。
- **協定容忍** — 協商 MCP 版本、緊湊 JSON 回應、ping、空 resources/prompts，以及工具層錯誤。

更多細節：[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

---

## 隱私與安全

- **純本地** — 沒有網路、API key、帳號或遙測。
- **可稽核** — 索引與記憶都是普通 SQLite，可用任何 SQLite 客戶端檢查。
- **預設被 gitignore** — `.mneme/` 與 `*.mneme-bak-*` 都會被忽略。
- **安裝器安全** — 冪等條目、原子寫入、時間戳備份，以及只移除 `mneme-graph` 的解除安裝。
- **MnemeGraph 不寫入密鑰**，但資料庫會保存程式碼片段與記憶內容。請把 `.mneme/mneme.db` 視為敏感專案資料。
- **備份可能已含密鑰** — 備份是客戶端設定的完整副本，可能包含原本就存在的敏感資訊。不再需要時請檢查或刪除 `*.mneme-bak-*`。
- **封存而非抹除** — `forget` 會讓記憶不再被召回，但仍保留在匯出中。若需物理抹除，請刪除資料庫或手動清除已封存資料列。

請透過 GitHub Security Advisories 私下回報漏洞。參見 [SECURITY.md](SECURITY.md)。

---

## 限制

- 基準測試只有一個語料庫與六個任務。它展示機制，不保證每個倉庫都有固定節省比例。
- Token 以 `ceil(字元 / 4)` 估算，不是模型 tokenizer。實際節省會因語言與內容而異。
- Python 以外的解析器是啟發式，不是完整語法樹。動態 import、生成程式碼與特殊語法可能被漏掉。
- 呼叫邊以名稱解析，並優先同檔符合。多載與動態分派只是近似。
- 沒有 embedding 或向量搜尋。檢索是詞彙搜尋加圖譜擴展，因此速度快且零依賴。
- 客戶端設定格式會變動。安裝器涵蓋 v1.0.0 時本倉庫所列的格式；客戶端升級後請務必先 dry-run。
- 記憶以倉庫 root 為範圍。若專案之間不應共享記憶，請使用不同 root（或不同資料庫）。

---

## 文件

| 文件 | 內容 |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 元件、資料流、schema、同步語意、取捨。 |
| [docs/CLI.md](docs/CLI.md) | 每個命令、旗標、JSON 形狀與 exit code。 |
| [docs/MCP.md](docs/MCP.md) | 協定協商、工具、原始 JSON-RPC、錯誤。 |
| [docs/MEMORY.md](docs/MEMORY.md) | 層級、評分、去重、合併、封存。 |
| [docs/CLIENTS.md](docs/CLIENTS.md) | 各客戶端路徑、條目格式、備份、疑難排解。 |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | 語料、任務、Token 模型、結果、重現。 |
| [以 GitHub Action 使用](#以-github-action-使用) | Action 輸入、輸出與工作流程範例。 |
| [CHANGELOG.md](CHANGELOG.md) | 版本紀錄。 |

README 另有 [English](README.md) 與 [简体中文](README.zh-CN.md) 版本。

---

## 貢獻與社群

- 開 PR 前請先讀 [CONTRIBUTING.md](CONTRIBUTING.md)。
- 參與本專案即表示同意 [Code of Conduct](CODE_OF_CONDUCT.md)。
- 使用 GitHub Issues 回報 bug 或提出功能需求；請附上 OS、Python 版本、客戶端與最小重現。
- 基於網頁的提交必須包含 Developer Certificate of Origin 簽署（`Signed-off-by:`），與倉庫要求的 sign-off 設定一致。
- 安全回報：[SECURITY.md](SECURITY.md)。
- 版本紀錄：[CHANGELOG.md](CHANGELOG.md)。

適合入門的貢獻：某個語言邊界情況的 parser fixture、附 fixture 的新客戶端轉接器、在公開倉庫上新增基準任務，以及讓安全模型更清楚的文件修正。

---

## 贊助

MnemeGraph 在公開環境中開發與維護。如果它幫你節省了上下文、時間或 Token，可以支持這份工作：

- [Buy Me a Coffee](https://buymeacoffee.com/dirty1234dj)
- [olithm.com/me](https://www.olithm.com/me) — 在 OLITHM 儲值也算支持。

贊助不會換取優先處理、隱藏功能，或對安全模型的影響力。

---

## 授權

GNU Affero General Public License v3.0 或更新版本。參見 [LICENSE](LICENSE)。

若你將修改版作為網路服務執行，AGPL 要求你向使用者提供對應原始碼。

---

## 搜尋關鍵字

MnemeGraph、mneme graph、MCP 記憶伺服器、Model Context Protocol、程式碼圖譜 MCP、code index、context engineering、上下文包、Token 節省、減少 Token、代理記憶、AI 代理記憶、長期記憶、分層記憶、專案記憶、記憶合併、程式碼庫記憶、本地 RAG、程式碼 RAG、SQLite FTS5、Python 程式碼圖譜、Claude Code 記憶、Claude Code MCP、Cursor 記憶、Cursor MCP、Qoder MCP、Qoder 記憶、Codex MCP、OpenCode MCP、Gemini CLI MCP、VS Code MCP、GitHub Copilot MCP、編碼代理工具、開發者生產力、倉庫索引、符號搜尋、影響分析、呼叫圖、依賴圖、AST 索引、離線編碼助理、零依賴 MCP、AGPL 開發工具、GitHub Action、GitHub Marketplace、CI 上下文包、GitHub Actions 程式碼索引、SuperMemory 替代方案。

簡體中文關鍵字：代码图谱、代码索引、智能体记忆、长期记忆、上下文压缩、节省 Token、代码搜索、MCP 记忆服务器、本地优先。
