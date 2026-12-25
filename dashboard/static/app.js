'use strict';

const $ = (id) => document.getElementById(id);
const TABS = ['overview', 'memory', 'planner', 'calendar', 'ops'];
const TAB_TITLES = {
  overview: '实况总览',
  memory: '记忆与规矩',
  planner: '农场规划',
  calendar: '星露谷图鉴',
  ops: '服务运维',
};
const SEASON_META = {
  '春': { key: 'spring', label: '🌸 春季' },
  '夏': { key: 'summer', label: '☀️ 夏季' },
  '秋': { key: 'fall', label: '🍂 秋季' },
  '冬': { key: 'winter', label: '❄️ 冬季' },
};

function applyTheme(mode) {
  const m = mode === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.theme = m;
  const ico = $('theme-ico');
  const lbl = $('theme-lbl');
  if (ico) ico.textContent = m === 'dark' ? '☀️' : '🌙';
  if (lbl) lbl.textContent = m === 'dark' ? '浅色模式' : '深色模式';
  const mBtn = $('btn-theme-mobile');
  if (mBtn) mBtn.textContent = m === 'dark' ? '☀️' : '🌙';
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute('content', m === 'dark' ? '#16181d' : '#f6f3ec');
  try { localStorage.setItem('sdv_theme', m); } catch {}
}

function applySeason(seasonCn) {
  const info = SEASON_META[seasonCn] || SEASON_META['春'];
  document.documentElement.dataset.season = info.key;
  const pill = $('season-pill');
  if (pill) pill.textContent = info.label;
}

function applySidebar(collapsed) {
  const app = $('app');
  if (app) app.classList.toggle('sidebar-collapsed', Boolean(collapsed));
  const btn = $('btn-sidebar-toggle');
  if (btn) btn.textContent = collapsed ? '»' : '«';
  try { localStorage.setItem('sdv_sidebar', collapsed ? '1' : '0'); } catch {}
}
const SEASONS = ['春', '夏', '秋', '冬'];
const POLL_STATE_MS = 6000;
const POLL_THOUGHTS_MS = 35000;

const PRESETS_SAFE = [
  { label: '省电状态', cmd: 'alos.powersave status' },
  { label: '工具检查', cmd: 'dsai_do loadout_check {"dry_run":true}' },
  { label: '整理箱子（试运行）', cmd: 'dsai_do organize_chests {"where":"farm","dry_run":true}' },
  { label: 'AI 状态', cmd: 'dsai_state' },
  { label: '帮助', cmd: 'help' },
];
const PRESETS_DANGER = [
  { label: '重开当天（回早上6点）', reload: true },
  { label: '开服（多人模式）', cmd: 'ServerCMD.set_multiplayermode 2' },
  { label: '填入重载命令…', fillSave: true },
  { label: '切换暂停世界', cmd: 'alos.pause' },
];

const store = {
  role: 'admin',
  lastGood: null,
  lastWorldKey: '',
  lastDayKey: '',
  saves: [],
  spendThreshold: 5000,
  playerNames: [],
  followMode: false,
  followTarget: '',
  followOpen: false,
  companionMode: 'hybrid',
  thoughtEvents: [],
  thoughtFilter: 'all',
  logName: 'smapi',
  backups: [],
  backupQuery: '',
  history: [],
  historyPos: 0,
};
const timers = {};

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function localDate(d = new Date()) {
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function fmtBytes(n) {
  if (n >= 1048576) return (n / 1048576).toFixed(1) + ' MB';
  if (n >= 1024) return (n / 1024).toFixed(1) + ' KB';
  return n + ' B';
}

function toast(msg, kind = 'ok') {
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.textContent = msg;
  $('toasts').appendChild(el);
  setTimeout(() => el.remove(), kind === 'error' ? 7500 : 3500);
}

async function api(path, opts = {}) {
  const init = { method: 'GET', headers: {}, credentials: 'same-origin' };
  if (opts.body !== undefined) {
    init.method = 'POST';
    init.headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(opts.body);
  }
  const timeoutMs = opts.timeoutMs || (init.method === 'POST' ? 20000 : 15000);
  let timer = null;
  if (typeof AbortController !== 'undefined') {
    const ctrl = new AbortController();
    init.signal = ctrl.signal;
    timer = setTimeout(() => ctrl.abort(), timeoutMs);
  }
  let res;
  try {
    res = await fetch(path, init);
  } catch (e) {
    if (e && e.name === 'AbortError') {
      return { ok: false, error: `请求超时（${Math.round(timeoutMs / 1000)} 秒没响应），请刷新页面再试` };
    }
    return { ok: false, error: '无法连接仪表盘服务：' + e.message };
  } finally {
    if (timer) clearTimeout(timer);
  }
  if (res.status === 401 && path !== '/api/login') {
    showLogin();
    return { ok: false, unauthorized: true, error: '登录已过期，请重新登录' };
  }
  try {
    return await res.json();
  } catch (e) {
    return { ok: false, error: `服务器返回了无法解析的响应（HTTP ${res.status}）` };
  }
}

/* ---------------------------------------------------------------- login / shell */

function showLogin() {
  stopPolling();
  $('app').hidden = true;
  $('login').hidden = false;
  $('login-password').focus();
}

function applyRole(role) {
  const r = role === 'guest' ? 'guest' : 'admin';
  store.role = r;
  document.documentElement.dataset.role = r;
  const pill = $('role-pill');
  if (pill) {
    pill.hidden = false;
    pill.textContent = r === 'guest' ? '👤 游客' : '👑 管理员';
    pill.className = 'pill role-pill ' + (r === 'guest' ? 'warn' : 'ok');
  }
  const banner = $('guest-banner');
  if (banner) banner.hidden = r !== 'guest';
}
window.getUserRole = () => store.role;

function showApp() {
  $('login').hidden = true;
  $('app').hidden = false;
  $('btn-vnc').href = `http://${location.hostname}:5800`;
  const wanted = location.hash.slice(1);
  const fallback = store.role === 'guest' ? 'calendar' : 'overview';
  activateTab(TABS.includes(wanted) ? wanted : fallback);
  startPolling();
}

async function onLogin(ev) {
  ev.preventDefault();
  const errEl = $('login-error');
  errEl.hidden = true;
  const d = await api('/api/login', { body: { password: $('login-password').value } });
  if (d.ok) {
    $('login-password').value = '';
    applyRole(d.role);
    showApp();
    return;
  }
  errEl.textContent = d.error || '登录失败';
  errEl.hidden = false;
}

async function onGuestLogin() {
  const errEl = $('login-error');
  errEl.hidden = true;
  const r = await api('/api/login', { body: { guest: true } });
  if (!r.ok) {
    errEl.textContent = r.error || '游客登录失败';
    errEl.hidden = false;
    return;
  }
  applyRole(r.role || 'guest');
  showApp();
}

async function onLogout() {
  await api('/api/logout', { body: {} });
  showLogin();
}

function activateTab(name) {
  document.querySelectorAll('.tabs button').forEach((b) => {
    b.setAttribute('aria-selected', String(b.dataset.tab === name));
  });
  TABS.forEach((t) => { $('tab-' + t).hidden = t !== name; });
  const titleEl = $('page-title');
  if (titleEl) titleEl.textContent = TAB_TITLES[name] || '';
  history.replaceState(null, '', '#' + name);
  const loaders = {
    planner: () => window.loadPlannerTab && window.loadPlannerTab(),
    calendar: () => window.loadWikiTab && window.loadWikiTab(),
    memory: loadMemory,
    logs: loadLogs,
    ops: loadLogs,
  };
  if (loaders[name]) loaders[name]();
}

/* ---------------------------------------------------------------- polling */

function stopPolling() {
  clearInterval(timers.state);
  clearInterval(timers.thoughts);
  clearInterval(timers.spend);
}

function updateTopClock() {
  const el = $('top-updated');
  if (!el) return;
  const d = new Date();
  const p = (n) => String(n).padStart(2, '0');
  el.textContent = `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

async function refreshAll(force = true) {
  const btn = $('btn-global-refresh');
  if (btn) btn.disabled = true;
  try {
    const tasks = [refreshState(force), refreshThoughts(), loadSpend(), loadSettings(), loadSl()];
    if (window.refreshWikiProgress && (!$('tab-calendar').hidden || !$('tab-planner').hidden)) {
      tasks.push(window.refreshWikiProgress(force));
    }
    await Promise.all(tasks);
    if (window.onPlannerRefresh && !$('tab-planner').hidden) window.onPlannerRefresh();
    updateTopClock();
  } finally {
    if (btn) btn.disabled = false;
  }
}

function startPolling() {
  stopPolling();
  if (document.visibilityState !== 'visible' || $('app').hidden) return;
  refreshAll(false);
  if (window.preloadWiki) window.preloadWiki();
  timers.state = setInterval(() => refreshState(false), POLL_STATE_MS);
  timers.thoughts = setInterval(refreshThoughts, POLL_THOUGHTS_MS);
  timers.spend = setInterval(loadSpend, 45000);
}

function onVisibility() {
  if (document.visibilityState === 'visible') startPolling();
  else stopPolling();
}

/* ---------------------------------------------------------------- overview */

function worldText(st) {
  const w = st.world;
  const d = w || st.lastKnown;
  if (!d) return '—';
  const base = `第${d.year}年${d.season}${d.day}日`;
  if (!w) return base + '（上次记录）';
  return [base, w.weekdayCn, w.time, w.weather].filter(Boolean).join(' · ');
}

function renderTopbar(st) {
  const running = st.ai ? st.ai.running : null;
  $('farm-name').textContent = st.farmName || (store.lastGood && store.lastGood.farmName) || '星露谷农场';
  const wt = worldText(st);
  $('top-when').textContent = wt;
  const mw = $('mobile-when');
  if (mw) mw.textContent = wt;
  const season = (st.world && st.world.season) || (st.lastKnown && st.lastKnown.season);
  applySeason(season);
  $('ai-light').className = 'light ' + (running === true ? 'on' : running === false ? 'off' : 'unk');
  $('ai-label').textContent = running === true ? 'AI 运行中' : running === false ? 'AI 已停' : 'AI 未知';

  const ps = st.powerSave;
  const psEl = $('ps-pill');
  psEl.textContent = ps === true ? '省电中' : ps === false ? '满帧运行' : '省电 —';
  psEl.className = 'pill ' + (ps === true ? 'ok' : 'muted');

  const online = st.world ? st.world.playersOnline : null;
  const names = st.world && st.world.players && st.world.players.length ? ` (${st.world.players.join('、')})` : '';
  $('online').textContent = '在线 ' + (online == null ? '—' : online) + names;

  const mode = st.companionMode || 'hybrid';
  store.companionMode = mode;
  renderModeButtons();
  document.querySelectorAll('#ps-group .seg').forEach((b) => {
    b.classList.toggle('active', (ps === true && b.dataset.ps === 'on') || (ps === false && b.dataset.ps === 'off'));
  });
}

function renderModeButtons() {
  const effective = store.followMode ? 'follow' : (store.companionMode || 'hybrid');
  document.querySelectorAll('#mode-group .seg').forEach((b) => {
    b.classList.toggle('active', b.dataset.mode === effective);
  });
  const sub = $('follow-subrow');
  if (sub) sub.hidden = !(store.followMode || store.followOpen);
  const chipsEl = $('follow-chips');
  if (chipsEl) {
    const names = store.playerNames.length ? store.playerNames : (store.lastGood?.world?.players || []);
    chipsEl.innerHTML = names.map((nm) => (
      `<button type="button" class="btn small ${store.followMode && store.followTarget === nm ? 'active' : ''}" data-follow-pick="${esc(nm)}">${esc(nm)}</button>`
    )).join('');
  }
}

function pct(pair) {
  const m = String(pair || '').match(/^(\d+(?:\.\d+)?)\/(\d+(?:\.\d+)?)$/);
  if (!m) return 0;
  const max = Number(m[2]);
  return max > 0 ? Math.max(0, Math.min(100, (Number(m[1]) / max) * 100)) : 0;
}

function luckInfo(val) {
  if (val == null || Number.isNaN(Number(val))) return null;
  const v = Number(val);
  const num = (v >= 0 ? '+' : '') + v.toFixed(2);
  if (v >= 0.07) return { num, label: '🌟 星之果实 · 非常开心', cls: 'ok', tip: '全服共享每日电视运气：大吉，矿井梯子/晶球/宝藏/掉宝率大幅提升，极适合冲头骨山洞' };
  if (v >= 0.02) return { num, label: '✨ 金字塔 · 心情不错', cls: 'ok', tip: '全服共享每日电视运气：小吉，下矿/钓鱼宝箱/砸晶球运气较好' };
  if (v > -0.02) return { num, label: '⚖️ 保持中立', cls: 'muted', tip: '全服共享每日电视运气：平运，正常概率' };
  if (v > -0.07) return { num, label: '🦇 蝙蝠 · 有点不开心', cls: 'warn', tip: '全服共享每日电视运气：小凶，下矿找梯子略慢，适合日常种地或加工' };
  return { num, label: '💀 骷髅 · 非常生气', cls: 'danger', tip: '全服共享每日电视运气：大凶，不建议冲矿，适合整理/社交/加工' };
}

function renderCards(st) {
  if (!st || !st.world) {
    $('cards').innerHTML = '<div class="card"><div class="label">状态</div><div class="value">暂无数据</div></div>';
    $('day-notice').hidden = true;
    $('quests-box').innerHTML = '<span class="muted">暂无数据</span>';
    return;
  }
  const w = st.world;
  const crops = st.crops ? `${st.crops.total} 株` : '—';
  const cropsSub = st.crops ? `待浇 ${st.crops.needWater} · 可收 ${st.crops.ready}` : '';
  const enPct = pct(w.energy);
  const hpPct = pct(w.health);

  const lk = luckInfo(w.luck);
  const luckHtml = lk
    ? `<div class="luck-row"><span class="st-tag ${lk.cls}">${esc(lk.label)} (${esc(lk.num)})</span><span class="help-tip" title="${esc(lk.tip)}">?</span></div>`
    : '<div class="muted small">今日运气 —</div>';

  $('cards').innerHTML = `
    <div class="card">
      <div class="label"><span>现金</span><span id="kpi-spend-th">${store.spendThreshold === 0 ? '全部需批' : '≥' + store.spendThreshold.toLocaleString() + 'g 需批'}</span></div>
      <div class="value gold">${esc(w.money == null ? '—' : w.money.toLocaleString() + 'g')}</div>
      ${luckHtml}
    </div>
    <div class="card">
      <div class="label"><span>体力 / 生命</span><span>${esc(w.energy || '—')}</span></div>
      <div class="bar-wrap">
        <div class="bar-row"><span class="muted">体</span><div class="bar-track"><div class="bar-fill en" style="width:${enPct}%"></div></div></div>
        <div class="bar-row"><span class="muted">血</span><div class="bar-track"><div class="bar-fill hp" style="width:${hpPct}%"></div></div><span>${esc(w.health || '—')}</span></div>
      </div>
    </div>
    <div class="card">
      <div class="label"><span>农田作物</span><span>明天 ${esc(w.tomorrowWeather || '—')}</span></div>
      <div class="value">${esc(crops)}</div>
      <div class="muted small">${esc(cropsSub)}</div>
    </div>
    <div class="card">
      <div class="label"><span>当前位置</span><span>空位 ${esc(st.backpackFree ?? '—')}</span></div>
      <div class="value">${esc(w.locationCn || w.location || '—')}</div>
      <div class="muted small">${w.interfaceOpen ? '界面：' + esc(w.interfaceText || '已打开') : '自由行动中'}</div>
    </div>
  `;

  const notices = [];
  if (st.birthdaysToday && st.birthdaysToday.length) {
    notices.push(`🎂 今日生日：<strong>${esc(st.birthdaysToday.join('、'))}</strong>`);
  }
  if (st.festivalToday) {
    notices.push(`🎉 今日节日：<strong>${esc(st.festivalToday.name)}</strong>（${esc(st.festivalToday.note || '')}）`);
  }
  const nb = $('day-notice');
  nb.hidden = notices.length === 0;
  nb.innerHTML = notices.join('<span>·</span>');

  const qs = st.quests || [];
  if (!qs.length) {
    $('quests-box').innerHTML = '<span class="muted">当前没有进行中的任务</span>';
  } else {
    $('quests-box').innerHTML = `<ul>${qs.slice(0, 6).map((q) => `<li class="${q.done ? 'done' : ''}">${esc(q.text)}</li>`).join('')}</ul>`;
  }
}

const GEAR_FALLBACK_ICON = { boots: '👢', ring: '💍', hat: '🎩' };

function stripGearParens(raw) {
  return String(raw || '')
    .replace(/（[^）]*）/g, '')
    .replace(/\([^)]*\)/g, '')
    .replace(/\[[^\]]*\]/g, '')
    .trim();
}

function parseInvItem(raw) {
  const s = String(raw || '').trim();
  const held = /[（(]手持[）)]/.test(s);
  const waterM = s.match(/[（(]水\s*(\d+)\/(\d+)[）)]/);
  const edibleM = s.match(/\[([^\]]+)\]/);
  let quality = '';
  if (/铱星/.test(s)) quality = 'iridium';
  else if (/金星/.test(s)) quality = 'gold';
  else if (/银星/.test(s)) quality = 'silver';

  let clean = s
    .replace(/[（(]手持[）)]/g, '')
    .replace(/[（(]水\s*\d+\/\d+[）)]/g, '')
    .replace(/[（(]等级\d+[）)]/g, '')
    .replace(/\[[^\]]*\]/g, '')
    .trim();

  let qty = 1;
  const qm = clean.match(/\s+x(\d+)$/i);
  if (qm) {
    qty = Number(qm[1]);
    clean = clean.slice(0, qm.index).trim();
  }
  clean = clean
    .replace(/^(?:铱星|金星|银星)\s*/, '')
    .replace(/\s*(?:铱星|金星|银星)$/, '')
    .trim();

  const hit = window.wikiLookupByName ? window.wikiLookupByName(clean) : null;
  let group = 'misc';
  if (hit && (hit.kind === 'Weapon' || hit.kind === 'Tool')) group = 'tool';
  else if (/(十字镐|镐|斧头|斧|锄头|锄|镰刀|鱼竿|喷壶|挤奶桶|剪刀|淘盘|剑|匕首|锤|棍|弹弓)/.test(clean)) group = 'tool';
  else if (edibleM || /(炸弹|楼梯|鱼饵|咖啡|沙拉|药|传送图腾)/.test(clean)) group = 'supply';

  return {
    raw: s,
    name: clean,
    qty,
    quality,
    held,
    water: waterM ? { cur: Number(waterM[1]), max: Number(waterM[2]) } : null,
    edibleText: edibleM ? edibleM[1] : '',
    group,
    wikiId: hit ? hit.id : null,
    icon: hit ? hit.icon : null,
  };
}

function gearTileHtml(slotLabel, emoji, rawVal) {
  const short = rawVal ? stripGearParens(rawVal) : '未装备';
  const hit = rawVal && window.wikiLookupByName ? window.wikiLookupByName(short) : null;
  const iconHtml = hit && hit.icon && window.wikiSpriteHtml
    ? window.wikiSpriteHtml(hit.icon, 24)
    : `<span class="gear-emoji">${emoji}</span>`;
  const clickAttr = hit ? `data-wiki-item="${esc(hit.id)}" role="button" tabindex="0"` : '';
  return `
    <div class="gear-slot ${hit ? 'clickable' : ''} ${rawVal ? '' : 'empty'}" ${clickAttr} title="${esc(rawVal || '空')}">
      ${iconHtml}
      <div class="gear-slot-txt">
        <span class="muted small">${esc(slotLabel)}</span>
        <strong>${esc(short)}</strong>
      </div>
    </div>`;
}

function invTileHtml(it) {
  const iconHtml = it.icon && window.wikiSpriteHtml
    ? window.wikiSpriteHtml(it.icon, 24)
    : `<span class="inv-fallback">${esc(it.name.slice(0, 1))}</span>`;
  const qPip = it.quality ? `<span class="q-pip ${it.quality}"></span>` : '';
  const qtyBadge = it.qty > 1 ? `<span class="inv-qty">×${it.qty}</span>` : '';
  const waterBar = it.water
    ? `<span class="inv-water"><i style="width:${Math.min(100, Math.round((it.water.cur / Math.max(1, it.water.max)) * 100))}%"></i></span>`
    : '';
  const cls = ['inv-tile', it.held ? 'held' : '', it.wikiId ? 'clickable' : ''].filter(Boolean).join(' ');
  const clickAttr = it.wikiId ? `data-wiki-item="${esc(it.wikiId)}" role="button" tabindex="0"` : '';
  return `
    <div class="${cls}" ${clickAttr} title="${esc(it.raw)}">
      <div class="inv-ico">${iconHtml}${qPip}${qtyBadge}${waterBar}</div>
      <span class="inv-nm">${esc(it.name)}</span>
    </div>`;
}

function renderGear(st) {
  const el = $('gear');
  if (!el) return;
  const inv = ((st && st.inventory) || []).map((x) => parseInvItem(x.name));
  const eq = (st && st.equipment) || {};
  const max = (st && st.backpackMax) || null;
  $('gear-count').textContent = st && st.backpackFree != null
    ? `${inv.length} 样 · 空位 ${st.backpackFree}${max ? '/' + max : ''}`
    : '';

  const rings = eq.rings || [];
  const equipBar = `
    <div class="gear-slots">
      ${gearTileHtml('鞋', GEAR_FALLBACK_ICON.boots, eq.boots)}
      ${gearTileHtml('戒 1', GEAR_FALLBACK_ICON.ring, rings[0])}
      ${gearTileHtml('戒 2', GEAR_FALLBACK_ICON.ring, rings[1])}
      ${gearTileHtml('帽', GEAR_FALLBACK_ICON.hat, eq.hat)}
    </div>`;
  const hintsHtml = (eq.hints || []).length
    ? `<div class="muted small" style="margin:.3rem 0 .5rem">${eq.hints.map(esc).join(' · ')}</div>`
    : '';

  if (!inv.length) {
    el.innerHTML = equipBar + hintsHtml + '<div class="muted">读不到背包内容</div>';
    return;
  }

  const groups = [
    { key: 'tool', label: '工具与武器' },
    { key: 'supply', label: '补给与耗材' },
    { key: 'misc', label: '资源与物品' },
  ];
  const groupsHtml = groups.map((g) => {
    const sub = inv.filter((x) => x.group === g.key);
    if (!sub.length) return '';
    return `
      <div class="inv-group">
        <div class="inv-ghead">${esc(g.label)} <span class="muted">(${sub.length})</span></div>
        <div class="inv-tiles">${sub.map(invTileHtml).join('')}</div>
      </div>`;
  }).join('');

  el.innerHTML = equipBar + hintsHtml + groupsHtml;
}

/* ---------------------------------------------------------------- spend gate */

function renderSpendBadge(count) {
  const b = $('nav-spend-badge');
  b.hidden = !count;
  b.textContent = String(count || 0);
}

async function loadSpend() {
  const el = $('spend-wrap');
  if (!el) return;
  const d = await api('/api/spend');
  if (d.unauthorized) return;
  if (!d.ok) {
    el.innerHTML = `<div class="muted">${esc(d.error || '审批读取失败')}</div>`;
    return;
  }
  const th = d.threshold == null ? 5000 : Number(d.threshold);
  store.spendThreshold = th;
  const thInput = $('spend-threshold-input');
  if (thInput && document.activeElement !== thInput) thInput.value = String(th);
  const kpiTh = $('kpi-spend-th');
  if (kpiTh) kpiTh.textContent = th === 0 ? '全部需批' : `≥${th.toLocaleString()}g 需批`;

  const reqs = d.requests || [];
  const grants = (d.grants || []).filter((g) => (Number(g.amount) || 0) - (Number(g.used) || 0) > 0);
  const denies = d.denies || [];
  renderSpendBadge(reqs.length);
  el.classList.toggle('has-pending', reqs.length > 0);
  el.classList.toggle('is-idle', reqs.length === 0 && grants.length === 0);

  if (reqs.length === 0 && grants.length === 0 && denies.length === 0) {
    el.innerHTML = `
      <div class="spend-compact">
        <strong>花钱审批</strong>
        <span class="muted small">暂无待批${d.day ? ' · ' + esc(d.day) : ''}</span>
        <span class="help-tip" title="单笔 ≥${esc(d.threshold || 5000)}g 需玩家审批，所有玩家均可批">?</span>
      </div>`;
    return;
  }

  const head = `
    <div class="panel-head" style="margin-bottom:${reqs.length ? '.4rem' : '0'}">
      <strong>花钱审批 <span class="muted small">（单笔 ≥${esc(d.threshold || 5000)}g 需玩家审批，所有玩家均可批${d.day ? ' · ' + esc(d.day) : ''}）</span></strong>
      <div class="btn-group">
        ${reqs.length > 1 ? '<button type="button" class="btn small danger" data-spend="dismiss_all">一键清空待审</button>' : ''}
      </div>
    </div>
  `;

  const reqHtml = reqs.length
    ? reqs.map((r) => `
      <div class="spend-row">
        <div class="grow">
          <strong>${esc(r.item)}</strong> <span class="pill" style="color:var(--amber)">${esc(String(r.amount))}g</span>
          <div class="muted small">${esc(r.why || '没写理由')} · ${esc(r.day || '?')} · ${esc(r.id)}</div>
        </div>
        <a class="btn small primary" href="/api/spend/act?action=approve&id=${encodeURIComponent(r.id)}" data-spend="approve" data-id="${esc(r.id)}">批准</a>
        <a class="btn small danger" href="/api/spend/act?action=reject&id=${encodeURIComponent(r.id)}" data-spend="reject" data-id="${esc(r.id)}">拒绝(10天)</a>
        <button type="button" class="btn small ghost" data-spend="dismiss" data-id="${esc(r.id)}">移除</button>
      </div>
    `).join('')
    : '<div class="muted small" style="margin-top:.3rem">暂无待批申请。</div>';

  const grantHtml = grants.length
    ? `<div class="spend-sub"><strong>已批准待执行额度：</strong>${grants.map((g) => {
        const left = (Number(g.amount) || 0) - (Number(g.used) || 0);
        return `<div class="grant-item"><span>${esc(g.item)}（剩余 <strong>${left}g</strong> · ${esc(g.day || '?')} 批）</span><button type="button" class="btn small ghost" data-spend="revoke_grant" data-id="${esc(g.id)}">核销</button></div>`;
      }).join('')}</div>`
    : '';

  const denyHtml = denies.length
    ? `<details class="spend-sub"><summary class="muted" style="cursor:pointer">最近已拒绝（10 日冷却，共 ${denies.length} 条）</summary>${denies.slice(-5).map((dn) => `<div class="muted">${esc(dn.day || '?')} 拒绝：${esc(dn.item)}（${esc(String(dn.amount || 0))}g）</div>`).join('')}</details>`
    : '';

  el.innerHTML = head + reqHtml + grantHtml + denyHtml;
}

async function onSpendClick(ev) {
  const btn = ev.target.closest('[data-spend]');
  if (!btn) return;
  ev.preventDefault();
  const action = btn.dataset.spend;
  const id = btn.dataset.id || '';
  btn.disabled = true;
  const d = await api('/api/spend', { body: { action, id } });
  btn.disabled = false;
  toast(d.message || d.error || (d.ok ? '已处理' : '失败'), d.ok ? 'ok' : 'error');
  await loadSpend();
}

/* ---------------------------------------------------------------- state & thoughts */

function renderBanner(st) {
  const el = $('state-banner');
  el.hidden = st.ok && !st.raw;
  if (!st.ok) el.textContent = st.error || '读取游戏状态失败';
  else if (st.raw) el.textContent = '无法识别游戏状态中的时间行，下方显示原文。';
  $('state-extra').innerHTML = st.ok && st.raw ? `<pre class="log">${esc(st.rawText)}</pre>` : '';
}

async function refreshState(force) {
  const st = await api('/api/state' + (force ? '?force=1' : ''));
  if (st.unauthorized) return;
  if (st.ok && st.world) {
    store.lastGood = st;
    const w = st.world;
    if (window.setWikiLiveWorld) window.setWikiLiveWorld(w);
    if (window.onPlannerLiveWorld) window.onPlannerLiveWorld(w);
    const wk = `${w.year}-${w.season}-${w.day}-${w.time}`;
    const dk = `${w.year}-${w.season}-${w.day}`;
    const timeChanged = Boolean(store.lastWorldKey && store.lastWorldKey !== wk);
    const dayChanged = Boolean(store.lastDayKey && store.lastDayKey !== dk);
    store.lastWorldKey = wk;
    store.lastDayKey = dk;
    if (timeChanged) {
      const dot = $('auto-tick-dot');
      if (dot) {
        dot.classList.add('pulsing');
        setTimeout(() => dot.classList.remove('pulsing'), 1200);
      }
      refreshThoughts();
      loadSpend();
      loadSettings();
      if (window.onWorldTick) window.onWorldTick(st);
    }
    if (dayChanged) {
      loadSl();
      if (window.refreshWikiProgress) window.refreshWikiProgress(true);
    }
    updateTopClock();
  }
  renderTopbar(st);
  renderBanner(st);
  renderCards(store.lastGood);
  renderGear(store.lastGood ?? st);
}

function renderThoughtStream() {
  const box = $('thoughts-stream');
  const f = store.thoughtFilter;
  const list = store.thoughtEvents.filter((e) => f === 'all' || e.kind === f);
  if (!list.length) {
    box.innerHTML = '<div class="muted small">当前筛选下暂无记录</div>';
    return;
  }
  const labels = { thought: '想法', chat: '对话', fail: '失败', action: '动作', info: '信息' };
  box.innerHTML = list.map((e) => `
    <div class="ev ${esc(e.kind)}">
      <span class="ev-tag ${esc(e.kind)}">${esc(labels[e.kind] || e.kind)}</span>
      <div class="ev-body">${e.stamp ? `<span class="ev-stamp">[${esc(e.stamp)}]</span>` : ''}${esc(e.text)}</div>
    </div>
  `).join('');
  box.scrollTop = box.scrollHeight;
}

async function refreshThoughts() {
  const d = await api('/api/thoughts?limit=60');
  if (d.unauthorized) return;
  $('thoughts-file').textContent = d.file || '';
  if (!d.ok) {
    $('thoughts-stream').innerHTML = `<div class="muted">${esc(d.error || '读取失败')}</div>`;
    return;
  }
  store.thoughtEvents = d.events || [];
  renderThoughtStream();
}

async function setAi(on) {
  const d = await api('/api/ai', { body: { on }, timeoutMs: 30000 });
  toast(d.ok ? d.message : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) setTimeout(() => refreshState(true), 2000);
}

async function setMode(mode) {
  if (mode === 'follow') {
    store.followOpen = true;
    const target = ($('follow-target')?.value || store.followTarget || '').trim();
    if (target) {
      await setFollowMode(true, target);
    } else {
      renderModeButtons();
      $('follow-target')?.focus();
      toast('请选择或输入要跟随的玩家名');
    }
    return;
  }
  store.followOpen = false;
  if (store.followMode) {
    await api('/api/settings', { body: { followMode: false } });
    store.followMode = false;
  }
  const d = await api('/api/mode', { body: { mode } });
  toast(d.ok ? d.message : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) refreshState(true);
}

async function setPowerSave(on) {
  const d = await api('/api/powersave', { body: { on } });
  toast(d.ok ? d.message : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) setTimeout(() => refreshState(true), 1500);
}

function renderSettings(d) {
  const s = (d && d.settings) || {};
  const tb = (d && d.tokenBudget) || {};
  const sleepMode = s.sleepMode || 'valley';
  document.querySelectorAll('#sleep-mode-group .seg').forEach((b) => {
    b.classList.toggle('active', b.dataset.sleep === sleepMode);
  });
  const followOn = Boolean(s.followMode);
  store.followMode = followOn;
  store.followTarget = s.followTarget || '';
  const targetInput = $('follow-target');
  if (targetInput && document.activeElement !== targetInput) {
    targetInput.value = s.followTarget || '';
  }
  renderModeButtons();
  const bar = $('token-budget-bar');
  if (!bar) return;
  const usedTok = Number(tb.tokensUsed ?? tb.totalTokens ?? tb.tokens ?? 0);
  const maxTok = Number(s.dailyMaxTokens ?? tb.dailyMaxTokens ?? 0);
  const usedReq = Number(tb.requestsUsed ?? tb.requests ?? 0);
  const maxReq = Number(s.dailyMaxRequests ?? tb.dailyMaxRequests ?? 0);
  const tokPct = maxTok > 0 ? Math.min(100, Math.round((usedTok / maxTok) * 100)) : 0;
  const tokText = maxTok > 0
    ? `${usedTok.toLocaleString()} / ${maxTok.toLocaleString()} tokens (${tokPct}%)`
    : `${usedTok.toLocaleString()} tokens（不限）`;
  const reqText = maxReq > 0 ? `${usedReq} / ${maxReq} 次` : `${usedReq} 次`;
  bar.innerHTML = `
    <div class="budget-meta"><span>${esc(tokText)}</span><span class="muted">${esc(reqText)}</span></div>
    <div class="bar-track"><div class="bar-fill en" style="width:${tokPct}%"></div></div>
  `;
}

async function loadSettings() {
  const d = await api('/api/settings');
  if (d.unauthorized) return;
  if (!d.ok) {
    const bar = $('token-budget-bar');
    if (bar) bar.innerHTML = `<span class="muted small">${esc(d.error || '读取设置失败')}</span>`;
    return;
  }
  renderSettings(d);
}

async function setSleepMode(mode) {
  const d = await api('/api/settings', { body: { sleepMode: mode } });
  const msg = d.ok ? (d.fifoError ? `${d.message}（ALOS 联动跳过：${d.fifoError}）` : d.message) : d.error;
  toast(msg, d.ok ? 'ok' : 'error');
  if (d.ok) loadSettings();
}

async function setFollowMode(on, overrideTarget) {
  const target = (overrideTarget ?? $('follow-target')?.value ?? '').trim();
  if (on && !target) {
    toast('请先选择或输入要跟随的玩家名', 'error');
    $('follow-target')?.focus();
    return;
  }
  const body = { followMode: on };
  if (target) body.followTarget = target;
  const d = await api('/api/settings', { body });
  if (d.ok) {
    store.followMode = on;
    store.followTarget = target;
    store.followOpen = on;
  }
  toast(d.ok ? (on ? `已开启跟屁虫（目标：${target}）` : '已关闭跟屁虫，恢复自由活动') : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) loadSettings();
}

async function saveFollowTarget() {
  return setFollowMode(true);
}

async function onSay(ev) {
  ev.preventDefault();
  const input = $('say-input');
  const text = input.value.trim();
  if (!text) return;
  const d = await api('/api/chat', { body: { text } });
  toast(d.ok ? d.message || '已发到公屏' : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) input.value = '';
}

/* ---------------------------------------------------------------- memory manager */

const MEM_SECTIONS = [
  { key: 'todos', title: '待办事项', hint: '可标为一次性或跨天目标', isTodo: true },
  { key: 'prefs', title: '玩家规矩 / 偏好', hint: '长期生效的规矩' },
  { key: 'notes', title: '注意事项', hint: '跨天提醒（看状态看不出的事）' },
  { key: 'facts', title: '长期事实', hint: '农场设施、工具、动物概况' },
];

function memItemText(item) {
  if (typeof item === 'string') return item;
  if (!item || typeof item !== 'object') return String(item || '');
  const kl = item.kind === 'once' ? '一次性' : '跨天目标';
  const wh = item.game_day || item.date || '';
  const dw = item.done_when ? `（完成条件：${item.done_when}）` : '';
  return `[${kl}${wh ? '·' + wh : ''}] ${item.text || ''}${dw}`;
}

function renderMemoryGrid(structured) {
  const s = structured || {};
  $('mem-grid').innerHTML = MEM_SECTIONS.map((sec) => {
    const items = Array.isArray(s[sec.key]) ? s[sec.key] : [];
    const listHtml = items.length
      ? `<ul class="mem-list">${items.map((it, idx) => `
          <li class="mem-item">
            <span class="mem-item-txt">${esc(memItemText(it))}</span>
            <button type="button" class="btn small ghost" data-mem-del="${sec.key}" data-idx="${idx}">删除</button>
          </li>`).join('')}</ul>`
      : '<div class="muted small">暂无条目</div>';
    const todoExtra = sec.isTodo
      ? `<select data-mem-kind="${sec.key}"><option value="once">一次性</option><option value="goal">跨天目标</option></select>`
      : '';
    return `
      <div class="panel">
        <div class="panel-head"><strong>${esc(sec.title)}</strong><span class="muted small">${esc(sec.hint)}（${items.length}）</span></div>
        ${listHtml}
        <form class="mem-add" data-mem-add="${sec.key}">
          ${todoExtra}
          <input type="text" placeholder="新增一条${esc(sec.title)}…" maxlength="200">
          <button type="submit" class="btn small primary">添加并生效</button>
        </form>
      </div>
    `;
  }).join('');
}

async function loadMemory() {
  const d = await api('/api/memory');
  if (!d.ok) {
    if (!d.unauthorized) toast(d.error, 'error');
    return;
  }
  $('mem-banner').hidden = !d.settingsError;
  $('mem-banner').textContent = d.settingsError || '';
  const st = d.structured || {};
  const meta = [st.day ? `游戏日 ${st.day}` : '', st.updated ? `更新于 ${st.updated}` : ''].filter(Boolean).join(' · ');
  $('mem-last').textContent = meta || (d.lastState ? `· ${d.lastState}` : '');
  renderMemoryGrid(st);

  $('mem-journal').innerHTML = d.journal.length
    ? d.journal.map((e) => `<details class="entry"><summary>${esc(e.ts)}</summary><div>${esc(e.text)}</div></details>`).join('')
    : '<div class="panel muted">暂无日志</div>';
  const extra = d.extraInstructions
    ? `<details class="entry"><summary>extraInstructions 全文（${d.extraInstructions.length} 字）</summary><div>${esc(d.extraInstructions)}</div></details>`
    : '<div class="panel muted">未读取到 extraInstructions</div>';
  const base = d.baseInstructions
    ? `<details class="entry"><summary>固定基础规则（BASE_RULES）</summary><div>${esc(d.baseInstructions)}</div></details>` : '';
  $('mem-extra').innerHTML = base + extra;
}

let memDelConfirm = null;

async function onMemoryClick(ev) {
  const btn = ev.target.closest('[data-mem-del]');
  if (!btn) return;
  const section = btn.dataset.memDel;
  const index = Number(btn.dataset.idx);
  const key = `${section}:${index}`;
  if (memDelConfirm !== key) {
    memDelConfirm = key;
    btn.textContent = '再点确认';
    btn.classList.add('armed');
    setTimeout(() => {
      if (memDelConfirm === key) memDelConfirm = null;
      if (btn.isConnected) {
        btn.textContent = '删除';
        btn.classList.remove('armed');
      }
    }, 5000);
    return;
  }
  memDelConfirm = null;
  btn.disabled = true;
  const d = await api('/api/memory/edit', { body: { action: 'delete', section, index } });
  toast(d.ok ? d.message : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) loadMemory();
}

async function onMemorySubmit(ev) {
  const form = ev.target.closest('[data-mem-add]');
  if (!form) return;
  ev.preventDefault();
  const section = form.dataset.memAdd;
  const input = form.querySelector('input[type="text"]');
  const text = input.value.trim();
  if (!text) return;
  const sel = form.querySelector('select');
  const body = { action: 'add', section, text };
  if (sel) body.kind = sel.value;
  const d = await api('/api/memory/edit', { body });
  toast(d.ok ? d.message : d.error, d.ok ? 'ok' : 'error');
  if (d.ok) {
    input.value = '';
    loadMemory();
  }
}

async function runMemoryCmd(endpoint, btn, idleText) {
  const out = $('summarize-out');
  btn.disabled = true;
  btn.textContent = '执行中…';
  const d = await api(endpoint, { body: {}, timeoutMs: 95000 });
  out.hidden = false;
  out.textContent = [d.ok ? '' : d.error, d.output].filter(Boolean).join('\n') || '（无输出）';
  toast(d.ok ? '记忆整理完成' : d.error, d.ok ? 'ok' : 'error');
  btn.disabled = false;
  btn.textContent = idleText;
  if (d.ok) loadMemory();
}

/* ---------------------------------------------------------------- ops & logs */

function formatChatLine(raw) {
  const m = String(raw || '').match(/^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(?:\s+\[[^\]]+\])?)\s+([^:：]+)\s*[:：]\s*(.+)$/);
  if (!m) return `<div class="chat-line">${esc(raw)}</div>`;
  const [, ts, spk, msg] = m;
  const color = Array.from(spk).reduce((sum, ch) => sum + ch.codePointAt(0), 0) % 2;
  const cls = spk === 'Boss' ? 'spk-boss' : spk ? 'spk-player-' + color : 'spk-other';
  return `<div class="chat-line"><span class="muted small">${esc(ts.slice(11))}</span> <span class="spk ${cls}">${esc(spk)}</span>${esc(msg)}</div>`;
}

async function loadChat() {
  const date = $('chat-date').value || localDate();
  const d = await api('/api/chat?date=' + encodeURIComponent(date));
  const datesEl = $('chat-dates');
  if (datesEl && Array.isArray(d.dates)) {
    datesEl.innerHTML = d.dates.slice(0, 10).map((dt) => (
      `<button type="button" class="btn small ${dt === date ? 'active' : 'ghost'}" data-chat-date="${esc(dt)}">${esc(dt.slice(5))}</button>`
    )).join('');
  }
  const box = $('chat-lines');
  if (!d.ok) {
    box.textContent = d.error || '读取失败';
    return;
  }
  box.innerHTML = d.lines.length ? d.lines.map(formatChatLine).join('') : '<span class="muted">这一天没有聊天记录</span>';
  box.scrollTop = box.scrollHeight;
}

async function loadServiceLog() {
  const names = [
    { id: 'smapi', label: 'SMAPI' },
    { id: 'supervisor', label: 'supervisor' },
    { id: 'secretary', label: 'secretary' },
    { id: 'dashboard', label: 'dashboard' },
  ];
  $('log-tabs').innerHTML = names.map((n) => `<button type="button" class="btn small ${n.id === store.logName ? 'active' : ''}" data-log="${n.id}">${n.label}</button>`).join('');
  const d = await api('/api/logs?name=' + store.logName + '&lines=100');
  const box = $('log-lines');
  box.textContent = d.ok ? (d.lines.join('\n') || '（日志不存在或为空）') : (d.error || '读取失败');
  box.scrollTop = box.scrollHeight;
}

function renderBackups() {
  const el = $('backups');
  if (!el) return;
  const inputEl = $('backup-search');
  if (inputEl) store.backupQuery = inputEl.value;
  const all = store.backups || [];
  const rawQ = (store.backupQuery || '').trim().toLowerCase();
  const norm = (s) => String(s || '').toLowerCase().replace(/[年月日的/.:\-\s]+/g, '');
  const nq = norm(rawQ);
  const list = rawQ
    ? all.filter((b) => {
      const hay = `${b.file} ${b.mtime || ''}`.toLowerCase();
      return hay.includes(rawQ) || (nq && norm(hay).includes(nq));
    })
    : all;
  const cntEl = $('backup-count');
  if (cntEl) cntEl.textContent = all.length ? (rawQ ? `匹配 ${list.length} / 共 ${all.length} 份` : `共 ${all.length} 份`) : '';
  if (!list.length) {
    el.innerHTML = `<div class="muted small">${all.length ? '没有匹配的备份' : '暂无备份'}</div>`;
    return;
  }
  el.innerHTML = list.map((b, i) => {
    const isLatest = !rawQ && i === 0;
    const url = '/api/backup/download?file=' + encodeURIComponent(b.file);
    return `<div class="backup-row">
      <div class="backup-info">
        <div class="backup-name">📦 <span>${esc(b.file)}</span>${isLatest ? ' <span class="sl-tag">最新</span>' : ''}</div>
        <div class="muted small">${fmtBytes(b.bytes)} · ${esc(b.mtime)}</div>
      </div>
      <a class="btn small ghost backup-dl admin-only" href="${url}" download="${esc(b.file)}">⬇ 下载</a>
    </div>`;
  }).join('');
}

async function loadBackups() {
  const d = await api('/api/backups');
  if (Array.isArray(d.saves)) store.saves = d.saves;
  if (!d.ok) {
    store.backups = [];
    const el = $('backups');
    if (el) el.innerHTML = `<div class="muted small">${esc(d.error || '读取失败')}</div>`;
    return;
  }
  store.backups = d.backups || [];
  renderBackups();
}

function loadLogs() {
  if (!$('chat-date').value) $('chat-date').value = localDate();
  loadChat();
  loadServiceLog();
  loadBackups();
}

function renderHistory() {
  $('console-history').textContent = store.history.length
    ? store.history.map((h) => {
      const head = `> ${h.cmd}\n  ${h.ok ? '✓ 已发送' : '✗ ' + h.error}`;
      const reply = Array.isArray(h.reply) && h.reply.length
        ? '\n' + h.reply.map((ln) => `    ${ln}`).join('\n')
        : '';
      return head + reply;
    }).join('\n')
    : '暂无历史（↑ ↓ 可调出之前的命令）';
  $('console-history').scrollTop = $('console-history').scrollHeight;
}

async function sendConsole(cmd) {
  const d = await api('/api/console', { body: { cmd } });
  const reply = Array.isArray(d.reply) ? d.reply : [];
  store.history.push({ cmd, ok: d.ok, error: d.error, reply });
  store.historyPos = store.history.length;
  renderHistory();
  if (d.ok && reply.some((l) => /WARN|ERROR|Invalid|Failed|doesn't seem to exist/i.test(l))) {
    toast('命令已发送，但游戏返回了警告/错误，请看控制台回显', 'error');
  } else {
    toast(d.ok ? '已发送：' + cmd : d.error, d.ok ? 'ok' : 'error');
  }
  return d;
}

async function reloadDay(btn) {
  if (btn.dataset.armed !== '1') {
    const orig = btn.dataset.origLabel || btn.textContent;
    btn.dataset.origLabel = orig;
    btn.dataset.armed = '1';
    btn.textContent = '再点一次确认重开（丢弃今日进度）';
    btn.classList.add('armed');
    clearTimeout(btn._armTimer);
    btn._armTimer = setTimeout(() => {
      btn.dataset.armed = '';
      btn.textContent = orig;
      btn.classList.remove('armed');
    }, 6000);
    return;
  }
  clearTimeout(btn._armTimer);
  const orig = btn.dataset.origLabel || '重开当天（回早上6点）';
  btn.dataset.armed = '';
  btn.textContent = '正在重开…';
  btn.classList.remove('armed');
  btn.disabled = true;
  try {
    const save = store.saves[0] || '';
    const d = await api('/api/reload', { body: { save }, timeoutMs: 25000 });
    store.history.push({
      cmd: `重开当天 (${d.save || save || '默认存档'})`,
      ok: d.ok,
      error: d.error,
      reply: Array.isArray(d.reply) ? d.reply : [],
    });
    store.historyPos = store.history.length;
    renderHistory();
    toast(d.ok ? (d.message || '已触发重开当天') : (d.error || '重开失败'), d.ok ? 'ok' : 'error');
    if (d.ok) {
      setTimeout(() => {
        refreshState(true);
        loadSl();
        loadServiceLog();
      }, 12000);
    }
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
}

function renderSl(data) {
  const curEl = $('sl-cur-day');
  if (curEl) {
    curEl.textContent = data && data.saveDay ? `（磁盘主档：${data.saveDay}）` : '';
  }
  const el = $('sl-list');
  if (!el) return;
  const slots = (data && data.slots) || [];
  if (!slots.length) {
    el.innerHTML = '<span class="muted small">暂无 SL 存档点；下矿或干大事前点「存 SL 档」即可留档。</span>';
    return;
  }
  el.innerHTML = slots.map((s) => {
    const tagCls = s.auto ? 'sl-tag auto' : 'sl-tag';
    const tagText = s.auto ? '保底' : (s.gameDay || '手动');
    const title = s.note || (s.gameDay ? `${s.gameDay} 存档点` : s.id);
    const sub = [s.auto && s.gameDay ? s.gameDay : '', s.createdAt, s.bytes ? fmtBytes(s.bytes) : ''].filter(Boolean).join(' · ');
    return `
      <div class="sl-row${s.auto ? ' auto' : ''}">
        <div class="sl-meta">
          <div class="sl-title"><span class="${tagCls}">${esc(tagText)}</span><strong>${esc(title)}</strong></div>
          <div class="muted small">${esc(sub)}</div>
        </div>
        <div class="sl-actions">
          <button type="button" class="btn small" data-sl-load="${esc(s.id)}">读档</button>
          <button type="button" class="btn small ghost" data-sl-del="${esc(s.id)}">删除</button>
        </div>
      </div>`;
  }).join('');
}

async function loadSl() {
  const d = await api('/api/sl');
  if (!d.ok) {
    const el = $('sl-list');
    if (el) el.innerHTML = `<span class="muted small">${esc(d.error || 'SL 列表读取失败')}</span>`;
    return;
  }
  if (d.save && !store.saves.length) store.saves = [d.save];
  renderSl(d);
}

async function onSlSave(ev) {
  ev.preventDefault();
  const btn = $('btn-sl-save');
  const input = $('sl-note-input');
  const note = (input ? input.value : '').trim();
  if (btn) btn.disabled = true;
  try {
    const d = await api('/api/sl/save', { body: { save: store.saves[0] || '', note }, timeoutMs: 25000 });
    if (!d.ok) {
      toast(d.error || '保存 SL 档失败', 'error');
      return;
    }
    if (input) input.value = '';
    renderSl({ saveDay: (d.slot && d.slot.gameDay) || '', slots: d.slots || [] });
    toast(d.message || '已保存 SL 档');
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function onSlAction(ev) {
  const loadBtn = ev.target.closest('[data-sl-load]');
  const delBtn = ev.target.closest('[data-sl-del]');
  const btn = loadBtn || delBtn;
  if (!btn) return;

  if (btn.dataset.armed !== '1') {
    const orig = btn.dataset.origLabel || btn.textContent;
    btn.dataset.origLabel = orig;
    btn.dataset.armed = '1';
    btn.textContent = loadBtn ? '确认读档？' : '确认删除？';
    btn.classList.add('armed');
    clearTimeout(btn._armTimer);
    btn._armTimer = setTimeout(() => {
      btn.dataset.armed = '';
      btn.textContent = orig;
      btn.classList.remove('armed');
    }, loadBtn ? 6000 : 5000);
    return;
  }

  clearTimeout(btn._armTimer);
  const orig = btn.dataset.origLabel || (loadBtn ? '读档' : '删除');
  btn.dataset.armed = '';
  btn.classList.remove('armed');
  btn.disabled = true;
  btn.textContent = loadBtn ? '读档中…' : '删除中…';

  try {
    if (loadBtn) {
      const id = loadBtn.dataset.slLoad;
      const d = await api('/api/sl/load', { body: { id }, timeoutMs: 30000 });
      store.history.push({
        cmd: `SL 读档 (${id})`,
        ok: d.ok,
        error: d.error,
        reply: Array.isArray(d.reply) ? d.reply : [],
      });
      store.historyPos = store.history.length;
      renderHistory();
      if (!d.ok) {
        toast(d.error || 'SL 读档失败', 'error');
        return;
      }
      renderSl({ saveDay: (d.slot && d.slot.gameDay) || '', slots: d.slots || [] });
      toast(d.message || '已切回存档点');
      setTimeout(() => {
        refreshState(true);
        loadSl();
        loadServiceLog();
      }, 10000);
    } else {
      const id = delBtn.dataset.slDel;
      const d = await api('/api/sl/delete', { body: { id } });
      if (!d.ok) {
        toast(d.error || '删除失败', 'error');
        return;
      }
      renderSl({ slots: d.slots || [] });
      toast(d.message || '已删除');
    }
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
}

async function onConsoleSubmit(ev) {
  ev.preventDefault();
  const input = $('console-input');
  const cmd = input.value.trim();
  if (!cmd) return;
  const d = await sendConsole(cmd);
  if (d.ok) input.value = '';
}

function onConsoleKey(ev) {
  if (ev.key !== 'ArrowUp' && ev.key !== 'ArrowDown') return;
  const cmds = store.history.map((h) => h.cmd);
  if (!cmds.length) return;
  ev.preventDefault();
  const step = ev.key === 'ArrowUp' ? -1 : 1;
  store.historyPos = Math.max(0, Math.min(cmds.length, store.historyPos + step));
  ev.target.value = cmds[store.historyPos] || '';
}

function bindPresetList(containerId, list) {
  const el = $(containerId);
  el.innerHTML = list.map((p, i) => `<button type="button" class="btn small" data-idx="${i}">${esc(p.label)}</button>`).join('');
  el.addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-idx]');
    if (!b) return;
    const p = list[Number(b.dataset.idx)];
    if (p.reload) return reloadDay(b);
    if (p.fillSave) {
      $('console-input').value = 'ServerCMD.load_save ' + (store.saves[0] || 'MyFarm_123456789');
      $('console-input').focus();
      toast('已填入当前存档名（重载当前存档用；不能填 .tgz 备份压缩包）');
    } else if (p.fill) {
      $('console-input').value = p.cmd;
      $('console-input').focus();
      toast('请补全存档名后点发送（例如 ServerCMD.load_save MyFarm_123456789）');
    } else {
      sendConsole(p.cmd);
    }
  });
}

/* ---------------------------------------------------------------- wiring */

function bind() {
  $('login-form').addEventListener('submit', onLogin);
  $('btn-guest-login')?.addEventListener('click', onGuestLogin);
  $('btn-logout').addEventListener('click', onLogout);
  $('btn-logout-mobile')?.addEventListener('click', onLogout);
  $('btn-switch-admin')?.addEventListener('click', onLogout);
  const toggleTheme = () => {
    const cur = document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light';
    applyTheme(cur === 'dark' ? 'light' : 'dark');
  };
  $('btn-theme')?.addEventListener('click', toggleTheme);
  $('btn-theme-mobile')?.addEventListener('click', toggleTheme);
  $('btn-sidebar-toggle')?.addEventListener('click', () => {
    const app = $('app');
    applySidebar(!(app && app.classList.contains('sidebar-collapsed')));
  });
  document.querySelector('.tabs').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-tab]');
    if (b) activateTab(b.dataset.tab);
  });
  $('btn-ai-start').addEventListener('click', () => setAi(true));
  $('btn-ai-stop').addEventListener('click', () => setAi(false));
  $('mode-group').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-mode]');
    if (b) setMode(b.dataset.mode);
  });
  $('ps-group').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-ps]');
    if (b) setPowerSave(b.dataset.ps === 'on');
  });
  $('sleep-mode-group').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-sleep]');
    if (b) setSleepMode(b.dataset.sleep);
  });
  $('follow-chips').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-follow-pick]');
    if (!b) return;
    const nm = b.dataset.followPick;
    $('follow-target').value = nm;
    setFollowMode(true, nm);
  });
  $('btn-follow-save').addEventListener('click', saveFollowTarget);
  $('btn-quick-reload').addEventListener('click', (ev) => reloadDay(ev.currentTarget));
  $('sl-save-form').addEventListener('submit', onSlSave);
  $('sl-list').addEventListener('click', onSlAction);
  $('btn-refresh').addEventListener('click', loadSettings);
  $('btn-global-refresh').addEventListener('click', () => refreshAll(true));
  $('gear').addEventListener('click', (ev) => {
    const el = ev.target.closest('[data-wiki-item]');
    if (el && window.openWikiDetail) window.openWikiDetail('item', el.dataset.wikiItem);
  });
  $('say-form').addEventListener('submit', onSay);
  $('btn-spend-threshold')?.addEventListener('click', async () => {
    const val = Number($('spend-threshold-input')?.value);
    if (!Number.isFinite(val) || val < 0) return toast('请输入 ≥ 0 的整数金额', 'error');
    const r = await api('/api/spend', { body: { action: 'set_threshold', threshold: Math.round(val) } });
    if (!r.ok) return toast(r.error || '保存门槛失败', 'error');
    toast(r.message || '已保存门槛', 'ok');
    loadSpend();
  });
  $('spend-wrap').addEventListener('click', onSpendClick);
  $('thought-filters').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-tfilter]');
    if (!b) return;
    store.thoughtFilter = b.dataset.tfilter;
    document.querySelectorAll('#thought-filters button').forEach((x) => x.classList.toggle('active', x === b));
    renderThoughtStream();
  });

  $('mem-grid').addEventListener('click', onMemoryClick);
  $('mem-grid').addEventListener('submit', onMemorySubmit);
  $('btn-summarize').addEventListener('click', () => runMemoryCmd('/api/memory/summarize', $('btn-summarize'), '立即总结记忆'));
  $('btn-weekly').addEventListener('click', () => runMemoryCmd('/api/memory/weekly', $('btn-weekly'), '每周大整理'));
  $('btn-mem-refresh').addEventListener('click', loadMemory);

  $('chat-form').addEventListener('submit', (ev) => { ev.preventDefault(); loadChat(); });
  $('chat-date')?.addEventListener('change', loadChat);
  $('chat-dates')?.addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-chat-date]');
    if (!b) return;
    $('chat-date').value = b.dataset.chatDate;
    loadChat();
  });
  $('log-tabs').addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-log]');
    if (b) { store.logName = b.dataset.log; loadServiceLog(); }
  });
  const onBackupSearch = (ev) => {
    store.backupQuery = ev.target.value;
    renderBackups();
  };
  $('backup-search')?.addEventListener('input', onBackupSearch);
  $('backup-search')?.addEventListener('change', onBackupSearch);
  $('backup-search')?.addEventListener('search', onBackupSearch);
  $('console-form').addEventListener('submit', onConsoleSubmit);
  $('console-input').addEventListener('keydown', onConsoleKey);
  bindPresetList('presets-safe', PRESETS_SAFE);
  bindPresetList('presets-danger', PRESETS_DANGER);
  document.addEventListener('visibilitychange', onVisibility);
}

function initInstantTooltips() {
  const tipEl = document.createElement('div');
  tipEl.id = 'sdv-tooltip';
  tipEl.className = 'sdv-tooltip';
  tipEl.hidden = true;
  document.body.appendChild(tipEl);

  let curEl = null;
  let timer = null;
  const hide = () => {
    clearTimeout(timer);
    timer = null;
    curEl = null;
    tipEl.hidden = true;
  };
  const place = (ev) => {
    const pad = 12;
    const rect = tipEl.getBoundingClientRect();
    let x = ev.clientX + 14;
    let y = ev.clientY + 16;
    if (x + rect.width + pad > window.innerWidth) x = Math.max(pad, ev.clientX - rect.width - 10);
    if (y + rect.height + pad > window.innerHeight) y = Math.max(pad, ev.clientY - rect.height - 10);
    tipEl.style.left = `${x}px`;
    tipEl.style.top = `${y}px`;
  };
  document.addEventListener('pointerover', (ev) => {
    const el = ev.target?.closest?.('[data-tip], [title]');
    if (!el) return;
    if (el.hasAttribute('title')) {
      const t = el.getAttribute('title');
      if (t) el.setAttribute('data-tip', t);
      el.removeAttribute('title');
    }
    const text = el.getAttribute('data-tip');
    if (!text) return;
    if (curEl === el) return;
    hide();
    curEl = el;
    const sx = ev.clientX;
    const sy = ev.clientY;
    timer = setTimeout(() => {
      if (curEl !== el || !document.contains(el)) return;
      tipEl.textContent = el.getAttribute('data-tip') || '';
      tipEl.hidden = false;
      place({ clientX: sx, clientY: sy });
    }, 120);
  }, { passive: true });
  document.addEventListener('pointerout', (ev) => {
    if (curEl && (!ev.relatedTarget || !curEl.contains(ev.relatedTarget))) hide();
  }, { passive: true });
  window.addEventListener('pointerdown', hide, { passive: true });
  window.addEventListener('scroll', hide, { capture: true, passive: true });
  window.addEventListener('wheel', hide, { passive: true });
  window.addEventListener('dragstart', hide, { passive: true });
}

async function init() {
  let savedTheme = 'light';
  let savedSb = false;
  try {
    savedTheme = localStorage.getItem('sdv_theme') || 'light';
    savedSb = localStorage.getItem('sdv_sidebar') === '1';
  } catch {}
  applyTheme(savedTheme);
  applySidebar(savedSb);
  initInstantTooltips();
  bind();
  const h = await api('/api/health');
  if (h.ok) {
    if (Array.isArray(h.saves)) store.saves = h.saves;
    applyRole(h.role);
    showApp();
    const q = new URLSearchParams(location.search);
    const spent = q.get('spend');
    if (spent) {
      toast(spent, 'ok');
      history.replaceState({}, '', '/');
      await loadSpend();
    }
  } else if (!h.unauthorized) {
    showLogin();
    $('login-error').textContent = h.error;
    $('login-error').hidden = false;
  }
}

window.onWikiReady = (names) => {
  if (Array.isArray(names) && names.length) store.playerNames = names;
  renderModeButtons();
  if (store.lastGood) renderGear(store.lastGood);
};

init();
