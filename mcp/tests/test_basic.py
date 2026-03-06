import sys
import os
import asyncio

# Add src to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

# Import app to trigger DB init
import server.app as app

async def main():
    print("Testing index_project...")
    # Get project root
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    
    print(f"Indexing {root}...")
    try:
        # Note: Depending on FastMCP implementation, calling decorated functions 
        # might work directly or might require accessing the underlying function.
        # Here we assume direct call works for unit testing logic.
        res = await app.index_project(root)
        print(f"Index Result: {res}")
    except Exception as e:
        print(f"Error calling index_project: {e}")

    print("\nTesting search_code for 'MCP'...")
    try:
        res = await app.search_code("MCP")
        print(f"Search Result Count: {len(res)}")
        for item in res:
            print(f"- {item[:100]}...")
    except Exception as e:
        print(f"Error calling search_code: {e}")

    print("\nTesting find_symbol for 'analyzeFile' (TS)...")
    try:
        res = await app.find_symbol("analyzeFile")
        print(f"Find Symbol Result:\n{res}")
        
        if "[" in res:
            import re
            match = re.search(r"\[(\d+)\]", res)
            if match:
                sym_id = int(match.group(1))
                print(f"\nTesting find_references for ID {sym_id}...")
                refs = await app.find_references(sym_id)
                print(f"References Result:\n{refs[:500]}...")
    except Exception as e:
        print(f"Error calling find_symbol: {e}")

    print("\nTesting inspect_file_impact for 'src/server/lang/python_analyzer.py'...")
    try:
        # Get absolute path
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        target_file = os.path.join(base_dir, "src", "server", "lang", "python_analyzer.py")
        
        res = await app.inspect_file_impact(target_file)
        print(f"Impact Analysis Result:\n{res}")
    except Exception as e:
        print(f"Error calling inspect_file_impact: {e}")

    print("\nTesting dry_run_refactor for 'src/server/lang/python_analyzer.py'...")
    try:
        # Get absolute path
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        target_file = os.path.join(base_dir, "src", "server", "lang", "python_analyzer.py")
        
        res = await app.dry_run_refactor("rename", target_file, "python_analyzer_v2.py")
        print(f"Dry Run Result:\n{res}")
    except Exception as e:
        print(f"Error calling dry_run_refactor: {e}")

    print("\nTesting update_index...")
    try:
        # Create a temp file
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        temp_file = os.path.join(base_dir, "temp_test_file.py")
        with open(temp_file, "w") as f:
            f.write("def temp_func():\n    pass\n")
            
        print(f"Created {temp_file}, updating index...")
        res = await app.update_index([temp_file])
        print(f"Update Result (Add): {res}")
        
        # Verify symbol found
        res = await app.find_symbol("temp_func")
        print(f"Find temp_func: {res}")
        
        # Delete file
        os.remove(temp_file)
        print(f"Deleted {temp_file}, updating index...")
        res = await app.update_index([temp_file])
        print(f"Update Result (Delete): {res}")
        
        # Verify symbol gone
        res = await app.find_symbol("temp_func")
        print(f"Find temp_func after delete: {res}")
        
    except Exception as e:
        print(f"Error calling update_index: {e}")
        if os.path.exists(temp_file):
            os.remove(temp_file)

    print("\nTesting export_architecture...")
    try:
        res = await app.export_architecture("markdown")
        print(f"Architecture (Markdown prefix):\n{res[:200]}...")
    except Exception as e:
        print(f"Error calling export_architecture: {e}")

if __name__ == "__main__":
    asyncio.run(main())
