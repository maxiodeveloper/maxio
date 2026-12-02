// The pet: maxio's light core in real 3D (WebGL points), beating like a heart, and what it
// does when called. Three states: "idle" (small, in its corner), "open" (centre of the
// screen with the apps around it) and "answer" (moved aside, with the answer as free text).
// The window itself is resized by the shell (pet/shell.py) through window.pywebview.api;
// without a shell (a browser tab during development) the page simply uses the tab.
(function () {
  'use strict';
  const canvas = document.getElementById('core');
  const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false });
  const ring = document.getElementById('ring');
  const askBox = document.getElementById('ask'), input = document.getElementById('q');
  const phaseEl = document.getElementById('phase'), answerEl = document.getElementById('answer');
  const IDLE_RADIUS = 58;

  // ---- the core's body: filaments on a sphere around a hollow centre -------------------------
  function mulberry(seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function buildPoints() {
    const R = mulberry(7), data = [];
    const push = (x, y, z, t, size, phase) => data.push(x, y, z, t, size, phase);
    for (let f = 0; f < 420; f++) {            // radial filaments, each a short curved run of points
      const u = R() * 2 - 1, a = R() * Math.PI * 2, s = Math.sqrt(1 - u * u);
      const dx = s * Math.cos(a), dy = u, dz = s * Math.sin(a);
      const bend = (R() - 0.5) * 0.5, r0 = 0.34 + R() * 0.08, r1 = r0 + 0.22 + Math.pow(R(), 0.8) * 0.5;
      const phase = R() * 6.283, n = 5 + Math.floor(R() * 5);
      for (let i = 0; i < n; i++) {
        const k = i / (n - 1), r = r0 + (r1 - r0) * k, w = bend * k * k;
        push((dx + dz * w) * r, dy * r, (dz - dx * w) * r, (r - 0.34) / 0.72, 1.6 + R() * 1.6, phase);
      }
    }
    for (let i = 0; i < 520; i++) {            // a thin outer shell of dust for depth
      const u = R() * 2 - 1, a = R() * Math.PI * 2, s = Math.sqrt(1 - u * u), r = 0.82 + R() * 0.3;
      push(s * Math.cos(a) * r, u * r, s * Math.sin(a) * r, (r - 0.34) / 0.72, 1.0 + R() * 1.2, R() * 6.283);
    }
    for (let s = 0; s < 26; s++) {             // swirl strands: arcs around random axes
      const tilt = R() * Math.PI, turn = R() * Math.PI * 2, r = 0.42 + R() * 0.5, span = 0.5 + R() * 1.8;
      const start = R() * 6.283, phase = R() * 6.283, n = 16 + Math.floor(span * 10);
      for (let i = 0; i < n; i++) {
        const a = start + span * i / n, x = Math.cos(a) * r, y0 = Math.sin(a) * r;
        const y = y0 * Math.cos(tilt), z0 = y0 * Math.sin(tilt);
        push(x * Math.cos(turn) - z0 * Math.sin(turn), y, x * Math.sin(turn) + z0 * Math.cos(turn),
             (r - 0.34) / 0.72, 1.3 + R() * 1.0, phase);
      }
    }
    return new Float32Array(data);
  }

  const VERT = `
    attribute vec3 p; attribute float t; attribute float size; attribute float phase;
    uniform vec2 res, centre; uniform float radius, time, beat, glow, dpr;
    varying vec3 col; varying float alpha;
    vec3 ramp(float k) {
      vec3 c0 = vec3(1.0, 0.957, 0.831), c1 = vec3(1.0, 0.824, 0.353), c2 = vec3(0.969, 0.502, 0.118),
           c3 = vec3(0.886, 0.267, 0.361), c4 = vec3(0.541, 0.165, 0.549), c5 = vec3(0.30, 0.20, 0.62);
      k = clamp(k, 0.0, 1.0) * 5.0;
      if (k < 1.0) return mix(c0, c1, k); if (k < 2.0) return mix(c1, c2, k - 1.0);
      if (k < 3.0) return mix(c2, c3, k - 2.0); if (k < 4.0) return mix(c3, c4, k - 3.0);
      return mix(c4, c5, k - 4.0);
    }
    void main() {
      float ay = time * 0.22, ax = 0.38 + sin(time * 0.11) * 0.12;
      // each beat pushes the filaments outward, the inner ones most
      vec3 q = p * (1.0 + beat * 0.10 * (1.0 - t * 0.6) + sin(time * 0.9 + phase) * 0.012);
      q = vec3(q.x * cos(ay) + q.z * sin(ay), q.y, -q.x * sin(ay) + q.z * cos(ay));
      q = vec3(q.x, q.y * cos(ax) - q.z * sin(ax), q.y * sin(ax) + q.z * cos(ax));
      float persp = 1.0 / (1.0 - q.z * 0.30);
      vec2 px = centre + q.xy * radius * persp;
      gl_Position = vec4(px / res * 2.0 - 1.0, 0.0, 1.0);
      gl_Position.y = -gl_Position.y;
      gl_PointSize = size * persp * dpr * max(radius / 90.0, 1.05);
      col = ramp(t + 0.10 * sin(phase + time * 0.6));
      float depth = 0.45 + 0.55 * smoothstep(-1.0, 1.0, q.z);     // far side dimmer
      alpha = depth * (0.50 + 0.50 * glow) * (0.85 + 0.35 * beat) * (1.0 - 0.45 * t);
    }`;
  const FRAG = `
    precision mediump float; varying vec3 col; varying float alpha;
    void main() {
      float d = length(gl_PointCoord - 0.5) * 2.0;
      float a = smoothstep(1.0, 0.0, d) * alpha;
      gl_FragColor = vec4(col * a, a * 0.92);                      // premultiplied: glows on dark, still visible on white
    }`;
  // The hollow centre and its bright rim, drawn as one screen-facing disc.
  const DISC_VERT = `
    attribute vec2 c; uniform vec2 res, centre; uniform float radius; varying vec2 uv;
    void main() { uv = c; vec2 px = centre + c * radius;
      gl_Position = vec4(px / res * 2.0 - 1.0, 0.0, 1.0); gl_Position.y = -gl_Position.y; }`;
  const DISC_FRAG = `
    precision mediump float; varying vec2 uv; uniform float beat, glow, halo, wave;
    void main() {
      float d = length(uv);
      if (halo > 1.5) {                                            // news: gold rings spreading outward
        float a = 0.0;
        for (int i = 0; i < 2; i++) {
          float w = fract(wave + float(i) * 0.5);
          a += smoothstep(0.045, 0.0, abs(d - mix(0.42, 0.96, w))) * sin(w * 3.1416) * 0.85;
        }
        gl_FragColor = vec4(vec3(1.0, 0.82, 0.35) * a, a * 0.9); return;
      }
      if (halo > 0.5) {                                            // soft dark cushion behind the whole core
        gl_FragColor = vec4(0.0, 0.0, 0.0, smoothstep(1.0, 0.2, d) * 0.34); return;
      }
      float dark = smoothstep(1.0, 0.86, d) * 0.92;
      float rim = smoothstep(0.10, 0.0, abs(d - 0.90)) * (0.55 + 0.45 * beat) * (0.6 + 0.4 * glow);
      vec3 rimCol = vec3(1.0, 0.93, 0.80) * rim;
      float a = max(dark, rim);
      gl_FragColor = vec4(rimCol, a);                              // dark centre covers what is behind
    }`;

  function program(vs, fs) {
    const mk = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const p = gl.createProgram(); gl.attachShader(p, mk(gl.VERTEX_SHADER, vs)); gl.attachShader(p, mk(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  }
  const points = buildPoints(), COUNT = points.length / 6;
  const prog = program(VERT, FRAG), disc = program(DISC_VERT, DISC_FRAG);
  const pointBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pointBuf); gl.bufferData(gl.ARRAY_BUFFER, points, gl.STATIC_DRAW);
  const discBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, discBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const U = name => gl.getUniformLocation(prog, name), D = name => gl.getUniformLocation(disc, name);

  // ---- behaviour ------------------------------------------------------------------------------
  const view = { mode: 'idle', x: 0, y: 0, r: IDLE_RADIUS, tx: 0, ty: 0, tr: IDLE_RADIUS, glow: 0.62, tglow: 0.62 };
  const live = { working: false, hover: false, asking: false, turn: -1, waits: 0, hidden: false,
                 gpu: 0, load: 0, panel: null, painting: null, wasWorking: false, listening: false, news: false };
  let W = 0, H = 0, dpr = 1, beatClock = 0, lastFrame = 0, lastTime = 0;

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    W = window.innerWidth; H = window.innerHeight;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    gl.viewport(0, 0, canvas.width, canvas.height);
    if (view.mode === 'idle') { view.x = view.tx = W / 2; view.y = view.ty = H / 2; }
    else place();
  }
  function openRadius() { return Math.max(110, Math.min(W, H) * 0.155); }

  function place() {                 // where the core and everything around it belong in this mode
    const R = openRadius();
    if (view.mode === 'answer') { view.tx = W * 0.30; view.ty = H * 0.46; view.tr = R * 0.92; }
    else { view.tx = W / 2; view.ty = H * 0.46; view.tr = R; }
    for (const el of ring.querySelectorAll('.app')) {
      el.style.left = (W / 2 + parseFloat(el.dataset.x) * R * 2.15) + 'px';
      el.style.top = (H * 0.46 + parseFloat(el.dataset.y) * R * 1.62) + 'px';
      el.style.opacity = view.mode === 'answer' ? '0' : '';
      el.style.pointerEvents = view.mode === 'answer' ? 'none' : '';
    }
    askBox.style.left = view.tx + 'px';
    askBox.style.top = (view.ty + R * (view.mode === 'answer' ? 1.35 : 2.25)) + 'px';
    answerEl.style.left = (W * 0.30 + R * 1.5) + 'px';
    answerEl.style.top = Math.max(60, H * 0.46 - Math.min(H * 0.32, 300)) + 'px';
  }

  function beat(t, period) {          // lub-dub: two close pulses, then rest
    const x = (t % period) / period, g = (c, w) => Math.exp(-Math.pow((x - c) / w, 2));
    return Math.min(1, g(0.08, 0.045) + 0.62 * g(0.26, 0.055));
  }

  function frame(now) {
    requestAnimationFrame(frame);
    const fps = view.mode === 'idle' ? 24 : (live.working ? 30 : 60);   // the GPU has better things to do
    if (live.hidden || now - lastFrame < 1000 / fps - 1) return;
    const dt = Math.min(0.1, (now - lastTime) / 1000 || 0); lastFrame = lastTime = now;
    const ease = 1 - Math.exp(-dt * 6.5);
    view.x += (view.tx - view.x) * ease; view.y += (view.ty - view.y) * ease; view.r += (view.tr - view.r) * ease;
    view.tglow = Math.min(1, (view.mode !== 'idle' ? 0.85 : (live.hover ? 0.95 : 0.62)) + live.load * 0.4);
    view.glow += (view.tglow - view.glow) * ease;
    // The heart follows the graphics card: calm at rest, racing at full load. Any maxio task counts
    // as at least a brisk walk, because some AI work barely shows in the GPU's 3D counter.
    live.load += (Math.max(live.gpu, live.working ? 0.5 : 0) - live.load) * (1 - Math.exp(-dt * 2.5));
    beatClock += dt * (1 + live.load * 2.4);        // 44 beats a minute at rest, about 150 at full load
    const b = beat(beatClock, 1.35);

    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    drawDisc(view.r * 1.32, b, 1);            // the cushion keeps the core readable on any wallpaper
    gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, pointBuf);
    const attr = (name, n, off) => { const loc = gl.getAttribLocation(prog, name); gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, n, gl.FLOAT, false, 24, off); };
    attr('p', 3, 0); attr('t', 1, 12); attr('size', 1, 16); attr('phase', 1, 20);
    gl.uniform2f(U('res'), W, H); gl.uniform2f(U('centre'), view.x, view.y); gl.uniform1f(U('radius'), view.r);
    gl.uniform1f(U('time'), now / 1000); gl.uniform1f(U('beat'), b); gl.uniform1f(U('glow'), view.glow); gl.uniform1f(U('dpr'), dpr);
    gl.drawArrays(gl.POINTS, 0, COUNT);

    drawDisc(view.r * 0.36 * (1 + b * 0.05), b, 0);
    if ((live.news || live.update) && view.mode === 'idle') drawDisc(view.r * 1.62, b, 2, (now / 2800) % 1);
  }
  function drawDisc(radius, b, halo, wave) {
    gl.useProgram(disc);
    gl.bindBuffer(gl.ARRAY_BUFFER, discBuf);
    const c = gl.getAttribLocation(disc, 'c'); gl.enableVertexAttribArray(c); gl.vertexAttribPointer(c, 2, gl.FLOAT, false, 0, 0);
    gl.uniform2f(D('res'), W, H); gl.uniform2f(D('centre'), view.x, view.y); gl.uniform1f(D('radius'), radius);
    gl.uniform1f(D('beat'), b); gl.uniform1f(D('glow'), view.glow); gl.uniform1f(D('halo'), halo); gl.uniform1f(D('wave'), wave || 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  // ---- talking to the shell and the app ---------------------------------------------------------
  const shell = () => (window.pywebview && window.pywebview.api) || null;
  async function summon() {
    if (view.mode !== 'idle') { input.focus(); return; }
    let from = null;
    if (shell()) from = await shell().expand();        // the window grows to the whole screen first
    resize();
    view.mode = 'open';
    if (from && from.cx != null) { view.x = from.cx; view.y = from.cy; }   // start where the idle core was
    view.r = IDLE_RADIUS; place();
    document.body.classList.add('open');
    setTimeout(() => input.focus(), 350);
    poll();
    if (live.update && live.told !== live.update) {      // a new version: say so first, once
      live.told = live.update; setTimeout(() => view.mode !== 'idle' && openPanel('update'), 600);
    }
  }
  async function dismiss() {
    if (view.mode === 'idle') return;
    const back = shell() ? await shell().idle_spot() : null;
    document.body.classList.remove('open'); answerEl.classList.remove('on'); input.blur(); live.panel = null;
    view.mode = 'idle'; view.tr = IDLE_RADIUS;
    view.tx = back ? back.cx : W / 2; view.ty = back ? back.cy : H / 2;
    setTimeout(async () => {
      if (view.mode !== 'idle') return;
      if (shell()) await shell().collapse();
      resize(); view.x = view.tx = W / 2; view.y = view.ty = H / 2; view.r = IDLE_RADIUS;
    }, 520);
  }
  function toggle() { view.mode === 'idle' ? summon() : dismiss(); }

  function render(text) {             // a little Markdown: bold, paragraphs, line breaks, bullets
    const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    return esc(text).split(/\n{2,}/).map(par =>
      '<p>' + par.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/^[-*] /gm, '• ').replace(/(^|[^*])[*]([^*<]+)[*](?![*])/g, '$1<i>$2</i>').replace(/^#+ /gm, '')
        .replace(/\n/g, '<br>') + '</p>').join('');
  }
  function panelHtml(pnl) {
    const acts = (pnl.actions || []).map((a, i) => '<span class="act" data-i="' + i + '">' + a.label + '</span>').join('');
    return '<div class="title">' + pnl.title + '</div>' + (pnl.big ? '<div class="big">' + pnl.big + '</div>' : '') +
      render(pnl.text || '') + (acts ? '<div class="acts">' + acts + '</div>' : '');
  }
  async function openPanel(key) {       // an app, shown as free text beside the core
    let pnl;
    try { pnl = await (await fetch('/pet/app/' + key, { cache: 'no-store' })).json(); } catch (e) { return; }
    if (!pnl || pnl.error) return;
    live.panel = key;
    if (view.mode !== 'answer') { view.mode = 'answer'; place(); }
    answerEl.innerHTML = panelHtml(pnl); answerEl.classList.add('on'); answerEl.scrollTop = 0;
    answerEl.querySelectorAll('.act').forEach(el => el.addEventListener('click', () => act(pnl.actions[+el.dataset.i])));
    if (key === 'ai') input.focus();
  }
  async function act(a) {
    if (a.id.startsWith('open:')) {
      const path = a.id.slice(5);
      if (shell()) await shell().open_app(path); else window.open(path, '_blank');
      dismiss(); return;
    }
    let path = '';
    if (a.pick) {
      if (!shell()) { phaseEl.textContent = 'Choosing a file works in the maxio pet, not in a browser tab.'; return; }
      path = await shell().pick_file(a.pick);
      if (!path) return;
    }
    const reply = await post('/pet/do', { id: a.id, path });
    if (reply.ok && a.id === 'update.now') live.updating = true;
    if (reply.ok && a.id === 'update.skip') { live.update = ''; phaseEl.textContent = 'Okay, not now.'; openPanel('update'); return; }
    if (reply.ok && reply.reveal) { if (shell()) shell().reveal(reply.reveal); return; }
    if (reply.ok && reply.quit) { phaseEl.textContent = 'Installing. I will be right back.'; return; }
    if (reply.ok && reply.turn != null) { startAnswer(reply.turn); return; }
    phaseEl.textContent = reply.ok ? 'Working…' : (reply.error || 'Something went wrong.');
    if (reply.ok) { live.wasWorking = true; setTimeout(() => live.panel && openPanel(live.panel), 400); }
  }
  async function post(url, body) {
    try {
      return await (await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body) })).json();
    } catch (e) { return { ok: false, error: 'maxio is not answering. Is it still running?' }; }
  }
  function startAnswer(turn) {          // an answer from the AI is on its way
    live.asking = true; live.turn = turn; live.panel = null; phaseEl.textContent = 'Thinking…'; showAnswer('');
  }
  function showImage(id) {
    if (view.mode !== 'answer') { view.mode = 'answer'; place(); }
    answerEl.innerHTML = '<img src="/studio/image/' + id + '?w=1000" alt="Generated picture">' +
      '<div class="acts"><span class="act" id="more">Caption or save it in Creative studio</span></div>';
    answerEl.classList.add('on');
    document.getElementById('more').addEventListener('click', () => act({ id: 'open:/studio/images' }));
  }
  function showAnswer(text) {
    if (view.mode !== 'answer') { view.mode = 'answer'; place(); }
    answerEl.innerHTML = render(text);
    answerEl.classList.toggle('on', text.length > 0);
    answerEl.scrollTop = answerEl.scrollHeight;
  }

  function ask() {
    const question = input.value.trim();
    if (!question || live.asking) return;
    live.asking = true; live.waits = 0; live.turn = -1; phaseEl.textContent = 'Thinking…';
    send(question);
  }
  async function send(question) {
    const reply = await post('/pet/ask', { question });
    if (reply.ok && reply.painting) {       // "/image ..." paints instead of answering
      live.asking = false; live.painting = reply.before || 'none'; live.panel = null; input.value = '';
      live.wasWorking = true; phaseEl.textContent = 'Painting…'; return;
    }
    if (reply.ok && reply.pick) {            // "read a PDF", "transcribe a recording": choose the file now
      live.asking = false; input.value = '';
      if (!shell()) { phaseEl.textContent = 'Choosing a file works in the maxio pet. Here, drop the file onto me.'; return; }
      phaseEl.textContent = 'Choose the file…';
      const path = await shell().pick_file(reply.pick);
      if (!path) { phaseEl.textContent = ''; return; }
      const started = await post('/pet/do', { id: reply.do, path });
      if (started.ok && started.turn != null) { startAnswer(started.turn); return; }
      if (started.ok) { live.wasWorking = true; phaseEl.textContent = 'Working on it…'; openPanel('studio'); return; }
      phaseEl.textContent = started.error || 'Something went wrong.'; return;
    }
    if (reply.ok && reply.turn != null && !reply.painting) { input.value = ''; startAnswer(reply.turn); return; }
    if (reply.ok && reply.panel) {          // the guard took it: an address, or something about to be signed
      live.asking = false; input.value = ''; phaseEl.textContent = ''; live.wasWorking = true; openPanel(reply.panel); return;
    }
    if (reply.ok) { input.value = ''; startAnswer(reply.turn); return; }
    if (reply.wait && live.waits++ < 60 && view.mode !== 'idle') {
      phaseEl.textContent = reply.error + '…'; setTimeout(() => send(question), 1500); return;
    }
    live.asking = false; phaseEl.textContent = reply.error || 'Something went wrong.';
  }

  async function speak() {              // the microphone is open only while this runs
    if (view.mode === 'idle' || live.listening || live.asking) return;
    const mic = document.getElementById('mic');
    live.listening = true; mic.classList.add('on'); mic.textContent = 'Listening…'; phaseEl.textContent = '';
    const heard = await post('/pet/listen', {});
    live.listening = false; mic.classList.remove('on'); mic.textContent = 'Speak · F2';
    if (!heard.ok) { phaseEl.textContent = heard.error || 'I did not catch that.'; return; }
    if (heard.kind === 'none') { phaseEl.textContent = 'I only heard my name.'; return; }
    input.value = heard.text || heard.heard;      // spoken words go through the same one input as typed ones
    ask();
  }
  function followUp(reply) {            // an action that may start an answer
    if (reply.ok && reply.turn != null) { input.value = ''; startAnswer(reply.turn); }
    else phaseEl.textContent = reply.error || 'Something went wrong.';
  }

  async function dropped(path) {        // a file dropped on the core
    if (view.mode === 'idle') await summon();
    phaseEl.textContent = 'Taking a look…';
    const reply = await post('/pet/do', { id: 'drop', path, text: input.value.trim() });
    if (reply.ok) input.value = '';
    if (reply.ok && reply.turn != null) { startAnswer(reply.turn); return; }
    if (reply.ok) {                     // a recording: show Creative studio, its result lands there
      live.wasWorking = true; phaseEl.textContent = 'Working on it…'; openPanel('studio'); return;
    }
    phaseEl.textContent = reply.error || 'Something went wrong.';
  }

  function hello() {                    // the first time on this PC
    phaseEl.textContent = 'Ctrl + Space calls me and sends me back. Esc sends me back too.';
  }

  const setupEl = document.getElementById('setup');
  function showSetup(s) {               // the AI model: say what is missing, offer it, show the download
    let kind = 'none', html = '';
    if (s.fetching) {
      kind = 'fetching';
      html = (s.stage === 'engine' ? 'Getting my AI engine first, the model comes next.' :
        'Downloading my AI model: ' + s.pct + '%.') + ' You can send me back, I keep going.';
    } else if (!s.ready) {
      kind = 'need' + (s.setup_error ? 'err' : '');
      html = (s.setup_error ? 'The download stopped (' + s.setup_error + '). ' : '') +
        'I need my AI model before I can answer: about ' + s.need_gb + ' GB, downloaded once. After that ' +
        'everything runs on this PC. <span class="get">Download now</span>';
    }
    if (live.setup === 'fetching' && kind === 'none') phaseEl.textContent = 'My AI model is ready. Ask anything.';
    if (kind !== live.setup || kind === 'fetching') setupEl.innerHTML = html;
    setupEl.style.display = kind === 'none' ? 'none' : 'block';
    live.setup = kind;
  }
  setupEl.addEventListener('click', async e => {
    if (!e.target.classList.contains('get')) return;
    setupEl.textContent = 'Starting the download…';
    await post('/pet/do', { id: 'ai.setup' });
  });

  // ---- an offer from the window in front ("Read this chart?") ------------------------------------
  const offerEls = [document.getElementById('offer'), document.getElementById('offerchip')].filter(Boolean);
  function showOffer(o) {
    const key = o ? o.command + '|' + o.say : '';
    if (key === live.offerKey) return;
    live.offer = o; live.offerKey = key;
    for (const el of offerEls) {
      el.querySelector('.go').textContent = o ? o.say : '';
      el.style.display = o ? 'block' : 'none';
    }
  }
  async function takeOffer() {
    const o = live.offer;
    if (!o) return;
    showOffer(null); post('/pet/offer', {});
    if (view.mode === 'idle') await summon();        // summoning first keeps the screen as it was for /chart
    input.value = o.command; ask();
  }
  for (const el of offerEls) {
    el.querySelector('.go').addEventListener('click', e => { e.stopPropagation(); takeOffer(); });
    el.querySelector('.x').addEventListener('click', e => { e.stopPropagation(); showOffer(null); post('/pet/offer', {}); });
    el.addEventListener('mousedown', e => e.stopPropagation());
  }

  let pollTimer = 0;
  async function poll() {
    clearTimeout(pollTimer);
    try {
      const s = await (await fetch('/pet/state', { cache: 'no-store' })).json();
      live.working = s.working; live.gpu = s.gpu || 0; live.news = !!s.news;
      showSetup(s);
      if (!live.asking) showOffer(s.offer || null);
      live.update = s.update || '';
      if (live.updating && s.update_status === 'downloading' && live.panel === 'update') openPanel('update');
      if (live.updating && s.update_status === 'ready') {   // the user already said yes: install as soon as it is in
        live.updating = false; phaseEl.textContent = 'Installing. I will be right back.';
        post('/pet/do', { id: 'update.install' }).then(r => { if (!r.ok) { phaseEl.textContent = r.error || ''; openPanel('update'); } });
      }
      if (live.updating && s.update_status === 'error') { live.updating = false; if (live.panel === 'update') openPanel('update'); }
      if (live.call != null && s.call !== live.call && view.mode === 'idle') summon();   // started again: come out
      live.call = s.call;
      if (live.painting && !s.working) {                                   // painting has stopped
        const made = s.image && s.image !== live.painting;
        live.painting = null; live.wasWorking = false;
        if (made) { showImage(s.image); phaseEl.textContent = 'Made on this PC'; }
        else phaseEl.textContent = s.failed || 'The picture could not be made.';
      }
      if (s.working) { live.wasWorking = true; if (!live.asking && s.phase) phaseEl.textContent = s.phase + '…'; }
      else if (live.wasWorking && !live.asking) {                          // a task just finished
        live.wasWorking = false; phaseEl.textContent = s.failed || '';
        if (live.panel && view.mode === 'answer') openPanel(live.panel);
      }
      if (live.asking && live.turn >= 0) {
        if (s.partial) showAnswer(s.partial);
        if (s.turn !== live.turn) {            // the answer is complete
          live.asking = false; live.turn = -1;
          phaseEl.textContent = s.error ? s.error : (s.tps ? s.tps.toFixed(0) + ' tok/s · on this PC' : '');
        } else phaseEl.textContent = (s.phase && s.phase !== 'Writing' ? s.phase : 'Writing') + '…';
      }
    } catch (e) { live.working = false; }
    pollTimer = setTimeout(poll, view.mode === 'idle' ? 1500 : 250);
  }

  // ---- wiring -----------------------------------------------------------------------------------
  for (const app of window.MAXIO_APPS || []) {
    const el = document.createElement('div');
    el.className = 'app' + (app.path ? '' : ' soon');
    el.dataset.x = app.at[0]; el.dataset.y = app.at[1];
    el.innerHTML = app.label + '<small>' + app.hint + '</small>';
    if (app.path) el.addEventListener('click', () => openPanel(app.key));
    ring.insertBefore(el, askBox);
  }
  canvas.addEventListener('mousedown', async e => {     // idle: drag it somewhere else, or click to call it
    if (view.mode !== 'idle' || e.button !== 0 || !shell()) return;
    const moved = await shell().drag();
    if (!moved && view.mode === 'idle') summon();
  });
  canvas.addEventListener('click', e => {
    const near = Math.hypot(e.clientX - view.x, e.clientY - view.y) < view.r * 1.15;
    if (view.mode === 'idle') { if (!shell()) summon(); }   // with a shell, mousedown above decides
    else if (near) input.focus(); else dismiss();
  });
  canvas.addEventListener('mousemove', e => { live.hover = Math.hypot(e.clientX - view.x, e.clientY - view.y) < view.r * 1.4; });
  canvas.addEventListener('mouseleave', () => { live.hover = false; });
  input.addEventListener('keydown', e => { if (e.key === 'Enter') ask(); });
  input.addEventListener('input', () => {              // typing "/" lists the commands that fit
    const typed = input.value;
    if (!typed.startsWith('/') || typed.includes(' ')) { if (live.hinting) { phaseEl.textContent = ''; live.hinting = false; } return; }
    const fits = (window.MAXIO_COMMANDS || []).filter(c => c[0].startsWith(typed.toLowerCase()));
    phaseEl.textContent = fits.length === 1 ? fits[0][0] + ': ' + fits[0][1] : fits.map(c => c[0]).join('  ') || 'No such command. /help lists them.';
    live.hinting = true;
  });
  document.addEventListener('paste', async e => {      // a pasted screenshot is a chart to read
    if (view.mode === 'idle') return;
    const item = [...((e.clipboardData && e.clipboardData.items) || [])].find(it => it.type.startsWith('image/'));
    if (!item) return;
    e.preventDefault();
    phaseEl.textContent = 'Taking a look…';
    let reply;
    try {
      reply = await (await fetch('/pet/chart?q=' + encodeURIComponent(input.value.trim()), { method: 'POST',
        headers: { 'Content-Type': 'application/octet-stream' }, body: item.getAsFile() })).json();
    } catch (err) { reply = { ok: false, error: 'maxio is not answering.' }; }
    if (reply.ok) { input.value = ''; startAnswer(reply.turn); } else phaseEl.textContent = reply.error;
  });
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape') dismiss();
    if (e.key === 'F2') { e.preventDefault(); speak(); }
  });
  document.getElementById('mic').addEventListener('click', speak);
  window.addEventListener('resize', resize);
  document.addEventListener('visibilitychange', () => { live.hidden = document.hidden; });
  window.maxioPet = { summon, dismiss, toggle, dropped, hello, state: () => view.mode, news: () => live.news };

  resize(); poll(); requestAnimationFrame(frame);
  if (new URLSearchParams(location.search).has('open')) summon();   // development: start called
})();
