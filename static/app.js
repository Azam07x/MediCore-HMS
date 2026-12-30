/**
 * MediCore HMS front end: a small configuration-driven single page app.
 */

// ---------- Helpers ----------
const $ = (s) => document.querySelector(s);
const esc = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const money = (n) => '₹' + Number(n).toLocaleString('en-IN');
const today = () =>
  new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
// ---------- State ----------
let db = {};
let page = 'dashboard';
let query = '';

// ---------- Page configuration ----------
// Each field is described as [column, label, type, options].
const PAGES = {
  dashboard: { icon: '📊', label: 'Dashboard' },
  patients: {
    icon: '🧑',
    label: 'Patients',
    fields: [
      ['name', 'Name'],
      ['age', 'Age', 'number'],
      ['gender', 'Gender', 'select', ['Male', 'Female', 'Other']],
      ['phone', 'Phone'],
      ['blood_group', 'Blood Group', 'select', ['A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-']],
      ['disease', 'Problem'],
    ],
  },
  doctors: {
    icon: '🩺',
    label: 'Doctors',
    fields: [
      ['name', 'Name'],
      ['specialization', 'Specialization'],
      ['phone', 'Phone'],
      ['fee', 'Fee (₹)', 'number'],
      ['status', 'Status', 'select', ['Available', 'On Leave']],
    ],
  },
  appointments: {
    icon: '📅',
    label: 'Appointments',
    fields: [
      ['patient_id', 'Patient', 'ref', 'patients'],
      ['doctor_id', 'Doctor', 'ref', 'doctors'],
      ['date', 'Date', 'date'],
      ['time', 'Time', 'time'],
      ['status', 'Status', 'select', ['Scheduled', 'Completed', 'Cancelled']],
    ],
  },
  rooms: {
    icon: '🛏️',
    label: 'Rooms',
    fields: [
      ['room_no', 'Room No'],
      ['type', 'Type', 'select', ['General', 'Private', 'ICU']],
      ['charge', 'Charge / day (₹)', 'number'],
      ['patient_id', 'Admitted Patient', 'ref', 'patients'],
      ['admitted_on', 'Admitted On', 'date'],
    ],
  },
  bills: {
    icon: '💳',
    label: 'Billing',
    fields: [
      ['patient_id', 'Patient', 'ref', 'patients'],
      ['description', 'Description'],
      ['amount', 'Amount (₹)', 'number'],
      ['date', 'Date', 'date'],
      ['status', 'Status', 'select', ['Pending', 'Paid']],
    ],
  },
};
const OPTIONAL = ['blood_group', 'disease', 'patient_id', 'admitted_on'];

// ---------- API and notifications ----------
async function api(path, method = 'GET', body) {
  const r = await fetch('/api/' + path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body && JSON.stringify(body),
  });
  const data = await r.json();
  if (!r.ok) {
    if (r.status === 401 && path !== 'login') showLogin();
    throw Error(data.error);
  }
  return data;
}
function toast(msg, bad) {
  const t = document.createElement('div');
  t.className = 'toast' + (bad ? ' err' : '');
  t.textContent = msg;
  $('#toasts').append(t);
  setTimeout(() => t.remove(), 3000);
}
function showLogin() {
  $('#app').hidden = true;
  $('#login').hidden = false;
}
async function load() {
  db = await api('data');
  $('#login').hidden = true;
  $('#app').hidden = false;
  go(page);
}

// ---------- Rendering ----------
const refName = (table, id) => db[table].find((r) => r.id == id)?.name ?? '—';
function cell(row, [key, , type, opt]) {
  const v = row[key];
  if (type === 'ref') return esc(v ? refName(opt, v) : '—');
  if (key === 'fee' || key === 'charge' || key === 'amount') return money(v);
  if (key === 'status') return `<span class="tag ${esc(v).replace(' ', '')}">${esc(v)}</span>`;
  return esc(v || '—');
}

function go(p) {
  page = p;
  query = '';
  $('#nav').innerHTML = Object.entries(PAGES)
    .map(
      ([k, v]) =>
        `<button data-page="${k}" class="${k === p ? 'on' : ''}">${v.icon} ${v.label}</button>`,
    )
    .join('');
  $('#title').textContent = PAGES[p].label;
  $('#tools').innerHTML =
    p === 'dashboard'
      ? ''
      : '<input id="search" placeholder="🔍 Search..."><button class="ghost" data-act="csv">⬇ CSV</button><button class="btn" data-act="add">+ Add New</button>';
  p === 'dashboard' ? dashboard() : table();
}

const visibleRows = () =>
  db[page].filter((r) =>
    PAGES[page].fields
      .map((f) => cell(r, f))
      .join(' ')
      .replace(/<[^>]*>/g, '')
      .toLowerCase()
      .includes(esc(query.toLowerCase())),
  );

function table() {
  const f = PAGES[page].fields,
    rows = visibleRows();
  $('#view').innerHTML =
    `<div class="glass card scroll"><table><thead><tr>${f.map((x) => `<th>${x[1]}</th>`).join('')}<th>Actions</th></tr></thead><tbody>${
      rows
        .map(
          (r, i) =>
            `<tr style="animation-delay:${Math.min(i * 40, 600)}ms">${f.map((x) => `<td>${cell(r, x)}</td>`).join('')}<td><button data-act="edit" data-id="${r.id}">Edit</button>${page === 'bills' ? `<button data-act="print" data-id="${r.id}">Print</button>` : ''}<button class="del" data-act="del" data-id="${r.id}">Delete</button></td></tr>`,
        )
        .join('') || `<tr><td colspan="${f.length + 1}">No records found</td></tr>`
    }</tbody></table></div>`;
}

function dashboard() {
  const revenue = db.bills.filter((b) => b.status === 'Paid').reduce((s, b) => s + b.amount, 0);
  const busy = db.rooms.filter((r) => r.patient_id).length;
  const percent = db.rooms.length ? Math.round((busy / db.rooms.length) * 100) : 0;
  const stats = [
    ['Total Patients', db.patients.length],
    ['Doctors', db.doctors.length],
    [
      "Today's Appointments",
      db.appointments.filter((a) => a.date === today() && a.status !== 'Cancelled').length,
    ],
    ['Revenue (Paid)', revenue, true],
  ];
  const days = [...Array(7)].map((_, i) => {
    const d = new Date(today());
    d.setDate(d.getDate() - 6 + i);
    const iso = d.toISOString().slice(0, 10);
    return {
      label: iso.slice(8) + '/' + iso.slice(5, 7),
      total: db.bills.filter((b) => b.date === iso).reduce((s, b) => s + b.amount, 0),
    };
  });
  const max = Math.max(1, ...days.map((d) => d.total));
  $('#view').innerHTML =
    `<div class="stats">${stats.map(([l, n, m], i) => `<div class="glass card" style="animation-delay:${i * 90}ms"><small>${l}</small><strong data-count="${n}" data-money="${m ? 1 : ''}">0</strong></div>`).join('')}</div>
  <div class="two"><div class="glass card"><b>Billing: Last 7 Days</b><div class="bars">${days.map((d, i) => `<div class="bar" title="${money(d.total)}"><i style="height:${(d.total / max) * 85}%;animation-delay:${i * 80}ms"></i>${d.label}</div>`).join('')}</div></div>
  <div class="glass card"><b>Bed Occupancy</b><div class="donut" style="--p:${percent}"><span>${percent}%</span></div><p style="text-align:center">${busy} occupied, ${db.rooms.length - busy} free</p></div></div>`;
  document.querySelectorAll('[data-count]').forEach((el) => {
    const end = +el.dataset.count,
      start = performance.now();
    const tick = (now) => {
      const t = Math.min((now - start) / 1000, 1),
        v = Math.round(end * (1 - (1 - t) ** 3));
      el.textContent = el.dataset.money ? money(t < 1 ? v : end) : v;
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
}

// ---------- Forms and exports ----------
function openForm(row = {}) {
  $('#form').innerHTML =
    `<h3>${row.id ? 'Edit' : 'Add'} ${PAGES[page].label}</h3>` +
    PAGES[page].fields
      .map(([k, label, type = 'text', opt]) => {
        const v = row[k] ?? (k === 'date' ? today() : ''),
          req = OPTIONAL.includes(k) ? '' : 'required';
        if (type === 'select' || type === 'ref') {
          const list = type === 'ref' ? db[opt].map((o) => [o.id, o.name]) : opt.map((o) => [o, o]);
          return `<label>${label}<select name="${k}" ${req}><option value="">-- select --</option>${list.map(([id, n]) => `<option value="${esc(id)}" ${id == v ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select></label>`;
        }
        return `<label>${label}<input name="${k}" type="${type}" ${type === 'number' ? 'min="0"' : ''} value="${esc(v)}" ${req}></label>`;
      })
      .join('') +
    '<p class="error" id="formError"></p><div class="actions"><button type="button" class="ghost" data-act="close">Cancel</button><button class="btn">Save</button></div>';
  $('#form').dataset.id = row.id || '';
  $('#modal').showModal();
}

function exportCSV() {
  const f = PAGES[page].fields;
  // Prefix formula characters to prevent spreadsheet formula injection.
  const q = (v) =>
    `"${String(v ?? '')
      .replace(/^([=+\-@])/, "'$1")
      .replace(/"/g, '""')}"`;
  const lines = [f.map((x) => q(x[1])).join(',')].concat(
    visibleRows().map((r) =>
      f.map(([k, , t, o]) => q(t === 'ref' && r[k] ? refName(o, r[k]) : r[k])).join(','),
    ),
  );
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv' }));
  a.download = page + '.csv';
  a.click();
}

function printBill(b) {
  const w = window.open('', '_blank');
  if (!w) return toast('Please allow pop-ups to print the invoice.', true);
  w.document.write(
    `<title>Invoice ${b.id}</title><body style="font-family:sans-serif;padding:40px"><h1>MediCore Hospital</h1><h3>Invoice #${b.id}</h3><p>Patient: ${esc(refName('patients', b.patient_id))}<br>Date: ${esc(b.date)}<br>Status: ${esc(b.status)}</p><hr><p>${esc(b.description)}</p><h2>Total: ${money(b.amount)}</h2>`,
  );
  w.document.close();
  w.print();
}

// ---------- Event handlers ----------
document.addEventListener('click', async (e) => {
  const el = e.target.closest('button');
  if (!el) return;
  if (el.dataset.page) return go(el.dataset.page);
  const act = el.dataset.act,
    row = db[page]?.find((r) => r.id == el.dataset.id);
  if (act === 'add') openForm();
  if (act === 'edit') openForm(row);
  if (act === 'close') $('#modal').close();
  if (act === 'csv') exportCSV();
  if (act === 'print') printBill(row);
  if (act === 'del' && confirm('Delete this record? Related records may also be removed.')) {
    try {
      await api(`${page}/${el.dataset.id}`, 'DELETE');
      await load();
      toast('Record deleted successfully.');
    } catch (err) {
      toast(err.message, true);
    }
  }
});
document.addEventListener('input', (e) => {
  if (e.target.id === 'search') {
    query = e.target.value;
    table();
  }
});
$('#form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const id = e.target.dataset.id;
  try {
    await api(
      page + (id ? '/' + id : ''),
      id ? 'PUT' : 'POST',
      Object.fromEntries(new FormData(e.target)),
    );
    $('#modal').close();
    await load();
    toast('Record saved successfully.');
  } catch (err) {
    // Shown inside the dialog so the user can correct the input.
    $('#formError').textContent = err.message;
  }
});
$('#loginForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    await api('login', 'POST', Object.fromEntries(new FormData(e.target)));
    page = 'dashboard';
    await load();
    toast('Welcome, Admin!');
  } catch (err) {
    toast(err.message, true);
  }
});
$('#logout').onclick = async () => {
  await api('logout', 'POST');
  showLogin();
};
$('#theme').onclick = () => document.body.classList.toggle('light');
// ---------- Start ----------
load().catch(showLogin);
