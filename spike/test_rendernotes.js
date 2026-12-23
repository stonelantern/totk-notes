// Tests for renderNotes / applyInline in main.js: Markdown renderer for release notes.
// Verifies that HTML is escaped before patterns are applied and only https:// links are linked.
'use strict';
const { loadParts, check, done } = require('./jskit');

// escapeHtml is in core.js but jskit cannot extract it (regex literal in its body confuses the
// bracket parser). Provide it as a global so renderNotes / applyInline can call it.
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

const { renderNotes, applyInline } = loadParts(
  ['main.js'],
  ['applyInline', 'renderNotes'],
  { escapeHtml }
);

// --- escapeHtml baseline ---
check('escapeHtml escapes angle brackets', escapeHtml('<b>') === '&lt;b&gt;');
check('escapeHtml escapes ampersand', escapeHtml('a&b') === 'a&amp;b');

// --- renderNotes: HTML injection is blocked ---
check('script tag is escaped, not executed',
  renderNotes('<script>alert(1)</script>').includes('&lt;script&gt;'));

// --- renderNotes: links ---
check('https:// link is linked with data-url',
  renderNotes('[go](https://example.com)').includes('data-url="https://example.com"'));
check('http:// link is NOT linked',
  !renderNotes('[go](http://example.com)').includes('href'));
check('javascript: link is NOT linked',
  !renderNotes('[go](javascript:alert(1))').includes('href'));
check('link text is escaped before linking',
  renderNotes('[<b>text</b>](https://x.com)').includes('&lt;b&gt;text&lt;/b&gt;'));

// --- renderNotes: block elements ---
check('## heading renders as h2',
  renderNotes('## Title').includes('<h2>Title</h2>'));
check('### heading renders as h3',
  renderNotes('### Sub').includes('<h3>Sub</h3>'));
check('bullet list renders ul/li',
  renderNotes('- one\n- two').includes('<ul>') && renderNotes('- one\n- two').includes('<li>one</li>'));
check('--- renders hr',
  renderNotes('---').includes('<hr>'));
check('plain paragraph is wrapped in p',
  renderNotes('Hello world').includes('<p>Hello world</p>'));

// --- renderNotes: inline bold ---
check('**bold** renders strong',
  renderNotes('**bold**').includes('<strong>bold</strong>'));

// --- renderNotes: empty / whitespace ---
check('empty string returns empty', renderNotes('') === '');
check('whitespace-only returns empty', renderNotes('   \n  ') === '');

// --- renderNotes: wrapped bullets (continuation lines indented with spaces) ---
check('wrapped bullet continuation appended to li',
  renderNotes('- First line\n  continued here').includes('<li>First line continued here</li>'));
check('wrapped bullet does not create extra ul',
  (renderNotes('- A\n  cont').match(/<ul>/g) || []).length === 1);

// --- renderNotes: CRLF input (GitHub release bodies use CRLF) ---
check('CRLF input renders same as LF',
  renderNotes('## Title\r\n- item').includes('<h2>Title</h2>') &&
  renderNotes('## Title\r\n- item').includes('<li>item</li>'));

// --- renderNotes: attribute breakout via quote in URL ---
// escapeHtml turns " to &quot; before the link pattern runs, so the attribute can't be broken out of.
check('quote in URL is escaped and cannot terminate data-url attribute',
  !renderNotes('[x](https://a/"bad)').includes('data-url="https://a/"'));

// --- applyInline: direct tests ---
check('applyInline: https link', applyInline('[x](https://y.com)').includes('data-url="https://y.com"'));
check('applyInline: bold', applyInline('**hi**') === '<strong>hi</strong>');
check('applyInline: http not linked', !applyInline('[x](http://y.com)').includes('href'));
done();
