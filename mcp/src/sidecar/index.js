const readline = require('readline');
const { spawn } = require('child_process');

const { analyzeFile, findReferences } = require('./analysis');

// Simple JSON-RPC like handler over stdio
const rl = readline.createInterface({
  input: process.stdin,
  output: process.stdout,
  terminal: false
});

console.error('Code Graph Node Sidecar v0.1 started');

rl.on('line', (line) => {
  if (!line.trim()) return;
  
  try {
    const request = JSON.parse(line);
    handleRequest(request);
  } catch (e) {
    sendError(null, -32700, "Parse error");
  }
});

function handleRequest(req) {
  const { id, method, params } = req;
  
  if (method === 'ping') {
    sendResult(id, 'pong');
  } else if (method === 'analyze_ts_file') {
    // 使用 TS Compiler API 解析
    try {
      const result = analyzeFile(params.file);
      sendResult(id, result);
    } catch (e) {
      sendError(id, -32603, `Internal error: ${e.message}`);
    }
  } else if (method === 'find_references') {
    // 查找 TS 引用
    try {
      const result = findReferences(params.file, params.line, params.character);
      sendResult(id, result);
    } catch (e) {
      sendError(id, -32603, `Internal error: ${e.message}`);
    }
  } else {
    sendError(id, -32601, "Method not found");
  }
}

function sendResult(id, result) {
  console.log(JSON.stringify({ jsonrpc: "2.0", id, result }));
}

function sendError(id, code, message) {
  console.log(JSON.stringify({ jsonrpc: "2.0", id, error: { code, message } }));
}
