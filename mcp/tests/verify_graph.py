import sys
import os
import asyncio
import json

# Add src to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../src")))

import server.app as app
from server.graph import code_graph

async def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    scenarios_dir = os.path.join(base_dir, "scenarios")
    
    print(f"Indexing scenarios in {scenarios_dir}...")
    res = await app.index_project(scenarios_dir)
    print(res)
    
    print("\n--- Verifying Dependencies ---")
    
    # 1. 验证主干影响
    # utils/logger.py 被很多人引用，改动它应该影响很多人
    logger_path = os.path.join(scenarios_dir, "utils", "logger.py")
    print(f"\nChecking impact of {logger_path}...")
    res = await app.inspect_file_impact(logger_path, depth=5)
    print(res)
    
    # 2. 验证孤岛
    iso_a = os.path.join(scenarios_dir, "isolated", "script_a.py")
    print(f"\nChecking impact of {iso_a}...")
    res = await app.inspect_file_impact(iso_a)
    print(res)
    
    # 3. 验证循环依赖
    # circular/module_a.py -> module_b -> module_c -> module_a
    circ_a = os.path.join(scenarios_dir, "circular", "module_a.py")
    print(f"\nChecking impact of {circ_a}...")
    res = await app.inspect_file_impact(circ_a, depth=5)
    print(res)
    
    # 4. 验证复杂继承
    # complex/base.py 被 complex/derived.py 引用
    base_path = os.path.join(scenarios_dir, "complex", "base.py")
    print(f"\nChecking impact of {base_path}...")
    res = await app.inspect_file_impact(base_path)
    print(res)
    
    print("\n--- Cycle Detection ---")
    cycles = code_graph.detect_cycles()
    if cycles:
        print(f"Detected {len(cycles)} cycles:")
        # Filter cycles related to our test files to avoid noise
        relevant_cycles = [c for c in cycles if any("circular" in str(n) for n in c)]
        for c in relevant_cycles:
            print(f"- {c}")
    else:
        print("No cycles detected.")

if __name__ == "__main__":
    asyncio.run(main())
