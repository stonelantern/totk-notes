// What the JavaScript checks share (spike/test_*.js, run by node: spike/run_tests.py runs them with the others).
//
// The page's scripts are plain scripts that share one window, not modules, so a check runs the shipped file itself in
// a sandbox (node's vm) with the page's globals it needs made up (fetch, performance, ...):
//   loadScript('route.js', globals)          the whole file
//   loadParts(['core.js', 'travel.js'], ['noteLoad', ...], globals)
//                                            only the named top-level declarations (function NAME, const/let NAME = ...),
//                                            cut out of the file as they stand: app.js runs the whole page at load. A
//                                            name that is not found stops the check (a move or a rename in app.js must
//                                            fail it loudly, not skip it).
//   cutParts(files, names)                   the same declarations as text, to run elsewhere (gpukit.js: a real browser)
//   loadPage(['voice.js', 'voiceplay.js'], globals)
//                                            whole files one after another in one window, as the page has them; what is in
//                                            it at any moment (a `let` too) is page('its name'), any expression
// check(name, ok, got) and done() print as the Python checks do (testkit.py). A file that never comes to its done() has failed:
// node ends without a word, and with 0, once nothing is left that a waiting check could wait for.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const WEB = path.join(__dirname, '..', 'app', 'web');
const failed = [];
let ended = false;
process.on('exit', (code) => {
  if (ended || code) return;
  console.log('\nFAIL  it stopped before its last check: something it waits for never comes, or done() is missing');
  process.exitCode = 1;
});

function check(name, ok, got) {
  console.log((ok ? 'ok    ' : 'FAIL  ') + name + (ok ? '' : ': ' + JSON.stringify(got)));
  if (!ok) failed.push(name);
  return ok;
}

function done() {
  ended = true;
  console.log(failed.length ? `\n${failed.length} check(s) failed` : '\nno problems');
  process.exit(failed.length ? 1 : 0);
}

function sandbox(globals) {
  const ctx = vm.createContext({ console, setTimeout, clearTimeout, Promise, Math, Map, Set, Float32Array, Float64Array,
                                 Int32Array, Uint8Array, Array, Object, JSON, Number, Infinity, NaN, ...globals });
  return ctx;
}

// Runs `code` in ctx and copies its top-level const/let/class names onto ctx (vm keeps those in the script's own scope,
// where the check cannot reach them otherwise).
function run(ctx, code, file, names) {
  const expose = names.map((n) => `try { globalThis.${n} = ${n}; } catch (e) {}`).join('\n');
  vm.runInContext(code + '\n;' + expose, ctx, { filename: file });
  return ctx;
}

function topNames(code) {
  const out = [];
  for (const m of code.matchAll(/^(?:async\s+)?(?:function\s*\*?\s*|class\s+|const\s+|let\s+|var\s+)([A-Za-z_$][\w$]*)/gm)) out.push(m[1]);
  return out;
}

function loadScript(file, globals = {}) {
  const code = fs.readFileSync(path.join(WEB, file), 'utf8');
  return run(sandbox(globals), code, file, topNames(code));
}

// The end of the declaration that starts at `i`: a function's closing brace, or a const/let's `;` (the page ends every
// one with it), at depth 0, skipping strings, template strings and comments (not regular expressions: none of the
// declarations a check cuts out holds one with a bracket or a quote in it).
function statementEnd(src, i, isFunction) {
  let depth = 0;
  for (let k = i; k < src.length; k++) {
    const c = src[k], n = src[k + 1];
    if (c === '/' && n === '/') { k = src.indexOf('\n', k); if (k < 0) break; continue; }
    if (c === '/' && n === '*') { k = src.indexOf('*/', k + 2); if (k < 0) break; k++; continue; }
    if (c === '"' || c === "'" || c === '`') {
      for (k++; k < src.length && src[k] !== c; k++) if (src[k] === '\\') k++;
      continue;
    }
    if (c === '{' || c === '(' || c === '[') depth++;
    else if (c === '}' || c === ')' || c === ']') {
      depth--;
      if (depth === 0 && isFunction && c === '}') return k + 1;
    } else if (c === ';' && depth === 0 && !isFunction) return k + 1;
  }
  throw new Error(`no end found for the declaration at ${src.slice(i, i + 40)}`);
}

function cutParts(files, names) {
  // (files: one script or several, as the page is split by feature: each name is looked for in each, in order)
  const sources = [].concat(files).map((f) => [f, fs.readFileSync(path.join(WEB, f), 'utf8')]);
  const parts = [];
  for (const name of names) {
    const re = new RegExp(`^(?:async\\s+)?(function\\s+${name}\\s*\\(|(?:const|let|var)\\s+${name}\\s*=)`, 'm');
    let file, src, m = null;
    for ([file, src] of sources) if ((m = re.exec(src))) break;
    if (!m) throw new Error(`${[].concat(files).join(', ')}: no top-level declaration of ${name} (moved or renamed? update the check)`);
    if (re.exec(src.slice(m.index + 1))) throw new Error(`${file}: ${name} is declared twice at the start of a line (in a comment?)`);
    const isFunction = m[1].startsWith('function');
    const end = statementEnd(src, m.index, isFunction);
    // A cut that went wrong (a missing ';', a bracket in a regular expression) shows as one that does not end its line
    // or does not compile on its own: stopped here rather than run as some other span of app.js.
    if (!/^[ \t]*(\/\/[^\n]*)?(\r?\n|$)/.test(src.slice(end))) throw new Error(`${file}: ${name}'s declaration does not end its line`);
    const part = src.slice(m.index, end);
    try { new vm.Script(part); } catch (e) { throw new Error(`${file}: ${name} cut out does not compile: ${e.message}`); }
    parts.push(part);
  }
  // (let and const become var: the check sets them from outside, as the page's other code does)
  return parts.map((p) => p.replace(/^(const|let)\s/, 'var ')).join('\n\n');
}

function loadParts(files, names, globals = {}) {
  return run(sandbox(globals), cutParts(files, names), [].concat(files).join('+'), names);
}

function loadPage(files, globals = {}) {
  const ctx = sandbox(globals);
  for (const f of files) vm.runInContext(fs.readFileSync(path.join(WEB, f), 'utf8'), ctx, { filename: f });
  return (code) => vm.runInContext(code, ctx);
}

module.exports = { check, done, loadScript, loadParts, cutParts, loadPage };
