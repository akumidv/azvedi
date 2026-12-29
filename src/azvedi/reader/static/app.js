/* The reader's page: the tree of units, the side panel, the keyboard; document.js draws a document.
   No build step, and no words of its own: they come from /api/words. */
'use strict';

const $ = (selector, root = document) => root.querySelector(selector);

const SIDE_MODES = ['auto', 'hide', 'open'];
const NARROW = window.matchMedia('(max-width: 900px)');

const stored = (key, fallback) => localStorage.getItem('azvedi.' + key) ?? fallback;
const store = (key, value) => localStorage.setItem('azvedi.' + key, value);

const state = {
  words: {},
  tree: [],
  expanded: new Set(JSON.parse(stored('expanded', '[]'))),
  query: '',
  current: null, // the article of the unit on screen
  visible: [], // the articles in the order the tree shows them
  sideMode: SIDE_MODES.includes(stored('sideMode', '')) ? stored('sideMode', '') : 'auto',
  sideShown: false,
  navigation: 0, // an answer to an older navigation must not paint over a newer one
  embed: null,
  mermaid: null,
};

const word = (key, values = {}) =>
  (state.words[key] || key).replace(/\{(\w+)\}/g, (whole, name) => (name in values ? values[name] : whole));

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

const encoded = (path) => path.split('/').map(encodeURIComponent).join('/');
const docUrl = (path) => '/doc/' + encoded(path);
const rawUrl = (path) => '/raw/' + encoded(path);

function anchor(className, text, path) {
  const link = make('a', className, text);
  link.href = docUrl(path);
  return link;
}

function decoded(value) {
  try {
    return decodeURIComponent(value);
  } catch {
    return value; // a broken escape in the address
  }
}

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

/* The tree */

// What an entry is remembered by: its article, or for a folder with nothing to open its id.
const keyOf = (entry) => entry.article || entry.id + '/';

function matches(node) {
  return (node.title + ' ' + node.id).toLowerCase().includes(state.query);
}

function shown(node) {
  return !state.query || matches(node) || node.children.some(shown);
}

function renderNodes(nodes, depth, host) {
  for (const node of nodes) {
    if (!shown(node)) continue;
    const open = state.query ? node.children.some(shown) : state.expanded.has(keyOf(node));
    const row = make('div', 'row' + (node.children.length ? ' parent' : ''));
    if (node.article === state.current) row.classList.add('on');
    row.dataset.article = node.article;
    row.dataset.key = keyOf(node);
    row.style.paddingLeft = 6 + depth * 12 + 'px';
    row.title = node.id;
    const caret = make('span', 'caret' + (open ? ' open' : ''), node.children.length ? '▸' : '');
    row.append(caret, make('span', 'nt', node.title));
    host.appendChild(row);
    if (node.article) state.visible.push(node.article);
    if (open) renderNodes(node.children, depth + 1, host);
  }
}

function renderTree() {
  const host = $('#tree');
  host.textContent = '';
  state.visible = [];
  renderNodes(state.tree, 0, host);
  if (!host.firstChild) host.appendChild(make('p', 'note', word(state.query ? 'nothing_found' : 'no_units')));
}

function toggleBranch(key) {
  if (!state.expanded.delete(key)) state.expanded.add(key);
  store('expanded', JSON.stringify([...state.expanded]));
  renderTree();
}

function reveal(above) {
  for (const entry of above) state.expanded.add(keyOf(entry));
  store('expanded', JSON.stringify([...state.expanded]));
  renderTree();
  const row = $('#tree .row.on');
  if (row) row.scrollIntoView({ block: 'nearest' });
}

/* The side panel */

const sideIsDrawer = () => NARROW.matches || state.sideMode === 'hide';

function applySide() {
  const drawer = sideIsDrawer();
  const open = drawer && state.sideShown;
  $('#side').classList.toggle('drawer', drawer);
  $('#side').classList.toggle('open', open);
  document.body.classList.toggle('side-drawer', drawer);
  $('#scrim').hidden = !open;
  const button = $('#sideMode');
  button.textContent = word('menu_' + state.sideMode);
  button.title = `${word('menu_' + state.sideMode + '_hint')}; ${word('menu_next')}`;
  $('#burger').title = word(open ? 'hide_panel' : 'show_panel');
}

function setSideShown(open) {
  state.sideShown = open;
  applySide();
}

function setSideMode(mode) {
  state.sideMode = mode;
  store('sideMode', mode);
  state.sideShown = mode === 'open';
  applySide();
}

let sideBackTo = 'auto';

function toggleSide() {
  if (sideIsDrawer() && state.sideShown) setSideShown(false);
  else if (NARROW.matches) setSideShown(true);
  else if (state.sideMode === 'hide') setSideMode(sideBackTo);
  else {
    sideBackTo = state.sideMode;
    setSideMode('hide');
  }
}

/* Addresses, links and keys */

function route() {
  const path = decoded(location.pathname);
  if (path.startsWith('/doc/')) return openDoc(path.slice(5), false, location.hash);
  const last = stored('last', '');
  if (last) return openDoc(last, false);
  clearDoc().appendChild(make('p', 'note', word('choose')));
  return Promise.resolve();
}

// Inner links do not reload the page.
function onLinkClick(event) {
  if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  const link = event.target instanceof Element ? event.target.closest('a[href]') : null;
  if (!link || (link.target && link.target !== '_self') || link.hasAttribute('download')) return;
  const url = new URL(link.href, location.href);
  if (url.origin !== location.origin || !url.pathname.startsWith('/doc/')) return;
  // An anchor of the document on screen is the browser's own business.
  if (url.pathname === location.pathname && url.hash) return;
  event.preventDefault();
  openDoc(decoded(url.pathname).slice(5), url.pathname !== location.pathname, url.hash);
}

function stepUnit(delta) {
  if (!state.visible.length) return;
  const at = state.visible.indexOf(state.current);
  const next = at === -1 ? (delta > 0 ? 0 : state.visible.length - 1) : at + delta;
  if (next >= 0 && next < state.visible.length) openDoc(state.visible[next]);
}

function onKey(event) {
  if (event.target instanceof Element && event.target.matches('input, textarea, select')) {
    if (event.key === 'Escape') event.target.blur();
    return;
  }
  if (event.metaKey || event.ctrlKey || event.altKey) return;
  if (event.key === '/') {
    event.preventDefault();
    if (sideIsDrawer()) setSideShown(true);
    $('#q').focus();
  } else if (event.key === 't') toggleSide();
  else if (event.key === 'j' || event.key === 'k') stepUnit(event.key === 'j' ? 1 : -1);
  else if (event.key === 'Escape' && sideIsDrawer()) setSideShown(false);
}

function bindEvents() {
  $('#tree').addEventListener('click', (event) => {
    const row = event.target.closest('.row');
    if (!row) return;
    const caret = event.target.classList.contains('caret') && row.classList.contains('parent');
    if (caret || !row.dataset.article) {
      toggleBranch(row.dataset.key);
      return;
    }
    state.expanded.add(row.dataset.key);
    openDoc(row.dataset.article);
    if (NARROW.matches && state.sideMode === 'auto') setSideShown(false);
  });
  $('#q').addEventListener('input', (event) => {
    state.query = event.target.value.trim().toLowerCase();
    renderTree();
  });
  $('#burger').addEventListener('click', toggleSide);
  $('#sideMode').addEventListener('click', () =>
    setSideMode(SIDE_MODES[(SIDE_MODES.indexOf(state.sideMode) + 1) % SIDE_MODES.length]));
  $('#sideClose').addEventListener('click', () => setSideShown(false));
  $('#scrim').addEventListener('click', () => setSideShown(false));
  NARROW.addEventListener('change', () => setSideShown(false));
  document.addEventListener('keydown', onKey);
  document.addEventListener('click', onLinkClick);
  window.addEventListener('popstate', route);
}

async function boot() {
  try {
    const page = await getJson('/api/words');
    state.words = page.words;
    document.documentElement.lang = page.language;
    document.title = word('title');
    $('#q').placeholder = word('search');
    $('#q').setAttribute('aria-label', word('search'));
    $('#tree').setAttribute('aria-label', word('tree'));
    $('#sideClose').title = word('close_panel');
    state.tree = await getJson('/api/tree');
  } catch (error) {
    $('#doc').textContent = state.words.load_failed ? word('load_failed', { reason: error.message }) : error.message;
    return;
  }
  bindEvents();
  applySide();
  renderTree();
  await route();
}

boot();
