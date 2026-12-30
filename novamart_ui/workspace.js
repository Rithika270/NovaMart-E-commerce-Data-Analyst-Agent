export default function ({ parentElement, data, setTriggerValue }) {
  const root = parentElement.querySelector('#nm-preview'),
    q = (s) => root.querySelector(s),
    body = q('#nmbody');
  const { overview, history, saved, pending, greeting } = data;
  const escape = (v) =>
    String(v ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  const paths = {
    info: 'M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9M12 11v5M12 7v1',
    arrow: 'M5 19 19 5M6 5h13v13',
    book: 'M3 4h7l2 2 2-2h7v15h-7l-2 2-2-2H3ZM12 6v15',
    home: 'M3 10 12 3l9 7v11h-7v-7h-4v7H3Z',
    clock: 'M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9M12 7v5l4 2',
    save: 'M5 3h14v18l-7-5-7 5Z',
    plus: 'M12 4v16M4 12h16',
    db: 'M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0',
    trend: 'M2 18l7-7 4 4 8-10M14 5h7v7',
    up: 'M12 21V3M5 10l7-7 7 7',
    box: 'M3 7l9-5 9 5v10l-9 5-9-5ZM3 7l9 5 9-5M12 12v10M7 5l9 5',
    back: 'M4 8h10a7 7 0 0 1 0 14M9 3 4 8l5 5',
    right: 'M3 12h18m-7-7 7 7-7 7',
    menu: 'M3 5h18M3 12h18M3 19h18',
    chat: 'M3 4h18v13H9l-6 4Z',
    down: 'M12 3v13m-5-5 5 5 5-5M4 19v2h16v-2',
  };
  const icon = (k, n = 16) =>
    '<svg aria-hidden="true" width="' +
    n +
    '" height="' +
    n +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="' +
    paths[k] +
    '"/></svg>';
  const logo = (n = 29) =>
    '<svg width="' +
    n +
    '" height="' +
    n +
    '" viewBox="0 0 32 32" fill="none" aria-hidden="true"><path d="M4 28V8L22 25V9M4 21L12 13M17 17L28 4M20 4H28V12" stroke="var(--forest)" stroke-width="3.4" stroke-linecap="square" stroke-linejoin="miter"/><path d="M20 4H28V12M28 4L18 15" stroke="var(--accent)" stroke-width="3.4"/></svg>';
  const btn = (a, t, c = '') => '<button class="' + c + '" data-a="' + a + '">' + t + '</button>';
  const months = overview?.months || [],
    latest = months.at(-1)?.[0];
  const years = [...new Set(months.map((m) => m[0].slice(0, 4)))].reverse();
  let period = [...years, 'All time', ...months.map((m) => m[0])].includes(data.period)
    ? data.period
    : years[0] || 'All time';
  let idx = data.selected,
    tab = '',
    busy = !!pending;
  Object.assign(paths, {
    sales: 'M3 19V5M3 19h18M6 14l5-5 4 3 6-8M16 4h5v5',
    people:
      'M9 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8M2 21v-3a7 5 0 0 1 14 0v3M16 3a4 4 0 0 1 0 8M18 14q4 1 4 5v2',
    box: 'M3 7l9-5 9 5v10l-9 5-9-5ZM3 7l9 5 9-5M12 12v10M7 5l9 5',
  });
  const titles = ['Revenue trends', 'Top products', 'Order volume'];
  const send = (action) => setTriggerValue('action', { ...action, period });
  const chips = () =>
    '<div class="nmrow links">' +
    titles.map((t, i) => btn('ask' + i, icon('arrow', 13) + t)).join('') +
    '</div>';
  const composer = () =>
    '<div class="compose"><textarea aria-label="Ask Nova" placeholder="Ask a question about your store…"></textarea>' +
    btn('submit', 'Ask Nova ' + icon('up', 15), 'primary') +
    '</div><div class="notice" role="alert"></div>';
  const ids = history.map((_, i) => i).reverse();
  // Only month identifiers for locally calculated reports are bookmarked in this tab.
  const storageKey = 'novamart.breakdowns.v1';
  let pins = [];
  try {
    const stored = JSON.parse(sessionStorage.getItem(storageKey) || '[]');
    if (Array.isArray(stored))
      pins = stored.filter((k) => months.some((r, i) => i > 0 && r[0] === k));
  } catch {}
  function storePins() {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(pins));
    } catch {}
  }
  function frame(v, title) {
    q('.shell').classList.remove('open');
    root.scrollIntoView({ block: 'start', behavior: 'instant' });
    const nav = [
      ['home', 'Overview', 'home'],
      ['more', 'Question library', 'book'],
      ['clock', 'History', 'clock'],
      ['save', 'Saved', 'save'],
    ];
    const recent = ids
      .slice(0, 3)
      .map((i) => btn('show' + i, escape(history[i].question), 'past'))
      .join('');
    q('aside').innerHTML =
      '<div class="word nmrow">' +
      logo() +
      'NovaMart</div>' +
      btn('new', icon('plus') + 'New analysis', 'primary') +
      nav.map(([k, t, s]) => btn(k, icon(s) + t, k === v ? 'on' : '')).join('') +
      (recent ? '<div class="recent small">Recent analyses</div>' + recent : '') +
      '<div style="margin-top:auto;padding-top:25px">' +
      btn('db', icon('db') + 'Data sources', v === 'db' ? 'on' : '') +
      '</div>' +
      '<div class="profile nmrow"><span class="avatar">RR</span><div>Rithika Reddy<div class="small">Analyst</div></div></div>';
    q('header').innerHTML =
      btn('menu', icon('menu') + ' NovaMart', 'mobile') +
      btn('home', icon('home', 15) + '<span class="desktop">Store</span>') +
      '<span style="color:#89958a">/</span>' +
      title +
      (latest
        ? btn('db', '<i class="dot"></i> Orders through ' + day(overview.last), 'small push')
        : '<small class="push neg">No data</small>');
    q('header button[data-a=home]').setAttribute('aria-label', 'Store overview');
  }
  const num = (n) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });
  const date = (key, long = false) =>
    new Date(key + '-01T12:00:00').toLocaleDateString('en-US', {
      month: long ? 'long' : 'short',
      year: long ? 'numeric' : '2-digit',
    });
  const shortMonth = (key) => date(key).replace(' ', ' ’');
  const day = (key) =>
    new Date(key + 'T12:00:00').toLocaleDateString('en-GB', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  const refreshed = () =>
    new Date(overview.refreshed).toLocaleString('en-GB', {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
  const usd = (v) => v.toLocaleString('en-US', { style: 'currency', currency: 'USD' });
  const amount = (v) => (v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M' : usd(v));
  const change = (v, old) => (old > 0 ? (v / old - 1) * 100 : null);
  const pct = (v) => (v === null ? 'No comparison' : (v > 0 ? '+' : '') + v.toFixed(1) + '%');
  const previous = (key) => {
    const d = new Date(key + '-01T00:00:00Z');
    d.setUTCMonth(d.getUTCMonth() - 1);
    return months.find((m) => m[0] === d.toISOString().slice(0, 7));
  };
  let series = [],
    current,
    prior,
    monthly;
  function selectPoint(i) {
    const row = series[i],
      before = previous(row[0]);
    root.querySelectorAll('.spots button').forEach((el, k) => {
      el.classList.toggle('chosen', i === k);
      el.setAttribute('aria-pressed', String(i === k));
    });
    q('.readout').textContent =
      date(row[0], true) +
      ' · ' +
      usd(row[1]) +
      (before?.[1] ? ' · ' + pct(change(row[1], before[1])) + ' vs ' + shortMonth(before[0]) : '');
  }
  function chart() {
    const max = Math.max(1, Math.ceil(Math.max(...series.map((m) => m[1])) / 1e6) * 1e6);
    const y = (r) => (r[1] * 100) / max;
    const points = series.map((r, i) => [((i + 0.5) * 100) / series.length, 100 - y(r)]);
    const grid = [0, 0.5, 1]
      .map(
        (t) =>
          '<div class="gridline" style="bottom:' +
          t * 100 +
          '%"><span>$' +
          num((t * max) / 1e6) +
          'M</span></div>',
      )
      .join('');
    const line = points.map((a) => a.join(',')).join(' ');
    const graph =
      '<svg aria-hidden="true" width="100%" height="100%" style="position:absolute;inset:0" viewBox="0 0 100 100" preserveAspectRatio="none"><defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="var(--forest)" stop-opacity=".15"/><stop offset="1" stop-color="var(--forest)" stop-opacity="0"/></linearGradient></defs><polygon fill="url(#shade)" points="' +
      points[0][0] +
      ',100 ' +
      line +
      ' ' +
      points.at(-1)[0] +
      ',100"/><polyline points="' +
      line +
      '" fill="none" stroke="var(--forest)" stroke-width="2.2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>';
    const spots = series
      .map(
        (r, i) =>
          '<button style="width:' +
          100 / series.length +
          '%;--point:' +
          y(r) +
          '%" data-a="point' +
          i +
          '" aria-label="' +
          date(r[0], true) +
          ' ' +
          usd(r[1]) +
          '"></button>',
      )
      .join('');
    const ticks = series.length === 12 ? 12 : Math.min(5, series.length);
    const axis = Array.from({ length: ticks }, (_, j) => {
      const i = Math.round((j * (series.length - 1)) / Math.max(1, ticks - 1));
      return (
        '<span style="left:' +
        points[i][0] +
        '%">' +
        (period === 'All time' ? shortMonth(series[i][0]) : date(series[i][0]).slice(0, 3)) +
        '</span>'
      );
    }).join('');
    return (
      '<div class="chart">' +
      grid +
      graph +
      '<div class="spots">' +
      spots +
      '</div></div><div class="months ' +
      (ticks === 12 ? 'full' : 'sparse') +
      '">' +
      axis +
      '</div><div class="readout" aria-live="polite"></div>'
    );
  }
  const monthName = (key) =>
    new Date(key + '-01T12:00:00').toLocaleDateString('en-US', { month: 'long' });
  const compact = (v) =>
    Math.abs(v) >= 1e6
      ? amount(Math.abs(v))
      : Math.abs(v) >= 1000
        ? '$' + num(Math.round(Math.abs(v) / 1000)) + 'K'
        : usd(Math.abs(v));
  function comparison(row, before) {
    const delta = row[1] - before[1],
      orders = row[2] - before[2];
    const volume = (orders * before[1]) / before[2],
      rate = delta - volume;
    const month = monthName(row[0]),
      last = monthName(before[0]);
    const volumeLabel = orders > 0 ? 'More orders' : orders < 0 ? 'Fewer orders' : 'Order volume';
    const rateLabel =
      rate > 0
        ? 'Higher revenue per order'
        : rate < 0
          ? 'Lower revenue per order'
          : 'Revenue per order';
    const byVolume = Math.abs(volume) >= Math.abs(rate);
    const share = delta ? Math.abs((byVolume ? volume : rate) / delta) : 0;
    const direction = delta > 0 ? 'growth' : 'decline';
    const driver = byVolume ? volumeLabel : rateLabel;
    const offset = volume * rate < 0;
    let title = month + '’s revenue was unchanged.';
    if (delta)
      title = offset
        ? driver + ' drove ' + month + '’s revenue ' + direction + '.'
        : driver +
          ' accounted for ' +
          (share < 1 && share > 0.995 ? 'nearly 100' : Math.round(share * 100)) +
          '% of ' +
          month +
          '’s revenue ' +
          direction +
          '.';
    const orderText = orders
      ? 'Customers placed ' +
        num(Math.abs(orders)) +
        (orders > 0 ? ' more' : ' fewer') +
        ' orders than in ' +
        last +
        '.'
      : 'Customers placed the same number of orders as in ' + last + '.';
    const volumeText = orders
      ? ' At ' +
        last +
        '’s average rate, that ' +
        (volume > 0 ? 'added ' : 'reduced revenue by ') +
        compact(volume) +
        '.'
      : '';
    const rateText =
      Math.abs(rate) < 0.005
        ? ' Revenue per order was unchanged.'
        : ' ' +
          rateLabel +
          (rate > 0 ? (volume > 0 ? ' added another ' : ' added ') : ' reduced revenue by ') +
          compact(rate) +
          '.';
    return { title, text: orderText + volumeText + rateText, volume, rate, volumeLabel, rateLabel };
  }
  function insight() {
    if (!prior?.[1])
      return '<p>No previous month with completed revenue is available for comparison.</p>';
    const c = comparison(current, prior);
    return (
      '<div class="story">' +
      logo(24) +
      '<div><h3>' +
      c.title +
      '</h3><p>' +
      c.text +
      '</p>' +
      btn('breakdown', 'See the breakdown ' + icon('right')) +
      '</div></div>'
    );
  }
  let viewedMonth;
  function breakdown(key) {
    const row = months.find((r) => r[0] === key),
      before = previous(key);
    if (!row || !before?.[1]) {
      home();
      return;
    }
    viewedMonth = key;
    frame('report', 'Revenue breakdown');
    const c = comparison(row, before);
    const values = (r) => [r[1], r[2], r[1] / r[2], r[3], r[4]];
    const a = values(before),
      z = values(row);
    const fmt = (v, i) => (i === 0 || i === 2 ? usd(v) : num(v));
    const rows = ['Revenue', 'Orders', 'Revenue per order', 'Buyers', 'SKUs ordered']
      .map(
        (label, i) =>
          '<tr><td>' +
          label +
          '</td><td>' +
          fmt(a[i], i) +
          '</td><td>' +
          fmt(z[i], i) +
          '</td><td>' +
          pct(change(z[i], a[i])) +
          '</td></tr>',
      )
      .join('');
    const total = Math.abs(c.volume) + Math.abs(c.rate);
    const bar =
      total && c.volume * c.rate >= 0
        ? '<div class="parts" aria-hidden="true"><span style="width:' +
          (100 * Math.abs(c.volume)) / total +
          '%"></span></div>'
        : '';
    const split =
      '<div class="explain"><div><b>' +
      c.volumeLabel +
      '</b><b>' +
      usd(c.volume) +
      '</b></div>' +
      bar +
      '<div><span>' +
      c.rateLabel +
      '</span><span>' +
      usd(c.rate) +
      '</span></div></div>';
    body.innerHTML =
      '<div class="toolbar nmrow">' +
      btn('return', '← Overview') +
      btn('pin', icon('save') + (pins.includes(key) ? 'Saved' : 'Save'), 'outline push') +
      '</div><h1>' +
      date(key, true) +
      '</h1><p class="lede">Compared with ' +
      date(before[0], true) +
      '</p>' +
      '<div class="article"><h2>' +
      c.title +
      '</h2><p>' +
      c.text +
      '</p>' +
      split +
      '</div>' +
      '<div class="scroll"><table><thead><tr><th>Metric</th><th>' +
      shortMonth(before[0]) +
      '</th><th>' +
      shortMonth(key) +
      '</th><th>Change</th></tr></thead><tbody>' +
      rows +
      '</tbody></table></div>' +
      '<div class="foot nmrow">' +
      btn('db', icon('info') + 'How these metrics are calculated') +
      '</div><div class="group"><h2>Related questions</h2>' +
      [1, 3]
        .map((i) => btn('related' + i, questionText(i, key) + icon('right'), 'entry'))
        .join('') +
      '</div>';
  }
  function questionText(i, key) {
    const y = key?.slice(0, 4),
      m = key && monthName(key),
      prev = key && previous(key);
    const pair = prev ? m + ' than in ' + monthName(prev[0]) : 'the last two available months';
    return [
      key
        ? 'What drove ' +
          m +
          '’s revenue ' +
          (prev && months.find((r) => r[0] === key)[1] > prev[1] ? 'growth' : 'change') +
          '?'
        : 'How did revenue change last month?',
      'How did monthly revenue change in ' + (y || 'the latest available year') + '?',
      'How many customers bought from us in ' + (y || 'the latest available year') + '?',
      prev
        ? 'How many ' +
          (months.find((r) => r[0] === key)[3] >= prev[3] ? 'more' : 'fewer') +
          ' people ordered in ' +
          pair +
          '?'
        : 'How many people ordered in each of the last two available months?',
      'Which five products earned the most in ' + (y || 'the latest available year') + '?',
      'How many orders did we receive in ' + (y || 'the latest available year') + '?',
      prev
        ? 'Did customers order a wider range of products in ' + m + '?'
        : 'How did the number of products ordered change?',
    ][i];
  }
  function runQuestion(i, key) {
    const prev = key && previous(key);
    const context = prev
      ? ' Compare ' + date(key, true) + ' with ' + date(prev[0], true) + '.'
      : '';
    const spec = [
      ' Sum completed payments by order date. Count all distinct orders across all statuses and compare revenue per order.',
      ' Use completed payments by order date.',
      ' Count distinct customers with orders.',
      ' Count distinct buyers in each month.',
      '',
      ' Include all order statuses.',
      ' Compare distinct product IDs ordered.',
    ];
    const question = questionText(i, key);
    ask(question, question + ([0, 3, 6].includes(i) ? context : '') + spec[i]);
  }
  const groups = [
    [
      'Sales & revenue',
      'sales',
      [0, 1],
      [
        'What is the total revenue?',
        'Average order value',
        'Revenue by region, top to bottom',
        'Compare revenue across all departments with order counts',
        'Revenue distribution by payment method and region',
      ],
    ],
    [
      'Customer analytics',
      'people',
      [2, 3],
      [
        'How many active customers?',
        'Customer retention rate',
        'Top 10 customers by lifetime value with order frequency',
      ],
    ],
    [
      'Products & operations',
      'box',
      [4, 5, 6],
      [
        'Top 5 products by revenue',
        'Most popular product category',
        'Which region had the highest return rate?',
      ],
    ],
  ];
  const extras = groups.flatMap((g) => g[3]);
  function libraryMonth() {
    if (period === 'All time') return latest;
    return months.filter(([key]) => key.startsWith(period)).at(-1)?.[0];
  }
  function library() {
    frame('more', 'Question library');
    body.innerHTML =
      '<h1>Question library</h1><p class="lede">Choose a business question to review the numbers behind it.</p>' +
      groups
        .map(
          ([name, symbol, items]) =>
            '<div class="group"><h2>' +
            icon(symbol, 18) +
            name +
            '</h2>' +
            items
              .map((i) => btn('topic' + i, questionText(i, libraryMonth()) + icon('right'), 'entry'))
              .join('') +
            '</div>',
        )
        .join('') +
      '<div class="foot nmrow">' +
      btn('db', latest ? 'Data through ' + date(latest, true) : 'Data sources') +
      btn('new', 'Ask your own question ' + icon('right')) +
      '</div>' +
      '<details><summary>More questions</summary>' +
      groups
        .map(
          ([name, , , items]) =>
            '<h3>' +
            name +
            '</h3>' +
            items.map((t) => btn('extra' + extras.indexOf(t), t + icon('right'), 'entry')).join(''),
        )
        .join('') +
      '</details>';
  }
  function dashboard() {
    if (!months.length) {
      q('.lede').textContent = 'No order data available.';
      return;
    }
    monthly = period.includes('-');
    series = months.filter((m) => period === 'All time' || m[0].startsWith(period.slice(0, 4)));
    current = monthly ? series.find((r) => r[0] === period) : series.at(-1);
    prior = previous(current[0]);
    const totals = monthly
      ? current.slice(1)
      : [1, 2].map((i) => series.reduce((a, r) => a + r[i], 0)).concat(overview.years[period]);
    const peak = series.reduce((a, r) => (r[1] > a[1] ? r : a));
    const label = date(current[0], true);
    const m = monthName(current[0]);
    const diff = prior && change(current[1], prior[1]);
    const movement =
      diff == null
        ? ''
        : diff === 0
          ? ', unchanged from ' + monthName(prior[0])
          : ', ' +
            (diff > 0 ? 'up ' : 'down ') +
            Math.abs(diff).toFixed(1) +
            '% from ' +
            monthName(prior[0]);
    const intro =
      peak === current
        ? m +
          ' was your best month ' +
          (period === 'All time' ? 'on record' : 'of ' + current[0].slice(0, 4)) +
          '. Revenue reached '
        : label + ' revenue was ';
    q('.lede').innerHTML =
      intro + '<b style="color:var(--forest)">' + amount(current[1]) + '</b>' + movement + '.';
    q('textarea').placeholder =
      diff == null
        ? 'How much revenue did we earn in ' + label + '?'
        : 'What drove ' +
          m +
          '’s revenue ' +
          (diff > 0 ? 'growth' : diff < 0 ? 'decline' : 'trend') +
          '?';
    const options =
      ['All time', ...years]
        .map((y) => '<option ' + (y === period ? 'selected' : '') + '>' + y + '</option>')
        .join('') +
      '<optgroup label="By month">' +
      months
        .slice()
        .reverse()
        .map(
          (r) =>
            '<option value="' +
            r[0] +
            '" ' +
            (period === r[0] ? 'selected' : '') +
            '>' +
            date(r[0], true) +
            '</option>',
        )
        .join('') +
      '</optgroup>';
    const side = ['Orders', 'Customers', 'Products']
      .map((title, i) =>
        btn(
          'db',
          '<span class="title">' +
            title +
            '</span><b>' +
            num(totals[i + 1]) +
            '</b><span class="small">' +
            (monthly && prior
              ? pct(change(current[i + 2], prior[i + 2])) + ' vs ' + shortMonth(prior[0])
              : ['All statuses', 'Distinct buyers', 'Distinct SKUs ordered'][i]) +
            '</span>',
        ),
      )
      .join('');
    q('#dashboard').innerHTML =
      '<div class="section nmrow"><h2>Store performance</h2><select class="push" aria-label="Reporting period">' +
      options +
      '</select></div><div class="metrics"><div><div class="nmrow">' +
      btn('db', 'Revenue ' + icon('info', 13), 'title') +
      '<span class="small push">' +
      (monthly ? label : shortMonth(series[0][0]) + ' – ' + shortMonth(series.at(-1)[0])) +
      '</span></div><div class="amount" title="' +
      usd(totals[0]) +
      '">' +
      amount(totals[0]) +
      '</div><div class="small">Completed payments by order month' +
      (monthly ? ' · ' + period.slice(0, 4) + ' in context' : '') +
      '</div>' +
      chart() +
      '</div><div class="side">' +
      side +
      '</div></div>' +
      insight() +
      '<div class="foot nmrow">' +
      btn('db', icon('info', 13) + 'Metric definitions & sources') +
      '<span>Dashboard refreshed ' +
      refreshed() +
      ' local time</span></div>';
    selectPoint(series.indexOf(current));
  }
  function home() {
    frame('home', 'Overview');
    body.innerHTML =
      '<div class="hero"><h1>' +
      greeting +
      ', Rithika.</h1><p class="lede"></p></div>' +
      composer() +
      chips() +
      '<div id="dashboard"></div>';
    dashboard();
  }
  function sources() {
    frame('db', 'Data sources');
    const notes = [
      [
        'Revenue',
        'Completed payment amounts grouped by order date. Failed, pending and refunded payments are excluded. Refunds are not subtracted separately.',
      ],
      ['Orders', 'All orders placed during the period, including returns and cancellations.'],
      [
        'Customers and products',
        'Distinct customer IDs on orders and distinct product IDs in order items within the selected period. These counts can differ from total registrations and catalog size.',
      ],
      [
        'Comparisons',
        'Monthly percentages compare with the preceding calendar month. Revenue per order divides completed revenue by all orders. The breakdown values changes in order volume at the previous month’s revenue per order, then attributes the remainder to the change in rate. This is an arithmetic comparison, not a causal claim. The chart marker shows a monthly reading without changing your reporting filter.',
      ],
      [
        'Refresh and coverage',
        'The dashboard reads PostgreSQL on load and reuses a snapshot for up to five minutes. The refresh time shows when this snapshot was read, not the last source update. Boundary months can be partial.',
      ],
    ];
    body.innerHTML =
      '<div class="hero"><h1>Data sources</h1><p>NovaMart · PostgreSQL · Read-only access</p></div>' +
      btn('return', 'Back to overview', 'outline') +
      (latest
        ? '<div class="section"><h2>Order coverage</h2></div><p>' +
          day(overview.first) +
          ' – ' +
          day(overview.last) +
          '<br>Dashboard refreshed ' +
          refreshed() +
          ' local time</p>'
        : '') +
      '<div class="section"><h2>Metric definitions</h2></div>' +
      notes
        .map(
          ([t, d], i) =>
            '<details class="definition" ' +
            (!i ? 'open' : '') +
            '><summary>' +
            t +
            '</summary><p>' +
            d +
            '</p></details>',
        )
        .join('') +
      '<div class="section"><h2>Database tables</h2></div>' +
      (overview
        ? overview.tables
            .map(
              ([name, count, cols]) =>
                '<details class="definition"><summary>' +
                escape(name) +
                ' · ' +
                num(count) +
                ' rows</summary><pre>' +
                escape(cols.join(', ')) +
                '</pre></details>',
            )
            .join('')
        : 'Database unavailable.');
  }
  root.onchange = (e) => {
    if (e.target.tagName === 'SELECT') {
      period = e.target.value;
      dashboard();
    }
  };

  function loading(question) {
    const stages = ['initialize', 'generate_sql', 'validate_and_execute', 'interpret'];
    const labels = [
      'Reading the database schema',
      'Writing SQL',
      'Validating and running the query',
      'Interpreting results',
    ];
    const current = data.stage === 'retry' ? 1 : Math.max(0, stages.indexOf(data.stage));
    if (data.stage === 'retry') labels[1] = 'Reviewing the query before retrying';
    const steps = labels
      .map(
        (text, j) =>
          '<p style="margin-top:14px;color:' +
          (j === current ? 'var(--g)' : 'var(--sub)') +
          '">' +
          (j < current ? '✓ ' : j === current ? '◉ ' : '○ ') +
          text +
          '</p>',
      )
      .join('');
    frame('report', 'Analysis');
    body.innerHTML =
      '<div class="hero"><h2>' +
      escape(question) +
      '</h2></div><div class="box"><h3 class="nmrow"><span class="pulse">' +
      logo() +
      '</span> Nova is working</h3>' +
      steps +
      '</div>';
    root.querySelectorAll('button').forEach((b) => (b.disabled = true));
  }
  function ask(question, agentQuestion = question) {
    if (!question.trim()) {
      q('[role=alert]').textContent = 'Enter a question or choose a suggestion.';
      q('textarea').focus();
      return;
    }
    busy = true;
    loading(question);
    send({ question, agentQuestion });
  }
  function report(i) {
    idx = i;
    const r = history[i];
    frame('report', 'Analysis');
    const rows = r.rows || [],
      cols = r.columns || [];
    const valueIndex = cols.findLastIndex(
      (_, j) =>
        rows.some((row) => typeof row[j] === 'number') &&
        rows.every((row) => row[j] == null || typeof row[j] === 'number'),
    );
    const chart =
      valueIndex >= 0 &&
      cols.length >= 2 &&
      rows.length > 1 &&
      rows.every((row) => row[valueIndex] >= 0 && row[valueIndex] != null);
    const tabs = [
      ...(chart ? ['Chart'] : []),
      ...(cols.length ? ['Table'] : []),
      ...(r.sql ? ['SQL'] : []),
    ];
    const answer = escape(r.answer)
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*([^*\n]+)\*/g, '<em>$1</em>')
      .replace(/^---+ *$/gm, '')
      .replace(/^#{1,5} +(.+)$/gm, '<h2>$1</h2>')
      .replace(/^<strong>([^<]+:)<\/strong> *$/gm, '<h2>$1</h2>')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\n{3,}/g, '\n\n')
      .replace(/<\/h2>\n+/g, '</h2>')
      .replace(/\n+<h2>/g, '<h2>');
    body.innerHTML =
      '<div class="nmrow" style="padding-top:22px;overflow-wrap:anywhere"><span class="avatar">RR</span><b>' +
      escape(r.question) +
      '</b></div><div class="box report"><div class="nmrow" style="flex-wrap:wrap">' +
      logo() +
      '<b>Nova</b><small>' +
      (r.success ? 'Answered' : 'Failed') +
      ' · ' +
      escape(r.elapsed) +
      's' +
      (r.retry_count ? ' · Retries: ' + escape(r.retry_count) : '') +
      '</small>' +
      btn('bookmark', icon('save', 14) + (saved.includes(i) ? 'Saved' : 'Save'), 'outline push') +
      '</div><div class="answer">' +
      answer +
      '</div>' +
      (tabs.length
        ? '<div class="tabs nmrow">' +
          tabs.map((t) => btn(t, t)).join('') +
          (cols.length ? btn('csv', icon('down', 14) + 'CSV', 'push') : '') +
          '</div><div class="scroll" id="nmresult"></div>'
        : '') +
      '</div><h3>Related questions</h3>' +
      chips() +
      composer();
    if (tabs.length) result(tabs[0], valueIndex);
  }
  function result(t, valueIndex) {
    const { rows, columns, sql } = history[idx];
    tab = t;
    q('.tabs')
      .querySelectorAll('button')
      .forEach((b) => b.setAttribute('aria-pressed', b.dataset.a === t));
    const el = q('#nmresult');
    if (t === 'SQL') {
      el.innerHTML = '<pre>' + escape(sql) + '</pre>';
      return;
    }
    if (t === 'Table') {
      el.innerHTML =
        '<table><thead><tr>' +
        columns.map((c) => '<th>' + escape(c) + '</th>').join('') +
        '</tr></thead><tbody>' +
        rows
          .map(
            (row) =>
              '<tr>' + row.map((v) => '<td>' + escape(v ?? '—') + '</td>').join('') + '</tr>',
          )
          .join('') +
        '</tbody></table>';
      return;
    }
    const j =
      valueIndex ??
      columns.findLastIndex(
        (_, k) =>
          rows.some((row) => typeof row[k] === 'number') &&
          rows.every((row) => row[k] == null || typeof row[k] === 'number'),
      );
    const max = Math.max(...rows.map((row) => row[j])) || 1;
    el.innerHTML =
      '<small>' +
      escape(columns[j]) +
      (rows.length > 30 ? ' · First 30 rows' : '') +
      '</small>' +
      rows
        .slice(0, 30)
        .map(
          (row) =>
            '<div class="item">' +
            escape(row.filter((_, k) => k !== j).join(' · ')) +
            '<div class="bar" style="width:' +
            (100 * row[j]) / max +
            '%"></div>' +
            num(row[j]) +
            '</div>',
        )
        .join('');
  }
  function csv() {
    const { columns, rows } = history[idx];
    const cell = (v) =>
      '"' +
      (typeof v === 'string' && /^[\s]*[=+@-]/.test(v) ? "'" : '') +
      String(v ?? '').replaceAll('"', '""') +
      '"';
    const file = [columns, ...rows].map((row) => row.map(cell).join(',')).join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([file], { type: 'text/csv;charset=utf-8' }));
    a.download = 'NovaMart-analysis.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  root.onclick = (e) => {
    const a = e.target.closest('button')?.dataset.a;
    if (!a || busy) return;
    const i = Number(a.replace(/\D/g, ''));
    if (a === 'menu') q('.shell').classList.add('open');
    if (a === 'home' || a === 'new') {
      home();
      if (a === 'new') q('textarea').focus();
    }
    if (a === 'submit') ask(q('textarea').value);
    if (a.startsWith('ask'))
      ask(
        titles[i],
        [
          'Monthly revenue trend from completed payments by order date',
          'Top 5 products by revenue',
          'How many orders did we receive across all statuses',
        ][i] +
          (period === 'All time'
            ? ''
            : ' in ' + (period.includes('-') ? date(period, true) : period)),
      );
    if (a.startsWith('extra')) ask(extras[i]);
    if (a.startsWith('show')) report(i);
    if (['Chart', 'Table', 'SQL'].includes(a)) result(a);
    if (a === 'csv') csv();
    if (a === 'bookmark') {
      e.target.closest('button').disabled = true;
      send({ save: idx });
    }
    if (a === 'save' || a === 'clock') {
      const list = a === 'save' ? ids.filter((id) => saved.includes(id)) : ids,
        title = a === 'save' ? 'Saved' : 'History';
      frame(a, title);
      const bookmarks =
        a === 'save'
          ? pins
              .map((key, i) =>
                btn('pinned' + i, date(key, true) + ' revenue breakdown' + icon('right'), 'entry'),
              )
              .join('')
          : '';
      const entries = list
        .map((k) => btn('show' + k, escape(history[k].question) + icon('right'), 'entry'))
        .join('');
      body.innerHTML =
        '<h1>' +
        title +
        '</h1><p class="lede">Current session</p>' +
        (bookmarks + entries || '<p>No analyses here yet.</p>') +
        (a === 'clock' && (ids.length || pins.length)
          ? btn('clear', 'Clear history', 'outline')
          : '') +
        '<div class="toolbar">' +
        btn('more', 'Browse the question library ' + icon('right')) +
        '</div>';
    }
    if (a === 'clear' && confirm('Clear all analyses, including saved items, in this session?')) {
      pins = [];
      storePins();
      send({ clear: true });
    }
    if (a === 'more') library();
    if (a === 'db') sources();
    if (a === 'breakdown') breakdown(current[0]);
    if (a === 'pin') {
      pins = pins.includes(viewedMonth)
        ? pins.filter((k) => k !== viewedMonth)
        : [viewedMonth, ...pins];
      storePins();
      breakdown(viewedMonth);
    }
    if (a.startsWith('pinned')) breakdown(pins[i]);
    if (a.startsWith('related')) runQuestion(i, viewedMonth);
    if (a.startsWith('topic')) runQuestion(i, libraryMonth());
    if (a.startsWith('point')) selectPoint(i);
    if (a === 'return') home();
  };
  root.onkeydown = (e) => {
    if (e.target.tagName === 'TEXTAREA' && e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      q('[data-a=submit]').click();
    }
  };
  if (pending) loading(pending);
  else if (history[idx]) report(idx);
  else home();
}
