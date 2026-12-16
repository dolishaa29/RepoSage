import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { createServer } from 'vite';
import { health, errorMessage } from '../src/analysis.js';

const server = await createServer({ server: { middlewareMode: true, hmr: false, watch: null }, appType: 'custom' });
after(() => server.close());
const { default: Picker } = await server.ssrLoadModule('/src/components/RepoAnalysis.jsx');
function render(repos) {
  return renderToStaticMarkup(createElement(MemoryRouter, null, createElement(Picker, { repos, connected: true })));
}

test('public tools target the selected repository', () => {
  const html = render([{ id: 1, full_name: 'o/r', private: false }]);
  assert.ok(html.includes('https://gitdiagram.com/o/r'));
  assert.ok(html.includes('https://gitingest.com/o/r'));
});

test('private repositories use only internal links', () => {
  const html = render([{ id: 1, full_name: 'o/r', private: true }]);
  assert.ok(html.includes('href="/analysis/o/r"'));
  assert.doesNotMatch(html, /href="https:/);
});

test('empty repositories have no actions', () => assert.doesNotMatch(render([]), /href=/));
test('health is the proportion of checks passed', () => {
  assert.equal(health({a:true,b:false,c:true,d:true}), 75);
  assert.equal(health({}), null);
});
test('validation errors render plain text', () => {
  assert.equal(typeof errorMessage({ response: { data: { detail: [{}] } } }), 'string');
});
