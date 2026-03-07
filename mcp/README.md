# Code Graph MCP - 编译器级代码理解服务

**Code Graph MCP** 是一个专为 AI 辅助编程设计的高级 MCP (Model Context Protocol) 服务。它通过构建精确的代码依赖图谱，赋予 AI **“编译器级”** 的项目理解能力，从而实现精准的代码导航、影响面分析和重构预演。

## 🌟 核心能力

与传统的基于文本/Regex 的搜索不同，Code Graph MCP 基于 **AST (抽象语法树)** 和 **LSP (语言服务协议)** 技术，提供以下核心能力：

1.  **精确符号导航**：
    -   能区分 `class User` 和 `variable user`。
    -   支持跨文件的 **“查找引用” (Find References)**，准确率接近 IDE。
2.  **深度影响面分析**：
    -   **`inspect_file_impact`**：修改一个文件，递归计算会波及哪些下游文件（Transitive Impact）。
    -   **`dry_run_refactor`**：在重构前预演风险，自动评级（High/Medium/Low）。
3.  **架构可视化**：
    -   **`export_architecture`**：一键导出项目的依赖关系图（支持 Mermaid 流程图），帮助快速理清模块关系。
4.  **高效增量同步**：
    -   **`update_index`**：文件变动后毫秒级同步，无需全量重建索引。

## 🏗️ 技术架构

本项目采用 **双进程架构** 以兼顾 Python 的数据处理能力和 Node.js 的前端生态兼容性：

```mermaid
graph TD
    Client[Trae / MCP Client] <-->|Stdio / SSE| PythonServer[Python MCP Server]
    PythonServer <-->|SQLite| DB[(code_graph.db)]
    PythonServer <-->|NetworkX| MemoryGraph[内存依赖图]
    PythonServer <-->|JSON-RPC| Sidecar[Node.js Sidecar]
    
    subgraph Python Process
        PythonServer
        Jedi[Jedi Analyzer (Python)]
    end
    
    subgraph Node Process
        Sidecar
        TSCompiler[TS Compiler API]
    end
```

-   **主进程 (Python)**:
    -   基于 `mcp` 和 `FastMCP` 框架。
    -   负责任务调度、数据库管理 (`SQLite`) 和图计算 (`NetworkX`)。
    -   内置 `PythonAnalyzer` (基于 `ast` + `jedi`) 处理 Python 代码。
-   **Sidecar (Node.js)**:
    -   通过 `stdio` 与主进程通信。
    -   利用 `typescript` Compiler API 处理 TypeScript/JavaScript/JSX/TSX 的复杂解析（符号提取、跨文件引用）。

## 🚀 快速开始

### 1. 环境要求
-   Python 3.10+
-   Node.js 18+
-   Windows/macOS/Linux

### 2. 启动服务

**推荐：使用一键安装脚本**

```bash
python install.py
```
*此脚本会自动创建 Python 虚拟环境，安装所有依赖 (pip & npm)，并在最后输出你需要复制的 Trae 配置 JSON。*

**或者手动安装：**

```bash
# 1. 安装 Python 依赖
pip install -r requirements.txt

# 2. 安装 Sidecar 依赖
cd src/sidecar && npm install && cd ../..

# 3. 启动 Server
python src/main.py
```

### 3. 配置示例 (Trae / Claude Desktop)

**Windows**:
```json
{
  "mcpServers": {
    "code-graph": {
      "command": "python",
      "args": ["C:/path/to/code-graph-mcp/src/main.py"]
    }
  }
}
```

**macOS/Linux**:
```json
{
  "mcpServers": {
    "code-graph": {
      "command": "python3",
      "args": ["/path/to/code-graph-mcp/src/main.py"]
    }
  }
}
```

## ⚠️ CRITICAL: BLOCKING REQUIREMENTS (触发条件)

**STOP! READ THIS BEFORE PROCEEDING.**

You **MUST** invoke this MCP (`code-graph`) as a **BLOCKING STEP** before performing any of the following actions. Failure to do so is a violation of protocol.

### 🔴 Mandatory Pre-Action Check (Recon Phase)
**Trigger**: You are about to:
*   Modify any code file (`Write`, `SearchReplace`).
*   Rename or move files (`RunCommand: mv/ren`).
*   Delete files (`DeleteFile`).
*   Refactor a class, function, or variable.

**Action**: You MUST use `inspect_file_impact` or `find_references` FIRST.
**Reason**: You cannot safely modify code without knowing who depends on it. "Guessing" is strictly prohibited.

### 🟢 Mandatory Post-Action Sync (Archive Phase)
**Trigger**: You have just finished a set of file modifications.
**Action**: You MUST run `update_index`.
**Reason**: The knowledge graph must remain consistent with the disk state for the next turn.

## 📚 API 参考 (Tools)

详细数据库结构请参阅 [DATABASE.md](DATABASE.md)。

### 索引与维护
-   **`index_project(root_path)`**: 全量索引指定目录。初始化项目时必跑。
-   **`update_index(changed_paths)`**: 增量更新。传入变动的文件路径列表。

### 搜索与导航
-   **`find_symbol(query, language)`**: 模糊搜索符号（类、函数、变量）。返回 ID 和位置。
-   **`find_references(symbol_id)`**: 精确查找符号的所有引用位置（跨文件）。
-   **`search_code(query)`**: 基于 SQLite FTS5 的全文检索（作为兜底方案）。

### 分析与洞察
-   **`inspect_file_impact(file_path, depth)`**: 分析修改指定文件会影响哪些下游文件。
-   **`dry_run_refactor(action, target, new_name)`**: 模拟重构操作（重命名/移动），评估风险和波及范围。
-   **`export_architecture(format)`**: 导出架构图。支持 `json` (NetworkX node-link) 或 `mermaid` (流程图)。

## 🚧 局限性与未来计划

### 已知局限 (v1.0)
1.  **TypeScript 路径解析**：目前对 `tsconfig.json` 的 `paths` (Alias) 支持有限，主要依赖相对路径和文件名启发式匹配。
2.  **Sidecar 通信**：基于标准输入输出，传输大量数据时可能存在性能瓶颈。

### 未来路线图 (Milestone E+)
-   [ ] **LSP 协议标准化**：将 Sidecar 改造为标准 LSP Client，直接对接 `pyright` / `volar`。
-   [ ] **图数据库迁移**：对于超大型项目 (>100k 文件)，迁移至 Kùzu 或 Neo4j。
-   [ ] **智能摘要**：结合 LLM 在索引时生成代码摘要，支持语义级搜索。

---
*Created by AI *
