// Checks that the page's scripts can share their one window: no two scripts declare the same top-level name.
//
// The page's scripts are plain scripts, loaded one after another by index.html into one global scope. A const, let or
// class whose name an earlier script already declared (as anything) stops the later script with "Identifier ... has
// already been declared" before any of its code runs: 1.4.0's stamina.js declared a function partLooks, which mapgl.js,
// loaded after it, declares as a const, so the WebGL renderer did not load at all (2026-12-19). A function or var
// declared in two scripts is no error, but the later one silently replaces the earlier for every script. The checks of
// single scripts (jskit's loadScript and loadParts) run each in a sandbox of its own and cannot see either.
//
// The names are the engine's own: each script runs alone in an empty context, where all its top-level names are
// declared before its first statement runs (its code then stops at the first thing it needs from the page, document,
// fetch and so on, which is expected here and ignored). Its functions and vars are then properties of the context's
// object; its const, let and class names, initialized or not, are what V8's inspector lists as the context's global
// lexical names (Runtime.globalLexicalScopeNames). node's vm does not raise the page's clash itself for a function
// against a later const (its contexts keep functions on the sandbox object, which a const may shadow), so the check is
// the rule the page needs: one script per name. Not seen: a function or var named as one of the language's own globals
// (escape, Map, ...), which is there before the script runs; a const, let or class of such a name is seen.
//
//   node spike/test_globals.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done } = require('./jskit');
const fs = require('fs');
const inspector = require('inspector');
const path = require('path');
const vm = require('vm');

const WEB = path.join(__dirname, '..', 'app', 'web');

const session = new inspector.Session();
session.connect();
const contextIds = new Map();     // a context's name -> the inspector's id for it
session.on('Runtime.executionContextCreated', (m) => contextIds.set(m.params.context.name, m.params.context.id));
const post = (method, params = {}) =>
  new Promise((ok, fail) => session.post(method, params, (e, r) => (e ? fail(e) : ok(r))));

// The scripts the page loads, in its order.
function pageScripts(html) {
  return [...html.matchAll(/<script\s+src="([^"]+)"/g)].map((m) => m[1]).filter((s) => !/^[a-z]+:/i.test(s));
}

// The top-level names one script declares: {names, error (it does not parse), lexical (how many of them)}.
let made = 0;
async function declaredNames(code, file) {
  let script;
  try {
    script = new vm.Script(code, { filename: file });
  } catch (e) {
    return { names: [], error: e.message };
  }
  const label = `test_globals ${++made}`;
  const sandbox = {};
  const ctx = vm.createContext(sandbox, { name: label });
  for (let i = 0; i < 200 && !contextIds.has(label); i++) await new Promise((r) => setTimeout(r, 5));
  if (!contextIds.has(label)) return { names: [], error: 'the inspector did not report the context' };
  const lexical = async () =>
    (await post('Runtime.globalLexicalScopeNames', { executionContextId: contextIds.get(label) })).names;
  // Functions and vars: the global object's own properties (a var without a value is not copied to the sandbox).
  const properties = () => vm.runInContext('Object.getOwnPropertyNames(globalThis)', ctx);
  const lexicalBefore = new Set(await lexical()), propertiesBefore = new Set(properties());
  try {
    script.runInContext(ctx, { timeout: 5000 });
  } catch (e) {
    // The script stops at the first thing it needs from the page: its names are declared by then.
  }
  const names = [...new Set([...(await lexical()).filter((n) => !lexicalBefore.has(n)),
                              ...properties().filter((n) => !propertiesBefore.has(n))])];
  return { names, error: null };
}

// Names declared by more than one script: ['name (first, later)'].
async function declaredTwice(scripts) {
  const first = new Map();
  const out = [];
  for (const [file, code] of scripts) {
    for (const name of (await declaredNames(code, file)).names) {
      if (!first.has(name)) first.set(name, file);
      else out.push(`${name} (${first.get(name)}, ${file})`);
    }
  }
  return out;
}

async function main() {
  await post('Runtime.enable');
  const files = pageScripts(fs.readFileSync(path.join(WEB, 'index.html'), 'utf8'));
  check(`index.html loads the page's scripts (${files.length})`, files.length >= 20 && files.includes('mapgl.js'), files);
  const scripts = files.map((f) => [f, fs.readFileSync(path.join(WEB, f), 'utf8')]);
  let total = 0;
  for (const [file, code] of scripts) {
    const r = await declaredNames(code, file);
    if (r.error) check(`${file} parses`, false, r.error);
    total += r.names.length;
  }
  check(`the page's scripts declare their names (${total})`, total > 500, total);
  const twice = await declaredTwice(scripts);
  check('no top-level name is declared in two scripts', twice.length === 0, twice);

  // The check itself, on made-up scripts: the clash of 2026-12-19 (a function, then a const of its name, the first
  // script stopping at the page's document), a let against a destructured const declared after a stop, a class and a
  // var, two functions, and names apart (one inside a function, which is not top-level).
  const cases = [
    [[['a.js', 'function looks() {}\ndocument.x = 1;'], ['b.js', 'const looks = new Map();']], 'looks (a.js, b.js)'],
    [[['a.js', 'let n = 1, m = 2;'], ['b.js', 'fetch("x");\nconst { x, m } = {};']], 'm (a.js, b.js)'],
    [[['a.js', 'class K {}'], ['b.js', 'var K;']], 'K (a.js, b.js)'],
    [[['a.js', 'async function g() {}'], ['b.js', 'function* g() {}']], 'g (a.js, b.js)'],
    [[['a.js', 'const Map = 1;'], ['b.js', 'let Map;']], 'Map (a.js, b.js)'],
    [[['a.js', 'function f() {}\nlet n;\nclass C {}'], ['b.js', 'const g = 1;\nfunction h() { const n = 2; class C {} }']], ''],
  ];
  for (const [scriptsMade, want] of cases) {
    const got = (await declaredTwice(scriptsMade)).join(', ');
    check(`made-up scripts: ${want || 'nothing'} listed`, got === want, got);
  }
  session.disconnect();
  done();
}

main();
