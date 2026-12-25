(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const PLANNER_TABS = [
    { id: 'calc', label: '🌱 种植计算器' },
    { id: 'atlas', label: '🗺️ 地图百科' },
    { id: 'storage', label: '📦 实时仓库' },
    { id: 'draft', label: '🌾 农场草图' },
  ];

  const WEEKDAY_EN = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const WEEKDAY_CN = { Mon: '周一', Tue: '周二', Wed: '周三', Thu: '周四', Fri: '周五', Sat: '周六', Sun: '周日' };

  const FERT_OPTS = [
    { id: 'none', label: '无肥料', qTier: 0, speed: 0 },
    { id: 'basic', label: '初级肥料', qTier: 1, speed: 0 },
    { id: 'quality', label: '优质肥料', qTier: 2, speed: 0 },
    { id: 'deluxe', label: '顶级肥料', qTier: 3, speed: 0 },
    { id: 'sg1', label: '初级生长激素 (-10%)', qTier: 0, speed: 0.10 },
    { id: 'sg2', label: '高级生长激素 (-25%)', qTier: 0, speed: 0.25 },
    { id: 'sg3', label: '顶级生长激素 (-33%)', qTier: 0, speed: 0.33 },
  ];

  const ps = {
    subtab: 'calc',
    calcInitedFromLive: false,
    season: '春',
    days: 28,
    tiles: 100,
    farmingLvl: 10,
    fert: 'none',
    process: 'raw',
    tiller: false,
    agriculturist: false,
    artisan: false,
    includeSeedCost: true,
    hideUnreachable: true,
    sort: 'gpd',
    calcQuery: '',
    selectedCrops: new Set(),
    onlySelected: false,
    expandedCrops: new Set(),
    // Atlas state (2-level Pokédex-style map)
    atlasTab: 'mainland', // 'mainland' | 'island' | 'shops' | 'extra'
    atlasLevel: 'world',  // 'world' | 'zone'
    selectedZone: 'Town',
    farmTypeOverride: '',
    activePinIdx: 0,
    mapZoom: 100,
    lightbox: null, // { img, title, pins, exits, activeIdx }
    lbZoom: 1,
    lbTx: 0,
    lbTy: 0,
    lbShowMarkers: true,
    lbDragging: false,
    lbMoved: false,
    lbStartX: 0,
    lbStartY: 0,
    lbOrigTx: 0,
    lbOrigTy: 0,
    exploreSub: 'stardrops', // 'stardrops' | 'rarecrows' | 'walnuts' | 'mines'
    walnutQuery: '',
    shopFilter: 'all',
    composing: false,
    // Phase 2: Live Storage state
    stLoc: 'Farm',
    stLoading: false,
    stData: null,
    stError: '',
    stSelectedXY: null,
    stSyncColor: false,
    stColorEdit: null,
    stRuleTab: 'buckets',
    stItemQuery: '',
    stOrganizeRes: null,
    stCanvas: null,
    stCam: null,
    stEditRule: null,
    stInspectItem: null,
    stBucketModal: null,
    stBucketSub: '',
    stBucketQuery: '',
    stBucketTab: 'box_missing',
    stPresetModal: false,
    stPresetMode: 'workshop',
    stPresetOnlyUnbound: false,
    stPresetSyncColor: true,
    stPresetChecked: null,
    stPresetPlan: null,
    stPreviewModal: false,
    stPreviewSelXY: null,
    stPreviewFilter: 'all',
    stPreviewTab: 'chest',
    stPreviewCanvas: null,
  };

  function getCtx() {
    return window.getWikiContext ? window.getWikiContext() : null;
  }

  function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, (c) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function parseGameDay(ctx) {
    const w = ctx?.liveWorld;
    if (w && w.season && ['春', '夏', '秋', '冬'].includes(w.season) && w.day) {
      return { season: w.season, day: Number(w.day), time: w.time || '' };
    }
    const gd = ctx?.progress?.gameDay || '';
    const m = gd.match(/(\d+)年([春夏秋冬])(\d+)日/);
    if (m) return { season: m[2], day: Number(m[3]), time: '' };
    return null;
  }

  function syncCalcFromLive(force = false) {
    const ctx = getCtx();
    if (!ctx) return;
    if (ps.calcInitedFromLive && !force) return;
    const gd = parseGameDay(ctx);
    if (gd) {
      ps.season = gd.season;
      ps.days = Math.max(1, 28 - gd.day);
      ps.calcInitedFromLive = true;
    }
    const p = ctx.boundPlayer;
    if (p) {
      if (p.skills && typeof p.skills.farming === 'number') ps.farmingLvl = p.skills.farming;
      const profs = new Set(p.professions || []);
      ps.tiller = profs.has(1);
      ps.artisan = profs.has(4);
      ps.agriculturist = profs.has(5);
    }
  }

  function liveWeekdayEn(w, ctx) {
    const d = Number(w?.day || parseGameDay(ctx)?.day || 1);
    return WEEKDAY_EN[d % 7];
  }

  function shopStatusBadge(shop, w, progress) {
    const ctx = getCtx();
    const gd = parseGameDay(ctx);
    const season = w?.season || gd?.season || '';
    const dayNum = Number(w?.day || gd?.day || 1);
    if (shop.scheduleType === 'bookseller' || shop.id === 'Bookseller') {
      const bDays = (season && progress?.booksellerDays?.[season]) || [];
      if (bDays.includes(dayNum)) return { open: true, text: `今日出摊（本季 ${bDays.join('、')} 日）`, cls: 'ok' };
      if (bDays.length) return { open: false, text: `未出摊（本季 ${bDays.join('、')} 日）`, cls: 'warn' };
      return { open: false, text: '每季随机2天（看日历气球）', cls: 'miss' };
    }
    const wd = WEEKDAY_EN[dayNum % 7];
    const cc = Boolean(progress?.ccCompleted);
    if (shop.openDays && shop.openDays.length) {
      const open = shop.openDays.includes(wd);
      return open
        ? { open: true, text: '今日摆摊', cls: 'ok' }
        : { open: false, text: `休市 (${shop.openDays.map((d) => WEEKDAY_CN[d]).join('/')})`, cls: 'miss' };
    }
    let closed = shop.closed || [];
    if (shop.closedBeforeCC || shop.closedAfterCC) {
      closed = cc ? (shop.closedAfterCC || []) : (shop.closedBeforeCC || []);
    }
    if (closed.includes(wd)) {
      return { open: false, text: `今日歇业 (${WEEKDAY_CN[wd]})`, cls: 'warn' };
    }
    return { open: true, text: '今日营业', cls: 'ok' };
  }

  /* ---------------------------------------------------------------- Crop Profit Calculator (SDV 1.6) */

  function qualityExpectedMultiplier(lvl, fertTier) {
    const L = Math.max(0, Math.min(14, Number(lvl) || 0));
    const F = Number(fertTier) || 0;
    const pGold = Math.min(1, 0.2 * (L / 10) + 0.2 * F * ((L + 2) / 12) + 0.01);
    let rem = 1.0;
    let pIrid = 0;
    if (F === 3) {
      pIrid = pGold / 2;
      rem -= pIrid;
    }
    const gProb = Math.min(rem, pGold);
    rem -= gProb;
    const sRaw = Math.min(0.75, pGold * 2);
    const sProb = F === 3 ? rem : Math.min(rem, sRaw);
    const nProb = Math.max(0, rem - sProb);
    return nProb * 1.0 + sProb * 1.25 + gProb * 1.5 + pIrid * 2.0;
  }

  function processInfo(it, mode, artisan) {
    const base = Number(it.price || 0);
    const cat = Number(it.category || 0);
    const artMult = artisan ? 1.4 : 1.0;
    const id = it.id;

    if (mode === 'keg') {
      if (id === '(O)262') return { unit: Math.floor(200 * artMult), days: 1, batch: 1, label: '小桶 (啤酒)' };
      if (id === '(O)304') return { unit: Math.floor(300 * artMult), days: 2, batch: 1, label: '小桶 (淡啤)' };
      if (id === '(O)433') return { unit: 30, days: 0.1, batch: 5, label: '小桶 (咖啡)' };
      if (id === '(O)815') return { unit: Math.floor(100 * artMult), days: 1, batch: 1, label: '小桶 (绿茶)' };
      if (cat === -79) return { unit: Math.floor(base * 3 * artMult), days: 7, batch: 1, label: '小桶 (果酒)' };
      return { unit: Math.floor(base * 2.25 * artMult), days: 4, batch: 1, label: '小桶 (果汁)' };
    }
    if (mode === 'jar') {
      return { unit: Math.floor((base * 2 + 50) * artMult), days: 3, batch: 1, label: '罐头瓶' };
    }
    if (mode === 'dehydrator') {
      if (id === '(O)398') return { unit: Math.floor((600 / 5) * artMult), days: 1, batch: 5, label: '烘干机 (葡萄干)' };
      if (cat === -79) return { unit: Math.floor(((base * 7.5 + 25) / 5) * artMult), days: 1, batch: 5, label: '烘干机 (果干)' };
      return null;
    }
    return { unit: base, days: 0, batch: 1, label: '直接出货' };
  }

  function calcCropRow(it) {
    const c = it.crop;
    if (!c) return null;
    const endless = ps.season === '温室' || ps.season === '姜岛';
    if (!endless && !(c.seasons || []).includes(ps.season)) return null;

    const specialSeed = !c.seedPrice || c.seedPrice <= 0;
    if (specialSeed && !['(O)454', '(O)417', '(O)815'].includes(it.id)) return null;

    const fertObj = FERT_OPTS.find((f) => f.id === ps.fert) || FERT_OPTS[0];
    const speedBonus = fertObj.speed + (ps.agriculturist ? 0.10 : 0);
    const daysRemoved = speedBonus > 0 ? Math.ceil(c.growthDays * speedBonus - 1e-9) : 0;
    const firstDays = Math.max(1, c.growthDays - daysRemoved);
    const days = Math.max(1, Number(ps.days) || 28);

    let harvests = 0;
    if (!endless) {
      if (firstDays <= days) {
        harvests = c.regrowDays ? 1 + Math.floor((days - firstDays) / c.regrowDays) : Math.floor(days / firstDays);
      }
    } else if (firstDays <= days) {
      harvests = c.regrowDays ? 1 + Math.floor((days - firstDays) / c.regrowDays) : Math.floor(days / firstDays);
    }

    if (ps.hideUnreachable && harvests <= 0) return null;

    const minStack = Number(c.harvestMin || 1);
    const maxStack = Number(c.harvestMax || 1);
    const totalDropPerHarvest = (minStack + maxStack) / 2 + Number(c.extraChance || 0);

    const seedCostPerTile = ps.includeSeedCost ? Number(c.seedPrice || 0) : 0;
    const replants = c.regrowDays ? (harvests > 0 ? 1 : 0) : harvests;
    const totalSeedCost = seedCostPerTile * replants * ps.tiles;

    const qMult = qualityExpectedMultiplier(ps.farmingLvl, fertObj.qTier);
    const tillerMult = ps.tiller ? 1.1 : 1.0;
    const rawPerHarvest = it.price * qMult * tillerMult + it.price * tillerMult * Math.max(0, totalDropPerHarvest - 1);
    const rawAvgUnit = rawPerHarvest / Math.max(1, totalDropPerHarvest);

    const methods = ['raw', 'keg', 'jar', 'dehydrator'].map((mKey) => {
      if (mKey === 'raw') {
        const gross = Math.round(harvests * rawPerHarvest * ps.tiles);
        const net = Math.round(gross - totalSeedCost);
        return { key: 'raw', label: '直接出货', procDays: 0, unitPrice: Number(rawAvgUnit.toFixed(1)), deltaPerUnit: 0, net, machineGpd: null, needMachines: 0 };
      }
      const pi = processInfo(it, mKey, ps.artisan);
      if (!pi) return null;
      const gross = Math.round(harvests * totalDropPerHarvest * pi.unit * ps.tiles);
      const net = Math.round(gross - totalSeedCost);
      const deltaPerUnit = Number((pi.unit - rawAvgUnit).toFixed(1));
      const machineGpd = Number(((deltaPerUnit * pi.batch) / Math.max(0.1, pi.days)).toFixed(1));
      const totalCrops = harvests * totalDropPerHarvest * ps.tiles;
      const needMachines = Math.ceil((totalCrops * pi.days) / (Math.max(1, days) * pi.batch));
      return { key: mKey, label: pi.label, procDays: pi.days, unitPrice: pi.unit, deltaPerUnit, net, machineGpd, needMachines };
    }).filter(Boolean);

    const bestNetM = methods.reduce((a, b) => (b.net > a.net ? b : a), methods[0]);
    const procOnly = methods.filter((m) => m.key !== 'raw' && m.machineGpd > 0);
    const bestEffM = procOnly.length ? procOnly.reduce((a, b) => (b.machineGpd > a.machineGpd ? b : a), procOnly[0]) : null;

    const curM = methods.find((m) => m.key === ps.process) || methods[0];
    const procNote = ps.process !== 'raw' && !methods.some((m) => m.key === ps.process) ? '不可烘干(按生卖)' : '';
    const gpd = Number((curM.net / Math.max(1, days) / Math.max(1, ps.tiles)).toFixed(2));
    const roi = totalSeedCost > 0 ? Math.round((curM.net / totalSeedCost) * 100) : null;

    return { it, c, firstDays, harvests, totalSeedCost, net: curM.net, gpd, roi, procNote, methods, bestNetM, bestEffM };
  }

  function renderProcSubTable(r) {
    const mRows = r.methods.map((m) => {
      const tags = [];
      if (m.key === r.bestNetM?.key) tags.push('<span class="st-tag done">🏆 最高总净利</span>');
      if (r.bestEffM && m.key === r.bestEffM.key) tags.push('<span class="st-tag learned">⚡ 最高日产效率</span>');
      const deltaTxt = m.key === 'raw' ? '—' : `${m.deltaPerUnit >= 0 ? '+' : ''}${m.deltaPerUnit}g`;
      return `
        <tr>
          <td><strong>${esc(m.label)}</strong></td>
          <td>${m.procDays > 0 ? m.procDays + ' 天' : '即时'}</td>
          <td>${m.unitPrice}g</td>
          <td class="${m.deltaPerUnit >= 0 ? 'pos-val' : 'neg-val'}">${deltaTxt}</td>
          <td><strong>${m.net.toLocaleString()}g</strong></td>
          <td>${m.machineGpd != null ? `${m.machineGpd} g/天/台` : '—'}</td>
          <td>${m.needMachines > 0 ? `约 ${m.needMachines} 台` : '—'}</td>
          <td>${tags.join(' ') || '<span class="muted small">—</span>'}</td>
        </tr>`;
    }).join('');
    return `
      <tr class="sub-proc-row">
        <td colspan="8">
          <table class="sub-proc-table">
            <thead><tr><th>加工方式</th><th>耗时</th><th>单件折合</th><th>较直卖增值</th><th>总净利 (${ps.tiles}格)</th><th>单机日均增值</th><th>不积压需机器</th><th>推荐</th></tr></thead>
            <tbody>${mRows}</tbody>
          </table>
        </td>
      </tr>`;
  }

  function renderCalcBody(ctx) {
    const items = Object.values(ctx.data.items || {}).filter((it) => it.crop);
    const q = ps.calcQuery.trim().toLowerCase();
    let rows = items.map(calcCropRow).filter(Boolean);
    if (q) rows = rows.filter((r) => `${r.it.name} ${r.it.en}`.toLowerCase().includes(q));
    if (ps.onlySelected && ps.selectedCrops.size > 0) {
      rows = rows.filter((r) => ps.selectedCrops.has(r.it.id));
    }

    const sorters = {
      gpd: (a, b) => b.gpd - a.gpd || b.net - a.net,
      net: (a, b) => b.net - a.net,
      roi: (a, b) => (b.roi ?? 99999) - (a.roi ?? 99999),
      harvests: (a, b) => b.harvests - a.harvests || b.gpd - a.gpd,
    };
    rows.sort(sorters[ps.sort] || sorters.gpd);

    const p = ctx.boundPlayer;
    const gd = parseGameDay(ctx);
    const best = rows[0];
    const profTags = [];
    if (ps.tiller) profTags.push('农耕人+10%');
    if (ps.agriculturist) profTags.push('农业学家-10%生长');
    if (ps.artisan) profTags.push('工匠+40%加工');

    const trs = rows.map((r) => {
      const sel = ps.selectedCrops.has(r.it.id);
      const exp = ps.onlySelected || ps.expandedCrops.has(r.it.id);
      const mainRow = `
        <tr>
          <td><input type="checkbox" class="calc-pick" data-pick-crop="${esc(r.it.id)}" ${sel ? 'checked' : ''} title="勾选参与多选对比"></td>
          <td class="col-item">
            <button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(r.it.id)}">
              ${ctx.spriteHtml(r.it.icon, 26)}<strong>${esc(r.it.name)}</strong>
            </button>
            ${r.procNote ? `<span class="st-tag miss">${esc(r.procNote)}</span>` : ''}
          </td>
          <td>${r.firstDays}天${r.c.regrowDays ? ` / 每${r.c.regrowDays}天` : ''}</td>
          <td><strong>${r.harvests}</strong> 茬</td>
          <td>${r.totalSeedCost.toLocaleString()}g</td>
          <td class="${r.net >= 0 ? 'pos-val' : 'neg-val'}"><strong>${r.net.toLocaleString()}g</strong></td>
          <td><span class="pill ok">${r.gpd} g/天/格</span></td>
          <td><button type="button" class="btn small ghost" data-exp-crop="${esc(r.it.id)}">${exp ? '收起 ▴' : '加工对比 ▾'}</button></td>
        </tr>`;
      return exp ? mainRow + renderProcSubTable(r) : mainRow;
    }).join('');

    const summary = `
      <div class="panel calc-summary">
        <div>
          <span class="muted small">当前同步：</span>
          <strong>${esc(p ? p.name : '未绑定')}</strong>
          <span class="muted small">(${gd ? `${gd.season}${gd.day}日` : '—'} · ${profTags.length ? profTags.join(' / ') : '无加成职业'})</span>
        </div>
        <div>
          ${best ? `<span class="muted small">最优推荐：</span><strong>${esc(best.it.name)}</strong> <span class="pill ok">${best.gpd} g/天/格 · 净利 ${best.net.toLocaleString()}g</span>` : '<span class="muted small">当前条件下无可收获作物</span>'}
        </div>
      </div>`;

    return summary + (rows.length
      ? `<div class="table-wrap"><table><thead><tr><th>选</th><th>作物</th><th>首熟 / 再生</th><th>可收</th><th>种子总价</th><th>预计净利 (${ps.tiles}格)</th><th>日均/格</th><th>加工</th></tr></thead><tbody>${trs}</tbody></table></div>`
      : '<div class="panel muted">当前条件下没有匹配的作物，可调整天数或清空筛选试试。</div>');
  }

  function renderCalcSubtab() {
    syncCalcFromLive(false);
    const ctx = getCtx();
    if (!ctx?.data) return '<div class="panel muted">正在加载图鉴数据…</div>';
    const gd = parseGameDay(ctx);
    const remLive = gd ? Math.max(1, 28 - gd.day) : 28;

    return `
      <div class="panel calc-controls">
        <div class="calc-row">
          <div class="btn-group">
            ${['春', '夏', '秋', '冬', '温室', '姜岛'].map((s) => (
              `<button type="button" class="btn small ${ps.season === s ? 'active' : ''}" data-calc-season="${s}">${s}</button>`
            )).join('')}
          </div>
          <label class="calc-field">天数 <input id="calc-days" type="number" min="1" max="224" value="${ps.days}"></label>
          <div class="btn-group">
            <button type="button" class="btn small ghost" data-calc-days="${remLive}">本季剩余(${remLive}天)</button>
            <button type="button" class="btn small ghost" data-calc-days="28">整季(28)</button>
            <button type="button" class="btn small ghost" data-calc-days="56">双季(56)</button>
          </div>
          <label class="calc-field">格数 <input id="calc-tiles" type="number" min="1" max="5000" value="${ps.tiles}"></label>
          <label class="calc-field">耕种Lv <input id="calc-lvl" type="number" min="0" max="14" value="${ps.farmingLvl}"></label>
          <button type="button" class="btn small ghost" id="btn-calc-sync" title="同步当前游戏季节/剩余天数与绑定角色职业">↻ 同步游戏</button>
        </div>
        <div class="calc-row mt-sm">
          <select id="calc-fert">${FERT_OPTS.map((f) => `<option value="${f.id}" ${ps.fert === f.id ? 'selected' : ''}>肥料: ${f.label}</option>`).join('')}</select>
          <div class="btn-group">
            ${[['raw', '直接出货'], ['keg', '小桶酿酒'], ['jar', '罐头瓶'], ['dehydrator', '1.6烘干机']].map(([k, l]) => (
              `<button type="button" class="btn small ${ps.process === k ? 'active' : ''}" data-calc-proc="${k}">${l}</button>`
            )).join('')}
          </div>
          <select id="calc-sort">
            <option value="gpd" ${ps.sort === 'gpd' ? 'selected' : ''}>按日均/格↓</option>
            <option value="net" ${ps.sort === 'net' ? 'selected' : ''}>按总净利↓</option>
            <option value="roi" ${ps.sort === 'roi' ? 'selected' : ''}>按收益率↓</option>
            <option value="harvests" ${ps.sort === 'harvests' ? 'selected' : ''}>按收获茬数↓</option>
          </select>
          <input id="calc-search" class="search-input" type="search" value="${esc(ps.calcQuery)}" placeholder="搜作物名筛选对比…">
          <button type="button" class="btn small ${ps.onlySelected ? 'active' : ''}" id="btn-calc-pk">仅看已选 PK (${ps.selectedCrops.size})</button>
          ${ps.selectedCrops.size ? '<button type="button" class="btn small ghost" id="btn-calc-clear">清空已选</button>' : ''}
        </div>
        <div class="calc-checks mt-sm">
          <label><input type="checkbox" id="calc-tiller" ${ps.tiller ? 'checked' : ''}> 农耕人(+10%)</label>
          <label><input type="checkbox" id="calc-agri" ${ps.agriculturist ? 'checked' : ''}> 农业学家(-10%生长)</label>
          <label><input type="checkbox" id="calc-art" ${ps.artisan ? 'checked' : ''}> 工匠(+40%加工)</label>
          <label><input type="checkbox" id="calc-seedcost" ${ps.includeSeedCost ? 'checked' : ''}> 扣种子成本</label>
          <label><input type="checkbox" id="calc-hide" ${ps.hideUnreachable ? 'checked' : ''}> 隐藏来不及成熟</label>
        </div>
      </div>
      <div id="calc-list-body">${renderCalcBody(ctx)}</div>`;
  }

  /* ---------------------------------------------------------------- 2-Level Pokédex-Style World Atlas */

  function localVillagersInZone(zone, ctx) {
    const mapSet = new Set(zone.mapKeys || []);
    const list = [];
    for (const v of ctx.data.villagers || []) {
      const sched = ctx.resolveVillagerSchedule(v, ctx.liveWorld, 'live');
      if (sched?.current && mapSet.has(sched.current.map)) {
        list.push({ v, mapCn: sched.current.mapCn, time: sched.current.time });
      }
    }
    return list;
  }

  function resolveZone(wa, ctx, zone) {
    if (!zone || zone.id !== 'Farm') return zone;
    const ft = ps.farmTypeOverride || ctx.progress?.farmType || '5';
    const meta = wa.farmTypes?.[ft] || wa.farmTypes?.['5'];
    if (!meta) return zone;
    return {
      ...zone,
      name: `自家农场 · ${meta.name}`,
      mapImg: meta.mapImg,
      desc: meta.desc,
      subPoints: meta.subPoints || zone.subPoints,
      activeFarmType: ft,
    };
  }

  function renderAtlasMapView(wa, ctx) {
    const zones = wa.zones || [];
    const shops = ctx.data.shops || [];
    const w = ctx.liveWorld;
    const gd = parseGameDay(ctx);
    const season = gd?.season || '春';
    const isIsland = ps.atlasTab === 'island';
    const groupZones = zones.filter((z) => z.group === (isIsland ? 'island' : 'mainland'));

    const isWorld = ps.atlasLevel === 'world';
    const rawZone = groupZones.find((z) => z.id === ps.selectedZone) || groupZones[0];
    const curZone = resolveZone(wa, ctx, rawZone);
    const mapImg = isWorld
      ? (isIsland ? '/static/img/maps/island_map.png' : '/static/img/maps/world.png')
      : curZone.mapImg;

    const pins = isWorld
      ? groupZones.map((z) => {
          const rz = resolveZone(wa, ctx, z);
          const pos = isIsland ? rz.islandPos : rz.worldPos;
          return { id: rz.id, name: rz.short || rz.name, fullName: rz.name, x: pos[0], y: pos[1], desc: rz.desc, kind: 'zone', zoneId: rz.id };
        })
      : (curZone.subPoints || []).map((sp) => ({ ...sp, fullName: sp.name }));

    const exits = !isWorld ? (curZone.exits || []) : [];
    const idx = Math.max(0, Math.min(pins.length - 1, ps.activePinIdx));
    const activePin = pins[idx] || pins[0];

    const pinsHtml = pins.map((pin, i) => {
      const active = i === idx;
      return `
        <button type="button" class="map-pin ${active ? 'active' : ''}" style="left:${pin.x}%;top:${pin.y}%" data-pin-idx="${i}" title="${esc(pin.fullName)}">
          <span class="pin-num">${i + 1}</span>
          ${active ? `<span class="pin-tag">${esc(pin.name)}</span>` : ''}
        </button>`;
    }).join('');

    const exitsHtml = exits.map((ex) => (
      `<button type="button" class="map-exit" style="left:${ex.x}%;top:${ex.y}%" data-drill-zone="${esc(ex.target)}" title="前往 ${esc(ex.label)}">${esc(ex.label)}</button>`
    )).join('');

    let detailExtra = '';
    if (activePin) {
      if (activePin.kind === 'zone') {
        detailExtra = `<button type="button" class="btn small primary mt-sm" data-drill-zone="${esc(activePin.zoneId)}">打开 ${esc(activePin.fullName)} 地图 &gt;</button>`;
      } else if (activePin.kind === 'shop' && activePin.shopId) {
        const shop = shops.find((s) => s.id === activePin.shopId);
        if (shop) {
          const st = shopStatusBadge(shop, w, ctx.progress);
          const preview = (shop.items || []).slice(0, 12).map((entry) => {
            const it = ctx.data.items?.[entry.id];
            if (!it) return '';
            const priceTxt = entry.tradeId
              ? `${ctx.data.items?.[entry.tradeId]?.name || ''}×${entry.tradeQty}`
              : `${entry.price}${shop.currency === 'qi' ? '齐钻' : 'g'}`;
            return `<button type="button" class="wiki-chip" data-open-kind="item" data-open-id="${esc(it.id)}">${ctx.spriteHtml(it.icon, 20)}<span>${esc(it.name)}</span><span class="chip-qty">${esc(priceTxt)}</span></button>`;
          }).join('');
          detailExtra = `
            <div class="mt-sm">
              <span class="st-tag ${st.cls}">${esc(st.text)}</span>
              <span class="muted small">营业：${esc(shop.hours)}</span>
            </div>
            <div class="chip-wrap mt-sm">${preview}</div>
            <div class="mt-sm"><button type="button" class="btn small primary" data-open-shop="${esc(shop.id)}">在商店图鉴查看全部商品 (${(shop.items || []).length}) &gt;</button></div>`;
        }
      } else if (activePin.kind === 'mine') {
        const m = (wa.mines || [])[activePin.mineIdx ?? 0];
        if (m) {
          detailExtra = `
            <div class="small mt-sm"><strong>${esc(m.area)}</strong>：${esc(m.tips)}</div>
            <div class="chip-wrap mt-sm">${(m.ores || []).map((id) => ctx.itemChipHtml(id, 1, 22)).join('')}</div>`;
        }
      } else if (activePin.jumpTab) {
        const lbl = activePin.jumpTab === 'skills' ? '前往技能与精通 >' : '前往博物馆收集 >';
        detailExtra = `<button type="button" class="btn small primary mt-sm" data-jump-wiki="${esc(activePin.jumpTab)}">${lbl}</button>`;
      }
    }

    const locSelectOpts = `
      <option value="__world__" ${isWorld ? 'selected' : ''}>${isIsland ? '姜岛全图' : '主大陆全图'}</option>
      ${groupZones.map((z) => `<option value="${esc(z.id)}" ${!isWorld && curZone.id === z.id ? 'selected' : ''}>${esc(z.name)}</option>`).join('')}`;

    const farmSelHtml = !isWorld && curZone.id === 'Farm' && wa.farmTypes
      ? `<select id="farm-type-sel" title="切换农场地图类型">${Object.entries(wa.farmTypes).map(([fk, fv]) => `<option value="${esc(fk)}" ${curZone.activeFarmType === fk ? 'selected' : ''}>农场地形: ${esc(fv.name)}</option>`).join('')}</select>`
      : '';

    const pillsBar = pins.map((pin, i) => `
      <button type="button" class="wiki-chip ${i === idx ? 'active' : ''}" data-pin-idx="${i}">
        <span class="pill-num">${i + 1}</span><span>${esc(pin.name)}</span>
      </button>`).join('');

    const exitsBar = exits.length ? `
      <div class="panel mt-sm">
        <div class="muted small">🧭 邻接区域路标（点击切换地图）：</div>
        <div class="chip-wrap mt-sm">${exits.map((ex) => `<button type="button" class="btn small" data-drill-zone="${esc(ex.target)}">${esc(ex.label)}</button>`).join('')}</div>
      </div>` : '';

    let zoneExtraHtml = '';
    if (!isWorld) {
      const zForage = (curZone.forageBySeason?.[season] || []).map((id) => ctx.itemChipHtml(id, 1, 22)).join('');
      const zFish = Object.values(ctx.data.items || {}).filter((it) =>
        it.fish && (it.fish.locations || []).some((l) => (curZone.fishLocs || []).includes(l))
      );
      const zVils = localVillagersInZone(curZone, ctx);
      zoneExtraHtml = `
        <div class="panel mt-sm">
          <div class="panel-head"><strong>📌 ${esc(curZone.name)} · 实用情报</strong><span class="pill">${esc(season)}季</span></div>
          ${curZone.fastTravel?.length ? `<div class="chip-wrap mt-sm">${curZone.fastTravel.map((t) => `<span class="pill">🚀 ${esc(t)}</span>`).join('')}</div>` : ''}
          ${zForage ? `<div class="drawer-sec"><strong>🌿 ${esc(season)}季采集</strong><div class="chip-wrap mt-sm">${zForage}</div></div>` : ''}
          ${zFish.length ? `<div class="drawer-sec"><strong>🎣 本区鱼类（${zFish.length}种）</strong><div class="chip-wrap mt-sm">${zFish.slice(0, 18).map((f) => ctx.itemChipHtml(f.id, 1, 22)).join('')}</div></div>` : ''}
          <div class="drawer-sec">
            <strong>👥 此刻可能在本区的村民（本地日程推算）</strong>
            <div class="chip-wrap mt-sm">${zVils.length ? zVils.map((x) => `<button type="button" class="wiki-chip" data-open-kind="villager" data-open-id="${esc(x.v.id)}">${ctx.spriteHtml(x.v.icon, 22)}<span>${esc(x.v.name)}</span><span class="muted small">(${esc(x.mapCn)})</span></button>`).join('') : '<span class="muted small">此时暂无常驻日程村民</span>'}</div>
          </div>
        </div>`;
    }

    const stagePanel = mapImg ? `
      <div class="panel atlas-stage-panel">
        <div class="atlas-viewport">
          <div class="atlas-canvas-wrap" style="width:${ps.mapZoom}%">
            <img src="${esc(mapImg)}" alt="${esc(isWorld ? '全景地图' : curZone.name)}" class="atlas-img">
            ${pinsHtml}
            ${exitsHtml}
          </div>
        </div>
        <div class="atlas-zoom-bar">
          <div class="btn-group">
            <button type="button" class="btn small" data-map-zoom="-25">－</button>
            <span class="pill">${ps.mapZoom}%</span>
            <button type="button" class="btn small" data-map-zoom="25">＋</button>
          </div>
          <button type="button" class="btn small ghost" id="btn-open-lightbox">⛶ 看大图 (滚轮缩放/拖拽)</button>
        </div>
      </div>` : `
      <div class="panel">
        <div class="panel-head"><strong>📍 ${esc(curZone.name)} · 区域要点</strong><span class="pill muted">简图模式</span></div>
        <p class="small muted mt-sm">${esc(curZone.desc)}</p>
        <div class="chip-wrap mt-sm">${pillsBar}</div>
        ${exits.length ? `<div class="drawer-sec"><strong>🧭 出口路标</strong><div class="chip-wrap mt-sm">${exits.map((ex) => `<button type="button" class="btn small" data-drill-zone="${esc(ex.target)}">${esc(ex.label)}</button>`).join('')}</div></div>` : ''}
      </div>`;

    return `
      <div class="atlas-toolbar">
        ${!isWorld ? `<button type="button" class="btn small" id="btn-atlas-back">← 返回${isIsland ? '姜岛' : '主大陆'}全图</button>` : ''}
        <select id="atlas-loc-select">${locSelectOpts}</select>
        ${farmSelHtml}
        <span class="muted small">${gd ? `${gd.season}${gd.day}日 ${gd.time}` : ''}</span>
      </div>

      <div class="atlas-layout mt-sm">
        ${stagePanel}

        <div class="atlas-side">
          <div class="panel">
            <div class="panel-head">
              <strong><span class="pin-num inline">${idx + 1}</span> ${esc(activePin ? activePin.fullName : curZone.name)}</strong>
              <div class="btn-group">
                <button type="button" class="btn small" data-pin-step="-1" title="上一个地点">&lt;</button>
                <button type="button" class="btn small" data-pin-step="1" title="下一个地点">&gt;</button>
              </div>
            </div>
            <p class="small mt-sm">${esc(activePin?.desc || curZone.desc)}</p>
            ${detailExtra}
          </div>
          ${mapImg ? `
          <div class="panel mt-sm">
            <div class="muted small">点击编号快速定位：</div>
            <div class="chip-wrap mt-sm">${pillsBar}</div>
            <div class="muted small mt-sm">图源 · 星露谷物语百科（Stardew Valley Wiki）</div>
          </div>${exitsBar}` : ''}
          ${zoneExtraHtml}
        </div>
      </div>`;
  }

  function renderAtlasShops(wa, ctx) {
    const w = ctx.liveWorld;
    const wd = WEEKDAY_CN[liveWeekdayEn(w, ctx)] || '—';
    const cc = ctx.progress?.ccCompleted;
    const gd = parseGameDay(ctx);
    const shops = (wa.shops || []).filter((s) => {
      if (ps.shopFilter === 'open') return shopStatusBadge(s, w, ctx.progress).open;
      return true;
    });
    return `
      <div class="wiki-toolbar">
        <div class="btn-group">
          <button type="button" class="btn small ${ps.shopFilter === 'all' ? 'active' : ''}" data-shop-filter="all">全部商店 (${(wa.shops || []).length})</button>
          <button type="button" class="btn small ${ps.shopFilter === 'open' ? 'active' : ''}" data-shop-filter="open">今日营业中</button>
        </div>
        <span class="pill">今天：${gd ? `${gd.season}${gd.day}日 (${wd})` : '未同步'}</span>
        <span class="pill ${cc ? 'ok' : ''}">${cc ? '社区中心已献祭（皮埃尔周三不歇/铁匠周五休）' : '社区中心未完成'}</span>
      </div>
      <div class="vil-grid">
        ${shops.map((s) => {
          const st = shopStatusBadge(s, w, ctx.progress);
          return `
            <div class="bld-card">
              <div class="panel-head"><strong>${esc(s.name)}</strong><span class="st-tag ${st.cls}">${esc(st.text)}</span></div>
              <div class="muted small">营业：${esc(s.hours)}</div>
              <div class="small mt-sm">${esc(s.note)}</div>
              <div class="chip-wrap mt-sm">${(s.keyItems || []).map((id) => ctx.itemChipHtml(id, 1, 22)).join('')}</div>
              <div class="mt-sm"><button type="button" class="btn small ghost" data-open-shop="${esc(s.id)}">查看完整货架 &gt;</button></div>
            </div>`;
        }).join('')}
      </div>`;
  }

  function renderExploreJumpBtn(kind, target, label) {
    if (kind === 'wiki') return `<button type="button" class="btn small ghost" data-jump-wiki="${esc(target)}">${esc(label)} &gt;</button>`;
    if (kind === 'shop') return `<button type="button" class="btn small ghost" data-open-shop="${esc(target)}">${esc(label)} &gt;</button>`;
    if (kind === 'map') {
      const [z, p] = String(target || '').split('|');
      return `<button type="button" class="btn small ghost" data-jump-map="${esc(z)}|${esc(p || '')}">${esc(label)} &gt;</button>`;
    }
    return '';
  }

  function renderAtlasExtra(wa, ctx) {
    const subBtns = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['stardrops', '⭐ 星之果实 (7)'], ['rarecrows', '🎃 稀有稻草人 (8)'], ['walnuts', '🥜 姜岛金核桃 (130)'], ['mines', '⛏️ 矿洞层段']].map(([k, l]) => (
            `<button type="button" class="btn small ${ps.exploreSub === k ? 'active' : ''}" data-explore-sub="${k}">${l}</button>`
          )).join('')}
        </div>
      </div>`;

    if (ps.exploreSub === 'stardrops') {
      const list = wa.stardrops || [];
      const gotSet = new Set(ctx.boundPlayer?.stardrops || []);
      const gotCount = list.filter((s) => gotSet.has(s.mailKey)).length;
      const pct = Math.round((gotCount / Math.max(1, list.length)) * 100);
      const sdIt = ctx.data.items?.['(O)434'];
      return subBtns + `
        <div class="panel">
          <div class="panel-head">
            <div class="skill-title">${sdIt ? ctx.spriteHtml(sdIt.icon, 26) : ''}<strong>星之果实全收集（${esc(ctx.boundPlayer?.name || '未绑定')}）</strong></div>
            <span class="pill ${gotCount >= 7 ? 'ok' : ''}">${gotCount} / 7 (${pct}%) · 体力上限永久 +34/个</span>
          </div>
          <div class="budget-track"><div class="budget-fill" style="width:${pct}%"></div></div>
        </div>
        <div class="vil-grid mt-sm">
          ${list.map((s) => {
            const done = gotSet.has(s.mailKey);
            return `
              <div class="bld-card">
                <div class="panel-head"><strong>${esc(s.name)}</strong><span class="st-tag ${done ? 'done' : 'learned'}">${done ? '已获得' : '未获得'}</span></div>
                <div class="muted small">${esc(s.source)}</div>
                <div class="small mt-sm">${esc(s.how)}</div>
                <div class="chip-wrap mt-sm">
                  ${s.itemId ? ctx.itemChipHtml(s.itemId, 1, 22) : ''}
                  ${renderExploreJumpBtn(s.jumpKind, s.jumpTarget, s.jumpLabel)}
                </div>
              </div>`;
          }).join('')}
        </div>`;
    }

    if (ps.exploreSub === 'rarecrows') {
      const list = wa.rarecrows || [];
      const delId = wa.deluxeScarecrowId || '(BC)167';
      return subBtns + `
        <div class="panel">
          <div class="panel-head">
            <div><strong>🎃 稀有稻草人全收集（共 8 个）</strong><span class="muted small"> · 集齐全部 8 个次日来信解锁豪华稻草人配方（半径 16 格）</span></div>
            ${ctx.itemChipHtml(delId, 1, 24)}
          </div>
        </div>
        <div class="vil-grid mt-sm">
          ${list.map((r) => {
            const it = ctx.data.items?.[r.id];
            return `
              <div class="bld-card">
                <div class="panel-head">
                  <button type="button" class="item-link" data-open-kind="item" data-open-id="${esc(r.id)}">
                    ${it ? ctx.spriteHtml(it.icon, 26) : ''}<strong>${esc(r.name)}</strong>
                  </button>
                  <span class="pill">${esc(r.cost)}</span>
                </div>
                <div class="small mt-sm">${esc(r.where)}</div>
                <div class="mt-sm">${renderExploreJumpBtn(r.jumpKind, r.jumpTarget, r.jumpLabel)}</div>
              </div>`;
          }).join('')}
        </div>`;
    }

    if (ps.exploreSub === 'walnuts') {
      const found = ctx.progress?.goldenWalnutsFound ?? 0;
      const pct = Math.min(100, Math.round((found / 130) * 100));
      const q = ps.walnutQuery.trim().toLowerCase();
      const groups = (wa.walnuts || []).filter((g) =>
        !q || g.name.toLowerCase().includes(q) || g.items.some((t) => t.toLowerCase().includes(q))
      );
      return subBtns + `
        <div class="panel">
          <div class="panel-head">
            <strong>🥜 姜岛金核桃分区速查</strong>
            <span class="pill ${found >= 130 ? 'ok' : ''}">存档已收集：${found} / 130 (${pct}%)</span>
          </div>
          <div class="budget-track"><div class="budget-fill" style="width:${pct}%"></div></div>
          <div class="wiki-toolbar mt-sm">
            <input id="walnut-search" class="search-input" type="search" value="${esc(ps.walnutQuery)}" placeholder="搜金核桃位置或玩法（如：青蛙 / 宝石鸟 / 美人鱼 / 火山）…">
          </div>
        </div>
        <div class="vil-grid mt-sm">
          ${groups.map((g) => `
            <div class="bld-card">
              <div class="panel-head"><strong>${esc(g.name)}</strong><span class="pill">共 ${g.total} 个</span></div>
              <ul class="tips-list">${g.items.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
            </div>`).join('')}
        </div>`;
    }

    const mines = wa.mines || [];
    return subBtns + `
      <div class="table-wrap">
        <table>
          <thead><tr><th>矿洞区域 / 层数</th><th>核心矿产与战利品</th><th>主要怪物</th><th>刷取建议</th></tr></thead>
          <tbody>
            ${mines.map((m) => `
              <tr>
                <td><strong>${esc(m.area)}</strong><div class="muted small">第 ${esc(m.floors)} 层</div></td>
                <td class="col-wrap"><div class="chip-wrap">${(m.ores || []).map((id) => ctx.itemChipHtml(id, 1, 22)).join('')}</div></td>
                <td class="col-wrap small">${esc(m.monsters)}</td>
                <td class="col-wrap muted small">${esc(m.tips)}</td>
              </tr>`).join('')}
          </tbody>
        </table>
      </div>`;
  }

  function renderLightboxHtml() {
    const lb = ps.lightbox;
    if (!lb) return '';
    const pinsHtml = ps.lbShowMarkers ? (lb.pins || []).map((pin, i) => `
      <button type="button" class="map-pin ${i === lb.activeIdx ? 'active' : ''}" style="left:${pin.x}%;top:${pin.y}%" data-lb-pin="${i}">
        <span class="pin-num">${i + 1}</span>
        ${i === lb.activeIdx ? `<span class="pin-tag">${esc(pin.name)}</span>` : ''}
      </button>`).join('') : '';
    const exitsHtml = ps.lbShowMarkers ? (lb.exits || []).map((ex) => (
      `<span class="map-exit" style="left:${ex.x}%;top:${ex.y}%">${esc(ex.label)}</span>`
    )).join('') : '';
    return `
      <div class="modal-backdrop" id="atlas-lightbox">
        <div class="lb-dialog" role="dialog" aria-modal="true" aria-label="高清地图查看">
          <div class="lb-hud">
            <strong>🗺️ ${esc(lb.title)}</strong>
            <div class="btn-group">
              <button type="button" class="btn small" data-lb-zoom="-0.25">－</button>
              <span class="pill" id="lb-zoom-lbl">${Math.round(ps.lbZoom * 100)}%</span>
              <button type="button" class="btn small" data-lb-zoom="0.25">＋</button>
              <button type="button" class="btn small ghost" id="btn-lb-reset">重置</button>
            </div>
            <label class="small muted"><input type="checkbox" id="chk-lb-markers" ${ps.lbShowMarkers ? 'checked' : ''}> 显示标记</label>
            <button type="button" class="btn small" id="btn-lb-close">✕ 关闭</button>
          </div>
          <div class="lb-stage" id="lb-stage">
            <div class="lb-content" id="lb-content" style="transform:translate(${ps.lbTx}px,${ps.lbTy}px) scale(${ps.lbZoom})">
              <img src="${esc(lb.img)}" alt="${esc(lb.title)}" draggable="false">
              ${pinsHtml}
              ${exitsHtml}
            </div>
          </div>
        </div>
      </div>`;
  }

  function renderAtlasSubtab() {
    const ctx = getCtx();
    const wa = ctx?.data?.worldAtlas;
    if (!wa) return '<div class="panel muted">正在加载地图百科…</div>';
    const subNav = `
      <div class="wiki-toolbar">
        <div class="btn-group">
          ${[['mainland', '主大陆'], ['island', '姜岛'], ['shops', '商店营业表'], ['extra', '⭐ 探索速查']].map(([k, l]) => (
            `<button type="button" class="btn small ${ps.atlasTab === k ? 'active' : ''}" data-atlas-tab="${k}">${l}</button>`
          )).join('')}
        </div>
      </div>`;
    let body = '';
    if (ps.atlasTab === 'mainland' || ps.atlasTab === 'island') body = renderAtlasMapView(wa, ctx);
    else if (ps.atlasTab === 'shops') body = renderAtlasShops(wa, ctx);
    else body = renderAtlasExtra(wa, ctx);

    return subNav + body + renderLightboxHtml();
  }

  /* ---------------------------------------------------------------- Phase 2: Live Storage & Phase 3 Preview */

  const QUALITY_META = {
    0: { label: '普通', short: '普', cls: 'q0' },
    1: { label: '银星', short: '银', cls: 'q1' },
    2: { label: '金星', short: '金', cls: 'q2' },
    4: { label: '铱星', short: '铱', cls: 'q4' },
  };
  const ALL_QUALITIES = [0, 1, 2, 4];
  const GEODE_BOX_IDS = new Set(['(O)535', '(O)536', '(O)537', '(O)749', '(O)275', '(O)791', '(O)MysteryBox', '(O)GoldenMysteryBox']);
  const SEA_FORAGE_IDS = new Set(['(O)152', '(O)153', '(O)157', '(O)SeaJelly', '(O)RiverJelly', '(O)CaveJelly']);
  const ISLAND_FOSSIL_IDS = new Set(['(O)820', '(O)821', '(O)822', '(O)823', '(O)824', '(O)825', '(O)826', '(O)827', '(O)828']);
  const ANIMAL_EXTRA_IDS = new Set(['(O)430', '(O)178', '(O)413', '(O)437', '(O)439', '(O)680', '(O)857', '(O)GoldenAnimalCracker']);
  const CRAFTING_EXTRA_IDS = new Set(['(O)913', '(O)915', '(O)441']);
  const CRAB_POT_IDS = new Set(['(O)372', '(O)715', '(O)716', '(O)717', '(O)718', '(O)719', '(O)720', '(O)721', '(O)722', '(O)723']);
  const TOOL_FAMILY_CANON = {
    '(T)CopperAxe': '(T)Axe', '(T)SteelAxe': '(T)Axe', '(T)GoldAxe': '(T)Axe', '(T)IridiumAxe': '(T)Axe',
    '(T)CopperHoe': '(T)Hoe', '(T)SteelHoe': '(T)Hoe', '(T)GoldHoe': '(T)Hoe', '(T)IridiumHoe': '(T)Hoe',
    '(T)CopperPickaxe': '(T)Pickaxe', '(T)SteelPickaxe': '(T)Pickaxe', '(T)GoldPickaxe': '(T)Pickaxe', '(T)IridiumPickaxe': '(T)Pickaxe',
    '(T)CopperWateringCan': '(T)WateringCan', '(T)SteelWateringCan': '(T)WateringCan', '(T)GoldWateringCan': '(T)WateringCan', '(T)IridiumWateringCan': '(T)WateringCan',
    '(T)SteelPan': '(T)Pan', '(T)GoldPan': '(T)Pan', '(T)IridiumPan': '(T)Pan',
    '(T)TrainingRod': '(T)BambooPole', '(T)FiberglassRod': '(T)BambooPole', '(T)IridiumRod': '(T)BambooPole', '(T)AdvancedIridiumRod': '(T)BambooPole',
  };
  const canonItemId = (id) => TOOL_FAMILY_CANON[id] || id;
  const P1_HIDE_IDS = new Set([
    '(O)742', '(O)930', '(BC)155', '(BC)221', '(H)92', '(O)30', '(O)73', '(O)803', '(O)GoldCoin', '(O)748',
    '(T)Lantern', '(T)CopperTrashCan', '(T)SteelTrashCan', '(T)GoldTrashCan', '(T)IridiumTrashCan',
    ...Object.keys(TOOL_FAMILY_CANON),
  ]);
  const NO_CATALOG_BUCKETS = new Set(['furniture', 'clothing']);
  const P1_NAME_OVERRIDES = {
    '(O)DriedFruit': '果干',
    '(O)DriedMushrooms': '蘑菇干',
    '(O)SmokedFish': '熏鱼',
    '(T)Pan': '淘盘',
    '(T)BambooPole': '鱼竿',
  };
  const BUCKET_DESC = {
    crops_veg: '所有蔬菜类农作物（含防风草、花椰菜、南瓜、大蒜等）',
    crops_fruit: '所有水果类农作物与果树果实（含上古水果、杨桃、菠萝等）',
    flowers: '所有种植花卉及甜豌豆、番红花等采集花朵',
    seeds_fert: '所有农作物种子、果树苗、树种与肥料/生长激素/保湿土',
    animal_raw: '蛋、奶、动物毛、兔脚、松露与干草等未加工畜产',
    artisan: '奶酪、蛋黄酱、果酒、果汁、果酱、蜂蜜、松露油、树液制品等工匠制品',
    cooking: '成品料理与面粉、糖、油、醋等烹饪食材',
    fish: '可钓到的鱼类与传说鱼（不含蟹笼贝壳/海产）',
    crab_sea: '蟹笼贝壳/虾蟹、海滩珊瑚海胆、鱼籽、海草、绿藻、白藻',
    bait_tackle: '各类鱼饵（含专用鱼饵）与浮标/渔具',
    ores_bars: '铜/铁/金/铱/放射性矿石、对应矿锭与煤炭',
    materials: '木材、硬木、石头、纤维、粘土、电池组、炸弹、洒水器、围栏与加工机器',
    gems_minerals: '宝石（钻石/红宝石/五彩碎片等）、矿物、晶球与盲盒',
    artifacts: '可捐献博物馆的古物与古代骨骼/卷轴',
    monster_loot: '史莱姆泥、蝙蝠翅膀、虫肉、太阳/虚空精华、骨头碎片等怪物掉落',
    forage: '四季野菜、蘑菇、树液、苔藓等野外采集物',
    gear_furniture: '武器、工具、戒指、鞋子、帽子、衣服、饰品与家具摆件',
    trash_misc: '垃圾、浮木、破损眼镜/CD、书籍与未归入以上类别的杂物',
  };

  function parseRuleToken(tok) {
    const s = String(tok || '').trim();
    const idx = s.indexOf('@q');
    if (idx < 0) return { base: s, qualities: null };
    const base = s.slice(0, idx).trim();
    const qs = [...new Set(s.slice(idx + 2).split(',').map((x) => Number(x.trim())).filter((n) => ALL_QUALITIES.includes(n)))].sort((a, b) => a - b);
    if (!qs.length || qs.length === 4) return { base, qualities: null };
    return { base, qualities: qs };
  }

  function formatRuleToken(base, qualities) {
    if (!qualities || !qualities.length || qualities.length === 4) return base;
    const qs = [...new Set(qualities)].filter((n) => ALL_QUALITIES.includes(n)).sort((a, b) => a - b);
    if (!qs.length || qs.length === 4) return base;
    return `${base}@q${qs.join(',')}`;
  }

  function qualityTagSuffix(qualities) {
    if (!qualities || !qualities.length || qualities.length === 4) return '';
    return `·仅${qualities.map((q) => QUALITY_META[q]?.short || q).join('')}`;
  }

  function qualityStarHtml(q) {
    const n = Number(q) || 0;
    if (n <= 0 || !QUALITY_META[n]) return '';
    return `<span class="q-star ${QUALITY_META[n].cls}" title="${QUALITY_META[n].label}">★</span>`;
  }

  const COOKING_ING_IDS = new Set(['(O)245', '(O)246', '(O)247', '(O)419', '(O)423', '(O)917']);
  const LEGACY_BUCKET_UPGRADE = {
    seeds_fert: 'grp:seeds',
    bait_tackle: 'grp:tackle',
    materials: 'grp:crafting',
    gems_minerals: 'grp:minerals',
    gear_furniture: 'grp:gear',
    gear_tools: 'grp:gear',
    'grp:gear_misc': 'grp:misc',
    trash_misc: 'trash',
  };

  function classifyWikiItem(it) {
    if (!it) return 'special_misc';
    const id = it.id || '';
    const cat = Number(it.category);
    const kind = it.kind || '';
    if (cat === -21) return 'bait';
    if (cat === -22) return 'tackle';
    if (cat === -24) return 'furniture';
    if (kind === 'Trinket' || id.startsWith('(TR)') || cat === -101) return 'trinkets';
    if (kind === 'Ring' || cat === -96) return 'rings';
    if (kind === 'Boots' || cat === -97) return 'boots';
    if (kind === 'Hat' || kind === 'Clothing' || cat === -95 || cat === -100) return 'clothing';
    if (['Tool', 'Weapon'].includes(kind) || [-29, -98, -99].includes(cat)) return 'tools_weapons';
    if (kind === 'Arch' || ISLAND_FOSSIL_IDS.has(id)) return 'artifacts';
    if (GEODE_BOX_IDS.has(id) || kind === 'Minerals') return cat === -2 ? 'gems' : 'minerals';
    if (SEA_FORAGE_IDS.has(id) || CRAB_POT_IDS.has(id)) return 'crab_sea';
    if (ANIMAL_EXTRA_IDS.has(id)) return 'animal_raw';
    if (COOKING_ING_IDS.has(id)) return 'ingredients';
    if (id === '(O)382') return 'ores_bars';
    if (id === '(O)787') return 'building_res';
    if (id === '(O)852') return 'monster_loot';
    if (CRAFTING_EXTRA_IDS.has(id)) return 'crafting';
    if (id === '(O)417') return 'crops_fruit';
    if (kind === 'BigCraftable' || id.startsWith('(BC)')) return 'machines';
    if (cat === -75) return 'crops_veg';
    if (cat === -79) return 'crops_fruit';
    if (cat === -80) return 'flowers';
    if (cat === -74) return 'seeds';
    if (cat === -19) return 'fertilizer';
    if ([-5, -6, -14, -18].includes(cat)) return 'animal_raw';
    if (cat === -26) return 'artisan';
    if (cat === -27) return 'syrup';
    if (cat === -7 || kind === 'Cooking') return 'cooking';
    if (cat === -25) return 'ingredients';
    if (cat === -20) return 'trash';
    if (cat === -102 || cat === -103) return 'books';
    if (cat === -4) return 'fish';
    if (cat === -23) return 'crab_sea';
    if (cat === -15) return 'ores_bars';
    if (cat === -16) return 'building_res';
    if (cat === -9) return 'machines';
    if (cat === -8 || kind === 'Crafting') return 'crafting';
    if (cat === -2) return 'gems';
    if (cat === -12) return 'minerals';
    if (cat === -28) return 'monster_loot';
    if (cat === -81) return 'forage';
    if (kind === 'Fish') return 'fish';
    if (kind === 'Seeds') return 'seeds';
    return 'special_misc';
  }

  function isObtainableWikiItem(it) {
    if (!it || !it.id || !it.name) return false;
    const cat = Number(it.category);
    if (cat === -999) return false;
    if (P1_HIDE_IDS.has(it.id)) return false;
    if (cat === -102 || cat === -103 || it.id === '(O)GoldenAnimalCracker') return true;
    if (['Litter', 'Quest', 'asdf', 'interactive'].includes(it.kind)) return false;
    return true;
  }

  function stToast(msg, bad = false) {
    if (window.toast) window.toast(msg, bad);
  }

  function destroyPreviewCanvas() {
    if (ps.stPreviewCanvas) {
      ps.stPreviewCanvas.destroy();
      ps.stPreviewCanvas = null;
    }
  }

  function destroyStorageCanvas() {
    destroyPreviewCanvas();
    if (ps.stCanvas) {
      ps.stCanvas.destroy();
      ps.stCanvas = null;
    }
  }

  async function loadStorageData(autoFocus = false) {
    ps.stLoading = true;
    ps.stError = '';
    if (!$('tab-planner')?.hidden && ps.subtab === 'storage') renderPlanner();
    try {
      const res = await fetch(`/api/farm-map?where=${encodeURIComponent(ps.stLoc)}`, { credentials: 'same-origin' });
      const data = await res.json();
      if (!data.ok) {
        ps.stError = data.error || '加载农场实况失败';
      } else {
        ps.stData = data;
        const chests = data.map?.chests || [];
        const hasSel = chests.some((c) => `${c.x},${c.y}` === ps.stSelectedXY);
        if (!hasSel) {
          ps.stSelectedXY = chests.length ? `${chests[0].x},${chests[0].y}` : null;
          ps.stSyncColor = false;
          ps.stColorEdit = null;
        }
      }
    } catch (e) {
      ps.stError = '网络请求失败';
    } finally {
      ps.stLoading = false;
      if (!$('tab-planner')?.hidden && ps.subtab === 'storage') {
        renderPlanner();
        if (autoFocus && ps.stCanvas) ps.stCanvas.focusChests();
      }
    }
  }

  function selectedChestObj() {
    const chests = ps.stData?.map?.chests || [];
    return chests.find((c) => `${c.x},${c.y}` === ps.stSelectedXY) || null;
  }

  function makeChestId(chest, loc) {
    if (chest.chestId) return chest.chestId;
    return `${loc}-${chest.x}-${chest.y}-${Math.random().toString(36).slice(2, 6)}`;
  }

  async function saveStorageRules(nextRules, applyList = []) {
    try {
      const res = await fetch('/api/chest-rules', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...nextRules, apply: applyList }),
      });
      const data = await res.json();
      if (!data.ok) return stToast(data.error || '保存失败', true);
      stToast(data.message || '已保存仓库规则');
      ps.stSyncColor = false;
      await loadStorageData(false);
    } catch {
      stToast('保存规则网络失败', true);
    }
  }

  async function bindRuleToChest(chest, payload) {
    if (!chest || !payload || !ps.stData) return;
    const loc = ps.stData.map?.location || ps.stLoc;
    const rules = structuredClone(ps.stData.rules || { version: 1, strictMode: true, allowAiOrganize: false, chests: [] });
    let entry = rules.chests.find((r) => (chest.chestId && r.chestId === chest.chestId) || (r.location === loc && r.x === chest.x && r.y === chest.y));
    if (!entry) {
      const cid = makeChestId(chest, loc);
      entry = {
        chestId: cid,
        location: loc,
        x: chest.x,
        y: chest.y,
        label: '',
        color: chest.color || [166, 118, 64],
        isDefaultColor: Boolean(chest.isDefaultColor),
        locked: false,
        items: [],
        buckets: [],
      };
      rules.chests.push(entry);
    }
    if (payload.kind === 'item' && payload.id) {
      const cid = canonItemId(payload.id);
      if (!entry.items.includes(cid)) entry.items.push(cid);
    } else if (payload.kind === 'bucket' && payload.id) {
      if (!entry.buckets.includes(payload.id)) entry.buckets.push(payload.id);
    }
    await saveStorageRules(rules, [{
      chestId: entry.chestId,
      location: loc,
      x: chest.x,
      y: chest.y,
      syncColor: false,
    }]);
    if (payload.kind === 'bucket' && payload.id === 'clothing') {
      stToast('已绑定「服饰与帽子」（提示：木匠铺 5,000g 梳妆台可无限存服饰/鞋子/戒指且不占箱格）');
    }
  }

  async function runStorageOrganize(dryRun) {
    stToast(dryRun ? '正在生成整理预览…' : '正在执行整理…');
    try {
      const res = await fetch('/api/organize', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ where: ps.stLoc, dryRun }),
      });
      const data = await res.json();
      ps.stOrganizeRes = data;
      if (!data.ok) {
        stToast(data.error || '整理失败', true);
      } else if (dryRun) {
        ps.stPreviewModal = true;
        ps.stPreviewFilter = 'all';
        ps.stPreviewTab = 'chest';
        const sims = data.simulatedChests || [];
        const firstOv = sims.find((s) => s.hasOverflow);
        const firstChg = sims.find((s) => s.addedCount > 0 || s.removedCount > 0);
        const curSim = sims.find((s) => `${s.x},${s.y}` === ps.stSelectedXY);
        const pick = firstOv || firstChg || curSim || sims[0];
        ps.stPreviewSelXY = pick ? `${pick.x},${pick.y}` : ps.stSelectedXY;
        stToast(`预览完成：计划搬运 ${data.totalPlanned || 0} 格`);
      } else {
        ps.stPreviewModal = false;
        destroyPreviewCanvas();
        stToast(data.summary || '整理完成');
        await loadStorageData(false);
      }
      renderPlanner();
    } catch {
      stToast('整理请求失败', true);
    }
  }

  function renderStorageSubtab() {
    if (!ps.stData && !ps.stLoading && !ps.stError) {
      setTimeout(() => loadStorageData(true), 0);
    }
    const ctx = getCtx();
    const itemMap = ctx?.data?.items || {};
    const icoHtml = (id, sz = 16) => (ctx?.spriteHtml && itemMap[id]?.icon ? ctx.spriteHtml(itemMap[id].icon, sz) : '');
    const d = ps.stData;
    const map = d?.map;
    const rules = d?.rules || { strictMode: true, chests: [] };
    const groups = d?.groups || [];
    const groupMap = Object.fromEntries(groups.map((g) => [g.id, g]));
    const buckets = d?.buckets || [];
    const bucketMap = Object.fromEntries(buckets.map((b) => [b.id, b]));
    const allCatMap = { ...groupMap, ...bucketMap };
    const colors = d?.colors || [];
    const orphans = d?.orphanedRules || [];
    const chests = map?.chests || [];
    const sel = selectedChestObj();
    const selRule = sel?.rule || null;
    const curCol = ps.stColorEdit || (sel ? { rgb: sel.color, isDefault: sel.isDefaultColor } : { rgb: [166, 118, 64], isDefault: true });

    const topBar = `
      <div class="panel st-toolbar">
        <div class="btn-group">
          <button type="button" class="btn small ${ps.stLoc === 'Farm' ? 'active' : ''}" data-st-loc="Farm">🏠 本岛农场</button>
          <button type="button" class="btn small ${ps.stLoc === 'IslandWest' ? 'active' : ''}" data-st-loc="IslandWest">🏝️ 姜岛农场</button>
          <button type="button" class="btn small ghost" id="btn-st-refresh">${ps.stLoading ? '刷新中…' : '↻ 刷新实况'}</button>
          <span class="pill ${map?.source === 'live' ? 'ok' : ''}">${map?.source === 'live' ? 'Mod 实时' : '存档只读'}</span>
        </div>
        <div class="btn-group admin-only">
          <button type="button" class="btn small ${rules.strictMode ? 'active' : ''}" id="btn-st-strict" title="${rules.strictMode ? '未配置箱作为容错箱，只接收无主与溢出物品，容错箱内部不互相重排' : '多个容错箱之间也按物品大类自动聚拢整理'}">
            ${rules.strictMode ? '🛟 容错箱静默' : '✨ 容错箱自动归类'}
          </button>
          <button type="button" class="btn small ${rules.multiChestMode === 'split' ? 'active' : ''}" id="btn-st-multi" title="${rules.multiChestMode === 'split' ? '同一规则绑定多个箱子时，按每种物品（含星级）将数量平均拆分给各箱' : '同一规则绑定多个箱子时，不拆堆叠，1 号箱满后自动顺延进 2 号箱'}">
            ${rules.multiChestMode === 'split' ? '⚖️ 多箱平分' : '📦 多箱顺延'}
          </button>
          <button type="button" class="btn small" id="btn-st-preset" title="按工作台/加工机联动或 13 大类一键生成仓库预设">⚡ 一键预设</button>
          <button type="button" class="btn small" id="btn-st-dry">👁️ 预览整理</button>
          <button type="button" class="btn small primary" id="btn-st-run">📦 执行整理</button>
        </div>
        <span class="muted small guest-only">👤 游客模式可查看箱内物品与规则，修改规则/整理箱子仅限管理员</span>
      </div>`;

    if (ps.stError) {
      return topBar + `<div class="panel"><span class="error">${esc(ps.stError)}</span></div>`;
    }
    if (!map) {
      return topBar + '<div class="panel muted">正在读取农场与箱子实况…</div>';
    }

    const orphanHtml = orphans.length ? `
      <div class="orphan-banner">
        <strong>⚠ 检测到 ${orphans.length} 条规则对应的箱子在原坐标消失（可能被敲空重放或拆走）</strong>
        ${orphans.map((o, idx) => `
          <div class="row m-0" style="margin-top:.35rem;gap:.4rem;align-items:center">
            <span>原 (${o.rule.x},${o.rule.y}) ${esc(o.rule.label || o.rule.buckets.map((b) => bucketMap[b]?.label || b).join('、') || '已配置规则')}</span>
            ${(o.candidates || []).slice(0, 3).map((c) => `
              <button type="button" class="btn small" data-st-migrate="${idx}|${c.x}|${c.y}|${esc(c.chestId)}">
                迁移到 (${c.x},${c.y}) ${c.sameColor ? '·同色' : ''} (${c.used}/${c.capacity})
              </button>`).join('')}
            <button type="button" class="btn small ghost" data-st-drop-orphan="${idx}">移除规则</button>
          </div>`).join('')}
      </div>` : '';

    const chestStrip = chests.map((c) => {
      const key = `${c.x},${c.y}`;
      const r = c.rule;
      const rgb = c.isDefaultColor ? 'rgb(166,118,64)' : `rgb(${c.color.join(',')})`;
      const lbl = r?.label || (r?.buckets?.length ? r.buckets.map((b) => {
        const k = LEGACY_BUCKET_UPGRADE[parseRuleToken(b).base] || parseRuleToken(b).base;
        return allCatMap[k]?.label || k;
      }).slice(0, 2).join('/') : '');
      const isFb = !r?.locked && !r?.items?.length && !r?.buckets?.length;
      return `<button type="button" class="chest-chip ${ps.stSelectedXY === key ? 'active' : ''}" data-st-chest="${key}">
        <span class="chest-swatch" style="background:${rgb}"></span>
        <span>(${c.x},${c.y})</span>
        <span class="muted">${c.used}/${c.capacity}</span>
        ${lbl ? `<span>${esc(lbl)}</span>` : isFb ? '<span class="muted">🛟容错</span>' : ''}
        ${r?.locked ? '<span>🔒</span>' : ''}
      </button>`;
    }).join('');

    let inspectorHtml = '<div class="panel muted">点击左侧地图或下方箱子图标以配置分类与染色</div>';
    if (sel) {
      const p1Chips = (selRule?.items || []).map((rawTok) => {
        const { base, qualities } = parseRuleToken(rawTok);
        const it = itemMap[base];
        const nm = P1_NAME_OVERRIDES[base] || it?.name || base;
        const qSuf = qualityTagSuffix(qualities);
        return `<span class="rule-chip p1 rule-chip-btn" data-st-edit-rule="items|${esc(rawTok)}" title="点击设置星级过滤（默认全星级）">${icoHtml(base, 15)} ⭐ ${esc(nm)}${qSuf ? `<span class="q-tag">${esc(qSuf)}</span>` : ''}<button type="button" data-st-rm-item="${esc(rawTok)}">×</button></span>`;
      }).join('');
      const p2Chips = (selRule?.buckets || []).map((rawTok) => {
        const { base: rawBase, qualities } = parseRuleToken(rawTok);
        const base = LEGACY_BUCKET_UPGRADE[rawBase] || rawBase;
        const isGrp = base.startsWith('grp:');
        const b = allCatMap[base];
        const qSuf = qualityTagSuffix(qualities);
        return `<span class="rule-chip ${isGrp ? 'p3' : 'p2'} rule-chip-btn" data-st-edit-rule="buckets|${esc(rawTok)}" title="点击设置星级过滤（默认全星级）">${isGrp ? '📦' : '🏷️'} ${esc(b?.label || base)}${qSuf ? `<span class="q-tag">${esc(qSuf)}</span>` : ''}<button type="button" data-st-rm-bucket="${esc(rawTok)}">×</button></span>`;
      }).join('');

      let qBarHtml = '';
      if (ps.stEditRule && selRule) {
        const list = selRule[ps.stEditRule.field] || [];
        if (list.includes(ps.stEditRule.token)) {
          const parsed = parseRuleToken(ps.stEditRule.token);
          const normBase = LEGACY_BUCKET_UPGRADE[parsed.base] || parsed.base;
          const curQ = parsed.qualities || ALL_QUALITIES;
          const baseName = ps.stEditRule.field === 'items'
            ? (P1_NAME_OVERRIDES[parsed.base] || itemMap[parsed.base]?.name || parsed.base)
            : (allCatMap[normBase]?.label || normBase);
          qBarHtml = `
            <div class="q-filter-bar">
              <span><strong>${esc(baseName)}</strong> 星级：</span>
              <button type="button" class="btn small ${!parsed.qualities ? 'active' : ''}" data-st-q-toggle="all">全星级</button>
              ${ALL_QUALITIES.map((q) => `
                <button type="button" class="btn small ${curQ.includes(q) ? 'active' : ''}" data-st-q-toggle="${q}">
                  ${QUALITY_META[q].label}${q > 0 ? qualityStarHtml(q) : ''}
                </button>`).join('')}
              <button type="button" class="btn small ghost" id="btn-st-q-done">完成</button>
            </div>`;
        }
      }

      const paletteHtml = colors.map((c, idx) => {
        const isAct = Boolean(curCol.isDefault) === Boolean(c.isDefault)
          && (c.isDefault || (curCol.rgb?.[0] === c.rgb[0] && curCol.rgb?.[1] === c.rgb[1] && curCol.rgb?.[2] === c.rgb[2]));
        return `<button type="button" class="color-swatch-btn ${isAct ? 'active' : ''}" data-st-color="${idx}"
          style="background:rgb(${c.rgb.join(',')})" title="${esc(c.label)}">${isAct ? '✓' : ''}</button>`;
      }).join('');
      const itemsHtml = (sel.items || []).map((it, idx) => {
        const qMeta = QUALITY_META[Number(it.quality) || 0] || QUALITY_META[0];
        const bLbl = it.bucketLabel || bucketMap[it.bucket]?.label || '未知';
        return `<span class="drag-chip" draggable="true" data-drag-kind="item" data-drag-id="${esc(it.id)}" data-drag-name="${esc(it.name)}" data-st-inspect="${idx}" title="${esc(it.name)}（${qMeta.label}） · 分类：${esc(bLbl)}（点击查看分类，拖拽绑定到其他箱子）">
          ${icoHtml(it.id, 16)}
          <span>${esc(it.name)}</span>
          ${qualityStarHtml(it.quality)}
          <span class="muted">×${it.qty}</span>
        </span>`;
      }).join('') || '<span class="muted small">空箱子</span>';

      let inspectBarHtml = '';
      if (ps.stInspectItem) {
        const ins = ps.stInspectItem;
        const bId = ins.bucket || classifyWikiItem(itemMap[ins.id]);
        const bObj = bucketMap[bId];
        const gObj = groupMap[bObj?.group];
        const qMeta = QUALITY_META[Number(ins.quality) || 0] || QUALITY_META[0];
        inspectBarHtml = `
          <div class="st-item-inspect">
            <div style="display:flex;align-items:center;gap:.4rem;flex-wrap:wrap">
              ${icoHtml(ins.id, 18)}
              <strong>${esc(ins.name)}</strong>
              <span class="pill">${qMeta.label}${qualityStarHtml(ins.quality)}</span>
              <button type="button" class="pill" style="cursor:pointer" data-st-view-bucket="${esc(gObj?.id || bId)}" data-st-view-sub="${esc(bId)}" title="点击查看大类与细分类"><span class="chest-swatch" style="background:${bObj?.color || '#788593'};display:inline-block;vertical-align:middle;margin-right:.25rem"></span>${esc(gObj?.label || '')}${gObj ? ' › ' : ''}${esc(ins.bucketLabel || bObj?.label || bId)} 🔍</button>
            </div>
            <div class="btn-group">
              <button type="button" class="btn small" data-st-add-bucket="${esc(bId)}">+ 绑「${esc(bObj?.label || bId)}」</button>
              <button type="button" class="btn small ghost" data-st-open-wiki="${esc(ins.id)}">📖 图鉴</button>
              <button type="button" class="btn small ghost" id="btn-st-inspect-close">×</button>
            </div>
          </div>`;
      }

      inspectorHtml = `
        <div class="panel">
          <div class="panel-head">
            <strong>箱子 (${sel.x},${sel.y}) · ${sel.big ? '大箱子 70格' : '普通箱 36格'}</strong>
            <span class="muted small">${sel.used}/${sel.capacity} 格 ${sel.movedFrom ? `· 已从 (${sel.movedFrom.join(',')}) 自动追踪` : ''}</span>
          </div>
          <div class="row nowrap" style="gap:.4rem;margin-bottom:.45rem">
            <input id="st-label" type="text" maxlength="40" value="${esc(selRule?.label || '')}" placeholder="自定义箱子备注（如：炸弹补给）" style="flex:1">
            <label class="small" style="display:inline-flex;align-items:center;gap:.25rem;white-space:nowrap;cursor:pointer">
              <input id="st-locked" type="checkbox" ${selRule?.locked ? 'checked' : ''}> 🔒 锁定不整理
            </label>
          </div>
          <div class="small muted">三点确认染色（选中箱子 + 选色保存后同步游戏内染色）：</div>
          <div class="color-palette">${paletteHtml}</div>
          <div id="st-rule-dropzone" class="rule-dropzone">
            <div class="small muted" style="margin-bottom:.25rem">拖拽「13 大类」或「单物品」到这里（优先级：⭐ 单物品 &gt; 🏷️ 游戏细类 &gt; 📦 大类；点标签可过滤星级）：</div>
            ${p1Chips}${p2Chips}
            ${(!p1Chips && !p2Chips) ? (selRule?.locked ? '<span class="muted small">🔒 已锁定，不参与自动整理</span>' : '<span class="muted small">🛟 当前为容错箱：自动收纳无规则物品与满箱溢出物品（勾选「🔒 锁定不整理」可豁免）</span>') : ''}
          </div>
          ${qBarHtml}
          <div class="row admin-only" style="margin-top:.5rem;justify-content:flex-end">
            <button type="button" class="btn small ghost" id="btn-st-clear-chest">清空规则</button>
            <button type="button" class="btn small primary" id="btn-st-save-chest">保存并同步</button>
          </div>
          <div class="panel-head" style="margin-top:.65rem;padding-top:.5rem;border-top:1px solid var(--line)">
            <strong class="small">箱内实时物品（悬停/点击看分类，拖到其他箱子绑定单物品）</strong>
          </div>
          ${inspectBarHtml}
          <div class="chest-items-box">${itemsHtml}</div>
        </div>`;
    }

    const q = ps.stItemQuery.trim().toLowerCase();
    const ownedQty = {};
    const ownedByBucket = {};
    for (const ch of chests) {
      const coord = `${ch.x},${ch.y}`;
      for (const it of (ch.items || [])) {
        ownedQty[it.id] = (ownedQty[it.id] || 0) + (Number(it.qty) || 1);
        const bid = it.bucket || classifyWikiItem(itemMap[it.id]);
        if (!ownedByBucket[bid]) ownedByBucket[bid] = {};
        if (!ownedByBucket[bid][it.id]) {
          ownedByBucket[bid][it.id] = { id: it.id, name: it.name, qty: 0, coords: new Set() };
        }
        ownedByBucket[bid][it.id].qty += (Number(it.qty) || 1);
        ownedByBucket[bid][it.id].coords.add(coord);
      }
    }
    let matchedItems = [];
    if (ps.stRuleTab === 'items') {
      const candidates = Object.values(itemMap).filter((it) => {
        if (!isObtainableWikiItem(it)) return false;
        if (!q && (it.kind === 'Hat' || it.kind === 'Clothing') && !(ownedQty[it.id] > 0)) return false;
        const disp = (P1_NAME_OVERRIDES[it.id] || it.name || '').toLowerCase();
        return !q || disp.includes(q) || (it.id || '').toLowerCase().includes(q);
      });
      if (!q) {
        candidates.sort((a, b) => (ownedQty[b.id] || 0) - (ownedQty[a.id] || 0));
      }
      matchedItems = candidates.slice(0, 48);
    }

    const rulePaletteHtml = `
      <div class="panel" style="margin-top:.75rem">
        <div class="panel-head">
          <strong>可拖拽规则库</strong>
          <div class="btn-group">
            <button type="button" class="btn small ${ps.stRuleTab === 'buckets' ? 'active' : ''}" data-st-rtab="buckets">13 大类（含细类 🔍）</button>
            <button type="button" class="btn small ${ps.stRuleTab === 'items' ? 'active' : ''}" data-st-rtab="items">单物品精确绑定 (P1)</button>
          </div>
        </div>
        ${ps.stRuleTab === 'buckets' ? `
          <div class="drag-palette">
            ${groups.map((g) => {
              const ownedMerged = {};
              for (const cid of (g.children || [])) {
                for (const x of Object.values(ownedByBucket[cid] || {})) {
                  if (!ownedMerged[x.id]) ownedMerged[x.id] = { ...x };
                  else ownedMerged[x.id].qty += x.qty;
                }
              }
              const ownedList = Object.values(ownedMerged).sort((a, c) => c.qty - a.qty);
              const sampleNames = ownedList.slice(0, 4).map((x) => x.name).join('、');
              const tip = ownedList.length
                ? `库内 ${ownedList.length} 种：${sampleNames}${ownedList.length > 4 ? '…' : ''}`
                : '库内暂无此类';
              return `<span class="drag-chip" draggable="true" data-drag-kind="bucket" data-drag-id="${esc(g.id)}" data-st-add-bucket="${esc(g.id)}" title="${esc(tip)}">
                <span class="chest-swatch" style="background:${g.color}"></span>
                <span>${esc(g.label)}</span>
                <button type="button" class="bucket-info-btn" data-st-view-bucket="${esc(g.id)}" title="查看细分类与清单">🔍</button>
              </span>`;
            }).join('')}
          </div>` : `
          <input id="st-item-search" type="search" value="${esc(ps.stItemQuery)}" placeholder="搜索中文物品名（空搜索优先显示仓库已有物品）…" autocomplete="off" style="width:100%">
          <div class="drag-palette">
            ${matchedItems.map((it) => {
              const nm = P1_NAME_OVERRIDES[it.id] || it.name;
              const bId = classifyWikiItem(it);
              const bObj = bucketMap[bId];
              return `<span class="drag-chip" draggable="true" data-drag-kind="item" data-drag-id="${esc(it.id)}" data-st-add-item="${esc(it.id)}" title="${esc(nm)} · 所属分类：${esc(bObj?.label || bId)}（点击绑定，点 🔍 看图鉴）">
                ${icoHtml(it.id, 16)}
                <span>${esc(nm)}</span>
                <span class="chest-swatch" style="background:${bObj?.color || '#788593'};width:7px;height:7px;border-radius:50%"></span>
                <button type="button" class="bucket-info-btn" data-st-open-wiki="${esc(it.id)}" title="查看图鉴详情">🔍</button>
              </span>`;
            }).join('') || '<span class="muted small">无匹配物品</span>'}
          </div>`}
      </div>`;

    let previewHtml = '';
    if (ps.stOrganizeRes) {
      const or = ps.stOrganizeRes;
      const mvs = or.moves || [];
      const ovs = or.overflows || [];
      previewHtml = `
        <div class="panel organize-preview">
          <div class="panel-head">
            <strong>${or.dryRun ? '整理方案预览（未动手搬）' : '整理执行结果'}</strong>
            <div class="btn-group">
              ${or.dryRun && or.ok ? '<button type="button" class="btn small primary" id="btn-st-exec-from-preview">确认执行整理</button>' : ''}
              <button type="button" class="btn small ghost" id="btn-st-close-preview">关闭</button>
            </div>
          </div>
          ${ovs.length ? `<div class="banner warn" style="margin-bottom:.45rem"><strong>⚠ 满箱与容错溢出预警（${ovs.length} 项）</strong><br>${ovs.map(esc).join('<br>')}</div>` : ''}
          <pre class="log" style="max-height:140px">${esc(or.summary || or.error || '')}</pre>
          ${(or.warnings || []).filter((w) => !ovs.includes(w)).length ? `<div class="banner warn">${(or.warnings || []).filter((w) => !ovs.includes(w)).map(esc).join('<br>')}</div>` : ''}
          ${mvs.length ? `<div class="organize-moves">${mvs.slice(0, 80).map((m) => `
            <div>• [${esc(m.reason)}] ${esc(m.itemName)} ×${m.qty}：(${m.fromX},${m.fromY}) → (${m.toX},${m.toY})</div>`).join('')}
            ${mvs.length > 80 ? `<div class="muted">…共 ${mvs.length} 项搬运</div>` : ''}</div>` : ''}
        </div>`;
    }

    return topBar + orphanHtml + `
      <div class="storage-layout">
        <div class="col">
          <div class="panel">
            <div class="farm-canvas-wrap">
              <canvas id="st-canvas"></canvas>
              <div class="canvas-hud">
                <button type="button" class="btn small" id="btn-st-focus">🎯 箱子区</button>
                <button type="button" class="btn small" id="btn-st-fit">🗺️ 全图</button>
                <button type="button" class="btn small" data-st-zoom="1.2">+</button>
                <button type="button" class="btn small" data-st-zoom="0.83">-</button>
              </div>
            </div>
            <div class="canvas-legend">
              <span><span class="leg-dot" style="background:#4cc38a"></span>已绑定箱</span>
              <span><span class="leg-dot" style="background:#6b8299"></span>🛟容错箱</span>
              <span><span class="leg-dot" style="background:#e5635b"></span>🔒锁定箱</span>
              <span><span class="leg-dot" style="background:#4da3e8"></span>建筑/洒水器</span>
              <span><span class="leg-dot" style="background:#e8b349"></span>稻草人</span>
              <span class="muted">滚轮缩放 · 左键拖动平移 · 拖拽规则到箱子即可绑定</span>
            </div>
            <div class="chest-strip">${chestStrip || '<span class="muted small">当前地图暂无箱子</span>'}</div>
          </div>
          ${previewHtml}
        </div>
        <div class="col">
          ${inspectorHtml}
          ${rulePaletteHtml}
        </div>
      </div>`
      + renderBucketModalHtml(ctx, groupMap, bucketMap, ownedByBucket, sel)
      + renderPresetModalHtml(allCatMap)
      + renderPreviewModalHtml(ctx);
  }

  function buildPresetPlan(mode, onlyUnbound) {
    const d = ps.stData;
    const map = d?.map;
    if (!map) return [];
    const chests = map.chests || [];
    const objs = map.objects || [];
    const groups = d?.groups || [];
    const colors = d?.colors || [];
    const findColor = (rgb) => {
      const hit = colors.find((c) => !c.isDefault && c.rgb[0] === rgb[0] && c.rgb[1] === rgb[1] && c.rgb[2] === rgb[2]);
      return hit ? { rgb: hit.rgb, isDefault: false } : { rgb: [166, 118, 64], isDefault: true };
    };
    const eligible = chests.filter((c) => {
      if (c.rule?.locked) return false;
      if (onlyUnbound && ((c.rule?.items?.length || 0) > 0 || (c.rule?.buckets?.length || 0) > 0)) return false;
      return true;
    });
    const used = new Set();
    const out = [];
    const scoreChestFor = (c, buckets, items) => {
      const bSet = new Set(buckets || []);
      const iSet = new Set(items || []);
      let sc = 0;
      for (const it of (c.items || [])) {
        if (iSet.has(it.id)) sc += 3;
        if (bSet.has(it.bucket) || bSet.has(it.group)) sc += 2;
      }
      return sc;
    };
    const assign = (c, spec) => {
      used.add(`${c.x},${c.y}`);
      out.push({
        key: `${c.x},${c.y}`,
        chest: c,
        label: spec.label,
        buckets: spec.buckets || [],
        items: spec.items || [],
        color: spec.color || findColor([166, 118, 64]),
        reason: spec.reason || '',
      });
    };

    if (mode === 'workshop') {
      const WB_SLOTS = [
        { label: '工作台·矿石矿锭', buckets: ['ores_bars'], items: ['(O)382'], color: findColor([154, 168, 184]) },
        { label: '工作台·建材树液', buckets: ['building_res', 'syrup'], items: [], color: findColor([0, 170, 0]) },
        { label: '工作台·怪物与采集', buckets: ['monster_loot', 'forage'], items: [], color: findColor([184, 100, 143]) },
        { label: '工作台·宝石矿物古物', buckets: ['gems', 'minerals', 'artifacts'], items: [], color: findColor([64, 64, 64]) },
        { label: '工作台·制作与机器', buckets: ['crafting', 'machines'], items: [], color: findColor([255, 105, 18]) },
      ];
      const workbenches = objs.filter((o) => o.id === '(BC)208');
      for (const wb of workbenches) {
        const adj = eligible.filter((c) => !used.has(`${c.x},${c.y}`) && Math.max(Math.abs(c.x - wb.x), Math.abs(c.y - wb.y)) <= 1);
        const remSlots = [...WB_SLOTS];
        const pairs = [];
        for (const c of adj) {
          for (const sl of remSlots) {
            pairs.push({ c, sl, sc: scoreChestFor(c, sl.buckets, sl.items) });
          }
        }
        pairs.sort((a, b) => b.sc - a.sc);
        for (const p of pairs) {
          if (used.has(`${p.c.x},${p.c.y}`)) continue;
          const sIdx = remSlots.indexOf(p.sl);
          if (sIdx < 0) continue;
          remSlots.splice(sIdx, 1);
          assign(p.c, { ...p.sl, reason: `紧邻工作台 (${wb.x},${wb.y})` });
        }
      }

      const MACHINE_SPECS = [
        { ids: ['(BC)19'], label: '产油原料', buckets: [], items: ['(O)430', '(O)270', '(O)421', '(O)431'], color: findColor([255, 210, 0]), reason: '紧邻产油机' },
        { ids: ['(BC)12'], label: '酿酒原料', buckets: ['crops_fruit'], items: ['(O)304', '(O)262', '(O)433', '(O)815'], color: findColor([170, 50, 200]), reason: '紧邻小桶' },
        { ids: ['(BC)15'], label: '腌菜与鱼籽', buckets: ['crops_veg'], items: ['(O)812'], color: findColor([0, 170, 0]), reason: '紧邻罐头瓶' },
        { ids: ['(BC)24', '(BC)16', '(BC)17'], label: '畜产加工原料', buckets: ['animal_raw'], items: [], color: findColor([255, 167, 18]), reason: '紧邻畜产加工机' },
        { ids: ['(BC)Dehydrator'], label: '烘干原料(蘑菇)', buckets: [], items: ['(O)257', '(O)281', '(O)404', '(O)420', '(O)422', '(O)851'], color: findColor([180, 90, 50]), reason: '紧邻烘干机' },
        { ids: ['(BC)BaitMaker', '(BC)DeluxeWormBin'], label: '鱼饵渔具海产', buckets: ['crab_sea', 'bait', 'tackle'], items: [], color: findColor([85, 85, 255]), reason: '紧邻渔具机' },
        { ids: ['(BC)FishSmoker'], label: '待熏鱼获', buckets: ['fish'], items: [], color: findColor([119, 191, 255]), reason: '紧邻熏鱼机' },
        { ids: ['(BC)20'], label: '待回收垃圾', buckets: ['trash'], items: [], color: findColor([120, 120, 120]), reason: '紧邻回收机' },
        { ids: ['(BC)13', '(BC)HeavyFurnace'], label: '熔炼矿石', buckets: ['ores_bars'], items: [], color: findColor([64, 64, 64]), reason: '紧邻熔炉' },
        { ids: ['(BC)182'], label: '晶球与矿物', buckets: ['minerals'], items: [], color: findColor([110, 70, 180]), reason: '紧邻晶球破开器' },
        { ids: ['(BC)25'], label: '种子与肥料', buckets: ['grp:seeds'], items: [], color: findColor([120, 200, 50]), reason: '紧邻种子机' },
      ];
      for (const c of eligible) {
        if (used.has(`${c.x},${c.y}`)) continue;
        let bestSpec = null;
        let bestDist = 99;
        for (const ms of MACHINE_SPECS) {
          for (const o of objs) {
            if (!ms.ids.includes(o.id)) continue;
            const dist = Math.hypot(c.x - o.x, c.y - o.y);
            if (dist <= 2.5 && dist < bestDist) {
              bestDist = dist;
              bestSpec = ms;
            }
          }
        }
        if (bestSpec) assign(c, bestSpec);
      }

      const EXTRA_GROUPS = ['grp:fish', 'grp:animal', 'grp:crops', 'grp:seeds', 'grp:cooking', 'grp:gear', 'grp:misc'];
      const covered = new Set(out.flatMap((x) => x.buckets));
      for (const gid of EXTRA_GROUPS) {
        const gObj = groups.find((g) => g.id === gid);
        if (!gObj) continue;
        if ((gObj.children || []).every((ch) => covered.has(ch)) || covered.has(gid)) continue;
        const cands = eligible.filter((c) => !used.has(`${c.x},${c.y}`));
        if (!cands.length) break;
        cands.sort((a, b) => scoreChestFor(b, [gid, ...(gObj.children || [])], []) - scoreChestFor(a, [gid, ...(gObj.children || [])], []));
        assign(cands[0], { label: gObj.label, buckets: [gid], items: [], color: findColor([166, 118, 64]), reason: '大类补齐' });
      }
    } else {
      const remChests = [...eligible];
      for (const gObj of groups) {
        if (!remChests.length) break;
        remChests.sort((a, b) => scoreChestFor(b, [gObj.id, ...(gObj.children || [])], []) - scoreChestFor(a, [gObj.id, ...(gObj.children || [])], []));
        const pick = remChests.shift();
        assign(pick, { label: gObj.label, buckets: [gObj.id], items: [], color: findColor([166, 118, 64]), reason: '13 大类均分' });
      }
    }
    return out;
  }

  function openPresetModal(mode) {
    ps.stPresetMode = mode || ps.stPresetMode || 'workshop';
    const plan = buildPresetPlan(ps.stPresetMode, ps.stPresetOnlyUnbound);
    ps.stPresetPlan = plan;
    ps.stPresetChecked = new Set(plan.map((p) => p.key));
    ps.stPresetModal = true;
    renderPlanner();
  }

  async function applyPresetPlan() {
    const plan = (ps.stPresetPlan || []).filter((p) => ps.stPresetChecked?.has(p.key));
    if (!plan.length || !ps.stData) return;
    const loc = ps.stData.map?.location || ps.stLoc;
    const rules = structuredClone(ps.stData.rules || { version: 1, strictMode: true, allowAiOrganize: false, chests: [] });
    const applyList = [];
    for (const p of plan) {
      let entry = rules.chests.find((r) => (p.chest.chestId && r.chestId === p.chest.chestId) || (r.location === loc && r.x === p.chest.x && r.y === p.chest.y));
      if (!entry) {
        entry = {
          chestId: makeChestId(p.chest, loc),
          location: loc, x: p.chest.x, y: p.chest.y,
          label: '', color: p.chest.color || [166, 118, 64], isDefaultColor: Boolean(p.chest.isDefaultColor),
          locked: false, items: [], buckets: [],
        };
        rules.chests.push(entry);
      }
      entry.label = p.label;
      entry.buckets = [...p.buckets];
      entry.items = [...p.items];
      if (ps.stPresetSyncColor && p.color) {
        entry.color = p.color.rgb;
        entry.isDefaultColor = Boolean(p.color.isDefault);
      }
      applyList.push({
        chestId: entry.chestId, location: loc, x: entry.x, y: entry.y,
        syncColor: Boolean(ps.stPresetSyncColor), isDefaultColor: entry.isDefaultColor, color: entry.color,
      });
    }
    ps.stPresetModal = false;
    await saveStorageRules(rules, applyList);
  }

  function renderPresetModalHtml(allCatMap) {
    if (!ps.stPresetModal) return '';
    const plan = ps.stPresetPlan || [];
    const checked = ps.stPresetChecked || new Set();
    const selCount = plan.filter((p) => checked.has(p.key)).length;
    const itemMap = getCtx()?.data?.items || {};
    return `
      <div id="st-preset-backdrop" class="modal-backdrop">
        <div class="modal-dialog st-preset-dialog" role="dialog" aria-modal="true" aria-label="仓库一键预设">
          <div class="modal-head">
            <strong>⚡ 仓库一键预设（${ps.stLoc === 'Farm' ? '本岛农场' : '姜岛农场'}）</strong>
            <button type="button" class="btn small ghost" id="btn-st-preset-close">✕</button>
          </div>
          <div class="modal-body">
            <div class="row nowrap" style="justify-content:space-between;flex-wrap:wrap;gap:.5rem;margin-bottom:.65rem">
              <div class="btn-group">
                <button type="button" class="btn small ${ps.stPresetMode === 'workshop' ? 'active' : ''}" data-st-preset-mode="workshop">🛠️ 工作台 + 加工机联动流</button>
                <button type="button" class="btn small ${ps.stPresetMode === 'groups13' ? 'active' : ''}" data-st-preset-mode="groups13">📦 标准 13 大类全覆盖</button>
              </div>
              <div class="row nowrap" style="gap:.75rem">
                <label class="small" style="cursor:pointer"><input type="checkbox" id="chk-st-preset-unbound" ${ps.stPresetOnlyUnbound ? 'checked' : ''}> 仅补全未配置箱</label>
                <label class="small" style="cursor:pointer"><input type="checkbox" id="chk-st-preset-color" ${ps.stPresetSyncColor ? 'checked' : ''}> 同步建议染色</label>
              </div>
            </div>
            <p class="small muted" style="margin:0 0 .6rem">
              ${ps.stPresetMode === 'workshop'
                ? '自动识别地图上的「工作台」周围 8 格箱子放制作原料（打开工作台直接造），并自动识别产油机/小桶/罐头瓶/烘干机等机器旁箱子；剩余箱子保留为 🛟 容错箱。'
                : '将 13 个大类按现有箱内物品匹配度一一分配给可用箱子，多余箱子保留为 🛟 容错箱。'}
            </p>
            <div class="st-preset-list">
              ${plan.map((p) => {
                const isChk = checked.has(p.key);
                const rgb = p.color?.isDefault ? 'rgb(166,118,64)' : `rgb(${(p.color?.rgb || [166,118,64]).join(',')})`;
                const ruleNames = [
                  ...p.buckets.map((b) => allCatMap[b]?.label || b),
                  ...p.items.map((id) => P1_NAME_OVERRIDES[id] || itemMap[id]?.name || id),
                ].join('、');
                return `<label class="st-preset-row">
                  <input type="checkbox" data-st-preset-chk="${esc(p.key)}" ${isChk ? 'checked' : ''}>
                  <span class="chest-swatch" style="background:${rgb}"></span>
                  <strong>(${p.chest.x},${p.chest.y})</strong>
                  <span class="pill">${esc(p.reason)}</span>
                  <span>${esc(p.label)}</span>
                  <span class="muted small" style="flex:1">${esc(ruleNames)}</span>
                  <span class="muted small">${p.chest.used}/${p.chest.capacity}</span>
                </label>`;
              }).join('') || '<div class="muted small">当前没有可生成预设的未锁定箱子</div>'}
            </div>
            <div class="st-bmod-foot">
              <span class="muted small">应用预设只写入分类规则，不会立即搬动物品（随后可点「👁️ 预览整理」查看效果）。</span>
              <div class="btn-group">
                <button type="button" class="btn small ghost" id="btn-st-preset-cancel">取消</button>
                <button type="button" class="btn small primary" id="btn-st-preset-apply" ${selCount ? '' : 'disabled'}>✅ 应用所选预设 (${selCount} 箱)</button>
              </div>
            </div>
          </div>
        </div>
      </div>`;
  }

  function renderPreviewModalHtml(ctx) {
    if (!ps.stPreviewModal || !ps.stOrganizeRes) return '';
    const or = ps.stOrganizeRes;
    const sims = or.simulatedChests || [];
    const simMap = Object.fromEntries(sims.map((s) => [`${s.x},${s.y}`, s]));
    const ovs = or.overflows || [];
    const mvs = or.moves || [];
    const itemMap = ctx?.data?.items || {};
    const icoHtml = (id, sz = 16) => (ctx?.spriteHtml && itemMap[id]?.icon ? ctx.spriteHtml(itemMap[id].icon, sz) : '');
    const changedCnt = sims.filter((s) => s.addedCount > 0 || s.removedCount > 0).length;
    const ovCnt = sims.filter((s) => s.hasOverflow).length;
    const filteredSims = sims.filter((s) => {
      if (ps.stPreviewFilter === 'changed') return s.addedCount > 0 || s.removedCount > 0;
      if (ps.stPreviewFilter === 'overflow') return s.hasOverflow;
      return true;
    });
    const selSim = simMap[ps.stPreviewSelXY] || filteredSims[0] || sims[0] || null;
    const selRule = selSim ? (ps.stData?.map?.chests || []).find((c) => c.x === selSim.x && c.y === selSim.y)?.rule : null;
    const selItemsSorted = selSim ? [...(selSim.items || [])].sort((a, b) => (b.isIn ? 1 : 0) - (a.isIn ? 1 : 0)) : [];

    return `
      <div id="st-preview-backdrop" class="modal-backdrop">
        <div class="modal-dialog st-preview-dialog" role="dialog" aria-modal="true" aria-label="整理模拟预览">
          <div class="modal-head">
            <div style="display:flex;align-items:center;gap:.5rem;flex-wrap:wrap">
              <strong>👁️ 整理方案模拟草图（计划搬运 ${or.totalPlanned || 0} 格 · 尚未改动游戏）</strong>
              ${ovs.length ? `<span class="pill warn">⚠ ${ovs.length} 项满箱/溢出预警</span>` : '<span class="pill ok">无满箱溢出</span>'}
            </div>
            <button type="button" class="btn small ghost" id="btn-st-preview-close">✕</button>
          </div>
          <div class="modal-body">
            ${ovs.length ? `<div class="banner warn" style="margin-bottom:.6rem"><strong>⚠ 满箱与容错溢出预警（${ovs.length} 项）</strong><br>${ovs.map(esc).join('<br>')}</div>` : ''}
            <div class="st-preview-layout">
              <div class="col">
                <div class="row nowrap" style="justify-content:space-between;margin-bottom:.4rem;flex-wrap:wrap;gap:.35rem">
                  <div class="btn-group">
                    <button type="button" class="btn small ${ps.stPreviewFilter === 'all' ? 'active' : ''}" data-st-pfilter="all">全部 (${sims.length})</button>
                    <button type="button" class="btn small ${ps.stPreviewFilter === 'changed' ? 'active' : ''}" data-st-pfilter="changed">有变动 (${changedCnt})</button>
                    <button type="button" class="btn small ${ps.stPreviewFilter === 'overflow' ? 'active' : ''}" data-st-pfilter="overflow">满箱预警 (${ovCnt})</button>
                  </div>
                  <div class="btn-group">
                    <button type="button" class="btn small ghost" id="btn-st-pfocus">🎯 箱子区</button>
                    <button type="button" class="btn small ghost" id="btn-st-pfit">🗺️ 全图</button>
                  </div>
                </div>
                <div class="farm-canvas-wrap">
                  <canvas id="st-preview-canvas"></canvas>
                </div>
                <div class="chest-strip" style="margin-top:.45rem">
                  ${filteredSims.map((s) => {
                    const key = `${s.x},${s.y}`;
                    const delta = (s.used || 0) - (s.beforeUsed || 0);
                    const deltaTxt = delta > 0 ? `+${delta}` : delta < 0 ? `${delta}` : '';
                    return `<button type="button" class="chest-chip ${ps.stPreviewSelXY === key ? 'active' : ''}" data-st-psel="${key}">
                      <span>(${s.x},${s.y})</span>
                      <span class="muted">${s.beforeUsed}→${s.used}/${s.capacity}</span>
                      ${deltaTxt ? `<span class="${delta > 0 ? 'ok' : 'warn'}">${deltaTxt}</span>` : ''}
                      ${s.hasOverflow ? '<span>⚠</span>' : ''}
                    </button>`;
                  }).join('') || '<span class="muted small">当前筛选下无箱子</span>'}
                </div>
              </div>
              <div class="col">
                <div class="row nowrap" style="justify-content:space-between;margin-bottom:.45rem">
                  <div class="btn-group">
                    <button type="button" class="btn small ${ps.stPreviewTab === 'chest' ? 'active' : ''}" data-st-ptab="chest">📦 箱内模拟视图</button>
                    <button type="button" class="btn small ${ps.stPreviewTab === 'moves' ? 'active' : ''}" data-st-ptab="moves">📋 全部搬运 (${mvs.length})</button>
                  </div>
                </div>
                ${ps.stPreviewTab === 'chest' && selSim ? `
                  <div class="panel" style="margin:0">
                    <div class="panel-head">
                      <strong>箱子 (${selSim.x},${selSim.y}) ${selRule?.label ? `· ${esc(selRule.label)}` : ''}</strong>
                      <span class="small">整理前 ${selSim.beforeUsed}/${selSim.capacity} → 整理后 <strong>${selSim.used}/${selSim.capacity}</strong> 格</span>
                    </div>
                    <div class="small muted" style="margin-bottom:.35rem">
                      <span class="ok">🟢 整理后箱内物品（+${selSim.addedCount} 搬入，${selItemsSorted.length} 格）：</span>
                    </div>
                    <div class="st-bmod-grid" style="max-height:220px">
                      ${selItemsSorted.map((it) => `
                        <span class="st-bmod-chip ${it.isIn ? 'st-sim-in' : ''}" data-st-open-wiki="${esc(it.id)}" title="${it.isIn ? `从 (${it.fromX},${it.fromY}) 搬入 · ${it.reason || ''}` : '保留在箱内'}">
                          ${icoHtml(it.id, 16)}
                          <span>${esc(it.name)}</span>
                          ${qualityStarHtml(it.quality)}
                          <span class="muted">×${it.qty}</span>
                          ${it.isIn ? `<span class="ok small">←(${it.fromX},${it.fromY})</span>` : ''}
                        </span>`).join('') || '<span class="muted small">整理后为空箱</span>'}
                    </div>
                    ${(selSim.removed || []).length ? `
                      <div class="small muted" style="margin:.6rem 0 .35rem">
                        <span class="warn">🟠 本次将搬出（-${selSim.removedCount} 格）：</span>
                      </div>
                      <div class="st-bmod-grid" style="max-height:130px">
                        ${selSim.removed.map((it) => `
                          <span class="st-bmod-chip st-sim-out" data-st-open-wiki="${esc(it.id)}" title="搬往 (${it.toX},${it.toY}) · ${it.reason || ''}">
                            ${icoHtml(it.id, 16)}
                            <span>${esc(it.name)}</span>
                            ${qualityStarHtml(it.quality)}
                            <span class="muted">×${it.qty}</span>
                            <span class="warn small">→(${it.toX},${it.toY})</span>
                          </span>`).join('')}
                      </div>` : ''}
                  </div>` : `
                  <div class="organize-moves" style="max-height:390px">
                    ${mvs.slice(0, 150).map((m) => `
                      <div>• [${esc(m.reason)}] ${esc(m.itemName)} ×${m.qty}：(${m.fromX},${m.fromY}) → (${m.toX},${m.toY})</div>`).join('') || '<div class="muted small">当前已全部归位，无需搬运</div>'}
                    ${mvs.length > 150 ? `<div class="muted">…共 ${mvs.length} 项搬运</div>` : ''}
                  </div>`}
              </div>
            </div>
            <div class="st-bmod-foot">
              <span class="muted small">点击左侧地图任意箱子即可预览其整理后内容；绿色虚线为搬入方向，橙色虚线为搬出方向。</span>
              <div class="btn-group">
                <button type="button" class="btn small ghost" id="btn-st-preview-cancel">关闭取消</button>
                ${or.ok ? '<button type="button" class="btn small primary" id="btn-st-exec-from-preview">✅ 确认执行整理</button>' : ''}
              </div>
            </div>
          </div>
        </div>
      </div>`;
  }

  function mountPreviewCanvas() {
    const el = $('st-preview-canvas');
    if (!el || !window.FarmCanvas || !ps.stPreviewModal || !ps.stData?.map || !ps.stOrganizeRes) return;
    destroyPreviewCanvas();
    const or = ps.stOrganizeRes;
    const sims = or.simulatedChests || [];
    const simMap = Object.fromEntries(sims.map((s) => [`${s.x},${s.y}`, s]));
    const simClone = structuredClone(ps.stData.map);
    for (const c of (simClone.chests || [])) {
      const s = simMap[`${c.x},${c.y}`];
      if (s) c.used = s.used;
    }
    const mvs = or.moves || [];
    ps.stPreviewCanvas = window.FarmCanvas.create(el, {
      onSelectChest: (chest) => {
        ps.stPreviewSelXY = `${chest.x},${chest.y}`;
        renderPlanner();
      },
      overlayFn: (ctx, { ox, oy, zoom }) => {
        for (const s of sims) {
          const cx = ox + s.x * zoom;
          const cy = oy + s.y * zoom;
          if (s.hasOverflow) {
            ctx.strokeStyle = '#e5635b';
            ctx.lineWidth = 2.4;
            ctx.strokeRect(cx - 2, cy - 2, zoom + 4, zoom + 4);
          } else if (s.addedCount > 0 || s.removedCount > 0) {
            ctx.strokeStyle = s.addedCount > 0 ? '#4cc38a' : '#e8b349';
            ctx.lineWidth = 1.8;
            ctx.strokeRect(cx - 1.5, cy - 1.5, zoom + 3, zoom + 3);
          }
          if (zoom >= 12 && (s.addedCount > 0 || s.removedCount > 0)) {
            const tag = `${s.addedCount ? `+${s.addedCount}` : ''}${s.removedCount ? `-${s.removedCount}` : ''}`;
            ctx.font = 'bold 10px system-ui, sans-serif';
            ctx.fillStyle = s.addedCount > 0 ? '#4cc38a' : '#e8b349';
            ctx.textAlign = 'center';
            ctx.fillText(tag, cx + zoom / 2, cy - 3);
          }
        }
        if (ps.stPreviewSelXY) {
          const [sx, sy] = ps.stPreviewSelXY.split(',').map(Number);
          ctx.save();
          ctx.setLineDash([4, 3]);
          ctx.lineWidth = 1.8;
          for (const m of mvs) {
            const isIn = m.toX === sx && m.toY === sy;
            const isOut = m.fromX === sx && m.fromY === sy;
            if (!isIn && !isOut) continue;
            ctx.strokeStyle = isIn ? 'rgba(76, 195, 138, 0.9)' : 'rgba(232, 179, 73, 0.85)';
            ctx.beginPath();
            ctx.moveTo(ox + (m.fromX + 0.5) * zoom, oy + (m.fromY + 0.5) * zoom);
            ctx.lineTo(ox + (m.toX + 0.5) * zoom, oy + (m.toY + 0.5) * zoom);
            ctx.stroke();
          }
          ctx.restore();
        }
      },
    });
    ps.stPreviewCanvas.setMap(simClone, true);
    ps.stPreviewCanvas.focusChests();
    if (ps.stPreviewSelXY) {
      const [sx, sy] = ps.stPreviewSelXY.split(',').map(Number);
      ps.stPreviewCanvas.setSelected(sx, sy);
    }
  }

  function renderBucketModalHtml(ctx, groupMap, bucketMap, ownedByBucket, sel) {
    const rawId = ps.stBucketModal;
    if (!rawId) return '';
    const gObj = groupMap[rawId] || groupMap[bucketMap[rawId]?.group];
    if (!gObj) return '';
    const subIds = gObj.children || [];
    const activeSub = (ps.stBucketSub && subIds.includes(ps.stBucketSub)) ? ps.stBucketSub : '';
    const targetSubIds = activeSub ? [activeSub] : subIds;
    const targetSet = new Set(targetSubIds);
    const activeLabel = activeSub ? (bucketMap[activeSub]?.label || activeSub) : gObj.label;

    const itemMap = ctx?.data?.items || {};
    const icoHtml = (id, sz = 16) => (ctx?.spriteHtml && itemMap[id]?.icon ? ctx.spriteHtml(itemMap[id].icon, sz) : '');

    // 1) 当前选定箱拥有的此类物品
    const selOwnedMap = {};
    if (sel) {
      for (const it of (sel.items || [])) {
        const itBid = it.bucket || classifyWikiItem(itemMap[it.id]);
        if (!targetSet.has(itBid)) continue;
        if (!selOwnedMap[it.id]) selOwnedMap[it.id] = { id: it.id, name: it.name, qty: 0 };
        selOwnedMap[it.id].qty += (Number(it.qty) || 1);
      }
    }
    const selOwnedList = Object.values(selOwnedMap).sort((a, b) => b.qty - a.qty);
    const selOwnedIds = new Set(selOwnedList.map((x) => canonItemId(x.id)));

    // 2) 当前仓库拥有的此类物品
    const storageOwnedMap = {};
    for (const sid of targetSubIds) {
      for (const x of Object.values(ownedByBucket[sid] || {})) {
        if (!storageOwnedMap[x.id]) storageOwnedMap[x.id] = { id: x.id, name: x.name, qty: 0, coords: new Set() };
        storageOwnedMap[x.id].qty += x.qty;
        for (const c of x.coords) storageOwnedMap[x.id].coords.add(c);
      }
    }
    const storageOwnedList = Object.values(storageOwnedMap).sort((a, b) => b.qty - a.qty);
    const storageOwnedIds = new Set(storageOwnedList.map((x) => canonItemId(x.id)));

    // 3) 缺失 / 散落 / 全图鉴速查表（家具与服饰类不展开全图鉴，避免数百件外观刷屏）
    const noCatalogSub = NO_CATALOG_BUCKETS.has(activeSub);
    const allItems = Object.values(itemMap).filter((it) => {
      if (!isObtainableWikiItem(it)) return false;
      const cls = classifyWikiItem(it);
      return targetSet.has(cls) && !NO_CATALOG_BUCKETS.has(cls);
    });
    const inOtherChests = sel ? storageOwnedList.filter((x) => !selOwnedList.some((s) => s.id === x.id)) : [];
    const boxMissing = sel && !noCatalogSub ? allItems.filter((it) => !selOwnedIds.has(canonItemId(it.id))) : [];
    const storageMissing = !noCatalogSub ? allItems.filter((it) => !storageOwnedIds.has(canonItemId(it.id))) : [];

    const validTabs = sel ? ['box_missing', 'other_chests', 'storage_missing', 'all'] : ['storage_missing', 'all'];
    const curTab = validTabs.includes(ps.stBucketTab) ? ps.stBucketTab : validTabs[0];
    const bq = ps.stBucketQuery.trim().toLowerCase();
    const matchQ = (name, id) => !bq || (name || '').toLowerCase().includes(bq) || (id || '').toLowerCase().includes(bq);

    let listHtml = '';
    let listCount = 0;
    if (curTab === 'other_chests') {
      const rows = inOtherChests.filter((x) => matchQ(x.name, x.id));
      listCount = rows.length;
      listHtml = rows.slice(0, 120).map((x) => {
        const coords = [...x.coords];
        return `<span class="st-bmod-chip" data-st-open-wiki="${esc(x.id)}" title="点击查看图鉴详情">
          ${icoHtml(x.id, 16)}
          <span>${esc(x.name)}</span>
          <span class="muted">×${x.qty}</span>
          ${coords.slice(0, 2).map((c) => `<button type="button" class="pill" style="cursor:pointer;padding:0 .35rem" data-st-bmod-jump="${esc(c)}" title="选中 (${c}) 箱">(${c})</button>`).join('')}
        </span>`;
      }).join('') || '<span class="muted small">此类仓库已有物品全都在当前选定箱里了</span>';
    } else if (noCatalogSub) {
      listHtml = activeSub === 'clothing'
        ? '<span class="muted small">💡 服饰种类繁多，此处不展开全图鉴；建议在木匠铺罗宾处花 5,000g 购买「梳妆台」无限存放帽子/上衣/裤子/鞋子/戒指。</span>'
        : '<span class="muted small">家具与地板种类繁多，此处不展开全图鉴，仅展示上方箱内/仓库已有项。</span>';
    } else {
      const src = curTab === 'box_missing' ? boxMissing : curTab === 'storage_missing' ? storageMissing : allItems;
      const rows = src.filter((it) => matchQ(P1_NAME_OVERRIDES[it.id] || it.name, it.id));
      listCount = rows.length;
      listHtml = rows.slice(0, 120).map((it) => {
        const nm = P1_NAME_OVERRIDES[it.id] || it.name;
        return `<span class="st-bmod-chip" data-st-open-wiki="${esc(it.id)}">
          ${icoHtml(it.id, 16)}
          <span>${esc(nm)}</span>
        </span>`;
      }).join('') || '<span class="muted small">无缺失或无匹配物品</span>';
    }
    const dresserTipHtml = activeSub === 'clothing'
      ? '<div class="banner" style="margin-bottom:.5rem">💡 <strong>省箱小贴士</strong>：木匠铺罗宾处可花 <strong>5,000g</strong> 购买「梳妆台」，可无限存放所有帽子、上衣、裤子、鞋子与戒指，不占用普通箱子格子！</div>'
      : '';

    return `
      <div id="st-bucket-backdrop" class="modal-backdrop">
        <div class="modal-dialog st-bmod-dialog" role="dialog" aria-modal="true" aria-label="大类与二级游戏细分类">
          <div class="modal-head">
            <div style="display:flex;align-items:center;gap:.5rem;flex-wrap:wrap">
              <span class="chest-swatch" style="background:${gObj.color};width:14px;height:14px"></span>
              <strong>${esc(gObj.label)}</strong>
              <span class="muted small">${esc(gObj.desc || '')}</span>
            </div>
            <button type="button" class="btn small ghost" id="btn-st-bmod-close">✕</button>
          </div>
          <div class="modal-body">
            <div class="st-bmod-subbar">
              <span class="small muted">游戏细分类：</span>
              <span class="sub-pill ${!activeSub ? 'active' : ''}">
                <button type="button" class="sub-pill-name" data-st-bsub="">全部 (${subIds.length})</button>
              </span>
              ${subIds.map((sid) => {
                const sub = bucketMap[sid];
                return `<span class="sub-pill ${activeSub === sid ? 'active' : ''}">
                  <button type="button" class="sub-pill-name" data-st-bsub="${esc(sid)}">${esc(sub?.label || sid)}</button>
                  ${sel ? `<button type="button" class="sub-bind-btn" data-st-bind-sub="${esc(sid)}" title="只把「${esc(sub?.label || sid)}」绑到 (${sel.x},${sel.y})">+绑</button>` : ''}
                </span>`;
              }).join('')}
            </div>
            ${dresserTipHtml}

            <div class="st-bmod-split">
              <div class="st-bmod-box">
                <div class="small"><strong>📦 当前选定箱 ${sel ? `(${sel.x},${sel.y})` : ''} · ${esc(activeLabel)}（${selOwnedList.length} 种）</strong></div>
                <div class="st-bmod-grid" style="max-height:145px">
                  ${sel ? (selOwnedList.map((x) => `
                    <span class="st-bmod-chip" data-st-open-wiki="${esc(x.id)}">
                      ${icoHtml(x.id, 16)}<span>${esc(x.name)}</span><span class="muted">×${x.qty}</span>
                    </span>`).join('') || '<span class="muted small">当前箱子里没有此类物品</span>')
                    : '<span class="muted small">请先在地图选定一个箱子</span>'}
                </div>
              </div>
              <div class="st-bmod-box">
                <div class="small"><strong>🏠 当前仓库已有 · ${esc(activeLabel)}（${storageOwnedList.length} 种）</strong></div>
                <div class="st-bmod-grid" style="max-height:145px">
                  ${storageOwnedList.map((x) => {
                    const coords = [...x.coords];
                    return `<span class="st-bmod-chip" data-st-open-wiki="${esc(x.id)}">
                      ${icoHtml(x.id, 16)}<span>${esc(x.name)}</span><span class="muted">×${x.qty}</span>
                      ${coords.slice(0, 2).map((c) => `<button type="button" class="pill" style="cursor:pointer;padding:0 .35rem" data-st-bmod-jump="${esc(c)}" title="选中 (${c}) 箱">(${c})</button>`).join('')}
                    </span>`;
                  }).join('') || '<span class="muted small">当前地图仓库暂无此类物品</span>'}
                </div>
              </div>
            </div>

            <div class="st-bmod-tabs">
              <div class="btn-group">
                ${sel ? `<button type="button" class="btn small ${curTab === 'box_missing' ? 'active' : ''}" data-st-btab="box_missing">📦 选定箱没有 (${boxMissing.length})</button>` : ''}
                ${sel ? `<button type="button" class="btn small ${curTab === 'other_chests' ? 'active' : ''}" data-st-btab="other_chests">🔀 散落在别箱 (${inOtherChests.length})</button>` : ''}
                <button type="button" class="btn small ${curTab === 'storage_missing' ? 'active' : ''}" data-st-btab="storage_missing">🏠 仓库没有 (${storageMissing.length})</button>
                <button type="button" class="btn small ${curTab === 'all' ? 'active' : ''}" data-st-btab="all">📖 全图鉴 (${allItems.length})</button>
              </div>
              <input id="st-bmod-search" type="search" value="${esc(ps.stBucketQuery)}" placeholder="在类内搜索物品…" autocomplete="off" style="width:185px">
            </div>
            <div class="st-bmod-grid">
              ${listHtml}
              ${listCount > 120 ? `<span class="muted small" style="padding:.3rem">…还有 ${listCount - 120} 种，输入关键词可继续筛选</span>` : ''}
            </div>
            <div class="st-bmod-foot">
              <span class="muted small">优先级：⭐ 单物品 &gt; 🏷️ 游戏细类 &gt; 📦 大类（可大类兜底 + 细类/单物品分流）。</span>
              ${sel ? `<button type="button" class="btn small primary" id="btn-st-bmod-bind">+ 绑定大类「${esc(gObj.label)}」到 (${sel.x},${sel.y})</button>` : ''}
            </div>
          </div>
        </div>
      </div>`;
  }

  function mountStorageCanvas() {
    const el = $('st-canvas');
    if (!el || !window.FarmCanvas || !ps.stData?.map) return;
    destroyStorageCanvas();
    const hasCam = ps.stCam && ps.stCam.loc === ps.stLoc;
    ps.stCanvas = window.FarmCanvas.create(el, {
      onSelectChest: (chest) => {
        ps.stSelectedXY = `${chest.x},${chest.y}`;
        ps.stSyncColor = false;
        ps.stColorEdit = null;
        ps.stEditRule = null;
        ps.stInspectItem = null;
        renderPlanner();
      },
      onDropOnChest: (chest, payload) => {
        ps.stSelectedXY = `${chest.x},${chest.y}`;
        bindRuleToChest(chest, payload);
      },
      onViewChange: (v) => {
        ps.stCam = { loc: ps.stLoc, ...v };
      },
    });
    ps.stCanvas.setMap(ps.stData.map, !hasCam);
    if (hasCam) ps.stCanvas.setView(ps.stCam);
    if (ps.stSelectedXY) {
      const [sx, sy] = ps.stSelectedXY.split(',').map(Number);
      ps.stCanvas.setSelected(sx, sy);
    }
  }

  window.getPlannerSubtab = () => ps.subtab;
  window.importDraftTilesToCalc = (tiles, loc) => {
    ps.tiles = Math.max(1, Math.min(5000, Number(tiles) || 100));
    if (loc === 'IslandWest') {
      ps.season = '姜岛';
      if (ps.days < 28) ps.days = 56;
    }
    ps.subtab = 'calc';
    renderPlanner();
    stToast(`已导入草图耕地 ${ps.tiles} 格到种植计算器`);
  };

  /* ---------------------------------------------------------------- Render & Events */

  function renderPlanner() {
    const sub = $('planner-subtabs');
    const view = $('planner-view');
    if (!sub || !view) return;
    sub.innerHTML = PLANNER_TABS.map((t) => (
      `<button type="button" class="subtab ${ps.subtab === t.id ? 'active' : ''}" data-psub="${t.id}">${t.label}</button>`
    )).join('');

    if (ps.subtab === 'calc') { destroyStorageCanvas(); window.FarmDraft?.destroy(); view.innerHTML = renderCalcSubtab(); }
    else if (ps.subtab === 'atlas') { destroyStorageCanvas(); window.FarmDraft?.destroy(); view.innerHTML = renderAtlasSubtab(); }
    else if (ps.subtab === 'storage') { window.FarmDraft?.destroy(); view.innerHTML = renderStorageSubtab(); mountStorageCanvas(); mountPreviewCanvas(); }
    else { destroyStorageCanvas(); view.innerHTML = window.FarmDraft ? window.FarmDraft.render() : '<div class="panel muted">草图模块加载中…</div>'; window.FarmDraft?.mount(); }
  }

  function wireEvents() {
    window.FarmDraft?.wireEvents();
    $('planner-subtabs')?.addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-psub]');
      if (!b) return;
      ps.subtab = b.dataset.psub;
      renderPlanner();
    });

    const view = $('planner-view');
    if (!view) return;

    view.addEventListener('click', (ev) => {
      const openEl = ev.target.closest('[data-open-kind]');
      if (openEl) return getCtx()?.openDetail(openEl.dataset.openKind, openEl.dataset.openId, true);

      const sBtn = ev.target.closest('[data-calc-season]');
      if (sBtn) {
        ps.season = sBtn.dataset.calcSeason;
        if (ps.season === '温室' || ps.season === '姜岛') {
          if (ps.days < 28) ps.days = 56;
        } else {
          ps.days = Math.min(28, ps.days);
        }
        return renderPlanner();
      }
      const dBtn = ev.target.closest('[data-calc-days]');
      if (dBtn) { ps.days = Number(dBtn.dataset.calcDays) || 28; return renderPlanner(); }

      const pBtn = ev.target.closest('[data-calc-proc]');
      if (pBtn) { ps.process = pBtn.dataset.calcProc; return renderPlanner(); }

      if (ev.target.id === 'btn-calc-sync') { syncCalcFromLive(true); return renderPlanner(); }
      if (ev.target.id === 'btn-calc-pk') { ps.onlySelected = !ps.onlySelected; return renderPlanner(); }
      if (ev.target.id === 'btn-calc-clear') { ps.selectedCrops.clear(); ps.onlySelected = false; return renderPlanner(); }

      const expBtn = ev.target.closest('[data-exp-crop]');
      if (expBtn) {
        const cid = expBtn.dataset.expCrop;
        if (ps.expandedCrops.has(cid)) ps.expandedCrops.delete(cid);
        else ps.expandedCrops.add(cid);
        return renderPlanner();
      }

      const atTab = ev.target.closest('[data-atlas-tab]');
      if (atTab) {
        ps.atlasTab = atTab.dataset.atlasTab;
        ps.atlasLevel = 'world';
        ps.activePinIdx = 0;
        ps.mapZoom = 100;
        return renderPlanner();
      }
      if (ev.target.id === 'btn-atlas-back') {
        ps.atlasLevel = 'world';
        ps.activePinIdx = 0;
        ps.mapZoom = 100;
        return renderPlanner();
      }
      const pinEl = ev.target.closest('[data-pin-idx]');
      if (pinEl) {
        ps.activePinIdx = Number(pinEl.dataset.pinIdx) || 0;
        return renderPlanner();
      }
      const stepEl = ev.target.closest('[data-pin-step]');
      if (stepEl) {
        const cnt = document.querySelectorAll('.map-pin').length || 1;
        ps.activePinIdx = (ps.activePinIdx + Number(stepEl.dataset.pinStep) + cnt) % cnt;
        return renderPlanner();
      }
      const drillEl = ev.target.closest('[data-drill-zone]');
      if (drillEl) {
        const tgt = drillEl.dataset.drillZone;
        ps.atlasTab = tgt.startsWith('Island') ? 'island' : 'mainland';
        ps.selectedZone = tgt;
        ps.atlasLevel = 'zone';
        ps.activePinIdx = 0;
        ps.mapZoom = 100;
        return renderPlanner();
      }
      const zoomEl = ev.target.closest('[data-map-zoom]');
      if (zoomEl) {
        ps.mapZoom = Math.max(75, Math.min(225, ps.mapZoom + Number(zoomEl.dataset.mapZoom)));
        return renderPlanner();
      }
      if (ev.target.id === 'btn-open-lightbox') {
        const ctx = getCtx();
        const wa = ctx?.data?.worldAtlas;
        if (!wa) return;
        const isIsland = ps.atlasTab === 'island';
        const isWorld = ps.atlasLevel === 'world';
        const groupZones = (wa.zones || []).filter((z) => z.group === (isIsland ? 'island' : 'mainland'));
        const curZone = resolveZone(wa, ctx, groupZones.find((z) => z.id === ps.selectedZone) || groupZones[0]);
        const pins = isWorld
          ? groupZones.map((z) => {
              const rz = resolveZone(wa, ctx, z);
              const pos = isIsland ? rz.islandPos : rz.worldPos;
              return { name: rz.short || rz.name, x: pos[0], y: pos[1] };
            })
          : (curZone.subPoints || []).map((sp) => ({ name: sp.name, x: sp.x, y: sp.y }));
        ps.lightbox = {
          img: isWorld ? (isIsland ? '/static/img/maps/island_map.png' : '/static/img/maps/world.png') : curZone.mapImg,
          title: isWorld ? (isIsland ? '姜岛全图' : '主大陆全图') : curZone.name,
          pins,
          exits: !isWorld ? (curZone.exits || []) : [],
          activeIdx: Math.max(0, Math.min(pins.length - 1, ps.activePinIdx)),
        };
        ps.lbZoom = 1;
        ps.lbTx = 0;
        ps.lbTy = 0;
        ps.lbMoved = false;
        return renderPlanner();
      }
      const lbz = ev.target.closest('[data-lb-zoom]');
      if (lbz && ps.lightbox) {
        ps.lbZoom = Math.max(0.5, Math.min(4, +(ps.lbZoom + Number(lbz.dataset.lbZoom)).toFixed(2)));
        const c = $('lb-content');
        const lbl = $('lb-zoom-lbl');
        if (c) c.style.transform = `translate(${ps.lbTx}px,${ps.lbTy}px) scale(${ps.lbZoom})`;
        if (lbl) lbl.textContent = `${Math.round(ps.lbZoom * 100)}%`;
        return;
      }
      if (ev.target.id === 'btn-lb-reset' && ps.lightbox) {
        ps.lbZoom = 1; ps.lbTx = 0; ps.lbTy = 0;
        const c = $('lb-content');
        const lbl = $('lb-zoom-lbl');
        if (c) c.style.transform = 'translate(0px,0px) scale(1)';
        if (lbl) lbl.textContent = '100%';
        return;
      }
      const lbPin = ev.target.closest('[data-lb-pin]');
      if (lbPin && ps.lightbox && !ps.lbMoved) {
        ps.activePinIdx = Number(lbPin.dataset.lbPin) || 0;
        ps.lightbox.activeIdx = ps.activePinIdx;
        return renderPlanner();
      }
      if (ev.target.id === 'btn-lb-close' || (ev.target.id === 'atlas-lightbox' && !ps.lbMoved)) {
        ps.lightbox = null;
        return renderPlanner();
      }
      const exSub = ev.target.closest('[data-explore-sub]');
      if (exSub) { ps.exploreSub = exSub.dataset.exploreSub; return renderPlanner(); }
      const jm = ev.target.closest('[data-jump-map]');
      if (jm) {
        const [z, p] = jm.dataset.jumpMap.split('|');
        return window.openAtlasLocation(z, p);
      }
      const shEl = ev.target.closest('[data-open-shop]');
      if (shEl && window.openShopInWiki) return window.openShopInWiki(shEl.dataset.openShop);

      const jwEl = ev.target.closest('[data-jump-wiki]');
      if (jwEl && window.wikiJumpToTab) return window.wikiJumpToTab(jwEl.dataset.jumpWiki);

      // Phase 2: Live Storage click handlers
      const stLocEl = ev.target.closest('[data-st-loc]');
      if (stLocEl) {
        ps.stLoc = stLocEl.dataset.stLoc;
        ps.stSelectedXY = null;
        ps.stOrganizeRes = null;
        ps.stCam = null;
        ps.stEditRule = null;
        ps.stInspectItem = null;
        return loadStorageData(true);
      }
      const stRtab = ev.target.closest('[data-st-rtab]');
      if (stRtab) { ps.stRuleTab = stRtab.dataset.stRtab; return renderPlanner(); }
      if (ev.target.id === 'btn-st-refresh') return loadStorageData(false);
      if (ev.target.id === 'btn-st-focus') { ps.stCanvas?.focusChests(); return; }
      if (ev.target.id === 'btn-st-fit') { ps.stCanvas?.fitToContent(); return; }
      const stZoom = ev.target.closest('[data-st-zoom]');
      if (stZoom) { ps.stCanvas?.zoomBy(Number(stZoom.dataset.stZoom) || 1); return; }
      if (ev.target.id === 'btn-st-dry') return runStorageOrganize(true);
      if (ev.target.id === 'btn-st-run' || ev.target.id === 'btn-st-exec-from-preview') {
        ps.stPreviewModal = false;
        destroyPreviewCanvas();
        return runStorageOrganize(false);
      }
      if (ev.target.id === 'btn-st-close-preview') { ps.stOrganizeRes = null; return renderPlanner(); }
      if (ev.target.id === 'btn-st-preset') return openPresetModal();
      if (ev.target.id === 'btn-st-preset-close' || ev.target.id === 'btn-st-preset-cancel' || ev.target.id === 'st-preset-backdrop') {
        ps.stPresetModal = false;
        return renderPlanner();
      }
      const stPreMode = ev.target.closest('[data-st-preset-mode]');
      if (stPreMode) return openPresetModal(stPreMode.dataset.stPresetMode);
      if (ev.target.id === 'btn-st-preset-apply') return applyPresetPlan();
      if (ev.target.id === 'btn-st-preview-close' || ev.target.id === 'btn-st-preview-cancel' || ev.target.id === 'st-preview-backdrop') {
        ps.stPreviewModal = false;
        destroyPreviewCanvas();
        return renderPlanner();
      }
      if (ev.target.id === 'btn-st-pfocus') { ps.stPreviewCanvas?.focusChests(); return; }
      if (ev.target.id === 'btn-st-pfit') { ps.stPreviewCanvas?.fitToContent(); return; }
      const stPFilter = ev.target.closest('[data-st-pfilter]');
      if (stPFilter) { ps.stPreviewFilter = stPFilter.dataset.stPfilter; return renderPlanner(); }
      const stPTab = ev.target.closest('[data-st-ptab]');
      if (stPTab) { ps.stPreviewTab = stPTab.dataset.stPtab; return renderPlanner(); }
      const stPSel = ev.target.closest('[data-st-psel]');
      if (stPSel) { ps.stPreviewSelXY = stPSel.dataset.stPsel; return renderPlanner(); }
      if (ev.target.id === 'btn-st-strict' && ps.stData?.rules) {
        const next = structuredClone(ps.stData.rules);
        next.strictMode = !next.strictMode;
        return saveStorageRules(next);
      }
      if (ev.target.id === 'btn-st-multi' && ps.stData?.rules) {
        const next = structuredClone(ps.stData.rules);
        next.multiChestMode = next.multiChestMode === 'split' ? 'overflow' : 'split';
        return saveStorageRules(next);
      }
      const stChestEl = ev.target.closest('[data-st-chest]');
      if (stChestEl) {
        ps.stSelectedXY = stChestEl.dataset.stChest;
        ps.stSyncColor = false;
        ps.stColorEdit = null;
        ps.stEditRule = null;
        ps.stInspectItem = null;
        return renderPlanner();
      }
      const stInsp = ev.target.closest('[data-st-inspect]');
      if (stInsp && selectedChestObj()) {
        const it = (selectedChestObj().items || [])[Number(stInsp.dataset.stInspect)];
        if (it) { ps.stInspectItem = it; return renderPlanner(); }
      }
      if (ev.target.id === 'btn-st-inspect-close') { ps.stInspectItem = null; return renderPlanner(); }
      const stOpenWiki = ev.target.closest('[data-st-open-wiki]');
      if (stOpenWiki && !ev.target.closest('[data-st-bmod-jump]') && window.openWikiDetail) return window.openWikiDetail('item', stOpenWiki.dataset.stOpenWiki);
      const stEditR = ev.target.closest('[data-st-edit-rule]');
      if (stEditR && !ev.target.closest('button')) {
        const [field, ...rest] = stEditR.dataset.stEditRule.split('|');
        const tok = rest.join('|');
        if (ps.stEditRule && ps.stEditRule.field === field && ps.stEditRule.token === tok) ps.stEditRule = null;
        else ps.stEditRule = { field, token: tok };
        return renderPlanner();
      }
      if (ev.target.id === 'btn-st-q-done') { ps.stEditRule = null; return renderPlanner(); }
      const stQToggle = ev.target.closest('[data-st-q-toggle]');
      if (stQToggle && ps.stEditRule && selectedChestObj() && ps.stData?.rules) {
        const sel = selectedChestObj();
        const rules = structuredClone(ps.stData.rules);
        const entry = rules.chests.find((r) => (sel.chestId && r.chestId === sel.chestId) || (r.location === ps.stLoc && r.x === sel.x && r.y === sel.y));
        if (entry) {
          const { field, token } = ps.stEditRule;
          const parsed = parseRuleToken(token);
          const mode = stQToggle.dataset.stQToggle;
          let nextQ = null;
          if (mode !== 'all') {
            const qNum = Number(mode);
            const cur = new Set(parsed.qualities || ALL_QUALITIES);
            if (cur.has(qNum) && cur.size > 1) cur.delete(qNum);
            else cur.add(qNum);
            nextQ = [...cur];
          }
          const newTok = formatRuleToken(parsed.base, nextQ);
          entry[field] = (entry[field] || []).map((x) => (x === token ? newTok : x));
          ps.stEditRule = { field, token: newTok };
          return saveStorageRules(rules);
        }
      }
      const stColEl = ev.target.closest('[data-st-color]');
      if (stColEl && ps.stData?.colors) {
        const c = ps.stData.colors[Number(stColEl.dataset.stColor)];
        if (c) {
          ps.stColorEdit = { rgb: c.rgb, isDefault: c.isDefault };
          ps.stSyncColor = true;
          return renderPlanner();
        }
      }
      const stViewB = ev.target.closest('[data-st-view-bucket]');
      if (stViewB) {
        ps.stBucketModal = stViewB.dataset.stViewBucket;
        ps.stBucketSub = stViewB.dataset.stViewSub || '';
        ps.stBucketQuery = '';
        ps.stBucketTab = selectedChestObj() ? 'box_missing' : 'storage_missing';
        return renderPlanner();
      }
      const stBSub = ev.target.closest('[data-st-bsub]');
      if (stBSub) {
        ps.stBucketSub = stBSub.dataset.stBsub;
        return renderPlanner();
      }
      const stBindSub = ev.target.closest('[data-st-bind-sub]');
      if (stBindSub && selectedChestObj()) {
        const subId = stBindSub.dataset.stBindSub;
        ps.stBucketModal = null;
        return bindRuleToChest(selectedChestObj(), { kind: 'bucket', id: subId });
      }
      const stBTab = ev.target.closest('[data-st-btab]');
      if (stBTab) {
        ps.stBucketTab = stBTab.dataset.stBtab;
        return renderPlanner();
      }
      if (ev.target.id === 'btn-st-bmod-close' || ev.target.id === 'st-bucket-backdrop') {
        ps.stBucketModal = null;
        return renderPlanner();
      }
      const stJumpB = ev.target.closest('[data-st-bmod-jump]');
      if (stJumpB) {
        ps.stSelectedXY = stJumpB.dataset.stBmodJump;
        ps.stBucketModal = null;
        ps.stSyncColor = false;
        ps.stColorEdit = null;
        ps.stEditRule = null;
        ps.stInspectItem = null;
        return renderPlanner();
      }
      if (ev.target.id === 'btn-st-bmod-bind' && ps.stBucketModal && selectedChestObj()) {
        const bid = ps.stBucketModal;
        ps.stBucketModal = null;
        return bindRuleToChest(selectedChestObj(), { kind: 'bucket', id: bid });
      }
      const stAddB = ev.target.closest('[data-st-add-bucket]');
      if (stAddB && selectedChestObj()) return bindRuleToChest(selectedChestObj(), { kind: 'bucket', id: stAddB.dataset.stAddBucket });
      const stAddI = ev.target.closest('[data-st-add-item]');
      if (stAddI && selectedChestObj()) return bindRuleToChest(selectedChestObj(), { kind: 'item', id: stAddI.dataset.stAddItem });
      const stRmI = ev.target.closest('[data-st-rm-item]');
      if (stRmI && selectedChestObj() && ps.stData?.rules) {
        const sel = selectedChestObj();
        const rules = structuredClone(ps.stData.rules);
        const entry = rules.chests.find((r) => (sel.chestId && r.chestId === sel.chestId) || (r.location === ps.stLoc && r.x === sel.x && r.y === sel.y));
        if (entry) {
          entry.items = entry.items.filter((x) => x !== stRmI.dataset.stRmItem);
          return saveStorageRules(rules);
        }
      }
      const stRmB = ev.target.closest('[data-st-rm-bucket]');
      if (stRmB && selectedChestObj() && ps.stData?.rules) {
        const sel = selectedChestObj();
        const rules = structuredClone(ps.stData.rules);
        const entry = rules.chests.find((r) => (sel.chestId && r.chestId === sel.chestId) || (r.location === ps.stLoc && r.x === sel.x && r.y === sel.y));
        if (entry) {
          entry.buckets = entry.buckets.filter((x) => x !== stRmB.dataset.stRmBucket);
          return saveStorageRules(rules);
        }
      }
      if (ev.target.id === 'btn-st-save-chest' && selectedChestObj() && ps.stData?.rules) {
        const sel = selectedChestObj();
        const loc = ps.stData.map?.location || ps.stLoc;
        const rules = structuredClone(ps.stData.rules);
        let entry = rules.chests.find((r) => (sel.chestId && r.chestId === sel.chestId) || (r.location === loc && r.x === sel.x && r.y === sel.y));
        if (!entry) {
          entry = {
            chestId: makeChestId(sel, loc),
            location: loc, x: sel.x, y: sel.y,
            label: '', color: sel.color || [166, 118, 64], isDefaultColor: Boolean(sel.isDefaultColor),
            locked: false, items: [], buckets: [],
          };
          rules.chests.push(entry);
        }
        entry.label = ($('st-label')?.value || '').trim();
        entry.locked = Boolean($('st-locked')?.checked);
        if (ps.stColorEdit) {
          entry.color = ps.stColorEdit.rgb;
          entry.isDefaultColor = Boolean(ps.stColorEdit.isDefault);
        }
        return saveStorageRules(rules, [{
          chestId: entry.chestId, location: loc, x: sel.x, y: sel.y,
          syncColor: ps.stSyncColor, isDefaultColor: entry.isDefaultColor, color: entry.color,
        }]);
      }
      if (ev.target.id === 'btn-st-clear-chest' && selectedChestObj() && ps.stData?.rules) {
        const sel = selectedChestObj();
        const loc = ps.stData.map?.location || ps.stLoc;
        const rules = structuredClone(ps.stData.rules);
        rules.chests = rules.chests.filter((r) => !((sel.chestId && r.chestId === sel.chestId) || (r.location === loc && r.x === sel.x && r.y === sel.y)));
        return saveStorageRules(rules);
      }
      const migEl = ev.target.closest('[data-st-migrate]');
      if (migEl && ps.stData?.orphanedRules) {
        const [idxStr, cx, cy, cid] = migEl.dataset.stMigrate.split('|');
        const orp = ps.stData.orphanedRules[Number(idxStr)];
        if (orp) {
          const rules = structuredClone(ps.stData.rules);
          const entry = rules.chests.find((r) => r.chestId === orp.rule.chestId);
          if (entry) {
            entry.x = Number(cx);
            entry.y = Number(cy);
            if (cid) entry.chestId = cid;
            return saveStorageRules(rules, [{
              chestId: entry.chestId, location: entry.location, x: entry.x, y: entry.y,
              syncColor: true, isDefaultColor: entry.isDefaultColor, color: entry.color,
            }]);
          }
        }
      }
      const dropOrp = ev.target.closest('[data-st-drop-orphan]');
      if (dropOrp && ps.stData?.orphanedRules) {
        const orp = ps.stData.orphanedRules[Number(dropOrp.dataset.stDropOrphan)];
        if (orp) {
          const rules = structuredClone(ps.stData.rules);
          rules.chests = rules.chests.filter((r) => r.chestId !== orp.rule.chestId);
          return saveStorageRules(rules);
        }
      }

      const sf = ev.target.closest('[data-shop-filter]');
      if (sf) { ps.shopFilter = sf.dataset.shopFilter; return renderPlanner(); }
    });

    view.addEventListener('change', (ev) => {
      const id = ev.target.id;
      if (ev.target.dataset.pickCrop) {
        const cid = ev.target.dataset.pickCrop;
        if (ev.target.checked) ps.selectedCrops.add(cid);
        else ps.selectedCrops.delete(cid);
        const btn = $('btn-calc-pk');
        if (btn) btn.textContent = `仅看已选 PK (${ps.selectedCrops.size})`;
        return;
      }
      if (id === 'atlas-loc-select') {
        if (ev.target.value === '__world__') ps.atlasLevel = 'world';
        else { ps.selectedZone = ev.target.value; ps.atlasLevel = 'zone'; }
        ps.activePinIdx = 0;
        ps.mapZoom = 100;
        return renderPlanner();
      }
      if (id === 'farm-type-sel') {
        ps.farmTypeOverride = ev.target.value;
        ps.activePinIdx = 0;
        return renderPlanner();
      }
      if (id === 'chk-st-preset-unbound') {
        ps.stPresetOnlyUnbound = ev.target.checked;
        return openPresetModal(ps.stPresetMode);
      }
      if (id === 'chk-st-preset-color') {
        ps.stPresetSyncColor = ev.target.checked;
        return renderPlanner();
      }
      if (ev.target.dataset.stPresetChk) {
        const k = ev.target.dataset.stPresetChk;
        if (!ps.stPresetChecked) ps.stPresetChecked = new Set();
        if (ev.target.checked) ps.stPresetChecked.add(k);
        else ps.stPresetChecked.delete(k);
        return renderPlanner();
      }
      if (id === 'chk-lb-markers') {
        ps.lbShowMarkers = ev.target.checked;
        return renderPlanner();
      }
      if (id === 'calc-days') ps.days = Math.max(1, Math.min(224, Number(ev.target.value) || 28));
      else if (id === 'calc-tiles') ps.tiles = Math.max(1, Math.min(5000, Number(ev.target.value) || 1));
      else if (id === 'calc-lvl') ps.farmingLvl = Math.max(0, Math.min(14, Number(ev.target.value) || 0));
      else if (id === 'calc-fert') ps.fert = ev.target.value;
      else if (id === 'calc-sort') ps.sort = ev.target.value;
      else if (id === 'calc-tiller') ps.tiller = ev.target.checked;
      else if (id === 'calc-agri') ps.agriculturist = ev.target.checked;
      else if (id === 'calc-art') ps.artisan = ev.target.checked;
      else if (id === 'calc-seedcost') ps.includeSeedCost = ev.target.checked;
      else if (id === 'calc-hide') ps.hideUnreachable = ev.target.checked;
      else return;
      renderPlanner();
    });

    function handleSearch(el) {
      if (el.id === 'calc-search') {
        ps.calcQuery = el.value;
        const box = $('calc-list-body');
        const ctx = getCtx();
        if (box && ctx?.data) box.innerHTML = renderCalcBody(ctx);
      } else if (el.id === 'walnut-search') {
        ps.walnutQuery = el.value;
        const pos = el.selectionStart;
        renderPlanner();
        const nel = $('walnut-search');
        if (nel) { nel.focus(); if (typeof pos === 'number') nel.setSelectionRange(pos, pos); }
      } else if (el.id === 'st-item-search') {
        ps.stItemQuery = el.value;
        const pos = el.selectionStart;
        renderPlanner();
        const nel = $('st-item-search');
        if (nel) { nel.focus(); if (typeof pos === 'number') nel.setSelectionRange(pos, pos); }
      } else if (el.id === 'st-bmod-search') {
        ps.stBucketQuery = el.value;
        const pos = el.selectionStart;
        renderPlanner();
        const nel = $('st-bmod-search');
        if (nel) { nel.focus(); if (typeof pos === 'number') nel.setSelectionRange(pos, pos); }
      }
    }

    view.addEventListener('compositionstart', () => { ps.composing = true; });
    view.addEventListener('compositionend', (ev) => { ps.composing = false; handleSearch(ev.target); });
    view.addEventListener('input', (ev) => { if (!ev.isComposing && !ps.composing) handleSearch(ev.target); });

    // Drag-and-drop for Live Storage rules (chips -> dropzone or chest strip)
    view.addEventListener('dragstart', (ev) => {
      const chip = ev.target.closest('[data-drag-kind]');
      if (!chip || !ev.dataTransfer) return;
      ev.dataTransfer.setData('application/json', JSON.stringify({
        kind: chip.dataset.dragKind,
        id: chip.dataset.dragId,
      }));
      ev.dataTransfer.effectAllowed = 'copy';
    });
    view.addEventListener('dragover', (ev) => {
      const dz = ev.target.closest('#st-rule-dropzone, [data-st-chest]');
      if (!dz) return;
      ev.preventDefault();
      dz.classList.add('drag-over');
    });
    view.addEventListener('dragleave', (ev) => {
      const dz = ev.target.closest('#st-rule-dropzone, [data-st-chest]');
      if (dz) dz.classList.remove('drag-over');
    });
    view.addEventListener('drop', (ev) => {
      const dz = ev.target.closest('#st-rule-dropzone, [data-st-chest]');
      if (!dz) return;
      ev.preventDefault();
      dz.classList.remove('drag-over');
      let payload = null;
      try { payload = JSON.parse(ev.dataTransfer.getData('application/json') || 'null'); } catch { payload = null; }
      if (!payload) return;
      if (dz.dataset.stChest) {
        const chest = (ps.stData?.map?.chests || []).find((c) => `${c.x},${c.y}` === dz.dataset.stChest);
        if (chest) {
          ps.stSelectedXY = dz.dataset.stChest;
          bindRuleToChest(chest, payload);
        }
      } else if (selectedChestObj()) {
        bindRuleToChest(selectedChestObj(), payload);
      }
    });

    // Lightbox wheel zoom + left-click drag pan (no close conflict)
    view.addEventListener('wheel', (ev) => {
      if (!ps.lightbox || !ev.target.closest('#lb-stage')) return;
      ev.preventDefault();
      const delta = ev.deltaY < 0 ? 0.15 : -0.15;
      ps.lbZoom = Math.max(0.5, Math.min(4, +(ps.lbZoom + delta).toFixed(2)));
      const c = $('lb-content');
      const lbl = $('lb-zoom-lbl');
      if (c) c.style.transform = `translate(${ps.lbTx}px,${ps.lbTy}px) scale(${ps.lbZoom})`;
      if (lbl) lbl.textContent = `${Math.round(ps.lbZoom * 100)}%`;
    }, { passive: false });

    view.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0 || !ps.lightbox || !ev.target.closest('#lb-stage')) return;
      ps.lbDragging = true;
      ps.lbMoved = false;
      ps.lbStartX = ev.clientX;
      ps.lbStartY = ev.clientY;
      ps.lbOrigTx = ps.lbTx;
      ps.lbOrigTy = ps.lbTy;
      $('lb-stage')?.classList.add('dragging');
    });
    window.addEventListener('pointermove', (ev) => {
      if (!ps.lbDragging) return;
      const dx = ev.clientX - ps.lbStartX;
      const dy = ev.clientY - ps.lbStartY;
      if (Math.hypot(dx, dy) > 5) ps.lbMoved = true;
      ps.lbTx = ps.lbOrigTx + dx;
      ps.lbTy = ps.lbOrigTy + dy;
      const c = $('lb-content');
      if (c) c.style.transform = `translate(${ps.lbTx}px,${ps.lbTy}px) scale(${ps.lbZoom})`;
    });
    window.addEventListener('pointerup', () => {
      if (!ps.lbDragging) return;
      ps.lbDragging = false;
      $('lb-stage')?.classList.remove('dragging');
      setTimeout(() => { ps.lbMoved = false; }, 0);
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && ps.stBucketModal) {
        ps.stBucketModal = null;
        return renderPlanner();
      }
      if (ev.key === 'Escape' && ps.lightbox) {
        ps.lightbox = null;
        renderPlanner();
      }
    });
  }

  window.loadPlannerTab = async () => {
    const ctx = getCtx();
    if (ctx && !ctx.data) await ctx.ensureLoaded();
    renderPlanner();
  };
  window.onPlannerRefresh = () => {
    if (!$('tab-planner')?.hidden) renderPlanner();
  };
  window.onPlannerLiveWorld = () => {
    if (!$('tab-planner')?.hidden && ps.subtab === 'atlas') renderPlanner();
  };
  window.openAtlasLocation = async (zoneId, shopOrPointId) => {
    const ctx = getCtx();
    if (ctx && !ctx.data) await ctx.ensureLoaded();
    const zones = ctx?.data?.worldAtlas?.zones || [];
    const z = zones.find((x) => x.id === zoneId);
    ps.subtab = 'atlas';
    ps.atlasTab = z?.group === 'island' ? 'island' : 'mainland';
    if (z) {
      ps.selectedZone = z.id;
      ps.atlasLevel = 'zone';
      const idx = (z.subPoints || []).findIndex((sp) => sp.id === shopOrPointId || sp.shopId === shopOrPointId);
      ps.activePinIdx = idx >= 0 ? idx : 0;
    }
    const tabBtn = document.querySelector('.tabs [data-tab="planner"]');
    if (tabBtn && $('tab-planner').hidden) tabBtn.click();
    else renderPlanner();
  };

  wireEvents();
})();
