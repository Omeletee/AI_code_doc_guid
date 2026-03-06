import ast
import jedi
import os
from typing import List, Dict, Any, Optional

class PythonAnalyzer:
    def __init__(self):
        pass

    def parse_file(self, file_path: str) -> Dict[str, Any]:
        """
        Parse a Python file to extract symbols and imports.
        Returns a dict with 'symbols' and 'imports'.
        """
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            tree = ast.parse(content, filename=file_path)
            
            symbols = []
            imports = []
            
            for node in ast.walk(tree):
                # Extract Class Definitions
                if isinstance(node, ast.ClassDef):
                    symbols.append({
                        "name": node.name,
                        "kind": "class",
                        "line": node.lineno,
                        "character": node.col_offset,
                        "end_line": node.end_lineno if hasattr(node, "end_lineno") else node.lineno
                    })
                
                # Extract Function Definitions
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append({
                        "name": node.name,
                        "kind": "function",
                        "line": node.lineno,
                        "character": node.col_offset,
                        "end_line": node.end_lineno if hasattr(node, "end_lineno") else node.lineno
                    })
                
                # Extract Imports
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.append({
                            "module": alias.name,
                            "line": node.lineno
                        })
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        imports.append({
                            "module": node.module,
                            "line": node.lineno
                        })

            return {
                "symbols": symbols,
                "imports": imports,
                "content": content  # Store content for Jedi usage later if needed
            }
            
        except SyntaxError:
            # Handle syntax errors gracefully
            return {"symbols": [], "imports": [], "error": "SyntaxError"}
        except Exception as e:
            return {"symbols": [], "imports": [], "error": str(e)}

    def find_references(self, file_path: str, line: int, character: int) -> List[Dict[str, Any]]:
        """
        Find references using Jedi.
        """
        try:
            script = jedi.Script(path=file_path)
            # Jedi uses 1-based lines, 0-based columns
            refs = script.get_references(line=line, column=character)
            
            results = []
            for ref in refs:
                results.append({
                    "path": ref.module_path,
                    "line": ref.line,
                    "character": ref.column,
                    "code": ref.description
                })
            return results
        except Exception as e:
            return [{"error": str(e)}]

# Singleton instance
python_analyzer = PythonAnalyzer()
