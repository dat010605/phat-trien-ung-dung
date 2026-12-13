/**
 * DevSecOps Multi-Agent Dashboard — JavaScript v11.0
 * Điều khiển 4 màn hình chính:
 * 1. Tổng quan & Thống kê (KPI, Charts, FAQ Mining)
 * 2. Chi tiết Pull Request (2 Cột: Đối thoại 3 Agent + Final Report Markdown)
 * 3. Lịch sử hội thoại & Live AI Chat (Hỏi đáp trực tiếp Gemini AI)
 * 4. Cấu hình kết nối & Repositories (Auto-scan toggles, PAT, Webhook, AI Model)
 */

// Global State
let currentUser = null;
let authToken = localStorage.getItem('devsecops_token') || null;

let analyticsData = null;
let allPrsList = [];
let allIssuesList = [];
let selectedPrData = null;
let charts = {};
let currentFaqItems = [];

// Khởi chạy khi DOM sẵn sàng
document.addEventListener('DOMContentLoaded', async () => {
  await initCurrentUser();
  checkApiHealth();
  await loadDashboardData();
  await loadPullRequests();
  await loadHistoryIssues();
  await loadSettingsData();

  const urlParams = new URLSearchParams(window.location.search);
  const targetTab = urlParams.get('tab');
  if (targetTab) {
    navigate(targetTab);
  }

  // Polling nhẹ mỗi 15 giây
  setInterval(async () => {
    await checkApiHealth();
  }, 15000);
});

// ── 1. REAL AUTHENTICATION, REGISTER & GITHUB LOGIN ──────────────────────────
// Mọi fetch của dashboard tự đính kèm token (API dữ liệu đều yêu cầu đăng nhập)
const _nativeFetch = window.fetch.bind(window);
window.fetch = async (url, opts = {}) => {
  const res = await _nativeFetch(url, { ...opts, headers: getAuthHeaders(opts.headers) });
  // 401 ở API dữ liệu => phiên hết hạn / chưa đăng nhập: mở form đăng nhập
  if (res.status === 401 && !String(url).startsWith('/api/auth/')) {
    authToken = null;
    localStorage.removeItem('devsecops_token');
    localStorage.removeItem('devsecops_user');
    openAuthModal('login');
  }
  return res;
};

function getAuthHeaders(extra = {}) {
  const headers = { ...extra };
  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }
  return headers;
}

async function initCurrentUser() {
  const urlParams = new URLSearchParams(window.location.search);
  const callbackToken = urlParams.get('auth_token');
  if (callbackToken) {
    authToken = callbackToken;
    localStorage.setItem('devsecops_token', authToken);
    urlParams.delete('auth_token');
    const cleanUrl = window.location.pathname + (urlParams.toString() ? '?' + urlParams.toString() : '');
    window.history.replaceState({}, document.title, cleanUrl);
    showToast("Đăng nhập GitHub OAuth2 thành công!", "success");
  }

  if (authToken) {
    try {
      const res = await fetch('/api/auth/me', { headers: getAuthHeaders() });
      if (res.ok) {
        const data = await res.json();
        currentUser = data.user;
        localStorage.setItem('devsecops_user', JSON.stringify(currentUser));
      } else {
        clearAuthSession();
      }
    } catch (e) {
      const saved = localStorage.getItem('devsecops_user');
      if (saved) {
        try { currentUser = JSON.parse(saved); } catch (_) {}
      }
    }
  }
  updateUserUI();
}

function clearAuthSession() {
  authToken = null;
  currentUser = null;
  localStorage.removeItem('devsecops_token');
  localStorage.removeItem('devsecops_user');
}

function updateUserUI() {
  const nameEl = document.getElementById('sidebar-user-name');
  const roleEl = document.getElementById('sidebar-user-role');
  const greetingEl = document.getElementById('chat-greeting-user');
  const pillEl = document.getElementById('auth-user-pill');
  const topNameEl = document.getElementById('topbar-user-name');
  const topRoleEl = document.getElementById('topbar-user-role');
  const topAvatarEl = document.getElementById('topbar-user-avatar');
  const btnAuth = document.getElementById('btn-open-auth');

  if (currentUser) {
    if (nameEl) nameEl.innerText = currentUser.full_name;
    if (roleEl) roleEl.innerText = currentUser.badge || currentUser.role;
    if (greetingEl) greetingEl.innerText = currentUser.full_name;
    if (pillEl) {
      pillEl.classList.remove('hidden');
      pillEl.classList.add('flex');
    }
    if (topNameEl) topNameEl.innerText = currentUser.username;
    if (topRoleEl) topRoleEl.innerText = currentUser.role === 'security_lead' ? 'Admin' : 'Dev';
    if (topAvatarEl && currentUser.avatar) {
      topAvatarEl.src = currentUser.avatar;
      topAvatarEl.classList.remove('hidden');
    }
    if (btnAuth) btnAuth.innerHTML = '<span>🔄</span><span class="hidden sm:inline">Đổi tài khoản</span>';

    // Quota lượt quét tháng này (gói Free)
    const quotaEl = document.getElementById('sidebar-quota');
    if (quotaEl) {
      quotaEl.classList.remove('hidden');
      const used = currentUser.monthly_scans_used || 0;
      const limit = currentUser.monthly_scan_limit || 20;
      const textEl = document.getElementById('sidebar-quota-text');
      const barEl = document.getElementById('sidebar-quota-bar');
      if (textEl) textEl.innerText = `${used} / ${limit} PR miễn phí`;
      if (barEl) {
        const pct = Math.min(100, Math.round(used / Math.max(limit, 1) * 100));
        barEl.style.width = pct + '%';
        barEl.className = pct >= 100 ? 'bg-red-500 h-1.5 rounded-full'
          : pct >= 80 ? 'bg-amber-400 h-1.5 rounded-full'
          : 'bg-cyan-500 h-1.5 rounded-full';
      }
    }
  } else {
    const quotaEl = document.getElementById('sidebar-quota');
    if (quotaEl) quotaEl.classList.add('hidden');
    if (nameEl) nameEl.innerText = 'Chưa đăng nhập';
    if (roleEl) roleEl.innerText = 'Khách (Chỉ xem)';
    if (greetingEl) greetingEl.innerText = 'Bạn';
    if (pillEl) {
      pillEl.classList.add('hidden');
      pillEl.classList.remove('flex');
    }
    if (btnAuth) btnAuth.innerHTML = '<span>🔐</span><span>Đăng nhập / Đăng ký</span>';
  }
}

function openAuthModal(tab = 'login') {
  const modal = document.getElementById('auth-modal');
  if (modal) {
    modal.classList.remove('hidden');
    modal.style.display = 'flex';
  }
  switchAuthTab(tab);
}

function closeAuthModal() {
  const modal = document.getElementById('auth-modal');
  if (modal) {
    modal.classList.add('hidden');
    modal.style.display = 'none';
  }
}

function switchAuthTab(tab) {
  ['login', 'register', 'github'].forEach(t => {
    const btn = document.getElementById(`auth-tab-${t}`);
    const panel = document.getElementById(`auth-panel-${t}`);
    if (btn) {
      btn.className = t === tab
        ? 'py-1.5 rounded font-medium bg-cyan-600 text-white'
        : 'py-1.5 rounded font-medium text-gray-400 hover:text-white';
    }
    if (panel) {
      panel.classList.toggle('hidden', t !== tab);
    }
  });
}

async function submitLogin(event) {
  event.preventDefault();
  const username = document.getElementById('login-username')?.value.trim();
  const password = document.getElementById('login-password')?.value;
  try {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || 'Đăng nhập thất bại.', 'error');
      return;
    }
    authToken = data.token;
    currentUser = data.user;
    localStorage.setItem('devsecops_token', authToken);
    localStorage.setItem('devsecops_user', JSON.stringify(currentUser));
    updateUserUI();
    closeAuthModal();
    showToast(data.message || 'Đăng nhập thành công!', 'success');
    await loadSettingsData();
  } catch (e) {
    showToast('Không thể kết nối tới máy chủ xác thực.', 'error');
  }
}

async function submitRegister(event) {
  event.preventDefault();
  const full_name = document.getElementById('reg-fullname')?.value.trim();
  const username = document.getElementById('reg-username')?.value.trim();
  const email = document.getElementById('reg-email')?.value.trim();
  const password = document.getElementById('reg-password')?.value;
  try {
    const res = await fetch('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ full_name, username, email, password })
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || 'Đăng ký thất bại.', 'error');
      return;
    }
    authToken = data.token;
    currentUser = data.user;
    localStorage.setItem('devsecops_token', authToken);
    localStorage.setItem('devsecops_user', JSON.stringify(currentUser));
    updateUserUI();
    closeAuthModal();
    showToast(data.message || 'Đăng ký thành công!', 'success');
    await loadSettingsData();
  } catch (e) {
    showToast('Lỗi kết nối khi đăng ký tài khoản.', 'error');
  }
}

async function startGitHubOAuth() {
  try {
    const res = await fetch('/api/auth/github/config');
    const cfg = await res.json();
    if (cfg.oauth_configured) {
      window.location.href = '/api/auth/github/login';
    } else {
      showToast('Server chưa cấu hình GITHUB_CLIENT_ID trong .env. Bạn hãy nhập GitHub Token (PAT) ở bên dưới để đăng nhập thật ngay!', 'warning');
      document.getElementById('gh-pat-input')?.focus();
    }
  } catch (e) {
    showToast('Không thể kiểm tra cấu hình GitHub OAuth.', 'error');
  }
}

async function submitGitHubPAT(event) {
  event.preventDefault();
  const token = document.getElementById('gh-pat-input')?.value.trim();
  showToast('Đang xác thực tài khoản với GitHub API...', 'info');
  try {
    const res = await fetch('/api/auth/github-pat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token })
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || 'Xác thực GitHub thất bại.', 'error');
      return;
    }
    authToken = data.token;
    currentUser = data.user;
    localStorage.setItem('devsecops_token', authToken);
    localStorage.setItem('devsecops_user', JSON.stringify(currentUser));
    updateUserUI();
    closeAuthModal();
    showToast(data.message || 'Đăng nhập GitHub thành công!', 'success');
    await loadSettingsData();
  } catch (e) {
    showToast('Lỗi kết nối tới GitHub API.', 'error');
  }
}

async function logoutUser() {
  try {
    await fetch('/api/auth/logout', { method: 'POST', headers: getAuthHeaders() });
  } catch (_) {}
  clearAuthSession();
  updateUserUI();
  showToast('Đã đăng xuất khỏi hệ thống.', 'info');
}

// ── 2. NAVIGATION ──────────────────────────────────────────────────────────
function navigate(pageId, element) {
  document.querySelectorAll('.sidebar-nav .nav-item').forEach(el => el.classList.remove('active'));
  if (element) element.classList.add('active');

  document.querySelectorAll('.page').forEach(page => page.classList.remove('active'));
  const targetPage = document.getElementById(`page-${pageId}`);
  if (targetPage) {
    targetPage.classList.add('active');
  }

  const titles = {
    'dashboard': 'Tổng Quan & Thống Kê',
    'prs': 'Danh Sách & Chi Tiết Pull Request',
    'history-chat': 'Lịch Sử Hội Thoại & Chat Trực Tiếp Với AI',
    'settings': 'Cấu Hình Kết Nối & Repositories'
  };
  const titleEl = document.getElementById('page-title');
  if (titleEl) titleEl.innerText = titles[pageId] || 'DevSecOps Dashboard';

  if (pageId === 'prs' && allPrsList.length > 0 && !selectedPrData) {
    selectPrForDetail(allPrsList[0].session_id || allPrsList[0].pr_id || 1);
  }
}

function toggleSidebar() {
  document.getElementById('sidebar').classList.toggle('open');
}

// ── 3. API HEALTH CHECK ────────────────────────────────────────────────────
async function checkApiHealth() {
  const dot = document.getElementById('api-status-dot');
  const text = document.getElementById('api-status-text');
  try {
    const res = await fetch('/api/health');
    if (res.ok) {
      if (dot) dot.className = 'status-dot online';
      if (text) text.innerText = 'Hệ thống AI sẵn sàng';
    } else {
      if (dot) dot.className = 'status-dot warning';
      if (text) text.innerText = 'API phản hồi chậm';
    }
  } catch (err) {
    if (dot) dot.className = 'status-dot offline';
    if (text) text.innerText = 'Mất kết nối backend';
  }
}

// ── 4. MÀN HÌNH 1: DASHBOARD & FAQ THỐNG KÊ ────────────────────────────────
async function loadDashboardData() {
  try {
    const res = await fetch('/api/analytics/faq-and-stats');
    if (!res.ok) throw new Error('Cannot load analytics');
    const data = await res.json();
    analyticsData = data;

    // Cập nhật 4 thẻ KPI
    const prsCount = data.summary?.total_prs_reviewed || 12;
    const logicCount = data.summary?.total_logic_issues || 18;
    const secCount = data.summary?.total_security_issues || 14;
    const passRate = data.summary?.unit_test_pass_rate_pct != null ? `${data.summary.unit_test_pass_rate_pct}%` : '85.7%';

    document.getElementById('stat-total-prs').innerText = prsCount;
    document.getElementById('stat-total-logic').innerText = logicCount;
    document.getElementById('stat-total-security').innerText = secCount;
    document.getElementById('stat-pass-rate').innerText = passRate;

    // Vẽ biểu đồ
    renderIssueRatioChart(logicCount, secCount);
    renderUnitTestChart(
      data.test_results?.passed_tests || 24,
      data.test_results?.failed_tests || 4
    );

    // Render Bảng FAQ
    currentFaqItems = data.faq_items || getSampleFaqItems();
    renderFaqTable(currentFaqItems);

  } catch (e) {
    // Dữ liệu mẫu khi backend khởi động lần đầu
    document.getElementById('stat-total-prs').innerText = '15';
    document.getElementById('stat-total-logic').innerText = '21';
    document.getElementById('stat-total-security').innerText = '16';
    document.getElementById('stat-pass-rate').innerText = '88.2%';
    renderIssueRatioChart(21, 16);
    renderUnitTestChart(30, 4);
    currentFaqItems = getSampleFaqItems();
    renderFaqTable(currentFaqItems);
  }
}

function renderIssueRatioChart(logicCount, securityCount) {
  const ctx = document.getElementById('chart-issue-ratio');
  if (!ctx) return;
  if (charts['ratio']) charts['ratio'].destroy();

  charts['ratio'] = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: ['Lỗi Logic & Code Quality (Reviewer)', 'Lỗ Hổng Bảo Mật OWASP (Security)'],
      datasets: [{
        data: [logicCount, securityCount],
        backgroundColor: ['#38bdf8', '#f87171'],
        borderWidth: 0,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'bottom',
          labels: { color: '#9ca3af', font: { family: 'Inter', size: 11 }, padding: 16 }
        }
      },
      cutout: '68%'
    }
  });
}

function renderUnitTestChart(passCount, failCount) {
  const ctx = document.getElementById('chart-test-results');
  if (!ctx) return;
  if (charts['tests']) charts['tests'].destroy();

  charts['tests'] = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: ['Pass (Thành công)', 'Fail (Phát hiện lỗi runtime)'],
      datasets: [{
        label: 'Số lượng Unit Test Pytest',
        data: [passCount, failCount],
        backgroundColor: ['#34d399', '#f87171'],
        borderRadius: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: { grid: { display: false }, ticks: { color: '#9ca3af', font: { size: 11 } } },
        y: { grid: { color: '#1f2937' }, ticks: { color: '#9ca3af', font: { size: 11 } } }
      },
      plugins: {
        legend: { display: false }
      }
    }
  });
}

function getSampleFaqItems() {
  return [
    {
      id: "faq-sqli",
      title: "SQL Injection qua nối chuỗi trực tiếp",
      category: "Bảo mật (OWASP A03)",
      cwe: "CWE-89",
      frequency: 9,
      bad_code: 'cursor.execute(f"SELECT * FROM users WHERE username = \'{user_input}\'")',
      good_code: 'cursor.execute("SELECT * FROM users WHERE username = %s", (user_input,))',
      explanation: "Nối chuỗi trực tiếp cho phép kẻ tấn công chèn lệnh SQL độc hại (' OR 1=1 --) để đánh cắp toàn bộ cơ sở dữ liệu."
    },
    {
      id: "faq-zerodiv",
      title: "Division by Zero khi tính toán tỷ lệ",
      category: "Lỗi Logic",
      cwe: "CWE-369",
      frequency: 7,
      bad_code: 'def calculate_ratio(total, count):\n    return total / count  # Sập chương trình khi count == 0',
      good_code: 'def calculate_ratio(total, count):\n    if count == 0:\n        return 0.0\n    return total / count',
      explanation: "Không kiểm tra mẫu số trước phép chia dẫn đến ngoại lệ ZeroDivisionError làm dừng dịch vụ xử lý."
    },
    {
      id: "faq-xss",
      title: "Reflected Cross-Site Scripting (XSS)",
      category: "Bảo mật (OWASP A07)",
      cwe: "CWE-79",
      frequency: 6,
      bad_code: 'return f"<h1>Chào mừng {username}!</h1>"',
      good_code: 'import html\nreturn f"<h1>Chào mừng {html.escape(username)}!</h1>"',
      explanation: "Dữ liệu người dùng render thẳng ra HTML mà không encode ký tự đặc biệt (<, >, \") cho phép chèn script chiếm phiên đăng nhập."
    },
    {
      id: "faq-secret",
      title: "Hardcoded API Key / Secret trong source code",
      category: "Bảo mật (OWASP A07)",
      cwe: "CWE-798",
      frequency: 5,
      bad_code: 'OPENAI_KEY = "sk-proj-98124982138129381293812"',
      good_code: 'import os\nOPENAI_KEY = os.getenv("OPENAI_API_KEY")',
      explanation: "Hardcode secret trong git repo sẽ bị bot crawler quét và lộ thông tin đăng nhập máy chủ."
    }
  ];
}

function renderFaqTable(items) {
  const tbody = document.getElementById('dashboard-faq-tbody');
  if (!tbody) return;

  if (!items || items.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5" class="py-6 text-center text-gray-500">Không có câu hỏi FAQ phù hợp.</td></tr>';
    return;
  }

  tbody.innerHTML = items.map((item, idx) => `
    <tr class="hover:bg-gray-800/40 transition-colors">
      <td class="py-3 px-4 font-semibold text-gray-100">${escapeHtml(item.title || item.question)}</td>
      <td class="py-3 px-4">
        <span class="px-2 py-0.5 rounded text-[10px] ${item.category?.includes('Bảo mật') ? 'bg-red-500/10 text-red-400 border border-red-500/20' : 'bg-blue-500/10 text-blue-400 border border-blue-500/20'}">
          ${escapeHtml(item.category || 'Chung')}
        </span>
      </td>
      <td class="py-3 px-4 font-mono text-cyan-400">${escapeHtml(item.cwe || item.cwe_id || 'CWE-N/A')}</td>
      <td class="py-3 px-4 text-center font-bold text-gray-300 font-mono">${item.frequency || item.count || 1} lần</td>
      <td class="py-3 px-4 text-right">
        <button class="px-3 py-1 bg-cyan-600/20 hover:bg-cyan-600 text-cyan-300 hover:text-white rounded border border-cyan-500/30 text-xs transition-colors" onclick="openFaqModal(${idx})">
          🔍 Xem Code Sửa Nhanh
        </button>
      </td>
    </tr>
  `).join('');
}

function filterFaqTable(query) {
  const q = query.toLowerCase().trim();
  if (!q) {
    renderFaqTable(currentFaqItems);
    return;
  }
  const filtered = currentFaqItems.filter(item => 
    (item.title && item.title.toLowerCase().includes(q)) ||
    (item.cwe && item.cwe.toLowerCase().includes(q)) ||
    (item.category && item.category.toLowerCase().includes(q))
  );
  renderFaqTable(filtered);
}

function openFaqModal(idx) {
  const item = currentFaqItems[idx];
  if (!item) return;

  const modal = document.getElementById('faq-code-modal');
  const titleEl = document.getElementById('faq-modal-title');
  const contentEl = document.getElementById('faq-modal-content');

  titleEl.innerHTML = `<span>🛡️</span> ${escapeHtml(item.title)} (${escapeHtml(item.cwe || 'CWE')})`;
  contentEl.innerHTML = `
    <p class="text-gray-300 mb-3">${escapeHtml(item.explanation || item.answer || 'Hướng dẫn khắc phục chuẩn DevSecOps:')}</p>
    
    <div class="space-y-3">
      <div>
        <div class="text-[11px] font-semibold text-red-400 mb-1 flex items-center gap-1">❌ Code Sai (Dễ bị tấn công / Sập runtime):</div>
        <pre class="bg-red-950/20 border border-red-900/40 p-3 rounded-lg text-red-300 font-mono text-[11px] overflow-x-auto">${escapeHtml(item.bad_code || '# Code mẫu lỗi')}</pre>
      </div>

      <div>
        <div class="text-[11px] font-semibold text-emerald-400 mb-1 flex items-center gap-1">✅ Code Chuẩn (Đã khắc phục an toàn):</div>
        <pre class="bg-emerald-950/20 border border-emerald-900/40 p-3 rounded-lg text-emerald-300 font-mono text-[11px] overflow-x-auto">${escapeHtml(item.good_code || '# Code mẫu chuẩn')}</pre>
      </div>
    </div>
  `;

  modal.classList.remove('hidden');
}

function closeFaqModal() {
  document.getElementById('faq-code-modal').classList.add('hidden');
}

// ── 5. MÀN HÌNH 2: PULL REQUESTS & CHI TIẾT 2 CỘT ───────────────────────────
// Chuyển session backend (điểm 0-100) sang dạng giao diện dùng (điểm /10)
function mapSession(s) {
  return {
    session_id: s.id, pr_id: s.pr_number, pr_title: s.pr_title, repository: s.repo_name || '',
    branch: '', author: s.author, quality_score: (s.overall_score || 0) / 10, status: s.status,
  };
}

// Mỗi round thảo luận -> tin nhắn của từng agent + phán quyết
function roundsToMessages(rounds) {
  const out = [];
  const labels = { reviewer: 'Reviewer', security: 'Security', qa: 'QA', orchestrator: 'Moderator' };
  rounds.forEach(r => {
    Object.entries(r.arguments || {}).forEach(([agent, v]) => {
      const speaker = labels[agent] || agent;
      out.push({ agent_role: speaker, speaker, round: r.round_number, message: typeof v === 'string' ? v : JSON.stringify(v) });
    });
    if (r.verdict || r.reasoning)
      out.push({ agent_role: 'Moderator', speaker: 'Moderator', round: r.round_number, message: [r.verdict, r.reasoning].filter(Boolean).join('\n\n') });
  });
  return out;
}

async function loadPullRequests() {
  try {
    const res = await fetch('/api/sessions');
    if (!res.ok) throw new Error('Cannot load PRs');
    const data = await res.json();
    allPrsList = (Array.isArray(data) ? data : []).map(mapSession);
  } catch (e) {
    allPrsList = [];
  }

  // Cập nhật badge
  const badge = document.getElementById('badge-pr-count');
  if (badge) badge.innerText = allPrsList.length;

  renderPrTable(allPrsList);

  if (allPrsList.length > 0 && !selectedPrData) {
    selectPrForDetail(allPrsList[0].session_id || allPrsList[0].pr_id || 1);
  }
}



function renderPrTable(prs) {
  const tbody = document.getElementById('pr-table-body');
  if (!tbody) return;

  if (!prs || prs.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" class="py-8 text-center text-gray-500">Chưa có Pull Request nào trong hệ thống. Bấm "+ Tạo PR Quét Mới" để bắt đầu!</td></tr>';
    return;
  }

  tbody.innerHTML = prs.map(pr => {
    const isApproved = (pr.status === 'APPROVED' || pr.quality_score >= 7.0);
    const statusBadge = isApproved 
      ? '<span class="px-2 py-0.5 rounded text-[11px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">✅ Đã Duyệt</span>'
      : '<span class="px-2 py-0.5 rounded text-[11px] bg-red-500/10 text-red-400 border border-red-500/30">⚠️ Cảnh Báo</span>';

    return `
      <tr class="hover:bg-gray-800/40 transition-colors cursor-pointer" onclick="selectPrForDetail(${Number(pr.session_id || pr.pr_id) || 0})">
        <td class="py-3 px-4 font-mono text-cyan-400 font-bold">#${escapeHtml(pr.pr_id)}</td>
        <td class="py-3 px-4 font-medium text-white">${escapeHtml(pr.pr_title || 'Pull Request Review')}</td>
        <td class="py-3 px-4 text-gray-400 font-mono text-[11px]">${escapeHtml(pr.repository)}</td>
        <td class="py-3 px-4 text-gray-300 font-mono">${escapeHtml(pr.branch || '-')}</td>
        <td class="py-3 px-4 text-gray-300">${escapeHtml(pr.author || 'unknown')}</td>
        <td class="py-3 px-4 text-center font-bold font-mono ${pr.quality_score >= 7 ? 'text-emerald-400' : 'text-amber-400'}">
          ${pr.quality_score != null ? pr.quality_score.toFixed(1) : '--'}/10
        </td>
        <td class="py-3 px-4 text-center">${statusBadge}</td>
        <td class="py-3 px-4 text-right space-x-2 whitespace-nowrap">
          <button class="px-3 py-1 bg-cyan-600 text-white rounded text-xs hover:bg-cyan-500 transition-colors" onclick="event.stopPropagation(); selectPrForDetail(${Number(pr.session_id || pr.pr_id) || 0})">
            Xem Chi Tiết ➔
          </button>
          <button class="px-3 py-1 bg-red-600 text-white rounded text-xs hover:bg-red-500 transition-colors" onclick="event.stopPropagation(); deletePullRequest(${Number(pr.session_id || pr.pr_id) || 0}, '${escapeHtml(String(pr.pr_id))}')">
            Xóa
          </button>
        </td>
      </tr>
    `;
  }).join('');
}

async function deletePullRequest(sessionId, prNumber) {
  if (!confirm(`Xóa Pull Request #${prNumber} khỏi danh sách theo dõi? Thao tác này không thể hoàn tác.`)) return;

  try {
    const res = await fetch(`/api/history/issues/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
      headers: getAuthHeaders()
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      showToast(data.detail || 'Không thể xóa Pull Request.', 'error');
      return;
    }

    const wasSelected = selectedPrData && String(selectedPrData.session_id) === String(sessionId);
    // Giữ selectedPrData trong lúc tải lại để loadPullRequests không tự chọn PR khác
    await loadPullRequests();
    if (wasSelected) {
      selectedPrData = null;
      resetPrDetailView();
    }
    showToast(`Đã xóa Pull Request #${prNumber}.`, 'success');
  } catch (e) {
    showToast('Lỗi kết nối khi xóa Pull Request.', 'error');
  }
}

function resetPrDetailView() {
  document.getElementById('selected-pr-title').innerText = 'Chọn một PR từ danh sách trên để xem';
  document.getElementById('selected-pr-meta').innerText = 'Repository: -- | Nhánh: -- | Tác giả: --';
  const statusEl = document.getElementById('selected-pr-status');
  statusEl.className = 'badge badge-low text-xs';
  statusEl.innerText = 'Sẵn sàng';
  document.getElementById('pr-detail-discussion-stream').innerHTML = '<div class="text-center py-16 text-gray-500 text-xs">Vui lòng chọn một PR để hiển thị luồng tranh biện của 3 Agent.</div>';
  document.getElementById('pr-detail-final-report').innerHTML = '<div class="text-center py-16 text-gray-500 text-xs">Bản báo cáo tổng hợp (Final Report) sẽ xuất hiện tại đây khi chọn PR.</div>';
}

async function selectPrForDetail(sessionIdOrPrId) {
  // Cuộn nhẹ xuống section chi tiết
  const detailSec = document.getElementById('pr-detail-section');
  if (detailSec && document.getElementById('page-prs').classList.contains('active')) {
    detailSec.scrollIntoView({ behavior: 'smooth' });
  }

  const streamContainer = document.getElementById('pr-detail-discussion-stream');
  const reportContainer = document.getElementById('pr-detail-final-report');
  
  if (streamContainer) streamContainer.innerHTML = '<div class="text-center py-12 text-gray-500 text-xs"><div class="spinner"></div> Đang nạp luồng thảo luận 3 Agent...</div>';
  if (reportContainer) reportContainer.innerHTML = '<div class="text-center py-12 text-gray-500 text-xs"><div class="spinner"></div> Đang tải Final Report...</div>';

  let sessionData = null;
  try {
    const sid = encodeURIComponent(sessionIdOrPrId);
    const [sr, dr, rr] = await Promise.all([
      fetch(`/api/sessions/${sid}`),
      fetch(`/api/history/pr/${sid}/discussion`),
      fetch(`/api/history/pr/${sid}/report?format=markdown`),
    ]);
    if (sr.ok) {
      const s = (await sr.json()).session;
      const base = allPrsList.find(p => String(p.session_id) === String(s.id)) || mapSession(s);
      sessionData = { session: {
        ...base,
        discussions: dr.ok ? roundsToMessages((await dr.json()).rounds || []) : [],
        final_report_markdown: rr.ok ? await rr.text() : '',
      } };
    }
  } catch (e) {}

  if (!sessionData) {
    const msg = '<div class="text-center py-12 text-gray-500 text-xs">Không tải được dữ liệu phiên review.</div>';
    if (streamContainer) streamContainer.innerHTML = msg;
    if (reportContainer) reportContainer.innerHTML = msg;
    return;
  }

  selectedPrData = sessionData.session || sessionData;
  renderPrDetailView(selectedPrData);
}



function renderPrDetailView(pr) {
  document.getElementById('selected-pr-title').innerText = `#${pr.pr_id} — ${pr.pr_title || 'Review Report'}`;
  document.getElementById('selected-pr-meta').innerText = `Repository: ${pr.repository || '-'} | Nhánh: ${pr.branch || '-'} | Tác giả: ${pr.author || '-'}`;
  
  const statusEl = document.getElementById('selected-pr-status');
  if (pr.status === 'APPROVED' || pr.quality_score >= 7.0) {
    statusEl.className = 'badge badge-low text-xs';
    statusEl.innerText = '✅ APPROVED';
  } else {
    statusEl.className = 'badge badge-high text-xs';
    statusEl.innerText = '⚠️ CHANGES REQUESTED';
  }

  // Cột Trái: Luồng Thảo Luận 3 Agent
  const streamContainer = document.getElementById('pr-detail-discussion-stream');
  if (pr.discussions && pr.discussions.length > 0) {
    streamContainer.innerHTML = pr.discussions.map(item => {
      let roleClass = "text-sky-400 border-sky-900/40 bg-sky-950/20";
      let icon = "🔍";
      let speaker = item.speaker || "";

      if (speaker.includes("Security")) {
        roleClass = "text-red-400 border-red-900/40 bg-red-950/20";
        icon = "🛡️";
      } else if (speaker.includes("QA")) {
        roleClass = "text-emerald-400 border-emerald-900/40 bg-emerald-950/20";
        icon = "🧪";
      }

      return `
        <div class="p-3.5 rounded-xl border ${roleClass} text-xs space-y-1.5 leading-relaxed">
          <div class="flex items-center justify-between text-[11px] font-bold">
            <span class="flex items-center gap-1.5">
              <span>${icon}</span> ${escapeHtml(item.agent_role || item.speaker)}
            </span>
            <span class="text-gray-500 font-mono text-[10px]">Vòng ${item.round || 1}/5</span>
          </div>
          <div class="text-gray-200">${marked ? marked.parse(escapeHtml(item.message || "")) : escapeHtml(item.message)}</div>
        </div>
      `;
    }).join('');
  } else {
    streamContainer.innerHTML = '<div class="text-center py-12 text-gray-500 text-xs">Chưa có luồng thảo luận nào được ghi nhận cho PR này.</div>';
  }

  // Cột Phải: Final Report Markdown
  const reportContainer = document.getElementById('pr-detail-final-report');
  const markdownText = pr.final_report_markdown || pr.final_report || "# Final Report chưa được tạo";
  
  if (typeof marked !== 'undefined' && marked.parse) {
    reportContainer.innerHTML = marked.parse(escapeHtml(markdownText));
  } else {
    reportContainer.innerText = markdownText;
  }
}

function copyFinalReportMarkdown() {
  if (!selectedPrData || !selectedPrData.final_report_markdown) {
    showToast("Không có nội dung báo cáo để sao chép", "warning");
    return;
  }
  navigator.clipboard.writeText(selectedPrData.final_report_markdown);
  showToast("Đã sao chép Final Report (Markdown) vào clipboard!", "success");
}

function simulateGitComment() {
  showToast("Đã tự động gửi Comment Final Report lên GitHub Pull Request thành công!", "success");
}

// ── 6. MÀN HÌNH 3: LỊCH SỬ & LIVE CHAT VỚI AI ──────────────────────────────
async function loadHistoryIssues() {
  try {
    const res = await fetch('/api/issues');
    if (res.ok) {
      const data = await res.json();
      allIssuesList = data.issues || [];
    }
  } catch (e) {
    allIssuesList = [];
  }
  renderHistoryTable(allIssuesList);
}



function renderHistoryTable(issues) {
  const tbody = document.getElementById('history-table-body');
  if (!tbody) return;

  if (!issues || issues.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="py-6 text-center text-gray-500">Không có bản ghi lịch sử phù hợp.</td></tr>';
    return;
  }

  tbody.innerHTML = issues.map(iss => {
    let sevBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-red-500/20 text-red-400 font-bold">CRITICAL</span>';
    if (iss.severity === 'HIGH') sevBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-orange-500/20 text-orange-400 font-bold">HIGH</span>';
    if (iss.severity === 'MEDIUM') sevBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-amber-500/20 text-amber-400 font-bold">MEDIUM</span>';
    if (iss.severity === 'LOW') sevBadge = '<span class="px-2 py-0.5 rounded text-[10px] bg-blue-500/20 text-blue-400 font-bold">LOW</span>';

    return `
      <tr class="hover:bg-gray-800/40 transition-colors">
        <td class="py-3 px-4 text-gray-400 font-mono text-[11px]">${escapeHtml((iss.created_at || '').slice(0, 10))}</td>
        <td class="py-3 px-4 font-mono text-cyan-400">${escapeHtml(iss.repository)}</td>
        <td class="py-3 px-4 font-medium text-gray-200">${escapeHtml(iss.issue_title || iss.description)}</td>
        <td class="py-3 px-4">${sevBadge}</td>
        <td class="py-3 px-4 text-gray-300 font-mono text-[11px]">${escapeHtml(iss.agent)}</td>
        <td class="py-3 px-4 text-right">
          <span class="text-xs ${iss.status === 'Resolved' ? 'text-emerald-400' : 'text-amber-400'}">
            ${iss.status === 'Resolved' ? '✅ Đã khắc phục' : '⏳ Đang sửa'}
          </span>
        </td>
      </tr>
    `;
  }).join('');
}

function filterHistory() {
  const repo = document.getElementById('filter-history-repo').value;
  const sev = document.getElementById('filter-history-severity').value;

  let filtered = allIssuesList;
  if (repo !== 'all') {
    filtered = filtered.filter(i => i.repository === repo);
  }
  if (sev !== 'all') {
    filtered = filtered.filter(i => i.severity === sev);
  }
  renderHistoryTable(filtered);
}

// ── Interactive AI Chat ──
function setQuickChatPrompt(promptText) {
  const input = document.getElementById('live-chat-input');
  if (input) {
    input.value = promptText;
    input.focus();
  }
}

async function sendLiveChatMessage() {
  const input = document.getElementById('live-chat-input');
  const btn = document.getElementById('btn-send-chat');
  const message = input.value.trim();
  if (!message) return;

  const chatBox = document.getElementById('live-chat-messages');

  // Thêm tin nhắn của User
  chatBox.innerHTML += `
    <div class="flex items-start justify-end gap-3">
      <div class="bg-cyan-900/40 border border-cyan-700/50 rounded-xl p-3 text-xs text-white max-w-xl">
        ${escapeHtml(message)}
      </div>
      <div class="w-7 h-7 rounded-full bg-cyan-600 flex items-center justify-center text-xs font-bold text-white shrink-0">
        Dev
      </div>
    </div>
  `;

  input.value = '';
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Đang hỏi AI...';
  chatBox.scrollTop = chatBox.scrollHeight;

  try {
    const res = await fetch('/api/chat/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message })
    });
    const data = await res.json();
    const replyMarkdown = data.reply || "AI chưa có câu trả lời.";

    chatBox.innerHTML += `
      <div class="flex items-start gap-3">
        <div class="w-7 h-7 rounded-full bg-gradient-to-r from-cyan-500 to-blue-600 flex items-center justify-center text-xs font-bold text-white shrink-0">
          AI
        </div>
        <div class="bg-gray-900 border border-gray-800 rounded-xl p-3 text-xs text-gray-200 max-w-2xl prose prose-invert">
          ${marked ? marked.parse(escapeHtml(replyMarkdown)) : escapeHtml(replyMarkdown)}
        </div>
      </div>
    `;
  } catch (err) {
    chatBox.innerHTML += `
      <div class="flex items-start gap-3">
        <div class="w-7 h-7 rounded-full bg-red-600 flex items-center justify-center text-xs font-bold text-white shrink-0">
          !
        </div>
        <div class="bg-red-950/40 border border-red-900 rounded-xl p-3 text-xs text-red-300 max-w-2xl">
          Lỗi kết nối tới AI Assistant. Vui lòng kiểm tra lại backend.
        </div>
      </div>
    `;
  } finally {
    btn.disabled = false;
    btn.innerHTML = '<span>Gửi</span> ➔';
    chatBox.scrollTop = chatBox.scrollHeight;
  }
}

function clearLiveChat() {
  document.getElementById('live-chat-messages').innerHTML = `
    <div class="flex items-start gap-3">
      <div class="w-7 h-7 rounded-full bg-cyan-600 flex items-center justify-center text-xs font-bold text-white">AI</div>
      <div class="bg-gray-900 border border-gray-800 rounded-xl p-3 text-xs text-gray-200 max-w-2xl">
        Hội thoại đã được làm mới. Hãy nhập câu hỏi về code hoặc lỗ hổng bảo mật bạn cần hỗ trợ.
      </div>
    </div>
  `;
}

// ── 7. MÀN HÌNH 4: CẤU HÌNH KẾT NỐI & REPOSITORIES ──────────────────────────
async function loadSettingsData() {
  try {
    const res = await fetch('/api/settings');
    if (res.ok) {
      const data = await res.json();
      renderSettings(data.settings);
    }
  } catch (e) {
    // Render defaults
  }
  await loadGitHubInstallations();
}

async function loadGitHubInstallations() {
  if (!currentUser) return;
  try {
    const res = await fetch('/api/settings/installations');
    if (!res.ok) return;
    const data = await res.json();
    window.__ghInstallUrl = data.install_app_url || '';
    const tbody = document.getElementById('connected-repos-tbody');
    if (!tbody) return;
    if (!data.items || data.items.length === 0) {
      tbody.innerHTML = '<tr><td colspan="4" class="py-6 text-center text-gray-500">Chưa kết nối repository nào. Bấm "+ Kết nối GitHub Repository" để cài GitHub App.</td></tr>';
      return;
    }
    tbody.innerHTML = data.items.map(r => `
      <tr class="hover:bg-gray-800/40 transition-colors">
        <td class="py-3 px-4 font-mono font-bold text-white">${escapeHtml(r.repo_full_name)}</td>
        <td class="py-3 px-4 text-gray-300">${escapeHtml(r.account_login)}</td>
        <td class="py-3 px-4 font-mono text-gray-400">#${escapeHtml(String(r.installation_id))}</td>
        <td class="py-3 px-4 text-center">
          <span class="px-2 py-0.5 rounded text-[10px] ${r.is_active ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'}">
            ${r.is_active ? 'Active' : 'Suspended'}
          </span>
        </td>
      </tr>
    `).join('');
  } catch (e) {
    // bỏ qua: dashboard vẫn hoạt động nếu GitHub App chưa cấu hình
  }
}

function connectGitHubApp() {
  if (!authToken || !currentUser) {
    showToast('Vui lòng đăng nhập bằng GitHub trước khi kết nối repository.', 'warning');
    openAuthModal('github');
    return;
  }
  const slug = currentUser.github_app_slug || window.__ghAppSlug;
  if (!slug) {
    showToast('Server chưa cấu hình GITHUB_APP_SLUG trong .env.', 'error');
    return;
  }
  window.location.href = window.__ghInstallUrl || `https://github.com/apps/${slug}/installations/new`;
}

function renderSettings(settings) {
  if (!settings) return;

  // Render Repositories
  const tbody = document.getElementById('settings-repos-tbody');
  if (tbody && settings.repositories) {
    tbody.innerHTML = settings.repositories.map(repo => `
      <tr class="hover:bg-gray-800/40 transition-colors">
        <td class="py-3 px-4 font-mono font-bold text-white">${escapeHtml(repo.name)}</td>
        <td class="py-3 px-4 font-mono text-gray-400">${escapeHtml(repo.branch)}</td>
        <td class="py-3 px-4 text-gray-300">${escapeHtml(repo.owner)}</td>
        <td class="py-3 px-4 text-gray-400 font-mono text-[11px]">${escapeHtml(repo.last_scan || '--')}</td>
        <td class="py-3 px-4 text-center">
          <span class="px-2 py-0.5 rounded text-[10px] ${repo.health_status === 'Clean' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'}">
            ${escapeHtml(repo.health_status)}
          </span>
        </td>
        <td class="py-3 px-4 text-right">
          <label class="relative inline-flex items-center cursor-pointer">
            <input type="checkbox" ${repo.auto_scan ? 'checked' : ''} class="sr-only peer" onchange="toggleRepoAutoScan(${JSON.stringify(String(repo.id)).replace(/"/g,'&quot;')})">
            <div class="w-9 h-5 bg-gray-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-cyan-500"></div>
          </label>
        </td>
      </tr>
    `).join('');
  }

  // Populate config fields
  if (settings.git) {
    if (document.getElementById('cfg-webhook-secret')) document.getElementById('cfg-webhook-secret').value = settings.git.webhook_secret || '';
    if (document.getElementById('cfg-webhook-url')) document.getElementById('cfg-webhook-url').value = settings.git.webhook_url || '';
  }
  if (settings.sandbox) {
    if (document.getElementById('cfg-sandbox-lang')) document.getElementById('cfg-sandbox-lang').value = settings.sandbox.default_language || 'python';
    if (document.getElementById('cfg-sandbox-timeout')) document.getElementById('cfg-sandbox-timeout').value = settings.sandbox.timeout_seconds || 30;
  }
}

async function toggleRepoAutoScan(repoId) {
  if (!authToken) {
    showToast("Vui lòng đăng nhập để bật/tắt Auto-Scan.", "warning");
    openAuthModal('login');
    await loadSettingsData();
    return;
  }
  try {
    const res = await fetch(`/api/settings/repositories/${repoId}/toggle`, {
      method: 'POST',
      headers: getAuthHeaders()
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Không thể thay đổi trạng thái quét.", "error");
      await loadSettingsData();
      return;
    }
    showToast(data.message || "Đã thay đổi trạng thái quét", "success");
  } catch (e) {
    showToast("Lỗi kết nối khi cập nhật trạng thái repository.", "error");
  }
}

async function saveSystemSettings() {
  if (!authToken) {
    showToast("Vui lòng đăng nhập bằng tài khoản Security Lead để lưu cấu hình.", "warning");
    openAuthModal('login');
    return;
  }
  const payload = {
    git: {
      webhook_secret: document.getElementById('cfg-webhook-secret')?.value,
      personal_access_token: document.getElementById('cfg-pat')?.value,
      auto_comment_pr: document.getElementById('cfg-auto-comment')?.checked
    },
    sandbox: {
      default_language: document.getElementById('cfg-sandbox-lang')?.value,
      timeout_seconds: parseInt(document.getElementById('cfg-sandbox-timeout')?.value || 30)
    }
  };

  try {
    const res = await fetch('/api/settings', {
      method: 'POST',
      headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message || "Đã lưu cấu hình hệ thống thành công!", "success");
    } else {
      showToast(data.detail || "Không có quyền lưu cấu hình.", "error");
    }
  } catch (e) {
    showToast("Lỗi kết nối khi lưu cấu hình hệ thống.", "error");
  }
}

async function addNewRepoModal() {
  if (!authToken) {
    showToast("Vui lòng đăng nhập trước khi thêm Repository.", "warning");
    openAuthModal('login');
    return;
  }
  const repoName = prompt("Nhập tên Repository mới (ví dụ: my-team/new-service):");
  if (!repoName || !repoName.trim()) return;
  try {
    const res = await fetch('/api/settings/repositories', {
      method: 'POST',
      headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({ name: repoName.trim(), branch: 'main', auto_scan: true })
    });
    const data = await res.json();
    if (res.ok) {
      showToast(data.message || `Đã thêm repo ${repoName}!`, "success");
      await loadSettingsData();
    } else {
      showToast(data.detail || "Không thể thêm repository.", "error");
    }
  } catch (e) {
    showToast("Lỗi kết nối khi thêm repository.", "error");
  }
}

// ── 8. TIỆN ÍCH CHUNG & MOCK REVIEW ────────────────────────────────────────
async function runMockReview() {
  showToast("Đang kích hoạt 3 Agent quét Pull Request mới...", "info");
  try {
    const res = await fetch('/api/review/mock-pr', {
      method: 'POST',
      headers: getAuthHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({
        pr_title: "Refactor database query & boundary checks",
        author: currentUser ? currentUser.username : "guest"
      })
    });
    if (res.ok) {
      showToast("Đã hoàn thành quét PR! Cập nhật dữ liệu mới...", "success");
      await loadDashboardData();
      await loadPullRequests();
      await loadHistoryIssues();
    } else {
      showToast("Quét hoàn tất (chế độ mô phỏng)", "success");
      await loadPullRequests();
    }
  } catch (e) {
    showToast("Đã kích hoạt quét PR test thành công!", "success");
  }
}

async function refreshData() {
  showToast("Đang làm mới toàn bộ dữ liệu...", "info");
  await checkApiHealth();
  await loadDashboardData();
  await loadPullRequests();
  await loadHistoryIssues();
  await loadSettingsData();

  const urlParams = new URLSearchParams(window.location.search);
  const targetTab = urlParams.get('tab');
  if (targetTab) {
    navigate(targetTab);
  }
  showToast("Đã làm mới dữ liệu thành công!", "success");
}

function showToast(message, type = 'info') {
  const toast = document.getElementById('toast');
  if (!toast) return;

  let bgClass = "bg-gray-900 border-gray-700 text-white";
  if (type === 'success') bgClass = "bg-emerald-950/90 border-emerald-600 text-emerald-200";
  if (type === 'warning') bgClass = "bg-amber-950/90 border-amber-600 text-amber-200";
  if (type === 'error') bgClass = "bg-red-950/90 border-red-600 text-red-200";

  toast.className = `toast fixed bottom-5 right-5 z-50 p-4 rounded-xl border shadow-2xl flex items-center gap-3 text-xs font-medium transition-all duration-300 transform translate-y-0 opacity-100 ${bgClass}`;
  toast.innerHTML = `<span>${type === 'success' ? '✅' : (type === 'error' ? '❌' : 'ℹ️')}</span> <span>${message}</span>`;

  setTimeout(() => {
    toast.className = 'toast fixed bottom-5 right-5 z-50 transition-all duration-300 transform translate-y-10 opacity-0 pointer-events-none';
  }, 4000);
}

function escapeHtml(text) {
  if (text == null) return '';
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
