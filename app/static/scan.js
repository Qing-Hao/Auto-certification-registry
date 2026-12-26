// The grid scan: a wave of cells while the file is really being read, then a frame that locks on to each value.
export const still = matchMedia('(prefers-reduced-motion:reduce)').matches;
export const wait = ms => new Promise(r => setTimeout(r, still ? Math.min(ms, 60) : ms));

export function gridScan(paper) {
  const W = paper.clientWidth, H = paper.clientHeight, cols = W < 420 ? 12 : 20, rows = Math.max(6, Math.min(40, Math.round(H / (W / cols))));
  const el = document.createElement('div'); el.className = 'scan';
  el.innerHTML = `<div class="cells wave" style="grid-template:repeat(${rows},1fr)/repeat(${cols},1fr)">${Array.from({ length: cols * rows }, (_, n) => `<i style="--d:${Math.round((n % cols + Math.floor(n / cols)) / (cols + rows) * 1100 + Math.random() * 180)}ms"></i>`).join('')}</div><div class="aim" hidden><span class="fr"></span></div>`;
  paper.append(el);
  const cells = el.firstChild, aim = el.lastChild;
  return {
    stopWave() { cells.classList.remove('wave'); },
    async lock([x, y, w, h]) {  // fractions of the page
      const x0 = Math.max(0, Math.floor(x * cols)), y0 = Math.max(0, Math.floor(y * rows)), x1 = Math.min(cols, Math.ceil((x + w) * cols)), y1 = Math.min(rows, Math.ceil((y + h) * rows));
      aim.hidden = false; aim.classList.remove('lock');
      Object.assign(aim.style, { left: x0 / cols * 100 + '%', top: y0 / rows * 100 + '%', width: (x1 - x0) / cols * 100 + '%', height: (y1 - y0) / rows * 100 + '%' });
      await wait(300);
      cells.querySelectorAll('.ping').forEach(c => c.classList.remove('ping'));
      const cx = (x0 + x1 - 1) / 2, cy = (y0 + y1 - 1) / 2;
      for (let r = Math.max(0, y0 - 2); r < Math.min(rows, y1 + 2); r++) for (let c = Math.max(0, x0 - 2); c < Math.min(cols, x1 + 2); c++) {
        const cell = cells.children[r * cols + c]; cell.style.setProperty('--d', Math.round(Math.hypot(c - cx, r - cy) * 28) + 'ms'); cell.classList.add('ping');
      }
      aim.classList.add('lock');
      const mark = document.createElement('span'); mark.className = 'lock'; mark.style.cssText = `left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%`; el.before(mark);
    },
    end() { el.classList.add('off'); }
  };
}
