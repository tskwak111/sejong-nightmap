import { mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { join } from 'node:path';

const release = JSON.parse(readFileSync('release.json', 'utf8'));
mkdirSync('public', { recursive: true });
execFileSync('tar', ['-xzf', 'site.tar.gz', '-C', 'public']);
const walk = dir => readdirSync(dir, { withFileTypes: true }).flatMap(entry =>
  entry.isDirectory() ? walk(join(dir, entry.name)) : [join(dir, entry.name)]);
const actual = walk('public').map(path => path.slice(7)).sort();
const expected = release.files.map(file => file.path).sort();
if (JSON.stringify(actual) !== JSON.stringify(expected)) throw Error('Unexpected deployment files');
for (const file of release.files) {
  const bytes = readFileSync(join('public', file.path));
  const hash = createHash('sha256').update(bytes).digest('hex');
  if (bytes.length !== file.bytes || hash !== file.sha256) throw Error(`Release mismatch: ${file.path}`);
}
console.log(`Static release verified: ${actual.length} files; geometry ${release.geometryRevision}`);
