/* Power BI time intelligence generator. Everything runs in the browser. By Eric Sabaté Muga. */
{
  const $ = s => document.querySelector(s), ES = document.documentElement.lang === 'es', L = (en, es) => ES ? es : en, hit = (n, d) => { try { window.umami && umami.track(n, d) } catch { } };
  /* ---------- what can be asked: key, names (en, es, pt), what it means (en, es), needs, format ---------- */
  const A = [
    ['mtd', ['MTD', 'acumulado del mes', 'acumulado do mês'], 'From the first day of the month to the last day shown.', 'Desde el día 1 del mes hasta el último día que se ve.'],
    ['qtd', ['QTD', 'acumulado del trimestre', 'acumulado do trimestre'], 'From the first day of the quarter to the last day shown.', 'Desde el primer día del trimestre hasta el último día que se ve.'],
    ['ytd', ['YTD', 'acumulado del año', 'acumulado do ano'], 'From the first day of the year to the last day shown.', 'Desde el primer día del año hasta el último día que se ve.'],
    ['run', ['running total', 'acumulado total', 'acumulado total'], 'Everything since the first day there is data.', 'Todo desde el primer día con datos.'],
    ['ly', ['LY', 'año anterior', 'ano anterior'], 'The same days, one year before.', 'Los mismos días, un año antes.'],
    ['dly', ['vs LY', 'diferencia con año anterior', 'diferença com ano anterior'], 'How much more or less than the same days of last year.', 'Cuánto más o menos que los mismos días del año pasado.', ['', 'ly']],
    ['ply', ['vs LY %', '% sobre año anterior', '% sobre ano anterior'], 'Growth over the same days of last year.', 'Crecimiento sobre los mismos días del año pasado.', ['', 'ly'], 1],
    ['yly', ['YTD LY', 'acumulado del año anterior', 'acumulado do ano anterior'], 'Last year, from its first day to the same day.', 'El año pasado, desde su primer día hasta el mismo día.'],
    ['pyly', ['YTD vs LY %', '% acumulado sobre año anterior', '% acumulado sobre ano anterior'], 'Growth of the year so far over the same stretch of last year.', 'Crecimiento de lo que va de año sobre el mismo tramo del año pasado.', ['ytd', 'yly'], 1],
    ['wly', ['same weekdays LY', 'mismos días de la semana, año anterior', 'mesmos dias da semana, ano anterior'], 'The same days 364 days before, so that Mondays meet Mondays.', 'Los mismos días 364 días antes: los lunes se comparan con lunes.'],
    ['pm', ['PM', 'mes anterior', 'mês anterior'], 'The same days, one month before.', 'Los mismos días, un mes antes.'],
    ['ppm', ['vs PM %', '% sobre mes anterior', '% sobre mês anterior'], 'Growth over the same days of last month.', 'Crecimiento sobre los mismos días del mes pasado.', ['', 'pm'], 1],
    ['r12', ['last 12 months', 'últimos 12 meses', 'últimos 12 meses'], 'The twelve months that end on the last day shown. It has no season.', 'Los doce meses que acaban en el último día que se ve. Quita el efecto de la temporada.'],
    ['a3', ['3-month average', 'media de 3 meses', 'média de 3 meses'], 'The last three months, divided by three. It smooths the line.', 'Los tres últimos meses, entre tres. Suaviza la línea.']
  ], K = Object.fromEntries(A.map(a => [a[0], a])), ALL = A.map(a => a[0]);
  const GROUPS = [[L('So far', 'Lo que llevamos'), ['mtd', 'qtd', 'ytd', 'run']], [L('Against last year', 'Contra el año pasado'), ['ly', 'dly', 'ply', 'yly', 'pyly', 'wly']], [L('Against last month', 'Contra el mes pasado'), ['pm', 'ppm']], [L('Without the season', 'Sin la temporada'), ['r12', 'a3']]];
  const LG = { en: 0, es: 1, pt: 2 }, FM = { n: '#,0', d: '#,0.00', e: '#,0 €', u: '$#,0' }, PC = '+0.0%;-0.0%;0.0%';
  const name = (o, m, k) => k ? `${m} ${K[k][1][LG[o.names]]}` : m;

  /* ---------- the DAX of each one ---------- */
  const T = c => /^[A-Za-z]\w*$/.test(c.t) ? c.t : `'${c.t.replace(/'/g, "''")}'`, C = c => `'${c.t.replace(/'/g, "''")}'[${c.c}]`;
  // returns the variables it needs and the final expression
  const base = (o, k, M) => {
    const D = C(o.date), cut = !!o.fact, f = o.fiscal, V = [], v = (n, e) => { V.push([n, e]); return n };
    if (cut) v('LastDay', `CALCULATE ( MAX ( ${C(o.fact)} ), REMOVEFILTERS () )`);
    const upto = t => cut ? `FILTER ( ${t}, ${D} <= LastDay )` : t, days = cut ? upto(`VALUES ( ${D} )`) : D, end = () => v('EndDay', cut ? `MIN ( MAX ( ${D} ), LastDay )` : `MAX ( ${D} )`), guard = e => cut ? `IF ( MIN ( ${D} ) <= LastDay, ${e} )` : e, calc = p => `CALCULATE ( ${M}, ${p} )`;
    const year = () => { end(); v('StartDay', `DATE ( YEAR ( EndDay ) - IF ( MONTH ( EndDay ) < ${f}, 1, 0 ), ${f}, 1 )`); return `DATESBETWEEN ( ${D}, StartDay, EndDay )` };
    let e;
    if (k === 'mtd') e = calc(`DATESMTD ( ${days} )`);
    if (k === 'qtd') { if ((f - 1) % 3 === 0) e = calc(`DATESQTD ( ${days} )`); else { end(); v('StartDay', `EOMONTH ( EndDay, - 1 - MOD ( MONTH ( EndDay ) + ${12 - f}, 3 ) ) + 1`); e = guard(calc(`DATESBETWEEN ( ${D}, StartDay, EndDay )`)) } }
    if (k === 'ytd') e = guard(calc(f === 1 ? `DATESYTD ( ${D} )` : year()));
    if (k === 'run') { end(); e = guard(calc(`DATESBETWEEN ( ${D}, BLANK (), EndDay )`)) }
    if (k === 'ly') e = calc(`SAMEPERIODLASTYEAR ( ${days} )`);
    if (k === 'yly') e = guard(calc(`SAMEPERIODLASTYEAR ( ${f === 1 ? upto(`DATESYTD ( ${D} )`) : year()} )`));
    if (k === 'wly') e = calc(`DATEADD ( ${days}, -364, DAY )`);
    if (k === 'pm') e = calc(`DATEADD ( ${days}, -1, MONTH )`);
    if (k === 'r12' || k === 'a3') { const n = k === 'r12' ? 12 : 3; end(); v('StartDay', `IF ( EndDay = EOMONTH ( EndDay, 0 ), EOMONTH ( EndDay, -${n} ), EDATE ( EndDay, -${n} ) ) + 1`); const c = calc(`DATESBETWEEN ( ${D}, StartDay, EndDay )`); e = guard(n === 3 ? `DIVIDE ( ${c}, 3 )` : c) }
    return [V, e];
  };
  const change = (k, a, b) => { const g = `NOT ISBLANK ( ${a} ) && NOT ISBLANK ( ${b} )`; return `IF ( ${g}, ${k === 'dly' ? `${a} - ${b}` : `DIVIDE ( ${a} - ${b}, ABS ( ${b} ) )`} )` };
  const lines = (V, e) => V.length ? V.map(([n, x]) => `VAR ${n} = ${x}`).join('\n') + '\nRETURN\n    ' + e : e;
  const expr = (o, k, m) => { const n = K[k][4]; if (!n) return lines(...base(o, k, `[${m}]`)); return lines([['Now', `[${name(o, m, n[0])}]`], ['Prior', `[${name(o, m, n[1])}]`]], change(k, 'Now', 'Prior')) };
  const item = (o, k) => { const S = 'SELECTEDMEASURE ()', n = K[k][4]; if (!n) return lines(...base(o, k, S)); const [va, ea] = n[0] ? base(o, n[0], S) : [[], S], [vb, eb] = base(o, n[1], S), V = [...va, ...vb.filter(([x]) => !va.some(([y]) => y === x)), ['Now', ea], ['Prior', eb]]; return lines(V, change(k, 'Now', 'Prior')) };
  const need = ks => ALL.filter(k => ks.includes(k) || ks.some(x => (K[x]?.[4] || []).includes(k)));

  /* ---------- the four ways to take it ---------- */
  const SIGN = 'ericsabate.com', ind = (t, n) => t.split('\n').map(x => '\t'.repeat(n) + x.replace(/^( {4})+/, s => '\t'.repeat(s.length / 4))).join('\n'), q = n => /^[A-Za-z]\w*$/.test(n) ? n : "'" + n.replace(/'/g, "''") + "'", say = (o, k) => K[k][o.names === 'en' ? 2 : o.names === 'es' || ES ? 3 : 2];
  const list = o => o.measures.flatMap(m => need(o.want).map(k => ({ m, k, n: name(o, m, k), x: expr(o, k, m), f: K[k][5] ? PC : FM[o.format] })));
  const tmdl = o => `createOrReplace\n\n\tref table ${q(o.home)}\n\n` + list(o).map(r => `\t\t/// ${say(o, r.k)}\n\t\tmeasure ${q(r.n)} =\n${ind(r.x, 4)}\n\t\t\tformatString: ${r.f}\n\t\t\tdisplayFolder: ${r.m}\n`).join('\n');
  const query = o => { const r = list(o); return `// ${L('Made with', 'Hecho con')} ${SIGN}\nDEFINE\n` + r.map(r => `    MEASURE ${T({ t: o.home })}[${r.n}] =\n` + r.x.split('\n').map(x => '        ' + x).join('\n')).join('\n') + `\n\nEVALUATE\n    ROW ( "${r[0]?.n || ''}", [${r[0]?.n || ''}] )` };
  const plain = o => list(o).map(r => `${r.n} =\n${r.x}`).join('\n\n\n');
  const group = o => { const t = L('Time view', 'Vista de tiempo'), c = L('View', 'Vista'), now = L('Current', 'Actual'); return `createOrReplace\n\n\t/// ${L('One menu that changes every measure. Made with', 'Un menú que cambia todas las medidas. Hecho con')} ${SIGN}\n\ttable '${t}'\n\n\t\tcalculationGroup\n\t\t\tprecedence: 10\n\n\t\t\tcalculationItem '${now}' = SELECTEDMEASURE ()\n\n` + need(o.want).map(k => { const n = K[k][1][LG[o.names]]; return `\t\t\t/// ${say(o, k)}\n\t\t\tcalculationItem ${q(n[0].toUpperCase() + n.slice(1))} =\n${ind(item(o, k), 5)}\n` + (K[k][5] ? `\n\t\t\t\tformatStringDefinition = "${PC}"\n` : '') }).join('\n') + `\n\t\tcolumn '${c}'\n\t\t\tdataType: string\n\t\t\tsourceColumn: Name\n\t\t\tsortByColumn: '${L('View order', 'Orden de la vista')}'\n\n\t\tcolumn '${L('View order', 'Orden de la vista')}'\n\t\t\tdataType: int64\n\t\t\tisHidden\n\t\t\tsourceColumn: Ordinal\n` };
  const text = o => ({ tmdl, query, code: plain, group })[o.out](o);

  /* ---------- the same sums in this page, with made-up sales, to see what each one does ---------- */
  const D = (y, m, d) => Date.UTC(y, m, d), DAY = 864e5, SEASON = [820, 790, 940, 980, 1040, 1100, 1180, 760, 1060, 1120, 1390, 1620];
  const sample = (t, y0) => { const d = new Date(t), y = d.getUTCFullYear(), w = (d.getUTCDay() + 6) % 7, n = Math.round((t - D(y, 0, 1)) / DAY) + 1; return Math.floor(SEASON[d.getUTCMonth()] * (w < 5 ? 20 : 9) * (100 + 11 * (y - y0)) / 2000) + n * 37 % 97 };
  const world = (y0, last) => { const s = [0], t0 = D(y0, 0, 1); for (let t = t0; t <= last; t += DAY) s.push(s.at(-1) + sample(t, y0)); const sum = (a, b) => { a = Math.max(a, t0); b = Math.min(b, last); return a > b ? null : s[Math.round((b - t0) / DAY) + 1] - s[Math.round((a - t0) / DAY)] }; return { sum, last, t0 } };
  const shift = (t, n) => { const d = new Date(t), y = d.getUTCFullYear(), m = d.getUTCMonth() + n, z = new Date(D(y, m + 1, 0)).getUTCDate(); return D(y, m, Math.min(d.getUTCDate(), z)) }, isEnd = t => new Date(t + DAY).getUTCDate() === 1, eom = (t, n) => { const d = new Date(t); return D(d.getUTCFullYear(), d.getUTCMonth() + n + 1, 0) };
  const back = (t, n) => isEnd(t) ? eom(t, -n) : shift(t, -n);   // the end of a month goes to the end of a month, as in DAX when the whole month is there
  const value = (o, w, k, a, b) => {   // the days from a to b
    const cut = !!o.fact, e = cut ? Math.min(b, w.last) : b, d = new Date(e), y = d.getUTCFullYear(), m = d.getUTCMonth(), f = o.fiscal - 1, ys = D(y - (m < f ? 1 : 0), f, 1), none = cut && a > w.last;
    if (!k) return w.sum(a, b); if (K[k][4]) { const p = value(o, w, K[k][4][0], a, b), r = value(o, w, K[k][4][1], a, b); return p == null || r == null || (!r && k !== 'dly') ? null : k === 'dly' ? p - r : (p - r) / Math.abs(r) }
    if (none) return null; const whole = x => new Date(x).getUTCDate() === 1, to = n => [shift(a, -n), whole(a) || isEnd(e) && e - a > 27 * DAY ? back(e, n) : shift(e, -n)];
    return { mtd: () => w.sum(D(y, m, 1), e), qtd: () => w.sum(D(y, m - (m - f + 12) % 3, 1), e), ytd: () => w.sum(ys, e), run: () => w.sum(w.t0, e), ly: () => w.sum(...to(12)), yly: () => w.sum(shift(ys, -12), back(e, 12)), wly: () => w.sum(a - 364 * DAY, e - 364 * DAY), pm: () => w.sum(...to(1)), r12: () => w.sum((isEnd(e) ? eom(e, -12) : shift(e, -12)) + DAY, e), a3: () => { const v = w.sum((isEnd(e) ? eom(e, -3) : shift(e, -3)) + DAY, e); return v == null ? null : v / 3 } }[k]();
  };
  window.timing = { say, ALL, value, world, sample, list, group, tmdl, query, need, item, SEASON };

  /* ---------- the page ---------- */
  const f = $('#gen'); if (f) {
    const BASE = () => ({ measures: [L('Sales', 'Ventas')], date: ES ? { t: 'Calendario', c: 'Fecha' } : { t: 'Date', c: 'Date' }, fact: ES ? { t: 'Ventas', c: 'Fecha' } : { t: 'Sales', c: 'Date' }, home: L('Sales', 'Ventas'), fiscal: 1, names: ES ? 'es' : 'en', format: 'n', want: ['ytd', 'ly', 'ply', 'yly', 'pyly', 'r12'], out: 'tmdl' });
    let o = BASE(), on = 'ytd', used = false, home = false;
    const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'), clean = s => s.replace(/[\r\n\t\[\]"]/g, '').trim().slice(0, 60), col = s => { const m = s.match(/^\s*'?([^'\[\]"]+?)'?\s*\[([^\[\]"]+)\]\s*$/); return m && { t: m[1].trim(), c: m[2].trim() } }, show = c => c ? `${T(c)}[${c.c}]` : '';
    const now = new Date(), Y = now.getFullYear(), TOD = D(Y, now.getMonth(), now.getDate()), w = world(Y - 3, TOD), MN = L('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec', 'ene feb mar abr may jun jul ago sep oct nov dic').split(' '), N = v => v.toLocaleString(ES ? 'es-ES' : 'en-GB', { maximumFractionDigits: 0, useGrouping: 'always' }), P = v => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toLocaleString(ES ? 'es-ES' : 'en-GB', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + (ES ? ' %' : '%'), fmt = (k, v) => v == null ? '' : k && K[k][5] ? P(v) : v < 0 ? '−' + N(-v) : N(v);
    $('#want').innerHTML = GROUPS.map(([t, ks]) => `<fieldset class="ticks"><legend>${t}</legend>${ks.map(k => `<label><input type="checkbox" name="w" value="${k}"><span>${esc(K[k][1][ES ? 1 : 0][0].toUpperCase() + K[k][1][ES ? 1 : 0].slice(1))}</span></label>`).join('')}</fieldset>`).join('');
    const months = L('January February March April May June July August September October November December', 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre').split(' '); $('#fiscal').innerHTML = months.map((m, i) => `<option value="${i + 1}">${m[0].toUpperCase() + m.slice(1)}</option>`).join('');
    const draw = ks => {
      if (!ks.includes(on)) on = ks[0] || ''; const pct = on && K[on][5], fs = o.fiscal - 1, Y1 = fs ? (now.getMonth() < fs ? Y - 1 : Y) : Y, R = [...Array(12)].map((_, i) => { const m = fs + i, a = D(Y1, m, 1), b = D(Y1, m + 1, 0); return { n: MN[m % 12], v: [value(o, w, '', a, b), ...ks.map(k => value(o, w, k, a, b))] } }), at = ks.indexOf(on) + 1, W = 900, H = 250, X = i => 14 + i * 73.6, big = Math.max(...R.map(r => Math.max(r.v[0] || 0, pct ? 0 : Math.abs(r.v[at] || 0)))), y = v => 206 - Math.max(0, v) / big * 180;
      const pts = pct ? [] : R.map((r, i) => r.v[at] == null ? null : [X(i) + 31, y(r.v[at])]).filter(Boolean), last = pts.at(-1), cap = R.map((r, i) => pct && r.v[at] != null ? `<text x="${X(i) + 31}" y="${y(r.v[0] || 0) - 9}" class="${r.v[at] < 0 ? 'dn' : 'up'}">${P(r.v[at]).replace(/[.,]\d/, '')}</text>` : '').join('');
      $('#chart').innerHTML = on ? `<p><b>${esc(name(o, o.measures[0], on))}</b> ${esc(K[on][ES ? 3 : 2])}</p><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(L('Bars: sales of each month. Line: ', 'Barras: ventas de cada mes. Línea: ') + name(o, o.measures[0], on))}">${R.map((r, i) => `<rect x="${X(i)}" y="${y(r.v[0] || 0)}" width="62" height="${206 - y(r.v[0] || 0)}" rx="5"/><text x="${X(i) + 31}" y="232" class="ax">${r.n}</text>`).join('')}${pts.length ? `<polyline points="${pts.map(p => p.map(v => v.toFixed(1)).join()).join(' ')}"/>${pts.map(p => `<circle cx="${p[0]}" cy="${p[1].toFixed(1)}" r="4.5"/>`).join('')}<text x="${Math.min(last[0], W - 60)}" y="${Math.max(16, last[1] - 14).toFixed(1)}" class="lab">${fmt(on, R.filter(r => r.v[at] != null).at(-1).v[at])}</text>` : ''}${cap}</svg>` : '';
      $('#peek').innerHTML = `<table><thead><tr><th scope="col">${L('Month', 'Mes')}</th><th scope="col" class="n">${esc(o.measures[0])}</th>${ks.map(k => `<th scope="col" class="n"><button type="button" data-k="${k}" aria-pressed="${k === on}">${esc(K[k][1][LG[o.names]])}</button></th>`).join('')}</tr></thead><tbody>${R.map(r => `<tr${r.v[0] == null ? ' class="off"' : ''}><td>${r.n}</td>${r.v.map((v, i) => `<td class="n${i && ks[i - 1] === on ? ' sel' : ''}">${fmt(i ? ks[i - 1] : '', v)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
      const c = $('#peek [aria-pressed=true]'); if (c) { const b = $('#peek'), x = c.closest('th'); if (x.offsetLeft < b.scrollLeft || x.offsetLeft + x.offsetWidth > b.scrollLeft + b.clientWidth) b.scrollLeft = x.offsetLeft - b.clientWidth / 2 }
    };
    const STEP = () => ({
      tmdl: [L('In Power BI Desktop, open the TMDL view, in the bar on the left.', 'En Power BI Desktop, abre la vista TMDL, en la barra de la izquierda.'), L('Paste the code and select Apply.', 'Pega el código y pulsa Aplicar.'), L(`The measures appear in the table <b>${esc(o.home)}</b>, in a folder, with their format and a description. Nothing else in the table changes.`, `Las medidas aparecen en la tabla <b>${esc(o.home)}</b>, en una carpeta, con su formato y su descripción. Lo demás de la tabla no cambia.`)],
      query: [L('Open the DAX query view, paste the code and select Run.', 'Abre la vista de consultas DAX, pega el código y pulsa Ejecutar.'), L('Select Update model with changes. All the measures are added at once.', 'Pulsa Actualizar modelo con cambios. Se añaden todas las medidas a la vez.'), L('Give the ones with % the percentage format.', 'Pon formato de porcentaje a las que llevan %.')],
      code: [L('In Modeling, select New measure and paste them one by one, in this order.', 'En Modelado, pulsa Nueva medida y pégalas una a una, en este orden.'), L('Give the ones with % the percentage format.', 'Pon formato de porcentaje a las que llevan %.')],
      group: [L('In Options, or in the properties of the model, turn on Discourage implicit measures. Calculation groups need it.', 'En las propiedades del modelo, activa Desaconsejar medidas implícitas. Los grupos de cálculo lo necesitan.'), L('Paste the code in the TMDL view and select Apply. If it asks, refresh.', 'Pega el código en la vista TMDL y pulsa Aplicar. Si te lo pide, actualiza.'), L('Put the column <b>View</b> in a slicer, or in the columns of a matrix. It changes every measure on the page.', 'Pon la columna <b>Vista</b> en una segmentación o en las columnas de una matriz. Cambia todas las medidas de la página.')]
    })[o.out];
    const go = () => {
      const ks = need(o.want), set = (s, v) => { const e = $(s); if (document.activeElement !== e) { e.value = v; e.removeAttribute('aria-invalid') } };
      set('#ms', o.measures.join('\n')); set('#date', show(o.date)); set('#fact', show(o.fact)); set('#home', o.home); $('#fiscal').value = o.fiscal; $('#names').value = o.names; $('#format').value = o.format;
      for (const c of document.querySelectorAll('[name=w]')) { c.checked = ks.includes(c.value); c.closest('label').classList.toggle('auto', c.checked && !o.want.includes(c.value)) } for (const r of document.querySelectorAll('[name=out]')) r.checked = r.value === o.out;
      draw(ks); const n = ks.length * (o.out === 'group' ? 1 : o.measures.length); $('#size').textContent = !n ? L('Choose at least one.', 'Elige al menos una.') : o.out === 'group' ? L(`${n} views for all your measures.`, `${n} vistas para todas tus medidas.`) : L(`${n} measures. Sample sales, up to today. Click a column to see it in the chart.`, `${n} medidas. Ventas de ejemplo, hasta hoy. Haz clic en una columna para verla en el gráfico.`);
      $('#steps').innerHTML = STEP().map(s => `<li>${s}</li>`).join(''); $('#code').textContent = n ? text(o) : ''; $('#copy').disabled = !n;
    };
    const mark = () => { const s = BASE(), u = new URLSearchParams(), put = (k, a, b) => a !== b && u.set(k, a); put('m', o.measures.join('|'), s.measures.join('|')); put('date', show(o.date), show(s.date)); put('fact', show(o.fact), show(s.fact)); for (const k of ['home', 'names', 'format', 'out']) put(k, o[k], s[k]); put('fiscal', '' + o.fiscal, '1'); put('want', o.want.join('.'), s.want.join('.')); history.replaceState(null, '', u.size ? '#' + u : location.pathname + location.search) };
    const read = () => { const u = new URLSearchParams(location.hash.slice(1)), g = k => u.get(k) || ''; o = BASE(); const m = g('m').split('|').map(clean).filter(Boolean).slice(0, 20); if (m.length) o.measures = [...new Set(m)]; if (col(g('date'))) o.date = col(g('date')); if (u.has('fact')) o.fact = col(g('fact')); if (clean(g('home'))) { o.home = clean(g('home')); home = true } const y = parseInt(g('fiscal')); if (y > 0 && y < 13) o.fiscal = y; if (g('names') in LG) o.names = g('names'); if (g('format') in FM) o.format = g('format'); if (['query', 'code', 'group'].includes(g('out'))) o.out = g('out'); if (u.has('want')) o.want = ALL.filter(k => g('want').split('.').includes(k)) };
    const change2 = () => { mark(); go(); if (!used) { used = true; hit('time measures started') } };
    $('#ms').addEventListener('input', e => { const m = [...new Set(e.target.value.split('\n').map(clean).filter(Boolean))].slice(0, 20); if (m.length) { o.measures = m; change2() } });
    for (const [s, k] of [['#date', 'date'], ['#fact', 'fact']]) $(s).addEventListener('input', e => { const c = col(e.target.value), empty = k === 'fact' && !e.target.value.trim(); e.target.toggleAttribute('aria-invalid', !c && !empty); if (c || empty) { o[k] = c; if (k === 'fact' && c && !home) o.home = c.t; change2() } });
    $('#home').addEventListener('input', e => { const v = clean(e.target.value); if (v) { o.home = v; home = true; change2() } }); for (const [s, k] of [['#fiscal', 'fiscal'], ['#names', 'names'], ['#format', 'format']]) $(s).addEventListener('change', e => { o[k] = k === 'fiscal' ? +e.target.value : e.target.value; change2() });
    for (const s of ['#ms', '#date', '#fact', '#home']) $(s).addEventListener('blur', () => go());
    $('#want').addEventListener('change', e => { const k = e.target.value, had = need(o.want); if (e.target.checked) { o.want = ALL.filter(x => x === k || o.want.includes(x)); on = k } else o.want = o.want.filter(x => x !== k && !(K[x][4] || []).includes(k)); change2() });
    for (const r of document.querySelectorAll('[name=out]')) r.addEventListener('change', e => { o.out = e.target.value; change2() }); $('#peek').addEventListener('click', e => { const b = e.target.closest('[data-k]'); if (b) { on = b.dataset.k; draw(need(o.want)); $(`#peek [data-k=${on}]`).focus({ preventScroll: true }) } });
    const copy = async (b, t, ok) => { const x = b.textContent; try { await navigator.clipboard.writeText(t); b.textContent = ok } catch { b.textContent = L('Your browser did not let me copy it', 'Tu navegador no me ha dejado copiarlo') } setTimeout(() => b.textContent = x, 2200) };
    $('#copy').addEventListener('click', e => { copy(e.currentTarget, $('#code').textContent, L('Code copied', 'Código copiado')); hit('time measures copied', { out: o.out, n: need(o.want).length }) }); $('#share').addEventListener('click', e => { mark(); copy(e.currentTarget, location.href, L('Link copied', 'Enlace copiado')); hit('time measures shared') });
    addEventListener('hashchange', () => { read(); go() }); read(); go();
  }
}
