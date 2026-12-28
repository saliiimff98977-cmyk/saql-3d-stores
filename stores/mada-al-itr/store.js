// مَدى العطر: سجل واحد لكل رائحة، ومشهد WebGL، وسلة تجريبية.
(() => {
  'use strict';
  const $ = s => document.querySelector(s);
  const $$ = s => [...document.querySelectorAll(s)];

  // الأسعار بالبيسة (أعداد صحيحة) حتى لا يتراكم خطأ الكسور. 1 ر.ع. = 1000 بيسة.
  const SCENTS = {
    oud: {name: 'عود وعنبر', when: 'أفق المغيب', price: {50: 28500, 100: 44000}, metal: '#c59a55', hl: '#ffd27a',
      desc: 'دفء الخشب حين تبرد الرمال. يبدأ بالزعفران، ثم يستقر على العود والعنبر.',
      look: 'زجاج داكن بثمانية أوجه، وغطاء بلون الخشب تطوّقه حلقة نحاسية.',
      notes: ['زعفران وهيل', 'عود وجلد ناعم', 'عنبر وصندل']},
    luban: {name: 'لبان', when: 'أفق الفجر', price: {50: 22000, 100: 34500}, metal: '#c9d0cc', hl: '#2f8f6f',
      desc: 'هواء صباح بارد، ودخان لبان يصعد بهدوء. صافٍ في أوله، راتنجي في آخره.',
      look: 'زجاج مصنفر بأخاديد طولية، وغطاء فضي مشطوف على هيئة قطرة راتنج.',
      notes: ['ليمون وفلفل وردي', 'لبان وسرو', 'مسك أبيض ومرّ']},
    ward: {name: 'ورد', when: 'أفق الضحى', price: {50: 24500, 100: 37500}, metal: '#d29c86', hl: '#ffd9cc',
      desc: 'بتلات قُطفت قبل أن تعلو الشمس. ندية أولاً، ثم ناعمة وحلوة بلا ثقل.',
      look: 'زجاج قرمزي تلتف أوجهه، وغطاء ذهبي وردي على هيئة برعم.',
      notes: ['ورق ورد وليتشي', 'ورد وإبرة الراعي', 'مسك وخشب أرز']}
  };
  const CAP = k => ['capside_', 'capin_', 'captop_', 'capring_'].map(p => p + k);
  const OWN = k => ['body_', 'heel_', 'sun_', 'ring1_', 'ring2_', 'line_', 'line2_', 'line3_'].map(p => p + k).concat(CAP(k));
  const PUMP = ['collar', 'stem', 'head', 'nozzle', 'nozzlering', 'tube'];
  // لكل جزء يمكن استكشافه: معرّفاته، ومركزه العمودي حين يكون مفككاً، ومقدار التقريب.
  const PARTS = {
    cap: {ids: CAP, y: 2.0, zoom: 1.5, note: 'الغطاء يدور ويرتفع، وداخله بطانة داكنة تحمي رأس الرذاذ.'},
    head: {ids: () => ['head', 'nozzle', 'nozzlering', 'stem'], y: 1.4, zoom: 2, note: 'رأس الرذاذ: فوهة صغيرة بحلقة معدنية، على ساق المضخة.'},
    collar: {ids: () => ['collar'], y: 1.0, zoom: 2, note: 'الطوق المعدني المحزّز يثبّت المضخة على عنق القنينة.'},
    tube: {ids: () => ['tube'], y: .55, zoom: 1.6, note: 'أنبوب السحب يوصل العطر من قاع القنينة إلى المضخة.'},
    body: {ids: k => ['body_' + k], y: -.3, zoom: 1.45, note: 'جسم الزجاج يحمل شعار المدى البارز: شمس على خط الأفق.'},
    heel: {ids: k => ['heel_' + k], y: -1.3, zoom: 2.0, note: 'قاعدة زجاجية سميكة تعطي القنينة ثقلها ووقوفها.'}
  };
  const ALL = window.SAQL_SCENE ? window.SAQL_SCENE.parts.map(p => p.id) : [];
  const omitFor = k => ALL.filter(id => Object.keys(SCENTS).some(o => o !== k && OWN(o).includes(id)));
  const omr = baisa => (baisa / 1000).toFixed(3) + ' ر.ع.';

  const stage = $('#stage'), canvas = $('#bottle'), fallback = $('#fallback'), hero = $('.hero');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const HOME_YAW = .34, HOME_PITCH = .12, DIST = 6.4;
  // المقاييس أدناه مضبوطة على مسافة 4.8؛ الأبعد يوسّع مجال اللوحة فلا يُقصّ الغطاء المرفوع.
  const REACH = DIST / 4.8;
  const state = {scent: 'oud', size: 100, cap: false, exploded: false, part: null, zoom: 1, yaw: HOME_YAW, pitch: HOME_PITCH};
  // القيم المعروضة تلحق بقيم الحالة بسلاسة.
  const now = {cap: 0, ex: 0, scale: null, focusY: -1.03, frac: .8, yaw: HOME_YAW, pitch: HOME_PITCH};
  let view = null, raf = 0, last = 0;

  // ———————————————— الإطار: أين تقف القنينة داخل المشهد ————————————————
  const narrow = () => innerWidth <= 860;
  function framing() {
    const size = state.size === 50 ? .84 : 1;
    const floor = narrow() ? .83 : .76;
    const base = (narrow() ? 1.3 : 1.14) * size;
    if (state.part) {
      const p = PARTS[state.part];
      return {scale: p.zoom, focusY: p.y, frac: narrow() ? .5 : .42};
    }
    let f;
    if (state.exploded) f = {scale: narrow() ? .86 : .7, focusY: .5, frac: narrow() ? .5 : .44};
    else if (state.cap) f = {scale: (narrow() ? .84 : .9) * size, focusY: -1.03, frac: floor};
    else f = {scale: base, focusY: -1.03, frac: floor};
    if (state.zoom > 1) f = {scale: f.scale * state.zoom, focusY: -.15, frac: .46};
    else f.scale *= state.zoom;
    return f;
  }
  // موضع ارتفاع y على اللوحة (0 أعلى، 1 أسفل) بنفس إسقاط المحرّك.
  function screenY(y, pitch) {
    const ry = y * Math.cos(pitch), rz = y * Math.sin(pitch);
    return (1 - 2.6 * ry / (DIST - rz)) / 2;
  }

  function options() {
    const k = state.scent, s = SCENTS[k];
    const parts = {};
    // الفتح وحده يرفع الغطاء 65٪، والتفكيك يرفعه كاملاً.
    for (const id of CAP(k)) if (ALL.includes(id)) parts[id] = Math.max(now.cap * .65, now.ex);
    for (const id of PUMP) parts[id] = now.ex;
    parts['heel_' + k] = now.ex;
    const colors = {collar: s.metal, head: s.metal, nozzlering: s.metal};
    if (state.part) for (const id of PARTS[state.part].ids(k)) if (ALL.includes(id)) colors[id] = s.hl;
    return {yaw: now.yaw, pitch: now.pitch, distance: DIST, parts, colors, omit: omitFor(k)};
  }

  function paint() {
    if (!view) return;
    const W = stage.clientWidth, H = stage.clientHeight;
    // عرض اللوحة لا يؤثر في حجم القنينة (الإسقاط يتبع الارتفاع)، فيبقى بعرض المشهد.
    // سقف لذاكرة اللوحة على الشاشات الكبيرة عالية الكثافة
    const w = W, h = Math.min(H * now.scale * REACH, 4096 / Math.min(2, devicePixelRatio || 1));
    const top = now.frac * H - screenY(now.focusY, now.pitch) * h;
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    canvas.style.left = '0px';
    canvas.style.top = top + 'px';
    // خط الأفق يتبع قاعدة القنينة المغلقة
    const baseY = top + screenY(-1.03, now.pitch) * h;
    const hz = Math.max(.3, Math.min(.92, baseY / H));
    hero.style.setProperty('--hz', (hz * 100).toFixed(2) + '%');
    stage.style.setProperty('--sw', Math.round(h / REACH * .36) + 'px');
    $('#shadow').style.opacity = now.ex > .3 || now.scale > 1.45 ? 0 : 1;
    view.draw(options());
  }

  function frame(t) {
    raf = 0;
    const dt = Math.min(.05, last ? (t - last) / 1000 : .016);
    last = t;
    const goal = {...framing(), cap: +state.cap, ex: +state.exploded, yaw: state.yaw, pitch: state.pitch};
    const k = reduced.matches || now.scale === null ? 1 : 1 - Math.exp(-dt * 9);
    let moving = false;
    for (const key of Object.keys(goal)) {
      if (now[key] === null) now[key] = goal[key];
      const d = goal[key] - now[key];
      if (Math.abs(d) > .0015) { now[key] += d * k; moving = moving || k < 1; } else now[key] = goal[key];
    }
    paint();
    if (moving) raf = requestAnimationFrame(frame); else last = 0;
  }
  function render() { if (view && !raf) raf = requestAnimationFrame(frame); else if (!view) still(); }

  // بديل بلا WebGL: صور C++ لكل رائحة، مغلقة أو مفتوحة.
  function still() {
    const k = state.scent, name = k + (state.cap ? '-open' : '');
    fallback.dataset.saqlView = name;
    fallback.src = 'generated/' + name + '.png';
    fallback.alt = 'قنينة مدى، ' + SCENTS[k].name + (state.cap ? '، الغطاء مرفوع' : '، مغلقة');
  }

  function set3d(ok) {
    stage.classList.toggle('no3d', !ok);
    hero.classList.toggle('no3d', !ok);
    $('#hint').textContent = ok ? hintText() : 'العرض ثلاثي الأبعاد غير متاح هنا: تظهر صورة ثابتة، ويمكنك رفع الغطاء والشراء.';
    if (!ok) { state.exploded = false; state.part = null; state.zoom = 1; hero.style.removeProperty('--hz'); }
    sync();
  }
  function hintText() {
    if (state.part) return 'انقر الجزء نفسه مرة أخرى للعودة إلى الكل';
    if (state.exploded) return 'اختر جزءاً لتقريبه';
    if (state.zoom > 1) return 'اسحب للتدوير، و«إعادة» للرجوع';
    return state.cap ? 'انقر القنينة لإغلاق الغطاء' : 'اسحب للتدوير، وانقر القنينة لرفع الغطاء';
  }

  function sync() {
    const s = SCENTS[state.scent], price = s.price[state.size];
    document.documentElement.dataset.scent = state.scent;
    $('#when').textContent = s.when;
    $('#title').textContent = s.name;
    $('#desc').textContent = s.desc;
    $('#look').textContent = s.look;
    s.notes.forEach((n, i) => { $('#n' + (i + 1)).textContent = n; });
    $('#p50').textContent = omr(s.price[50]);
    $('#p100').textContent = omr(s.price[100]);
    $('#price').textContent = omr(price);
    $('#pricefor').textContent = s.name + '، ' + state.size + ' مل';
    $$('.scents button').forEach(b => {
      const on = b.dataset.scent === state.scent;
      b.setAttribute('aria-checked', on);
      b.tabIndex = on ? 0 : -1;
    });
    const open = state.cap || state.exploded;
    $('#capbtn').setAttribute('aria-pressed', open);
    $('#capbtn').textContent = open ? 'أغلق الغطاء' : 'افتح الغطاء';
    $('#explode').setAttribute('aria-pressed', state.exploded);
    $('#explode').textContent = state.exploded ? 'اجمع الأجزاء' : 'فكّك الأجزاء';
    $('#parts').hidden = !state.exploded;
    $$('#parts button').forEach(b => b.setAttribute('aria-pressed', b.dataset.part === state.part));
    $('#partnote').textContent = state.part ? PARTS[state.part].note : '';
    $('#zoomin').disabled = state.zoom >= 2;
    $('#zoomout').disabled = state.zoom <= .75;
    canvas.classList.toggle('zoomed', state.zoom > 1);
    if (view && !stage.classList.contains('no3d')) $('#hint').textContent = hintText();
    canvas.setAttribute('aria-label', 'قنينة مدى ثلاثية الأبعاد، ' + s.name + (state.exploded ? '، مفككة' : state.cap ? '، مفتوحة' : '، مغلقة'));
    still();
    render();
  }

  // ———————————————— التفاعل ————————————————
  function toggleCap() {
    if (state.exploded) { state.exploded = false; state.cap = false; state.part = null; }
    else state.cap = !state.cap;
    sync();
  }
  function toggleExplode() {
    state.exploded = !state.exploded;
    state.cap = state.exploded;
    state.part = null;
    state.zoom = 1;
    if (!state.exploded) state.cap = false;
    sync();
  }
  function zoom(factor) {
    state.part = null;
    state.zoom = Math.min(2, Math.max(.75, state.zoom * factor));
    if (Math.abs(state.zoom - 1) < .06) state.zoom = 1;
    sync();
  }
  function reset() {
    Object.assign(state, {cap: false, exploded: false, part: null, zoom: 1, pitch: HOME_PITCH});
    // أقصر طريق للعودة إلى الزاوية الأولى
    state.yaw = HOME_YAW + Math.round((now.yaw - HOME_YAW) / (2 * Math.PI)) * 2 * Math.PI;
    sync();
  }
  function choose(k, focus) {
    if (k !== state.scent) {
      state.scent = k;
      if (view && !reduced.matches) {
        canvas.style.opacity = 0;
        now.yaw = state.yaw - .5;
        setTimeout(() => { canvas.style.opacity = 1; }, 90);
      }
    }
    sync();
    if (focus) $('#s-' + k).focus();
  }

  $('#capbtn').onclick = toggleCap;
  $('#explode').onclick = toggleExplode;
  $('#zoomin').onclick = () => zoom(1.3);
  $('#zoomout').onclick = () => zoom(1 / 1.3);
  $('#reset').onclick = reset;
  $$('#parts button').forEach(b => b.onclick = () => {
    state.part = state.part === b.dataset.part ? null : b.dataset.part;
    state.zoom = 1;
    sync();
  });
  $$('.scents button').forEach(b => {
    b.onclick = () => choose(b.dataset.scent);
    b.onkeydown = e => {
      // في RTL: السهم الأيسر يتقدم
      const step = {ArrowLeft: 1, ArrowDown: 1, ArrowRight: -1, ArrowUp: -1}[e.key];
      if (!step) return;
      e.preventDefault();
      const keys = Object.keys(SCENTS);
      choose(keys[(keys.indexOf(state.scent) + step + 3) % 3], true);
    };
  });
  $$('input[name=size]').forEach(i => i.onchange = () => { state.size = +i.value; sync(); });

  const pointers = new Map();
  let travelled = 0, pinch = 0, multi = false;
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    if (!pointers.size) { travelled = 0; multi = false; }
    pointers.set(e.pointerId, {x: e.clientX, y: e.clientY});
    canvas.setPointerCapture(e.pointerId);
    if (pointers.size === 2) { multi = true; pinch = spread(); }
  });
  const spread = () => { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  canvas.addEventListener('pointermove', e => {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    const dx = e.clientX - p.x, dy = e.clientY - p.y;
    p.x = e.clientX; p.y = e.clientY;
    travelled += Math.abs(dx) + Math.abs(dy);
    if (pointers.size === 2) {
      const d = spread();
      if (pinch > 0 && d > 0) zoom(d / pinch);
      pinch = d;
      return;
    }
    state.yaw += dx / 140;
    if (e.pointerType === 'mouse' || state.zoom > 1) state.pitch = Math.max(-.1, Math.min(.55, state.pitch + dy / 320));
    now.yaw = state.yaw; now.pitch = state.pitch;
    render();
  });
  const release = e => { pointers.delete(e.pointerId); };
  canvas.addEventListener('pointerup', e => {
    const tap = pointers.has(e.pointerId) && travelled < 6 && !multi;
    release(e);
    if (tap) toggleCap();
  });
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener('lostpointercapture', release);
  // قرص لوحة اللمس يصل كعجلة مع Ctrl؛ التمرير العادي يبقى للصفحة.
  canvas.addEventListener('wheel', e => { if (e.ctrlKey) { e.preventDefault(); zoom(Math.exp(-e.deltaY / 160)); } }, {passive: false});
  canvas.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === 'ArrowLeft') state.yaw -= .25;
    else if (e.key === 'ArrowRight') state.yaw += .25;
    else if (e.key === 'ArrowUp') state.pitch = Math.max(-.1, state.pitch - .1);
    else if (e.key === 'ArrowDown') state.pitch = Math.min(.55, state.pitch + .1);
    else if (e.key === '+' || e.key === '=') zoom(1.3);
    else if (e.key === '-') zoom(1 / 1.3);
    else if (e.key === ' ' || e.key === 'Enter') toggleCap();
    else if (e.key === 'Home') reset();
    else return;
    e.preventDefault();
    render();
  });

  // ———————————————— السلة ————————————————
  const KEY = 'mada-cart-v1';
  let cart = [];
  function load() {
    cart = [];
    try {
    const saved = JSON.parse(localStorage.getItem(KEY) || '[]');
    if (Array.isArray(saved)) cart = saved.filter((l, i) => l && SCENTS[l.scent] && (l.size === 50 || l.size === 100) &&
      Number.isInteger(l.qty) && l.qty > 0 && l.qty <= 9 && saved.findIndex(o => o && o.scent === l.scent && o.size === l.size) === i);
    } catch (e) { console.warn('cart not restored', e); }
  }
  load();
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(cart)); } catch (e) { console.warn('cart not saved', e); } };
  const el = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };
  const unit = l => SCENTS[l.scent].price[l.size];

  function drawCart(focusKey) {
    const list = $('#lines');
    list.textContent = '';
    for (const line of cart) {
      const s = SCENTS[line.scent], key = line.scent + '-' + line.size, label = s.name + ' ' + line.size + ' مل';
      const img = el('img', {alt: 'قنينة ' + s.name});
      img.dataset.saqlView = line.scent;
      img.src = 'generated/' + line.scent + '.png';
      const button = (text, aria, act, change, disabled) => {
        const b = el('button', {type: 'button', textContent: text, disabled: !!disabled});
        b.setAttribute('aria-label', aria);
        b.dataset.act = act;
        b.onclick = () => { change(); save(); drawCart(key + ':' + act); };
        return b;
      };
      const remove = button('حذف', 'حذف ' + label, 'remove', () => { cart = cart.filter(l => l !== line); $('#reviewbox').hidden = true; });
      remove.className = 'remove';
      const row = el('li', {className: 'line'}, img,
        el('div', {}, el('h3', {textContent: s.name}),
          el('p', {textContent: line.size + ' مل، ' + omr(unit(line)) + ' للقطعة'}),
          el('div', {className: 'qty'},
            button('−', 'إنقاص كمية ' + label, 'less', () => line.qty--, line.qty <= 1),
            el('output', {textContent: line.qty}),
            button('+', 'زيادة كمية ' + label, 'more', () => line.qty++, line.qty >= 9),
            remove)),
        el('div', {className: 'total', textContent: omr(unit(line) * line.qty)}));
      row.dataset.key = key;
      list.append(row);
    }
    const units = cart.reduce((n, l) => n + l.qty, 0);
    const total = cart.reduce((n, l) => n + l.qty * unit(l), 0);
    $('#count').textContent = units;
    $('#empty').hidden = units > 0;
    $('#sum').hidden = units === 0;
    $('#units').textContent = units === 1 ? 'قطعة واحدة' : units === 2 ? 'قطعتان' : units <= 10 ? units + ' قطع' : units + ' قطعة';
    $('#total').textContent = omr(total);
    if (!$('#reviewbox').hidden) review();
    if (focusKey) {
      const [key, act] = focusKey.split(':');
      const row = list.querySelector('[data-key="' + key + '"]');
      const target = row && row.querySelector('[data-act="' + act + '"]:not(:disabled)');
      (target || (row && row.querySelector('button:not(:disabled)')) || $('#cartlink')).focus({preventScroll: true});
    }
  }
  function review() {
    const box = $('#reviewbox');
    box.hidden = false;
    box.textContent = 'طلبك التجريبي: ' + cart.map(l => l.qty + ' × ' + SCENTS[l.scent].name + ' ' + l.size + ' مل').join('، ') +
      '. الإجمالي ' + $('#total').textContent + '. انتهت التجربة هنا: لم يُرسل شيء ولا يوجد دفع.';
  }
  $('#review').onclick = review;

  let toastTimer = 0, addedTimer = 0;
  $('#add').onclick = () => {
    let line = cart.find(l => l.scent === state.scent && l.size === state.size);
    const name = SCENTS[state.scent].name + '، ' + state.size + ' مل';
    let message;
    if (line && line.qty >= 9) message = 'وصلت إلى الحد: 9 قطع من ' + name;
    else {
      if (line) line.qty++; else cart.push(line = {scent: state.scent, size: state.size, qty: 1});
      message = 'أضيف ' + name + ' إلى السلة';
      save(); drawCart();
      $('#cartlink').classList.remove('bump'); void $('#cartlink').offsetWidth; $('#cartlink').classList.add('bump');
      $('#add').textContent = 'أضيف ✓';
      clearTimeout(addedTimer);
      addedTimer = setTimeout(() => { $('#add').textContent = 'أضف إلى السلة'; }, 1400);
    }
    $('#toasttext').textContent = message;
    $('#toast').classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => $('#toast').classList.remove('show'), 3500);
  };
  addEventListener('storage', e => { if (e.key === KEY || e.key === null) { load(); drawCart(); } });

  // ———————————————— التشغيل ————————————————
  try { view = saql(canvas); } catch (e) { console.warn(e); }
  if (view) {
    if (!reduced.matches) now.yaw = HOME_YAW - .9;  // دخول واحد قصير يكشف الأوجه
    canvas.addEventListener('webglcontextlost', () => set3d(false));
    canvas.addEventListener('webglcontextrestored', () => { if (view && !view.lost()) { set3d(true); render(); } });
    new ResizeObserver(() => render()).observe(stage);
  }
  drawCart();
  set3d(!!view);
})();
