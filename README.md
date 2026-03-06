# AI Code Doc & Guide

This repository contains two powerful tools for AI-assisted coding:
1.  **Skill (`code-doc-guid`)**: A lightweight, zero-dependency Python script for codebase navigation.
2.  **MCP Server (`code-graph-mcp`)**: A heavyweight, compiler-grade Code Graph service for Trae IDE.

## 📦 Downloads

Check the [Releases](../../releases) page for the latest builds:
- `code-doc-guid.skill`: For Trae Skills.
- `code-graph-mcp.zip`: For MCP Server deployment.

## 🚀 Installation & Deployment

### Option A: Lightweight Skill (Recommended for most users)
**Requirements**: None (Uses built-in Python environment).

1.  Download `code-doc-guid.skill` from [Releases](../../releases).
2.  Open Trae IDE -> **Skills Panel** -> **Import Skill**.
3.  Select the `.skill` file.
4.  **Auto-detection**: Trae will automatically detect and use the built-in Python runtime. No `pip install` required.

### Option B: MCP Server (For power users)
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
