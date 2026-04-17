/* =========================================================
   보험 규제 모니터링 에이전트 — 프론트엔드 공통 JS
   index.html, hil_review.html 양쪽에서 로드됨
   ========================================================= */

const API = '';

// ── 유틸 ────────────────────────────────────────────────────

function $$(id) { return document.getElementById(id); }

function showFeedback(msg, type) {
  const el = $$('feedback-msg');
  if (!el) return;
  el.textContent = msg;
  el.className = type;
  el.style.display = 'block';
  if (type === 'success') setTimeout(() => { el.style.display = 'none'; }, 4000);
}

// ── 세션 ID를 URL 파라미터에서 가져오기 ─────────────────────

function getSessionId() {
  return new URLSearchParams(window.location.search).get('session');
}

// ====================================================
// index.html 로직
// ====================================================

let keywords = [];

function addKeyword() {
  const input = $$('keyword-input');
  const val = input.value.trim();
  if (!val) return;
  if (keywords.length >= 5) { alert('키워드는 최대 5개까지 입력할 수 있습니다.'); return; }
  if (keywords.includes(val)) { alert('이미 추가된 키워드입니다.'); return; }
  keywords.push(val);
  input.value = '';
  renderKeywordTags();
}

function removeKeyword(kw) {
  keywords = keywords.filter(k => k !== kw);
  renderKeywordTags();
}

function renderKeywordTags() {
  const container = $$('keyword-tags');
  if (!container) return;
  container.innerHTML = keywords.map(kw =>
    `<span class="keyword-tag">${escapeHtml(kw)}<button onclick="removeKeyword('${escapeHtml(kw)}')" title="제거">×</button></span>`
  ).join('');
}

function escapeHtml(str) {
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
            .replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

async function startWorkflow() {
  if (keywords.length === 0) { alert('키워드를 하나 이상 입력하세요.'); return; }

  const btn = $$('btn-start');
  btn.disabled = true;

  try {
    const res = await fetch(`${API}/api/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keywords, agencies: null }),
    });
    if (!res.ok) throw new Error(`서버 오류: ${res.status}`);
    const { session_id } = await res.json();

    showProgressSection(session_id);
    connectSse(session_id);
  } catch (e) {
    alert('시작 실패: ' + e.message);
    btn.disabled = false;
  }
}

function showProgressSection(sessionId) {
  const section = $$('progress-section');
  if (section) section.style.display = 'block';
  setStatusMessage('규제 문서 수집 중... 잠시 기다려 주세요.');
}

function setStepActive(n) {
  for (let i = 1; i <= 6; i++) {
    const el = $$(`step-${i}`);
    if (!el) continue;
    if (i < n) el.className = 'step done';
    else if (i === n) el.className = 'step active';
    else el.className = 'step';
  }
}

function setStatusMessage(msg, type) {
  const el = $$('status-message');
  if (!el) return;
  el.textContent = msg;
  el.className = type || '';
}

function connectSse(sessionId) {
  const es = new EventSource(`${API}/api/sse/${sessionId}`);

  es.addEventListener('step_start', e => {
    const d = JSON.parse(e.data);
    setStepActive(d.step);
    setStatusMessage(d.message || `Step ${d.step} 진행 중...`);
  });

  es.addEventListener('step_complete', e => {
    const d = JSON.parse(e.data);
    setStepActive(d.step + 1);
  });

  es.addEventListener('hil_1_ready', e => {
    setStepActive(3);
    setStatusMessage('소스 검토가 필요합니다. 아래 버튼을 클릭하세요.', 'info');
    const hilPrompt = $$('hil-prompt');
    const hilLink = $$('hil-link');
    if (hilPrompt && hilLink) {
      hilLink.href = `/hil_review.html?session=${sessionId}&hil=1`;
      hilLink.textContent = '소스 검토 화면으로 이동 →';
      hilPrompt.style.display = 'block';
    }
    es.close();
  });

  es.addEventListener('hil_2_ready', e => {
    setStepActive(5);
    setStatusMessage('리포트 검토가 필요합니다. 아래 버튼을 클릭하세요.');
    const hilPrompt = $$('hil-prompt');
    const hilLink = $$('hil-link');
    if (hilPrompt && hilLink) {
      hilLink.href = `/hil_review.html?session=${sessionId}&hil=2`;
      hilLink.textContent = '리포트 검토 화면으로 이동 →';
      hilPrompt.style.display = 'block';
    }
    es.close();
  });

  es.addEventListener('completed', e => {
    const d = JSON.parse(e.data);
    setStepActive(7);
    setStatusMessage('완료! PDF가 생성되었습니다.', 'success');
    const hilPrompt = $$('hil-prompt');
    const hilLink = $$('hil-link');
    if (hilPrompt && hilLink) {
      hilLink.href = `/api/download/${sessionId}`;
      hilLink.textContent = '📄 PDF 다운로드';
      hilPrompt.style.display = 'block';
    }
    loadHistory();
    es.close();
  });

  es.addEventListener('escalation', e => {
    const d = JSON.parse(e.data);
    setStatusMessage('오류 발생: ' + d.message, 'error');
    const btn = $$('btn-start');
    if (btn) btn.disabled = false;
    es.close();
  });

  es.onerror = () => {
    // SSE 연결 오류 — 조용히 재연결 포기
    es.close();
  };
}

async function loadHistory() {
  const wrap = $$('history-table-wrap');
  if (!wrap) return;
  try {
    const res = await fetch(`${API}/api/sessions`);
    const sessions = await res.json();
    if (!sessions || sessions.length === 0) {
      wrap.innerHTML = '<p style="color:#888; text-align:center; padding:16px;">이력 없음</p>';
      return;
    }
    wrap.innerHTML = `
      <table>
        <thead><tr><th>세션 ID</th><th>키워드</th><th>상태</th><th>생성일시</th><th>액션</th></tr></thead>
        <tbody>${sessions.map(rowHtml).join('')}</tbody>
      </table>`;
  } catch (e) {
    wrap.innerHTML = '<p style="color:#cc0000;">이력 로드 실패</p>';
  }
}

function rowHtml(s) {
  const statusClass = ['COMPLETED','ESCALATION','HIL_1_PENDING','HIL_2_PENDING'].includes(s.status)
    ? `status-${s.status}` : 'status-default';
  const date = new Date(s.created_at).toLocaleString('ko-KR');
  const hilLink = s.status === 'HIL_1_PENDING'
    ? `<a href="/hil_review.html?session=${s.session_id}&hil=1">소스 검토</a>`
    : s.status === 'HIL_2_PENDING'
    ? `<a href="/hil_review.html?session=${s.session_id}&hil=2">리포트 검토</a>`
    : '';
  return `
    <tr>
      <td style="font-family:monospace;font-size:12px;">${s.session_id}</td>
      <td>${(s.keywords || []).map(escapeHtml).join(', ')}</td>
      <td><span class="status-badge ${statusClass}">${s.status}</span></td>
      <td>${date}</td>
      <td>${hilLink}</td>
    </tr>`;
}

// ====================================================
// hil_review.html 로직
// ====================================================

let filteredDocs = [];

async function initHilPage() {
  const sessionId = getSessionId();
  const hilType = new URLSearchParams(window.location.search).get('hil');
  if (!sessionId) { window.location.href = '/'; return; }

  if (hilType === '1') {
    await loadHil1(sessionId);
  } else if (hilType === '2') {
    await loadHil2(sessionId);
    connectSseHil(sessionId);
  }
}

async function loadHil1(sessionId) {
  try {
    const res = await fetch(`${API}/api/hil/1/${sessionId}/documents`);
    if (!res.ok) throw new Error('문서 목록 로드 실패');
    filteredDocs = await res.json();
    renderDocList();
    $$('hil1-section').style.display = 'block';
  } catch (e) {
    showFeedback('소스 목록 로드 오류: ' + e.message, 'error');
  }
}

function renderDocList() {
  const ul = $$('doc-list');
  if (!ul) return;
  ul.innerHTML = filteredDocs.map((doc, i) => {
    const score = doc.relevance_score || 0;
    const scoreClass = score >= 0.8 ? 'score-high' : score >= 0.6 ? 'score-mid' : 'score-low';
    return `
      <li class="doc-item">
        <input type="checkbox" id="doc-${i}" checked onchange="updateSelectedCount()">
        <label for="doc-${i}">
          <div class="doc-title">
            ${escapeHtml(doc.title || '제목 없음')}
            <span class="relevance-score ${scoreClass}">${(score * 100).toFixed(0)}%</span>
          </div>
          <div class="doc-meta">${escapeHtml(doc.agency || '')} · ${escapeHtml(doc.published_date || '')}
            ${doc.doc_type ? ' · ' + escapeHtml(doc.doc_type) : ''}
          </div>
          <div class="doc-url"><a href="${escapeHtml(doc.url || '#')}" target="_blank">${escapeHtml(doc.url || '')}</a></div>
          ${doc.relevance_reason ? `<div class="doc-reason">${escapeHtml(doc.relevance_reason)}</div>` : ''}
        </label>
      </li>`;
  }).join('');
  updateSelectedCount();
}

function selectAll(checked) {
  filteredDocs.forEach((_, i) => {
    const cb = document.getElementById(`doc-${i}`);
    if (cb) cb.checked = checked;
  });
  updateSelectedCount();
}

function updateSelectedCount() {
  const total = filteredDocs.length;
  const selected = filteredDocs.filter((_, i) => {
    const cb = document.getElementById(`doc-${i}`);
    return cb && cb.checked;
  }).length;
  const el = $$('selected-count');
  if (el) el.textContent = `${selected} / ${total}개 선택됨`;
}

async function approveHil1() {
  const sessionId = getSessionId();
  const excludedUrls = filteredDocs
    .filter((doc, i) => {
      const cb = document.getElementById(`doc-${i}`);
      return cb && !cb.checked;
    })
    .map(doc => doc.url);

  const btn = $$('btn-hil1-approve');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>처리 중...';

  try {
    const res = await fetch(`${API}/api/hil/1/${sessionId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ excludedUrls }),
    });
    if (!res.ok) throw new Error(`서버 오류: ${res.status}`);
    showFeedback('승인되었습니다. 리포트를 생성 중입니다...', 'info');
    $$('hil1-section').style.display = 'none';
    connectSseHil(sessionId);
  } catch (e) {
    showFeedback('승인 실패: ' + e.message, 'error');
    btn.disabled = false;
    btn.textContent = '승인 → 리포트 생성';
  }
}

async function loadHil2(sessionId) {
  try {
    const res = await fetch(`${API}/api/hil/2/${sessionId}/draft`);
    if (!res.ok) throw new Error('리포트 로드 실패');
    const draft = await res.json();
    renderReportDraft(draft);
    $$('hil2-section').style.display = 'block';
  } catch (e) {
    showFeedback('리포트 로드 오류: ' + e.message, 'error');
  }
}

function renderReportDraft(draft) {
  const preview = $$('report-preview');
  if (preview && typeof marked !== 'undefined') {
    preview.innerHTML = marked.parse(draft.markdownContent || '');
  } else if (preview) {
    preview.textContent = draft.markdownContent || '';
  }
  const countMsg = $$('revision-count-msg');
  if (countMsg) {
    const remaining = 3 - (draft.revisionCount || 0);
    countMsg.textContent = `재생성 가능 횟수: ${remaining}회 남음`;
  }
  const btnRevise = $$('btn-revise');
  if (btnRevise && (draft.revisionCount || 0) >= 3) {
    btnRevise.disabled = true;
    btnRevise.textContent = '재생성 불가 (최대 횟수 초과)';
  }
}

async function requestRevision() {
  const sessionId = getSessionId();
  const revisionRequest = ($$('revision-input').value || '').trim();
  if (!revisionRequest) { alert('수정 요청 내용을 입력하세요.'); return; }

  const btn = $$('btn-revise');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>재생성 중...';

  try {
    const res = await fetch(`${API}/api/hil/2/${sessionId}/revise`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ revisionRequest }),
    });
    if (!res.ok) throw new Error(`서버 오류: ${res.status}`);
    showFeedback('재생성 요청이 접수되었습니다. 잠시 기다려 주세요...', 'info');
    $$('hil2-section').style.display = 'none';
    $$('revision-input').value = '';
  } catch (e) {
    showFeedback('재생성 요청 실패: ' + e.message, 'error');
    btn.disabled = false;
    btn.textContent = '재생성 요청';
  }
}

async function approveHil2() {
  const sessionId = getSessionId();
  const btn = $$('btn-hil2-approve');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>PDF 생성 중...';

  try {
    const res = await fetch(`${API}/api/hil/2/${sessionId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) throw new Error(`서버 오류: ${res.status}`);
    showFeedback('승인되었습니다. PDF를 생성 중입니다...', 'info');
    $$('hil2-section').style.display = 'none';
  } catch (e) {
    showFeedback('승인 실패: ' + e.message, 'error');
    btn.disabled = false;
    btn.textContent = '승인 → PDF 생성';
  }
}

function connectSseHil(sessionId) {
  const es = new EventSource(`${API}/api/sse/${sessionId}`);

  es.addEventListener('step_start', e => {
    const d = JSON.parse(e.data);
    showFeedback(`Step ${d.step} 진행 중: ${d.message || ''}`, 'info');
  });

  es.addEventListener('hil_2_ready', async () => {
    showFeedback('리포트가 생성되었습니다. 검토해 주세요.', 'info');
    await loadHil2(sessionId);
    $$('hil2-section').style.display = 'block';
    es.close();
  });

  es.addEventListener('hil_2_max_revision', e => {
    const d = JSON.parse(e.data);
    showFeedback(d.message, 'info');
  });

  es.addEventListener('completed', e => {
    const d = JSON.parse(e.data);
    $$('hil2-section').style.display = 'none';
    const comp = $$('complete-section');
    const link = $$('pdf-download-link');
    if (link && d.pdf_path) {
      link.href = `/api/download/${sessionId}`;
    }
    if (comp) comp.style.display = 'block';
    showFeedback('PDF 리포트 생성이 완료되었습니다! 🎉', 'success');
    es.close();
  });

  es.addEventListener('escalation', e => {
    const d = JSON.parse(e.data);
    $$('hil1-section') && ($$('hil1-section').style.display = 'none');
    $$('hil2-section') && ($$('hil2-section').style.display = 'none');
    const esc = $$('escalation-section');
    const msg = $$('escalation-message');
    if (msg) msg.textContent = d.message;
    if (esc) esc.style.display = 'block';
    es.close();
  });

  es.onerror = () => es.close();
}

// ── 페이지 초기화 ────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  if (document.querySelector('#hil1-section') || document.querySelector('#hil2-section')) {
    initHilPage();
  } else {
    loadHistory();
  }
});
