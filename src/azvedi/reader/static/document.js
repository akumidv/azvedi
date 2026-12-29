/* One document on screen: its text, chart frame, code, diagrams and the files around it.
   Loaded before app.js, whose helpers and state it uses when called. */
'use strict';

// A chart frame is opaque to this page; its height arrives as a message and is held within these bounds.
const EMBED_MIN_PX = 200;
const EMBED_MAX_PX = 20000;
// How long a frame may still be loading Plotly before its absence is reported.
const EMBED_SETTLE_MS = 2000;

async function openDoc(path, push = true, hash = '') {
  const navigation = ++state.navigation;
  let payload;
  try {
    payload = await getJson('/api/doc?path=' + encodeURIComponent(path));
  } catch (error) {
    if (navigation !== state.navigation) return;
    if (push) history.pushState({}, '', docUrl(path) + hash);
    clearDoc().appendChild(make('p', 'note warn', word('load_failed', { reason: error.message })));
    return;
  }
  if (navigation !== state.navigation) return;
  if (push) history.pushState({}, '', docUrl(payload.path) + hash);
  store('last', payload.path);
  state.current = payload.unit ? payload.unit.article : null;
  renderDoc(payload);
  renderCrumbs(payload);
  reveal(payload.above);
  jumpToHash();
}

function clearDoc() {
  if (state.embed) window.removeEventListener('message', state.embed);
  state.embed = null;
  const host = $('#doc');
  host.textContent = '';
  host.scrollTop = 0;
  return host;
}

function renderCrumbs(payload) {
  const host = $('#crumbs');
  host.textContent = '';
  const trail = payload.unit ? [...payload.above, payload.unit] : [];
  trail.forEach((entry, number) => {
    if (number) host.append(' / ');
    host.append(entry.article ? anchor('', entry.title, entry.article) : make('span', '', entry.title));
  });
}

function strip(host, label, links) {
  if (!links.length) return;
  const row = make('div', 'tabs');
  if (label) row.appendChild(make('span', 'tabs-h', label));
  row.append(...links);
  host.appendChild(row);
}

function fileTabs(entries, className, current) {
  return entries.map((entry) =>
    anchor(`tab ${className}${entry.path === current ? ' on' : ''}`, entry.name, entry.path));
}

function renderAround(host, payload) {
  strip(host, '', payload.below.map((unit) => anchor('tab unit', unit.title, unit.article)));
  if (!payload.unit) return;
  const article = payload.unit.article;
  if (payload.companions.length || payload.answers.length || payload.path !== article) {
    const main = anchor('tab' + (payload.path === article ? ' on' : ''), word('article'), article);
    strip(host, word('files'), [main, ...fileTabs(payload.companions, '', payload.path)]);
  }
  strip(host, word('answers'), fileTabs(payload.answers, 'answer', payload.path));
}

function renderDoc(payload) {
  const host = clearDoc();
  document.title = payload.name;
  renderAround(host, payload);
  if (payload.truncated) host.appendChild(make('p', 'note warn', word('truncated')));
  if (payload.kind === 'markdown') renderMarkdown(host, payload);
  else if (payload.kind === 'chart') renderChart(host, payload);
  else if (payload.kind === 'picture') {
    const picture = make('img', 'shot');
    picture.src = rawUrl(payload.path);
    picture.alt = payload.name;
    host.appendChild(picture);
  } else if (payload.kind === 'pdf') host.appendChild(external(payload.path, word('open_file')));
  else {
    const size = Math.ceil(payload.size / 1024);
    host.appendChild(make('p', 'note', word('code_size', { lines: payload.lines, size })));
    const box = make('div', 'code-body');
    box.innerHTML = payload.body;
    host.appendChild(box);
  }
}

function renderMarkdown(host, payload) {
  if (payload.contents) {
    const details = make('details', 'contents');
    details.appendChild(make('summary', '', word('contents')));
    const box = make('div');
    box.innerHTML = payload.contents;
    details.appendChild(box);
    host.appendChild(details);
  }
  const article = make('div', 'md-body');
  article.innerHTML = payload.body;
  host.appendChild(article);
  const heading = $('h1', article);
  if (heading) document.title = heading.textContent.replace(/¶$/, '');
  drawDiagrams(article);
}

function external(path, text) {
  const line = make('p', 'note');
  const link = make('a', '', text);
  link.href = rawUrl(path);
  link.target = '_blank';
  link.rel = 'noopener';
  line.appendChild(link);
  return line;
}

function renderChart(host, payload) {
  const warning = make('p', 'note warn', word('plotly_missing'));
  warning.hidden = true;
  const frame = make('iframe', 'chart');
  // No allow-same-origin: the chart runs, and reaches neither the reader nor its storage.
  frame.setAttribute('sandbox', 'allow-scripts');
  frame.title = payload.name;
  frame.src = rawUrl(payload.path) + '?embed=1';
  watchFrame(frame, warning);
  host.append(external(payload.path, word('open_new_tab')), warning, frame);
}

function watchFrame(frame, warning) {
  const started = Date.now();
  state.embed = (event) => {
    if (event.source !== frame.contentWindow) return;
    const data = event.data;
    if (!data || data.type !== 'azvedi-embed' || !Number.isFinite(data.height)) return;
    const height = Math.min(EMBED_MAX_PX, Math.max(EMBED_MIN_PX, Math.ceil(data.height)));
    if (Math.abs(height - frame.offsetHeight) > 1) frame.style.height = height + 'px';
    // The frame gives up its own scrolling only once a height has arrived.
    frame.setAttribute('scrolling', 'no');
    if (data.plotly === true) warning.hidden = true;
    else if (data.expects === true && Date.now() - started >= EMBED_SETTLE_MS) warning.hidden = false;
  };
  window.addEventListener('message', state.embed);
}

function loadMermaid() {
  state.mermaid ??= new Promise((resolve, reject) => {
    const script = make('script');
    script.src = '/static/vendor/mermaid.min.js';
    script.onload = () => {
      window.mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'neutral' });
      resolve(window.mermaid);
    };
    script.onerror = () => reject(new Error(script.src));
    document.head.appendChild(script);
  });
  return state.mermaid;
}

async function drawDiagrams(root) {
  const diagrams = [...root.querySelectorAll('div.mermaid')];
  if (!diagrams.length) return;
  const sources = diagrams.map((diagram) => diagram.textContent);
  const failed = (diagram, number) => {
    diagram.removeAttribute('data-processed');
    diagram.textContent = sources[number];
    diagram.before(make('p', 'note warn', word('mermaid_failed')));
  };
  let mermaid;
  try {
    mermaid = await loadMermaid();
  } catch {
    diagrams.forEach(failed);
    return;
  }
  // One at a time: a broken diagram must not stop the others.
  for (const [number, diagram] of diagrams.entries()) {
    try {
      await mermaid.run({ nodes: [diagram] });
    } catch {
      failed(diagram, number);
    }
  }
}

function jumpToHash() {
  if (!location.hash) return;
  const target = $('#doc').querySelector(`[id="${CSS.escape(decoded(location.hash.slice(1)))}"]`);
  if (target) target.scrollIntoView({ block: 'start' });
}
