/* JarvisOrb — boule d'énergie animée (canvas 2D), réactive à la voix.
 *   const orb = new JarvisOrb(canvas);
 *   orb.setState('idle' | 'wake' | 'listening' | 'thinking' | 'speaking' | 'error');
 *   orb.setLevel(0..1);   // niveau audio (micro quand on parle, voix de Jarvis quand il parle)
 */
(function (global) {
  const PALETTE = {
    idle:      [46, 140, 255],
    wake:      [120, 220, 255],
    listening: [0, 229, 255],
    thinking:  [150, 100, 255],
    speaking:  [255, 170, 60],
    error:     [255, 70, 80],
  };

  const lerp = (a, b, t) => a + (b - a) * t;

  class JarvisOrb {
    constructor(canvas, opts = {}) {
      this.canvas = canvas;
      this.ctx = canvas.getContext('2d');
      this.state = 'idle';
      this.level = 0;          // niveau lissé
      this.target = 0;         // niveau demandé
      this.color = PALETTE.idle.slice();
      this.t = 0;
      this.spin = 0;
      this.pulse = 0;          // flash lors du réveil
      this.particles = Array.from({ length: opts.particles || 90 }, () => this._particle());
      this._resize = this._resize.bind(this);
      this._frame = this._frame.bind(this);
      window.addEventListener('resize', this._resize);
      if (global.ResizeObserver) new ResizeObserver(this._resize).observe(canvas);
      this._resize();
      this._last = performance.now();
      requestAnimationFrame(this._frame);
    }

    _particle() {
      return {
        a: Math.random() * Math.PI * 2,
        r: 0.55 + Math.random() * 0.9,
        s: (Math.random() * 0.6 + 0.2) * (Math.random() < 0.5 ? -1 : 1),
        z: Math.random(),
        size: Math.random() * 1.6 + 0.4,
      };
    }

    _resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = this.canvas.getBoundingClientRect();
      this.w = Math.max(rect.width, 50);
      this.h = Math.max(rect.height, 50);
      this.canvas.width = this.w * dpr;
      this.canvas.height = this.h * dpr;
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    setState(state) {
      if (!PALETTE[state]) return;
      if (state === 'wake' || (state === 'listening' && this.state === 'idle')) this.pulse = 1;
      this.state = state;
      if (state === 'idle' || state === 'thinking') this.target = 0;
    }

    setLevel(v) {
      this.target = Math.max(0, Math.min(1, v || 0));
    }

    _frame(now) {
      const dt = Math.min((now - this._last) / 1000, 0.05);
      this._last = now;
      this.t += dt;

      // Niveau : montée rapide, descente douce
      const k = this.target > this.level ? 18 : 5;
      this.level = lerp(this.level, this.target, Math.min(1, dt * k));
      if (this.state === 'speaking' && this.target === 0) {
        // voix sans niveau fourni : modulation synthétique
        this.level = 0.35 + 0.25 * Math.abs(Math.sin(this.t * 9) * Math.sin(this.t * 3.7));
      }
      const target = PALETTE[this.state];
      for (let i = 0; i < 3; i++) this.color[i] = lerp(this.color[i], target[i], Math.min(1, dt * 4));
      this.pulse = Math.max(0, this.pulse - dt * 1.6);
      const spinSpeed = { idle: 0.25, wake: 1.2, listening: 0.8, thinking: 2.6, speaking: 0.9, error: 0.2 }[this.state];
      this.spin += dt * spinSpeed;

      this._draw();
      requestAnimationFrame(this._frame);
    }

    _blobPath(ctx, cx, cy, R, amp, phase, freqs) {
      const steps = 96;
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const a = (i / steps) * Math.PI * 2;
        let d = 0;
        for (let f = 0; f < freqs.length; f++) {
          d += Math.sin(a * freqs[f] + this.t * (1.3 + f * 0.7) * (f % 2 ? -1 : 1) + phase) / (f + 1);
        }
        const r = R * (1 + amp * d);
        const x = cx + Math.cos(a) * r;
        const y = cy + Math.sin(a) * r;
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.closePath();
    }

    _draw() {
      const { ctx, w, h } = this;
      const [r, g, b] = this.color.map(Math.round);
      const rgba = (a) => `rgba(${r},${g},${b},${a})`;
      const cx = w / 2, cy = h / 2;
      const base = Math.min(w, h) * 0.24;
      const breathe = Math.sin(this.t * 1.6) * 0.03;
      const lvl = this.level;
      const R = base * (1 + breathe + lvl * 0.28 + this.pulse * 0.15);

      ctx.clearRect(0, 0, w, h);

      // Halo
      const halo = ctx.createRadialGradient(cx, cy, R * 0.2, cx, cy, Math.min(R * 2.6, Math.min(w, h) / 2));
      halo.addColorStop(0, rgba(0.35 + lvl * 0.3));
      halo.addColorStop(0.4, rgba(0.10 + lvl * 0.12));
      halo.addColorStop(1, rgba(0));
      ctx.fillStyle = halo;
      ctx.fillRect(0, 0, w, h);

      // Anneaux HUD
      ctx.save();
      ctx.translate(cx, cy);
      ctx.lineCap = 'round';
      const rings = [
        { rad: 1.55, width: 1.2, segs: 3, len: 0.7, dir: 1, alpha: 0.55 },
        { rad: 1.75, width: 2.2, segs: 2, len: 0.35, dir: -1.4, alpha: 0.35 },
        { rad: 1.95, width: 0.8, segs: 24, len: 0.08, dir: 0.5, alpha: 0.3 },
      ];
      for (const ring of rings) {
        ctx.strokeStyle = rgba(ring.alpha + lvl * 0.2);
        ctx.lineWidth = ring.width;
        const rr = base * ring.rad * (1 + lvl * 0.08);
        for (let s = 0; s < ring.segs; s++) {
          const a0 = this.spin * ring.dir + (s / ring.segs) * Math.PI * 2;
          ctx.beginPath();
          ctx.arc(0, 0, rr, a0, a0 + ring.len * (Math.PI * 2 / ring.segs) * (ring.segs > 4 ? 4 : 1.6));
          ctx.stroke();
        }
      }
      ctx.restore();

      // Particules en orbite
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      const speed = { idle: 0.3, wake: 1.5, listening: 0.9, thinking: 2.4, speaking: 1.2, error: 0.2 }[this.state];
      for (const p of this.particles) {
        p.a += p.s * speed * 0.016 * (1 + lvl * 2);
        const pr = base * (1.05 + p.r * (0.6 + lvl * 0.5)) ;
        const x = cx + Math.cos(p.a) * pr;
        const y = cy + Math.sin(p.a) * pr * (0.35 + p.z * 0.65);
        ctx.fillStyle = rgba(0.25 + p.z * 0.55);
        ctx.beginPath();
        ctx.arc(x, y, p.size * (1 + lvl), 0, Math.PI * 2);
        ctx.fill();
      }

      // Corps : plusieurs couches de blob en mélange additif
      const amp = 0.025 + lvl * 0.16 + (this.state === 'thinking' ? 0.03 : 0);
      const layers = [
        { scale: 1.0, alpha: 0.55, phase: 0, freqs: [3, 5, 7] },
        { scale: 0.92, alpha: 0.45, phase: 2.1, freqs: [4, 6, 9] },
        { scale: 0.84, alpha: 0.5, phase: 4.2, freqs: [2, 5, 8] },
      ];
      for (const L of layers) {
        const grad = ctx.createRadialGradient(cx - R * 0.25, cy - R * 0.3, R * 0.1, cx, cy, R * L.scale * 1.15);
        grad.addColorStop(0, `rgba(255,255,255,${0.55 * L.alpha + lvl * 0.2})`);
        grad.addColorStop(0.35, rgba(L.alpha));
        grad.addColorStop(1, rgba(0.02));
        ctx.fillStyle = grad;
        this._blobPath(ctx, cx, cy, R * L.scale, amp, L.phase, L.freqs);
        ctx.fill();
      }

      // Noyau
      const core = ctx.createRadialGradient(cx, cy, 0, cx, cy, R * 0.55);
      core.addColorStop(0, `rgba(255,255,255,${0.75 + lvl * 0.25})`);
      core.addColorStop(0.5, rgba(0.35));
      core.addColorStop(1, rgba(0));
      ctx.fillStyle = core;
      ctx.beginPath();
      ctx.arc(cx, cy, R * 0.55, 0, Math.PI * 2);
      ctx.fill();

      // Onde de choc au réveil
      if (this.pulse > 0) {
        ctx.strokeStyle = rgba(this.pulse * 0.8);
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(cx, cy, R * (1 + (1 - this.pulse) * 1.8), 0, Math.PI * 2);
        ctx.stroke();
      }
      ctx.restore();
    }
  }

  global.JarvisOrb = JarvisOrb;
})(window);
