# 数据库结构与操作指南

本文档详细描述了 Code Graph MCP 使用的 SQLite 数据库 (`code_graph.db`) 的结构，用于存储项目元数据、符号定义和依赖关系。

## 1. 架构概览

数据库采用标准化的关系模型进行存储，并使用 FTS5 虚拟表进行全文检索。

```mermaid
erDiagram
    FILES ||--o{ SYMBOLS : 包含
    FILES ||--o{ IMPORTS : 声明
    FILES ||--|| SEARCH_INDEX : 索引为

    FILES {
        int id PK
        string path UK
        float last_modified
        string language
    }

    SYMBOLS {
        int id PK
        int file_id FK
        string name
        string kind
        int line
        int character
    }

    IMPORTS {
        int id PK
        int file_id FK
        string module
        int line
    }

    SEARCH_INDEX {
        string path
        string content
        string symbol_names
    }
```

## 2. 表定义详解

### `files` (文件表)
存储文件的元数据。这是核心表，被其他所有表引用。

| 列名 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 自增主键 |
| `path` | TEXT UNIQUE | 文件绝对路径 (标准化处理) |
| `last_modified` | REAL | 时间戳 (mtime)，用于增量更新判断 |
| `language` | TEXT | 文件扩展名/语言类型 (如 `py`, `ts`) |

### `symbols` (符号表)
存储代码中的定义 (类、函数、变量)。

| 列名 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 自增主键 |
| `file_id` | INTEGER FK | 外键，关联 `files.id` |
| `name` | TEXT | 符号名称 (如 `User`, `process_data`) |
| `kind` | TEXT | 类型 (如 `class`, `function`, `variable`) |
| `line` | INTEGER | 行号 (从 1 开始) |
| `character` | INTEGER | 列号 (从 0 开始) |

### `imports` (导入表)
存储原始的导入语句。注意这里存储的是**未解析**的模块字符串。具体的路径解析在 Python 逻辑 (NetworkX 图构建) 中进行。

| 列名 | 类型 | 说明 |
|---|---|---|
| `id` | INTEGER PK | 自增主键 |
| `file_id` | INTEGER FK | 外键，关联 `files.id` |
| `module` | TEXT | 导入字符串 (如 `django.db`, `./utils`) |
| `line` | INTEGER | 导入语句所在的行号 |

### `search_index` (全文检索虚拟表)
使用 FTS5 引擎优化的文本检索表。

| 列名 | 说明 |
|---|---|
| `path` | 文件路径 |
| `content` | 完整的源代码内容 |
| `symbol_names` | 空格分隔的符号名列表 (用于提升搜索相关性) |

## 3. 操作与查询

### 3.1 插入逻辑 (Upsert)
当文件更新 (`update_index`) 时，系统会对该文件的数据进行原子性替换：

1.  **检查存在**: 通过 `path` 查找 `file_id`。
2.  **清理旧数据**:
    ```sql
    DELETE FROM symbols WHERE file_id = ?;
    DELETE FROM imports WHERE file_id = ?;
    DELETE FROM search_index WHERE path = ?;
    ```
3.  **插入新数据**:
    -   `INSERT OR REPLACE INTO files ...`
    -   `INSERT INTO symbols ...` (批量插入)
    -   `INSERT INTO imports ...` (批量插入)
    -   `INSERT INTO search_index ...`

### 3.2 常用查询示例

**查找符号定义:**
```sql
SELECT s.name, s.kind, f.path, s.line
FROM symbols s
JOIN files f ON s.file_id = f.id
WHERE s.name LIKE '%Query%'
LIMIT 20;
```

**全文检索:**
```sql
SELECT path, snippet(search_index, 1, '<b>', '</b>', '...', 64)
FROM search_index
WHERE search_index MATCH 'auth OR login'
LIMIT 10;
```

**查找文件的所有导入:**
```sql
SELECT module, line
FROM imports
WHERE file_id = (SELECT id FROM files WHERE path = '/abs/path/to/file.py');
```

## 4. 图构建 (NetworkX)

SQLite 数据库存储的是**事实数据 (Facts)**，而真正的**依赖图谱 (Dependency Graph)** 是使用 NetworkX 在内存中构建的，以便进行高级分析。

**重建流程 (`rebuild_from_db`):**
1.  **节点 (Nodes)**: `files` 表中的每一行都成为一个图节点。
2.  **边 (Edges - 导入关系)**:
    -   遍历 `imports` 表。
    -   **解析逻辑 (Resolution Logic)**:
        -   系统尝试将 `module` 字符串解析为具体的文件路径。
        -   支持相对路径 (`./`, `../`) 和索引文件 (`index.ts`, `__init__.py`) 的查找。
        -   如果解析成功，添加一条边: `File A -> File B`。
3.  **边 (Edges - 符号关系)**:
    -   (可选) 符号节点作为文件节点的子节点添加。

这种**存算分离**的设计既保证了简单查询 (SQL) 的速度，又支持了复杂图算法 (环检测、影响面分析) 的能力。
