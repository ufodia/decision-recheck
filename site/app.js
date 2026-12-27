'use strict';

// This viewer never executes bundle content. All imported text is rendered with
// textContent; local artifact verification remains the CLI's responsibility.
const state = { catalog: null, loading: false, snapshot: 'A', audience: 'owner', imported: null, bundle: null, evidence: null };
let importRequest = 0;
// Each language has its own page. English stays in place next to its translation.
const turkish = document.documentElement.lang === 'tr';
const say = (en, tr) => turkish ? tr : en;
// records.js, loaded by the Turkish page alone, knows the recorded example's own
// sentences. An imported bundle is always shown exactly as it was written.
const recorded = (text) => state.imported || !window.recordedExample ? text : window.recordedExample(text);
const words = {
  complete: 'tamamlandı', partial: 'kısmi', current: 'güncel', stale: 'eskimiş', unknown: 'bilinmiyor',
  captured: 'kaydedildi', passed: 'geçti', failed: 'başarısız', supported: 'destekleniyor', conflicting: 'çelişiyor',
  insufficient: 'yetersiz', meets: 'karşılıyor', fails: 'karşılamıyor', inconclusive: 'belirsiz', conditional: 'koşullu',
  changed: 'değişti', unchanged: 'değişmedi', help: 'yardım metni', offer: 'teklif', pricing: 'fiyat sayfası',
  price: 'fiyat', 'csv export': 'CSV dışa aktarma', text: 'metin'
};
const word = (text) => turkish ? words[text] || text : text;
const roleNames = { owner: say('Product owner', 'Ürün sahibi'), buyer: say('Buyer / user', 'Alıcı / kullanıcı'), marketing: say('Marketing / support', 'Pazarlama / destek') };
const roleQuestions = {
  owner: say('What needs a product or documentation review?', 'Üründe ya da belgelerde ne incelenmeli?'),
  buyer: say('Does this offer meet the stated requirements?', 'Bu teklif belirtilen gereksinimleri karşılıyor mu?'),
  marketing: say('Which promises and answers need qualification?', 'Hangi vaatler ve yanıtlar düzeltilmeli?')
};
const byId = (id) => document.getElementById(id);
const safeText = (value, fallback = '') => typeof value === 'string' ? value : fallback;
const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = String(text);
  return node;
}

function validateBundle(bundle) {
  if (!isObject(bundle) || bundle.schema_version !== '1.0') throw new Error(say('Expected a Decision Recheck bundle with schema_version 1.0.', 'schema_version değeri 1.0 olan bir Decision Recheck paketi bekleniyordu.'));
  const pending = [[bundle, 0]];
  let nodeCount = 0;
  while (pending.length) {
    const [value, depth] = pending.pop();
    if (++nodeCount > 50000 || depth > 30) throw new Error(say('The bundle structure exceeds the local preview limit.', 'Paketin yapısı yerel önizleme sınırını aşıyor.'));
    if (typeof value === 'string' && value.length > 200000) throw new Error(say('A bundle text value exceeds the local preview limit.', 'Paketteki bir metin yerel önizleme sınırını aşıyor.'));
    if (value !== null && typeof value === 'object') {
      for (const child of Object.values(value)) pending.push([child, depth + 1]);
    }
  }
  for (const field of ['run_id', 'title', 'created_at', 'mode', 'status']) {
    if (typeof bundle[field] !== 'string' || bundle[field].length > 2000) throw new Error(say(`Invalid bundle field: ${field}.`, `Pakette geçersiz alan: ${field}.`));
  }
  if (!isObject(bundle.scope) || !isObject(bundle.freshness)) throw new Error(say('The bundle needs scope and freshness records.', 'Pakette kapsam ve güncellik kayıtları olmalı.'));
  for (const field of ['sources', 'artifacts', 'tasks', 'findings', 'decisions', 'changes', 'warnings']) {
    if (!Array.isArray(bundle[field]) || bundle[field].length > 1000) throw new Error(say(`Invalid or oversized bundle list: ${field}.`, `Pakette geçersiz ya da çok uzun liste: ${field}.`));
  }
  const allowedRoles = new Set(Object.keys(roleNames));
  for (const field of ['sources', 'artifacts', 'tasks', 'findings', 'decisions']) {
    const ids = new Set();
    for (const record of bundle[field]) {
      if (!isObject(record) || typeof record.id !== 'string' || !record.id || record.id.length > 200 || ids.has(record.id)) throw new Error(say(`Invalid or duplicate record in ${field}.`, `${field} içinde geçersiz ya da yinelenen kayıt var.`));
      ids.add(record.id);
      if (record.evidence_ids !== undefined && (!Array.isArray(record.evidence_ids) || record.evidence_ids.some(id => typeof id !== 'string'))) throw new Error(say('Invalid evidence references.', 'Kanıt başvuruları geçersiz.'));
      if (field === 'decisions' && !allowedRoles.has(record.audience)) throw new Error(say('Unknown report audience.', 'Bilinmeyen rapor okuru.'));
      if (field === 'findings' && (!Array.isArray(record.audiences) || record.audiences.some(role => !allowedRoles.has(role)))) throw new Error(say('Invalid finding audiences.', 'Bulgunun okurları geçersiz.'));
    }
  }
  return bundle;
}

function validateCatalog(catalog) {
  if (!isObject(catalog) || catalog.schema_version !== '1.0' || catalog.fictional !== true || !Array.isArray(catalog.snapshots)) throw new Error(say('The recorded fixture catalog is not valid.', 'Kayıtlı örnek dosyası geçerli değil.'));
  for (const id of ['A', 'B', 'C', 'footer']) {
    const snapshots = catalog.snapshots.filter(snapshot => isObject(snapshot) && snapshot.id === id);
    if (snapshots.length !== 1) throw new Error(say(`Missing or duplicate snapshot ${id}.`, `${id} kaydı eksik ya da yinelenmiş.`));
    validateBundle(snapshots[0].bundle);
  }
  return catalog;
}

function displayTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? say('Capture time unavailable', 'Kayıt zamanı yok') : date.toISOString().replace('T', ' ').replace('.000Z', ' UTC');
}

function tokenText(value) {
  return safeText(value, 'unknown').replaceAll('_', ' ').toLowerCase();
}

function badge(text, warning = false) {
  return element('span', `mini-status${warning ? ' warning' : ''}`, text);
}

function requirementLabel(decision) {
  if (decision.hard === true) return say('Required', 'Zorunlu');
  if (decision.hard === false) return say('Optional', 'İsteğe bağlı');
  return '';
}

function appendDecisionNextStep(container, decision) {
  const nextStep = safeText(decision.next_step);
  if (!nextStep) return;
  const paragraph = element('p', 'report-summary');
  paragraph.append(element('strong', '', say('Next step', 'Sıradaki adım')), document.createTextNode(` ${recorded(nextStep)}`));
  container.append(paragraph);
}

function publishedArtifactUrl(path) {
  if (state.imported || !['A', 'B', 'C', 'footer'].includes(state.snapshot)) return null;
  if (typeof path !== 'string' || !/^[a-zA-Z0-9._/-]+$/.test(path) || path.startsWith('/') || path.split('/').some(part => part === '.' || part === '..' || !part)) return null;
  return `/data/${state.snapshot}/${path.split('/').map(encodeURIComponent).join('/')}`;
}

function appendEvidenceLinks(container, ids, lookup) {
  if (!Array.isArray(ids) || !ids.length) {
    container.append(element('span', '', say('No evidence references recorded', 'Kanıt başvurusu kaydedilmemiş')));
    return;
  }
  for (const id of [...new Set(ids)].slice(0, 15)) {
    const summary = lookup.get(id);
    if (summary) {
      const link = element('a', '', `${id} ↗`);
      link.href = `#${summary.id}`;
      link.addEventListener('click', (event) => {
        if (event.button || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
        summary.parentElement.open = true;
        summary.focus({ preventScroll: true });
      });
      container.append(link);
    } else {
      container.append(element('span', '', say(`${id} · missing from this preview`, `${id} · bu önizlemede yok`)));
    }
  }
}

function renderEvidence(bundle) {
  const container = byId('evidence-list');
  container.replaceChildren();
  const lookup = new Map();
  const artifacts = new Map(bundle.artifacts.map(artifact => [artifact.id, artifact]));
  const assignedArtifacts = new Set();
  const records = bundle.sources.map(source => ({ kind: 'source', record: source }));
  for (const source of bundle.sources) if (source.artifact_id) assignedArtifacts.add(source.artifact_id);
  for (const artifact of bundle.artifacts) {
    if (!assignedArtifacts.has(artifact.id)) records.push({ kind: 'artifact', record: artifact });
  }
  for (const [index, entry] of records.entries()) {
    const { kind, record } = entry;
    const id = `evidence-record-${index}`;
    const task = bundle.tasks.find(item => Array.isArray(item.evidence_ids) && item.evidence_ids.includes(record.id));
    const details = element('details', 'evidence-item');
    details.id = id;
    const summary = element('summary');
    summary.id = `${id}-summary`;
    const summaryLabel = kind === 'source'
      ? word(tokenText(record.kind))
      : recorded(safeText(task?.title)).trim() || record.id;
    summary.append(element('span', '', summaryLabel));
    lookup.set(record.id, summary);
    if (record.artifact_id) lookup.set(record.artifact_id, summary);
    details.append(summary, element('h4', '', record.id));
    const sourceArtifact = kind === 'source' ? artifacts.get(record.artifact_id) : record;
    if (kind === 'source') {
      details.append(element('p', '', safeText(record.url, say('No public URL recorded', 'Herkese açık adres kaydedilmemiş'))));
      if (isObject(record.values)) {
        const quote = element('blockquote');
        for (const [key, value] of Object.entries(record.values).slice(0, 20)) {
          const row = element('p');
          const label = element('strong', '', `${word(key.replaceAll('_', ' '))}: `);
          row.append(label, document.createTextNode(typeof value === 'string' ? value : JSON.stringify(value)));
          quote.append(row);
        }
        details.append(quote);
      }
      details.append(element('div', 'evidence-meta', `${word(tokenText(record.status))} · ${displayTime(record.checked_at)}`));
    }
    if (task) {
      lookup.set(task.id, summary);
      details.append(element('p', '', `${recorded(safeText(task.title))} — ${recorded(safeText(task.summary))}`));
      details.append(element('div', 'evidence-meta', say(`Task execution: ${tokenText(task.execution)}`, `Görevin sonucu: ${word(tokenText(task.execution))}`)));
    }
    if (sourceArtifact) {
      details.append(element('div', 'evidence-meta', `${say('Artifact', 'Kanıt')}: ${safeText(sourceArtifact.path)}\nSHA-256: ${safeText(sourceArtifact.sha256)}\n${state.imported ? say('Artifact bytes are not included in this metadata preview.', 'Kanıt dosyaları bu önizlemede yer almaz.') : say('Published fixture capture; verify artifact bytes with the CLI.', 'Yayınlanmış örnek kayıt. Dosyaları komut satırı aracıyla doğrulayın.')}`));
      const artifactUrl = publishedArtifactUrl(sourceArtifact.path);
      if (artifactUrl) {
        const link = element('a', 'artifact-download', say('Download captured artifact ↓', 'Kaydedilen kanıtı indirin ↓'));
        link.href = artifactUrl;
        link.download = sourceArtifact.path.split('/').at(-1);
        details.append(link);
      }
    }
    container.append(details);
  }
  if (!records.length) container.append(element('p', 'evidence-empty', say('No evidence artifacts were captured. Conclusions need further review.', 'Kanıt kaydedilmemiş. Sonuçların yeniden incelenmesi gerekir.')));
  return lookup;
}

function renderReport(bundle, lookup, keepTrailOpen) {
  const container = byId('report-content');
  container.replaceChildren();
  const decisions = bundle.decisions.filter(decision => decision.audience === state.audience);
  const findings = bundle.findings.filter(finding => finding.audiences.includes(state.audience));
  container.append(element('p', 'report-kicker', `${roleNames[state.audience]} / ${state.imported ? say('local preview', 'yerel önizleme') : say('fictional example', 'kurgusal örnek')}`));
  container.append(element('h3', '', decisions[0] ? recorded(safeText(decisions[0].title, roleQuestions[state.audience])) : roleQuestions[state.audience]));
  container.append(element('p', 'report-summary', decisions[0] ? recorded(safeText(decisions[0].summary)) : say('No decision is recorded for this audience. Review the available evidence and missing work.', 'Bu okur için karar kaydedilmemiş. Eldeki kanıtı ve eksik işleri inceleyin.')));
  const statuses = element('div', 'report-statuses');
  const fits = [...new Set(decisions.map(decision => tokenText(decision.fit)))];
  for (const fit of fits) {
    const count = decisions.filter(decision => tokenText(decision.fit) === fit).length;
    const plural = count === 1 ? 'decision' : 'decisions';
    const labels = {
      fails: say(`${count} ${plural} ${count === 1 ? 'fails' : 'fail'}`, `${count} karar karşılamıyor`),
      meets: say(`${count} ${plural} ${count === 1 ? 'meets' : 'meet'} requirements`, `${count} karar karşılıyor`),
      inconclusive: say(`${count} inconclusive ${plural}`, `${count} karar belirsiz`),
      conditional: say(`${count} conditional ${plural}`, `${count} karar koşullu`)
    };
    const label = decisions.length > 1 ? (labels[fit] || `${word(fit)}: ${count} ${say(plural, 'karar')}`) : say(`Fit: ${fit}`, `Uygunluk: ${word(fit)}`);
    statuses.append(badge(label, ['fails', 'inconclusive', 'conditional'].includes(fit)));
  }
  statuses.append(badge(say(`Source check: ${tokenText(bundle.freshness.state)}`, `Kaynak kontrolü: ${word(tokenText(bundle.freshness.state))}`), bundle.freshness.state !== 'CURRENT'));
  statuses.append(badge(say('Conclusions: proposed', 'Sonuçlar: öneri')));
  const requirement = decisions[0] && requirementLabel(decisions[0]);
  if (requirement) statuses.append(badge(requirement));
  container.append(statuses);
  if (decisions[0]) {
    appendDecisionNextStep(container, decisions[0]);
    const primaryEvidence = element('div', 'finding-evidence primary-evidence');
    appendEvidenceLinks(primaryEvidence, decisions[0].evidence_ids, lookup);
    container.append(primaryEvidence);
  }
  if (bundle.changes.length) {
    const changeBox = element('details', 'change-note');
    changeBox.open = keepTrailOpen;
    const changed = bundle.changes.filter(change => isObject(change) && change.kind === 'changed').length;
    changeBox.append(element('summary', '', say(`Recorded recheck · ${changed} changed dependency record${changed === 1 ? '' : 's'}`, `Kayıtlı yeniden kontrol · değişen bağımlılık kaydı: ${changed}`)));
    changeBox.append(element('p', 'change-explanation', say('Expand the source and task dependency trail below. An unchanged record can reuse scoped fixture evidence; live browser tasks still rerun.', 'Kaynak ve görev bağımlılıkları aşağıda. Değişmeyen bir kayıt örnek kanıtı yeniden kullanabilir, canlı tarayıcı görevleri yine de baştan çalışır.')));
    for (const change of bundle.changes) {
      if (!isObject(change)) continue;
      const row = element('p');
      row.append(document.createTextNode(`${safeText(change.source_id, say('Source', 'Kaynak'))}: ${word(tokenText(change.kind))}`));
      if (Array.isArray(change.affected_ids) && change.affected_ids.length) {
        row.append(document.createTextNode(` · ${say('affected', 'etkilenen')}: ${change.affected_ids.filter(id => typeof id === 'string').join(', ')}`));
      }
      changeBox.append(row);
    }
    container.append(changeBox);
  }
  const list = element('div', 'finding-list');
  for (const decision of decisions.slice(1)) {
    const article = element('article', 'finding');
    const top = element('div', 'finding-topline');
    top.append(element('h4', '', recorded(safeText(decision.title))), element('span', 'finding-label', `${requirementLabel(decision) || say('Decision', 'Karar')} · ${word(tokenText(decision.fit))}`));
    article.append(top, element('p', '', recorded(safeText(decision.summary))));
    appendDecisionNextStep(article, decision);
    const links = element('div', 'finding-evidence');
    appendEvidenceLinks(links, decision.evidence_ids, lookup);
    article.append(links);
    list.append(article);
  }
  for (const finding of findings) {
    const article = element('article', 'finding');
    const top = element('div', 'finding-topline');
    top.append(element('h4', '', recorded(safeText(finding.title))), element('span', 'finding-label', word(tokenText(finding.support))));
    article.append(top, element('p', '', recorded(safeText(finding.summary))));
    if (safeText(finding.suggestion)) article.append(element('p', '', say(`Suggested next step: ${finding.suggestion}`, `Önerilen adım: ${recorded(finding.suggestion)}`)));
    const links = element('div', 'finding-evidence');
    appendEvidenceLinks(links, finding.evidence_ids, lookup);
    article.append(links);
    list.append(article);
  }
  if (!decisions.length && !findings.length) list.append(element('p', 'report-summary', say('No audience-specific records are present. This is an evidence gap, not a passing result.', 'Bu okura özel kayıt yok. Bu bir kanıt boşluğudur, olumlu sonuç değildir.')));
  for (const warning of bundle.warnings.slice(0, 10)) {
    const text = typeof warning === 'string' ? warning : JSON.stringify(warning);
    list.append(element('p', 'report-summary', say(`Run note: ${text}`, `Çalışma notu: ${recorded(text)}`)));
  }
  container.append(list);
}

function render() {
  if (!state.catalog && !state.imported) return;
  const snapshot = state.catalog && state.catalog.snapshots.find(item => item.id === state.snapshot);
  const bundle = state.imported || snapshot?.bundle;
  if (!bundle) return;
  const keepTrailOpen = state.bundle === bundle && Boolean(byId('report-content').querySelector('.change-note[open]'));
  if (state.bundle !== bundle) {
    state.bundle = bundle;
    state.evidence = renderEvidence(bundle);
  }
  renderReport(bundle, state.evidence, keepTrailOpen);
  byId('run-status').textContent = say(`${tokenText(bundle.status)} run`, `Çalışma ${word(tokenText(bundle.status))}`);
  byId('run-status').classList.toggle('warning', bundle.status !== 'complete');
  byId('case-scope').textContent = [bundle.scope.plan, bundle.scope.currency, turkish && bundle.scope.billing_period === 'month' ? 'aylık' : bundle.scope.billing_period].filter(value => typeof value === 'string').join(' · ') || say('Scope not recorded', 'Kapsam kaydedilmemiş');
  byId('evidence-mode').textContent = state.imported ? say('Imported metadata', 'İçe aktarılan kayıt') : say('Recorded fixture', 'Kayıtlı örnek');
  byId('recorded-time').textContent = `${state.imported ? say('Imported capture', 'İçe aktarılan kayıt') : say('Fixture capture', 'Örnek kaydı')} · ${displayTime(bundle.created_at)}`;
  byId('download-bundle').disabled = false;
  const reportLink = byId('open-report');
  reportLink.hidden = Boolean(state.imported);
  if (!state.imported) reportLink.href = `/data/${state.snapshot}/report-${state.audience}.html`;
  byId('snapshot-panel').setAttribute('aria-labelledby', state.imported ? 'case-title' : `snapshot-${state.snapshot}`);
  if (state.imported) byId('snapshot-panel').setAttribute('aria-busy', 'false');
  if (state.imported) {
    byId('case-title').textContent = bundle.title;
    document.querySelector('.sidebar-description').textContent = say('Imported evidence metadata. Review the original brief for requirements and budget.', 'İçe aktarılan kanıt kaydı. Gereksinimler ve bütçe için özgün özete bakın.');
    document.querySelector('.scope-list div:nth-child(1) dd').textContent = say('See decision records', 'Karar kayıtlarına bakın');
    document.querySelector('.scope-list div:nth-child(2) dd').textContent = say('See original brief', 'Özgün özete bakın');
  } else {
    byId('case-title').replaceChildren(document.createTextNode(say('Can we export', 'Dışa aktarma')), document.createElement('br'), document.createTextNode(say('within budget?', 'bütçeye sığar mı?')));
    document.querySelector('.sidebar-description').textContent = say('A small team needs a usable export without exceeding its monthly limit.', 'Küçük bir ekibin aylık sınırını aşmadan veri dışa aktarması gerekiyor.');
    document.querySelector('.scope-list div:nth-child(1) dd').textContent = say('CSV export', 'CSV dışa aktarma');
    document.querySelector('.scope-list div:nth-child(2) dd').textContent = say('$20 / month', '20 $ / ay');
  }
}

function markSnapshot(id, focus) {
  for (const button of document.querySelectorAll('[data-snapshot]')) {
    const selected = button.dataset.snapshot === id;
    button.setAttribute('aria-selected', String(selected && !state.imported && Boolean(state.catalog || state.loading)));
    button.tabIndex = selected ? 0 : -1;
    if (selected && focus) button.focus();
  }
}

function chooseSnapshot(id, focus = false) {
  if (!state.catalog && state.imported) {
    markSnapshot(id, focus);
    byId('demo-feedback').textContent = state.loading
      ? say('The recorded example is still loading. Your local preview stays open.', 'Kayıtlı örnek hâlâ yükleniyor. Yerel önizlemeniz açık kalır.')
      : say('The recorded example is unavailable. Retry loading it to switch snapshots; your local preview stays open.', 'Kayıtlı örneğe ulaşılamıyor. Kayıtlar arasında geçmek için yeniden yükleyin. Yerel önizlemeniz açık kalır.');
    return;
  }
  importRequest += 1;
  state.snapshot = id;
  state.imported = null;
  markSnapshot(id, focus);
  byId('import-feedback').textContent = '';
  if (!state.catalog) {
    byId('demo-feedback').textContent = state.loading
      ? say('Loading the recorded example. Your selected snapshot will open when it is ready.', 'Kayıtlı örnek yükleniyor. Seçtiğiniz kayıt hazır olunca açılacak.')
      : say('Retry loading the example to open your selected snapshot.', 'Seçtiğiniz kaydı açmak için örneği yeniden yükleyin.');
    return;
  }
  byId('demo-feedback').textContent = '';
  render();
}

function chooseAudience(audience, focus = false) {
  state.audience = audience;
  for (const button of document.querySelectorAll('[data-role]')) {
    const selected = button.dataset.role === audience;
    button.setAttribute('aria-selected', String(selected));
    button.tabIndex = selected ? 0 : -1;
    if (selected && focus) button.focus();
  }
  byId('report-panel').setAttribute('aria-labelledby', `role-${audience}`);
  render();
  document.dispatchEvent(new CustomEvent('report-audience', { detail: audience }));
}

function wireTabs(selector, choose, field) {
  const buttons = [...document.querySelectorAll(selector)];
  for (const [index, button] of buttons.entries()) {
    button.addEventListener('click', () => choose(button.dataset[field]));
    button.addEventListener('keydown', (event) => {
      let next;
      if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (index + 1) % buttons.length;
      if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (index - 1 + buttons.length) % buttons.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = buttons.length - 1;
      if (next !== undefined) {
        event.preventDefault();
        choose(buttons[next].dataset[field], true);
      }
    });
  }
}

wireTabs('[data-snapshot]', chooseSnapshot, 'snapshot');
wireTabs('[data-role]', chooseAudience, 'role');
// Match copied chart links and browser history to the same recorded snapshot.
function openPriceCase() {
  const id = /^#snapshot-([ABC])$/.exec(location.hash)?.[1];
  if (id && (state.snapshot !== id || state.imported)) chooseSnapshot(id);
}
window.addEventListener('hashchange', openPriceCase);
for (const link of document.querySelectorAll('[data-price-case]')) {
  link.addEventListener('click', event => {
    // Revisiting the current fragment after a manual tab change fires no hashchange.
    if (location.hash === link.hash && !event.ctrlKey && !event.shiftKey && !event.metaKey && !event.altKey) openPriceCase();
  });
}
if ('IntersectionObserver' in window && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const trace = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    entry.target.classList.add('traced');
    trace.disconnect();
  }, { threshold: .25 });
  trace.observe(document.querySelector('.price-chart'));
}
byId('explore-changed-offer').addEventListener('click', () => chooseSnapshot('B'));
byId('retry-fixture').addEventListener('click', loadDemo);
byId('download-bundle').addEventListener('click', () => {
  if (!state.bundle) return;
  const blob = new Blob([`${JSON.stringify(state.bundle, null, 2)}\n`], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = element('a');
  link.href = url;
  link.download = `decision-recheck-${state.imported ? 'imported' : state.snapshot}.json`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
byId('bundle-file').addEventListener('change', async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  event.target.value = '';
  const request = ++importRequest;
  const feedback = byId('import-feedback');
  feedback.textContent = say('Opening your bundle…', 'Paketiniz açılıyor…');
  try {
    if (file.size > 2 * 1024 * 1024) throw new Error(say('Choose a bundle JSON smaller than 2 MB.', '2 MB’tan küçük bir JSON paketi seçin.'));
    const text = await file.text();
    if (request !== importRequest) return;
    state.imported = validateBundle(JSON.parse(text));
    markSnapshot(state.snapshot, false);
    render();
    feedback.textContent = say('Opened locally. This is a metadata preview; no artifact integrity or live-source verification has run in this browser. Choose a snapshot tab to return to the fictional example.', 'Bu cihazda açıldı. Bu bir kayıt önizlemesidir. Tarayıcıda dosya bütünlüğü ya da canlı kaynak doğrulaması yapılmadı. Kurgusal örneğe dönmek için bir kayıt sekmesi seçin.');
  } catch (error) {
    if (request === importRequest) feedback.textContent = `${say('Could not open that bundle.', 'Paket açılamadı.')} ${error instanceof SyntaxError ? say(error.message, 'Dosya geçerli bir JSON değil.') : error.message}`;
  }
});

async function loadDemo() {
  if (state.loading) return;
  state.loading = true;
  const retry = byId('retry-fixture');
  retry.setAttribute('aria-disabled', 'true');
  byId('demo-feedback').textContent = say('Loading the recorded example…', 'Kayıtlı örnek yükleniyor…');
  byId('snapshot-panel').setAttribute('aria-busy', String(!state.imported));
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch('/data/demo.json', { credentials: 'omit', signal: controller.signal });
    if (!response.ok) throw new Error(say('The recorded fixture is temporarily unavailable.', 'Kayıtlı örneğe şu anda ulaşılamıyor.'));
    const text = await response.text();
    if (text.length > 2 * 1024 * 1024) throw new Error(say('The fixture catalog exceeds the viewer limit.', 'Örnek dosyası görüntüleme sınırını aşıyor.'));
    state.catalog = validateCatalog(JSON.parse(text));
    const restoreFocus = document.activeElement === retry;
    retry.hidden = true;
    markSnapshot(state.snapshot, restoreFocus);
    byId('demo-feedback').textContent = restoreFocus ? say('The recorded example is ready.', 'Kayıtlı örnek hazır.') : '';
    render();
  } catch (error) {
    if (!state.imported) {
      byId('run-status').textContent = say('Fixture unavailable', 'Örnek yüklenemedi');
      byId('run-status').classList.add('warning');
      byId('report-content').replaceChildren(element('p', 'loading-text', say('The recorded example could not load. Use the retry button, open a local bundle JSON, or run the example from the repository.', 'Kayıtlı örnek yüklenemedi. Yeniden deneyin, kendi JSON paketinizi açın ya da örneği depodan çalıştırın.')));
      byId('open-report').hidden = true;
    }
    const reason = error.name === 'AbortError' ? say('The request timed out.', 'İstek zaman aşımına uğradı.') : error.message;
    byId('demo-feedback').textContent = `${say('Could not load the example.', 'Örnek yüklenemedi.')} ${reason} ${state.imported ? say('Your imported preview remains available.', 'İçe aktardığınız önizleme açık kalır.') : say('You can still open your own bundle.', 'Kendi paketinizi yine de açabilirsiniz.')}`;
    retry.hidden = false;
  } finally {
    clearTimeout(timeout);
    state.loading = false;
    retry.removeAttribute('aria-disabled');
    byId('snapshot-panel').setAttribute('aria-busy', 'false');
  }
}
loadDemo();
openPriceCase();
