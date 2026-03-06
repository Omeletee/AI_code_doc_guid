# AI Code Doc & Guide

This repository contains two powerful tools for AI-assisted coding:
1.  **Skill (`code-doc-guid`)**: A lightweight, zero-dependency Python script for codebase navigation.
2.  **MCP Server (`code-graph-mcp`)**: A heavyweight, compiler-grade Code Graph service for Trae IDE.

## 📦 Downloads

Check the [Releases](../../releases) page for the latest builds:
- `code-doc-guid.skill`: For Trae Skills.
- `code-graph-mcp.zip`: For MCP Server deployment.

## 🚀 Installation & Deployment

### Option A: AI Editors (.skill Import)
**Compatible with**: Trae, and other editors supporting the `.skill` format.
**Requirements**: None (Uses built-in environment).

1.  Download `code-doc-guid.skill` from [Releases](../../releases).
2.  Import into your editor:
    *   **Trae**: Open **Skills Panel** -> **Import Skill** -> Select file.
    *   **Others**: Refer to your editor's documentation on importing skills.

### Option B: Universal CLI (VS Code, Cursor, Terminal)
**Requirements**: Any Python 3.8+ environment. **Zero external dependencies** (no `pip install` needed).

1.  Copy `skill/scripts/codebase_manager.py` to your project (e.g., in `.scripts/`).
2.  Run directly from your terminal:
    ```bash
    # 1. Update Index
    python .scripts/codebase_manager.py update

    # 2. Search Code
    python .scripts/codebase_manager.py search "auth logic"

    # 3. Analyze File
    python .scripts/codebase_manager.py inspect "UserService"
    ```
3.  **Tip**: You can add this as a Task in VS Code or a script in `package.json`.

### Option C: MCP Server (For power users)
**Requirements**: 
- Python 3.10+
- Node.js 18+ (for TypeScript sidecar)

1.  Download `code-graph-mcp.zip` and unzip to a permanent location (e.g., `C:\Tools\code-graph-mcp`).
2.  **Install Dependencies**:
    ```bash
    cd code-graph-mcp
    pip install -r requirements.txt
    cd src/sidecar && npm install
    ```
3.  **Configure Trae**:
    Open `%APPDATA%\Trae\config.json` (or via Settings UI) and add:
    ```json
    "mcpServers": {
      "code-graph": {
        "command": "python",
        "args": ["C:/Tools/code-graph-mcp/src/main.py"]
      }
    }
    ```
4.  **Restart Trae**: The server will start automatically in the background.

## 📄 Documentation

- [Skill Documentation](skill/README.md)
- [MCP Documentation](mcp/README.md)
