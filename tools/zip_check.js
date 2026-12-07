// Checks the add-on's zip reader (zipEntries in addon/Code.js) on real zips, without Gmail.
// The zips are made by Python's zipfile, so the reader is tested against another program's output.
// Run from the repo root: node tools/zip_check.js
const assert = require('assert');
const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

// Load Code.js as Apps Script would: its top level only defines constants and functions.
const addon = {};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '..', 'addon', 'Code.js'), 'utf8') +
  '\nthis.zipEntries = zipEntries; this.keepEnd = keepEnd;', addon);

/** A zip made by Python with the given {name: text} files, as Apps Script-style signed bytes. */
function makeZip(files, comment = '') {
  const script = 'import io, json, sys, zipfile\n' +
    'files, comment = json.loads(sys.argv[1]), sys.argv[2]\n' +
    'buf = io.BytesIO()\n' +
    'with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:\n' +
    '    [z.writestr(n, t) for n, t in files.items()]\n' +
    '    z.comment = comment.encode()\n' +
    'sys.stdout.buffer.write(buf.getvalue())\n';
  const out = execFileSync('python', ['-c', script, JSON.stringify(files), comment]);
  return Array.from(out, (b) => (b > 127 ? b - 256 : b));
}

const utf8 = (bytes) => Buffer.from(bytes.map((b) => b & 0xff)).toString('utf8');

// Names are read, folders skipped, Hebrew names decoded.
const normal = addon.zipEntries(makeZip({ 'invoice.pdf.exe': 'x', 'docs/': '', 'docs/חשבונית.pdf': 'y' }), utf8);
assert.deepStrictEqual(Array.from(normal.names), ['invoice.pdf.exe', 'docs/חשבונית.pdf']);
assert.strictEqual(normal.locked, false);

// A zip comment after the table of contents doesn't hide it.
assert.deepStrictEqual(Array.from(addon.zipEntries(makeZip({ 'a.js': 'x' }, 'hello '.repeat(500)), utf8).names), ['a.js']);

// Password-protected: Python can't write encrypted zips, so set the "encrypted" flag bit by hand,
// in the local header (offset 6) and the table of contents entry (offset 8), as encrypting tools do.
const lockedZip = makeZip({ 'payload.exe': 'x' });
const u32 = (b, i) => ((b[i] & 0xff) | ((b[i + 1] & 0xff) << 8) | ((b[i + 2] & 0xff) << 16)) + (b[i + 3] & 0xff) * 0x1000000;
const tocStart = (b) => { for (let i = 0; i < b.length - 4; i++) if (u32(b, i) === 0x02014b50) return i; };
lockedZip[6] |= 1;
lockedZip[tocStart(lockedZip) + 8] |= 1;
const locked = addon.zipEntries(lockedZip, utf8);
assert.deepStrictEqual(Array.from(locked.names), ['payload.exe']);  // names stay readable when locked
assert.strictEqual(locked.locked, true);

// At most 50 names.
const many = {};
for (let i = 0; i < 80; i++) many['f' + i + '.txt'] = 'x';
assert.strictEqual(addon.zipEntries(makeZip(many), utf8).names.length, 50);

// Not a zip, or a damaged one: no crash.
assert.strictEqual(addon.zipEntries(Array.from(Buffer.from('just some text, not a zip')), utf8), null);
const damaged = makeZip({ 'a.exe': 'x' });
damaged[tocStart(damaged)] = 0;  // break the first table of contents entry's signature
assert.deepStrictEqual(Array.from(addon.zipEntries(damaged, utf8).names), []);

// keepEnd keeps the extension of an over-long name.
assert.ok(addon.keepEnd('invoice.pdf' + ' '.repeat(300) + '.exe', 255).endsWith('.exe'));

console.log('zip reader: all checks passed');
