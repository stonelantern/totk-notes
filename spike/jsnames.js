// The top-level names a page script declares, as the engine has them: shared by test_globals.js (whose opening says how
// and why) and test_loadorder.js. Each script runs alone in an empty context, where all its top-level names are declared
// before its first statement runs; it then stops at the first thing it needs from the page, which is expected. Its
// functions and vars are the context object's own properties, its const, let and class names, initialized or not,
// what V8's inspector lists as the context's global lexical names (Runtime.globalLexicalScopeNames).
//
//   const { declaredNames, stop } = require('./jsnames');
//   (await declaredNames(code, file))     {names, error}: error when the script does not parse
//   stop()                                ends the inspector's session, so that node can exit
'use strict';
const inspector = require('inspector');
const vm = require('vm');

let session = null, contextIds = null, ready = null, made = 0;
const post = (method, params = {}) =>
  new Promise((ok, fail) => session.post(method, params, (e, r) => (e ? fail(e) : ok(r))));

function start() {
  if (!ready) {
    session = new inspector.Session();
    session.connect();
    contextIds = new Map();     // a context's name -> the inspector's id for it
    session.on('Runtime.executionContextCreated', (m) => contextIds.set(m.params.context.name, m.params.context.id));
    ready = post('Runtime.enable');
  }
  return ready;
}

async function declaredNames(code, file) {
  await start();
  let script;
  try {
    script = new vm.Script(code, { filename: file });
  } catch (e) {
    return { names: [], error: e.message };
  }
  const label = `jsnames ${++made}`;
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

function stop() {
  if (session) session.disconnect();
  session = contextIds = ready = null;
}

module.exports = { declaredNames, stop };
