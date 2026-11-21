/* Thin wrapper around fetch() for the StreamReel API. */
class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

const Session = {
  get token() { return localStorage.getItem('sr_token'); },
  get user() { try { return JSON.parse(localStorage.getItem('sr_user')); } catch { return null; } },
  get profile() { try { return JSON.parse(localStorage.getItem('sr_profile')); } catch { return null; } },
  setAuth(token, user) { localStorage.setItem('sr_token', token); localStorage.setItem('sr_user', JSON.stringify(user)); },
  setProfile(p) { p ? localStorage.setItem('sr_profile', JSON.stringify(p)) : localStorage.removeItem('sr_profile'); },
  clear() { ['sr_token', 'sr_user', 'sr_profile'].forEach((k) => localStorage.removeItem(k)); },
};

function errorMessage(data, fallback) {
  const d = data && data.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d) && d.length) {
    // FastAPI validation errors -> "field: message"
    return d.map((e) => `${(e.loc || []).slice(1).join('.') || 'input'}: ${(e.msg || '').replace(/^Value error, /, '')}`).join('; ');
  }
  return fallback;
}

async function request(path, { method = 'GET', body, keepalive = false } = {}) {
  const headers = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const hadToken = !!Session.token;
  if (hadToken) headers.Authorization = `Bearer ${Session.token}`;

  let res;
  try {
    res = await fetch('/api' + path, { method, headers, keepalive, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError('Cannot reach the server. Is it running?', 0);
  }

  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }

  if (!res.ok) {
    if (res.status === 401 && hadToken) {
      // Token expired/invalid: drop session and go to login.
      Session.clear();
      location.hash = '#/login';
    }
    throw new ApiError(errorMessage(data, `Request failed (${res.status})`), res.status);
  }
  return data;
}

const qs = (params) => {
  const u = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== '') u.set(k, v); });
  const s = u.toString();
  return s ? `?${s}` : '';
};

const Api = {
  // auth
  register: (email, username, password) => request('/auth/register', { method: 'POST', body: { email, username, password } }),
  login: (email, password) => request('/auth/login', { method: 'POST', body: { email, password } }),
  me: () => request('/auth/me'),
  // profiles
  profiles: () => request('/profiles'),
  createProfile: (p) => request('/profiles', { method: 'POST', body: p }),
  updateProfile: (id, p) => request(`/profiles/${id}`, { method: 'PUT', body: p }),
  deleteProfile: (id) => request(`/profiles/${id}`, { method: 'DELETE' }),
  // content
  content: (params = {}) => request('/content' + qs(params)),
  featured: (profile_id) => request('/content/featured' + qs({ profile_id })),
  contentItem: (id, profile_id) => request(`/content/${id}` + qs({ profile_id })),
  // watch history
  saveProgress: (body, keepalive = false) => request('/history/progress', { method: 'POST', body, keepalive }),
  progress: (content_id, profile_id) => request(`/history/progress/${content_id}` + qs({ profile_id })),
  continueWatching: (profile_id) => request('/history/continue-watching' + qs({ profile_id })),
  history: (profile_id) => request('/history' + qs({ profile_id })),
  removeHistory: (content_id, profile_id) => request(`/history/${content_id}` + qs({ profile_id }), { method: 'DELETE' }),
  clearHistory: (profile_id) => request('/history' + qs({ profile_id }), { method: 'DELETE' }),
  // admin
  adminStats: () => request('/admin/stats'),
  adminCreate: (c) => request('/admin/content', { method: 'POST', body: c }),
  adminUpdate: (id, c) => request(`/admin/content/${id}`, { method: 'PUT', body: c }),
  adminDelete: (id) => request(`/admin/content/${id}`, { method: 'DELETE' }),
  adminUsers: () => request('/admin/users'),
  adminToggleAdmin: (id) => request(`/admin/users/${id}/admin`, { method: 'PATCH' }),
  adminDeleteUser: (id) => request(`/admin/users/${id}`, { method: 'DELETE' }),
};
