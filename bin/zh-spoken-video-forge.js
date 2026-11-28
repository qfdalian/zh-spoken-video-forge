#!/usr/bin/env node
/**
 * zh-spoken-video-forge · npm bin 包装
 *
 * npm 的 bin 需要一个可执行入口；MCP 服务本身是 Python（stdio）。
 * 这里只做一件事：找到 python3 并以 stdio 方式拉起 mcp/server.py，
 * 把 stdin/stdout 原样透传（MCP stdio 协议要求字节级透传，不能有额外输出）。
 *
 * 注意：不要往 stdout 打任何日志 —— 那会污染 MCP 的 JSON-RPC 通道。
 * 诊断信息一律走 stderr。
 */
const { spawn } = require('child_process');
const path = require('path');

const server = path.join(__dirname, '..', 'mcp', 'server.py');

const candidates = [];
if (process.env.PYTHON) candidates.push(process.env.PYTHON);
if (process.platform === 'win32') {
  candidates.push('py', 'python', 'python3');
} else {
  candidates.push('python3', 'python');
}

function trySpawn(cmd, args, next) {
  const child = spawn(cmd, args, { stdio: ['inherit', 'inherit', 'inherit'], env: { ...process.env, PYTHONUTF8: '1' } });
  child.on('error', (err) => {
    if (next) return next(err);
    process.stderr.write(`[zh-spoken-video-forge] failed to launch ${cmd}: ${err.message}\n`);
    process.exit(1);
  });
  child.on('exit', (code) => process.exit(code == null ? 0 : code));
}

function launch(i) {
  if (i >= candidates.length) {
    process.stderr.write('[zh-spoken-video-forge] no python interpreter found. Set PYTHON=/path/to/python\n');
    process.exit(1);
  }
  const cmd = candidates[i];
  const args = process.platform === 'win32' && cmd === 'py' ? ['-3', server] : [server];
  trySpawn(cmd, args, () => launch(i + 1));
}

launch(0);
