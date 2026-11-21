/* StreamReel single-page app (vanilla JS, hash routing). */

/* ====================== Helpers ====================== */
const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];

const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ESC[c]);

const initial = (name) => ((name || '?').trim()[0] || '?').toUpperCase();
const AVATAR_COLORS = ['#ff5a36', '#6c5ce7', '#00b894', '#0984e3', '#e84393', '#fdcb6e', '#e17055', '#636e72'];
const RATINGS = ['G', 'PG', 'PG-13', 'R'];

function fmtDur(s) {
  s = Math.round(Number(s) || 0);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.round(s / 60)}m`;
  return `${Math.floor(s / 3600)}h ${Math.round((s % 3600) / 60)}m`;
}
function fmtClock(s) {
  s = Math.max(0, Math.floor(Number(s) || 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  const pad = (n) => String(n).padStart(2, '0');
  return h ? `${h}:${pad(m)}:${pad(sec)}` : `${m}:${pad(sec)}`;
}
function parseDate(iso) {
  // API timestamps may arrive without a timezone (treated as UTC).
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + 'Z');
}
function timeAgo(iso) {
  const secs = Math.round((Date.now() - parseDate(iso).getTime()) / 1000);
  if (secs < 45) return 'just now';
  const units = [['day', 86400], ['hour', 3600], ['minute', 60]];
  for (const [name, size] of units) {
    if (secs >= size) { const n = Math.floor(secs / size); return `${n} ${name}${n > 1 ? 's' : ''} ago`; }
  }
  return 'just now';
}
const fmtDate = (iso) => parseDate(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });

// Thumbnails are applied from JS (not interpolated into style attributes) so URLs can't break out of CSS.
function applyBg(root) {
  $$('[data-bg]', root).forEach((el) => {
    const u = el.dataset.bg;
    if (u) el.style.backgroundImage = `url(${JSON.stringify(u)})`;
  });
}

function toast(msg, isErr = false) {
  const el = document.createElement('div');
  el.className = 'toast' + (isErr ? ' err' : '');
  el.textContent = msg;
  $('#toast-root').appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

function openModal(html, { onClose } = {}) {
  const overlay = document.createElement('div');
  overlay.className = 'overlay';
  overlay.innerHTML = `<div class="modal" role="dialog" aria-modal="true">${html}</div>`;
  const prevFocus = document.activeElement;
  let closed = false;
  function close() {
    if (closed) return;
    closed = true;
    overlay.remove();
    document.removeEventListener('keydown', onKey);
    if (prevFocus && prevFocus.focus) prevFocus.focus();
    if (onClose) onClose();
  }
  function onKey(e) { if (e.key === 'Escape') close(); }
  overlay.addEventListener('mousedown', (e) => { if (e.target === overlay) close(); });
  document.addEventListener('keydown', onKey);
  $('#modal-root').appendChild(overlay);
  const first = $('input, select, textarea', overlay) || $('button', overlay);
  if (first) first.focus();
  return { el: overlay.firstElementChild, close };
}

function confirmDialog(title, message, okLabel = 'Confirm') {
  return new Promise((resolve) => {
    const m = openModal(
      `<h2>${esc(title)}</h2>
       <p style="color:var(--muted);font-size:14px;line-height:1.55;margin:8px 0 0">${esc(message)}</p>
       <div class="modal-actions">
         <button class="btn ghost" data-no>Cancel</button>
         <button class="btn danger" data-yes>${esc(okLabel)}</button>
       </div>`,
      { onClose: () => resolve(false) }
    );
    $('[data-no]', m.el).onclick = () => m.close();
    $('[data-yes]', m.el).onclick = () => { resolve(true); m.close(); };
  });
}

async function withBusy(btn, fn) {
  btn.disabled = true;
  try { return await fn(); } finally { btn.disabled = false; }
}

const loadingHtml = '<div class="loading"><div class="spinner" role="status" aria-label="Loading"></div></div>';

/* ====================== Shell (navbar) ====================== */
function shell(active) {
  const user = Session.user, prof = Session.profile;
  $('#app').innerHTML = `
    <header class="nav" id="nav">
      <a class="logo" href="#/home" aria-label="StreamReel home"><span class="dot"></span><span class="word">Stream<b>Reel</b></span></a>
      <nav class="nav-links">
        <a href="#/home" class="${active === 'home' ? 'active' : ''}">Home</a>
        <a href="#/history" class="${active === 'history' ? 'active' : ''}">My History</a>
        ${user.is_admin ? `<a href="#/admin" class="${active === 'admin' ? 'active' : ''}">Admin</a>` : ''}
      </nav>
      <div class="nav-spacer"></div>
      <form class="search" id="search-form" role="search">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input id="search-input" type="search" placeholder="Search titles" aria-label="Search titles" autocomplete="off" maxlength="100" />
      </form>
      <div class="menu-wrap">
        <button class="menu-btn" id="menu-btn" aria-haspopup="true" aria-expanded="false" aria-label="Account menu">
          <div class="avatar" style="background:${esc(prof.avatar_color)}">${esc(initial(prof.name))}</div>
        </button>
        <div class="menu hidden" id="menu">
          <div class="who"><b>${esc(prof.name)}${prof.is_kids ? ' (Kids)' : ''}</b>${esc(user.email)}</div>
          <button data-act="switch">Switch profile</button>
          <button data-act="logout">Sign out</button>
        </div>
      </div>
    </header>
    <main id="main"></main>`;

  $('#search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = $('#search-input').value.trim();
    location.hash = q ? `#/search/${encodeURIComponent(q)}` : '#/home';
  });
  $('#menu-btn').addEventListener('click', (e) => {
    e.stopPropagation();
    const menu = $('#menu');
    menu.classList.toggle('hidden');
    $('#menu-btn').setAttribute('aria-expanded', String(!menu.classList.contains('hidden')));
  });
  $('#menu').addEventListener('click', (e) => {
    const act = e.target.dataset.act;
    if (act === 'switch') { Session.setProfile(null); location.hash = '#/profiles'; }
    if (act === 'logout') logout();
  });
  onScroll();
  return $('#main');
}

function logout() {
  Session.clear();
  location.hash = '#/login';
}
document.addEventListener('click', () => { const m = $('#menu'); if (m) m.classList.add('hidden'); });
function onScroll() { const n = $('#nav'); if (n) n.classList.toggle('solid', window.scrollY > 24); }
window.addEventListener('scroll', onScroll, { passive: true });

/* ====================== Reusable UI ====================== */
function cardHtml(item, prog) {
  const sub = [item.release_year, item.genre].filter(Boolean).join(' · ');
  const label = prog ? `${fmtDur(Math.max(0, prog.duration_seconds - prog.progress_seconds))} left` : sub;
  return `
    <button class="card" data-id="${item.id}" aria-label="Play ${esc(item.title)}">
      <div class="thumb" data-bg="${esc(item.thumbnail_url)}">
        <div class="play"><span></span></div>
        ${item.duration_seconds ? `<span class="dur">${fmtDur(item.duration_seconds)}</span>` : ''}
        ${prog ? `<div class="progress"><i style="width:${Number(prog.percent) || 0}%"></i></div>` : ''}
      </div>
      <div class="t">${esc(item.title)}</div>
      <div class="s">${esc(label)}</div>
    </button>`;
}

function rowHtml(title, cards) {
  return `<section class="row-block"><h2>${esc(title)}</h2><div class="scroller">${cards}</div></section>`;
}

function bindCards(root) {
  root.addEventListener('click', (e) => {
    const card = e.target.closest('.card');
    if (card) location.hash = `#/watch/${card.dataset.id}`;
  });
}

function metaHtml(item) {
  return `<div class="meta">
    ${item.release_year ? `<span>${esc(item.release_year)}</span>` : ''}
    <span class="pill">${esc(item.maturity_rating)}</span>
    <span>${esc(item.genre)}</span>
    ${item.duration_seconds ? `<span>${fmtDur(item.duration_seconds)}</span>` : ''}
  </div>`;
}

/* ====================== View: Login / Register ====================== */
function viewAuth() {
  let mode = 'login';
  const app = $('#app');
  app.innerHTML = `
    <div class="auth">
      <div class="auth-card">
        <div class="logo"><span class="dot"></span><span>Stream<b>Reel</b></span></div>
        <p class="sub">Unlimited movies and shows. Pick up where you left off.</p>
        <div class="tabs" role="tablist">
          <button type="button" data-mode="login" class="active" role="tab">Sign in</button>
          <button type="button" data-mode="register" role="tab">Create account</button>
        </div>
        <form id="auth-form" novalidate>
          <div id="username-wrap" class="hidden">
            <label for="a-username">Username</label>
            <input id="a-username" name="username" autocomplete="username" maxlength="30" />
          </div>
          <label for="a-email">Email</label>
          <input id="a-email" name="email" type="email" autocomplete="email" required />
          <label for="a-password">Password</label>
          <input id="a-password" name="password" type="password" autocomplete="current-password" minlength="6" maxlength="72" required />
          <div class="error" id="auth-error" role="alert"></div>
          <button class="btn block" id="auth-submit" type="submit" style="margin-top:8px;padding:12px">Sign in</button>
        </form>
      </div>
    </div>`;

  const form = $('#auth-form');
  function setMode(m) {
    mode = m;
    $$('.tabs button').forEach((b) => b.classList.toggle('active', b.dataset.mode === m));
    $('#username-wrap').classList.toggle('hidden', m !== 'register');
    $('#a-password').autocomplete = m === 'register' ? 'new-password' : 'current-password';
    $('#auth-submit').textContent = m === 'register' ? 'Create account' : 'Sign in';
    $('#auth-error').textContent = '';
  }
  $$('.tabs button').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const field = (n) => form.elements[n];
    const email = field('email').value.trim(), password = field('password').value, username = field('username').value.trim();
    const err = $('#auth-error');
    err.textContent = '';
    if (!email || !password) { err.textContent = 'Enter your email and password.'; return; }
    if (mode === 'register' && username.length < 3) { err.textContent = 'Username must be at least 3 characters.'; return; }
    await withBusy($('#auth-submit'), async () => {
      try {
        const res = mode === 'register' ? await Api.register(email, username, password) : await Api.login(email, password);
        Session.setAuth(res.access_token, res.user);
        Session.setProfile(null); // always choose a profile after signing in
        location.hash = '#/profiles';
      } catch (ex) {
        err.textContent = ex.message;
      }
    });
  });
}

/* ====================== View: Profiles ====================== */
async function viewProfiles(ctx) {
  const app = $('#app');
  app.innerHTML = loadingHtml;
  let profiles = await Api.profiles();
  if (ctx.stale()) return;
  let manage = false;

  function draw() {
    app.innerHTML = `
      <div class="profiles-page ${manage ? 'manage' : ''}">
        <div class="logo" style="margin-bottom:28px"><span class="dot"></span><span>Stream<b>Reel</b></span></div>
        <h1>${manage ? 'Manage profiles' : "Who's watching?"}</h1>
        <div class="profile-grid">
          ${profiles.map((p) => `
            <button class="profile-tile" data-id="${p.id}" aria-label="${manage ? 'Edit' : 'Watch as'} ${esc(p.name)}">
              <div class="av-wrap">
                <div class="avatar" style="background:${esc(p.avatar_color)}">${esc(initial(p.name))}</div>
                ${p.is_kids ? '<span class="kids-badge">KIDS</span>' : ''}
                <div class="edit-badge">✎</div>
              </div>
              <span>${esc(p.name)}</span>
            </button>`).join('')}
          ${profiles.length < 5 ? `
            <button class="profile-tile add" id="add-profile" aria-label="Add profile">
              <div class="avatar">+</div><span>Add profile</span>
            </button>` : ''}
        </div>
        <div style="display:flex;gap:12px">
          <button class="btn ghost" id="manage-btn">${manage ? 'Done' : 'Manage profiles'}</button>
          <button class="btn ghost" id="logout-btn">Sign out</button>
        </div>
      </div>`;

    $$('.profile-tile[data-id]').forEach((t) => t.addEventListener('click', () => {
      const p = profiles.find((x) => x.id === Number(t.dataset.id));
      if (manage) return profileForm(p);
      Session.setProfile(p);
      location.hash = '#/home';
    }));
    const add = $('#add-profile');
    if (add) add.addEventListener('click', () => profileForm(null));
    $('#manage-btn').addEventListener('click', () => { manage = !manage; draw(); });
    $('#logout-btn').addEventListener('click', logout);
  }

  function profileForm(existing) {
    let color = existing ? existing.avatar_color : AVATAR_COLORS[profiles.length % AVATAR_COLORS.length];
    const m = openModal(`
      <h2>${existing ? 'Edit profile' : 'Add profile'}</h2>
      <form id="pf" novalidate>
        <label for="pf-name">Name</label>
        <input id="pf-name" maxlength="30" required value="${esc(existing ? existing.name : '')}" />
        <label>Avatar colour</label>
        <div class="swatches">
          ${AVATAR_COLORS.map((c) => `<button type="button" class="swatch ${c === color ? 'sel' : ''}" data-c="${c}" style="background:${c}" aria-label="Colour ${c}"></button>`).join('')}
        </div>
        <label class="check"><input type="checkbox" id="pf-kids" ${existing && existing.is_kids ? 'checked' : ''} /> Kids profile (only G and PG titles)</label>
        <div class="error" id="pf-err" role="alert"></div>
        <div class="modal-actions">
          ${existing && profiles.length > 1 ? '<button type="button" class="btn danger" id="pf-del">Delete</button>' : ''}
          <span class="spacer"></span>
          <button type="button" class="btn ghost" id="pf-cancel">Cancel</button>
          <button type="submit" class="btn" id="pf-save">Save</button>
        </div>
      </form>`);

    $$('.swatch', m.el).forEach((s) => s.addEventListener('click', () => {
      color = s.dataset.c;
      $$('.swatch', m.el).forEach((x) => x.classList.toggle('sel', x === s));
    }));
    $('#pf-cancel', m.el).onclick = () => m.close();

    $('#pf', m.el).addEventListener('submit', async (e) => {
      e.preventDefault();
      const body = { name: $('#pf-name', m.el).value.trim(), avatar_color: color, is_kids: $('#pf-kids', m.el).checked };
      if (!body.name) { $('#pf-err', m.el).textContent = 'Please enter a name.'; return; }
      await withBusy($('#pf-save', m.el), async () => {
        try {
          const saved = existing ? await Api.updateProfile(existing.id, body) : await Api.createProfile(body);
          const cur = Session.profile;
          if (existing && cur && cur.id === saved.id) Session.setProfile(saved);
          profiles = await Api.profiles();
          m.close();
          draw();
          toast(existing ? 'Profile updated' : 'Profile added');
        } catch (ex) { $('#pf-err', m.el).textContent = ex.message; }
      });
    });

    const del = $('#pf-del', m.el);
    if (del) del.onclick = async () => {
      m.close();
      if (!(await confirmDialog('Delete profile?', `"${existing.name}" and its watch history will be permanently removed.`, 'Delete'))) return;
      try {
        await Api.deleteProfile(existing.id);
        const cur = Session.profile;
        if (cur && cur.id === existing.id) Session.setProfile(null);
        profiles = await Api.profiles();
        draw();
        toast('Profile deleted');
      } catch (ex) { toast(ex.message, true); }
    };
  }

  draw();
}

/* ====================== View: Home ====================== */
async function viewHome(ctx) {
  const main = shell('home');
  main.innerHTML = loadingHtml;
  const pid = Session.profile.id;
  const [featured, resume, items] = await Promise.all([
    Api.featured(pid), Api.continueWatching(pid), Api.content({ profile_id: pid, limit: 200 }),
  ]);
  if (ctx.stale()) return;

  if (!items.length) {
    main.innerHTML = `<div class="page"><div class="empty"><b>No titles yet</b>${
      Session.user.is_admin ? 'Add some from the <a href="#/admin" style="color:var(--accent-2)">Admin dashboard</a>.' : 'Check back soon.'}</div></div>`;
    return;
  }

  const hero = featured[0] || items[0];
  const resumeEntry = resume.find((r) => r.content.id === hero.id);

  const byGenre = new Map();
  items.forEach((i) => { if (!byGenre.has(i.genre)) byGenre.set(i.genre, []); byGenre.get(i.genre).push(i); });

  main.innerHTML = `
    <section class="hero" data-bg="${esc(hero.thumbnail_url)}">
      <div class="hero-body">
        <div class="eyebrow">${featured.length ? 'Featured' : 'Now streaming'}</div>
        <h1>${esc(hero.title)}</h1>
        ${metaHtml(hero)}
        <p>${esc(hero.description)}</p>
        <div class="hero-actions">
          <a class="btn" href="#/watch/${hero.id}">▶ ${resumeEntry ? `Resume from ${fmtClock(resumeEntry.progress_seconds)}` : 'Play'}</a>
        </div>
      </div>
    </section>
    <div class="rows" id="rows">
      ${resume.length ? rowHtml('Continue Watching', resume.map((r) => cardHtml(r.content, r)).join('')) : ''}
      ${[...byGenre].map(([g, list]) => rowHtml(g, list.map((i) => cardHtml(i)).join(''))).join('')}
    </div>`;
  applyBg(main);
  bindCards($('#rows'));
}

/* ====================== View: Search ====================== */
async function viewSearch(ctx) {
  const q = decodeURIComponent(ctx.params[0] || '');
  const main = shell('');
  $('#search-input').value = q;
  main.innerHTML = loadingHtml;
  const results = await Api.content({ q, profile_id: Session.profile.id, limit: 100 });
  if (ctx.stale()) return;
  main.innerHTML = `
    <div class="page">
      <h1 class="page-title">Results for “${esc(q)}”</h1>
      <p class="page-sub">${results.length} title${results.length === 1 ? '' : 's'} found</p>
      ${results.length
        ? `<div class="grid" id="grid">${results.map((i) => cardHtml(i)).join('')}</div>`
        : '<div class="empty"><b>Nothing matched your search</b>Try a different title or keyword.</div>'}
    </div>`;
  applyBg(main);
  const grid = $('#grid');
  if (grid) bindCards(grid);
}

/* ====================== View: Watch (player + progress saving) ====================== */
async function viewWatch(ctx) {
  const id = Number(ctx.params[0]);
  const pid = Session.profile.id;
  const main = shell('');
  main.innerHTML = loadingHtml;

  let item, prog;
  try {
    [item, prog] = await Promise.all([Api.contentItem(id, pid), Api.progress(id, pid)]);
  } catch (ex) {
    if (ctx.stale()) return;
    main.innerHTML = `<div class="page"><div class="empty"><b>${esc(ex.message)}</b><a class="btn sm" href="#/home" style="margin-top:12px">Back to home</a></div></div>`;
    return;
  }
  if (ctx.stale()) return;

  main.innerHTML = `
    <section class="watch">
      <div class="player-wrap"><video id="player" controls autoplay playsinline preload="metadata"></video></div>
      <div class="watch-info">
        <h1>${esc(item.title)}</h1>
        ${metaHtml(item)}
        <p>${esc(item.description)}</p>
        <div class="save-state" id="save-state"><i></i>Your progress is saved automatically</div>
      </div>
    </section>`;

  const video = $('#player');
  video.src = item.video_url;

  const resumeAt = !prog.completed && prog.progress_seconds >= 3 ? prog.progress_seconds : 0;
  video.addEventListener('loadedmetadata', () => {
    if (resumeAt && video.duration && resumeAt < video.duration - 2) {
      video.currentTime = resumeAt;
      toast(`Resuming from ${fmtClock(resumeAt)}`);
    }
  }, { once: true });

  let hasPlayed = false;
  let last = { t: -1, at: 0 };
  const stateEl = $('#save-state');

  async function save(keepalive = false) {
    if (!hasPlayed) return; // never record a title the viewer didn't actually start
    const t = video.currentTime;
    const now = Date.now();
    if (Math.abs(t - last.t) < 0.5 && now - last.at < 1500) return; // de-duplicate pause+ended
    last = { t, at: now };
    try {
      await Api.saveProgress({
        profile_id: pid, content_id: id, progress_seconds: t,
        duration_seconds: Number.isFinite(video.duration) ? video.duration : null,
      }, keepalive);
      if (stateEl && stateEl.isConnected) stateEl.innerHTML = `<i></i>Saved at ${fmtClock(t)}`;
    } catch { /* offline: next tick will retry */ }
  }

  let lastTick = 0;
  video.addEventListener('playing', () => { hasPlayed = true; });
  video.addEventListener('timeupdate', () => {
    const now = Date.now();
    if (!video.paused && now - lastTick >= 5000) { lastTick = now; save(); }
  });
  video.addEventListener('pause', () => save());
  video.addEventListener('ended', () => save());
  video.addEventListener('error', () => toast("Couldn't load this video. Check the video URL.", true));

  const onVisibility = () => { if (document.visibilityState === 'hidden') save(true); };
  const onPageHide = () => save(true);
  document.addEventListener('visibilitychange', onVisibility);
  window.addEventListener('pagehide', onPageHide);

  // Cleanup runs when the user navigates away from the player.
  return () => {
    document.removeEventListener('visibilitychange', onVisibility);
    window.removeEventListener('pagehide', onPageHide);
    save(true);
    video.pause();
    video.removeAttribute('src');
    video.load();
  };
}

/* ====================== View: Watch history ====================== */
async function viewHistory(ctx) {
  const main = shell('history');
  main.innerHTML = loadingHtml;
  const pid = Session.profile.id;
  let rows = await Api.history(pid);
  if (ctx.stale()) return;

  function draw() {
    main.innerHTML = `
      <div class="page">
        <div class="page-head">
          <div>
            <h1 class="page-title">My History</h1>
            <p class="page-sub" style="margin:0">Everything watched on the “${esc(Session.profile.name)}” profile</p>
          </div>
          ${rows.length ? '<button class="btn ghost sm" id="clear-all">Clear history</button>' : ''}
        </div>
        ${rows.length ? `<div class="list" id="hist-list">${rows.map(rowItem).join('')}</div>`
          : '<div class="empty"><b>Nothing here yet</b>Titles you watch will show up here.</div>'}
      </div>`;
    applyBg(main);

    const list = $('#hist-list');
    if (list) list.addEventListener('click', async (e) => {
      const el = e.target.closest('[data-act]');
      if (!el) return;
      const cid = Number(el.dataset.id);
      if (el.dataset.act === 'play') { location.hash = `#/watch/${cid}`; return; }
      if (el.dataset.act === 'remove') {
        try {
          await Api.removeHistory(cid, pid);
          rows = rows.filter((r) => r.content.id !== cid);
          draw();
          toast('Removed from history');
        } catch (ex) { toast(ex.message, true); }
      }
    });
    const clear = $('#clear-all');
    if (clear) clear.addEventListener('click', async () => {
      if (!(await confirmDialog('Clear watch history?', 'This also removes everything from Continue Watching for this profile.', 'Clear all'))) return;
      try { await Api.clearHistory(pid); rows = []; draw(); toast('History cleared'); }
      catch (ex) { toast(ex.message, true); }
    });
  }

  function rowItem(r) {
    const c = r.content;
    const status = r.completed ? 'Finished' : `${Math.round(r.percent)}% watched · ${fmtClock(r.progress_seconds)} of ${fmtClock(r.duration_seconds)}`;
    return `
      <div class="list-item">
        <div class="thumb" data-act="play" data-id="${c.id}" data-bg="${esc(c.thumbnail_url)}" role="button" tabindex="0" aria-label="Play ${esc(c.title)}"></div>
        <div class="info">
          <h3>${esc(c.title)}</h3>
          <div class="s">${esc([c.release_year, c.genre, c.maturity_rating].filter(Boolean).join(' · '))}</div>
          <div class="bar ${r.completed ? 'done' : ''}"><i style="width:${r.completed ? 100 : Number(r.percent) || 0}%"></i></div>
          <div class="s">${esc(status)} · ${esc(timeAgo(r.last_watched_at))}</div>
        </div>
        <div class="actions">
          <button class="btn sm" data-act="play" data-id="${c.id}">${r.completed ? 'Watch again' : 'Resume'}</button>
          <button class="btn sm ghost" data-act="remove" data-id="${c.id}">Remove</button>
        </div>
      </div>`;
  }

  draw();
}

/* ====================== View: Admin ====================== */
async function viewAdmin(ctx) {
  const main = shell('admin');
  let tab = 'overview';
  const me = Session.user;

  function frame(inner) {
    main.innerHTML = `
      <div class="page">
        <h1 class="page-title">Admin</h1>
        <p class="page-sub">Manage the catalogue and the people who use it</p>
        <div class="tabs" style="max-width:420px;margin-bottom:22px" role="tablist">
          ${['overview', 'content', 'users'].map((t) => `<button type="button" data-tab="${t}" class="${t === tab ? 'active' : ''}" role="tab">${t[0].toUpperCase() + t.slice(1)}</button>`).join('')}
        </div>
        <div id="admin-body">${inner}</div>
      </div>`;
    $$('[data-tab]', main).forEach((b) => b.addEventListener('click', () => { tab = b.dataset.tab; show(); }));
    applyBg(main);
  }

  async function show() {
    frame(loadingHtml);
    try {
      if (tab === 'overview') await overview();
      else if (tab === 'content') await contentTab();
      else await usersTab();
    } catch (ex) { if (!ctx.stale()) toast(ex.message, true); }
  }

  async function overview() {
    const s = await Api.adminStats();
    if (ctx.stale()) return;
    frame(`
      <div class="stat-grid">
        <div class="stat"><b>${s.users}</b><span>Accounts</span></div>
        <div class="stat"><b>${s.profiles}</b><span>Profiles</span></div>
        <div class="stat"><b>${s.titles}</b><span>Titles</span></div>
        <div class="stat"><b>${s.watch_records}</b><span>Watch records</span></div>
        <div class="stat"><b>${s.total_watch_hours}</b><span>Hours watched</span></div>
      </div>
      <div class="panel">
        <h3>Most watched titles</h3>
        ${s.top_titles.length
          ? `<ul class="top-list">${s.top_titles.map((t) => `<li><div>${esc(t.title)}</div><span>${t.viewers} viewer${t.viewers === 1 ? '' : 's'} · ${fmtDur(t.watch_seconds)} watched</span></li>`).join('')}</ul>`
          : '<div class="empty" style="padding:24px"><b>No viewing activity yet</b></div>'}
      </div>`);
  }

  async function contentTab() {
    const items = await Api.content({ limit: 200 });
    if (ctx.stale()) return;
    frame(`
      <div class="toolbar">
        <span style="color:var(--muted);font-size:14px">${items.length} title${items.length === 1 ? '' : 's'}</span>
        <button class="btn" id="add-title">+ Add title</button>
      </div>
      <div class="table-wrap"><table>
        <thead><tr><th></th><th>Title</th><th>Genre</th><th>Year</th><th>Rating</th><th>Length</th><th>Featured</th><th></th></tr></thead>
        <tbody>
          ${items.map((c) => `
            <tr>
              <td><div class="mini" data-bg="${esc(c.thumbnail_url)}"></div></td>
              <td class="title-cell">${esc(c.title)}</td>
              <td>${esc(c.genre)}</td>
              <td>${esc(c.release_year ?? '—')}</td>
              <td>${esc(c.maturity_rating)}</td>
              <td>${c.duration_seconds ? fmtDur(c.duration_seconds) : '—'}</td>
              <td>${c.featured ? '<span class="tag on">Featured</span>' : ''}</td>
              <td class="act">
                <button class="btn sm ghost" data-edit="${c.id}">Edit</button>
                <button class="btn sm danger" data-del="${c.id}">Delete</button>
              </td>
            </tr>`).join('')}
        </tbody>
      </table></div>`);

    $('#add-title').onclick = () => contentForm(null, items);
    $$('[data-edit]').forEach((b) => b.onclick = () => contentForm(items.find((x) => x.id === Number(b.dataset.edit)), items));
    $$('[data-del]').forEach((b) => b.onclick = async () => {
      const c = items.find((x) => x.id === Number(b.dataset.del));
      if (!(await confirmDialog('Delete title?', `"${c.title}" and everyone's watch history for it will be permanently removed.`, 'Delete'))) return;
      try { await Api.adminDelete(c.id); toast('Title deleted'); show(); } catch (ex) { toast(ex.message, true); }
    });
  }

  function contentForm(existing, items) {
    const c = existing || {};
    const genres = [...new Set(items.map((i) => i.genre))];
    const m = openModal(`
      <h2>${existing ? 'Edit title' : 'Add title'}</h2>
      <form id="cf" novalidate>
        <label for="cf-title">Title</label>
        <input id="cf-title" name="title" maxlength="200" required value="${esc(c.title || '')}" />
        <label for="cf-desc">Description</label>
        <textarea id="cf-desc" name="description">${esc(c.description || '')}</textarea>
        <div class="row">
          <div><label for="cf-genre">Genre</label>
            <input id="cf-genre" name="genre" list="genre-list" maxlength="60" required value="${esc(c.genre || '')}" />
            <datalist id="genre-list">${genres.map((g) => `<option value="${esc(g)}">`).join('')}</datalist></div>
          <div><label for="cf-rating">Rating</label>
            <select id="cf-rating" name="maturity_rating">${RATINGS.map((r) => `<option ${r === (c.maturity_rating || 'PG') ? 'selected' : ''}>${r}</option>`).join('')}</select></div>
        </div>
        <div class="row">
          <div><label for="cf-year">Release year</label>
            <input id="cf-year" name="release_year" type="number" min="1888" max="2100" value="${esc(c.release_year ?? '')}" /></div>
          <div><label for="cf-dur">Length (seconds)</label>
            <input id="cf-dur" name="duration_seconds" type="number" min="0" value="${esc(c.duration_seconds ?? '')}" /></div>
        </div>
        <label for="cf-video">Video URL (.mp4 / .webm)</label>
        <input id="cf-video" name="video_url" type="url" required placeholder="https://…" value="${esc(c.video_url || '')}" />
        <label for="cf-thumb">Thumbnail URL</label>
        <input id="cf-thumb" name="thumbnail_url" type="url" placeholder="https://…" value="${esc(c.thumbnail_url || '')}" />
        <label class="check"><input type="checkbox" name="featured" ${c.featured ? 'checked' : ''} /> Feature on the home page</label>
        <div class="error" id="cf-err" role="alert"></div>
        <div class="modal-actions">
          <button type="button" class="btn ghost" id="cf-cancel">Cancel</button>
          <button type="submit" class="btn" id="cf-save">${existing ? 'Save changes' : 'Add title'}</button>
        </div>
      </form>`);
    const f = $('#cf', m.el);
    const v = (n) => f.elements[n];
    $('#cf-cancel', m.el).onclick = () => m.close();
    f.addEventListener('submit', async (e) => {
      e.preventDefault();
      const body = {
        title: v('title').value.trim(),
        description: v('description').value.trim(),
        genre: v('genre').value.trim(),
        release_year: v('release_year').value ? Number(v('release_year').value) : null,
        duration_seconds: v('duration_seconds').value ? Math.max(0, parseInt(v('duration_seconds').value, 10) || 0) : 0,
        maturity_rating: v('maturity_rating').value,
        video_url: v('video_url').value.trim(),
        thumbnail_url: v('thumbnail_url').value.trim(),
        featured: v('featured').checked,
      };
      const err = $('#cf-err', m.el);
      if (!body.title || !body.genre || !body.video_url) { err.textContent = 'Title, genre and video URL are required.'; return; }
      await withBusy($('#cf-save', m.el), async () => {
        try {
          if (existing) await Api.adminUpdate(existing.id, body); else await Api.adminCreate(body);
          m.close();
          toast(existing ? 'Title updated' : 'Title added');
          show();
        } catch (ex) { err.textContent = ex.message; }
      });
    });
  }

  async function usersTab() {
    const users = await Api.adminUsers();
    if (ctx.stale()) return;
    frame(`
      <div class="table-wrap"><table>
        <thead><tr><th>User</th><th>Email</th><th>Role</th><th>Profiles</th><th>Joined</th><th></th></tr></thead>
        <tbody>
          ${users.map((u) => `
            <tr>
              <td>${esc(u.username)}${u.id === me.id ? ' <span class="tag">You</span>' : ''}</td>
              <td>${esc(u.email)}</td>
              <td>${u.is_admin ? '<span class="tag on">Admin</span>' : '<span class="tag">Member</span>'}</td>
              <td>${u.profile_count}</td>
              <td>${esc(fmtDate(u.created_at))}</td>
              <td class="act">
                ${u.id === me.id ? '' : `
                  <button class="btn sm ghost" data-toggle="${u.id}">${u.is_admin ? 'Remove admin' : 'Make admin'}</button>
                  <button class="btn sm danger" data-deluser="${u.id}">Delete</button>`}
              </td>
            </tr>`).join('')}
        </tbody>
      </table></div>`);

    $$('[data-toggle]').forEach((b) => b.onclick = async () => {
      try { await Api.adminToggleAdmin(Number(b.dataset.toggle)); toast('Role updated'); show(); } catch (ex) { toast(ex.message, true); }
    });
    $$('[data-deluser]').forEach((b) => b.onclick = async () => {
      const u = users.find((x) => x.id === Number(b.dataset.deluser));
      if (!(await confirmDialog('Delete user?', `${u.email} and all of their profiles and history will be permanently removed.`, 'Delete'))) return;
      try { await Api.adminDeleteUser(u.id); toast('User deleted'); show(); } catch (ex) { toast(ex.message, true); }
    });
  }

  show();
}

/* ====================== Router ====================== */
const ROUTES = [
  { re: /^#\/login$/, view: viewAuth, public: true },
  { re: /^#\/profiles$/, view: viewProfiles },
  { re: /^#\/home$/, view: viewHome, profile: true },
  { re: /^#\/search\/(.*)$/, view: viewSearch, profile: true },
  { re: /^#\/watch\/(\d+)$/, view: viewWatch, profile: true },
  { re: /^#\/history$/, view: viewHistory, profile: true },
  { re: /^#\/admin$/, view: viewAdmin, profile: true, admin: true },
];

let routeToken = 0;
let cleanup = null;

async function route() {
  const token = ++routeToken;
  const stale = () => token !== routeToken;

  if (cleanup) { try { cleanup(); } catch { /* ignore */ } cleanup = null; }

  const signedIn = !!Session.token && !!Session.user;
  const hash = location.hash || '';
  const match = ROUTES.map((r) => ({ r, m: hash.match(r.re) })).find((x) => x.m);
  const fallback = !signedIn ? '#/login' : Session.profile ? '#/home' : '#/profiles';

  // Guards
  if (!match) return redirect(fallback);
  const { r, m } = match;
  if (!r.public && !signedIn) return redirect('#/login');
  if (r.public && signedIn) return redirect(fallback);
  if (r.profile && !Session.profile) return redirect('#/profiles');
  if (r.admin && !(Session.user && Session.user.is_admin)) return redirect('#/home');

  window.scrollTo(0, 0);
  try {
    const result = await r.view({ params: m.slice(1), stale });
    if (typeof result === 'function') {
      if (stale()) result(); else cleanup = result;
    }
  } catch (ex) {
    if (stale()) return;
    if (ex.status === 404 && /profile/i.test(ex.message)) { // saved profile no longer exists
      Session.setProfile(null);
      return redirect('#/profiles');
    }
    const main = $('#main');
    if (main) {
      main.innerHTML = `<div class="page"><div class="empty"><b>Something went wrong</b>${esc(ex.message)}<br>
        <button class="btn sm" id="retry" style="margin-top:14px">Try again</button></div></div>`;
      $('#retry').onclick = route;
    } else {
      toast(ex.message, true);
    }
  }
}

function redirect(hash) {
  if (location.hash === hash) { route(); return; }
  location.hash = hash; // triggers hashchange -> route()
}

window.addEventListener('hashchange', route);
route();
