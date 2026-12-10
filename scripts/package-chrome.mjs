// Zips extension/ into dist/cleartube-chrome-<version>.zip for the Chrome Web Store.
import { readFileSync, mkdirSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const { version } = JSON.parse(readFileSync('extension/manifest.json', 'utf8'));
const out = `dist/cleartube-chrome-${version}.zip`;
mkdirSync('dist', { recursive: true });
rmSync(out, { force: true });
if (process.platform === 'win32') {
  execFileSync('powershell', ['-NoProfile', '-Command',
    `Compress-Archive -Path extension\* -DestinationPath ${out}`], { stdio: 'inherit' });
} else {
  execFileSync('zip', ['-qr', `../${out}`, '.'], { cwd: 'extension', stdio: 'inherit' });
}
console.log(out);
