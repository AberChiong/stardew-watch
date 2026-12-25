(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const BIND_KEY = 'sdv_bound_player_v1';
  const SEASONS = ['春', '夏', '秋', '冬'];
  const SEASON_EN_KEY = { '春': 'spring', '夏': 'summer', '秋': 'fall', '冬': 'winter' };
  const WEEKDAY_MAP = { Mon: 'Mon', Tue: 'Tue', Wed: 'Wed', Thu: 'Thu', Fri: 'Fri', Sat: 'Sat', Sun: 'Sun' };

  const FISH_LOC_CN = {
    'Ocean': '海洋',
    'Mountain Lake': '深山湖',
    'Town River': '城镇河流',
    'Forest River': '煤矿森林河流',
    'Forest Pond': '森林池塘',
    'Forest Waterfalls': '森林瀑布',
    'Forest Farm': '森林农场',
    'Secret Woods': '秘密森林',
    'Desert': '沙漠',
    'Sewers': '下水道',
    'The Sewers': '下水道',
    'Mutant Bug Lair': '突变虫穴',
    "Witch's Swamp": '女巫沼泽',
    'Volcano Caldera': '火山口',
    'Ginger Island Oceans': '姜岛海洋',
    'Ginger Island Rivers': '姜岛河流',
    'Pirate Cove (Ginger Island)': '姜岛海盗湾',
    'Night Market (submarine)': '夜市潜水艇',
    'Mines (Floor 20)': '矿井 20 层',
    'Mines (Floor 60)': '矿井 60 层',
    'Mines (Floor 100)': '矿井 100 层',
    'Mines (Floors 20 & 60)': '矿井 20/60 层',
    'Freshwater': '淡水',
    'Ghost Drops': '幽灵掉落',
  };

  const SUBTABS = [
    { id: 'progress', label: '收集总览' },
    { id: 'skills', label: '技能与精通' },
    { id: 'calendar', label: '日历与节日' },
    { id: 'villagers', label: '村民攻略' },
    { id: 'buildings', label: '建筑百科' },
    { id: 'shops', label: '商店图鉴' },
    { id: 'cooking', label: '料理百科' },
    { id: 'crafting', label: '制造图鉴' },
    { id: 'equipment', label: '装备百科' },
    { id: 'crops', label: '作物' },
    { id: 'fish', label: '钓鱼' },
    { id: 'artisan', label: '工匠与畜产' },
    { id: 'museum', label: '矿石与古物' },
  ];

  const BUFF_OPTS = ['全部', '运气', '速度', '采矿', '钓鱼', '耕种', '采集', '攻击', '防御', '最大体力', '磁力范围', '无Buff'];

  const ws = {
    data: null,
    progress: null,
    calendar: null,
    loading: null,
    liveWorld: null,
    subtab: 'progress',
    boundUid: localStorage.getItem(BIND_KEY) || '',
    missingCat: 'shippable',
    calSeason: null,
    calSelectedDay: null,
    vilQuery: '',
    vilFilter: 'all',
    bldFilter: 'all',
    shopId: 'SeedShop',
    shopQuery: '',
    shopSearchAll: false,
    cookStatus: 'all',
    cookBuff: '全部',
    cookVerdict: 'all',
    cookSort: 'default',
    cookQuery: '',
    craftStatus: 'all',
    craftQuery: '',
    equipKind: 'all',
    equipQuery: '',
    cropSeason: 'all',
    cropOnlyMissing: false,
    cropQuery: '',
    fishSeason: 'all',
    fishOnlyMissing: false,
    fishQuery: '',
    artMode: 'artisan',
    artQuery: '',
    musFilter: 'all',
    musQuery: '',
    schedMode: 'live',
    composing: false,
    drawerStack: [],
  };

  function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, (c) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  async function wApi(path) {
    const res = await fetch(path, { credentials: 'same-origin' });
    if (res.status === 401) return { ok: false, unauthorized: true };
    return res.json();
  }

  function spriteHtml(icon, sizePx = 28) {
    if (!icon || !ws.data || !ws.data.sprites) return '';
    const [sheet, idx] = icon;
    const sp = ws.data.sprites[sheet];
    if (!sp || idx == null) return '';
    const col = idx % sp.cols;
    const row = Math.floor(idx / sp.cols);
    const scale = sizePx / Math.max(sp.tileW, sp.tileH);
    const w = Math.round(sp.tileW * scale);
    const h = Math.round(sp.tileH * scale);
    const bgW = Math.round(sp.sheetW * scale);
    const bgH = Math.round(sp.sheetH * scale);
    const x = -Math.round(col * sp.tileW * scale);
    const y = -Math.round(row * sp.tileH * scale);
    return `<span class="ico" style="width:${w}px;height:${h}px;background-image:url('${sp.url}');background-size:${bgW}px ${bgH}px;background-position:${x}px ${y}px"></span>`;
  }

  function getBoundPlayer() {
    const players = (ws.progress && ws.progress.players) || [];
    if (!players.length) return null;
    let p = players.find((x) => x.uid === ws.boundUid || x.name === ws.boundUid);
    if (!p) {
      p = players.find((x) => !x.isHost) || players[0];
      if (p) {
        ws.boundUid = p.uid || p.name;
        localStorage.setItem(BIND_KEY, ws.boundUid);
      }
    }
    return p;
  }

  function itemName(id) {
    if (!id) return '未知';
    if (id.startsWith('cat:')) {
      const c = ws.data?.categories?.[id.slice(4)];
      return c ? c.name : id;
    }
    return ws.data?.items?.[id]?.name || id;
  }

  function itemChipHtml(id, qty, iconSize = 22) {
    if (!id) return '';
    if (id.startsWith('cat:')) {
      const nm = itemName(id);
      return `<button type="button" class="wiki-chip cat" data-open-kind="category" data-open-id="${esc(id)}">📦 ${esc(nm)}${qty > 1 ? ` ×${qty}` : ''}</button>`;
    }
    const it = ws.data?.items?.[id];
    if (!it) return `<span class="wiki-chip muted">${esc(id)}${qty > 1 ? ` ×${qty}` : ''}</span>`;
    return `<button type="button" class="wiki-chip" data-open-kind="item" data-open-id="${esc(id)}">${spriteHtml(it.icon, iconSize)}<span>${esc(it.name)}</span>${qty > 1 ? `<span class="chip-qty">×${qty}</span>` : ''}</button>`;
  }

  function ratioBadgesHtml(ed) {
    if (!ed) return '';
    const base = ws.data?.saladBaseline || { goldPerEnergy: 0.97, goldPerHealth: 2.2 };
    const eCls = ed.goldPerEnergy <= base.goldPerEnergy ? 'eat' : 'sell';
    const hCls = ed.goldPerHealth <= base.goldPerHealth ? 'eat' : 'sell';
    return `
      <div class="eat-cell">
        <span class="verdict-pill ${ed.eatVerdict}">${ed.eatVerdict === 'eat' ? '宜吃' : '宜卖'}</span>
        <span class="eat-metrics"><span class="${eCls}">${ed.goldPerEnergy}</span>/<span class="${hCls}">${ed.goldPerHealth}</span></span>
      </div>`;
  }

  function saladTipHtml() {
    const base = ws.data?.saladBaseline || { price: 110, energy: 113, health: 50, goldPerEnergy: 0.97, goldPerHealth: 2.2 };
    return `<span class="help-tip" title="以沙拉(${base.price}g/+${base.energy}体/+${base.health}血)为基准：体比=${base.goldPerEnergy}，血比=${base.goldPerHealth}；≤基准宜吃，否则宜卖">?</span>`;
  }

  function schedKeyCn(k) {
    const map = {
      live: '按当前时间自动匹配',
      default: '日常',
      rain: '雨天',
      rain2: '雨天 (备用)',
      GreenRain: '绿雨天',
      spring: '春季', summer: '夏季', fall: '秋季', winter: '冬季',
      Mon: '周一', Tue: '周二', Wed: '周三', Thu: '周四', Fri: '周五', Sat: '周六', Sun: '周日',
    };
    if (map[k]) return map[k];
    const m = String(k || '').match(/^(spring|summer|fall|winter)_(.+)$/);
    if (m) {
      const s = map[m[1]] || m[1];
      const rest = map[m[2]] || (/^\d+$/.test(m[2]) ? `${m[2]}日` : m[2]);
      return `${s}${rest}`;
    }
    return k;
  }

  function buffsHtml(buffs) {
    if (!buffs || !buffs.length) return '';
    return buffs.map((b) => {
      const effs = b.effects.map((e) => `${e.label}${e.value > 0 ? '+' + e.value : e.value}`).join(' · ');
      return `<span class="buff-pill">${esc(effs)} (${esc(b.durationText)})</span>`;
    }).join(' ');
  }

  function parseGameClock(clockStr) {
    const m = String(clockStr || '').match(/^(\d{1,2}):(\d{2})$/);
    if (!m) return 610;
    return Number(m[1]) * 100 + Number(m[2]);
  }

  function resolveVillagerSchedule(v, world, modeOverride) {
    const scheds = (v && v.schedules) || {};
    const keys = Object.keys(scheds);
    if (!keys.length) return { key: '未知', steps: [], current: null };

    const seasonCn = world?.season || '秋';
    const seasonEn = SEASON_EN_KEY[seasonCn] || 'spring';
    const day = Number(world?.day || 1);
    const wd = WEEKDAY_MAP[world?.weekday] || 'Mon';
    const isRain = /雨/.test(world?.weather || '');
    const nowT = parseGameClock(world?.time || '06:10');

    let candKeys = [];
    if (modeOverride && modeOverride !== 'live') {
      candKeys = [modeOverride, `${seasonEn}_${modeOverride}`, 'default'];
    } else {
      if (isRain) candKeys.push('rain', 'rain2');
      candKeys.push(`${seasonEn}_${day}`, `${seasonEn}_${wd}`, wd, seasonEn, 'spring', 'default');
    }

    let pickedKey = candKeys.find((k) => scheds[k]) || keys[0];
    let steps = scheds[pickedKey];
    const visited = new Set([pickedKey]);
    while (steps && !Array.isArray(steps) && steps.goto) {
      const gk = steps.goto;
      if (visited.has(gk) || !scheds[gk]) break;
      visited.add(gk);
      pickedKey = gk;
      steps = scheds[gk];
    }
    if (!Array.isArray(steps)) steps = [];

    let current = steps[0] || null;
    for (const st of steps) {
      if (st.t != null && st.t <= nowT) current = st;
    }
    return { key: pickedKey, steps, current };
  }

  /* ---------------------------------------------------------------- data loading */

  async function ensureLoaded(forceProgress = false) {
    if (ws.loading && !forceProgress) return ws.loading;
    ws.loading = (async () => {
      const reqs = [];
      if (!ws.data) reqs.push(wApi('/api/wiki').then((d) => { if (d.ok) ws.data = d; }));
      if (!ws.progress || forceProgress) {
        reqs.push(wApi('/api/progress' + (forceProgress ? '?force=1' : '')).then((d) => { if (d.ok) ws.progress = d; }));
      }
      if (!ws.calendar) {
        reqs.push(wApi('/api/calendar').then((d) => { if (d.ok) ws.calendar = d; }));
      }
      await Promise.all(reqs);
      syncPlayerSelect();
      const playerNames = ((ws.progress && ws.progress.players) || []).filter((p) => !p.isHost).map((p) => p.name);
      if (window.onWikiReady) window.onWikiReady(playerNames);
    })();
    try {
      await ws.loading;
    } finally {
      ws.loading = null;
    }
  }

  function syncPlayerSelect() {
    const sel = $('wiki-player-select');
    const dayEl = $('wiki-save-day');
    if (dayEl && ws.progress) {
      dayEl.textContent = ws.progress.gameDay ? `存档：${ws.progress.gameDay}` : '存档已读取';
    }
    if (!sel || !ws.progress) return;
    const players = ws.progress.players || [];
    const cur = getBoundPlayer();
    sel.innerHTML = players.map((p) => (
      `<option value="${esc(p.uid || p.name)}">${esc(p.name)}${p.isHost ? ' (AI 房主)' : ''}</option>`
    )).join('');
    if (cur) sel.value = cur.uid || cur.name;
  }

  /* ---------------------------------------------------------------- subtab renderers */

  function renderSubtabs() {
    const el = $('wiki-subtabs');
    if (!el) return;
    el.innerHTML = SUBTABS.map((t) => (
      `<button type="button" class="subtab ${t.id === ws.subtab ? 'active' : ''}" data-subtab="${t.id}">${esc(t.label)}</button>`
    )).join('');
  }

  function renderProgressTab() {
    const p = getBoundPlayer();
    const cols = ws.data?.collections || {};
    const musDonated = new Set((ws.progress && ws.progress.museumDonated) || []);
    if (!p) return '<div class="panel muted">未读取到存档角色数据</div>';

    const shipSet = new Set(p.basicShipped || []);
    const fishSet = new Set(Object.keys(p.fishCaught || {}));
    const cookedSet = new Set(Object.keys(p.recipesCooked || {}));
    const cookLearned = new Set(p.cookingRecipes || []);
    const craftDone = new Set(Object.entries(p.craftingRecipes || {}).filter(([, c]) => c > 0).map(([k]) => k));

    const shipMissing = (cols.shippable || []).filter((id) => !shipSet.has(id));
    const fishMissing = (cols.fish || []).filter((id) => !fishSet.has(id));
    const cookMissing = (cols.cooking || []).filter((c) => !cookedSet.has(c.itemId));
    const craftMissing = (cols.crafting || []).filter((c) => !craftDone.has(c.recipeKey));
    const musMissing = (cols.museum || []).filter((id) => !musDonated.has(id));

    const cards = [
      { key: 'shippable', tab: 'crops', title: '全出货', done: (cols.shippable || []).length - shipMissing.length, total: (cols.shippable || []).length },
      { key: 'fish', tab: 'fish', title: '全钓鱼', done: (cols.fish || []).length - fishMissing.length, total: (cols.fish || []).length },
      { key: 'cooking', tab: 'cooking', title: '全料理', done: (cols.cooking || []).length - cookMissing.length, total: (cols.cooking || []).length, extra: `已学配方 ${cookLearned.size}` },
      { key: 'crafting', tab: 'crafting', title: '全制造', done: (cols.crafting || []).length - craftMissing.length, total: (cols.crafting || []).length },
      { key: 'museum', tab: 'museum', title: '博物馆捐赠 (农场共享)', done: (cols.museum || []).length - musMissing.length, total: (cols.museum || []).length },
    ];

    const vList = ws.data?.villagers || [];
    const fr = p.friendship || {};
    const maxed = vList.filter((v) => ((fr[v.id]?.hearts) || 0) >= 8).length;

    const cardsHtml = cards.map((c) => {
      const pct = c.total > 0 ? Math.round((c.done / c.total) * 100) : 0;
      return `
        <div class="prog-card ${ws.missingCat === c.key ? 'active' : ''}" data-miss-cat="${c.key}">
          <div class="prog-head"><strong>${esc(c.title)}</strong><span>${c.done}/${c.total} (${pct}%)</span></div>
          <div class="bar-track"><div class="bar-fill en" style="width:${pct}%"></div></div>
          <div class="prog-foot muted small">还差 ${c.total - c.done} 项${c.extra ? ' · ' + esc(c.extra) : ''}</div>
        </div>`;
    }).join('') + `
      <div class="prog-card" data-jump-tab="villagers">
        <div class="prog-head"><strong>村民好感 (≥8心)</strong><span>${maxed}/${vList.length}</span></div>
        <div class="bar-track"><div class="bar-fill en" style="width:${Math.round((maxed / Math.max(1, vList.length)) * 100)}%"></div></div>
        <div class="prog-foot muted small">点击查看全部村民日程与礼物</div>
      </div>`;

    const missingMap = {
      shippable: { label: '缺失出货物品', ids: shipMissing, jump: 'crops' },
      fish: { label: '尚未钓到的鱼', ids: fishMissing, jump: 'fish' },
      cooking: { label: '尚未烹饪的料理', ids: cookMissing.map((c) => c.itemId), jump: 'cooking' },
      crafting: { label: '尚未制作过的配方', ids: craftMissing.map((c) => c.itemId), jump: 'crafting' },
      museum: { label: '博物馆还差这几件', ids: musMissing, jump: 'museum' },
    };
    const curMiss = missingMap[ws.missingCat] || missingMap.shippable;
    const missHtml = curMiss.ids.length
      ? `<div class="miss-grid">${curMiss.ids.map((id) => itemChipHtml(id, 1, 24)).join('')}</div>`
      : '<div class="muted">🎉 这一项已经全部集齐了！</div>';

    return `
      <div class="prog-grid">${cardsHtml}</div>
      <div class="panel mt-md">
        <div class="panel-head">
          <strong>查缺补漏 · ${esc(curMiss.label)} (${curMiss.ids.length})</strong>
          <button type="button" class="btn small primary" data-jump-tab="${curMiss.jump}" data-only-missing="1">去对应图鉴查缺 →</button>
        </div>
        ${missHtml}
      </div>`;
  }

  function renderCalendarTab() {
    const d = ws.calendar;
    if (!d) return '<div class="panel muted">日历加载中…</div>';
    if (!ws.calSeason) ws.calSeason = d.season;
    if (ws.calSelectedDay == null) {
      ws.calSelectedDay = d.today && d.today.season === d.season ? d.today.day : 1;
    }
    const vById = Object.fromEntries((ws.data?.villagers || []).map((v) => [v.id, v]));
    const p = getBoundPlayer();
    const fr = (p && p.friendship) || {};

    const seasonBtns = SEASONS.map((s) => `<button type="button" class="btn ${s === d.season ? 'active' : ''}" data-cal-season="${s}">${s}</button>`).join('');
    const lastWarn = d.today && d.today.season === d.season && d.today.day === d.daysPerSeason
      ? '<div class="banner warn">今天是季节最后一天：不属于下一季的作物明天会枯死，请及时收获。</div>'
      : '';

    const bDays = (ws.progress?.booksellerDays && ws.progress.booksellerDays[d.season]) || [];
    const cells = d.grid.map((c) => {
      const cls = ['cell', c.isToday ? 'today' : '', c.isPast ? 'past' : '', c.seasonEnd ? 'end' : '', c.day === ws.calSelectedDay ? 'selected' : ''].join(' ');
      const fest = c.festival ? `<span class="bd">🎉 ${esc(c.festival.name)}</span>` : '';
      const book = bDays.includes(c.day) ? '<span class="bd bd-book">🎈 书摊</span>' : '';
      const births = c.birthdays.map((b) => {
        const v = vById[b.en];
        const ico = v ? spriteHtml(v.icon, 18) : '';
        return `<span class="bd bd-vil">${ico}<span class="bd-name">${esc(b.name_cn)}</span></span>`;
      }).join('');
      return `<button type="button" class="${cls}" data-cal-day="${c.day}"><span class="num">${c.day}</span>${fest}${book}${births}</button>`;
    }).join('');

    const sel = d.grid.find((c) => c.day === ws.calSelectedDay);
    let detail = '<div class="muted">选择一天查看详情</div>';
    if (sel) {
      const isBookDay = bDays.includes(sel.day);
      const parts = [`<p><strong>${esc(d.season)} ${sel.day} 日</strong>${sel.isToday ? ' · 今天' : ''}${sel.seasonEnd ? ' · 季节最后一天' : ''}</p>`];
      if (isBookDay) {
        parts.push(`<div class="fest-guide">
          <div class="fest-title">🎈 书摊老板出摊 <span class="muted small">(Joja 超市东北高地)</span></div>
          <div class="muted small">⏰ 06:00–02:00 · 售能力书与随机 1–3 本技能书，也可拿已读书籍换物</div>
          <div class="mt-sm"><button type="button" class="btn small primary" data-open-shop="Bookseller">查看书摊货架 →</button></div>
        </div>`);
      }
      if (sel.festival) {
        const g = sel.festival.guide;
        parts.push(`<div class="fest-guide">
          <div class="fest-title">🎉 ${esc(sel.festival.name)} <span class="muted small">(${esc(sel.festival.location || '')})</span></div>
          ${g ? `<div class="muted small">⏰ ${esc(g.time)}</div><p style="margin:.35rem 0">${esc(g.summary)}</p>
          <ul class="tips-list">${(g.tips || []).map((t) => `<li>${esc(t)}</li>`).join('')}</ul>
          ${g.shop && g.shop.length ? `<div class="muted small">🛒 推荐商品：${esc(g.shop.join(' · '))}</div>` : ''}` : `<p>${esc(sel.festival.note || '')}</p>`}
        </div>`);
      }
      if (sel.birthdays.length) {
        parts.push(sel.birthdays.map((b) => {
          const v = vById[b.en];
          const hearts = fr[b.en]?.hearts ?? 0;
          return `<div class="cal-bday-card" data-open-kind="villager" data-open-id="${esc(b.en)}">
            ${v ? spriteHtml(v.icon, 36) : ''}
            <div><strong>🎂 ${esc(b.name_cn)} 生日</strong><div class="muted small">❤️ ${hearts} 心 · 点击查看最爱礼物与今日日程 →</div></div>
          </div>`;
        }).join(''));
      }
      if (!sel.festival && !sel.birthdays.length && !isBookDay) {
        parts.push('<p class="muted">没有节日或生日</p>');
      }
      detail = parts.join('');
    }

    const mergedNext = [...(d.nextEvents || [])];
    if (d.today && ws.progress?.booksellerDays) {
      const sIdx = SEASONS.indexOf(d.today.season);
      if (sIdx >= 0) {
        const curDays = ws.progress.booksellerDays[d.today.season] || [];
        for (const bd of curDays) {
          const diff = bd - d.today.day;
          if (diff >= 1 && diff <= 14) mergedNext.push({ inDays: diff, text: `🎈 书摊出摊 (${d.today.season} ${bd})` });
        }
        const nextSeason = SEASONS[(sIdx + 1) % 4];
        const nextDays = ws.progress.booksellerDays[nextSeason] || [];
        for (const bd of nextDays) {
          const diff = (d.daysPerSeason - d.today.day) + bd;
          if (diff >= 1 && diff <= 14) mergedNext.push({ inDays: diff, text: `🎈 书摊出摊 (${nextSeason} ${bd})` });
        }
        mergedNext.sort((a, b) => a.inDays - b.inDays);
      }
    }
    const nextHtml = mergedNext.length
      ? `<ul>${mergedNext.map((e) => `<li>${e.inDays} 天后：${esc(e.text)}</li>`).join('')}</ul>`
      : '<span class="muted">14 天内没有节日、书摊或生日</span>';

    return `
      <div class="row seasons">${seasonBtns}</div>
      ${lastWarn}
      <div class="cal-grid">${cells}</div>
      <div class="grid-2 cal-detail-grid">
        <div class="panel"><div class="panel-head"><strong>当日详情与节日攻略</strong></div>${detail}</div>
        <div class="panel"><div class="panel-head"><strong>未来 14 天事件</strong></div>${nextHtml}</div>
      </div>`;
  }

  function renderVillagersBody() {
    const list = ws.data?.villagers || [];
    const p = getBoundPlayer();
    const fr = (p && p.friendship) || {};
    const q = ws.vilQuery.trim().toLowerCase();

    const filtered = list.filter((v) => {
      const f = fr[v.id] || {};
      if (ws.vilFilter === 'romance' && !v.marriageable) return false;
      if (ws.vilFilter === 'notmax' && (f.hearts || 0) >= (v.marriageable ? 8 : 10)) return false;
      if (ws.vilFilter === 'can_gift' && (f.giftsThisWeek || 0) >= 2) return false;
      if (!q) return true;
      const giftNames = [...v.loves, ...v.likes].map((id) => itemName(id)).join(' ');
      return `${v.name} ${v.id} ${v.home} ${giftNames}`.toLowerCase().includes(q);
    });

    const cards = filtered.map((v) => {
      const f = fr[v.id] || { hearts: 0, giftsThisWeek: 0 };
      const sched = resolveVillagerSchedule(v, ws.liveWorld, 'live');
      const locText = sched.current ? `${sched.current.mapCn} (${sched.current.time}起)` : v.home || '未知';
      const lovesHtml = v.loves.slice(0, 6).map((id) => itemChipHtml(id, 1)).join('');
      return `
        <div class="vil-card">
          <div class="vil-head" data-open-kind="villager" data-open-id="${esc(v.id)}">
            ${spriteHtml(v.icon, 44)}
            <div class="grow">
              <div class="vil-title"><strong>${esc(v.name)}</strong>${v.marriageable ? '<span class="pill ok">可婚</span>' : ''}</div>
              <div class="muted small">🎂 ${esc(v.birthday)} · ❤️ ${f.hearts || 0} 心 · 本周送礼 ${f.giftsThisWeek || 0}/2</div>
              <div class="loc-pill">📍 当前约在：${esc(locText)}</div>
            </div>
          </div>
          <div class="vil-gifts">
            <span class="muted small">最爱：</span>
            <div class="chip-wrap">${lovesHtml || '<span class="muted small">通用最爱</span>'}</div>
          </div>
        </div>`;
    }).join('');
    return cards ? `<div class="vil-grid">${cards}</div>` : '<div class="panel muted">没有匹配的村民</div>';
  }

  function renderVillagersTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '全部'], ['romance', '可结婚'], ['notmax', '未满心'], ['can_gift', '本周可送礼']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.vilFilter === k ? 'active' : ''}" data-vil-filter="${k}">${l}</button>`
          )).join('')}
        </div>
        <input id="vil-search-input" class="search-input" type="search" value="${esc(ws.vilQuery)}" placeholder="搜村民名或礼物（如：椰子）…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderVillagersBody()}</div>`;
  }

  function renderBuildingsTab() {
    const blds = ws.data?.buildings || [];
    const built = (ws.progress && ws.progress.farmBuildings) || {};
    const filtered = blds.filter((b) => ws.bldFilter === 'all' || b.builder === ws.bldFilter);

    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '全部建筑'], ['Robin', '罗宾木匠铺'], ['Wizard', '法师塔']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.bldFilter === k ? 'active' : ''}" data-bld-filter="${k}">${l}</button>`
          )).join('')}
        </div>
        <span class="muted small">显示罗宾与法师塔全部可建建筑，已自动统计农场已建数量</span>
      </div>`;

    const cards = filtered.map((b) => {
      const cnt = built[b.id] || 0;
      const mats = b.materials.map((m) => itemChipHtml(m.id, m.qty)).join('');
      return `
        <div class="bld-card">
          <div class="bld-top" data-open-kind="building" data-open-id="${esc(b.id)}">
            ${spriteHtml(b.icon, 64)}
            <div class="grow">
              <div class="bld-title">
                <strong>${esc(b.name)}</strong>
                ${cnt > 0 ? `<span class="pill ok">农场已建 ${cnt}</span>` : ''}
              </div>
              <div class="muted small">${esc(b.builderCn)} · ${b.cost ? b.cost.toLocaleString() + 'g' : '免费/解锁'} · ${b.buildDays} 天 · 占地 ${esc(b.size)}</div>
              <div class="muted small" style="margin-top:.2rem">${esc(b.desc)}</div>
            </div>
          </div>
          ${mats ? `<div class="bld-mats"><span class="muted small">材料：</span><div class="chip-wrap">${mats}</div></div>` : ''}
        </div>`;
    }).join('');

    return toolbar + `<div class="bld-grid">${cards}</div>`;
  }

  function renderCookingBody() {
    const list = ws.data?.collections?.cooking || [];
    const items = ws.data?.items || {};
    const p = getBoundPlayer();
    const cooked = (p && p.recipesCooked) || {};
    const learned = new Set((p && p.cookingRecipes) || []);
    const q = ws.cookQuery.trim().toLowerCase();

    let rows = list.map((c) => {
      const it = items[c.itemId];
      if (!it) return null;
      const cnt = cooked[c.itemId] || 0;
      const isLearned = learned.has(c.recipeKey);
      const status = cnt > 0 ? 'done' : (isLearned ? 'learned' : 'unlearned');
      return { c, it, cnt, status };
    }).filter(Boolean).filter((r) => {
      if (ws.cookStatus !== 'all' && r.status !== ws.cookStatus) return false;
      const buffs = r.it.buffs || [];
      if (ws.cookBuff === '无Buff' && buffs.length > 0) return false;
      if (ws.cookBuff !== '全部' && ws.cookBuff !== '无Buff') {
        if (!buffs.some((b) => b.effects.some((e) => e.label === ws.cookBuff))) return false;
      }
      if (ws.cookVerdict !== 'all') {
        if (!r.it.edible || r.it.edible.eatVerdict !== ws.cookVerdict) return false;
      }
      if (q) {
        const ings = (r.it.cook?.ingredients || []).map((x) => itemName(x.id)).join(' ');
        const hay = `${r.it.name} ${r.it.en} ${ings} ${r.it.cook?.unlock || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (ws.cookSort === 'price') rows.sort((a, b) => b.it.price - a.it.price);
    else if (ws.cookSort === 'energy') rows.sort((a, b) => (b.it.edible?.energy || 0) - (a.it.edible?.energy || 0));
    else if (ws.cookSort === 'health') rows.sort((a, b) => (b.it.edible?.health || 0) - (a.it.edible?.health || 0));
    else if (ws.cookSort === 'gpe') rows.sort((a, b) => (a.it.edible?.goldPerEnergy ?? 999) - (b.it.edible?.goldPerEnergy ?? 999));
    else if (ws.cookSort === 'gph') rows.sort((a, b) => (a.it.edible?.goldPerHealth ?? 999) - (b.it.edible?.goldPerHealth ?? 999));

    const trs = rows.map(({ it, cnt, status }) => {
      const stBadge = status === 'done'
        ? `<span class="st-tag done">已做×${cnt}</span>`
        : (status === 'learned' ? '<span class="st-tag learned">未做</span>' : '<span class="st-tag miss">未学</span>');
      const ings = (it.cook?.ingredients || []).map((x) => itemChipHtml(x.id, x.qty)).join('');
      const ed = it.edible;
      return `
        <tr>
          <td class="col-item"><button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}</strong>${stBadge}</button></td>
          <td class="col-wrap"><div class="chip-wrap">${ings}</div></td>
          <td class="col-wrap">${ed ? `<span class="muted">+${ed.energy}体 / +${ed.health}血</span>` : '—'}<div>${buffsHtml(it.buffs)}</div></td>
          <td><strong>${it.price}g</strong>${ratioBadgesHtml(ed)}</td>
          <td class="col-wrap muted small">${esc(it.cook?.unlock || '')}</td>
        </tr>`;
    }).join('');
    return rows.length
      ? `<div class="table-wrap"><table><thead><tr><th>料理</th><th>食材</th><th>回复 / Buff</th><th>售价 / 吃卖 ${saladTipHtml()}</th><th>来源</th></tr></thead><tbody>${trs}</tbody></table></div>`
      : '<div class="panel muted">没有匹配的料理</div>';
  }

  function renderCookingTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '全部'], ['unlearned', '未学'], ['learned', '未做'], ['done', '已做']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.cookStatus === k ? 'active' : ''}" data-cook-status="${k}">${l}</button>`
          )).join('')}
        </div>
        <select id="cook-buff-sel">${BUFF_OPTS.map((b) => `<option value="${esc(b)}" ${ws.cookBuff === b ? 'selected' : ''}>Buff: ${esc(b)}</option>`).join('')}</select>
        <select id="cook-verdict-sel">
          <option value="all" ${ws.cookVerdict === 'all' ? 'selected' : ''}>吃卖: 全部</option>
          <option value="eat" ${ws.cookVerdict === 'eat' ? 'selected' : ''}>宜吃</option>
          <option value="sell" ${ws.cookVerdict === 'sell' ? 'selected' : ''}>宜卖</option>
        </select>
        <select id="cook-sort-sel">
          <option value="default" ${ws.cookSort === 'default' ? 'selected' : ''}>默认</option>
          <option value="price" ${ws.cookSort === 'price' ? 'selected' : ''}>售价↓</option>
          <option value="energy" ${ws.cookSort === 'energy' ? 'selected' : ''}>回体↓</option>
          <option value="health" ${ws.cookSort === 'health' ? 'selected' : ''}>回血↓</option>
          <option value="gpe" ${ws.cookSort === 'gpe' ? 'selected' : ''}>体比↑</option>
          <option value="gph" ${ws.cookSort === 'gph' ? 'selected' : ''}>血比↑</option>
        </select>
        <input id="cook-search-input" class="search-input" type="search" value="${esc(ws.cookQuery)}" placeholder="搜菜名 / 食材…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderCookingBody()}</div>`;
  }

  function renderCraftingBody() {
    const list = ws.data?.collections?.crafting || [];
    const items = ws.data?.items || {};
    const p = getBoundPlayer();
    const craftMap = (p && p.craftingRecipes) || {};
    const q = ws.craftQuery.trim().toLowerCase();

    const rows = list.map((c) => {
      const it = items[c.itemId];
      if (!it) return null;
      const hasKey = Object.prototype.hasOwnProperty.call(craftMap, c.recipeKey);
      const cnt = craftMap[c.recipeKey] || 0;
      const status = cnt > 0 ? 'done' : (hasKey ? 'learned' : 'unlearned');
      return { c, it, cnt, status };
    }).filter(Boolean).filter((r) => {
      if (ws.craftStatus !== 'all' && r.status !== ws.craftStatus) return false;
      if (q) {
        const ings = (r.it.craft?.ingredients || []).map((x) => itemName(x.id)).join(' ');
        const hay = `${r.it.name} ${r.it.en} ${ings} ${r.it.craft?.unlock || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const trs = rows.map(({ it, cnt, status }) => {
      const stBadge = status === 'done'
        ? `<span class="st-tag done">已做×${cnt}</span>`
        : (status === 'learned' ? '<span class="st-tag learned">未做</span>' : '<span class="st-tag miss">未学</span>');
      const ings = (it.craft?.ingredients || []).map((x) => itemChipHtml(x.id, x.qty)).join('');
      const qtyTxt = (it.craft?.qty || 1) > 1 ? ` ×${it.craft.qty}` : '';
      return `
        <tr>
          <td class="col-item"><button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}${qtyTxt}</strong>${stBadge}</button></td>
          <td class="col-wrap"><div class="chip-wrap">${ings}</div></td>
          <td class="col-wrap muted small">${esc(it.craft?.unlock || '')}</td>
        </tr>`;
    }).join('');
    return rows.length
      ? `<div class="table-wrap"><table><thead><tr><th>可制作物品</th><th>材料</th><th>来源</th></tr></thead><tbody>${trs}</tbody></table></div>`
      : '<div class="panel muted">没有匹配的制造配方</div>';
  }

  function renderCraftingTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '全部'], ['unlearned', '未学配方'], ['learned', '已学未做'], ['done', '已制作']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.craftStatus === k ? 'active' : ''}" data-craft-status="${k}">${l}</button>`
          )).join('')}
        </div>
        <input id="craft-search-input" class="search-input" type="search" value="${esc(ws.craftQuery)}" placeholder="搜制造物品 / 材料…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderCraftingBody()}</div>`;
  }

  function renderEquipmentBody() {
    const items = Object.values(ws.data?.items || {}).filter((it) => it.equip);
    const q = ws.equipQuery.trim().toLowerCase();
    const filtered = items.filter((it) => {
      if (ws.equipKind !== 'all' && it.equip.slot !== ws.equipKind) return false;
      if (q && !`${it.name} ${it.en} ${it.desc}`.toLowerCase().includes(q)) return false;
      return true;
    });
    const trs = filtered.map((it) => {
      const e = it.equip;
      let stats = '';
      if (e.slot === 'weapon') stats = `伤害 ${e.minDmg}–${e.maxDmg} · 速度 ${e.speed >= 0 ? '+' + e.speed : e.speed} · 暴击 ${Math.round((e.critChance || 0) * 100)}%`;
      else if (e.slot === 'boots') stats = `防御 +${e.defense || 0} · 免疫 +${e.immunity || 0}`;
      else stats = it.desc;
      const src = it.upgrade ? (it.upgrade.venue + (it.upgrade.cost ? ` · ${it.upgrade.cost.toLocaleString()}g` : ''))
        : (it.craft ? '可制造' : (it.price ? it.price + 'g' : '探索 / 商店'));
      return `
        <tr>
          <td class="col-item"><button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}</strong></button></td>
          <td><span class="pill">${esc(e.slotCn)}</span></td>
          <td class="col-wrap">${esc(stats)}</td>
          <td class="col-wrap muted small">${esc(src)}</td>
        </tr>`;
    }).join('');
    return `<div class="table-wrap"><table><thead><tr><th>名称</th><th>类型</th><th>属性 / 效果</th><th>来源 / 升级</th></tr></thead><tbody>${trs}</tbody></table></div>`;
  }

  function renderEquipmentTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '全部'], ['weapon', '武器'], ['ring', '戒指'], ['boots', '鞋子'], ['tool', '工具']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.equipKind === k ? 'active' : ''}" data-equip-kind="${k}">${l}</button>`
          )).join('')}
        </div>
        <input id="equip-search-input" class="search-input" type="search" value="${esc(ws.equipQuery)}" placeholder="搜装备 / 工具…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderEquipmentBody()}</div>`;
  }

  function renderCropsBody() {
    const items = Object.values(ws.data?.items || {}).filter((it) => it.crop);
    const p = getBoundPlayer();
    const shipped = new Set((p && p.basicShipped) || []);
    const q = ws.cropQuery.trim().toLowerCase();

    const filtered = items.filter((it) => {
      if (ws.cropSeason !== 'all' && !(it.crop.seasons || []).includes(ws.cropSeason)) return false;
      if (ws.cropOnlyMissing && shipped.has(it.id)) return false;
      if (q && !`${it.name} ${it.en} ${it.crop.seedName || ''}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const trs = filtered.map((it) => {
      const c = it.crop;
      const done = shipped.has(it.id);
      const days = c.regrowDays ? `${c.growthDays}天 (每${c.regrowDays}天再生)` : `${c.growthDays}天`;
      return `
        <tr>
          <td class="col-item"><button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}</strong><span class="st-tag ${done ? 'done' : 'learned'}">${done ? '已出货' : '未出货'}</span></button></td>
          <td>${esc((c.seasons || []).join('/'))}</td>
          <td>${esc(days)}</td>
          <td>${c.seedPrice != null ? c.seedPrice + 'g' : '—'}</td>
          <td><strong>${it.price}g</strong>${it.edible ? ratioBadgesHtml(it.edible) : ''}</td>
        </tr>`;
    }).join('');
    return filtered.length
      ? `<div class="table-wrap"><table><thead><tr><th>作物</th><th>季节</th><th>周期</th><th>种子价</th><th>售价 / 吃卖 ${saladTipHtml()}</th></tr></thead><tbody>${trs}</tbody></table></div>`
      : '<div class="panel muted">没有匹配的作物</div>';
  }

  function renderCropsTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '四季'], ['春', '春'], ['夏', '夏'], ['秋', '秋'], ['冬', '冬']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.cropSeason === k ? 'active' : ''}" data-crop-season="${k}">${l}</button>`
          )).join('')}
        </div>
        <button type="button" class="btn small ${ws.cropOnlyMissing ? 'active' : ''}" data-crop-miss="1">仅看未出货</button>
        <input id="crop-search-input" class="search-input" type="search" value="${esc(ws.cropQuery)}" placeholder="搜作物或种子名…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderCropsBody()}</div>`;
  }

  function renderFishBody() {
    const ids = ws.data?.collections?.fish || [];
    const items = ws.data?.items || {};
    const p = getBoundPlayer();
    const caught = (p && p.fishCaught) || {};
    const q = ws.fishQuery.trim().toLowerCase();

    const filtered = ids.map((id) => items[id]).filter((it) => it && it.fish).filter((it) => {
      if (ws.fishSeason !== 'all' && !(it.fish.seasons || []).includes(ws.fishSeason)) return false;
      if (ws.fishOnlyMissing && caught[it.id]) return false;
      const locsCn = (it.fish.locationsCn && it.fish.locationsCn.length ? it.fish.locationsCn : (it.fish.locations || []).map((l) => FISH_LOC_CN[l] || l)).join('、');
      if (q && !`${it.name} ${it.en} ${locsCn} ${it.fish.weather}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const trs = filtered.map((it) => {
      const f = it.fish;
      const rec = caught[it.id];
      const szTxt = rec && rec[1] > 0 ? ` · ${rec[1]}寸` : '';
      const badge = rec ? `<span class="st-tag done">已钓×${rec[0]}${szTxt}</span>` : '<span class="st-tag learned">未钓到</span>';
      const locsCn = (f.locationsCn && f.locationsCn.length ? f.locationsCn : (f.locations || []).map((l) => FISH_LOC_CN[l] || l)).join('、');
      return `
        <tr>
          <td class="col-item"><button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}</strong>${badge}</button></td>
          <td>${esc((f.seasons || []).join('/'))}</td>
          <td>${esc(f.time || '全天')} · ${esc(f.weather || '不限')}</td>
          <td>${f.trap ? '蟹笼' : f.difficulty}</td>
          <td class="col-wrap muted small">${esc(locsCn || '—')}</td>
          <td><strong>${it.price}g</strong>${it.edible ? ratioBadgesHtml(it.edible) : ''}</td>
        </tr>`;
    }).join('');
    return filtered.length
      ? `<div class="table-wrap"><table><thead><tr><th>鱼类</th><th>季节</th><th>时段与天气</th><th>难度</th><th>地点</th><th>售价 / 吃卖 ${saladTipHtml()}</th></tr></thead><tbody>${trs}</tbody></table></div>`
      : '<div class="panel muted">没有匹配的鱼类</div>';
  }

  function renderFishTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', '四季'], ['春', '春'], ['夏', '夏'], ['秋', '秋'], ['冬', '冬']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.fishSeason === k ? 'active' : ''}" data-fish-season="${k}">${l}</button>`
          )).join('')}
        </div>
        <button type="button" class="btn small ${ws.fishOnlyMissing ? 'active' : ''}" data-fish-miss="1">仅看未钓到</button>
        <input id="fish-search-input" class="search-input" type="search" value="${esc(ws.fishQuery)}" placeholder="搜鱼名 / 钓点 / 天气…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderFishBody()}</div>`;
  }

  function renderArtisanBody() {
    const p = getBoundPlayer();
    const shipped = new Set((p && p.basicShipped) || []);
    const q = ws.artQuery.trim().toLowerCase();

    if (ws.artMode === 'artisan') {
      const list = (ws.data?.artisan || []).filter((a) => {
        if (!q) return true;
        return `${itemName(a.machineId)} ${a.inputLabel} ${a.outputLabel} ${a.formula}`.toLowerCase().includes(q);
      });
      const trs = list.map((a) => {
        const outDone = shipped.has(a.outputId);
        return `
          <tr>
            <td>${itemChipHtml(a.machineId, 1)}</td>
            <td class="col-wrap">${itemChipHtml(a.inputId, 1)} <span class="muted small">${esc(a.inputLabel)}</span></td>
            <td>${itemChipHtml(a.outputId, 1)} ${outDone ? '<span class="pill ok">已出货</span>' : ''}</td>
            <td>${esc(a.timeText)}</td>
            <td class="col-wrap">${a.basePrice ? `${a.basePrice}g → ${a.artisanPrice}g` : '按原料计算'}<div class="muted small">${esc(a.formula)}</div></td>
          </tr>`;
      }).join('');
      return `<div class="table-wrap"><table><thead><tr><th>加工设备</th><th>代表原料</th><th>产物</th><th>耗时</th><th>收益公式</th></tr></thead><tbody>${trs}</tbody></table></div>`;
    }

    const animals = (ws.data?.animals || []).filter((a) => {
      if (!q) return true;
      const prods = [...a.produceIds, ...a.deluxeProduceIds].map(itemName).join(' ');
      return `${a.name} ${a.house} ${prods}`.toLowerCase().includes(q);
    });
    const trs = animals.map((a) => `
      <tr>
        <td><strong>${esc(a.name)}</strong><div class="muted small">${esc(a.house)} · 买价 ${a.price}g</div></td>
        <td>每 ${a.daysToProduce} 天<div class="muted small">${esc(a.harvestMethod)}</div></td>
        <td class="col-wrap"><div class="chip-wrap">${a.produceIds.map((id) => itemChipHtml(id, 1)).join('')}</div></td>
        <td class="col-wrap"><div class="chip-wrap">${a.deluxeProduceIds.map((id) => itemChipHtml(id, 1)).join('')}</div></td>
      </tr>`).join('');
    return `<div class="table-wrap"><table><thead><tr><th>动物</th><th>产出周期</th><th>常规产出</th><th>高好感/大号产出</th></tr></thead><tbody>${trs}</tbody></table></div>`;
  }

  function renderArtisanTab() {
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          <button type="button" class="btn small ${ws.artMode === 'artisan' ? 'active' : ''}" data-art-mode="artisan">工匠制品与加工</button>
          <button type="button" class="btn small ${ws.artMode === 'animal' ? 'active' : ''}" data-art-mode="animal">动物与畜产品</button>
        </div>
        <input id="art-search-input" class="search-input" type="search" value="${esc(ws.artQuery)}" placeholder="搜机器 / 产物 / 动物…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderArtisanBody()}</div>`;
  }

  function renderMuseumBody() {
    const ids = ws.data?.collections?.museum || [];
    const items = ws.data?.items || {};
    const musDonated = new Set((ws.progress && ws.progress.museumDonated) || []);
    const q = ws.musQuery.trim().toLowerCase();

    const filtered = ids.map((id) => items[id]).filter(Boolean).filter((it) => {
      if (ws.musFilter === 'missing' && musDonated.has(it.id)) return false;
      if (ws.musFilter === 'arch' && it.kind !== 'Arch') return false;
      if (ws.musFilter === 'minerals' && it.kind !== 'Minerals') return false;
      if (q && !`${it.name} ${it.en} ${it.desc}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const trs = filtered.map((it) => {
      const done = musDonated.has(it.id);
      return `
        <tr>
          <td class="col-item"><button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}</strong></button></td>
          <td><span class="pill">${esc(it.museum?.group || '')}</span></td>
          <td>${done ? '<span class="pill ok">已捐献</span>' : '<span class="pill warn">未捐献</span>'}</td>
          <td class="col-wrap muted small">${esc(it.desc)}</td>
        </tr>`;
    }).join('');
    return filtered.length
      ? `<div class="table-wrap"><table><thead><tr><th>藏品</th><th>分类</th><th>博物馆状态</th><th>说明</th></tr></thead><tbody>${trs}</tbody></table></div>`
      : '<div class="panel muted">没有匹配的藏品</div>';
  }

  function renderMuseumTab() {
    const ids = ws.data?.collections?.museum || [];
    const musDonated = new Set((ws.progress && ws.progress.museumDonated) || []);
    const toolbar = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['all', `全部 (${ids.length})`], ['missing', `仅看缺失 (${ids.length - musDonated.size})`], ['arch', '古物'], ['minerals', '矿物']].map(([k, l]) => (
            `<button type="button" class="btn small ${ws.musFilter === k ? 'active' : ''}" data-mus-filter="${k}">${l}</button>`
          )).join('')}
        </div>
        <input id="mus-search-input" class="search-input" type="search" value="${esc(ws.musQuery)}" placeholder="搜古物或矿物…">
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderMuseumBody()}</div>`;
  }

  function renderBodyOnly() {
    const box = $('wiki-list-body');
    if (!box) return renderView();
    const map = {
      villagers: renderVillagersBody,
      cooking: renderCookingBody,
      crafting: renderCraftingBody,
      equipment: renderEquipmentBody,
      crops: renderCropsBody,
      fish: renderFishBody,
      artisan: renderArtisanBody,
      museum: renderMuseumBody,
      shops: renderShopsBody,
    };
    const fn = map[ws.subtab];
    if (fn) box.innerHTML = fn();
  }

  function shopOpenStatus(shop) {
    const gd = (ws.progress?.gameDay || '').match(/(\d+)年([春夏秋冬])(\d+)日/);
    const season = ws.liveWorld?.season || (gd ? gd[2] : '');
    const dayNum = Number(ws.liveWorld?.day || (gd ? gd[3] : 1));
    if (shop.scheduleType === 'bookseller' || shop.id === 'Bookseller') {
      const bDays = (season && ws.progress?.booksellerDays?.[season]) || [];
      if (bDays.includes(dayNum)) return { open: true, text: `今日出摊（本季 ${bDays.join('、')} 日）`, cls: 'done' };
      if (bDays.length) return { open: false, text: `今日未出摊（本季 ${bDays.join('、')} 日）`, cls: 'learned' };
      return { open: false, text: '每季随机2天（看日历气球）', cls: 'miss' };
    }
    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    const wd = days[dayNum % 7];
    const cc = Boolean(ws.progress?.ccCompleted);
    if (shop.openDays && shop.openDays.length) {
      return shop.openDays.includes(wd)
        ? { open: true, text: '今日摆摊', cls: 'done' }
        : { open: false, text: '今日休市', cls: 'miss' };
    }
    let closed = shop.closed || [];
    if (shop.closedBeforeCC || shop.closedAfterCC) {
      closed = cc ? (shop.closedAfterCC || []) : (shop.closedBeforeCC || []);
    }
    return closed.includes(wd)
      ? { open: false, text: '今日歇业', cls: 'learned' }
      : { open: true, text: '今日营业', cls: 'done' };
  }

  function renderShopsBody() {
    const shops = ws.data?.shops || [];
    if (!shops.length) return '<div class="panel muted">商店数据未加载</div>';
    const cur = shops.find((s) => s.id === ws.shopId) || shops[0];
    const q = ws.shopQuery.trim().toLowerCase();
    const list = ws.shopSearchAll && q ? shops : [cur];

    const rows = [];
    for (const s of list) {
      for (const entry of s.items || []) {
        const it = ws.data?.items?.[entry.id];
        if (!it) continue;
        if (q && !`${it.name} ${it.en} ${s.name} ${entry.cond || ''}`.toLowerCase().includes(q)) continue;
        const unit = s.currency === 'qi' ? '齐钻' : 'g';
        const priceHtml = entry.tradeId
          ? itemChipHtml(entry.tradeId, entry.tradeQty || 1, 22)
          : `<strong>${(entry.price || 0).toLocaleString()}${unit}</strong>`;
        rows.push(`
          <tr>
            ${ws.shopSearchAll && q ? `<td class="muted small">${esc(s.name)}</td>` : ''}
            <td class="col-item">
              <button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(it.id)}">
                ${spriteHtml(it.icon, 26)}<strong>${esc(it.name)}</strong>
              </button>
              ${entry.isRecipe ? '<span class="st-tag learned">配方</span>' : ''}
            </td>
            <td>${priceHtml}</td>
            <td class="muted small col-wrap">${esc(entry.cond || '常驻')}</td>
          </tr>`);
      }
    }

    const st = shopOpenStatus(cur);
    const header = ws.shopSearchAll && q ? '' : `
      <div class="panel mb-sm">
        <div class="panel-head">
          <div>
            <strong>${esc(cur.name)}</strong>
            <span class="st-tag ${st.cls}">${esc(st.text)}</span>
            <span class="muted small">营业：${esc(cur.hours)}</span>
          </div>
          <button type="button" class="btn small" data-shop-locate="${esc(cur.zone)}|${esc(cur.id)}">🗺️ 在地图上定位</button>
        </div>
        <div class="small muted mt-sm">${esc(cur.note)}</div>
      </div>`;

    return header + (rows.length
      ? `<div class="table-wrap"><table><thead><tr>${ws.shopSearchAll && q ? '<th>商店</th>' : ''}<th>商品</th><th>售价 / 兑换</th><th>解锁与限购条件</th></tr></thead><tbody>${rows.join('')}</tbody></table></div>`
      : '<div class="panel muted">没有匹配的商品</div>');
  }

  function renderShopsTab() {
    const shops = ws.data?.shops || [];
    const pills = shops.map((s) => {
      const st = shopOpenStatus(s);
      return `<button type="button" class="btn small ${ws.shopId === s.id ? 'active' : ''}" data-shop-id="${esc(s.id)}"><span class="shop-dot ${st.open ? 'open' : 'closed'}"></span>${esc(s.name)}</button>`;
    }).join('');
    const toolbar = `
      <div class="shop-tabs">${pills}</div>
      <div class="wiki-toolbar mt-sm">
        <input id="shop-search-input" class="search-input" type="search" value="${esc(ws.shopQuery)}" placeholder="搜本店商品（或勾右侧搜全站商店）…">
        <button type="button" class="btn small ${ws.shopSearchAll ? 'active' : ''}" data-shop-all="1">搜全站商店</button>
      </div>`;
    return toolbar + `<div id="wiki-list-body">${renderShopsBody()}</div>`;
  }

  function renderSkillsTab() {
    const sk = ws.data?.skills;
    if (!sk) return '<div class="panel muted">技能数据未加载</div>';
    const p = getBoundPlayer();
    const profSet = new Set(p?.professions || []);
    const th = sk.xpThresholds || [0, 100, 380, 770, 1300, 2150, 3300, 4800, 6900, 10000, 15000];

    const profBox = (pr, isLv10 = false) => {
      const active = profSet.has(pr.id);
      return `
        <div class="prof-node ${active ? 'active' : ''} ${isLv10 ? 'lv10' : 'lv5'}">
          <div class="prof-head"><strong>${esc(pr.name)}</strong>${active ? '<span class="st-tag done">已选</span>' : ''}</div>
          <div class="muted small">${esc(pr.desc)}</div>
        </div>`;
    };

    const treeCards = (sk.trees || []).map((t) => {
      const lvl = p?.skills?.[t.key] ?? 0;
      const xp = p?.xp?.[t.idx] ?? 0;
      const maxXp = th[th.length - 1] || 15000;
      const nextXp = lvl < 10 ? th[lvl + 1] : maxXp;
      const pct = Math.min(100, Math.round((xp / Math.max(1, nextXp)) * 100));
      const it = ws.data?.items?.[t.icon];
      const branchesHtml = (t.branches || []).map((b) => `
        <div class="prof-branch">
          ${profBox(b.lv5, false)}
          <div class="prof-lv10-row">${(b.lv10 || []).map((c) => profBox(c, true)).join('')}</div>
        </div>`).join('');
      return `
        <div class="panel skill-card">
          <div class="skill-head">
            <div class="skill-title">${it ? spriteHtml(it.icon, 26) : ''}<strong>${esc(t.name)}</strong></div>
            <span class="pill ${lvl >= 10 ? 'ok' : ''}">Lv.${lvl} / 10</span>
          </div>
          <div class="budget-track"><div class="budget-fill" style="width:${pct}%"></div></div>
          <div class="muted small skill-xp-row">${lvl >= 10 ? `已满级 · 总经验 ${xp.toLocaleString()}` : `经验 ${xp.toLocaleString()} / ${nextXp.toLocaleString()} (Lv.${lvl + 1})`}</div>
          <div class="prof-branches">${branchesHtml}</div>
        </div>`;
    }).join('');

    const m = p?.mastery || { exp: 0, spent: 0, unlocked: [] };
    const mTh = sk.masteryThresholds || [10000, 25000, 45000, 70000, 100000];
    const earned = mTh.filter((v) => m.exp >= v).length;
    const claimable = Math.max(0, earned - (m.spent || 0));
    const maxM = mTh[mTh.length - 1] || 100000;
    const mPct = Math.min(100, Math.round((m.exp / maxM) * 100));
    const nextM = earned < 5 ? mTh[earned] : maxM;
    const unlockedSet = new Set(m.unlocked || []);

    const masteryCards = (sk.mastery || []).map((mt) => {
      const done = unlockedSet.has(mt.idx);
      const badge = done
        ? '<span class="st-tag done">已领取</span>'
        : (claimable > 0 ? '<span class="st-tag learned">可领取</span>' : '<span class="st-tag miss">未解锁</span>');
      const chips = (mt.unlockItems || []).map((iid) => itemChipHtml(iid, 1, 22)).join('');
      return `
        <div class="mastery-card ${done ? 'done' : ''}">
          <div class="skill-head"><strong>${esc(mt.name)}</strong>${badge}</div>
          <div class="small mt-sm">${esc(mt.perk)}</div>
          <div class="muted small mt-sm">${esc(mt.extra)}</div>
          <div class="chip-wrap mt-sm">${chips}</div>
        </div>`;
    }).join('');

    return `
      <div class="panel mastery-panel">
        <div class="panel-head">
          <div>
            <strong>🌟 1.6 精通山洞</strong>
            <span class="muted small">（煤矿森林右下角 · 五项技能全满 10 级后开启）</span>
          </div>
          <div>
            <span class="pill ${earned >= 5 ? 'ok' : ''}">已达 ${earned} / 5 级</span>
            ${claimable > 0 ? `<span class="pill warn">可领 ${claimable} 项精通</span>` : ''}
          </div>
        </div>
        <div class="budget-track"><div class="budget-fill" style="width:${mPct}%"></div></div>
        <div class="muted small skill-xp-row">
          精通经验 ${m.exp.toLocaleString()} / ${nextM.toLocaleString()} · 门槛：1万 / 2.5万 / 4.5万 / 7万 / 10万
        </div>
        <div class="mastery-grid">${masteryCards}</div>
      </div>
      <div class="skill-grid mt-sm">${treeCards}</div>`;
  }

  function renderView() {
    renderSubtabs();
    const view = $('wiki-view');
    if (!view || !ws.data) return;
    const renderers = {
      progress: renderProgressTab,
      skills: renderSkillsTab,
      calendar: renderCalendarTab,
      villagers: renderVillagersTab,
      buildings: renderBuildingsTab,
      shops: renderShopsTab,
      cooking: renderCookingTab,
      crafting: renderCraftingTab,
      equipment: renderEquipmentTab,
      crops: renderCropsTab,
      fish: renderFishTab,
      artisan: renderArtisanTab,
      museum: renderMuseumTab,
    };
    view.innerHTML = (renderers[ws.subtab] || renderProgressTab)();
  }

  /* ---------------------------------------------------------------- detail modal (recursive) */

  function closeDrawer() {
    ws.drawerStack = [];
    const bd = $('wiki-modal-backdrop');
    if (bd) bd.hidden = true;
  }

  function renderDrawer() {
    if (!ws.drawerStack.length || !ws.data) return closeDrawer();
    const top = ws.drawerStack[ws.drawerStack.length - 1];
    const head = $('wiki-modal-head');
    const body = $('wiki-modal-body');
    const bd = $('wiki-modal-backdrop');
    if (bd) bd.hidden = false;

    const backBtn = ws.drawerStack.length > 1
      ? `<button type="button" class="btn small ghost" id="drawer-back-btn" title="返回 ${esc(ws.drawerStack[ws.drawerStack.length - 2].title)}">← 返回</button>`
      : '';
    const startIdx = Math.max(0, ws.drawerStack.length - 3);
    const tailCrumbs = ws.drawerStack.slice(startIdx).map((x, i) => (
      `<button type="button" class="crumb" data-crumb-idx="${startIdx + i}">${esc(x.title)}</button>`
    ));
    const earlier = startIdx > 0
      ? [`<button type="button" class="crumb crumb-ellipsis" data-crumb-idx="0" title="${esc(ws.drawerStack.slice(0, startIdx).map((x) => x.title).join(' / '))}">…</button>`]
      : [];
    const crumbs = [...earlier, ...tailCrumbs].join(' <span class="muted">/</span> ');

    head.innerHTML = `
      <div class="drawer-nav">${backBtn}<div class="drawer-crumbs">${crumbs}</div><button type="button" class="btn small ghost" id="drawer-close-btn">✕</button></div>`;

    if (top.kind === 'item') body.innerHTML = renderItemDetail(top.id);
    else if (top.kind === 'villager') body.innerHTML = renderVillagerDetail(top.id);
    else if (top.kind === 'building') body.innerHTML = renderBuildingDetail(top.id);
    else if (top.kind === 'category') body.innerHTML = renderCategoryDetail(top.id);
  }

  function renderQualityTable(it) {
    const base = ws.data?.saladBaseline || { price: 110, energy: 113, health: 50, goldPerEnergy: 0.97, goldPerHealth: 2.2 };
    const price = Number(it.price || 0);
    const ed = it.edible;
    const mode = it.hasQuality;
    if (!mode && !ed) return '';

    const tiers = mode === '4'
      ? [{ k: 0, label: '普通', cls: 'normal', mul: 1 }, { k: 1, label: '银星', cls: 'silver', mul: 1.25 }, { k: 2, label: '金星', cls: 'gold', mul: 1.5 }, { k: 4, label: '铱星', cls: 'iridium', mul: 2 }]
      : (mode === '2' ? [{ k: 0, label: '普通', cls: 'normal', mul: 1 }, { k: 2, label: '金星', cls: 'gold', mul: 1.5 }]
        : [{ k: 0, label: '标准', cls: 'normal', mul: 1 }]);

    const rows = tiers.map((t) => {
      const p = Math.floor(price * t.mul);
      if (!ed) {
        return `<tr><td><span class="q-dot ${t.cls}"></span>${t.label}</td><td>${p}g</td></tr>`;
      }
      const en = Math.ceil(ed.edibility * 2.5) + t.k * ed.edibility;
      const hp = Math.floor(en * 0.45);
      const gpe = en > 0 ? +(p / en).toFixed(2) : null;
      const gph = hp > 0 ? +(p / hp).toFixed(2) : null;
      const verdict = (gpe != null && gpe <= base.goldPerEnergy) || (gph != null && gph <= base.goldPerHealth) ? 'eat' : 'sell';
      return `
        <tr>
          <td><span class="q-dot ${t.cls}"></span>${t.label}</td>
          <td>${p}g</td>
          <td>+${en} / +${hp}</td>
          <td>${gpe ?? '—'} / ${gph ?? '—'}</td>
          <td><span class="verdict-pill ${verdict}">${verdict === 'eat' ? '宜吃' : '宜卖'}</span></td>
        </tr>`;
    }).join('');

    const head = ed
      ? `<tr><th>品级</th><th>售价</th><th>体 / 血</th><th>体比 / 血比</th><th>建议</th></tr>`
      : `<tr><th>品级</th><th>售价</th></tr>`;
    return `
      <div class="drawer-sec box">
        <div class="panel-head"><strong>品级与吃卖参考 ${ed ? saladTipHtml() : ''}</strong></div>
        <table class="q-table"><thead>${head}</thead><tbody>${rows}</tbody></table>
        ${it.buffs?.length ? `<div class="mt-sm">${buffsHtml(it.buffs)}</div>` : ''}
      </div>`;
  }

  function renderEquipAndUpgrade(it) {
    const blocks = [];
    const e = it.equip;
    if (e) {
      const stats = [];
      if (e.slot === 'weapon') {
        stats.push(`<span>类型 <strong>${esc(e.slotCn)}</strong></span>`);
        stats.push(`<span>攻击 <strong>${e.minDmg}–${e.maxDmg}</strong></span>`);
        if (e.speed != null) stats.push(`<span>速度 <strong>${e.speed >= 0 ? '+' + e.speed : e.speed}</strong></span>`);
        if (e.critChance) stats.push(`<span>暴击 <strong>${Math.round(e.critChance * 100)}%</strong> (×${e.critMult || 2})</span>`);
        if (e.defense) stats.push(`<span>防御 <strong>+${e.defense}</strong></span>`);
        if (e.knockback != null && e.knockback !== 1) stats.push(`<span>击退 <strong>×${e.knockback}</strong></span>`);
      } else if (e.slot === 'boots') {
        stats.push(`<span>防御 <strong>+${e.defense || 0}</strong></span>`);
        stats.push(`<span>免疫 <strong>+${e.immunity || 0}</strong></span>`);
      }
      if (stats.length) {
        blocks.push(`<div class="drawer-sec box"><strong>⚔️ 装备属性</strong><div class="equip-stats mt-sm">${stats.join('')}</div></div>`);
      }
    }
    const up = it.upgrade;
    if (up) {
      const chainHtml = (up.chain || []).map((cid) => {
        const cit = ws.data.items[cid];
        if (!cit) return '';
        if (cid === it.id) return `<span class="up-node cur">${spriteHtml(cit.icon, 20)}<strong>${esc(cit.name)}</strong></span>`;
        return `<button type="button" class="wiki-chip" data-open-kind="item" data-open-id="${esc(cid)}">${spriteHtml(cit.icon, 20)}${esc(cit.name)}</button>`;
      }).join('<span class="muted">→</span>');

      const curCostParts = [];
      if (up.venue) curCostParts.push(esc(up.venue));
      if (up.cost) curCostParts.push(`<strong>${up.cost.toLocaleString()}g</strong>`);
      const curMats = (up.materials || []).map((m) => itemChipHtml(m.id, m.qty)).join('');

      let nextHtml = '';
      if (up.next && ws.data.items[up.next]?.upgrade) {
        const nIt = ws.data.items[up.next];
        const nu = nIt.upgrade;
        const nMats = (nu.materials || []).map((m) => itemChipHtml(m.id, m.qty)).join('');
        nextHtml = `
          <div class="up-sub mt-sm">
            <span class="muted small">下一级 → ${esc(nIt.name)}：</span>
            ${nu.venue ? `<span class="muted small">${esc(nu.venue)}</span>` : ''}
            ${nu.cost ? `<strong>${nu.cost.toLocaleString()}g</strong>` : ''}
            <div class="chip-wrap mt-sm">${nMats}</div>
          </div>`;
      }

      blocks.push(`
        <div class="drawer-sec">
          <strong>⬆️ 升级线路</strong>
          <div class="upgrade-chain mt-sm">${chainHtml}</div>
          ${(curCostParts.length || curMats) ? `<div class="up-sub mt-sm"><span class="muted small">本级获取：</span>${curCostParts.join(' · ')}<div class="chip-wrap mt-sm">${curMats}</div>${up.note ? `<div class="muted small">${esc(up.note)}</div>` : ''}</div>` : ''}
          ${nextHtml}
        </div>`);
    }
    return blocks.join('');
  }

  function renderEnchListHtml(entries) {
    if (!entries || !entries.length) return '';
    return `<div class="ench-list">${entries.map((e) => (
      `<div class="ench-row"><span class="ench-name">${esc(e.name)}</span><span class="ench-desc">${esc(e.desc)}</span></div>`
    )).join('')}</div>`;
  }

  function findToolEnchantFamily(itemId) {
    const fams = ws.data?.enchantments?.toolFamilies || [];
    return fams.find((f) => (f.ids || []).includes(itemId)) || null;
  }

  function renderItemDetail(id) {
    const it = ws.data.items[id];
    if (!it) return `<div class="muted">找不到物品 ${esc(id)}</div>`;
    const p = getBoundPlayer();

    let collectHtml = '';
    if (p) {
      const badges = [];
      if (it.shippable) badges.push((p.basicShipped || []).includes(id) ? '<span class="pill ok">已出货</span>' : '<span class="pill warn">未出货</span>');
      if (it.fish) badges.push(p.fishCaught?.[id] ? `<span class="pill ok">已钓 ×${p.fishCaught[id][0]}</span>` : '<span class="pill warn">未钓到</span>');
      if (it.cook) badges.push(p.recipesCooked?.[id] ? `<span class="pill ok">已做 ×${p.recipesCooked[id]}</span>` : '<span class="pill warn">未做</span>');
      if (it.museum) badges.push((ws.progress?.museumDonated || []).includes(id) ? '<span class="pill ok">博物馆已捐</span>' : '<span class="pill warn">博物馆缺失</span>');
      if (badges.length) collectHtml = `<div class="drawer-sec">${badges.join(' ')}</div>`;
    }

    const equipUpHtml = renderEquipAndUpgrade(it);
    const qualityHtml = renderQualityTable(it);

    const ench = ws.data?.enchantments || {};
    const srcBlocks = [];
    if (it.museum) {
      srcBlocks.push(`<div class="drawer-sec"><strong>🏛️ 博物馆藏品</strong><div class="muted small">${esc(it.museum.group)}</div></div>`);
    }
    if (id === '(O)852' && ench.weaponInnate) {
      const wi = ench.weaponInnate;
      srcBlocks.push(`
        <div class="drawer-sec box">
          <div class="panel-head"><strong>🔥 火山锻造 · 武器固有附魔（1.6）</strong>${itemChipHtml('(O)848', wi.shardQty || 10, 22)}</div>
          <div class="ench-rule">${esc(wi.rule)}</div>
          <div class="ench-group-title">主词条（必出 1 条）</div>
          ${renderEnchListHtml(wi.primary)}
          <div class="ench-group-title">副词条（概率附带 1 条）</div>
          ${renderEnchListHtml(wi.secondary)}
        </div>`);
    } else if (id === '(O)74' && ench.weaponMain) {
      const wm = ench.weaponMain;
      srcBlocks.push(`
        <div class="drawer-sec box">
          <div class="panel-head"><strong>🔥 火山锻造 · 武器主附魔</strong>${itemChipHtml('(O)848', wm.shardQty || 20, 22)}</div>
          <div class="ench-rule">${esc(wm.rule)}</div>
          ${renderEnchListHtml(wm.entries)}
        </div>`);
    } else if (ench.forgeGems?.[id]) {
      const fg = ench.forgeGems[id];
      srcBlocks.push(`<div class="drawer-sec"><strong>🔥 火山锻造</strong><div>${esc(fg.title)}</div><div class="muted small">${esc(fg.desc)}</div><div class="chip-wrap mt-sm">${itemChipHtml('(O)848', fg.shardQty, 24)}</div></div>`);
    }
    if (id === '(O)848' && ench.forgeTargets?.length) {
      srcBlocks.push(`<div class="drawer-sec"><strong>🔥 火山锻造核心材料</strong><div class="chip-wrap mt-sm">${ench.forgeTargets.map((tid) => itemChipHtml(tid, 1, 24)).join('')}</div></div>`);
    }
    if (it.crop) {
      srcBlocks.push(`<div class="drawer-sec"><strong>🌱 农作物</strong><div>${esc(it.crop.seasons.join('/'))} · ${it.crop.growthDays}天${it.crop.regrowDays ? ` (每${it.crop.regrowDays}天再生)` : ''}</div>${it.crop.seedId ? `<div class="chip-wrap mt-sm">${itemChipHtml(it.crop.seedId, 1, 24)}</div>` : ''}</div>`);
    }
    if (it.fish) {
      const locs = (it.fish.locationsCn && it.fish.locationsCn.length ? it.fish.locationsCn : (it.fish.locations || []).map((l) => FISH_LOC_CN[l] || l)).join('、');
      srcBlocks.push(`<div class="drawer-sec"><strong>🎣 钓鱼</strong><div>${esc(it.fish.seasons.join('/'))} · ${esc(it.fish.time || '全天')} · ${esc(it.fish.weather)} · ${esc(locs)}</div></div>`);
    }
    if (it.cook) {
      srcBlocks.push(`<div class="drawer-sec"><strong>🍳 料理配方</strong><div class="muted small">${esc(it.cook.unlock)}</div><div class="chip-wrap mt-sm">${it.cook.ingredients.map((x) => itemChipHtml(x.id, x.qty, 24)).join('')}</div></div>`);
    }
    if (it.craft) {
      srcBlocks.push(`<div class="drawer-sec"><strong>🔨 制造配方</strong><div class="muted small">${esc(it.craft.unlock)}</div><div class="chip-wrap mt-sm">${it.craft.ingredients.map((x) => itemChipHtml(x.id, x.qty, 24)).join('')}</div></div>`);
    }

    const useBlocks = [];
    if (id === '(O)74' && ench.toolFamilies?.length) {
      useBlocks.push(`
        <div class="drawer-sec">
          <strong>🛠️ 工具附魔入口</strong>
          <div class="muted small">点击下方工具查看各自可用附魔明细</div>
          <div class="chip-wrap mt-sm">${ench.toolFamilies.map((f) => itemChipHtml(f.repId, 1, 24)).join('')}</div>
        </div>`);
    }
    const toolFam = findToolEnchantFamily(id);
    if (toolFam) {
      useBlocks.push(`
        <div class="drawer-sec box">
          <strong>✨ 可用附魔（火山锻造台）</strong>
          <div class="chip-wrap mt-sm">${itemChipHtml('(O)74', 1, 22)}${itemChipHtml('(O)848', toolFam.shardQty || 20, 22)}</div>
          <div class="ench-rule">随机获得，不与最近 2 次重复</div>
          ${renderEnchListHtml(toolFam.entries)}
        </div>`);
    }
    if (it.equip?.slot === 'weapon' && !['(W)47', '(W)53', '(W)66'].includes(id)) {
      const highTier = ['(W)4', '(W)23', '(W)29', '(W)62', '(W)63', '(W)64'].includes(id);
      useBlocks.push(`
        <div class="drawer-sec">
          <strong>🔥 火山附魔参考</strong>
          <div class="chip-wrap mt-sm">
            ${itemChipHtml('(O)74', 1, 24)}
            ${highTier ? '' : itemChipHtml('(O)852', 1, 24)}
          </div>
          ${highTier ? '<div class="muted small mt-sm">银河 / 无限武器不可洗龙牙固有附魔</div>' : '<div class="muted small mt-sm">≤15 级可先用龙牙洗固有词条，再用五彩石附魔</div>'}
        </div>`);
    }
    if (it.usedInUpgrade?.length) useBlocks.push(`<div class="drawer-sec"><strong>⬆️ 用于升级</strong><div class="chip-wrap">${it.usedInUpgrade.map((u) => itemChipHtml(u.id, u.qty, 24)).join('')}</div></div>`);
    if (it.usedInCook?.length) useBlocks.push(`<div class="drawer-sec"><strong>🍲 用于料理</strong><div class="chip-wrap">${it.usedInCook.map((uid) => itemChipHtml(uid, 1, 24)).join('')}</div></div>`);
    if (it.usedInCraft?.length) useBlocks.push(`<div class="drawer-sec"><strong>🧰 用于制造</strong><div class="chip-wrap">${it.usedInCraft.map((uid) => itemChipHtml(uid, 1, 24)).join('')}</div></div>`);
    if (it.usedInBuildings?.length) {
      useBlocks.push(`<div class="drawer-sec"><strong>🏗️ 用于建筑</strong><div class="chip-wrap">${it.usedInBuildings.map((u) => `<button type="button" class="wiki-chip" data-open-kind="building" data-open-id="${esc(u.id)}">🏠 ${esc(u.name)} <span class="chip-qty">×${u.qty}</span></button>`).join('')}</div></div>`);
    }
    if (it.usedInMachines?.length) {
      useBlocks.push(`<div class="drawer-sec"><strong>⚙️ 加工</strong><div class="chip-wrap">${it.usedInMachines.map((m) => {
        if (m.machineId === id) {
          const inEl = (m.inputId && ws.data.items?.[m.inputId]) ? itemChipHtml(m.inputId, 1, 24) : `<span class="pill">${esc(m.inputLabel || '')}</span>`;
          return `<span style="display:inline-flex;align-items:center;gap:.25rem;margin-right:.35rem">${inEl} → ${itemChipHtml(m.outputId, 1, 24)}${m.timeText ? `<span class="muted small">(${esc(m.timeText)})</span>` : ''}</span>`;
        }
        return `${itemChipHtml(m.machineId, 1, 24)} → ${itemChipHtml(m.outputId, 1, 24)}`;
      }).join('')}</div></div>`);
    }

    const giftBlocks = [];
    if ((ws.data.universalLoves || []).includes(id)) giftBlocks.push('<span class="pill ok">全镇通用最爱 (+80)</span>');
    if (it.lovedBy?.length) {
      giftBlocks.push(`<div class="mt-sm"><span class="muted small">最爱：</span><div class="chip-wrap">${it.lovedBy.map((v) => `<button type="button" class="wiki-chip" data-open-kind="villager" data-open-id="${esc(v.id)}">${esc(v.name)}</button>`).join('')}</div></div>`);
    }
    if (it.likedBy?.length) {
      giftBlocks.push(`<div class="mt-sm"><span class="muted small">喜欢：</span><div class="chip-wrap">${it.likedBy.map((v) => `<button type="button" class="wiki-chip" data-open-kind="villager" data-open-id="${esc(v.id)}">${esc(v.name)}</button>`).join('')}</div></div>`);
    }

    const leftCol = `${equipUpHtml}${qualityHtml}${srcBlocks.join('')}`.trim();
    const rightCol = `${useBlocks.join('')}${giftBlocks.length ? `<div class="drawer-sec"><strong>🎁 礼物关系</strong>${giftBlocks.join('')}</div>` : ''}`.trim();
    const bodyGrid = leftCol && rightCol
      ? `<div class="modal-grid-2"><div>${leftCol}</div><div>${rightCol}</div></div>`
      : `<div class="modal-single">${leftCol}${rightCol}</div>`;

    return `
      <div class="drawer-hero">
        ${spriteHtml(it.icon, 48)}
        <div>
          <h3 class="m-0">${esc(it.name)} ${it.catName ? `<span class="pill">${esc(it.catName)}</span>` : ''}</h3>
          <div class="muted small">${esc(it.en)}${it.price ? ` · 基础 ${it.price}g` : ''}</div>
          <p class="small mt-sm">${esc(it.desc || '')}</p>
        </div>
      </div>
      ${collectHtml}
      ${bodyGrid}`;
  }

  function renderVillagerDetail(vid) {
    const v = (ws.data.villagers || []).find((x) => x.id === vid);
    if (!v) return '<div class="muted">未找到该村民</div>';
    const p = getBoundPlayer();
    const f = p?.friendship?.[vid] || { hearts: 0, giftsThisWeek: 0 };
    const sched = resolveVillagerSchedule(v, ws.liveWorld, ws.schedMode);
    const schedKeys = Object.keys(v.schedules || {}).filter((k) => Array.isArray(v.schedules[k]));

    return `
      <div class="drawer-hero">
        ${spriteHtml(v.icon, 64)}
        <div>
          <h3 class="m-0">${esc(v.name)} ${v.marriageable ? '<span class="pill ok">可结婚</span>' : ''}</h3>
          <div class="muted small">🎂 ${esc(v.birthday)} · 居住：${esc(v.home)} · ❤️ ${f.hearts} 心 · 本周送礼 ${f.giftsThisWeek}/2</div>
          <div class="loc-pill mt-sm">📍 ${sched.current ? `${esc(sched.current.mapCn)} (${esc(sched.current.time)}起)` : '参见下方日程'}</div>
        </div>
      </div>
      <div class="modal-grid-2">
        <div>
          <div class="drawer-sec">
            <strong>❤️ 最爱礼物 (+80 好感)</strong>
            <div class="chip-wrap mt-sm">${v.loves.map((id) => itemChipHtml(id, 1)).join('') || '<span class="muted">无专属最爱</span>'}</div>
          </div>
          <div class="drawer-sec">
            <strong>💛 喜欢礼物 (+45 好感)</strong>
            <div class="chip-wrap mt-sm">${v.likes.map((id) => itemChipHtml(id, 1)).join('') || '<span class="muted">见通用喜欢</span>'}</div>
          </div>
        </div>
        <div>
          <div class="drawer-sec">
            <div class="panel-head">
              <strong>🕒 每日日程 (${esc(schedKeyCn(sched.key))})</strong>
              <select id="drawer-sched-sel">
                <option value="live" ${ws.schedMode === 'live' ? 'selected' : ''}>按当前时间自动匹配</option>
                ${schedKeys.map((k) => `<option value="${esc(k)}" ${ws.schedMode === k ? 'selected' : ''}>${esc(schedKeyCn(k))}</option>`).join('')}
              </select>
            </div>
            <div class="sched-list">
              ${sched.steps.map((st) => `<div class="sched-row ${sched.current === st ? 'now' : ''}"><strong>${esc(st.time)}</strong><span>${esc(st.mapCn)}</span></div>`).join('') || '<div class="muted small">全天固定在常驻点</div>'}
            </div>
          </div>
        </div>
      </div>`;
  }

  function renderBuildingDetail(bid) {
    const b = (ws.data.buildings || []).find((x) => x.id === bid);
    if (!b) return '<div class="muted">未找到该建筑</div>';
    const cnt = ws.progress?.farmBuildings?.[bid] || 0;
    return `
      <div class="drawer-hero">
        ${spriteHtml(b.icon, 80)}
        <div>
          <h3 style="margin:0">${esc(b.name)}</h3>
          <div class="muted small">${esc(b.builderCn)} · ${b.cost ? b.cost.toLocaleString() + 'g' : '免费'} · ${b.buildDays} 天 · 占地 ${esc(b.size)}</div>
          ${cnt > 0 ? `<div style="margin-top:.3rem"><span class="pill ok">农场已建 ${cnt}</span></div>` : ''}
          <p class="small" style="margin:.35rem 0 0">${esc(b.desc)}</p>
        </div>
      </div>
      ${b.upgradeFrom ? `<div class="drawer-sec"><strong>⬆️ 升级前置建筑</strong><div class="mt-sm"><button type="button" class="wiki-chip" data-open-kind="building" data-open-id="${esc(b.upgradeFrom)}">🏠 ${esc(b.upgradeFromCn || b.upgradeFrom)}</button></div></div>` : ''}
      <div class="drawer-sec">
        <strong>🧱 所需材料</strong>
        <div class="chip-wrap" style="margin-top:.35rem">${b.materials.map((m) => itemChipHtml(m.id, m.qty)).join('') || '<span class="muted">无材料要求</span>'}</div>
      </div>`;
  }

  function renderCategoryDetail(catKey) {
    const raw = catKey.replace(/^cat:/, '');
    const cat = ws.data.categories?.[raw] || { name: catKey, desc: '' };
    const catNum = Number(raw);
    const matches = Object.values(ws.data.items || {}).filter((it) => it.category === catNum).slice(0, 40);
    return `
      <h3>📦 ${esc(cat.name)}</h3>
      <p class="muted small">${esc(cat.desc)}</p>
      <div class="drawer-sec"><strong>可用物品举例</strong><div class="chip-wrap" style="margin-top:.35rem">${matches.map((it) => itemChipHtml(it.id, 1)).join('')}</div></div>`;
  }

  function openWikiDetail(kind, id, reset = false) {
    if (!ws.data) return;
    let title = id;
    if (kind === 'item') title = ws.data.items[id]?.name || id;
    else if (kind === 'villager') title = (ws.data.villagers || []).find((x) => x.id === id)?.name || id;
    else if (kind === 'building') title = (ws.data.buildings || []).find((x) => x.id === id)?.name || id;
    else if (kind === 'category') title = ws.data.categories?.[id.replace(/^cat:/, '')]?.name || id;

    if (reset) ws.drawerStack = [];
    ws.drawerStack.push({ kind, id, title });
    if (kind === 'villager') ws.schedMode = 'live';
    renderDrawer();
  }

  /* ---------------------------------------------------------------- global instant search */

  function onGlobalSearch(q) {
    const pop = $('wiki-search-pop');
    if (!pop) return;
    const s = q.trim().toLowerCase();
    if (!s || !ws.data) {
      pop.hidden = true;
      return;
    }
    const hits = [];
    for (const v of ws.data.villagers || []) {
      if (`${v.name} ${v.id}`.toLowerCase().includes(s)) {
        hits.push({ kind: 'villager', id: v.id, name: v.name, sub: '村民', icon: v.icon });
      }
      if (hits.length >= 16) break;
    }
    for (const b of ws.data.buildings || []) {
      if (`${b.name} ${b.id}`.toLowerCase().includes(s)) {
        hits.push({ kind: 'building', id: b.id, name: b.name, sub: `建筑 · ${b.cost}g`, icon: b.icon });
      }
      if (hits.length >= 16) break;
    }
    for (const it of Object.values(ws.data.items || {})) {
      if (`${it.name} ${it.en}`.toLowerCase().includes(s)) {
        hits.push({ kind: 'item', id: it.id, name: it.name, sub: it.price ? `${it.price}g` : '物品', icon: it.icon });
      }
      if (hits.length >= 18) break;
    }
    if (!hits.length) {
      pop.innerHTML = '<div class="muted small" style="padding:.5rem">无匹配结果</div>';
      pop.hidden = false;
      return;
    }
    pop.innerHTML = hits.map((h) => `
      <button type="button" class="pop-item" data-open-kind="${esc(h.kind)}" data-open-id="${esc(h.id)}">
        ${spriteHtml(h.icon, 22)}<span>${esc(h.name)}</span><span class="muted small">${esc(h.sub)}</span>
      </button>`).join('');
    pop.hidden = false;
  }

  /* ---------------------------------------------------------------- event wiring */

  function bindWikiEvents() {
    $('wiki-player-select')?.addEventListener('change', (ev) => {
      ws.boundUid = ev.target.value;
      localStorage.setItem(BIND_KEY, ws.boundUid);
      renderView();
      if (ws.drawerStack.length) renderDrawer();
    });
    $('btn-progress-refresh')?.addEventListener('click', () => window.refreshWikiProgress(true));
    $('wiki-global-search')?.addEventListener('input', (ev) => onGlobalSearch(ev.target.value));
    $('wiki-search-pop')?.addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-open-kind]');
      if (!b) return;
      $('wiki-search-pop').hidden = true;
      openWikiDetail(b.dataset.openKind, b.dataset.openId, true);
    });
    document.addEventListener('click', (ev) => {
      if (!ev.target.closest('.wiki-search-box')) {
        const pop = $('wiki-search-pop');
        if (pop) pop.hidden = true;
      }
    });

    $('wiki-subtabs')?.addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-subtab]');
      if (!b) return;
      ws.subtab = b.dataset.subtab;
      renderView();
    });

    $('tab-calendar')?.addEventListener('click', async (ev) => {
      const openEl = ev.target.closest('[data-open-kind]');
      if (openEl) return openWikiDetail(openEl.dataset.openKind, openEl.dataset.openId, true);

      const missCard = ev.target.closest('[data-miss-cat]');
      if (missCard) { ws.missingCat = missCard.dataset.missCat; return renderView(); }

      const jumpEl = ev.target.closest('[data-jump-tab]');
      if (jumpEl) {
        return window.wikiJumpToTab(jumpEl.dataset.jumpTab, { onlyMissing: jumpEl.dataset.onlyMissing === '1' });
      }
      const shopLink = ev.target.closest('[data-open-shop]');
      if (shopLink) {
        return window.openShopInWiki(shopLink.dataset.openShop);
      }

      const calSeason = ev.target.closest('[data-cal-season]');
      if (calSeason) {
        ws.calSeason = calSeason.dataset.calSeason;
        ws.calSelectedDay = null;
        const d = await wApi('/api/calendar?season=' + encodeURIComponent(ws.calSeason));
        if (d.ok) ws.calendar = d;
        return renderView();
      }
      const calDay = ev.target.closest('[data-cal-day]');
      if (calDay) { ws.calSelectedDay = Number(calDay.dataset.calDay); return renderView(); }

      const vilF = ev.target.closest('[data-vil-filter]');
      if (vilF) { ws.vilFilter = vilF.dataset.vilFilter; return renderView(); }

      const bldF = ev.target.closest('[data-bld-filter]');
      if (bldF) { ws.bldFilter = bldF.dataset.bldFilter; return renderView(); }

      const cookSt = ev.target.closest('[data-cook-status]');
      if (cookSt) { ws.cookStatus = cookSt.dataset.cookStatus; return renderView(); }

      const craftSt = ev.target.closest('[data-craft-status]');
      if (craftSt) { ws.craftStatus = craftSt.dataset.craftStatus; return renderView(); }

      const eqK = ev.target.closest('[data-equip-kind]');
      if (eqK) { ws.equipKind = eqK.dataset.equipKind; return renderView(); }

      const crS = ev.target.closest('[data-crop-season]');
      if (crS) { ws.cropSeason = crS.dataset.cropSeason; return renderView(); }
      if (ev.target.closest('[data-crop-miss]')) { ws.cropOnlyMissing = !ws.cropOnlyMissing; return renderView(); }

      const fiS = ev.target.closest('[data-fish-season]');
      if (fiS) { ws.fishSeason = fiS.dataset.fishSeason; return renderView(); }
      if (ev.target.closest('[data-fish-miss]')) { ws.fishOnlyMissing = !ws.fishOnlyMissing; return renderView(); }

      const artM = ev.target.closest('[data-art-mode]');
      if (artM) { ws.artMode = artM.dataset.artMode; return renderView(); }

      const musF = ev.target.closest('[data-mus-filter]');
      if (musF) { ws.musFilter = musF.dataset.musFilter; return renderView(); }

      const shId = ev.target.closest('[data-shop-id]');
      if (shId) { ws.shopId = shId.dataset.shopId; return renderView(); }
      if (ev.target.closest('[data-shop-all]')) { ws.shopSearchAll = !ws.shopSearchAll; return renderView(); }
      const shLoc = ev.target.closest('[data-shop-locate]');
      if (shLoc) {
        const [zoneId, shopId] = shLoc.dataset.shopLocate.split('|');
        if (window.openAtlasLocation) window.openAtlasLocation(zoneId, shopId);
      }
    });

    $('tab-calendar')?.addEventListener('change', (ev) => {
      if (ev.target.id === 'cook-buff-sel') { ws.cookBuff = ev.target.value; renderView(); }
      else if (ev.target.id === 'cook-verdict-sel') { ws.cookVerdict = ev.target.value; renderView(); }
      else if (ev.target.id === 'cook-sort-sel') { ws.cookSort = ev.target.value; renderView(); }
    });

    function applySearchInput(el) {
      const id = el.id;
      const val = el.value;
      if (id === 'vil-search-input') ws.vilQuery = val;
      else if (id === 'cook-search-input') ws.cookQuery = val;
      else if (id === 'craft-search-input') ws.craftQuery = val;
      else if (id === 'equip-search-input') ws.equipQuery = val;
      else if (id === 'crop-search-input') ws.cropQuery = val;
      else if (id === 'fish-search-input') ws.fishQuery = val;
      else if (id === 'art-search-input') ws.artQuery = val;
      else if (id === 'mus-search-input') ws.musQuery = val;
      else if (id === 'shop-search-input') ws.shopQuery = val;
      else return;
      renderBodyOnly();
    }

    $('tab-calendar')?.addEventListener('compositionstart', () => { ws.composing = true; });
    $('tab-calendar')?.addEventListener('compositionend', (ev) => {
      ws.composing = false;
      applySearchInput(ev.target);
    });
    $('tab-calendar')?.addEventListener('input', (ev) => {
      if (ev.isComposing || ws.composing) return;
      applySearchInput(ev.target);
    });

    $('wiki-modal-backdrop')?.addEventListener('click', (ev) => {
      if (ev.target.id === 'wiki-modal-backdrop') closeDrawer();
    });
    $('wiki-modal')?.addEventListener('click', (ev) => {
      if (ev.target.id === 'drawer-close-btn') return closeDrawer();
      if (ev.target.id === 'drawer-back-btn') {
        ws.drawerStack.pop();
        return renderDrawer();
      }
      const crumb = ev.target.closest('[data-crumb-idx]');
      if (crumb) {
        const idx = Number(crumb.dataset.crumbIdx);
        ws.drawerStack = ws.drawerStack.slice(0, idx + 1);
        return renderDrawer();
      }
      const openEl = ev.target.closest('[data-open-kind]');
      if (openEl) openWikiDetail(openEl.dataset.openKind, openEl.dataset.openId, false);
    });
    $('wiki-modal')?.addEventListener('change', (ev) => {
      if (ev.target.id === 'drawer-sched-sel') {
        ws.schedMode = ev.target.value;
        renderDrawer();
      }
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && ws.drawerStack.length) closeDrawer();
    });
  }

  /* ---------------------------------------------------------------- public bridges */

  window.preloadWiki = () => ensureLoaded(false);
  window.loadWikiTab = async () => {
    await ensureLoaded(false);
    renderView();
  };
  window.refreshWikiProgress = async (force = false) => {
    await ensureLoaded(force);
    if (!$('tab-calendar').hidden) renderView();
    if (ws.drawerStack.length) renderDrawer();
  };
  window.onWorldTick = (st) => {
    ws.liveWorld = st?.world || null;
    if (!$('tab-calendar').hidden && ws.subtab === 'villagers') renderView();
    if (ws.drawerStack.length && ws.drawerStack[ws.drawerStack.length - 1].kind === 'villager') renderDrawer();
  };
  window.setWikiLiveWorld = (w) => { ws.liveWorld = w || null; };
  window.openShopInWiki = async (shopId) => {
    await ensureLoaded(false);
    ws.subtab = 'shops';
    if (shopId) ws.shopId = shopId;
    const tabBtn = document.querySelector('.tabs [data-tab="calendar"]');
    if (tabBtn && $('tab-calendar').hidden) tabBtn.click();
    else renderView();
  };
  window.wikiLookupByName = (cnName) => {
    if (!ws.data || !cnName) return null;
    const clean = String(cnName).trim();
    const id = ws.data.nameIndex?.[clean];
    return id ? ws.data.items?.[id] || null : null;
  };
  window.wikiSpriteHtml = spriteHtml;
  window.openWikiDetail = (kind, id) => openWikiDetail(kind, id, true);
  window.getWikiContext = () => ({
    data: ws.data,
    progress: ws.progress,
    liveWorld: ws.liveWorld,
    boundPlayer: getBoundPlayer(),
    ensureLoaded: () => ensureLoaded(false),
    openDetail: openWikiDetail,
    spriteHtml,
    itemChipHtml,
    resolveVillagerSchedule,
    esc,
  });
  window.wikiJumpToTab = async (subtab, opts = {}) => {
    await ensureLoaded(false);
    ws.subtab = subtab;
    if (opts.onlyMissing) {
      if (subtab === 'crops') ws.cropOnlyMissing = true;
      else if (subtab === 'fish') ws.fishOnlyMissing = true;
      else if (subtab === 'cooking') ws.cookStatus = 'learned';
      else if (subtab === 'crafting') ws.craftStatus = 'learned';
      else if (subtab === 'museum') ws.musFilter = 'missing';
    }
    const tabBtn = document.querySelector('.tabs [data-tab="calendar"]');
    if (tabBtn && $('tab-calendar').hidden) tabBtn.click();
    else renderView();
  };

  bindWikiEvents();
})();
