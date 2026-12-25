(() => {
  'use strict';

  const TERRAIN_COLOR = {
    W: '#234b73',
    D: '#5b422e',
    F: '#4a505c',
    T: '#2b5e36',
    R: '#c85a82',
    G: '#366b40',
    '.': '#3b3328',
    '#': '#181e26',
    _: '#282f39',
  };

  function rgbCss(rgb, isDef) {
    if (isDef || !Array.isArray(rgb) || rgb.length < 3) return 'rgb(166,118,64)';
    return `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`;
  }

  function create(canvas, opts = {}) {
    const st = {
      map: null,
      zoom: 12, // px per tile
      ox: 20,
      oy: 20,
      selectedKey: null,
      hoverKey: null,
      dragOverKey: null,
      dragging: false,
      painting: false,
      lastPaintTile: null,
      hoverTile: null,
      moved: false,
      sx: 0,
      sy: 0,
      sox: 0,
      soy: 0,
      overlayFn: opts.overlayFn || null,
    };

    function resize() {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return false;
      const dpr = window.devicePixelRatio || 1;
      const w = Math.round(rect.width * dpr);
      const h = Math.round(rect.height * dpr);
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      return true;
    }

    function fitToContent() {
      if (!st.map) return;
      const rect = canvas.getBoundingClientRect();
      const cw = rect.width || 680;
      const ch = rect.height || 460;
      const mw = st.map.width || 80;
      const mh = st.map.height || 65;
      st.zoom = Math.max(4, Math.min(28, Math.min((cw - 24) / mw, (ch - 24) / mh)));
      st.ox = (cw - mw * st.zoom) / 2;
      st.oy = (ch - mh * st.zoom) / 2;
      draw();
      if (typeof opts.onViewChange === 'function') opts.onViewChange({ zoom: st.zoom, ox: st.ox, oy: st.oy });
    }

    function focusChests() {
      const chests = st.map?.chests || [];
      if (!chests.length) return fitToContent();
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      for (const c of chests) {
        if (c.x < minX) minX = c.x;
        if (c.y < minY) minY = c.y;
        if (c.x > maxX) maxX = c.x;
        if (c.y > maxY) maxY = c.y;
      }
      const pad = 4;
      minX = Math.max(0, minX - pad);
      minY = Math.max(0, minY - pad);
      maxX = Math.min((st.map?.width || 80) - 1, maxX + pad);
      maxY = Math.min((st.map?.height || 65) - 1, maxY + pad);
      const rect = canvas.getBoundingClientRect();
      const cw = rect.width || 680;
      const ch = rect.height || 460;
      const spanX = Math.max(8, maxX - minX + 1);
      const spanY = Math.max(8, maxY - minY + 1);
      st.zoom = Math.max(8, Math.min(34, Math.min((cw - 32) / spanX, (ch - 32) / spanY)));
      st.ox = (cw - spanX * st.zoom) / 2 - minX * st.zoom;
      st.oy = (ch - spanY * st.zoom) / 2 - minY * st.zoom;
      draw();
      if (typeof opts.onViewChange === 'function') opts.onViewChange({ zoom: st.zoom, ox: st.ox, oy: st.oy });
    }

    function screenToTile(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      const lx = clientX - rect.left;
      const ly = clientY - rect.top;
      return {
        tx: Math.floor((lx - st.ox) / st.zoom),
        ty: Math.floor((ly - st.oy) / st.zoom),
        lx,
        ly,
      };
    }

    function hitChest(clientX, clientY) {
      if (!st.map?.chests?.length) return null;
      const rect = canvas.getBoundingClientRect();
      const lx = clientX - rect.left;
      const ly = clientY - rect.top;
      const tol = Math.max(st.zoom * 0.72, 12);
      let best = null;
      let bestDist = Infinity;
      for (const c of st.map.chests) {
        const cx = st.ox + (c.x + 0.5) * st.zoom;
        const cy = st.oy + (c.y + 0.5) * st.zoom;
        const d = Math.hypot(lx - cx, ly - cy);
        if (d <= tol && d < bestDist) {
          bestDist = d;
          best = c;
        }
      }
      return best;
    }

    function draw() {
      if (!resize() || !st.map) return;
      const ctx = canvas.getContext('2d');
      const dpr = window.devicePixelRatio || 1;
      const cw = canvas.width / dpr;
      const ch = canvas.height / dpr;
      ctx.save();
      ctx.scale(dpr, dpr);
      ctx.fillStyle = '#0c1218';
      ctx.fillRect(0, 0, cw, ch);

      const z = st.zoom;
      const ox = st.ox;
      const oy = st.oy;
      const mw = st.map.width || 80;
      const mh = st.map.height || 65;

      // Layer 0: Terrain
      const rows = st.map.terrain || [];
      const x0 = Math.max(0, Math.floor(-ox / z));
      const y0 = Math.max(0, Math.floor(-oy / z));
      const x1 = Math.min(mw - 1, Math.ceil((cw - ox) / z));
      const y1 = Math.min(mh - 1, Math.ceil((ch - oy) / z));
      if (!st.map.hideTerrain) {
        const strip = Boolean(st.map.stripLiveGround);
        for (let y = y0; y <= y1; y++) {
          const row = rows[y] || '';
          for (let x = x0; x <= x1; x++) {
            let chCode = row[x] || '.';
            if (strip && (chCode === 'D' || chCode === 'F' || chCode === 'T' || chCode === 'R' || chCode === 'G')) chCode = '.';
            ctx.fillStyle = TERRAIN_COLOR[chCode] || TERRAIN_COLOR['.'];
            ctx.fillRect(ox + x * z, oy + y * z, Math.ceil(z), Math.ceil(z));
          }
        }
      }

      if (z >= 10) {
        ctx.strokeStyle = 'rgba(255,255,255,0.04)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        for (let x = x0; x <= x1 + 1; x++) {
          const px = Math.round(ox + x * z) + 0.5;
          ctx.moveTo(px, oy + y0 * z);
          ctx.lineTo(px, oy + (y1 + 1) * z);
        }
        for (let y = y0; y <= y1 + 1; y++) {
          const py = Math.round(oy + y * z) + 0.5;
          ctx.moveTo(ox + x0 * z, py);
          ctx.lineTo(ox + (x1 + 1) * z, py);
        }
        ctx.stroke();
      }

      // Layer 2: Buildings
      if (!st.map.hideBuildings) for (const b of st.map.buildings || []) {
        const bx = ox + b.x * z;
        const by = oy + b.y * z;
        const bw = b.w * z;
        const bh = b.h * z;
        ctx.fillStyle = 'rgba(77, 163, 232, 0.20)';
        ctx.strokeStyle = 'rgba(77, 163, 232, 0.65)';
        ctx.lineWidth = 1.2;
        ctx.fillRect(bx, by, bw, bh);
        ctx.strokeRect(bx + 0.5, by + 0.5, Math.max(1, bw - 1), Math.max(1, bh - 1));
        if (z >= 7 && bw >= 24) {
          ctx.fillStyle = '#d7e6f5';
          ctx.font = `${Math.max(10, Math.min(12, Math.floor(z * 0.55)))}px system-ui, sans-serif`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText((b.name || b.type || '').slice(0, 8), bx + bw / 2, by + bh / 2);
        }
      }

      // Layer 3: Objects
      for (const o of st.map.objects || []) {
        const cx = ox + (o.x + 0.5) * z;
        const cy = oy + (o.y + 0.5) * z;
        const r = Math.max(2, z * 0.26);
        ctx.fillStyle = o.kind === 'sprinkler' ? '#4da3e8'
          : o.kind === 'scarecrow' ? '#e8b349'
            : 'rgba(181, 126, 232, 0.65)';
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fill();
      }

      if (typeof st.overlayFn === 'function') {
        st.overlayFn(ctx, { ox, oy, zoom: z, width: mw, height: mh });
      }

      // Layer 4: Chests
      if (!st.map.hideChests) for (const c of st.map.chests || []) {
        const key = `${c.x},${c.y}`;
        const pad = Math.max(1, z * 0.08);
        const cx = ox + c.x * z + pad;
        const cy = oy + c.y * z + pad;
        const size = Math.max(6, z - pad * 2);
        const isSel = st.selectedKey === key;
        const isDrop = st.dragOverKey === key;
        const isHover = st.hoverKey === key;
        const rule = c.rule || null;
        const hasRule = Boolean(rule && ((rule.items?.length) || (rule.buckets?.length)));

        ctx.fillStyle = rgbCss(c.color, c.isDefaultColor);
        ctx.fillRect(cx, cy, size, size);

        // BigChest double frame or normal frame
        ctx.strokeStyle = isDrop ? '#e8b349' : isSel ? '#4cc38a' : isHover ? '#ffffff' : 'rgba(12,18,24,0.88)';
        ctx.lineWidth = isDrop || isSel ? 2.6 : c.big ? 2 : 1.2;
        ctx.strokeRect(cx, cy, size, size);
        if (c.big && size >= 10) {
          ctx.strokeStyle = 'rgba(255,255,255,0.45)';
          ctx.lineWidth = 1;
          ctx.strokeRect(cx + 2, cy + 2, Math.max(2, size - 4), Math.max(2, size - 4));
        }

        // Fill bar at bottom
        if (size >= 8 && c.capacity > 0) {
          const ratio = Math.min(1, (c.used || 0) / c.capacity);
          ctx.fillStyle = 'rgba(0,0,0,0.65)';
          ctx.fillRect(cx + 1, cy + size - 3.5, size - 2, 2.5);
          ctx.fillStyle = ratio >= 0.9 ? '#e5635b' : ratio >= 0.65 ? '#e8b349' : '#4cc38a';
          ctx.fillRect(cx + 1, cy + size - 3.5, Math.max(1, (size - 2) * ratio), 2.5);
        }

        // Rule / Lock badge
        if (rule?.locked) {
          ctx.fillStyle = '#e5635b';
          ctx.beginPath();
          ctx.arc(cx + size - 2, cy + 2, Math.max(3, size * 0.2), 0, Math.PI * 2);
          ctx.fill();
        } else if (hasRule) {
          ctx.fillStyle = '#4cc38a';
          ctx.beginPath();
          ctx.arc(cx + size - 2, cy + 2, Math.max(2.6, size * 0.17), 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = '#6b8299';
          ctx.beginPath();
          ctx.arc(cx + size - 2, cy + 2, Math.max(2.2, size * 0.14), 0, Math.PI * 2);
          ctx.fill();
        }

        if ((isSel || isDrop || z >= 18) && (rule?.label || isSel || isDrop)) {
          const lbl = rule?.label || `(${c.x},${c.y})`;
          ctx.font = '11px system-ui, sans-serif';
          const tw = ctx.measureText(lbl).width + 8;
          ctx.fillStyle = 'rgba(12,18,24,0.88)';
          ctx.fillRect(cx + size / 2 - tw / 2, cy - 16, tw, 14);
          ctx.fillStyle = isDrop ? '#e8b349' : isSel ? '#4cc38a' : '#e8eef4';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(lbl, cx + size / 2, cy - 9);
        }
      }
      ctx.restore();
    }

    function onWheel(ev) {
      ev.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const lx = ev.clientX - rect.left;
      const ly = ev.clientY - rect.top;
      const factor = ev.deltaY < 0 ? 1.15 : 1 / 1.15;
      const nextZoom = Math.max(4, Math.min(44, st.zoom * factor));
      const scale = nextZoom / st.zoom;
      st.ox = lx - (lx - st.ox) * scale;
      st.oy = ly - (ly - st.oy) * scale;
      st.zoom = nextZoom;
      draw();
      if (typeof opts.onViewChange === 'function') opts.onViewChange({ zoom: st.zoom, ox: st.ox, oy: st.oy });
    }

    function onPointerDown(ev) {
      if (ev.button === 1 || (ev.button === 0 && !(typeof opts.isPaintMode === 'function' && opts.isPaintMode()))) {
        if (ev.button === 1) ev.preventDefault();
        st.dragging = true;
        st.moved = false;
        st.sx = ev.clientX;
        st.sy = ev.clientY;
        st.sox = st.ox;
        st.soy = st.oy;
        return;
      }
      if (ev.button === 0 && typeof opts.isPaintMode === 'function' && opts.isPaintMode()) {
        st.painting = true;
        const { tx, ty } = screenToTile(ev.clientX, ev.clientY);
        st.lastPaintTile = `${tx},${ty}`;
        if (typeof opts.onTilePaint === 'function') opts.onTilePaint(tx, ty, 'down');
      }
    }

    function onPointerMove(ev) {
      if (st.painting) {
        const { tx, ty } = screenToTile(ev.clientX, ev.clientY);
        const tk = `${tx},${ty}`;
        if (tk !== st.lastPaintTile) {
          st.lastPaintTile = tk;
          if (typeof opts.onTilePaint === 'function') opts.onTilePaint(tx, ty, 'move');
        }
        return;
      }
      if (st.dragging) {
        const dx = ev.clientX - st.sx;
        const dy = ev.clientY - st.sy;
        if (Math.hypot(dx, dy) > 4) st.moved = true;
        st.ox = st.sox + dx;
        st.oy = st.soy + dy;
        draw();
        if (typeof opts.onViewChange === 'function') opts.onViewChange({ zoom: st.zoom, ox: st.ox, oy: st.oy });
        return;
      }
      if (ev.target !== canvas) {
        let dirty = false;
        if (st.hoverKey !== null) {
          st.hoverKey = null;
          canvas.style.cursor = 'grab';
          dirty = true;
        }
        if (st.hoverTile !== null) {
          st.hoverTile = null;
          if (typeof opts.onTileHover === 'function') opts.onTileHover(null, null);
          dirty = true;
        }
        if (dirty) draw();
        return;
      }
      if (typeof opts.onTileHover === 'function') {
        const { tx, ty } = screenToTile(ev.clientX, ev.clientY);
        const tk = `${tx},${ty}`;
        if (tk !== st.hoverTile) {
          st.hoverTile = tk;
          opts.onTileHover(tx, ty);
          draw();
        }
      }
      const hit = st.map?.hideChests ? null : hitChest(ev.clientX, ev.clientY);
      const hk = hit ? `${hit.x},${hit.y}` : null;
      if (hk !== st.hoverKey) {
        st.hoverKey = hk;
        canvas.style.cursor = hit ? 'pointer' : (typeof opts.isPaintMode === 'function' && opts.isPaintMode() ? 'crosshair' : 'grab');
        draw();
      }
    }

    function onPointerUp(ev) {
      if (st.painting) {
        st.painting = false;
        st.lastPaintTile = null;
        const { tx, ty } = screenToTile(ev.clientX, ev.clientY);
        if (typeof opts.onTilePaint === 'function') opts.onTilePaint(tx, ty, 'up');
        return;
      }
      if (!st.dragging) return;
      st.dragging = false;
      if (!st.moved) {
        const hit = st.map?.hideChests ? null : hitChest(ev.clientX, ev.clientY);
        if (hit && typeof opts.onSelectChest === 'function') {
          st.selectedKey = `${hit.x},${hit.y}`;
          draw();
          opts.onSelectChest(hit);
        } else if (typeof opts.onTileClick === 'function') {
          const { tx, ty } = screenToTile(ev.clientX, ev.clientY);
          opts.onTileClick(tx, ty);
        }
      }
    }

    function onDragOver(ev) {
      const hit = hitChest(ev.clientX, ev.clientY);
      if (hit) {
        ev.preventDefault();
        if (ev.dataTransfer) ev.dataTransfer.dropEffect = 'copy';
      }
      const dk = hit ? `${hit.x},${hit.y}` : null;
      if (dk !== st.dragOverKey) {
        st.dragOverKey = dk;
        draw();
      }
    }

    function onDragLeave() {
      if (st.dragOverKey !== null) {
        st.dragOverKey = null;
        draw();
      }
    }

    function onDrop(ev) {
      ev.preventDefault();
      const hit = hitChest(ev.clientX, ev.clientY);
      st.dragOverKey = null;
      if (hit && typeof opts.onDropOnChest === 'function') {
        st.selectedKey = `${hit.x},${hit.y}`;
        let payload = null;
        try {
          payload = JSON.parse(ev.dataTransfer.getData('application/json') || ev.dataTransfer.getData('text/plain') || 'null');
        } catch { payload = null; }
        draw();
        opts.onDropOnChest(hit, payload);
      } else {
        draw();
      }
    }

    canvas.addEventListener('wheel', onWheel, { passive: false });
    canvas.addEventListener('pointerdown', onPointerDown);
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    canvas.addEventListener('dragover', onDragOver);
    canvas.addEventListener('dragleave', onDragLeave);
    canvas.addEventListener('drop', onDrop);

    return {
      setMap(map, autoFocus = false) {
        st.map = map;
        if (autoFocus) focusChests();
        else draw();
      },
      setSelected(x, y) {
        st.selectedKey = (x != null && y != null) ? `${x},${y}` : null;
        draw();
      },
      focusChests,
      fitToContent,
      zoomBy(factor) {
        const rect = canvas.getBoundingClientRect();
        const cx = (rect.width || 600) / 2;
        const cy = (rect.height || 400) / 2;
        const next = Math.max(4, Math.min(44, st.zoom * factor));
        const sc = next / st.zoom;
        st.ox = cx - (cx - st.ox) * sc;
        st.oy = cy - (cy - st.oy) * sc;
        st.zoom = next;
        draw();
        if (typeof opts.onViewChange === 'function') opts.onViewChange({ zoom: st.zoom, ox: st.ox, oy: st.oy });
      },
      getView() { return { zoom: st.zoom, ox: st.ox, oy: st.oy }; },
      setView(v) {
        if (!v || !Number.isFinite(v.zoom)) return;
        st.zoom = v.zoom;
        st.ox = v.ox;
        st.oy = v.oy;
        draw();
      },
      draw,
      setOverlayFn(fn) { st.overlayFn = fn; draw(); },
      destroy() {
        canvas.removeEventListener('wheel', onWheel);
        canvas.removeEventListener('pointerdown', onPointerDown);
        window.removeEventListener('pointermove', onPointerMove);
        window.removeEventListener('pointerup', onPointerUp);
        canvas.removeEventListener('dragover', onDragOver);
        canvas.removeEventListener('dragleave', onDragLeave);
        canvas.removeEventListener('drop', onDrop);
      },
    };
  }

  window.FarmCanvas = { create };
})();
