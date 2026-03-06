import networkx as nx
import os
from typing import List, Dict, Any, Optional, Set

class CodeGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def rebuild_from_db(self, db_conn):
        """
        Rebuild the NetworkX graph from SQLite data.
        """
        self.graph.clear()
        cursor = db_conn.cursor()

        # 1. Add File nodes
        cursor.execute("SELECT id, path FROM files")
        files = cursor.fetchall()
        for f_id, path in files:
            self.graph.add_node(path, type='file', db_id=f_id)

        # 2. Add Symbol nodes and edges to files
        cursor.execute("SELECT s.id, s.name, s.kind, f.path FROM symbols s JOIN files f ON s.file_id = f.id")
        symbols = cursor.fetchall()
        for s_id, name, kind, f_path in symbols:
            symbol_node = f"symbol:{s_id}"
            self.graph.add_node(symbol_node, type='symbol', name=name, kind=kind, db_id=s_id)
            # Edge: Symbol is defined in File
            self.graph.add_edge(symbol_node, f_path, relation='defined_in')

        # 3. Add Import edges (File -> File)
        cursor.execute("""
            SELECT f.path, i.module 
            FROM imports i 
            JOIN files f ON i.file_id = f.id
        """)
        imports = cursor.fetchall()
        
        # We need a way to map module names to file paths.
        # This is language-specific and can be complex.
        # Simple heuristic: look for file paths that end with the module name or similar.
        all_file_paths = [f[1] for f in files]
        
        for f_path, module_name in imports:
            target_path = self._resolve_module(module_name, all_file_paths, f_path)
            if target_path:
                self.graph.add_edge(f_path, target_path, relation='imports')

    def _resolve_module(self, module_name: str, all_paths: List[str], source_path: str) -> Optional[str]:
        """
        Resolve a module name to a file path with better relative path support.
        """
        # Create a map of normalized paths to original paths for lookup
        # On Windows, we might want lower-case keys for case-insensitive lookup
        path_map = {}
        for p in all_paths:
            norm = p.replace('\\', '/')
            path_map[norm] = p
            path_map[norm.lower()] = p
            
        source_dir = os.path.dirname(source_path).replace('\\', '/')
        
        # 1. Handle Relative Imports (./ or ../)
        if module_name.startswith('.'):
            try:
                # Resolve relative path
                resolved_path = os.path.normpath(os.path.join(source_dir, module_name)).replace('\\', '/')
                
                # Try extensions
                candidates = [
                    f"{resolved_path}.ts",
                    f"{resolved_path}.js",
                    f"{resolved_path}.tsx",
                    f"{resolved_path}.jsx",
                    f"{resolved_path}/index.ts",
                    f"{resolved_path}/index.js",
                    f"{resolved_path}.py"
                ]
                
                for cand in candidates:
                    if cand in path_map:
                        return path_map[cand]
                    if cand.lower() in path_map:
                        return path_map[cand.lower()]
            except:
                pass

        # 2. Handle Suffix Matching (for Python or non-relative TS)
        parts = module_name.replace('.', '/').replace('\\', '/')
        for norm_path, original_path in path_map.items():
            # Skip if it's a map key duplicate (lower case one)
            if norm_path == original_path.replace('\\', '/').lower() and norm_path != original_path.replace('\\', '/'):
                continue
                
            if norm_path.endswith(f"/{parts}.py") or norm_path.endswith(f"/{parts}.ts") or \
               norm_path.endswith(f"/{parts}/index.ts") or norm_path.endswith(f"/{parts}/index.js"):
                return original_path
                
        return None

    def get_impact_scope(self, start_node: str, depth: int = 3) -> Dict[str, Any]:
        """
        Calculate the impact scope of a node (file or symbol).
        Uses reverse BFS to find dependents.
        """
        if start_node not in self.graph:
            return {"error": f"Node {start_node} not found in graph"}

        # Reverse the graph to find nodes that depend on start_node
        rev_graph = self.graph.reverse()
        
        impacted_nodes = []
        # BFS to find nodes within depth
        visited = {start_node}
        queue = [(start_node, 0)]
        
        while queue:
            current, d = queue.pop(0)
            if d > 0:
                impacted_nodes.append({
                    "id": current,
                    "depth": d,
                    "type": self.graph.nodes[current].get('type', 'unknown')
                })
            
            if d < depth:
                for neighbor in rev_graph.neighbors(current):
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append((neighbor, d + 1))

        return {
            "start_node": start_node,
            "impact_count": len(impacted_nodes),
            "impacted_nodes": impacted_nodes
        }

    def detect_cycles(self) -> List[List[str]]:
        """
        Detect cycles in the dependency graph.
        """
        try:
            cycles = list(nx.simple_cycles(self.graph))
            return cycles
        except:
            return []

# Singleton instance
code_graph = CodeGraph()
