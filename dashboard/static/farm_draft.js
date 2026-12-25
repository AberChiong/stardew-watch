(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);

  const GROUND_BRUSHES = [
    { id: 'crop', label: '🌱 耕地', short: '耕', color: '#7c512f' },
    { id: 'path', label: '🪵 地板', short: '路', color: '#647080' },
    { id: 'tree', label: '🌳 树木', short: '树', color: '#1e6b3a' },
    { id: 'fruit_tree', label: '🍎 果树', short: '果', color: '#c85a82' },
    { id: 'grass', label: '🌿 牧草', short: '草', color: '#88c440' },
  ];

  const FACILITY_BRUSHES = [
    { id: 'sprinkler_3', label: '💧 铱洒5×5', short: '铱', color: '#9c6ade' },
    { id: 'sprinkler_4', label: '💧 加压7×7', short: '压', color: '#c87eff' },
    { id: 'sprinkler_2', label: '💧 优质3×3', short: '优', color: '#4da3e8' },
    { id: 'sprinkler_1', label: '💧 普通十字', short: '普', color: '#748699' },
    { id: 'scarecrow', label: '🎃 稻草人', short: '稻', color: '#e8b349' },
    { id: 'scarecrow_deluxe', label: '🎃 豪华稻草', short: '豪', color: '#f28b30' },
    { id: 'beehouse', label: '🐝 蜂房', short: '蜂', color: '#e8c249', liveId: '(BC)10' },
    { id: 'chest', label: '📦 箱子', short: '箱', color: '#b57b45' },
  ];

  const MACHINE_BRUSHES = [
    { id: 'keg', label: '🍷 小桶', short: '桶', color: '#c78846', liveId: '(BC)12' },
    { id: 'jar', label: '🥫 罐头瓶', short: '罐', color: '#d49d56', liveId: '(BC)15' },
    { id: 'dehydrator', label: '🍇 烘干机', short: '烘', color: '#b06947', liveId: '(BC)Dehydrator' },
    { id: 'smoker', label: '🐟 熏鱼机', short: '熏', color: '#7498b8', liveId: '(BC)FishSmoker' },
    { id: 'oil_maker', label: '🫒 产油机', short: '油', color: '#d9c04e', liveId: '(BC)19' },
    { id: 'cheese_press', label: '🧀 压酪机', short: '酪', color: '#e8b848', liveId: '(BC)16' },
    { id: 'mayo_machine', label: '🥚 蛋黄酱机', short: '蛋', color: '#e0d3a4', liveId: '(BC)24' },
    { id: 'loom', label: '🧶 织布机', short: '织', color: '#d17b99', liveId: '(BC)17' },
    { id: 'furnace', label: '🔥 熔炉', short: '炉', color: '#8f9aa6', liveId: '(BC)13' },
    { id: 'heavy_furnace', label: '⚒️ 重型熔炉', short: '重', color: '#697785', liveId: '(BC)HeavyFurnace' },
    { id: 'crystalarium', label: '💎 复制机', short: '宝', color: '#9f78e8', liveId: '(BC)21' },
    { id: 'charcoal_kiln', label: '🪨 煤炭窑', short: '炭', color: '#5b636e', liveId: '(BC)114' },
    { id: 'workbench', label: '🛠️ 工作台', short: '台', color: '#c084fc', liveId: '(BC)208' },
    { id: 'seed_maker', label: '🌾 种子机', short: '种', color: '#8ac44b', liveId: '(BC)25' },
    { id: 'lightning_rod', label: '⚡ 避雷针', short: '雷', color: '#5ca9e6', liveId: '(BC)9' },
    { id: 'recycling', label: '♻️ 回收机', short: '回', color: '#68b388', liveId: '(BC)20' },
    { id: 'bait_maker', label: '🪱 鱼饵机', short: '饵', color: '#e06c75', liveId: '(BC)BaitMaker' },
    { id: 'mushroom_log', label: '🍄 蘑菇桩', short: '菇', color: '#a86b4c', liveId: '(BC)MushroomLog' },
    { id: 'tapper', label: '🍯 树液器', short: '液', color: '#c98838', liveId: '(BC)105' },
  ];

  const CROP_BRUSHES = [
    { id: 'crop_ancient', label: '🍇 上古水果', short: '古', color: '#4da3e8' },
    { id: 'crop_starfruit', label: '⭐ 杨桃', short: '桃', color: '#f2c94c' },
    { id: 'crop_pineapple', label: '🍍 菠萝', short: '菠', color: '#e6b835' },
    { id: 'crop_strawberry', label: '🍓 草莓', short: '莓', color: '#e85b6a' },
    { id: 'crop_blueberry', label: '🫐 蓝莓', short: '蓝', color: '#527ce0' },
    { id: 'crop_cranberry', label: '🍒 蔓越莓', short: '蔓', color: '#c94058' },
    { id: 'crop_pumpkin', label: '🎃 南瓜', short: '瓜', color: '#e88835' },
    { id: 'crop_fairy_rose', label: '🌸 玫瑰仙子', short: '花', color: '#e875b4' },
    { id: 'crop_hops', label: '🌿 啤酒花', short: '啤', color: '#6ec458' },
    { id: 'crop_generic', label: '🌱 通用作物', short: '作', color: '#4cc38a' },
  ];

  const ALL_OBJ_BRUSHES = [...FACILITY_BRUSHES, ...MACHINE_BRUSHES, ...CROP_BRUSHES];
  const GROUND_MAP = Object.fromEntries(GROUND_BRUSHES.map((t) => [t.id, t]));
  const OBJ_MAP = Object.fromEntries(ALL_OBJ_BRUSHES.map((t) => [t.id, t]));
  const CROP_SET = new Set(CROP_BRUSHES.map((c) => c.id));
  const LIVE_OBJ_TO_KEY = {};
  for (const m of [...FACILITY_BRUSHES, ...MACHINE_BRUSHES]) {
    if (m.liveId) LIVE_OBJ_TO_KEY[m.liveId] = m.id;
  }
  const MAX_HISTORY = 60;

  const ds = {
    loc: 'Farm',
    loading: false,
    error: '',
    maps: {},        // { Farm: mapData, IslandWest: mapData }
    drafts: [],      // saved drafts from backend
    draft: null,     // working copy { id, name, location, buildings, ground, objects }
    dirty: false,
    confirmDel: false,
    activeLayer: 'L2', // 'L1' | 'L2'
    secOpen: { buildings: false, facilities: true, machines: false, crops: false },
    tool: 'select',    // 'select' | 'erase' | <groundKey> | <objKey> | 'building:<type>'
    eraseAllLayers: false,
    layers: { L0: true, L1: true, L2: true },
    overlays: { sprinkler: true, unwatered: true, scarecrow: true, junimo: true, beehouse: false, workbench: true },
    selBldUid: null,
    hoverTile: null,
    spacePan: false,
    undoStack: [],
    redoStack: [],
    canvas: null,
    cam: null,
    strokeSnapshot: null,
    wiredGlobal: false,
  };

  function getCtx() {
    return window.getWikiContext ? window.getWikiContext() : null;
  }

  function esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, (c) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function toast(msg, bad = false) {
    if (window.toast) window.toast(msg, bad ? 'error' : 'ok');
  }

  function parseSize(sz) {
    const m = String(sz || '').match(/(\d+)\s*[×xX]\s*(\d+)/);
    return m ? { w: Number(m[1]), h: Number(m[2]) } : { w: 3, h: 3 };
  }

  function getBuildingCatalog(ctx) {
    const list = ctx?.data?.buildings || [];
    return list
      .filter((b) => b.builder === 'Robin' || b.builder === 'Wizard')
      .map((b) => ({ ...b, ...parseSize(b.size) }));
  }

  function hydrateDraft(raw) {
    if (!raw) return null;
    const ground = structuredClone(raw.ground || {});
    const objects = structuredClone(raw.objects || {});
    if (!Object.keys(ground).length && !Object.keys(objects).length && raw.tiles) {
      for (const [k, v] of Object.entries(raw.tiles)) {
        if (GROUND_MAP[v]) ground[k] = v;
        else if (OBJ_MAP[v]) objects[k] = v;
      }
    }
    return {
      id: raw.id || '',
      name: raw.name || '未命名草图',
      location: raw.location === 'IslandWest' ? 'IslandWest' : 'Farm',
      updatedAt: raw.updatedAt || '',
      buildings: structuredClone(raw.buildings || []),
      ground,
      objects,
    };
  }

  function cloneFromLive(map, name) {
    const buildings = (map?.buildings || []).map((b, idx) => ({
      uid: `live-${idx}-${b.x}-${b.y}`,
      type: b.type,
      name: b.name || b.type,
      x: b.x,
      y: b.y,
      w: b.w,
      h: b.h,
      fixed: b.type === 'Farmhouse' || b.type === 'Greenhouse',
    }));
    const ground = {};
    const objects = {};
    const rows = map?.terrain || [];
    for (let y = 0; y < rows.length; y++) {
      const row = rows[y] || '';
      for (let x = 0; x < row.length; x++) {
        const ch = row[x];
        if (ch === 'D') ground[`${x},${y}`] = 'crop';
        else if (ch === 'F') ground[`${x},${y}`] = 'path';
        else if (ch === 'T') ground[`${x},${y}`] = 'tree';
        else if (ch === 'R') ground[`${x},${y}`] = 'fruit_tree';
        else if (ch === 'G') ground[`${x},${y}`] = 'grass';
      }
    }
    for (const o of (map?.objects || [])) {
      const k = `${o.x},${o.y}`;
      if (o.kind === 'sprinkler') {
        objects[k] = o.id === '(O)599' ? 'sprinkler_1' : o.id === '(O)621' ? 'sprinkler_2' : o.radius >= 3 ? 'sprinkler_4' : 'sprinkler_3';
      } else if (o.kind === 'scarecrow') {
        objects[k] = o.id === '(BC)167' || o.radius > 9 ? 'scarecrow_deluxe' : 'scarecrow';
      } else if (LIVE_OBJ_TO_KEY[o.id]) {
        objects[k] = LIVE_OBJ_TO_KEY[o.id];
      }
    }
    for (const c of (map?.chests || [])) {
      objects[`${c.x},${c.y}`] = 'chest';
    }
    return {
      id: '',
      name: name || `${map?.location === 'IslandWest' ? '姜岛' : '农场'}草图 ${ds.drafts.length + 1}`,
      location: map?.location || ds.loc,
      updatedAt: '',
      buildings,
      ground,
      objects,
    };
  }

  function makeBlankDraft(map) {
    const fixedBlds = (map?.buildings || [])
      .filter((b) => b.type === 'Farmhouse' || b.type === 'Greenhouse')
      .map((b, idx) => ({
        uid: `fixed-${idx}`,
        type: b.type,
        name: b.name || b.type,
        x: b.x,
        y: b.y,
        w: b.w,
        h: b.h,
        fixed: true,
      }));
    return {
      id: '',
      name: `空白草图 ${ds.drafts.length + 1}`,
      location: map?.location || ds.loc,
      updatedAt: '',
      buildings: fixedBlds,
      ground: {},
      objects: {},
    };
  }

  function snapshotDraft() {
    if (!ds.draft) return null;
    return JSON.stringify({ buildings: ds.draft.buildings, ground: ds.draft.ground, objects: ds.draft.objects });
  }

  function pushUndo(snapStr) {
    if (!snapStr) return;
    ds.undoStack.push(snapStr);
    if (ds.undoStack.length > MAX_HISTORY) ds.undoStack.shift();
    ds.redoStack = [];
    ds.dirty = true;
    ds.confirmDel = false;
  }

  function undo() {
    if (!ds.undoStack.length || !ds.draft) return;
    ds.redoStack.push(snapshotDraft());
    const prev = JSON.parse(ds.undoStack.pop());
    ds.draft.buildings = prev.buildings;
    ds.draft.ground = prev.ground;
    ds.draft.objects = prev.objects;
    ds.dirty = true;
    redrawOrRender(true);
  }

  function redo() {
    if (!ds.redoStack.length || !ds.draft) return;
    ds.undoStack.push(snapshotDraft());
    const next = JSON.parse(ds.redoStack.pop());
    ds.draft.buildings = next.buildings;
    ds.draft.ground = next.ground;
    ds.draft.objects = next.objects;
    ds.dirty = true;
    redrawOrRender(true);
  }

  function canPlaceBuilding(x, y, w, h, ignoreUid = null) {
    const map = ds.maps[ds.loc];
    if (!map || !ds.draft) return false;
    if (x < 0 || y < 0 || x + w > map.width || y + h > map.height) return false;
    const rows = map.terrain || [];
    for (let dy = 0; dy < h; dy++) {
      const row = rows[y + dy] || '';
      for (let dx = 0; dx < w; dx++) {
        const ch = row[x + dx] || '.';
        if (ch === 'W' || ch === '#') return false;
      }
    }
    for (const b of ds.draft.buildings) {
      if (ignoreUid && b.uid === ignoreUid) continue;
      if (x < b.x + b.w && x + w > b.x && y < b.y + b.h && y + h > b.y) return false;
    }
    return true;
  }

  function buildingAt(tx, ty) {
    if (!ds.draft) return null;
    for (let i = ds.draft.buildings.length - 1; i >= 0; i--) {
      const b = ds.draft.buildings[i];
      if (tx >= b.x && tx < b.x + b.w && ty >= b.y && ty < b.y + b.h) return b;
    }
    return null;
  }

  function computeCoverageStats() {
    const d = ds.draft;
    if (!d) return { crops: 0, watered: 0, unwatered: [], scared: 0, junimo: 0, objCounts: {}, cropCounts: {} };
    const watered = new Set();
    const scared = new Set();
    const junimo = new Set();
    const objCounts = {};
    const cropCounts = {};
    const cropTiles = [];

    for (const [k, v] of Object.entries(d.ground)) {
      if (v === 'crop') cropTiles.push(k);
    }

    for (const [k, v] of Object.entries(d.objects)) {
      objCounts[v] = (objCounts[v] || 0) + 1;
      if (CROP_SET.has(v)) {
        cropCounts[v] = (cropCounts[v] || 0) + 1;
        if (d.ground[k] !== 'crop') cropTiles.push(k);
      }
      const [x, y] = k.split(',').map(Number);
      if (v === 'sprinkler_1') {
        for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) watered.add(`${x + dx},${y + dy}`);
      } else if (v === 'sprinkler_2' || v === 'sprinkler_3' || v === 'sprinkler_4') {
        const r = v === 'sprinkler_2' ? 1 : v === 'sprinkler_3' ? 2 : 3;
        for (let dy = -r; dy <= r; dy++) {
          for (let dx = -r; dx <= r; dx++) {
            if (dx !== 0 || dy !== 0) watered.add(`${x + dx},${y + dy}`);
          }
        }
      } else if (v === 'scarecrow' || v === 'scarecrow_deluxe') {
        const r = v === 'scarecrow_deluxe' ? 17 : 9;
        const r2 = v === 'scarecrow_deluxe' ? 16.99 * 16.99 : 8.99 * 8.99;
        for (let dy = -r; dy <= r; dy++) {
          for (let dx = -r; dx <= r; dx++) {
            if (dx * dx + dy * dy < r2) scared.add(`${x + dx},${y + dy}`);
          }
        }
      }
    }

    for (const b of d.buildings) {
      if (b.type === 'Junimo Hut') {
        const cx = b.x + 1;
        const cy = b.y + 1;
        for (let dy = -8; dy <= 8; dy++) {
          for (let dx = -8; dx <= 8; dx++) {
            junimo.add(`${cx + dx},${cy + dy}`);
          }
        }
      }
    }

    // Only count plantable crop tiles (not tiles occupied by a sprinkler/scarecrow/machine)
    let totalCrops = 0;
    let wCnt = 0;
    let sCnt = 0;
    let jCnt = 0;
    const unwatered = [];
    for (const k of cropTiles) {
      const ov = d.objects[k];
      if (ov && !CROP_SET.has(ov)) continue;
      totalCrops++;
      if (watered.has(k)) wCnt++;
      else unwatered.push(k);
      if (scared.has(k)) sCnt++;
      if (junimo.has(k)) jCnt++;
    }
    return { crops: totalCrops, watered: wCnt, unwatered, scared: sCnt, junimo: jCnt, objCounts, cropCounts };
  }

  function computeDiffBill(ctx) {
    const liveMap = ds.maps[ds.loc];
    const d = ds.draft;
    if (!liveMap || !d) return { added: [], removed: [], gold: 0, mats: [], machineDiff: [] };
    const bCat = Object.fromEntries(getBuildingCatalog(ctx).map((b) => [b.id, b]));
    const liveCnt = {};
    const draftCnt = {};
    for (const b of (liveMap.buildings || [])) liveCnt[b.type] = (liveCnt[b.type] || 0) + 1;
    for (const b of d.buildings) draftCnt[b.type] = (draftCnt[b.type] || 0) + 1;

    const allTypes = new Set([...Object.keys(liveCnt), ...Object.keys(draftCnt)]);
    const added = [];
    const removed = [];
    let gold = 0;
    const matMap = {};

    for (const t of allTypes) {
      const diff = (draftCnt[t] || 0) - (liveCnt[t] || 0);
      const meta = bCat[t];
      const name = meta?.name || t;
      if (diff > 0) {
        added.push({ type: t, name, qty: diff, cost: (meta?.cost || 0) * diff });
        gold += (meta?.cost || 0) * diff;
        for (const m of (meta?.materials || [])) {
          matMap[m.id] = (matMap[m.id] || 0) + (m.qty || 0) * diff;
        }
      } else if (diff < 0) {
        removed.push({ type: t, name, qty: -diff });
      }
    }
    const mats = Object.entries(matMap).map(([id, qty]) => ({ id, qty })).sort((a, b) => b.qty - a.qty);

    // Live vs Draft facility/machine counts
    const liveObjCnt = {};
    for (const o of (liveMap.objects || [])) {
      const key = o.kind === 'sprinkler'
        ? (o.id === '(O)599' ? 'sprinkler_1' : o.id === '(O)621' ? 'sprinkler_2' : o.radius >= 3 ? 'sprinkler_4' : 'sprinkler_3')
        : o.kind === 'scarecrow'
          ? (o.id === '(BC)167' || o.radius > 9 ? 'scarecrow_deluxe' : 'scarecrow')
          : LIVE_OBJ_TO_KEY[o.id];
      if (key) liveObjCnt[key] = (liveObjCnt[key] || 0) + 1;
    }
    liveObjCnt.chest = (liveMap.chests || []).length;

    const draftObjCnt = {};
    for (const v of Object.values(d.objects)) {
      if (!CROP_SET.has(v)) draftObjCnt[v] = (draftObjCnt[v] || 0) + 1;
    }
    const machineDiff = [];
    for (const m of [...FACILITY_BRUSHES, ...MACHINE_BRUSHES]) {
      const dc = draftObjCnt[m.id] || 0;
      const lc = liveObjCnt[m.id] || 0;
      if (dc > 0 || lc > 0) machineDiff.push({ id: m.id, label: m.label, count: dc, delta: dc - lc });
    }
    return { added, removed, gold, mats, machineDiff };
  }

  async function ensureLoaded(forceMap = false) {
    if (ds.loading) return;
    ds.loading = true;
    ds.error = '';
    if (!$('tab-planner')?.hidden && window.getPlannerSubtab?.() === 'draft') renderDraftView();
    try {
      const reqs = [fetch('/api/farm-drafts', { credentials: 'same-origin' })];
      if (!ds.maps[ds.loc] || forceMap) {
        reqs.push(fetch(`/api/farm-map?where=${encodeURIComponent(ds.loc)}`, { credentials: 'same-origin' }));
      }
      const [dRes, mRes] = await Promise.all(reqs);
      const dData = await dRes.json();
      if (dData.ok) ds.drafts = dData.drafts || [];
      if (mRes) {
        const mData = await mRes.json();
        if (!mData.ok) ds.error = mData.error || '加载地图失败';
        else ds.maps[ds.loc] = mData.map;
      }
      if (!ds.draft || ds.draft.location !== ds.loc) {
        const match = ds.drafts.find((x) => x.location === ds.loc);
        ds.draft = match ? hydrateDraft(match) : cloneFromLive(ds.maps[ds.loc]);
        ds.dirty = !match;
        ds.undoStack = [];
        ds.redoStack = [];
        ds.selBldUid = null;
      }
    } catch {
      ds.error = '加载农场草图失败';
    } finally {
      ds.loading = false;
      if (!$('tab-planner')?.hidden && window.getPlannerSubtab?.() === 'draft') {
        renderDraftView();
      }
    }
  }

  async function saveCurrentDraft() {
    if (!ds.draft) return;
    try {
      const res = await fetch('/api/farm-drafts', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(ds.draft),
      });
      const data = await res.json();
      if (!data.ok) return toast(data.error || '保存失败', true);
      ds.drafts = data.drafts || [];
      ds.draft = hydrateDraft(data.draft);
      ds.dirty = false;
      toast('已保存农场草稿');
      renderDraftView();
    } catch {
      toast('保存草稿网络失败', true);
    }
  }

  async function deleteCurrentDraft() {
    if (!ds.draft?.id) {
      ds.draft = cloneFromLive(ds.maps[ds.loc]);
      ds.dirty = false;
      ds.confirmDel = false;
      return renderDraftView();
    }
    try {
      const res = await fetch('/api/farm-drafts/delete', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: ds.draft.id }),
      });
      const data = await res.json();
      if (!data.ok) return toast(data.error || '删除失败', true);
      ds.drafts = data.drafts || [];
      const next = ds.drafts.find((x) => x.location === ds.loc);
      ds.draft = next ? hydrateDraft(next) : cloneFromLive(ds.maps[ds.loc]);
      ds.dirty = !next;
      ds.confirmDel = false;
      ds.undoStack = [];
      ds.redoStack = [];
      toast('已删除草稿');
      renderDraftView();
    } catch {
      toast('删除草稿网络失败', true);
    }
  }

  function applyPaintAt(tx, ty) {
    const map = ds.maps[ds.loc];
    if (!map || !ds.draft) return false;
    if (tx < 0 || ty < 0 || tx >= map.width || ty >= map.height) return false;
    const ch = (map.terrain?.[ty] || '')[tx] || '.';
    const k = `${tx},${ty}`;

    if (ds.tool === 'erase') {
      let changed = false;
      if (ds.eraseAllLayers) {
        if (ds.draft.objects[k]) { delete ds.draft.objects[k]; changed = true; }
        if (ds.draft.ground[k]) { delete ds.draft.ground[k]; changed = true; }
      } else if (ds.activeLayer === 'L1') {
        if (ds.draft.ground[k]) { delete ds.draft.ground[k]; changed = true; }
      } else {
        if (ds.draft.objects[k]) { delete ds.draft.objects[k]; changed = true; }
      }
      return changed;
    }

    if (ch === 'W' || ch === '#') return false;
    if (buildingAt(tx, ty)) return false;

    if (GROUND_MAP[ds.tool]) {
      if (ds.draft.ground[k] !== ds.tool) {
        ds.draft.ground[k] = ds.tool;
        return true;
      }
      return false;
    }

    if (OBJ_MAP[ds.tool]) {
      let changed = false;
      if (CROP_SET.has(ds.tool) && ds.draft.ground[k] !== 'crop') {
        ds.draft.ground[k] = 'crop';
        changed = true;
      }
      if (ds.draft.objects[k] !== ds.tool) {
        ds.draft.objects[k] = ds.tool;
        changed = true;
      }
      return changed;
    }
    return false;
  }

  function drawDraftLayers(ctx, { ox, oy, zoom, width, height }) {
    const d = ds.draft;
    if (!d) return;

    const drawTileRect = (tx, ty, fill, inset = 0.5) => {
      if (tx < 0 || ty < 0 || tx >= width || ty >= height) return;
      ctx.fillStyle = fill;
      ctx.fillRect(ox + tx * zoom + inset, oy + ty * zoom + inset, Math.max(1, zoom - inset * 2), Math.max(1, zoom - inset * 2));
    };

    // ── Layer 1: Ground (pure solid tile colors only) + Buildings ──
    if (ds.layers.L1) {
      for (const [k, v] of Object.entries(d.ground)) {
        const meta = GROUND_MAP[v];
        if (!meta) continue;
        const [x, y] = k.split(',').map(Number);
        drawTileRect(x, y, meta.color, 0.4);
      }
      for (const b of d.buildings) {
        const bx = ox + b.x * zoom;
        const by = oy + b.y * zoom;
        const bw = b.w * zoom;
        const bh = b.h * zoom;
        const isSel = b.uid === ds.selBldUid;
        ctx.fillStyle = b.fixed ? 'rgba(110, 145, 180, 0.28)' : 'rgba(77, 163, 232, 0.24)';
        ctx.strokeStyle = isSel ? '#4cc38a' : (b.fixed ? 'rgba(140, 175, 210, 0.7)' : 'rgba(77, 163, 232, 0.85)');
        ctx.lineWidth = isSel ? 2.6 : 1.4;
        ctx.fillRect(bx, by, bw, bh);
        ctx.strokeRect(bx + 0.5, by + 0.5, Math.max(1, bw - 1), Math.max(1, bh - 1));
        if (zoom >= 7 && bw >= 22) {
          ctx.fillStyle = '#e6f0fa';
          ctx.font = `${Math.max(10, Math.min(12, Math.floor(zoom * 0.52)))}px system-ui, sans-serif`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText((b.name || b.type || '').slice(0, 8), bx + bw / 2, by + bh / 2);
        }
      }
    }

    // ── Layer 2: Crops, Sprinklers, Scarecrows, Chests & Artisan Machines ──
    if (ds.layers.L2) {
      for (const [k, v] of Object.entries(d.objects)) {
        const meta = OBJ_MAP[v];
        if (!meta) continue;
        const [x, y] = k.split(',').map(Number);
        const px = ox + x * zoom;
        const py = oy + y * zoom;
        if (CROP_SET.has(v)) {
          const rad = Math.max(2, zoom * 0.30);
          ctx.fillStyle = meta.color;
          ctx.beginPath();
          ctx.arc(px + zoom / 2, py + zoom / 2, rad, 0, Math.PI * 2);
          ctx.fill();
          if (zoom >= 13) {
            ctx.fillStyle = '#0c1218';
            ctx.font = `bold ${Math.max(7, Math.floor(zoom * 0.42))}px system-ui, sans-serif`;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(meta.short, px + zoom / 2, py + zoom / 2 + 0.5);
          }
        } else {
          const pad = Math.max(1, zoom * 0.10);
          ctx.fillStyle = meta.color;
          ctx.fillRect(px + pad, py + pad, Math.max(3, zoom - pad * 2), Math.max(3, zoom - pad * 2));
          ctx.strokeStyle = 'rgba(12,18,24,0.85)';
          ctx.lineWidth = 1;
          ctx.strokeRect(px + pad, py + pad, Math.max(3, zoom - pad * 2), Math.max(3, zoom - pad * 2));
          if (zoom >= 11) {
            ctx.fillStyle = '#0c1218';
            ctx.font = `bold ${Math.max(8, Math.floor(zoom * 0.50))}px system-ui, sans-serif`;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(meta.short, px + zoom / 2, py + zoom / 2 + 0.5);
          }
        }
      }
    }

    // ── Layer 3: High-contrast Visual Overlays (strictly ON TOP of L0/L1/L2) ──
    {
      const wateredSet = new Set();
      for (const [k, v] of Object.entries(d.objects)) {
        const [x, y] = k.split(',').map(Number);
        if (v === 'sprinkler_1') {
          for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) wateredSet.add(`${x + dx},${y + dy}`);
        } else if (v === 'sprinkler_2' || v === 'sprinkler_3' || v === 'sprinkler_4') {
          const r = v === 'sprinkler_2' ? 1 : v === 'sprinkler_3' ? 2 : 3;
          for (let dy = -r; dy <= r; dy++) {
            for (let dx = -r; dx <= r; dx++) {
              if (dx !== 0 || dy !== 0) wateredSet.add(`${x + dx},${y + dy}`);
            }
          }
        }
      }

      if (ds.overlays.sprinkler) {
        // Watered tile fill + bright corner marker so it pops over soil & crops
        for (const wk of wateredSet) {
          const [wx, wy] = wk.split(',').map(Number);
          if (wx < 0 || wy < 0 || wx >= width || wy >= height) continue;
          ctx.fillStyle = 'rgba(56, 189, 248, 0.30)';
          ctx.fillRect(ox + wx * zoom, oy + wy * zoom, Math.ceil(zoom), Math.ceil(zoom));
          if (zoom >= 9) {
            ctx.fillStyle = 'rgba(125, 211, 252, 0.92)';
            ctx.fillRect(ox + wx * zoom + 1.5, oy + wy * zoom + 1.5, Math.max(2, zoom * 0.2), Math.max(2, zoom * 0.2));
          }
        }
        // Crisp perimeter box per sprinkler
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.95)';
        ctx.lineWidth = 2;
        for (const [k, v] of Object.entries(d.objects)) {
          const [x, y] = k.split(',').map(Number);
          if (v === 'sprinkler_1') {
            for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
              ctx.strokeRect(ox + (x + dx) * zoom + 0.5, oy + (y + dy) * zoom + 0.5, zoom - 1, zoom - 1);
            }
          } else if (v === 'sprinkler_2' || v === 'sprinkler_3' || v === 'sprinkler_4') {
            const r = v === 'sprinkler_2' ? 1 : v === 'sprinkler_3' ? 2 : 3;
            const x0 = Math.max(0, x - r);
            const y0 = Math.max(0, y - r);
            const x1 = Math.min(width - 1, x + r);
            const y1 = Math.min(height - 1, y + r);
            ctx.strokeRect(ox + x0 * zoom + 0.5, oy + y0 * zoom + 0.5, (x1 - x0 + 1) * zoom - 1, (y1 - y0 + 1) * zoom - 1);
          }
        }
      }

      if (ds.overlays.unwatered) {
        ctx.save();
        ctx.strokeStyle = 'rgba(248, 113, 113, 0.95)';
        ctx.lineWidth = 1.6;
        ctx.setLineDash([3, 2]);
        for (const [k, v] of Object.entries(d.ground)) {
          if (v !== 'crop') continue;
          const ov = d.objects[k];
          if (ov && !CROP_SET.has(ov)) continue;
          if (wateredSet.has(k)) continue;
          const [ux, uy] = k.split(',').map(Number);
          ctx.strokeRect(ox + ux * zoom + 1, oy + uy * zoom + 1, Math.max(2, zoom - 2), Math.max(2, zoom - 2));
        }
        ctx.restore();
      }

      if (ds.overlays.scarecrow) {
        for (const [k, v] of Object.entries(d.objects)) {
          if (v !== 'scarecrow' && v !== 'scarecrow_deluxe') continue;
          const [x, y] = k.split(',').map(Number);
          const rad = v === 'scarecrow_deluxe' ? 16.99 : 8.99;
          ctx.fillStyle = 'rgba(245, 158, 11, 0.12)';
          ctx.strokeStyle = 'rgba(245, 158, 11, 0.85)';
          ctx.lineWidth = 1.6;
          ctx.beginPath();
          ctx.arc(ox + (x + 0.5) * zoom, oy + (y + 0.5) * zoom, rad * zoom, 0, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
        }
      }

      if (ds.overlays.junimo) {
        for (const b of d.buildings) {
          if (b.type !== 'Junimo Hut') continue;
          const rx = ox + (b.x + 1 - 8) * zoom;
          const ry = oy + (b.y + 1 - 8) * zoom;
          ctx.fillStyle = 'rgba(52, 211, 153, 0.15)';
          ctx.strokeStyle = 'rgba(52, 211, 153, 0.92)';
          ctx.lineWidth = 1.8;
          ctx.fillRect(rx, ry, 17 * zoom, 17 * zoom);
          ctx.strokeRect(rx, ry, 17 * zoom, 17 * zoom);
        }
      }

      if (ds.overlays.beehouse) {
        for (const [k, v] of Object.entries(d.objects)) {
          if (v !== 'beehouse') continue;
          const [x, y] = k.split(',').map(Number);
          for (let dy = -5; dy <= 5; dy++) {
            for (let dx = -5; dx <= 5; dx++) {
              if (Math.abs(dx) + Math.abs(dy) <= 5) drawTileRect(x + dx, y + dy, 'rgba(250, 204, 21, 0.16)', 0);
            }
          }
        }
      }

      if (ds.overlays.workbench) {
        ctx.save();
        ctx.setLineDash([4, 3]);
        ctx.strokeStyle = 'rgba(192, 132, 252, 0.95)';
        ctx.fillStyle = 'rgba(192, 132, 252, 0.18)';
        ctx.lineWidth = 2;
        for (const [k, v] of Object.entries(d.objects)) {
          if (v !== 'workbench') continue;
          const [x, y] = k.split(',').map(Number);
          ctx.fillRect(ox + (x - 1) * zoom, oy + (y - 1) * zoom, 3 * zoom, 3 * zoom);
          ctx.strokeRect(ox + (x - 1) * zoom + 0.5, oy + (y - 1) * zoom + 0.5, 3 * zoom - 1, 3 * zoom - 1);
        }
        ctx.restore();
      }
    }

    // ── Ghost Placement Preview ──
    if (ds.hoverTile && ds.tool !== 'select') {
      const { x, y } = ds.hoverTile;
      if (ds.tool.startsWith('building:')) {
        const bId = ds.tool.slice(9);
        const meta = getBuildingCatalog(getCtx()).find((b) => b.id === bId);
        if (meta) {
          const ok = canPlaceBuilding(x, y, meta.w, meta.h);
          ctx.fillStyle = ok ? 'rgba(76, 195, 138, 0.34)' : 'rgba(229, 99, 91, 0.38)';
          ctx.strokeStyle = ok ? '#4cc38a' : '#e5635b';
          ctx.lineWidth = 2;
          ctx.fillRect(ox + x * zoom, oy + y * zoom, meta.w * zoom, meta.h * zoom);
          ctx.strokeRect(ox + x * zoom, oy + y * zoom, meta.w * zoom, meta.h * zoom);
        }
      } else {
        ctx.strokeStyle = ds.tool === 'erase' ? '#e5635b' : '#ffffff';
        ctx.lineWidth = 1.8;
        ctx.strokeRect(ox + x * zoom, oy + y * zoom, zoom, zoom);
      }
    }
  }

  function mapForCanvas(base) {
    return {
      ...base,
      buildings: [],
      objects: [],
      hideChests: true,
      hideBuildings: true,
      hideTerrain: !ds.layers.L0,
      stripLiveGround: true,
    };
  }

  function redrawOrRender(fullRender = false) {
    if (fullRender) {
      const view = $('planner-view');
      if (view && window.getPlannerSubtab?.() === 'draft') {
        view.innerHTML = render();
        mount();
      }
      return;
    }
    if (ds.canvas && ds.draft) {
      const base = ds.maps[ds.loc];
      if (base) ds.canvas.setMap(mapForCanvas(base), false);
    }
  }

  function render() {
    if (!ds.maps[ds.loc] && !ds.loading && !ds.error) {
      setTimeout(() => ensureLoaded(false), 0);
    }
    const ctx = getCtx();
    const map = ds.maps[ds.loc];
    const d = ds.draft;
    const locDrafts = ds.drafts.filter((x) => x.location === ds.loc);

    const topBar = `
      <div class="panel st-toolbar">
        <div class="btn-group">
          <button type="button" class="btn small ${ds.loc === 'Farm' ? 'active' : ''}" data-dr-loc="Farm">🏠 本岛农场</button>
          <button type="button" class="btn small ${ds.loc === 'IslandWest' ? 'active' : ''}" data-dr-loc="IslandWest">🏝️ 姜岛农场</button>
          <select id="dr-select" style="max-width:170px">
            ${!d?.id ? `<option value="" selected>${esc(d?.name || '新草图')} (未保存)</option>` : ''}
            ${locDrafts.map((x) => `<option value="${esc(x.id)}" ${d?.id === x.id ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}
          </select>
          <input id="dr-name" type="text" maxlength="40" value="${esc(d?.name || '')}" placeholder="草图名称" style="width:130px">
        </div>
        <div class="btn-group">
          <button type="button" class="btn small" id="btn-dr-clone" title="从当前游戏存档实景复制建筑、耕地与工匠机器">➕ 从实况克隆</button>
          <button type="button" class="btn small ghost" id="btn-dr-blank">🧹 空白</button>
          <button type="button" class="btn small ghost" id="btn-dr-undo" ${ds.undoStack.length ? '' : 'disabled'} title="Ctrl+Z">↩</button>
          <button type="button" class="btn small ghost" id="btn-dr-redo" ${ds.redoStack.length ? '' : 'disabled'} title="Ctrl+Y">↪</button>
          <button type="button" class="btn small primary" id="btn-dr-save">💾 保存${ds.dirty ? ' *' : ''}</button>
          ${ds.confirmDel
            ? `<button type="button" class="btn small danger" id="btn-dr-del-yes">确认删除</button><button type="button" class="btn small ghost" id="btn-dr-del-no">取消</button>`
            : `<button type="button" class="btn small ghost" id="btn-dr-del">🗑️</button>`}
        </div>
      </div>`;

    if (ds.error) return topBar + `<div class="panel"><span class="error">${esc(ds.error)}</span></div>`;
    if (!map || !d) return topBar + '<div class="panel muted">正在加载农场地图与草稿…</div>';

    const stats = computeCoverageStats();
    const bill = computeDiffBill(ctx);
    const bCat = getBuildingCatalog(ctx);
    const itemMap = ctx?.data?.items || {};
    const icoHtml = (id, sz = 16) => (ctx?.spriteHtml && itemMap[id]?.icon ? ctx.spriteHtml(itemMap[id].icon, sz) : '');
    const selBld = ds.selBldUid ? d.buildings.find((b) => b.uid === ds.selBldUid) : null;

    const renderSec = (secKey, title, count, bodyHtml) => {
      const open = Boolean(ds.secOpen[secKey]);
      return `
        <div class="draft-sec">
          <button type="button" class="draft-sec-toggle" data-dr-sec="${secKey}" aria-expanded="${open}">
            <span><strong>${title}</strong> <span class="muted small">(${count})</span></span>
            <span class="muted small">${open ? '▾ 收起' : '▸ 展开'}</span>
          </button>
          ${open ? `<div class="draft-sec-body">${bodyHtml}</div>` : ''}
        </div>`;
    };

    const l1Palette = `
      <div class="draft-tool-group">
        <span class="small muted">L1 基建：</span>
        ${GROUND_BRUSHES.map((t) => `<button type="button" class="btn small ${ds.tool === t.id ? 'active' : ''}" data-dr-tool="${t.id}">${t.label}</button>`).join('')}
      </div>
      ${renderSec('buildings', '建筑', bCat.length, `
        <div class="draft-bld-grid">
          ${bCat.map((b) => `
            <button type="button" class="btn small ${ds.tool === `building:${b.id}` ? 'active' : ''}" data-dr-tool="building:${esc(b.id)}" title="${esc(b.name)} · ${b.w}×${b.h} · ${b.cost ? `${b.cost}g` : '免费'}">
              ${esc(b.name)} <span class="muted">${b.w}×${b.h}</span>
            </button>`).join('')}
        </div>`)}`;

    const l2Palette = `
      ${renderSec('facilities', '设施', FACILITY_BRUSHES.length + 1, `
        <div class="draft-tool-group">
          ${FACILITY_BRUSHES.map((t) => `<button type="button" class="btn small ${ds.tool === t.id ? 'active' : ''}" data-dr-tool="${t.id}">${t.label}</button>`).join('')}
          <button type="button" class="btn small ${ds.tool === 'building:Junimo Hut' ? 'active' : ''}" data-dr-tool="building:Junimo Hut" title="祝尼魔屋 (3×2) · 17×17 自动收菜">🌿 祝尼魔屋 3×2</button>
        </div>`)}
      ${renderSec('machines', '工匠', MACHINE_BRUSHES.length, `
        <div class="draft-tool-group">
          ${MACHINE_BRUSHES.map((t) => `<button type="button" class="btn small ${ds.tool === t.id ? 'active' : ''}" data-dr-tool="${t.id}">${t.label}</button>`).join('')}
        </div>`)}
      ${renderSec('crops', '作物', CROP_BRUSHES.length, `
        <div class="draft-tool-group">
          ${CROP_BRUSHES.map((t) => `<button type="button" class="btn small ${ds.tool === t.id ? 'active' : ''}" data-dr-tool="${t.id}" title="绘制作物时会自动铺好 L1 耕地">${t.label}</button>`).join('')}
        </div>`)}`;

    const activeToolLabel = ds.tool === 'select' ? '🖐️ 平移/选建筑'
      : ds.tool === 'erase' ? `🧽 擦除${ds.eraseAllLayers ? '全层' : ds.activeLayer}`
      : ds.tool.startsWith('building:') ? `🏠 ${bCat.find((b) => b.id === ds.tool.slice(9))?.name || ds.tool.slice(9)}`
      : (GROUND_MAP[ds.tool]?.label || OBJ_MAP[ds.tool]?.label || ds.tool);

    return topBar + `
      <div class="draft-layout">
        <div class="col">
          <div class="panel">
            <div class="farm-canvas-wrap draft-canvas-tall">
              <canvas id="dr-canvas"></canvas>
              <div class="canvas-hud">
                <button type="button" class="btn small" id="btn-dr-fit">🗺️ 全图</button>
                <button type="button" class="btn small" data-dr-zoom="1.25">+</button>
                <button type="button" class="btn small" data-dr-zoom="0.8">-</button>
              </div>
            </div>
            <div class="canvas-legend" style="margin-top:.45rem">
              <span><span class="leg-dot" style="background:#234b73"></span>水域</span>
              <span><span class="leg-dot" style="background:#3b3328"></span>可耕土</span>
              <span><span class="leg-dot" style="background:#181e26;border:1px solid #455261"></span>悬崖/墙</span>
              <span><span class="leg-dot" style="background:#7c512f"></span>耕地</span>
              <span><span class="leg-dot" style="background:#647080"></span>地板</span>
              <span><span class="leg-dot" style="background:#1e6b3a"></span>树木</span>
              <span><span class="leg-dot" style="background:#c85a82"></span>果树</span>
              <span><span class="leg-dot" style="background:#88c440"></span>牧草</span>
              <span><span class="leg-dot" style="background:#38bdf8"></span>洒水</span>
              <span><span class="leg-dot" style="background:#f87171"></span>漏浇</span>
            </div>
            <div class="row nowrap" style="justify-content:space-between;margin-top:.3rem">
              <span id="dr-hover-readout" class="small muted">悬停地图查看坐标与地块类型</span>
              <span class="muted small">Space/中键平移 · Ctrl+Z 撤销</span>
            </div>
          </div>

          <div class="panel" style="margin-top:.65rem">
            <div class="panel-head">
              <strong>耕地与覆盖率统计</strong>
              <button type="button" class="btn small primary" id="btn-dr-to-calc" ${stats.crops ? '' : 'disabled'}>
                🌱 导入种植计算器 (${stats.crops} 格)
              </button>
            </div>
            <div class="draft-stat-grid">
              <div class="mini-stat"><span class="muted small">规划耕地</span><strong>${stats.crops} 格</strong></div>
              <div class="mini-stat"><span class="muted small">洒水 / 漏浇</span><strong>${stats.watered} / <span class="${stats.unwatered.length ? 'warn' : ''}">${stats.unwatered.length}</span></strong></div>
              <div class="mini-stat"><span class="muted small">稻草人保护</span><strong>${stats.scared} / ${stats.crops}</strong></div>
              <div class="mini-stat"><span class="muted small">祝尼魔覆盖</span><strong>${stats.junimo} 格</strong></div>
            </div>
            ${Object.keys(stats.cropCounts).length ? `
              <div class="chip-wrap" style="margin-top:.45rem">
                ${CROP_BRUSHES.filter((c) => stats.cropCounts[c.id]).map((c) => `<span class="pill">${c.label} ×${stats.cropCounts[c.id]}</span>`).join('')}
              </div>` : ''}
          </div>

          ${selBld ? `
            <div class="panel" style="margin-top:.65rem">
              <div class="panel-head">
                <strong>选中建筑：${esc(selBld.name)} (${selBld.w}×${selBld.h}) @ (${selBld.x},${selBld.y})</strong>
                <div class="btn-group">
                  ${!selBld.fixed ? `<button type="button" class="btn small" id="btn-dr-bld-move">↕ 移动位置</button><button type="button" class="btn small danger" id="btn-dr-bld-rm">🗑️ 移除</button>` : '<span class="pill">固定建筑</span>'}
                  <button type="button" class="btn small ghost" data-open-kind="building" data-open-id="${esc(selBld.type)}">📖 图鉴</button>
                </div>
              </div>
            </div>` : ''}
        </div>

        <div class="col">
          <div class="panel">
            <div class="panel-head"><strong>图层显示与视觉覆盖</strong></div>
            <div class="draft-layer-row">
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-vis="L0" ${ds.layers.L0 ? 'checked' : ''}> L0 地形底图</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-vis="L1" ${ds.layers.L1 ? 'checked' : ''}> L1 基建建筑</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-vis="L2" ${ds.layers.L2 ? 'checked' : ''}> L2 作物工匠</label>
            </div>
            <div class="draft-layer-row" style="margin-top:.4rem;padding-top:.4rem;border-top:1px solid var(--line)">
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-ov="sprinkler" ${ds.overlays.sprinkler ? 'checked' : ''}> 💧洒水</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-ov="unwatered" ${ds.overlays.unwatered ? 'checked' : ''}> 🔴漏浇预警</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-ov="scarecrow" ${ds.overlays.scarecrow ? 'checked' : ''}> 🎃稻草人</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-ov="junimo" ${ds.overlays.junimo ? 'checked' : ''}> 🌿祝尼魔</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-ov="beehouse" ${ds.overlays.beehouse ? 'checked' : ''}> 🐝蜂房</label>
              <label class="small" style="cursor:pointer"><input type="checkbox" data-dr-ov="workbench" ${ds.overlays.workbench ? 'checked' : ''}> 🛠️工作台</label>
            </div>
          </div>

          <div class="panel" style="margin-top:.65rem">
            <div class="panel-head">
              <strong>🎨 画笔与建筑工具箱</strong>
              <span class="pill">${esc(activeToolLabel)}</span>
            </div>
            <div class="draft-layer-bar">
              <div class="btn-group">
                <button type="button" class="btn small ${ds.tool === 'select' ? 'active' : ''}" data-dr-tool="select">🖐️ 平移/选建筑</button>
                <button type="button" class="btn small ${ds.tool === 'erase' ? 'active' : ''}" data-dr-tool="erase">🧽 擦除${ds.eraseAllLayers ? '全层' : ds.activeLayer}</button>
                <label class="small" style="display:inline-flex;align-items:center;gap:.2rem;margin-left:.2rem;cursor:pointer" title="勾选后橡皮擦同时清空 L1+L2">
                  <input type="checkbox" id="chk-dr-erase-all" ${ds.eraseAllLayers ? 'checked' : ''}> 全层
                </label>
              </div>
              <div class="btn-group">
                <button type="button" class="btn small ${ds.activeLayer === 'L1' ? 'active' : ''}" data-dr-layer="L1">L1 基建与建筑</button>
                <button type="button" class="btn small ${ds.activeLayer === 'L2' ? 'active' : ''}" data-dr-layer="L2">L2 作物与工匠</button>
              </div>
            </div>
            <div style="margin-top:.45rem">${ds.activeLayer === 'L1' ? l1Palette : l2Palette}</div>
          </div>

          <div class="panel" style="margin-top:.65rem">
            <div class="panel-head">
              <strong>实况 vs 草图 Diff 与清单</strong>
              <span class="pill ${bill.gold ? 'warn' : 'ok'}">${bill.gold ? `预计 ${bill.gold.toLocaleString()}g` : '无新增建筑费用'}</span>
            </div>
            ${(bill.added.length || bill.removed.length) ? `
              <div class="draft-bill">
                ${bill.added.map((a) => `<div class="small"><span class="ok">+${a.qty}</span> ${esc(a.name)}（${a.cost.toLocaleString()}g）</div>`).join('')}
                ${bill.removed.map((r) => `<div class="small"><span class="warn">-${r.qty}</span> ${esc(r.name)}</div>`).join('')}
              </div>
              ${bill.mats.length ? `
                <div class="small muted" style="margin:.45rem 0 .25rem">建筑材料总计（点击看图鉴）：</div>
                <div class="chip-wrap">
                  ${bill.mats.map((m) => `<button type="button" class="wiki-chip" data-open-kind="item" data-open-id="${esc(m.id)}">${icoHtml(m.id, 16)} ${esc(itemMap[m.id]?.name || m.id)} ×${m.qty}</button>`).join('')}
                </div>` : ''}`
              : '<span class="muted small">当前草图建筑数量与实况一致</span>'}
            ${bill.machineDiff.length ? `
              <div class="small muted" style="margin:.55rem 0 .25rem;padding-top:.45rem;border-top:1px solid var(--line)">设施与工匠机器统计（vs 实况）：</div>
              <div class="chip-wrap">
                ${bill.machineDiff.map((m) => `
                  <span class="pill">${m.label} ×${m.count}${m.delta !== 0 ? ` <strong class="${m.delta > 0 ? 'ok' : 'warn'}">(${m.delta > 0 ? `+${m.delta}` : m.delta})</strong>` : ''}</span>`).join('')}
              </div>` : ''}
          </div>
        </div>
      </div>`;
  }

  function mount() {
    const el = $('dr-canvas');
    const base = ds.maps[ds.loc];
    if (!el || !window.FarmCanvas || !base || !ds.draft) return;
    destroyCanvas();
    const hasCam = ds.cam && ds.cam.loc === ds.loc;
    ds.canvas = window.FarmCanvas.create(el, {
      isPaintMode: () => !ds.spacePan && ds.tool !== 'select' && !ds.tool.startsWith('building:'),
      onTilePaint: (tx, ty, phase) => {
        if (phase === 'down') {
          ds.strokeSnapshot = snapshotDraft();
          if (applyPaintAt(tx, ty)) ds.canvas?.draw();
        } else if (phase === 'move') {
          if (applyPaintAt(tx, ty)) ds.canvas?.draw();
        } else if (phase === 'up') {
          if (ds.strokeSnapshot && ds.strokeSnapshot !== snapshotDraft()) {
            pushUndo(ds.strokeSnapshot);
            redrawOrRender(true);
          }
          ds.strokeSnapshot = null;
        }
      },
      onTileHover: (tx, ty) => {
        ds.hoverTile = (tx == null || ty == null) ? null : { x: tx, y: ty };
        const elOut = $('dr-hover-readout');
        if (!elOut) return;
        if (tx == null || ty == null || !ds.draft) {
          elOut.textContent = '悬停地图查看坐标与地块类型';
          return;
        }
        const ch = (base.terrain?.[ty] || '')[tx] || '.';
        const l0 = ch === 'W' ? '水域' : ch === '#' ? '悬崖/墙' : ch === '_' ? '平地' : '可耕土';
        const k = `${tx},${ty}`;
        const g = GROUND_MAP[ds.draft.ground[k]]?.label;
        const o = OBJ_MAP[ds.draft.objects[k]]?.label;
        const b = buildingAt(tx, ty)?.name;
        const parts = [`(${tx},${ty}) ${l0}`, g ? `L1:${g}` : '', b ? `建筑:${b}` : '', o ? `L2:${o}` : ''].filter(Boolean);
        elOut.textContent = parts.join(' · ');
      },
      onTileClick: (tx, ty) => {
        if (ds.tool.startsWith('building:')) {
          const bId = ds.tool.slice(9);
          const meta = getBuildingCatalog(getCtx()).find((b) => b.id === bId);
          if (!meta) return;
          if (!canPlaceBuilding(tx, ty, meta.w, meta.h)) {
            return toast('该位置超出边界、有水域/障碍或与其他建筑重叠', true);
          }
          pushUndo(snapshotDraft());
          const uid = `b-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 5)}`;
          ds.draft.buildings.push({ uid, type: meta.id, name: meta.name, x: tx, y: ty, w: meta.w, h: meta.h, fixed: false });
          ds.selBldUid = uid;
          redrawOrRender(true);
          return;
        }
        if (ds.tool === 'select') {
          const b = buildingAt(tx, ty);
          ds.selBldUid = b ? b.uid : null;
          redrawOrRender(true);
        }
      },
      onViewChange: (v) => {
        ds.cam = { loc: ds.loc, ...v };
      },
      overlayFn: drawDraftLayers,
    });
    ds.canvas.setMap(mapForCanvas(base), false);
    if (hasCam) ds.canvas.setView(ds.cam);
    else ds.canvas.fitToContent();
  }

  function destroyCanvas() {
    if (ds.canvas) {
      ds.canvas.destroy();
      ds.canvas = null;
    }
  }

  function wireEvents() {
    if (!ds.wiredGlobal) {
      ds.wiredGlobal = true;
      window.addEventListener('keydown', (ev) => {
        if ($('tab-planner')?.hidden || window.getPlannerSubtab?.() !== 'draft') return;
        const tag = (document.activeElement?.tagName || '').toUpperCase();
        if (['INPUT', 'TEXTAREA', 'SELECT'].includes(tag)) return;
        if (ev.code === 'Space') {
          if (!ds.spacePan) ds.spacePan = true;
          ev.preventDefault();
        } else if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z') {
          ev.preventDefault();
          if (ev.shiftKey) redo(); else undo();
        } else if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'y') {
          ev.preventDefault();
          redo();
        }
      });
      window.addEventListener('keyup', (ev) => {
        if (ev.code === 'Space' && ds.spacePan) ds.spacePan = false;
      });
    }

    const view = $('planner-view');
    if (!view) return;
    view.addEventListener('click', (ev) => {
      if (window.getPlannerSubtab?.() !== 'draft') return;
      const locBtn = ev.target.closest('[data-dr-loc]');
      if (locBtn) {
        ds.loc = locBtn.dataset.drLoc;
        ds.cam = null;
        ds.draft = null;
        ds.selBldUid = null;
        return ensureLoaded(false);
      }
      const layerBtn = ev.target.closest('[data-dr-layer]');
      if (layerBtn) {
        ds.activeLayer = layerBtn.dataset.drLayer;
        return redrawOrRender(true);
      }
      const toolBtn = ev.target.closest('[data-dr-tool]');
      if (toolBtn) {
        ds.tool = toolBtn.dataset.drTool;
        if (GROUND_MAP[ds.tool] || (ds.tool.startsWith('building:') && ds.tool !== 'building:Junimo Hut')) {
          ds.activeLayer = 'L1';
        } else if (OBJ_MAP[ds.tool]) {
          ds.activeLayer = 'L2';
        }
        return redrawOrRender(true);
      }
      const zoomBtn = ev.target.closest('[data-dr-zoom]');
      if (zoomBtn) { ds.canvas?.zoomBy(Number(zoomBtn.dataset.drZoom) || 1); return; }
      const secBtn = ev.target.closest('[data-dr-sec]');
      if (secBtn) {
        const k = secBtn.dataset.drSec;
        ds.secOpen[k] = !ds.secOpen[k];
        return redrawOrRender(true);
      }
      if (ev.target.id === 'btn-dr-fit') { ds.canvas?.fitToContent(); return; }
      if (ev.target.id === 'btn-dr-clone') {
        ds.draft = cloneFromLive(ds.maps[ds.loc]);
        ds.dirty = true;
        ds.undoStack = [];
        ds.redoStack = [];
        ds.selBldUid = null;
        toast('已从实况克隆农场布局、耕地与工匠机器');
        return redrawOrRender(true);
      }
      if (ev.target.id === 'btn-dr-blank') {
        ds.draft = makeBlankDraft(ds.maps[ds.loc]);
        ds.dirty = true;
        ds.undoStack = [];
        ds.redoStack = [];
        ds.selBldUid = null;
        return redrawOrRender(true);
      }
      if (ev.target.id === 'btn-dr-undo') return undo();
      if (ev.target.id === 'btn-dr-redo') return redo();
      if (ev.target.id === 'btn-dr-save') return saveCurrentDraft();
      if (ev.target.id === 'btn-dr-del') { ds.confirmDel = true; return redrawOrRender(true); }
      if (ev.target.id === 'btn-dr-del-no') { ds.confirmDel = false; return redrawOrRender(true); }
      if (ev.target.id === 'btn-dr-del-yes') return deleteCurrentDraft();
      if (ev.target.id === 'btn-dr-bld-rm' && ds.selBldUid && ds.draft) {
        pushUndo(snapshotDraft());
        ds.draft.buildings = ds.draft.buildings.filter((b) => b.uid !== ds.selBldUid);
        ds.selBldUid = null;
        return redrawOrRender(true);
      }
      if (ev.target.id === 'btn-dr-bld-move' && ds.selBldUid && ds.draft) {
        const b = ds.draft.buildings.find((x) => x.uid === ds.selBldUid);
        if (b && !b.fixed) {
          pushUndo(snapshotDraft());
          ds.draft.buildings = ds.draft.buildings.filter((x) => x.uid !== b.uid);
          ds.selBldUid = null;
          ds.tool = `building:${b.type}`;
          ds.activeLayer = 'L1';
          toast(`请在地图点击「${b.name}」的新位置`);
          return redrawOrRender(true);
        }
      }
      if (ev.target.id === 'btn-dr-to-calc') {
        const stats = computeCoverageStats();
        if (window.importDraftTilesToCalc) {
          window.importDraftTilesToCalc(stats.crops, ds.loc);
        }
      }
    });

    view.addEventListener('change', (ev) => {
      if (window.getPlannerSubtab?.() !== 'draft') return;
      if (ev.target.id === 'dr-select') {
        const found = ds.drafts.find((x) => x.id === ev.target.value);
        if (found) {
          ds.draft = hydrateDraft(found);
          ds.dirty = false;
          ds.undoStack = [];
          ds.redoStack = [];
          ds.selBldUid = null;
          redrawOrRender(true);
        }
      } else if (ev.target.id === 'dr-name' && ds.draft) {
        ds.draft.name = ev.target.value.trim() || '未命名草图';
        ds.dirty = true;
      } else if (ev.target.id === 'chk-dr-erase-all') {
        ds.eraseAllLayers = ev.target.checked;
        redrawOrRender(true);
      } else if (ev.target.dataset.drVis) {
        ds.layers[ev.target.dataset.drVis] = ev.target.checked;
        redrawOrRender(true);
      } else if (ev.target.dataset.drOv) {
        ds.overlays[ev.target.dataset.drOv] = ev.target.checked;
        ds.canvas?.draw();
      }
    });
  }

  function renderDraftView() {
    const view = $('planner-view');
    if (!view) return;
    view.innerHTML = render();
    mount();
  }

  window.FarmDraft = { render, mount, destroy: destroyCanvas, wireEvents };
})();
