/* =====================================================
   site.js  —  language (AR/EN) + theme (dark/light) + header
   Load FIRST on every page (in <head>, no defer) so the
   right language/theme is set before anything paints.
   Pages add their strings with:
     I18N_DICT.ar.myKey = '...';  I18N_DICT.en.myKey = '...';
   Markup:
     data-i18n="key"                 -> textContent
     data-i18n="key" data-i18n-html  -> innerHTML (for <br>, <em>, svg…)
     data-i18n-attr="placeholder:key;title:key2"
   JS:  I18N.t('key'), I18N.lang, I18N.apply(root), I18N.setLang('en')
        document event 'langchange' fires after every switch.
   ===================================================== */
(function () {
    var KL = 'site-lang', KT = 'site-theme';
    function read(k, d) { try { return localStorage.getItem(k) || d; } catch (e) { return d; } }
    function write(k, v) { try { localStorage.setItem(k, v); } catch (e) { } }

    var D = window.I18N_DICT = window.I18N_DICT || { ar: {}, en: {} };
    var lang = read(KL, 'ar'); if (lang !== 'ar' && lang !== 'en') lang = 'ar';
    var theme = read(KT, 'dark'); if (theme !== 'dark' && theme !== 'light') theme = 'dark';

    var root = document.documentElement;
    function paint() {
        root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr';
        root.setAttribute('data-theme', theme);
        root.setAttribute('data-lang', lang);
    }
    paint();                       // before first paint

    function t(key) {
        var s = (D[lang] || {})[key];
        if (s == null) s = (D.ar || {})[key];
        return s == null ? key : s;
    }

    function apply(scope) {
        scope = scope || document;
        scope.querySelectorAll('[data-i18n]').forEach(function (el) {
            var v = t(el.getAttribute('data-i18n'));
            if (el.hasAttribute('data-i18n-html')) el.innerHTML = v; else el.textContent = v;
        });
        scope.querySelectorAll('[data-i18n-attr]').forEach(function (el) {
            el.getAttribute('data-i18n-attr').split(';').forEach(function (p) {
                var a = p.split(':'); if (a.length === 2) el.setAttribute(a[0].trim(), t(a[1].trim()));
            });
        });
    }

    function setLang(l) {
        lang = l === 'en' ? 'en' : 'ar'; write(KL, lang); paint(); apply();
        document.dispatchEvent(new CustomEvent('langchange', { detail: { lang: lang } }));
    }
    function setTheme(th) {
        theme = th === 'light' ? 'light' : 'dark'; write(KT, theme); paint();
        document.dispatchEvent(new CustomEvent('themechange', { detail: { theme: theme } }));
    }

    window.I18N = {
        t: t, apply: apply, setLang: setLang, setTheme: setTheme,
        get lang() { return lang; }, get theme() { return theme; },
        // Arabic-Indic digits for numbers when the page is Arabic
        num: function (n) {
            n = String(n);
            return lang === 'ar' ? n.replace(/\d/g, function (d) { return '٠١٢٣٤٥٦٧٨٩'[d]; }) : n;
        }
    };

    document.addEventListener('DOMContentLoaded', function () {
        apply();
        document.addEventListener('click', function (e) {
            var b;
            if ((b = e.target.closest('[data-lang-toggle]'))) { setLang(lang === 'ar' ? 'en' : 'ar'); }
            else if ((b = e.target.closest('[data-theme-toggle]'))) { setTheme(theme === 'dark' ? 'light' : 'dark'); }
            else if ((b = e.target.closest('#sb-burger'))) { document.getElementById('header').classList.toggle('open'); }
            else if (e.target.closest('.sb-nav a')) { var h = document.getElementById('header'); if (h) h.classList.remove('open'); }
        });
        document.dispatchEvent(new CustomEvent('langchange', { detail: { lang: lang } }));
    });
})();
