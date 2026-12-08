// Builds app/www from the web trainer in the repository root:
//   • copies index.html and icons
//   • bundles src/native-shim.js (native speech bridge) and loads it first
// The web version on GitHub Pages is not touched.
import { build } from 'esbuild';
import { mkdirSync, rmSync, readFileSync, writeFileSync, cpSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const app = join(dirname(fileURLToPath(import.meta.url)), '..');
const root = join(app, '..');
const www = join(app, 'www');

rmSync(www, { recursive: true, force: true });
mkdirSync(www, { recursive: true });

await build({
  entryPoints: [join(app, 'src/native-shim.js')],
  bundle: true, format: 'iife', target: ['safari15', 'chrome100'], minify: true,
  outfile: join(www, 'native-shim.js'), logLevel: 'warning'
});

let html = readFileSync(join(root, 'index.html'), 'utf8');
const tag = '<script src="native-shim.js"></script>';
const at = html.indexOf('<meta charset="UTF-8">');
if (at < 0) throw new Error('index.html: <meta charset> not found');
const cut = at + '<meta charset="UTF-8">'.length;
html = html.slice(0, cut) + '\n' + tag + html.slice(cut);
writeFileSync(join(www, 'index.html'), html);
cpSync(join(root, 'icons'), join(www, 'icons'), { recursive: true });
cpSync(join(root, 'manifest.webmanifest'), join(www, 'manifest.webmanifest'));

// Work offline: three.js and the fonts ship inside the app instead of coming from CDNs
const nm = join(app, 'node_modules');
mkdirSync(join(www, 'lib'), { recursive: true });
mkdirSync(join(www, 'fonts'), { recursive: true });
cpSync(join(nm, 'three/build/three.min.js'), join(www, 'lib/three.min.js'));
const faces = [['Barlow', 'barlow', [400, 500]], ['Barlow Condensed', 'barlow-condensed', [400, 500, 600, 700]]];
let css = '';
for (const [family, pkg, weights] of faces) for (const w of weights) {
  const f = `${pkg}-latin-${w}-normal.woff2`;
  cpSync(join(nm, '@fontsource', pkg, 'files', f), join(www, 'fonts', f));
  css += `@font-face{font-family:'${family}';font-style:normal;font-weight:${w};font-display:swap;src:url(${f}) format('woff2');}\n`;
}
writeFileSync(join(www, 'fonts/fonts.css'), css);
let out = readFileSync(join(www, 'index.html'), 'utf8');
const swaps = [
  [/<script src="https:\/\/cdnjs\.cloudflare\.com\/ajax\/libs\/three\.js\/r128\/three\.min\.js"><\/script>/, '<script src="lib/three.min.js"></script>'],
  [/<link href="https:\/\/fonts\.googleapis\.com\/css2[^"]*" rel="stylesheet">/, '<link href="fonts/fonts.css" rel="stylesheet">'],
  [/<link rel="preconnect"[^>]*>\n?/g, '']
];
for (const [re, rep] of swaps) {
  if (!re.test(out)) throw new Error('index.html: expected CDN tag not found: ' + re);
  out = out.replace(re, rep);
}
writeFileSync(join(www, 'index.html'), out);

console.log('www built from', join(root, 'index.html'));
