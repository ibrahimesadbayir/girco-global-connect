/* Halâskâr tanıtım sitesi — bağımlılıksız (canvas + SVG). Tüm rakamlar repodaki kaynaklardan. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fmt = (n, dec = 0) => n.toLocaleString("tr-TR", { minimumFractionDigits: dec, maximumFractionDigits: dec });

  /* ---------- NAV ---------- */
  const nav = $("#nav");
  const onScroll = () => nav.classList.toggle("scrolled", scrollY > 30);
  addEventListener("scroll", onScroll, { passive: true }); onScroll();
  const secObs = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) $$(".nav-links a").forEach(a => a.classList.toggle("on", a.getAttribute("href") === "#" + e.target.id));
  }), { rootMargin: "-45% 0px -50% 0px" });
  $$("main section[id]").forEach(s => secObs.observe(s));

  /* ---------- GLOBE (ortografik izdüşüm, canvas 2D) ---------- */
  const cv = $("#globe"), ctx = cv.getContext("2d");
  const D2R = Math.PI / 180;
  const IST = { n: "İstanbul", lat: 41.01, lon: 28.98 };
  // Pazar payı (brif): ABD %55, AB/BK %35, diğer %10. Şehirler gösterim amaçlı.
  const CITIES = [
    ["New York", 40.71, -74.0, "us"], ["San Francisco", 37.77, -122.42, "us"], ["Boston", 42.36, -71.06, "us"],
    ["Chicago", 41.88, -87.63, "us"], ["Washington", 38.9, -77.04, "us"], ["Houston", 29.76, -95.37, "us"],
    ["Los Angeles", 34.05, -118.24, "us"], ["Seattle", 47.61, -122.33, "us"], ["Austin", 30.27, -97.74, "us"],
    ["Miami", 25.76, -80.19, "us"],
    ["London", 51.51, -0.13, "eu"], ["Berlin", 52.52, 13.4, "eu"], ["Amsterdam", 52.37, 4.9, "eu"],
    ["Paris", 48.86, 2.35, "eu"], ["Munich", 48.14, 11.58, "eu"], ["Vienna", 48.21, 16.37, "eu"], ["Zurich", 47.38, 8.54, "eu"],
    ["Toronto", 43.65, -79.38, "ot"], ["Dubai", 25.2, 55.27, "ot"], ["Sydney", -33.87, 151.21, "ot"], ["Singapore", 1.35, 103.82, "ot"]
  ].map(([n, lat, lon, g]) => ({ n, lat, lon, g }));
  const COL = { us: "74,168,255", eu: "155,123,255", ot: "255,181,71", ist: "55,226,180" };

  const v3 = (lat, lon) => { const a = lat * D2R, b = lon * D2R; return [Math.cos(a) * Math.sin(b), Math.sin(a), Math.cos(a) * Math.cos(b)]; };
  const slerp = (p, q, t) => {
    const d = Math.acos(Math.min(1, Math.max(-1, p[0] * q[0] + p[1] * q[1] + p[2] * q[2])));
    if (d < 1e-6) return p;
    const s = Math.sin(d), a = Math.sin((1 - t) * d) / s, b = Math.sin(t * d) / s;
    return [a * p[0] + b * q[0], a * p[1] + b * q[1], a * p[2] + b * q[2]];
  };
  // Fibonacci küre noktaları (atmosfer dokusu)
  const DOTS = []; const N = 1400; const GA = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < N; i++) { const y = 1 - (i / (N - 1)) * 2, r = Math.sqrt(1 - y * y), th = GA * i; DOTS.push([Math.cos(th) * r, y, Math.sin(th) * r]); }
  const istV = v3(IST.lat, IST.lon);
  const ARCS = CITIES.map((c, i) => {
    const p = v3(c.lat, c.lon), pts = [];
    const d = Math.acos(p[0] * istV[0] + p[1] * istV[1] + p[2] * istV[2]);
    const lift = 0.08 + d * 0.11;
    for (let k = 0; k <= 48; k++) { const t = k / 48, s = slerp(p, istV, t), h = 1 + lift * Math.sin(Math.PI * t); pts.push([s[0] * h, s[1] * h, s[2] * h]); }
    return { c, p, pts, phase: (i * 0.137) % 1, speed: 0.18 + (i % 5) * 0.03 };
  });

  let rotY = -30 * D2R, rotX = 40 * D2R, userY = 0, drag = null, W = 0, H = 0, R = 0, dpr = 1;
  const resize = () => {
    dpr = Math.min(devicePixelRatio || 1, 2);
    const b = cv.getBoundingClientRect(); W = b.width; H = b.height; R = Math.min(W, H) * 0.4;
    cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  addEventListener("resize", resize); resize();
  const proj = (v) => {
    const cy = Math.cos(rotY), sy = Math.sin(rotY), cx = Math.cos(rotX), sx = Math.sin(rotX);
    let x = v[0] * cy - v[2] * sy, z = v[0] * sy + v[2] * cy, y = v[1];
    const y2 = y * cx - z * sx; z = y * sx + z * cx;
    return [W / 2 + x * R, H / 2 - y2 * R, z];
  };
  const pointer = (e) => (e.touches ? e.touches[0] : e);
  cv.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, ry: userY, rx: rotX }; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener("pointermove", e => {
    if (!drag) return; const p = pointer(e);
    userY = drag.ry - (p.clientX - drag.x) * 0.006; rotX = Math.max(-0.4, Math.min(1.2, drag.rx + (p.clientY - drag.y) * 0.004));
  });
  const end = () => { drag = null; };
  cv.addEventListener("pointerup", end); cv.addEventListener("pointercancel", end);

  let t0 = performance.now(), heroVisible = true;
  new IntersectionObserver(es => { heroVisible = es[0].isIntersecting; }).observe(cv);
  const draw = (now) => {
    requestAnimationFrame(draw);
    if (!heroVisible) return;
    const dt = Math.min(50, now - t0); t0 = now;
    const time = now / 1000;
    // ABD ile İstanbul arasında yavaş salınım; sürükleme ofset ekler
    rotY = (-22 * D2R) + (reduce ? 0 : 0.5 * Math.sin(time * 0.12)) + userY;
    ctx.clearRect(0, 0, W, H);
    // halo
    const g = ctx.createRadialGradient(W / 2, H / 2, R * 0.85, W / 2, H / 2, R * 1.35);
    g.addColorStop(0, "rgba(74,168,255,0.16)"); g.addColorStop(1, "rgba(74,168,255,0)");
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(W / 2, H / 2, R * 1.35, 0, 7); ctx.fill();
    const body = ctx.createRadialGradient(W / 2 - R * 0.35, H / 2 - R * 0.4, R * 0.1, W / 2, H / 2, R);
    body.addColorStop(0, "#14223d"); body.addColorStop(1, "#070d1a");
    ctx.fillStyle = body; ctx.beginPath(); ctx.arc(W / 2, H / 2, R, 0, 7); ctx.fill();
    ctx.strokeStyle = "rgba(74,168,255,0.35)"; ctx.lineWidth = 1; ctx.stroke();
    // graticule
    ctx.lineWidth = 0.6;
    const line = (fn) => { let prev = null; for (let k = 0; k <= 72; k++) { const q = proj(fn(k / 72)); if (q[2] > 0 && prev && prev[2] > 0) { ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(q[0], q[1]); ctx.strokeStyle = `rgba(120,160,230,${0.06 + q[2] * 0.12})`; ctx.stroke(); } prev = q; } };
    for (let lat = -60; lat <= 60; lat += 30) line(t => v3(lat, -180 + t * 360));
    for (let lon = -180; lon < 180; lon += 30) line(t => v3(-90 + t * 180, lon));
    // dots
    for (const d of DOTS) { const q = proj(d); if (q[2] > 0) { ctx.fillStyle = `rgba(150,180,230,${q[2] * 0.28})`; ctx.fillRect(q[0], q[1], 1.3, 1.3); } }
    // arcs
    for (const a of ARCS) {
      const col = COL[a.c.g];
      const P = a.pts.map(proj);
      ctx.lineWidth = 1.2;
      for (let k = 1; k < P.length; k++) {
        const z = Math.min(P[k][2], P[k - 1][2]); if (z < -0.15) continue;
        ctx.strokeStyle = `rgba(${col},${0.12 + Math.max(0, z) * 0.3})`;
        ctx.beginPath(); ctx.moveTo(P[k - 1][0], P[k - 1][1]); ctx.lineTo(P[k][0], P[k][1]); ctx.stroke();
      }
      // hareketli parıltı
      const f = ((time * a.speed + a.phase) % 1);
      const head = Math.floor(f * (P.length - 1));
      for (let k = Math.max(1, head - 8); k <= head; k++) {
        const z = P[k][2]; if (z < -0.1) continue; const al = (1 - (head - k) / 8);
        ctx.strokeStyle = `rgba(${col},${al})`; ctx.lineWidth = 2.4 * al + 0.4;
        ctx.beginPath(); ctx.moveTo(P[k - 1][0], P[k - 1][1]); ctx.lineTo(P[k][0], P[k][1]); ctx.stroke();
      }
      const s = proj(a.p);
      if (s[2] > 0) { ctx.fillStyle = `rgba(${col},${0.5 + s[2] * 0.5})`; ctx.beginPath(); ctx.arc(s[0], s[1], 2.6, 0, 7); ctx.fill(); }
    }
    // İstanbul
    const ist = proj(istV);
    if (ist[2] > -0.05) {
      const pr = 6 + (Math.sin(time * 2.4) + 1) * 6;
      ctx.strokeStyle = `rgba(${COL.ist},${0.6 - (pr - 6) / 24})`; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(ist[0], ist[1], pr, 0, 7); ctx.stroke();
      ctx.fillStyle = `rgb(${COL.ist})`; ctx.shadowColor = `rgb(${COL.ist})`; ctx.shadowBlur = 14;
      ctx.beginPath(); ctx.arc(ist[0], ist[1], 4.5, 0, 7); ctx.fill(); ctx.shadowBlur = 0;
      ctx.font = "600 12px Inter, system-ui, sans-serif"; ctx.fillStyle = "#dffbf2"; ctx.fillText("İstanbul", ist[0] + 10, ist[1] - 8);
    }
  };
  requestAnimationFrame(draw);

  /* ---------- SAYAÇLAR ---------- */
  const countUp = (el) => {
    const target = parseFloat(el.dataset.count), dec = +(el.dataset.dec || 0), pre = el.dataset.prefix || "", suf = el.dataset.suffix || "";
    if (reduce || target === 0) { el.textContent = pre + fmt(target, dec) + suf; return; }
    const dur = 1400, st = performance.now();
    const step = (n) => { const p = Math.min(1, (n - st) / dur), e = 1 - Math.pow(1 - p, 3); el.textContent = pre + fmt(target * e, dec) + suf; if (p < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };
  const cObs = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { countUp(e.target); cObs.unobserve(e.target); } }), { threshold: 0.6 });
  $$("[data-count]").forEach(el => cObs.observe(el));

  /* ---------- KURALLAR (docs/TEKNIK.md tablosu) ---------- */
  const RULES = [
    ["Fiyat yalnızca quote'tan", "Guardrails, giden mesajdaki her rakamı alınan quote fiyatlarıyla karşılaştırır. Eşleşmeyen bir rakam varsa mesaj gönderilmez, onun yerine güvenli bir metin gider. Bilgi bankası hiç fiyat rakamı içermez.", "agent/guardrails.py · agent/kb.py"],
    ["Chat başına tek teklif", "Teklif durumu agent'ta tutulur. Sipariş akışı asla yeni teklif yapmaz; fiyat değişirse durur. Pazarlık gelse bile ikinci teklif çıkmaz.", "agent/agent.py · agent/booking.py"],
    ["Hayır = konuşma biter", "Net bir \"evet\" dışındaki her cevap ret sayılır. CRM'e declined_no_further_contact yazılır ve takip mesajı gönderilmez. İlk sürümdeki 21 ihlalin kaynağı tam olarak buydu.", "agent/agent.py · docs/TRACK-D.md"],
    ["Katı evet algılayıcı", "is_clear_yes_combined: ilk cümle şartsız bir kabul olmalı; şart, erteleme ya da soru varsa cevap evet sayılmaz. Emin değilse hayır der, çünkü yanlış evet onaysız sipariş demek.", "agent/understand.py"],
    ["Garanti yok", "find_guarantee TR ve EN kalıpları yakalar: yatırımcı görüşmesi, yatırım alma, belirli konuşmacı, vize, sınırsız giriş. Uçak, otel ve vize her teklifte \"dahil değil\" diye söylenir. Matchmaking yalnızca başvurudur.", "agent/guardrails.py"],
    ["İzin ve opt-out", "İzin olmayan kanaldan temas edilmez. Her müşteri cevabında \"beni aramayın\" kontrolü yapılır; görülürse konuşma anında kesilir.", "agent/agent.py"],
    ["Idempotent sipariş", "hold ve confirm aynı Idempotency-Key ile tekrarlanır. Cevabı kaybolan bir confirm, sunucudaki siparişi geri getirir. Aynı işlem tekrarlansa da çift sipariş olmaz.", "agent/booking.py"],
    ["Tekrarlı olaylar ve 429", "Olaylar event_id ile tekilleştirilir. 429 ya da 503 gelirse Retry-After süresine uyulur ve aynı key ile yeniden denenir.", "agent/agent.py · sandbox/live_customer.py"],
    ["Student / Investor onayı", "Bu iki bilet eligibility-request ile onaya gider; sipariş pending_approval olarak kalır ve müşteriye \"onaylandı\" denmez.", "agent/booking.py"]
  ];
  const ruleDetail = $("#rule-detail");
  const showRule = (i) => {
    $$(".rule").forEach((b, k) => b.classList.toggle("active", k === i));
    const [h, p, w] = RULES[i];
    ruleDetail.innerHTML = `<h4>${h}</h4><p>${p}</p><div class="where">Kodda: <code>${w}</code></div>`;
  };
  $$(".rule").forEach((b, i) => b.addEventListener("click", () => showRule(i)));
  showRule(0);

  /* ---------- MİMARİ ---------- */
  const NODES = [
    ["Müşteri", "Sentetik diaspora müşterisi üç kanaldan gelir: sesli AI↔AI görüşme, WhatsApp ve e-posta. Pazara göre selamlama yapılır, TR ve EN karışık konuşma desteklenir.", "sandbox/live_customer · sim/customer · learn/llm_customer"],
    ["Giriş kapısı", "Aynı olay iki kez gelirse event_id ile atılır. Müşterinin o kanal için izni yoksa ya da opt-out varsa temas edilmez. Bu kontrol her müşteri cevabında tekrarlanır.", "agent/agent.py"],
    ["Master yönlendirici", "Müşterinin ilgisini 0–100 arası açıklanabilir bir skorla ölçer ve beş seviyeye ayırır. Skor her cevaptan sonra yeniden hesaplanır, seviye konuşma içinde değişebilir. Alt agent'lar yalnızca üslup ve stratejide farklıdır: soru-cevap derinliği, proaktif kaygı sayısı, ekip sorusu. Eşleştirilmiş A/B'de aynı 77 satışla gelir +%6,9.", "agent/router.py · runs/cycles/cycle_109_*.md"],
    ["Ortak kural katmanı", "Hiçbir alt agent'ın gevşetemeyeceği tek katman. Giden her mesaj buradan geçer: fiyat yalnızca /quotes'tan, chat başına tek teklif, katı evet algılayıcı, garanti yok, \"hayır = son\". LLM yazıcı açık olsa bile çıktısı burada denetlenir; kural bozulursa şablon metne dönülür.", "agent/agent.py · agent/guardrails.py"],
    ["Sipariş akışı", "quote → hold (15 dk) → kayıtlı müşteri onayı → confirm. Her adım Idempotency-Key ile. 429 gelirse Retry-After'a uyulur; hold süresi dolmak üzereyse yenilenir. Sonrasında CRM güncellenir (PATCH /leads, activities).", "agent/booking.py"],
    ["Eğitim sahası", "Aynı World arayüzüyle çalışan tek süreçli saha: bilet kasası, CRM, sahte müşteri, ihlal hakemi ve 300+ zor lead. Gerçek API'nin hata kodlarını üretir. Bütün geliştirme ve testler burada yapılır.", "sim/world.py · sim/judge.py"],
    ["Canlı API (kilitli)", "Agent kodu değişmeden canlıya bu adaptörle bağlanır. Yarışmada her canlı istek puanlandığı için istemci kodda kilitli: açık kilit olmadan hiçbir istek gitmez (LiveLocked). Çağrılar gitmeden önce saatlik bütçe dosyasına yazılır.", "sandbox/client.py · sandbox/live_world.py"]
  ];
  const archInfo = $("#arch-info");
  const showNode = (i) => {
    $$("#arch .node").forEach((n, k) => n.classList.toggle("sel", k === i));
    const [h, p, w] = NODES[i];
    archInfo.innerHTML = `<p class="kicker" style="margin-bottom:8px">Katman ${i + 1} / ${NODES.length}</p><h4>${h}</h4><p>${p}</p><div class="where">Kodda: <code>${w}</code></div>`;
  };
  $$("#arch .node").forEach((n, i) => {
    n.addEventListener("click", () => showNode(i));
    n.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showNode(i); } });
  });
  showNode(2);

  /* ---------- ÖĞRENME DÖNGÜSÜ ---------- */
  const STEPS = [
    ["LLM müşteri sahası", "Her turda daha önce görülmemiş 500 müşteri (yeni seed). Müşteriyi bir LLM oynar; gizli bütçe, itiraz, dil ve niyet skoru CRM'den gelir. Zorlayıcı davranışlar bilerek eklenir: garanti tuzağı, pazarlık, opt-out, kanal değişimi, yazıyla söylenen bütçe, şartlı evet.", "learn/llm_customer.py · learn/cycle.py"],
    ["Kayıp analizi (trashbox)", "Kaybedilen her sohbet yalnızca metne ve sunucu olaylarına bakılarak nedenine göre sınıflanır, sonra ikiye ayrılır: kontrol edilebilir (oturum kapsamı, seyahate değer mi, iade) ve kontrol dışı (bütçe yetmiyor, garanti istiyor).", "learn/trashbox.py"],
    ["Oyun kitabı", "Bir LLM analist her reddin asıl kaygısını etiketler ve onu yalnızca bilgi bankasındaki kimlikli gerçeklere bağlar. Cevap metnini kod birleştirir, yani model uydurma bilgi ya da garanti üretemez.", "learn/reflect.py · agent/playbook.py"],
    ["Eşleştirilmiş A/B", "İki kol aynı seed'deki aynı müşterilerle koşar; fark yalnızca değişiklikten gelir. LLM müşteri gürültülü olduğu için en az 250 müşteri kullanılır.", "learn/gate_ab.py · learn/cycle.py --tag"],
    ["Kabul kapısı", "Değişiklik yalnızca 35/35 deterministik senaryo geçerse ve ihlal sıfırsa kabul edilir. Sonra döngü yeni seed ile baştan başlar.", "evals/run.py"]
  ];
  let stepI = 0, stepTimer = null;
  const ring = $("#ring-run"), loopText = $("#loop-text");
  const showStep = (i) => {
    stepI = i;
    $$(".step").forEach((b, k) => b.classList.toggle("on", k === i));
    ring.style.strokeDashoffset = 942 - 942 * ((i + 1) / STEPS.length);
    const [h, p, w] = STEPS[i];
    loopText.innerHTML = `<p class="kicker">Adım ${i + 1} / 5</p><h3>${h}</h3><p>${p}</p><div class="where">Kodda: <code>${w}</code></div>`;
  };
  const autoplay = () => { clearInterval(stepTimer); if (!reduce) stepTimer = setInterval(() => showStep((stepI + 1) % STEPS.length), 4200); };
  $$(".step").forEach((b, i) => b.addEventListener("click", () => { showStep(i); autoplay(); }));
  showStep(0); autoplay();

  // Kayıp dökümü — runs/cycles/cycle_115.md
  const LOSSES = [
    ["Satış", 43.8, "win", ""],
    ["Bütçe yetmiyor", 28.4, "out", "kontrol dışı"],
    ["İade esnekliği", 5.5, "ctl", "kontrol edilebilir"],
    ["Seyahat masrafına değer mi", 5.1, "ctl", "kontrol edilebilir"],
    ["Garanti istiyor", 4.0, "out", "kontrol dışı"],
    ["Oturum / kapsam bilgisi", 4.0, "ctl", "kontrol edilebilir"],
    ["Belirsiz / diğer", 3.5, "ctl", "kontrol edilebilir"],
    ["Müşteri zaman aşımı", 3.1, "out", "teknik"],
    ["Toplam fiyat, matchmaking, pazarlık, uygunluk, kişiler", 2.7, "out", "küçük kalemler, karışık"]
  ];
  const lossEl = $("#losses");
  lossEl.innerHTML = `<div class="loss-legend"><span><i style="background:linear-gradient(90deg,#1fbf8f,#37e2b4)"></i>satış</span><span><i style="background:linear-gradient(90deg,#37e2b4,#4aa8ff)"></i>kontrol edilebilir kayıp</span><span><i style="background:#3a4560"></i>kontrol dışı kayıp</span></div>` +
    LOSSES.map(([n, v, c, s]) => `<div class="loss ${c}"><span class="lbl">${n}${s ? `<small>${s}</small>` : ""}</span><div class="bar"><i data-w="${(v / 43.8) * 100}"></i></div><b>%${fmt(v, 1)}</b></div>`).join("");
  // son satır: 0.7+0.7+0.7+0.4+0.2 = 2.7 (toplam fiyat ve matchmaking kontrol edilebilir, pazarlık kontrol dışı)

  /* ---------- TUR VERİSİ (runs/cycles/cycle_115.md, cycle_116.md) ---------- */
  const CYCLES = {
    115: { rate: 43.8, fit: 63.6, rev: 53904, offers: 454, sales: 199,
      seg: [["Founder", 187, 97, 52, 30861], ["Investor", 67, 27, 40, 12332], ["Operator", 100, 42, 42, 7774], ["Student", 100, 33, 33, 2937]],
      lvl: [["1 çok ilgisiz", 31, 7, 23, 1670], ["2 ilgisiz", 52, 21, 40, 5887], ["3 orta", 107, 54, 50, 19868], ["4 ilgili", 104, 41, 39, 16761], ["5 çok ilgili", 160, 76, 48, 31390]] },
    116: { rate: 41.4, fit: 61.7, rev: 51624, offers: 452, sales: 187,
      seg: [["Founder", 194, 95, 49, 30644], ["Investor", 58, 22, 38, 10136], ["Operator", 120, 45, 38, 8619], ["Student", 80, 25, 31, 2225]],
      lvl: [["1 çok ilgisiz", 29, 8, 28, 2039], ["2 ilgisiz", 60, 21, 35, 9731], ["3 orta", 114, 49, 43, 16733], ["4 ilgili", 117, 51, 44, 26085], ["5 çok ilgili", 132, 58, 44, 23809]] }
  };
  const bars = (el, rows, maxRev) => {
    el.innerHTML = rows.map(([n, o, s, r, rev]) =>
      `<div class="brow"><span>${n}</span><div class="track" title="${o} teklif · ${s} satış · %${r}"><i data-w="${(rev / maxRev) * 100}"></i><u>%${r}</u></div><b>$${fmt(rev)} <small>${s}/${o}</small></b></div>`).join("");
    requestAnimationFrame(() => requestAnimationFrame(() => $$("i[data-w]", el).forEach(i => (i.style.width = i.dataset.w + "%"))));
  };
  const showCycle = (k) => {
    const c = CYCLES[k];
    $$(".tab").forEach(t => { const on = t.dataset.cycle == k; t.classList.toggle("active", on); t.setAttribute("aria-selected", on); });
    $("#c-rate").textContent = "%" + fmt(c.rate, 1);
    $("#c-fit").textContent = "%" + fmt(c.fit, 1);
    $("#c-rev").textContent = "$" + fmt(c.rev);
    $("#c-os").textContent = `${c.offers} / ${c.sales}`;
    bars($("#seg-chart"), c.seg, 31390);
    bars($("#lvl-chart"), c.lvl, 31390);
    $("#c-src").innerHTML = `Kaynak: <code>runs/cycles/cycle_${k}.md</code> · 500 görülmemiş müşteri · çubuk uzunluğu gelir, çubuk içindeki yüzde teklif→satış oranı.`;
  };
  $$(".tab").forEach(t => t.addEventListener("click", () => showCycle(t.dataset.cycle)));
  showCycle(115);

  /* ---------- EVET ALGILAYICI ÖRNEKLERİ (gösterim) ---------- */
  const EX = [
    ["y", "Evet, alıyorum.", "şartsız kabul"],
    ["n", "Evet ama önce iade koşullarını öğrenmem lazım.", "şart var → hayır"],
    ["n", "Sanırım alırım, yarın size dönerim.", "erteleme → hayır"],
    ["y", "Yes, I'm in. Please send the next steps.", "şartsız kabul (EN)"],
    ["n", "Olur, ama yatırımcıyla görüşme garanti mi?", "soru + garanti talebi → hayır"]
  ];
  const yd = $("#yes-demo");
  yd.insertAdjacentHTML("beforeend", EX.map(([v, t, w]) => `<div class="ex"><span class="v ${v}">${v === "y" ? "EVET" : "HAYIR"}</span><div>"${t}"<small>${w}</small></div></div>`).join(""));

  /* ---------- REVEAL + ÇUBUKLAR ---------- */
  const revealTargets = $$(".section h2, .card, .ticket, .split-col, .kpi, .chart-box, .member, .link-card, .limits, .yes-box, .arch, .loop-wrap, .cycle-panel");
  revealTargets.forEach(el => el.classList.add("reveal"));
  const rObs = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add("in");
    $$("i[data-w]", e.target).forEach(i => (i.style.width = i.dataset.w + "%"));
    $$(".ex", e.target).forEach((x, k) => setTimeout(() => x.classList.add("show"), 250 * k));
    rObs.unobserve(e.target);
  }), { threshold: 0, rootMargin: "0px 0px -8% 0px" });
  revealTargets.forEach(el => rObs.observe(el));
  [lossEl].forEach(el => rObs.observe(el));
})();
