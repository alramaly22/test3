/* home.js: results slider + packages (4 / 12 weeks) — both re-render on language change */
(function () {
    var t = function (k) { return I18N.t(k); };
    var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

    /* ---------- RESULTS (before / after) ---------- */
    // before/after = image paths. name = optional real client name (otherwise the placeholder "NAME").
    var RESULTS = [
        { before: 'image/transform-1-before.webp', after: 'image/transform-1-after.webp', name: 'Mariz' },
        { before: 'image/1.webp', after: 'image/b1.webp' }, { before: 'image/2.webp', after: 'image/b2.webp' },
        { before: 'image/3.webp', after: 'image/b3.webp' }, { before: 'image/4.webp', after: 'image/b4.webp' },
        { before: 'image/5.webp', after: 'image/b5.webp' }, { before: 'image/6.webp', after: 'image/b6.webp' },
        { before: 'image/7.webp', after: 'image/b7.webp' }, { before: 'image/8.webp', after: 'image/b8.webp' }
    ];
    var FLAG = '<svg viewBox="0 0 30 20" aria-hidden="true"><rect width="30" height="7" fill="#ce1126"/><rect y="7" width="30" height="6" fill="#fff"/><rect y="13" width="30" height="7" fill="#000"/><circle cx="15" cy="10" r="1.8" fill="#c09300"/></svg>';
    var TARGET = '<svg viewBox="0 0 40 40" aria-hidden="true"><circle cx="18" cy="22" r="12"/><circle cx="18" cy="22" r="6.5"/><circle cx="18" cy="22" r="1.5"/><path d="M18 22L33 7M28 6h6v6"/></svg>';
    var slider = null;

    function renderResults() {
        var wrap = document.getElementById('lpTransWrap'); if (!wrap) return;
        if (slider) { slider.destroy(true, true); slider = null; }
        wrap.innerHTML = RESULTS.map(function (r) {
            var name = r.name ? esc(r.name) : 'NAME';   // client name: always English
            return '<div class="swiper-slide"><article class="lp-tcard"><div class="lp-tcard-in"><div class="lp-tpair">' +
                '<span class="lp-pill b" data-i18n="res.before"></span><span class="lp-pill a" data-i18n="res.after"></span>' +
                '<img src="' + esc(r.before) + '" alt="" loading="lazy"><img src="' + esc(r.after) + '" alt="" loading="lazy"></div>' +
                '<div class="lp-tbar" dir="ltr" lang="en"><div class="lp-tname"><b>' + name + '</b><span>' + FLAG + '</span></div>' +
                '<div class="lp-tgoal">' + TARGET + '<div><b>Body Recomposition</b><span>Fat Loss &amp; Body Toning</span></div></div></div></div></article></div>';
        }).join('');
        I18N.apply(wrap);
        document.getElementById('lpTrans').setAttribute('dir', I18N.lang === 'ar' ? 'rtl' : 'ltr');
        slider = new Swiper('#lpTrans', {
            slidesPerView: 1, spaceBetween: 0, grabCursor: true, loop: true,
            autoplay: { delay: 6000, disableOnInteraction: false },
            pagination: { el: '#lpTransDots', clickable: true }
        });
    }

    /* ---------- PACKAGES ---------- */
    // Fallback prices (used only until /api/packages/ answers; Django Admin is the source of truth).
    // null = price not set -> the price line is hidden for that card.
    var PRICES = {
        gold:      { 4: 1500, 12: 3000 },
        vip:       { 4: null, 12: 4500 },
        nutrition: { 4: 1000, 12: 2000 },
        training:  { 4: 1000, 12: 1500 }
    };
    var OLD = { gold: { 12: 4500 }, vip: { 12: 6000 } };   // price before discount (display only)
    var PK = [
        { id: 'nutrition', cls: 'pk-nutri', tk: 'nutri', icon: '<path d="M6 24h36c0 10-7 17-18 17S6 34 6 24z"/><path d="M24 22c0-7 3-11 10-12 0 7-3 11-10 12zM24 22c0-5-2-8-8-9 0 5 2 8 8 9z"/>' },
        { id: 'gold', cls: 'pk-gold', tk: 'gold', icon: '<circle class="dot" cx="9" cy="18" r="2.8"/><circle class="dot" cx="24" cy="14" r="2.8"/><circle class="dot" cx="39" cy="18" r="2.8"/><path d="M6 36l3-18 9 9 6-13 6 13 9-9 3 18z"/><path d="M6 42h36"/>' },
        { id: 'vip', cls: 'pk-vip', tk: 'vip', only12: true, icon: '<path d="M12 8h24l8 10-20 24L4 18z"/><path d="M4 18h40M18 8l-4 10 10 24M30 8l4 10-10 24"/>' },
        { id: 'training', cls: 'pk-train', tk: 'train', icon: '<path d="M15 12v24M33 12v24M15 24h18M9 16v16M39 16v16M5 21v6M43 21v6"/>' }
    ];
    var CUR = {}, LIVE = null;   // filled from /api/packages/ (prices, currency & visibility are managed in Django Admin)
    var weeks = 12;   // the page opens on the 12-week plans
    var FLAME = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2c1 4 5 6 5 11a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-4-1-6 1-10z"/></svg>';
    var GEM = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h12l4 6-10 11L2 10z"/><path d="M2 10h20M9 4l-2 6 5 11M15 4l2 6-5 11"/></svg>';
    var TICKS = '<svg viewBox="0 0 14 22" aria-hidden="true"><path d="M3 4l6 3M2 11h8M3 18l6-3"/></svg>';

    function money(p, cur) { return t('pk.price.' + (cur || 'EGP')).replace('{p}', Number(p).toLocaleString('en-US')); }

    function renderPackages() {
        var box = document.getElementById('pkList'); if (!box) return;
        var list = PK.filter(function (p) { return (!p.only12 || weeks === 12) && (!LIVE || LIVE[p.id + '|' + weeks]); });
        box.classList.toggle('pk-four', list.length > 3);
        box.innerHTML = list.map(function (p) {
            var price = PRICES[p.id][weeks], cur = CUR[p.id + weeks];
            var old = (OLD[p.id] || {})[weeks];
            if (old && !(price && old > price)) old = null;
            var badge = p.id === 'gold' ? '<span class="pk-badge pk-hot"><span data-i18n="pk.best"></span>' + FLAME + '</span>'
                : p.id === 'vip' ? '<span class="pk-badge pk-prem">' + GEM + '<span data-i18n="pk.prem"></span></span>' : '';
            return '<article class="pk-card ' + p.cls + '">' + badge +
                '<svg class="pk-ico" viewBox="0 0 48 48" aria-hidden="true">' + p.icon + '</svg>' +
                '<h3 data-i18n="pk.' + p.tk + '.t" data-i18n-html></h3>' +
                '<p class="pk-meta"><span data-i18n="pk.' + p.tk + '.m"></span> | <span data-i18n="pk.w' + weeks + '"></span></p>' +
                (price ? '<div class="pk-prices">' + (old ? '<s class="pk-old">' + money(old, cur) + '</s>' : '') +
                    '<b class="pk-price">' + money(price, cur) + '</b></div>' : '') +
                (old ? '<p class="pk-save">' + TICKS + '<span>' + t('pk.save').replace('{p}', money(old - price, cur)) + '</span>' + TICKS + '</p>' : '') +
                '<p class="pk-tag" data-i18n="pk.' + p.tk + '.g"></p>' +
                '<a class="pk-btn" href="package.html?pkg=' + p.id + '&weeks=' + weeks + '"><span data-i18n="pk.btn"></span></a></article>';
        }).join('');
        I18N.apply(box);
    }

    document.addEventListener('click', function (e) {
        var tab = e.target.closest('.pk-tab'); if (!tab) return;
        weeks = +tab.getAttribute('data-weeks');
        document.querySelectorAll('.pk-tab').forEach(function (x) { x.classList.toggle('active', x === tab); });
        renderPackages();
    });
    document.addEventListener('langchange', function () { renderResults(); renderPackages(); });
    fetch('/api/packages/', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) {
        LIVE = {};
        (j.packages || []).forEach(function (x) {
            LIVE[x.code + '|' + x.weeks] = true;
            if (PRICES[x.code]) {
                PRICES[x.code][x.weeks] = x.price == null ? null : +x.price; CUR[x.code + x.weeks] = x.currency;
                OLD[x.code] = OLD[x.code] || {}; OLD[x.code][x.weeks] = x.old_price ? +x.old_price : null;
            }
        });
        renderPackages();
    }).catch(function () { });
})();
