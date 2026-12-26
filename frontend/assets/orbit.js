// Tiny white particles revolving around the logo behind the page.
(function () {
  const canvas = document.getElementById("orbit"), logo = document.getElementById("logo");
  const ctx = canvas.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let W, H, cx, cy, R, dots = [], frame = 0;

  // one soft glowing dot, drawn once and reused
  const glow = document.createElement("canvas"); glow.width = glow.height = 32;
  const g = glow.getContext("2d"), grad = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  grad.addColorStop(0, "#fff"); grad.addColorStop(.18, "rgba(255,255,255,.95)");
  grad.addColorStop(.4, "rgba(190,235,255,.3)"); grad.addColorStop(1, "rgba(190,235,255,0)");
  g.fillStyle = grad; g.fillRect(0, 0, 32, 32);

  function size() {
    const d = Math.min(devicePixelRatio || 1, 2);
    W = innerWidth; H = innerHeight; canvas.width = W * d; canvas.height = H * d;
    ctx.setTransform(d, 0, 0, d, 0, 0);
    cx = W / 2;
    if (W <= 700) { cy = 18 + Math.min(W * .3, H * .156); R = Math.min(W * .8, H * .42) / 2 * 1.05; }  // logo sits on top
    else { cy = H * .48; R = Math.min(W * .94, H * 1.22) / 2; }
    const n = W < 700 ? 70 : 150;
    dots = Array.from({ length: n }, () => {
      const r = .55 + Math.random() * .75;
      return { r, a: Math.random() * 6.283, v: (.05 + Math.random() * .07) / r, flat: .5 + Math.random() * .35,
               s: 2.5 + Math.random() * Math.random() * 9, t: Math.random() * 6.283, tv: 1 + Math.random() * 2.2 };
    });
    if (still) draw(0);
  }
  function draw(ms) {
    const t = ms / 1000;
    ctx.clearRect(0, 0, W, H);
    for (const p of dots) {
      const a = p.a + t * p.v * 2, x = Math.cos(a) * p.r * R, y = Math.sin(a) * p.r * R * p.flat;
      const near = .65 + .35 * Math.sin(a);                         // brighter in front, dimmer behind
      ctx.globalAlpha = near * (.45 + .55 * Math.abs(Math.sin(p.t + t * p.tv)));
      const s = p.s * (.75 + .5 * near);
      ctx.drawImage(glow, cx + x * .985 - y * .17 - s, cy + y * .985 + x * .17 - s, s * 2, s * 2);
    }
    ctx.globalAlpha = 1;
  }
  function loop(ms) { draw(ms); frame = requestAnimationFrame(loop); }
  window.orbit = {
    start() { if (!frame && !still) frame = requestAnimationFrame(loop); },
    stop() { cancelAnimationFrame(frame); frame = 0; },
  };
  let w0 = 0;
  addEventListener("resize", () => { if (innerWidth !== w0 || Math.abs(innerHeight - H) > 150) { w0 = innerWidth; size(); } });
  w0 = innerWidth; size(); orbit.start();
})();
