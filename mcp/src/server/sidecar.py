import asyncio
import json
import os
import sys
from typing import Any, Dict, Optional

class SidecarClient:
    def __init__(self):
        self.process: Optional[asyncio.subprocess.Process] = None
        self._lock = asyncio.Lock()
        self._req_id = 0
        
    async def start(self):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sidecar_path = os.path.join(base_dir, "sidecar", "index.js")
        
        # Check if node exists (simple check)
        # In production, might want more robust check
        
        self.process = await asyncio.create_subprocess_exec(
            "node", sidecar_path,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        # Read initial startup line if any (our sidecar prints to stderr on start)
        # But we only care about stdout for JSON-RPC
        
    async def stop(self):
        if self.process:
            self.process.terminate()
            await self.process.wait()
            self.process = None

    async def request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        if not self.process:
            await self.start()
            
        self._req_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._req_id,
            "method": method,
            "params": params or {}
        }
        
        async with self._lock:
            if not self.process.stdin:
                 raise RuntimeError("Sidecar stdin is closed")
                 
            self.process.stdin.write(json.dumps(payload).encode() + b"\n")
            await self.process.stdin.drain()
            
            # Read response
            line = await self.process.stdout.readline()
            if not line:
                stderr = await self.process.stderr.read()
                raise RuntimeError(f"Sidecar closed unexpectedly: {stderr.decode()}")
                
            try:
                response = json.loads(line)
            except json.JSONDecodeError:
                raise RuntimeError(f"Invalid JSON from sidecar: {line}")
                
            if "error" in response:
                raise RuntimeError(f"Sidecar error: {response['error']}")
                
            return response.get("result")

# Singleton instance
sidecar = SidecarClient()
