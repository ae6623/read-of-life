/* ZPD·DAILY — 阅读进度 & 延迟反馈模拟器 */
(function () {
  'use strict';

  /* ---------- 阅读进度条 ---------- */
  var bar = document.getElementById('progress');
  if (bar) {
    var onScroll = function () {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      bar.style.width = (max > 0 ? (h.scrollTop / max) * 100 : 0) + '%';
    };
    document.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }

  /* ---------- 模拟器：dx/dt = -K * x(t - tau) ---------- */
  var sim = document.getElementById('sim');
  if (!sim) return;

  var canvas = document.getElementById('simCanvas');
  var kRange = document.getElementById('kRange');
  var tauRange = document.getElementById('tauRange');
  var kVal = document.getElementById('kVal');
  var tauVal = document.getElementById('tauVal');
  var stateEl = document.getElementById('simState');
  var ktauEl = document.getElementById('simKtau');
  var periodEl = document.getElementById('simPeriod');
  var presetBtn = document.getElementById('simPreset');
  if (!canvas || !kRange || !tauRange) return;

  var ctx = canvas.getContext('2d');
  var CRIT = Math.PI / 2; // ≈ 1.5708
  var presetIdx = 0;
  var PRESETS = [
    { k: 1.2, tau: 0.8 },  // Kτ ≈ 0.96 稳定
    { k: 2.0, tau: 0.79 }, // Kτ ≈ 1.58 临界
    { k: 2.8, tau: 1.3 }   // Kτ ≈ 3.64 发散
  ];

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || '#0e5c55';
  }

  /* 数值积分：x[i] = x[i-1] - dt*K*x(t-tau) */
  function simulate(K, tau) {
    var dt = 0.02;
    var T = Math.max(26, 30 * tau);
    var steps = Math.ceil(T / dt);
    var delay = Math.max(1, Math.round(tau / dt));
    var xs = new Float32Array(steps + 1);
    var i, prev, end = steps;
    xs[0] = 1;
    for (i = 1; i <= steps; i++) {
      var j = i - 1 - delay;
      var xd = j >= 0 ? xs[j] : 1; // 历史：扰动发生前 x ≡ 1
      var v = xs[i - 1] - dt * K * xd;
      xs[i] = v;
      if (Math.abs(v) > 300) { end = i; break; } // 发散：幅值过大即停止，画布上留下生长中的振荡
    }
    return { xs: xs.subarray(0, end + 1), dt: dt, T: end * dt };
  }

  function statusOf(r) {
    if (r < 1.45) return { cls: 'ok', color: '--green', text: '稳定 · 摆动逐轮衰减' };
    if (r < 1.78) return { cls: 'warn', color: '--amber', text: '临界附近 · 裕度所剩无几' };
    return { cls: 'bad', color: '--red', text: '失控 · 振荡逐轮放大' };
  }

  function draw() {
    var K = parseFloat(kRange.value);
    var tau = parseFloat(tauRange.value);
    var r = K * tau;
    var st = statusOf(r);

    if (kVal) kVal.textContent = K.toFixed(2) + ' /s';
    if (tauVal) tauVal.textContent = tau.toFixed(2) + ' s';
    if (ktauEl) ktauEl.textContent = r.toFixed(2);
    if (periodEl) periodEl.textContent = (4 * tau).toFixed(2) + ' s';
    if (stateEl) {
      stateEl.textContent = st.text;
      stateEl.className = 'sim-state ' + st.cls;
    }

    var dpr = window.devicePixelRatio || 1;
    var rect = canvas.getBoundingClientRect();
    var W = Math.max(320, Math.round(rect.width));
    var H = 236;
    if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    var padL = 14, padR = 14, padT = 16, padB = 24;
    var plotW = W - padL - padR, plotH = H - padT - padB;
    var midY = padT + plotH / 2;

    var lineCol = cssVar('--line');
    var mutedCol = cssVar('--muted');
    var accentCol = cssVar(st.color);

    /* 网格 */
    ctx.save();
    ctx.strokeStyle = lineCol;
    ctx.globalAlpha = 0.55;
    ctx.lineWidth = 1;
    var gx, gy;
    for (gx = 0; gx <= 4; gx++) {
      var x = padL + (plotW * gx) / 4;
      ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, H - padB); ctx.stroke();
    }
    for (gy = 0; gy <= 4; gy++) {
      var y = padT + (plotH * gy) / 4;
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
    }
    ctx.restore();

    /* 零线 */
    ctx.strokeStyle = mutedCol;
    ctx.globalAlpha = 0.55;
    ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(padL, midY); ctx.lineTo(W - padR, midY); ctx.stroke();
    ctx.setLineDash([]);
    ctx.globalAlpha = 1;

    /* 曲线（asinh 压缩，让发散也能看见形状） */
    var res = simulate(K, tau);
    var maxLog = Math.log1p(300);
    function mapY(v) {
      var s = Math.sign(v) * Math.log1p(Math.min(Math.abs(v), 300)) / maxLog;
      return midY - s * (plotH / 2) * 0.94;
    }
    var N = res.xs.length;
    ctx.beginPath();
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.strokeStyle = accentCol;
    var drawn = 0;
    for (var i = 0; i < N; i += 2) {
      var px = padL + (plotW * i) / (N - 1);
      var py = mapY(res.xs[i]);
      if (drawn === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      drawn++;
    }
    ctx.stroke();

    /* 坐标标注 */
    ctx.fillStyle = mutedCol;
    ctx.font = '10px "JetBrains Mono", ui-monospace, Menlo, monospace';
    ctx.textAlign = 'left';
    ctx.fillText('x(t)', padL + 2, padT + 10);
    ctx.textAlign = 'right';
    ctx.fillText('0', padL - 1, midY + 3);
    ctx.textAlign = 'left';
    ctx.fillText('t →  ' + res.T.toFixed(0) + ' s', W - padR - 54, H - 8);
    ctx.textAlign = 'right';
    ctx.fillText('x(0) = 1', W - padR, padT + 10);
  }

  function bind() {
    kRange.addEventListener('input', draw);
    tauRange.addEventListener('input', draw);
    if (presetBtn) {
      presetBtn.addEventListener('click', function () {
        presetIdx = (presetIdx + 1) % PRESETS.length;
        kRange.value = PRESETS[presetIdx].k;
        tauRange.value = PRESETS[presetIdx].tau;
        draw();
      });
    }
    window.addEventListener('resize', draw);
    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      if (mq.addEventListener) mq.addEventListener('change', draw);
    }
  }

  bind();
  draw();
})();
