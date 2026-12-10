/* main.js (slimmed): scroll-up button, page loader, testimonials switcher */
(function () {
    var up = document.getElementById('scroll-up');
    if (up) window.addEventListener('scroll', function () {
        up.classList.toggle('show-scroll', window.scrollY >= 350);
    });
    window.addEventListener('load', function () {
        var l = document.querySelector('.loading');
        if (l) { l.classList.add('loader-hidden'); l.addEventListener('transitionend', function () { if (l.parentNode) l.parentNode.removeChild(l); }); }
    });
})();

function showReview(ev) {
    var pics = document.getElementsByClassName('user-pic'), texts = document.getElementsByClassName('user-text');
    var i = Array.prototype.indexOf.call(pics, (ev || window.event).target);
    if (i < 0) return;
    for (var a = 0; a < pics.length; a++) { pics[a].classList.remove('active-pic'); texts[a].classList.remove('active-text'); }
    pics[i].classList.add('active-pic'); texts[i].classList.add('active-text');
}
