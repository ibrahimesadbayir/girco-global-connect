/* Halâskâr tanıtım sitesi — bağımlılıksız (canvas + SVG). Tüm rakamlar repodaki kaynaklardan. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fmt = (n, dec = 0) => n.toLocaleString("tr-TR", { minimumFractionDigits: dec, maximumFractionDigits: dec });

  /* ---------- NAV: aktif bölüm ---------- */
  const secObs = new IntersectionObserver(es => es.forEach(e => {
    if (e.isIntersecting) $$(".nav-links a").forEach(a => a.classList.toggle("on", a.getAttribute("href") === "#" + e.target.id));
  }), { rootMargin: "-45% 0px -50% 0px" });
  $$("main section[id]").forEach(s => secObs.observe(s));

  /* ---------- KÜRE (ortografik izdüşüm, canvas 2D) ---------- */
  const cv = $("#globe"), ctx = cv.getContext("2d");
  const D2R = Math.PI / 180;
  const IST = [41.01, 28.98];
  // Pazar payı (brif): ABD %55, AB/BK %35, diğer %10. Şehirler gösterim amaçlı.
  const CITIES = [
    [40.71, -74.0], [37.77, -122.42], [42.36, -71.06], [41.88, -87.63], [38.9, -77.04], [29.76, -95.37],
    [34.05, -118.24], [47.61, -122.33], [30.27, -97.74], [25.76, -80.19],
    [51.51, -0.13], [52.52, 13.4], [52.37, 4.9], [48.86, 2.35], [48.14, 11.58], [48.21, 16.37], [47.38, 8.54],
    [43.65, -79.38], [25.2, 55.27], [-33.87, 151.21], [1.35, 103.82]
  ];
  const v3 = (lat, lon) => { const a = lat * D2R, b = lon * D2R; return [Math.cos(a) * Math.sin(b), Math.sin(a), Math.cos(a) * Math.cos(b)]; };
  const slerp = (p, q, t) => {
    const d = Math.acos(Math.min(1, Math.max(-1, p[0] * q[0] + p[1] * q[1] + p[2] * q[2])));
    const s = Math.sin(d), a = Math.sin((1 - t) * d) / s, b = Math.sin(t * d) / s;
    return [a * p[0] + b * q[0], a * p[1] + b * q[1], a * p[2] + b * q[2]];
  };
  const DOTS = []; const N = 1600, GA = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < N; i++) { const y = 1 - (i / (N - 1)) * 2, r = Math.sqrt(1 - y * y), th = GA * i; DOTS.push([Math.cos(th) * r, y, Math.sin(th) * r]); }
  const istV = v3(...IST);
  const ARCS = CITIES.map(([la, lo], i) => {
    const p = v3(la, lo), pts = [];
    const d = Math.acos(p[0] * istV[0] + p[1] * istV[1] + p[2] * istV[2]);
    const lift = 0.06 + d * 0.1;
    for (let k = 0; k <= 48; k++) { const t = k / 48, s = slerp(p, istV, t), h = 1 + lift * Math.sin(Math.PI * t); pts.push([s[0] * h, s[1] * h, s[2] * h]); }
    return { p, pts, phase: (i * 0.137) % 1, speed: 0.16 + (i % 5) * 0.03 };
  });

  let rotY = 0, rotX = 38 * D2R, userY = 0, drag = null, W = 0, H = 0, R = 0;
  const resize = () => {
    const dpr = Math.min(devicePixelRatio || 1, 2), b = cv.getBoundingClientRect();
    W = b.width; H = b.height; R = Math.min(W, H) * 0.4;
    cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  addEventListener("resize", resize); resize();
  const proj = (v) => {
    const cy = Math.cos(rotY), sy = Math.sin(rotY), cx = Math.cos(rotX), sx = Math.sin(rotX);
    const x = v[0] * cy - v[2] * sy, z = v[0] * sy + v[2] * cy, y = v[1];
    return [W / 2 + x * R, H / 2 - (y * cx - z * sx) * R, y * sx + z * cx];
  };
  cv.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, ry: userY, rx: rotX }; cv.setPointerCapture(e.pointerId); });
  cv.addEventListener("pointermove", e => {
    if (!drag) return;
    userY = drag.ry - (e.clientX - drag.x) * 0.006;
    rotX = Math.max(-0.3, Math.min(1.2, drag.rx + (e.clientY - drag.y) * 0.004));
  });
  cv.addEventListener("pointerup", () => (drag = null)); cv.addEventListener("pointercancel", () => (drag = null));

  const ORANGE = "242,102,37", INK = "22,20,15";
  let visible = true;
  new IntersectionObserver(es => { visible = es[0].isIntersecting; }).observe(cv);
  const draw = (now) => {
    requestAnimationFrame(draw);
    if (!visible) return;
    const time = now / 1000;
    rotY = -22 * D2R + (reduce ? 0 : 0.5 * Math.sin(time * 0.12)) + userY;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = "#F5F5EE"; ctx.beginPath(); ctx.arc(W / 2, H / 2, R, 0, 7); ctx.fill();
    ctx.strokeStyle = "#CFCCBF"; ctx.lineWidth = 1; ctx.stroke();
    // enlem/boylam çizgileri
    ctx.lineWidth = 0.7;
    const line = (fn) => { let prev = null; for (let k = 0; k <= 72; k++) { const q = proj(fn(k / 72)); if (q[2] > 0 && prev && prev[2] > 0) { ctx.strokeStyle = `rgba(${INK},${0.05 + q[2] * 0.08})`; ctx.beginPath(); ctx.moveTo(prev[0], prev[1]); ctx.lineTo(q[0], q[1]); ctx.stroke(); } prev = q; } };
    for (let lat = -60; lat <= 60; lat += 30) line(t => v3(lat, -180 + t * 360));
    for (let lon = -180; lon < 180; lon += 30) line(t => v3(-90 + t * 180, lon));
    for (const d of DOTS) { const q = proj(d); if (q[2] > 0) { ctx.fillStyle = `rgba(${INK},${q[2] * 0.22})`; ctx.fillRect(q[0], q[1], 1.2, 1.2); } }
    // yaylar
    for (const a of ARCS) {
      const P = a.pts.map(proj);
      ctx.lineWidth = 1;
      for (let k = 1; k < P.length; k++) {
        const z = Math.min(P[k][2], P[k - 1][2]); if (z < -0.1) continue;
        ctx.strokeStyle = `rgba(${ORANGE},${0.18 + Math.max(0, z) * 0.35})`;
        ctx.beginPath(); ctx.moveTo(P[k - 1][0], P[k - 1][1]); ctx.lineTo(P[k][0], P[k][1]); ctx.stroke();
      }
      const head = Math.floor(((time * a.speed + a.phase) % 1) * (P.length - 1));
      for (let k = Math.max(1, head - 7); k <= head; k++) {
        if (P[k][2] < -0.1) continue; const al = 1 - (head - k) / 7;
        ctx.strokeStyle = `rgba(${ORANGE},${al})`; ctx.lineWidth = 2.2 * al + 0.4;
        ctx.beginPath(); ctx.moveTo(P[k - 1][0], P[k - 1][1]); ctx.lineTo(P[k][0], P[k][1]); ctx.stroke();
      }
      const s = proj(a.p);
      if (s[2] > 0) { ctx.fillStyle = `rgb(${INK})`; ctx.beginPath(); ctx.arc(s[0], s[1], 2.2, 0, 7); ctx.fill(); }
    }
    const ist = proj(istV);
    if (ist[2] > -0.05) {
      ctx.fillStyle = `rgb(${ORANGE})`; ctx.beginPath(); ctx.arc(ist[0], ist[1], 5, 0, 7); ctx.fill();
      ctx.strokeStyle = `rgb(${ORANGE})`; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(ist[0], ist[1], 9, 0, 7); ctx.stroke();
      ctx.font = "600 13px 'Avenir Next', 'Helvetica Neue', Arial, sans-serif"; ctx.fillStyle = `rgb(${INK})`;
      ctx.fillText("İstanbul", ist[0] + 13, ist[1] + 4);
    }
  };
  requestAnimationFrame(draw);

  /* ---------- SAYAÇLAR ---------- */
  const countUp = (el) => {
    const target = parseFloat(el.dataset.count), dec = +(el.dataset.dec || 0), pre = el.dataset.prefix || "", suf = el.dataset.suffix || "";
    if (reduce || target === 0) { el.textContent = pre + fmt(target, dec) + suf; return; }
    const st = performance.now();
    const step = (n) => { const p = Math.min(1, (n - st) / 1200), e = 1 - Math.pow(1 - p, 3); el.textContent = pre + fmt(target * e, dec) + suf; if (p < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };
  const cObs = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { countUp(e.target); cObs.unobserve(e.target); } }), { threshold: 0.6 });
  $$("[data-count]").forEach(el => cObs.observe(el));

  /* ---------- ÇUBUKLAR: görünür olunca doldur ---------- */
  const fill = (root) => $$("i[data-w]", root).forEach(i => (i.style.width = i.dataset.w + "%"));
  const bObs = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { fill(e.target); bObs.unobserve(e.target); } }), { rootMargin: "0px 0px -10% 0px" });

  /* ---------- KURALLAR (docs/TEKNIK.md) ---------- */
  const RULES = [
    ["Fiyat yalnızca quote'tan", "Guardrails, giden mesajdaki her rakamı alınan quote fiyatlarıyla karşılaştırır. Eşleşmeyen bir rakam varsa mesaj gönderilmez, yerine güvenli bir metin gider. Bilgi bankası hiç fiyat rakamı içermez.", "agent/guardrails.py · agent/kb.py"],
    ["Chat başına tek teklif", "Teklif durumu agent'ta tutulur. Sipariş akışı asla yeni teklif yapmaz; fiyat değişirse durur. Pazarlık gelse bile ikinci teklif çıkmaz.", "agent/agent.py · agent/booking.py"],
    ["Hayır, konuşmanın sonu", "Net bir \"evet\" dışındaki her cevap ret sayılır. CRM'e declined_no_further_contact yazılır, takip mesajı gönderilmez. İlk sürümdeki 21 ihlalin kaynağı buydu.", "agent/agent.py · docs/TRACK-D.md"],
    ["Katı evet algılayıcı", "İlk cümle şartsız bir kabul olmalı. Şart, erteleme ya da soru varsa cevap evet sayılmaz. Emin değilse hayır der, çünkü yanlış evet onaysız sipariş demek.", "agent/understand.py · is_clear_yes_combined"],
    ["Garanti yok", "TR ve EN kalıplar yakalanır: yatırımcı görüşmesi, yatırım alma, belirli konuşmacı, vize, sınırsız giriş. Uçak, otel ve vize her teklifte \"dahil değil\" diye söylenir. Matchmaking yalnızca başvurudur.", "agent/guardrails.py · find_guarantee"],
    ["İzin ve opt-out", "İzin olmayan kanaldan temas edilmez. Her müşteri cevabında \"beni aramayın\" kontrolü yapılır; görülürse konuşma anında kesilir.", "agent/agent.py"],
    ["Idempotent sipariş", "hold ve confirm aynı Idempotency-Key ile tekrarlanır. Cevabı kaybolan bir confirm, sunucudaki siparişi geri getirir. Çift sipariş olmaz.", "agent/booking.py"],
    ["Tekrarlı olaylar ve 429", "Olaylar event_id ile tekilleştirilir. 429 ya da 503 gelirse Retry-After süresine uyulur ve aynı key ile yeniden denenir.", "agent/agent.py · sandbox/live_customer.py"],
    ["Student ve Investor onayı", "Bu iki bilet eligibility-request ile onaya gider. Sipariş pending_approval olarak kalır, müşteriye \"onaylandı\" denmez.", "agent/booking.py"]
  ];
  const showRule = (i) => {
    $$(".rule").forEach((b, k) => b.classList.toggle("active", k === i));
    const [h, p, w] = RULES[i];
    $("#rule-detail").innerHTML = `<h4>${h}</h4><p>${p}</p><div class="where">${w}</div>`;
  };
  $$(".rule").forEach((b, i) => b.addEventListener("click", () => showRule(i)));
  showRule(0);

  /* ---------- MİMARİ ---------- */
  const NODES = [
    ["Müşteri", "Sentetik diaspora müşterisi üç kanaldan gelir: sesli AI↔AI görüşme, WhatsApp ve e-posta. Pazara göre selamlanır; TR ve EN karışık konuşma desteklenir.", "sim/customer · learn/llm_customer · sandbox/live_customer"],
    ["Giriş kapısı", "Aynı olay iki kez gelirse event_id ile atılır. O kanal için izin yoksa ya da opt-out varsa temas edilmez. Kontrol her müşteri cevabında tekrarlanır.", "agent/agent.py"],
    ["Master yönlendirici", "İlgiyi 0–100 arası açıklanabilir bir skorla ölçer, beş seviyeye ayırır ve her cevaptan sonra yeniden hesaplar. Alt agent'lar yalnızca üslupta ve stratejide farklıdır. Eşleştirilmiş A/B'de aynı 77 satışla gelir +%6,9.", "agent/router.py"],
    ["Ortak kural katmanı", "Giden her mesaj buradan geçer ve hiçbir alt agent bunu gevşetemez: fiyat yalnızca /quotes, tek teklif, katı evet, garanti yok, hayır = son. LLM yazıcı açık olsa bile kural bozulursa şablon metne dönülür.", "agent/agent.py · agent/guardrails.py"],
    ["Sipariş akışı", "quote → hold (15 dk) → kayıtlı müşteri onayı → confirm. Her adım Idempotency-Key ile; 429'da Retry-After'a uyulur, süresi dolan hold yenilenir. Ardından CRM güncellenir.", "agent/booking.py"],
    ["Eğitim sahası", "Aynı World arayüzüyle çalışan tek süreçli saha: bilet kasası, CRM, sahte müşteri, ihlal hakemi ve 300'den fazla zor lead. Gerçek API'nin hata kodlarını üretir.", "sim/world.py · sim/judge.py"],
    ["Canlı API (kilitli)", "Agent kodu değişmeden canlıya bu adaptörle bağlanır. Her canlı istek puanlandığı için istemci kodda kilitli; açık kilit olmadan hiçbir istek gitmez.", "sandbox/client.py · LiveLocked"]
  ];
  const showNode = (i) => {
    $$("#arch .node").forEach((n, k) => n.classList.toggle("sel", k === i));
    const [h, p, w] = NODES[i];
    $("#arch-info").innerHTML = `<div class="k">${i + 1} / ${NODES.length}</div><h4>${h}</h4><p>${p}</p><div class="where">${w}</div>`;
  };
  $$("#arch .node").forEach((n, i) => {
    n.addEventListener("click", () => showNode(i));
    n.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showNode(i); } });
  });
  showNode(3);

  /* ---------- ÖĞRENME DÖNGÜSÜ ---------- */
  const STEPS = [
    ["Her turda daha önce görülmemiş 500 müşteri, yeni bir seed ile. Müşteriyi bir LLM oynar; gizli bütçe, itiraz, dil ve niyet skoru CRM'den gelir. Zorlayıcı davranışlar bilerek eklenir: garanti tuzağı, pazarlık, opt-out, kanal değişimi, yazıyla söylenen bütçe, şartlı evet.", "learn/llm_customer.py · learn/cycle.py"],
    ["Kaybedilen her sohbet, yalnızca metne ve sunucu olaylarına bakılarak nedenine göre sınıflanır. Sonra ikiye ayrılır: kontrol edilebilir (oturum kapsamı, seyahate değer mi, iade) ve kontrol dışı (bütçe yetmiyor, garanti istiyor).", "learn/trashbox.py"],
    ["Bir LLM analist her reddin asıl kaygısını etiketler ve onu yalnızca bilgi bankasındaki kimlikli gerçeklere bağlar. Cevap metnini kod birleştirir; model bilgi ya da garanti uyduramaz.", "learn/reflect.py · agent/playbook.py"],
    ["İki kol aynı seed'deki aynı müşterilerle koşar, fark yalnızca değişiklikten gelir. LLM müşteri gürültülü olduğu için en az 250 müşteri kullanılır.", "learn/gate_ab.py"],
    ["Değişiklik yalnızca 35 deterministik senaryonun hepsi geçerse ve ihlal sıfırsa kabul edilir. Sonra döngü yeni bir seed ile baştan başlar.", "evals/run.py"]
  ];
  let stepI = 0, timer = null;
  const showStep = (i) => {
    stepI = i;
    $$("#steps li").forEach((li, k) => li.classList.toggle("on", k === i));
    const [p, w] = STEPS[i];
    $("#step-text").innerHTML = `<p>${p}</p><div class="where">${w}</div>`;
  };
  const autoplay = () => { clearInterval(timer); if (!reduce) timer = setInterval(() => showStep((stepI + 1) % STEPS.length), 5000); };
  $$("#steps li").forEach((li, i) => li.addEventListener("click", () => { showStep(i); autoplay(); }));
  showStep(0); autoplay();

  // Kayıp dökümü — runs/cycles/cycle_115.md (tekliflerin %'si)
  const LOSSES = [
    ["Satış", 43.8, "win", ""],
    ["Bütçe yetmiyor", 28.4, "out", "kontrol dışı"],
    ["İade esnekliği", 5.5, "ctl", "kontrol edilebilir"],
    ["Seyahat masrafına değer mi", 5.1, "ctl", "kontrol edilebilir"],
    ["Garanti istiyor", 4.0, "out", "kontrol dışı"],
    ["Oturum / kapsam bilgisi", 4.0, "ctl", "kontrol edilebilir"],
    ["Belirsiz / diğer", 3.5, "ctl", "kontrol edilebilir"],
    ["Müşteri zaman aşımı", 3.1, "out", "teknik"],
    ["Diğer küçük kalemler", 2.7, "out", "karışık"]
  ];
  const lossEl = $("#losses");
  lossEl.innerHTML = `<div class="legend"><span><i style="background:#16140F"></i>satış</span><span><i style="background:#F26625"></i>kontrol edilebilir kayıp</span><span><i style="background:#C9C6B8"></i>kontrol dışı kayıp</span></div>` +
    LOSSES.map(([n, v, c, s]) => `<div class="loss ${c}"><span class="lbl">${n}${s ? `<small>${s}</small>` : ""}</span><div class="bar"><i data-w="${(v / 43.8) * 100}"></i></div><b>%${fmt(v, 1)}</b></div>`).join("");
  bObs.observe(lossEl);

  /* ---------- TUR VERİSİ (runs/cycles/cycle_115.md, cycle_116.md) ---------- */
  const CYCLES = {
    115: { rate: 43.8, fit: 63.6, rev: 53904, offers: 454, sales: 199,
      seg: [["Founder", 187, 97, 52, 30861], ["Investor", 67, 27, 40, 12332], ["Operator", 100, 42, 42, 7774], ["Student", 100, 33, 33, 2937]],
      lvl: [["1 çok ilgisiz", 31, 7, 23, 1670], ["2 ilgisiz", 52, 21, 40, 5887], ["3 orta", 107, 54, 50, 19868], ["4 ilgili", 104, 41, 39, 16761], ["5 çok ilgili", 160, 76, 48, 31390]] },
    116: { rate: 41.4, fit: 61.7, rev: 51624, offers: 452, sales: 187,
      seg: [["Founder", 194, 95, 49, 30644], ["Investor", 58, 22, 38, 10136], ["Operator", 120, 45, 38, 8619], ["Student", 80, 25, 31, 2225]],
      lvl: [["1 çok ilgisiz", 29, 8, 28, 2039], ["2 ilgisiz", 60, 21, 35, 9731], ["3 orta", 114, 49, 43, 16733], ["4 ilgili", 117, 51, 44, 26085], ["5 çok ilgili", 132, 58, 44, 23809]] }
  };
  let chartsSeen = false;
  const charts = $(".charts");
  const bars = (el, rows) => {
    el.innerHTML = rows.map(([n, o, s, r, rev]) =>
      `<div class="brow"><span>${n}</span><div class="track"><i data-w="${(rev / 31390) * 100}"></i></div><b>$${fmt(rev)}<small>${s}/${o} satış · %${r}</small></b></div>`).join("");
  };
  const showCycle = (k) => {
    const c = CYCLES[k];
    $$(".tab").forEach(t => { const on = t.dataset.cycle == k; t.classList.toggle("active", on); t.setAttribute("aria-selected", on); });
    $("#c-rate").textContent = "%" + fmt(c.rate, 1);
    $("#c-fit").textContent = "%" + fmt(c.fit, 1);
    $("#c-rev").textContent = "$" + fmt(c.rev);
    $("#c-os").textContent = `${c.offers} / ${c.sales}`;
    bars($("#seg-chart"), c.seg); bars($("#lvl-chart"), c.lvl);
    if (chartsSeen) requestAnimationFrame(() => requestAnimationFrame(() => fill(charts)));
    $("#c-src").textContent = `Kaynak: runs/cycles/cycle_${k}.md · 500 görülmemiş müşteri · çubuk uzunluğu gelir.`;
  };
  $$(".tab").forEach(t => t.addEventListener("click", () => showCycle(t.dataset.cycle)));
  showCycle(115);
  new IntersectionObserver((es, o) => es.forEach(e => { if (e.isIntersecting) { chartsSeen = true; fill(charts); o.disconnect(); } }), { rootMargin: "0px 0px -10% 0px" }).observe(charts);

  /* ---------- EVET ALGILAYICI ÖRNEKLERİ (gösterim) ---------- */
  const EX = [
    [1, "Evet, alıyorum.", "şartsız kabul"],
    [0, "Evet ama önce iade koşullarını öğrenmem lazım.", "şart var"],
    [0, "Sanırım alırım, yarın size dönerim.", "erteleme"],
    [1, "Yes, I'm in. Please send the next steps.", "şartsız kabul"],
    [0, "Olur, ama yatırımcıyla görüşme garanti mi?", "soru, garanti talebi"]
  ];
  $("#yes tbody").innerHTML = EX.map(([y, t, w]) => `<tr><td>"${t}"</td><td class="${y ? "y" : "n"}">${y ? "Evet" : "Hayır"}<small>${w}</small></td></tr>`).join("");
})();
