import { readdir, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { validateProduct } from '../src/validate.js';

const directory = fileURLToPath(new URL('../data/products/', import.meta.url));
const files = (await readdir(directory)).filter((file) => file.endsWith('.json'));
let failed = false;
for (const file of files) {
  try {
    const product = JSON.parse(await readFile(path.join(directory, file), 'utf8'));
    const errors = validateProduct(product);
    if (errors.length) { failed = true; console.error(`${file}: ${errors.join(' ')}`); }
    else console.log(`OK ${file}`);
  } catch (error) { failed = true; console.error(`${file}: ${error.message}`); }
}
if (!files.length) { console.error('No product JSON files found.'); process.exitCode = 1; }
else if (failed) process.exitCode = 1;
