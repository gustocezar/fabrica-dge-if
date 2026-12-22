import { spawn } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const cockpitDir = resolve(__dirname, '..');

const api = spawn(process.execPath, ['server/index.mjs'], {
  cwd: cockpitDir,
  stdio: 'inherit',
  env: { ...process.env, COCKPIT_PORT: '4176' },
});

const vite = spawn('npx', ['vite', '--host', '127.0.0.1', '--port', '4175'], {
  cwd: cockpitDir,
  stdio: 'inherit',
});

function shutdown() {
  api.kill('SIGTERM');
  vite.kill('SIGTERM');
  process.exit(0);
}

process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
