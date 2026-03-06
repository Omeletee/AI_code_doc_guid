import sys
import os
import asyncio

# Add src to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

import server.app as app

async def main():
    target_dir = r"d:\Code lib\21st Communism\knowledge-nexus"
    
    print(f"Indexing {target_dir}...")
    await app.index_project(target_dir)
    
    print("\n=== Markdown Dependency Graph ===")
    md_graph = await app.export_architecture("markdown")
    print(md_graph)
    
    print("\n=== Mermaid Dependency Graph ===")
    mermaid_graph = await app.export_architecture("mermaid")
    print(mermaid_graph)

if __name__ == "__main__":
    asyncio.run(main())
