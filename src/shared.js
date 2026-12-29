/* Trader Tools shared helpers. Plain JS, no dependencies. */
const TT = (() => {
  // Snapshot location: local ./data first (review copy), then the repo itself (cached for minutes),
  // then jsDelivr as a fallback. jsDelivr caches a branch for up to 12 hours, so it may not come first.
  const BASES = [
    './data/',
    'https://raw.githubusercontent.com/AzureCapital/trader-tools-public/main/data/',
    'https://cdn.jsdelivr.net/gh/AzureCapital/trader-tools-public@main/data/'
  ];
  const cache = new Map();

  const TTL = 10 * 60000; // a tab that stays open fetches again after ten minutes

  function load(file) {
    const hit = cache.get(file);
    if (!hit || Date.now() - hit.at > TTL) {
      const entry = { at: Date.now() };
      cache.set(file, entry);
      entry.p = (async () => {
        let lastErr = new Error('no data');
        for (const base of BASES) {
          try {
            const ctl = typeof AbortController === 'function' ? new AbortController() : null;
            const timer = ctl && setTimeout(() => ctl.abort(), 12000);
            const r = await fetch(base + file, { cache: 'no-cache', signal: ctl ? ctl.signal : undefined })
              .finally(() => clearTimeout(timer));
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return await r.json();
          } catch (e) { lastErr = e; }
        }
        cache.delete(file); // the next attempt may try again
        throw lastErr;
      })();
    }
    return cache.get(file).p;
  }

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const store = key => ({
    get(fallback = null) { try { const v = localStorage.getItem(key); return v == null ? fallback : JSON.parse(v); } catch (e) { return fallback; } },
    set(v) { try { localStorage.setItem(key, JSON.stringify(v)); } catch (e) { /* private mode: keep working in memory */ } }
  });

  const num = (v, dp = 2) => (v == null || !isFinite(v)) ? '–' : Number(v).toLocaleString('nl-NL', { minimumFractionDigits: dp, maximumFractionDigits: dp });
  const int = v => (v == null || !isFinite(v)) ? '–' : Math.round(v).toLocaleString('nl-NL');
  const money = (v, cur = '$', dp = 0) => (v == null || !isFinite(v)) ? '–' : (v < 0 ? '−' : '') + cur + Math.abs(v).toLocaleString('nl-NL', { minimumFractionDigits: dp, maximumFractionDigits: dp });
  const pct = (v, dp = 1, sign = false) => (v == null || !isFinite(v)) ? '–' : (sign && v > 0 ? '+' : v < 0 && Math.abs(v * 100).toFixed(dp) > 0 ? '−' : '') + num(Math.abs(v) * 100, dp) + '%';

  const tz = () => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone; } catch (e) { return 'local'; } };
  const fmtTime = d => new Intl.DateTimeFormat('nl-NL', { hour: '2-digit', minute: '2-digit' }).format(d);
  const fmtDay = d => new Intl.DateTimeFormat('nl-NL', { weekday: 'short', day: 'numeric', month: 'short' }).format(d);
  const fmtStamp = d => new Intl.DateTimeFormat('nl-NL', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZoneName: 'short' }).format(d);

  function ago(iso) {
    const s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (s < 60) return 'zojuist';
    if (s < 3570) return Math.round(s / 60) + ' min geleden';
    if (s < 86400) return Math.round(s / 3600) + ' u geleden';
    return Math.round(s / 86400) + ' d geleden';
  }
  function until(iso) {
    const m = Math.ceil((new Date(iso).getTime() - Date.now()) / 60000);
    if (m <= 0) return 'nu';
    if (m < 60) return 'over ' + m + ' min';
    if (m < 1440) return 'over ' + Math.floor(m / 60) + ' u ' + (m % 60) + ' min';
    return 'over ' + Math.floor(m / 1440) + ' d ' + Math.floor((m % 1440) / 60) + ' u';
  }

  // Status line: green when fresh, amber when older than maxAgeH, red when unavailable.
  function status(el, generatedAt, source, maxAgeH = 8) {
    if (!el) return;
    if (!generatedAt) {
      el.innerHTML = '<span class="dot err"></span><span>Gegevens niet beschikbaar.</span>';
      return;
    }
    const d = new Date(generatedAt);
    const stale = (Date.now() - d.getTime()) / 3600000 > maxAgeH;
    el.innerHTML = '<span class="dot' + (stale ? ' stale' : '') + '"></span>' +
      '<span>' + (stale ? '<strong>Verouderde gegevens</strong> · stand van ' : 'Bijgewerkt ') + esc(fmtStamp(d)) + ' · ' + esc(source) + '</span>';
  }

  // Simple inline SVG line chart. series: [{name, values:[], color, dash}], labels: []
  function lineChart(labels, series, { w = 640, h = 220, zero = false } = {}) {
    const all = series.flatMap(s => s.values).filter(v => v != null && isFinite(v));
    if (!all.length) return '<div class="empty">Nog geen gegevens.</div>';
    let min = Math.min(...all), max = Math.max(...all);
    if (zero) { min = Math.min(min, 0); max = Math.max(max, 0); }
    if (min === max) { min -= 1; max += 1; }
    const pad = 28, x = i => pad + (i / Math.max(1, labels.length - 1)) * (w - pad * 2);
    const y = v => h - 22 - ((v - min) / (max - min)) * (h - 44);
    const paths = series.map(s => {
      let d = '';
      s.values.forEach((v, i) => { if (v == null) return; d += (d ? 'L' : 'M') + x(i).toFixed(1) + ',' + y(v).toFixed(1); });
      return '<path d="' + d + '" fill="none" stroke="' + s.color + '" stroke-width="2.2" stroke-linejoin="round"' + (s.dash ? ' stroke-dasharray="5 4"' : '') + '/>';
    }).join('');
    const zeroLine = (min < 0 && max > 0) ? '<line x1="' + pad + '" x2="' + (w - pad) + '" y1="' + y(0) + '" y2="' + y(0) + '" stroke="#c9d0cd"/>' : '';
    const first = labels[0] || '', last = labels[labels.length - 1] || '';
    return '<svg viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Grafiek" style="width:100%;height:auto">' +
      zeroLine + paths +
      '<text x="' + pad + '" y="' + (h - 4) + '" font-size="11" fill="#66706c">' + esc(first) + '</text>' +
      '<text x="' + (w - pad) + '" y="' + (h - 4) + '" font-size="11" fill="#66706c" text-anchor="end">' + esc(last) + '</text>' +
      '<text x="4" y="' + (y(max) + 4) + '" font-size="11" fill="#66706c">' + esc(num(max, Math.abs(max) < 10 ? 2 : 0)) + '</text>' +
      '<text x="4" y="' + (y(min) + 4) + '" font-size="11" fill="#66706c">' + esc(num(min, Math.abs(min) < 10 ? 2 : 0)) + '</text>' +
      '</svg>';
  }

  function toast(msg) {
    let t = $('#tt-toast');
    if (!t) { t = document.createElement('div'); t.id = 'tt-toast'; t.className = 'toast'; t.setAttribute('role', 'status'); document.body.appendChild(t); }
    t.textContent = msg; t.classList.add('show');
    clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('show'), 1800);
  }

  // Parse "1.2%", "250K", "-0.3M", "$1,200" into a number for surprise checks.
  function parseEco(v) {
    if (v == null || v === '') return null;
    const s = String(v).trim().replace(/,/g, '');
    const m = s.match(/^(-?\d*\.?\d+)\s*([KMBT%]?)/i);
    if (!m) return null;
    const mult = { K: 1e3, M: 1e6, B: 1e9, T: 1e12, '%': 1 }[m[2].toUpperCase()] ?? 1;
    return parseFloat(m[1]) * mult;
  }

  const isStale = (iso, maxAgeH) => !iso || (Date.now() - new Date(iso).getTime()) / 3600000 > maxAgeH;
  const fmtDate = s => new Intl.DateTimeFormat('nl-NL', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(s + 'T00:00:00Z'));
  const localDay = (d = new Date()) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');

  return { isStale, fmtDate, localDay, load, $, $$, esc, store, num, int, money, pct, tz, fmtTime, fmtDay, fmtStamp, ago, until, status, lineChart, toast, parseEco };
})();
