// Last page: rising sparks gather into "2027" while calm fireworks open around it.
window.newYear = (function () {
  const COLORS = ["#ffffff", "#8fe9ff", "#27d3f5", "#ffd98a", "#6f9bff"];
  const rand = (a, b) => a + Math.random() * (b - a), pick = (l) => l[Math.random() * l.length | 0];
  let ctx, W, H, id = 0, letters = [], sparks = [], rockets = [], began = 0, next = 0, last = 0;

  function setup(canvas) {
    const d = Math.min(devicePixelRatio || 1, 2);
    W = innerWidth; H = innerHeight; canvas.width = W * d; canvas.height = H * d;
    ctx = canvas.getContext("2d"); ctx.setTransform(d, 0, 0, d, 0, 0);
    const c = document.createElement("canvas"); c.width = W; c.height = Math.ceil(H * .5);
    const x = c.getContext("2d", { willReadFrequently: true });
    const font = Math.min(W * .34, H * .34, 300);
    x.font = `italic 800 ${font}px Saira, sans-serif`; x.textAlign = "center"; x.textBaseline = "middle";
    x.fillText("2027", W / 2, H * .25);
    const px = x.getImageData(0, 0, c.width, c.height).data, step = Math.max(3, Math.round(font / 42));
    letters = [];
    for (let v = 0; v < c.height; v += step) for (let u = 0; u < W; u += step)
      if (px[(v * c.width + u) * 4 + 3] > 130)
        letters.push({ x: u, y: v, fx: W / 2 + rand(-W * .6, W * .6), fy: H + rand(10, H * .5), wait: rand(0, .9),
                       k: rand(0, 6.28), c: u < W / 2 ? pick(["#fff", "#bff3ff", "#8fe9ff"]) : pick(["#fff", "#ffe9b8", "#ffd98a"]), s: step * rand(.32, .5) });
  }
  function burst(x, y) {
    const c = pick(COLORS), c2 = pick(COLORS), n = W < 700 ? 54 : 90, power = rand(120, 210);
    for (let i = 0; i < n; i++) {
      const a = i / n * 6.283, v = power * (i % 3 ? rand(.75, 1) : rand(.3, .55));
      sparks.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1, fade: rand(.42, .7), c: i % 3 ? c : c2 });
    }
  }
  function step(ms) {
    if (!began) { began = last = ms; next = 1.5; }
    const t = (ms - began) / 1000, dt = Math.min(.04, (ms - last) / 1000); last = ms;
    ctx.globalCompositeOperation = "source-over"; ctx.clearRect(0, 0, W, H);
    ctx.globalCompositeOperation = "lighter";
    if (t > next) {
      rockets.push({ x: Math.random() < .5 ? rand(W * .06, W * .3) : rand(W * .7, W * .94), y: H, top: rand(H * .1, H * .42), c: pick(COLORS) });
      next = t + (t < 7 ? rand(.35, .7) : rand(1.1, 2));
    }
    rockets = rockets.filter((r) => {
      r.y -= H * .95 * dt;
      const g = ctx.createLinearGradient(r.x, r.y, r.x, r.y + 46); g.addColorStop(0, r.c); g.addColorStop(1, "transparent");
      ctx.fillStyle = g; ctx.fillRect(r.x - 1, r.y, 2, 46);
      if (r.y > r.top) return true; burst(r.x, r.y); return false;
    });
    ctx.lineWidth = 1.6; ctx.lineCap = "round";
    sparks = sparks.filter((s) => {
      s.vx *= 1 - 1.5 * dt; s.vy = s.vy * (1 - 1.5 * dt) + 55 * dt; s.x += s.vx * dt; s.y += s.vy * dt; s.life -= s.fade * dt;
      if (s.life <= 0) return false;
      ctx.globalAlpha = s.life; ctx.strokeStyle = s.c; ctx.beginPath(); ctx.moveTo(s.x, s.y);
      ctx.lineTo(s.x - s.vx * .07, s.y - s.vy * .07); ctx.stroke(); return true;
    });
    letters.forEach((p) => {
      const q = Math.max(0, Math.min(1, (t - p.wait) / 1.7)), e = 1 - Math.pow(1 - q, 4);
      if (!q) return;
      ctx.globalAlpha = (.3 + .7 * e) * (.72 + .28 * Math.sin(t * 2.4 + p.k)); ctx.fillStyle = p.c;
      ctx.beginPath(); ctx.arc(p.fx + (p.x - p.fx) * e, p.fy + (p.y - p.fy) * e, p.s, 0, 6.283); ctx.fill();
    });
    ctx.globalAlpha = 1;
    id = requestAnimationFrame(step);
  }
  let canvas; const resize = () => setup(canvas);
  return {
    async start(el) {
      canvas = el; began = 0; sparks = []; rockets = [];
      await document.fonts.load("italic 800 100px Saira").catch(() => {});
      setup(el); addEventListener("resize", resize);
      if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
        letters.forEach((p) => { ctx.fillStyle = p.c; ctx.beginPath(); ctx.arc(p.x, p.y, p.s, 0, 6.283); ctx.fill(); });
      } else id = requestAnimationFrame(step);
    },
    stop() { cancelAnimationFrame(id); removeEventListener("resize", resize); },
  };
})();
