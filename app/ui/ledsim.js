// Approximate strip simulation for the 3D preview. LED 0 = strip start.
(function () {
  const hex2 = h => { h = h.replace('#', ''); if (h.length === 3) h = h.split('').map(c => c + c).join(''); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); };
  const lerp = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
  const sc = (c, k) => [c[0] * k, c[1] * k, c[2] * k];
  const smooth = k => k * k * (3 - 2 * k);
  const pal = (cols, x) => { const n = cols.length, f = ((x % n) + n) % n, i = Math.floor(f); return lerp(cols[i], cols[(i + 1) % n], smooth(f - i)); };
  const BLACK = [0, 0, 0];

  function colorsOf(list) { return (list || []).filter(c => c && c !== '#000' && c !== '#111' && c !== '#000000').map(hex2); }

  // desc: {kind:'off'} | {kind:'uniform', color:[r,g,b]} | {kind:'mode', name, cols} | {kind:'scene', cols}
  window.simulateStrip = function (desc, t, N, speed, bright) {
    const out = new Array(N);
    const B = Math.max(0.05, (bright ?? 100) / 100);
    if (!desc || desc.kind === 'off') { out.fill(BLACK); return out; }
    if (desc.kind === 'uniform') { out.fill(desc.color); return out; }
    const sp = 0.25 + (speed / 100) * 2.6;
    const T = t * sp;
    let cols = colorsOf(desc.cols); if (!cols.length) cols = [[255, 0, 0], [0, 255, 0], [0, 0, 255]];
    const name = (desc.name || '').toLowerCase();
    const rev = /reverse|magic back/.test(name);
    const dir = rev ? -1 : 1;
    for (let i = 0; i < N; i++) {
      const u = i / (N - 1);                     // 0 = strip start -> 1 = strip end
      const mid = Math.abs(u - 0.5) * 2;          // 0 at the centre -> 1 at both ends
      let c;
      if (desc.kind === 'scene') {
        c = pal(cols, u * 1.5 - T * 0.25);
        c = sc(c, 0.75 + 0.25 * Math.sin(i * 1.7 + T * 3));
      } else if (/jump/.test(name)) {
        c = cols[Math.floor(T * 1.5) % cols.length];
      } else if (/strobe/.test(name)) {
        c = (T * 4 % 1) < 0.35 ? cols[Math.floor(T * 4) % cols.length] : BLACK;
      } else if (/gradual|energy/.test(name)) {
        c = pal(cols, T * 0.6);
        if (/energy/.test(name)) c = sc(c, 0.4 + 0.6 * Math.abs(Math.sin(T * 3)));
      } else if (/marquee/.test(name)) {
        c = ((Math.floor(i / 3) + Math.floor(T * 6) * dir) % 2 + 2) % 2 ? cols[0] : sc(cols[0], 0.08);
      } else if (/close|open/.test(name)) {
        const open = /open/.test(name);
        const ph = (T * 0.5) % 1, k = Math.floor(T * 0.5);
        const lit = open ? mid < ph : mid > 1 - ph;
        c = lit ? cols[k % cols.length] : (cols.length > 1 ? cols[(k + cols.length - 1) % cols.length] : sc(cols[0], 0.05));
      } else if (/-dot in /.test(name)) {
        // "X-Dot in Y Running": Y background, running X dot
        const bg = cols[1] || [255, 255, 255], fg = cols[0];
        const head = ((T * 0.45 * dir) % 1 + 1) % 1;
        const d = Math.min(Math.abs(u - head), 1 - Math.abs(u - head));
        c = d < 0.025 ? fg : sc(bg, 0.55);
      } else if (/ in /.test(name)) {
        // "7-Color in Red Running": solid background, scrolling rainbow
        const bg = cols[cols.length - 1], head = ((T * 0.35 * dir) % 1 + 1) % 1;
        const d = ((u - head) % 1 + 1) % 1;
        c = d < 0.25 ? pal(cols.slice(0, -1), d * 24) : sc(bg, 0.6);
      } else if (/tail/.test(name)) {
        const head = ((T * 0.5 * dir) % 1 + 1) % 1;
        let d = rev ? ((u - head) % 1 + 1) % 1 : ((head - u) % 1 + 1) % 1;
        const base = cols.length > 2 ? pal(cols, T * 0.5) : cols[0];
        c = sc(base, Math.max(0, 1 - d * 6) ** 1.5);
      } else if (/water/.test(name)) {
        c = sc(pal(cols, u * 3 - T * dir), 0.35 + 0.65 * Math.max(0, Math.sin((u * 10 - T * 2 * dir) * Math.PI)) ** 2);
      } else if (/flow/.test(name)) {
        const k = Math.max(0, Math.sin((u * 3 - T * 0.8 * dir) * Math.PI)) ** 3;
        c = lerp(cols[0], cols[1] || cols[0], k);
      } else if (/running|race|wave|flush|trans|magic|auto play/.test(name)) {
        const w = /wave/.test(name) ? 0.5 + 0.5 * Math.sin((u * 6 - T * 2 * dir) * Math.PI) : 1;
        c = sc(pal(cols, u * (/running|race/.test(name) ? 4 : 2) - T * dir), w);
      } else {
        c = pal(cols, u * 2 - T * dir);
      }
      out[i] = sc(c, B);
    }
    return out;
  };
})();
