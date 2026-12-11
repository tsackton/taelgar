// Evaluate existing and proposed vault paths with the publisher from the selected Core checkout.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const [core, vault] = process.argv.slice(2);
const moduleURL = name => pathToFileURL(path.join(core, 'src', name)).href;
const {isPublicationEntry, NO_PUBLISH_MARKER} = await import(moduleURL('folder-exclusions.mjs'));
const {ASSET_TYPES} = await import(moduleURL('content-store.mjs'));

function eligible(relative) {
  if (!ASSET_TYPES.has(path.extname(relative).toLowerCase())) return false;
  const parts = relative.split('/');
  let parent = '';
  for (const [index, name] of parts.entries()) {
    if (fs.existsSync(path.join(vault, parent, NO_PUBLISH_MARKER))) return false;
    parent = path.posix.join(parent, name);
    const stat = fs.lstatSync(path.join(vault, parent), {throwIfNoEntry: false});
    const directory = index < parts.length - 1;
    // Proposed directories and the destination file may not exist yet.
    if (stat && !(directory ? stat.isDirectory() : stat.isFile())) return false;
    const entry = {
      name, isSymbolicLink: () => stat?.isSymbolicLink() ?? false,
      isDirectory: () => directory, isFile: () => !directory,
    };
    if (!isPublicationEntry(entry, parent)) return false;
  }
  return true;
}

const paths = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(Object.fromEntries(paths.map(p => [p, eligible(p)]))));
