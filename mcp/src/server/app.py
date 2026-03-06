from mcp.server.fastmcp import FastMCP
import networkx as nx
import sqlite3
import os
import logging
import json
from typing import List, Optional

from server.sidecar import sidecar
from server.lang.python_analyzer import python_analyzer
from server.graph import code_graph

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("code-graph-mcp")

# Initialize FastMCP server
mcp = FastMCP("Code Graph MCP")

# Global state (in-memory for now, will be persistent later)
graph = nx.DiGraph()
db_conn = None

def get_db_path():
    # Store DB in .trae/mcp/code-graph-mcp/data/
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "code_graph.db")

def init_db():
    global db_conn
    db_path = get_db_path()
    db_conn = sqlite3.connect(db_path, check_same_thread=False)
    
    # Performance optimization: WAL mode + Normal synchronous
    db_conn.execute("PRAGMA journal_mode=WAL;")
    db_conn.execute("PRAGMA synchronous=NORMAL;")
    
    cursor = db_conn.cursor()
    
    # Create tables based on schema design
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            path TEXT UNIQUE,
            last_modified REAL,
            language TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS symbols (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            name TEXT,
            kind TEXT,
            line INTEGER,
            character INTEGER,
            FOREIGN KEY(file_id) REFERENCES files(id)
        )
    """)

    # Imports table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS imports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER,
            module TEXT,
            line INTEGER,
            FOREIGN KEY(file_id) REFERENCES files(id)
        )
    """)
    
    # FTS5 for search
    cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(
            path,
            content,
            symbol_names
        )
    """)
    
    db_conn.commit()

def save_file_info(cursor, path, language, content, symbols, imports):
    # Upsert file
    cursor.execute("INSERT OR REPLACE INTO files (path, last_modified, language) VALUES (?, ?, ?)",
                   (path, os.path.getmtime(path), language))
    file_id = cursor.lastrowid
    # If it was an update, we might need to get the ID again if lastrowid didn't work as expected with REPLACE
    # But REPLACE deletes and inserts, so ID changes. That's fine for now.
    
    # Clear old symbols/imports for this file (if any, though REPLACE changed ID)
    # Actually with REPLACE, the old row is gone, but we need to check if there are orphan symbols from previous ID?
    # For simplicity in V1, we just insert.
    
    # Insert Symbols
    for sym in symbols:
        cursor.execute("INSERT INTO symbols (file_id, name, kind, line, character) VALUES (?, ?, ?, ?, ?)",
                       (file_id, sym['name'], sym['kind'], sym['line'], sym['character']))
        
    # Insert Imports
    for imp in imports:
        cursor.execute("INSERT INTO imports (file_id, module, line) VALUES (?, ?, ?)",
                       (file_id, imp['module'], imp['line']))

    # Insert into FTS
    symbol_names = " ".join([s['name'] for s in symbols])
    cursor.execute("INSERT INTO search_index (path, content, symbol_names) VALUES (?, ?, ?)",
                   (path, content, symbol_names))

@mcp.tool()
async def update_index(changed_paths: List[str]) -> str:
    """
    增量更新，支持文件变动后快速同步
    
    Args:
        changed_paths: 变动的文件路径列表（绝对路径）
    """
    cursor = db_conn.cursor()
    updated_count = 0
    deleted_count = 0
    
    try:
        for file_path in changed_paths:
            file_path = os.path.abspath(file_path)
            
            # 1. Check if file exists (Update/Add vs Delete)
            if not os.path.exists(file_path):
                # Handle Delete
                cursor.execute("SELECT id FROM files WHERE path = ?", (file_path,))
                row = cursor.fetchone()
                if row:
                    file_id = row[0]
                    cursor.execute("DELETE FROM symbols WHERE file_id = ?", (file_id,))
                    cursor.execute("DELETE FROM imports WHERE file_id = ?", (file_id,))
                    cursor.execute("DELETE FROM files WHERE id = ?", (file_id,))
                    cursor.execute("DELETE FROM search_index WHERE path = ?", (file_path,))
                    deleted_count += 1
                continue
            
            # Handle Update/Add
            # First clean up old data for this file
            cursor.execute("SELECT id FROM files WHERE path = ?", (file_path,))
            row = cursor.fetchone()
            if row:
                file_id = row[0]
                cursor.execute("DELETE FROM symbols WHERE file_id = ?", (file_id,))
                cursor.execute("DELETE FROM imports WHERE file_id = ?", (file_id,))
                cursor.execute("DELETE FROM files WHERE id = ?", (file_id,))
                cursor.execute("DELETE FROM search_index WHERE path = ?", (file_path,))
            
            # Now re-index this single file
            await _index_single_file(cursor, file_path)
            updated_count += 1
            
        db_conn.commit()
        
        # Rebuild Graph
        code_graph.rebuild_from_db(db_conn)
        
        return f"Updated index: {updated_count} files updated, {deleted_count} files deleted."
        
    except Exception as e:
        return f"Update failed: {str(e)}"

async def _index_single_file(cursor, file_path: str):
    """
    Helper to index a single file.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in ('.py', '.js', '.ts', '.jsx', '.tsx', '.md', '.txt', '.json'):
        return

    try:
        # Read content
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            
        # Insert into files table
        cursor.execute(
            "INSERT INTO files (path, last_modified, language) VALUES (?, ?, ?)",
            (file_path, os.path.getmtime(file_path), ext[1:])
        )
        file_id = cursor.lastrowid
        
        # Parse Symbols & Imports based on language
        symbols = []
        imports = []
        
        if ext == '.py':
            result = python_analyzer.parse_file(file_path)
            symbols = result.get('symbols', [])
            imports = result.get('imports', [])
            
        elif ext in ('.js', '.ts', '.jsx', '.tsx'):
            try:
                # Call Sidecar
                result = await sidecar.request("analyze_ts_file", {"file": file_path})
                if result:
                    symbols = result.get('symbols', [])
                    imports = result.get('imports', [])
            except Exception as e:
                print(f"Sidecar error for {file_path}: {e}")

        # Batch Insert Symbols
        if symbols:
            symbol_data = [
                (file_id, s['name'], s['kind'], s['line'], s['character'])
                for s in symbols
            ]
            cursor.executemany(
                "INSERT INTO symbols (file_id, name, kind, line, character) VALUES (?, ?, ?, ?, ?)",
                symbol_data
            )
            
        # Batch Insert Imports
        if imports:
            import_data = [
                (file_id, imp['module'], imp['line'])
                for imp in imports
            ]
            cursor.executemany(
                "INSERT INTO imports (file_id, module, line) VALUES (?, ?, ?)",
                import_data
            )

        # Update FTS Index
        symbol_names = " ".join([s['name'] for s in symbols])
        cursor.execute(
            "INSERT INTO search_index (path, content, symbol_names) VALUES (?, ?, ?)",
            (file_path, content, symbol_names)
        )
        
    except Exception as e:
        print(f"Failed to process {file_path}: {e}")

@mcp.tool()
async def index_project(root_path: str) -> str:
    """
    全量索引并建立统一图谱
    
    Args:
        root_path: 项目根目录绝对路径
    """
    if not os.path.exists(root_path):
        return f"Error: Path {root_path} does not exist"
        
    try:
        cursor = db_conn.cursor()
        
        # 1. Clear existing data (Full Re-index)
        cursor.execute("DELETE FROM search_index")
        cursor.execute("DELETE FROM symbols")
        cursor.execute("DELETE FROM imports")
        cursor.execute("DELETE FROM files")
        
        indexed_count = 0
        
        for root, dirs, files in os.walk(root_path):
            # Skip hidden folders and common ignore dirs
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', 'venv', '.venv', '__pycache__', 'dist', 'build')]
            
            for file in files:
                file_path = os.path.abspath(os.path.join(root, file))
                ext = os.path.splitext(file)[1].lower()
                
                # Filter supported extensions
                if ext not in ('.py', '.js', '.ts', '.jsx', '.tsx', '.md', '.txt', '.json'):
                    continue
                    
                await _index_single_file(cursor, file_path)
                indexed_count += 1
                        
        db_conn.commit()
        
        # Rebuild Graph
        code_graph.rebuild_from_db(db_conn)
        
        return f"Successfully indexed {indexed_count} files in {root_path}"
        
    except Exception as e:
        return f"Indexing failed: {str(e)}"

@mcp.tool()
async def search_code(query: str, limit: int = 10) -> List[str]:
    """
    SQLite FTS5 关键词检索
    
    Args:
        query: 搜索关键词
        limit: 返回结果数量限制
    """
    cursor = db_conn.cursor()
    try:
        # FTS5 MATCH query
        # 注意：这里需要处理用户输入，防止 SQL 注入或语法错误
        # 简单起见，假设用户只输入单词
        safe_query = query.replace('"', '""')
        
        cursor.execute(
            "SELECT path, snippet(search_index, 1, '<b>', '</b>', '...', 64) FROM search_index WHERE search_index MATCH ? LIMIT ?",
            (f'"{safe_query}"', limit)
        )
        results = cursor.fetchall()
        
        formatted_results = []
        for path, snippet in results:
            formatted_results.append(f"{path}\nSnippet: {snippet}")
            
        return formatted_results if formatted_results else ["No results found."]
        
    except Exception as e:
        return [f"Search error: {str(e)}"]

@mcp.tool()
async def find_symbol(query: str, language: Optional[str] = None) -> str:
    """
    定义定位（支持文件 + 行号）
    """
    cursor = db_conn.cursor()
    try:
        sql = """
            SELECT s.id, s.name, s.kind, f.path, s.line 
            FROM symbols s
            JOIN files f ON s.file_id = f.id
            WHERE s.name LIKE ?
        """
        params = [f"%{query}%"]
        
        if language:
            sql += " AND f.language = ?"
            params.append(language)
            
        sql += " LIMIT 20"
        
        cursor.execute(sql, params)
        results = cursor.fetchall()
        
        if not results:
            return "No symbols found."
            
        output = []
        for sym_id, name, kind, path, line in results:
            output.append(f"[{sym_id}] {name} ({kind}) at {path}:{line}")
            
        return "\n".join(output)
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
async def inspect_file_impact(file_path: str, depth: int = 3) -> str:
    """
    改单文件影响面分析
    """
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
        
    try:
        # Normalize path
        file_path = os.path.abspath(file_path)
        impact = code_graph.get_impact_scope(file_path, depth)
        
        if "error" in impact:
            # Maybe path normalization failed to match DB, try relative path?
            # Or try searching for file by partial match?
            # For now, return error
            return f"Error: {impact['error']}"
            
        lines = [f"Impact Analysis for {file_path} (Depth {depth}):"]
        lines.append(f"Total impacted files: {impact['impact_count']}")
        
        for node in impact['impacted_nodes']:
            # Pretty print depth
            indent = "  " * node['depth']
            lines.append(f"{indent}- {node['id']}")
            
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def dry_run_refactor(action: str, target: str, new_name: Optional[str] = None) -> str:
    """
    重命名/移动前影响预估与风险评级
    
    Args:
        action: 'rename' or 'move'
        target: file path or symbol name
        new_name: new name or path
    """
    if action not in ('rename', 'move'):
        return "Unsupported action. Only 'rename' and 'move' are supported."
        
    target = os.path.abspath(target)
    if not os.path.exists(target):
        return f"Target not found: {target}"
        
    impact = code_graph.get_impact_scope(target, depth=10)
    if "error" in impact:
        return f"Error: {impact['error']}"
        
    count = impact['impact_count']
    risk = "Low"
    if count > 50:
        risk = "High"
    elif count > 10:
        risk = "Medium"
        
    lines = [f"Dry Run Refactor: {action} {target} -> {new_name}"]
    lines.append(f"Risk Level: {risk}")
    lines.append(f"Impact Scope: {count} files directly or transitively affected.")
    
    if count > 0:
        lines.append("\nTop 10 Impacted Files:")
        for node in impact['impacted_nodes'][:10]:
            lines.append(f"- {node['id']} (Depth {node['depth']})")
        if count > 10:
            lines.append(f"... and {count - 10} more.")
            
    return "\n".join(lines)

@mcp.tool()
async def find_references(symbol_id: int) -> str:
    """
    精确引用查找（TS/Python）
    """
    cursor = db_conn.cursor()
    try:
        # 1. Get symbol location
        cursor.execute("SELECT file_id, name, line, character FROM symbols WHERE id = ?", (symbol_id,))
        row = cursor.fetchone()
        if not row:
            return "Symbol not found."
            
        file_id, name, line, character = row
        
        cursor.execute("SELECT path, language FROM files WHERE id = ?", (file_id,))
        file_row = cursor.fetchone()
        if not file_row:
            return "File not found."
            
        file_path, language = file_row
        
        # 2. Call analyzer based on language
        refs = []
        if language == 'py':
            refs = python_analyzer.find_references(file_path, line, character)
        elif language in ('ts', 'js', 'jsx', 'tsx'):
            # Sidecar expects 1-based line
            try:
                refs = await sidecar.request("find_references", {
                    "file": file_path,
                    "line": line,
                    "character": character
                })
            except Exception as e:
                return f"Sidecar error: {str(e)}"
            
        if not refs:
             return "No references found."
             
        if isinstance(refs, dict) and "error" in refs:
            return f"Error finding references: {refs['error']}"

        # 3. Format output
        output = [f"References for '{name}' (from {file_path}:{line}):"]
        for ref in refs:
            # Normalize keys
            r_path = ref.get('path') or ref.get('module_path')
            r_line = ref.get('line')
            r_code = ref.get('code') or ""
            output.append(f"- {r_path}:{r_line}  {r_code}")
            
        return "\n".join(output)
            
    except Exception as e:
        return f"Error: {str(e)}"

@mcp.tool()
async def export_architecture(format: str = "json") -> str:
    """
    导出分层图与依赖图
    
    Args:
        format: 'json', 'markdown', or 'mermaid'
    """
    if format == 'json':
        data = nx.node_link_data(code_graph.graph)
        return json.dumps(data, indent=2)
        
    elif format == 'markdown':
        # 聚合为文件级依赖
        files = [n for n, d in code_graph.graph.nodes(data=True) if d.get('type') == 'file']
        lines = ["# Architecture Overview (File Level)", ""]
        
        # Sort by most dependencies (central hubs)
        files = sorted(files, key=lambda n: code_graph.graph.out_degree(n), reverse=True)
        
        for f in files:
            # Get outgoing edges that point to other FILES
            deps = []
            for neighbor in code_graph.graph.successors(f):
                if code_graph.graph.nodes[neighbor].get('type') == 'file':
                    deps.append(os.path.basename(neighbor))
            
            if deps:
                lines.append(f"- **{os.path.basename(f)}** imports: {', '.join(deps)}")
            
        return "\n".join(lines)

    elif format == 'mermaid':
        lines = ["graph TD"]
        files = [n for n, d in code_graph.graph.nodes(data=True) if d.get('type') == 'file']
        
        # Use a set to avoid duplicate edges
        edges = set()
        
        for f in files:
            fname = os.path.basename(f)
            # Sanitize for mermaid id (simple hash or clean string)
            fid = fname.replace('.', '_').replace('-', '_').replace(' ', '_')
            
            for neighbor in code_graph.graph.successors(f):
                if code_graph.graph.nodes[neighbor].get('type') == 'file':
                    nname = os.path.basename(neighbor)
                    nid = nname.replace('.', '_').replace('-', '_').replace(' ', '_')
                    edges.add(f"    {fid}[{fname}] --> {nid}[{nname}]")
        
        lines.extend(sorted(list(edges)))
        return "\n".join(lines)
        
    else:
        return f"Unsupported format: {format}"

# Initialize DB on startup (this might need a lifecycle hook if FastMCP supports it, 
# or just lazy init on first request, or global init)
init_db()
