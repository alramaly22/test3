(function () {
    if (!window.Chart) return;
    var J = function (id) { return JSON.parse(document.getElementById(id).textContent); };
    var S = J('d-series'), DEV = J('d-devices'), ST = J('d-status');
    var css = function (v) { return getComputedStyle(document.documentElement).getPropertyValue(v).trim(); };
    var charts = [];
    function make() {
        charts.forEach(function (c) { c.destroy(); }); charts = [];
        var text = css('--muted'), line = css('--line'), acc = css('--accent'), vio = css('--violet'), up = css('--up'), warn = css('--warn'), down = css('--down');
        Chart.defaults.font.family = "'Cairo', sans-serif";
        Chart.defaults.color = text;
        var grid = { color: line, drawBorder: false };
        var base = { responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false }, plugins: { legend: { labels: { usePointStyle: true, boxWidth: 8 } } } };

        charts.push(new Chart('cVisits', { type: 'line', data: { labels: S.labels, datasets: [
            { label: 'زوّار', data: S.visitors, borderColor: acc, backgroundColor: acc + '22', fill: true, tension: .35, pointRadius: S.labels.length > 40 ? 0 : 3 },
            { label: 'مشاهدات', data: S.pageviews, borderColor: vio, backgroundColor: 'transparent', tension: .35, borderDash: [5, 4], pointRadius: 0 }
        ] }, options: Object.assign({}, base, { scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 10 } }, y: { beginAtZero: true, grid: grid, ticks: { precision: 0 } } } }) }));

        var pal = [up, acc, warn, vio];
        var rev = S.revenue.length ? S.revenue : [{ currency: 'EGP', data: S.labels.map(function () { return 0; }) }];
        charts.push(new Chart('cRevenue', { type: 'bar', data: { labels: S.labels, datasets: rev.map(function (r, i) { return { label: r.currency, data: r.data, backgroundColor: pal[i % 4], borderRadius: 6, maxBarThickness: 28 }; }) },
            options: Object.assign({}, base, { scales: { x: { stacked: true, grid: { display: false }, ticks: { maxTicksLimit: 8 } }, y: { stacked: true, beginAtZero: true, grid: grid } } }) }));

        var donut = function (id, labels, data, colors) {
            charts.push(new Chart(id, { type: 'doughnut', data: { labels: labels, datasets: [{ data: data, backgroundColor: colors, borderColor: css('--surface'), borderWidth: 3 }] },
                options: { responsive: true, maintainAspectRatio: false, cutout: '66%', plugins: { legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 8 } } } } }));
        };
        var sc = { PAID: up, PENDING: warn, FAILED: down, CANCELLED: text };
        donut('cStatus', ST.map(function (x) { return x.label; }), ST.map(function (x) { return x.count; }), ST.map(function (x) { return sc[x.key]; }));
        donut('cDevices', DEV.map(function (x) { return x.label; }), DEV.map(function (x) { return x.visitors; }), [acc, vio, warn, text, down]);
    }
    make();
    document.addEventListener('themechange', make);
})();
