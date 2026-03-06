import sys
import os

# Ensure src is in python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from server.app import mcp

if __name__ == "__main__":
    print(f"Starting Code Graph MCP Server...")
    mcp.run()
