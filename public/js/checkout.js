/* checkout.js — opens the details modal for #pdPay and starts a Fawaterk payment through OUR server.
   The browser only sends: package code, weeks, name, email, phone. Price/currency are decided on the server. */
(function () {
    var t = function (k) { return I18N.t(k); };
    function cookie(n) { var m = document.cookie.match('(?:^|; )' + n + '=([^;]*)'); return m ? decodeURIComponent(m[1]) : ''; }
    var modal = null, ctx = null;

    function build() {
        var d = document.createElement('div');
        d.className = 'co-back'; d.hidden = true;
        d.innerHTML = '<form class="co-box" novalidate role="dialog" aria-modal="true">' +
            '<h2 data-i18n="co.title"></h2><p class="co-sub" data-i18n="co.sub"></p>' +
            '<label data-i18n="co.name"></label><input name="name" autocomplete="name" maxlength="100">' +
            '<label data-i18n="co.email"></label><input name="email" type="email" autocomplete="email" dir="ltr">' +
            '<label data-i18n="co.phone"></label><input name="phone" type="tel" autocomplete="tel" dir="ltr">' +
            '<p class="co-err" role="alert"></p>' +
            '<div class="co-row"><button type="submit" class="co-btn pay" data-i18n="co.pay"></button>' +
            '<button type="button" class="co-btn no" data-close data-i18n="co.cancel"></button></div></form>';
        document.body.appendChild(d);
        d.addEventListener('click', function (e) { if (e.target === d || e.target.closest('[data-close]')) close(); });
        d.querySelector('form').addEventListener('submit', submit);
        document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
        return d;
    }
    function open(c) {
        ctx = c;
        if (!modal) modal = build();
        I18N.apply(modal);
        modal.querySelector('.co-err').textContent = '';
        modal.hidden = false;
        modal.querySelector('input[name=name]').focus();
    }
    function close() { if (modal) modal.hidden = true; }
    function fail(code) {
        var k = 'co.err.' + code, m = t(k);
        modal.querySelector('.co-err').textContent = (m === k) ? t('co.err.generic') : m;
    }
    function submit(e) {
        e.preventDefault();
        var f = e.target, btn = f.querySelector('.pay');
        var v = { name: f.name.value.trim(), email: f.email.value.trim(), phone: f.phone.value.trim() };
        if (v.name.length < 2) return fail('name');
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email)) return fail('email');
        if (!/^\+?[0-9 ()\-]{7,20}$/.test(v.phone)) return fail('phone');
        btn.disabled = true; f.querySelector('.co-err').textContent = t('co.wait');
        fetch('/api/payments/checkout/', {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': cookie('csrftoken') },
            body: JSON.stringify({ package: ctx.pkg, weeks: +ctx.weeks, name: v.name, email: v.email, phone: v.phone })
        }).then(function (r) { return r.json().catch(function () { return {}; }); })
          .then(function (j) {
              if (j && j.ok && j.payment_url) { window.location.href = j.payment_url; return; }
              btn.disabled = false; fail(j && j.error);
          })
          .catch(function () { btn.disabled = false; fail('generic'); });
    }

    document.addEventListener('click', function (e) {
        var a = e.target.closest('#pdPay'); if (!a) return;
        e.preventDefault();
        open({ pkg: a.getAttribute('data-pkg'), weeks: a.getAttribute('data-weeks') });
    });
})();
