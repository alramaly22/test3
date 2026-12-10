(function () {
    var root = document.documentElement;
    var b = document.getElementById('themeBtn');
    if (b) b.addEventListener('click', function () {
        var t = root.dataset.theme === 'light' ? 'dark' : 'light';
        root.dataset.theme = t;
        try { localStorage.setItem('dash-theme', t); } catch (e) { }
        document.dispatchEvent(new Event('themechange'));
    });
    var burger = document.getElementById('burger'), side = document.getElementById('side');
    if (burger) burger.addEventListener('click', function () { side.classList.toggle('open'); });
    document.addEventListener('click', function (e) { if (side && side.classList.contains('open') && !e.target.closest('#side,#burger')) side.classList.remove('open'); });
})();
