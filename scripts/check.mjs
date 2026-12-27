// Checks of the text that a build does not make: words and signs the writing rules (CONTRIBUTING.md) rule out,
// pages that are still a stub, and screenshots a page names that are not there.
// `node scripts/check.mjs` lists everything; `--strict` fails on stubs and missing screenshots too.
import { readdirSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';

const strict = process.argv.includes('--strict');
const root = 'src/content/docs';
const files = readdirSync(root, { recursive: true }).filter((f) => /\.mdx?$/.test(f)).map((f) => join(root, f));
const BANNED = [/\u2014/, /\bsimply\b/i, /\beasily\b/i, /\bseamless(ly)?\b/i, /\bpowerful\b/i, /\brobust\b/i, /\bleverag(e|ing)\b/i,
	/\bin order to\b/i, /\bworth noting\b/i, /\bunder the hood\b/i, /\bout of the box\b/i, /\bdive in\b/i, /\blet's\b(?! Encrypt)/i, /\bintegrations?\b(?!\/)/];
let errors = 0, warnings = 0;
const say = (kind, file, line, text) => { console.log(`${kind}  ${file}${line ? ':' + line : ''}  ${text}`); kind === 'error' ? errors++ : warnings++; };

for (const file of files) {
	const text = readFileSync(file, 'utf8');
	if (text.includes('STUB:')) { say(strict ? 'error' : 'warn ', file, 0, 'still a stub'); continue; }
	if (!/^description: .{40,}/m.test(text)) say('error', file, 0, 'no description in the frontmatter (or shorter than 40 characters)');
	let fence = false;
	text.split('\n').forEach((line, i) => {
		if (/^\s*(```|~~~)/.test(line)) { fence = !fence; return; }
		if (fence) return;
		const prose = line.replace(/`[^`]*`/g, '').replace(/\]\([^)]*\)/g, ']').replace(/<[^>]+>/g, '');
		for (const re of BANNED) if (re.test(prose)) say('error', file, i + 1, `"${prose.match(re)[0]}" (see CONTRIBUTING.md, Language)`);
		if (/^#\s/.test(line)) say('error', file, i + 1, 'a page has no # heading, the title is in the frontmatter');
		if (/^#{4,}\s/.test(line)) say('error', file, i + 1, 'no headings below ###');
	});
	for (const m of text.matchAll(/<Shot\s+name="([^"]+)"/g))
		if (!existsSync(`public/shots/${m[1]}-light.png`) || !existsSync(`public/shots/${m[1]}-dark.png`))
			say(strict ? 'error' : 'warn ', file, 0, `screenshot ${m[1]} is missing (light and dark)`);
}
console.log(`${files.length} pages, ${errors} errors, ${warnings} warnings`);
process.exit(errors ? 1 : 0);
