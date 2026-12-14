'use strict';

const byId = id => document.getElementById(id);
const presentation = JSON.parse(byId('presentation-data').textContent);
const form = byId('transaction');
const command = byId('command');
const modelSelect = byId('transaction-model');
const video = byId('video');
const preview = byId('preview');
const regionBox = byId('region-box');
const exampleButtons = [...form.querySelectorAll('[data-command]')];
const fullRegion = [0, 0, 1, 1];
const decisionReasons = {
  items_and_weight_match: '요청한 물품·수량과 실측 무게가 일치했습니다.',
  items_weight_and_loan_match: '물품·수량, 실측 무게와 미반납 장부가 일치했습니다.',
  request_unresolved: '요청에서 거래할 물품과 수량을 확인하지 못했습니다.',
  identity_mismatch: '요청자 정보와 장부의 대여자 정보가 일치하지 않습니다.',
  no_active_loan: '이 대여자 정보로 반납할 물품이 장부에 없습니다.',
  loan_quantity_exceeded: '반납 요청 수량이 장부의 미반납 수량보다 많습니다.',
  missing_items: '요청한 물품 중 카메라에서 확인되지 않은 물품이 있습니다.',
  extra_items: '요청하지 않은 물품이나 초과 수량이 감지됐습니다.',
  quantity_mismatch: '카메라 검수에서 부족분과 초과분이 함께 확인됐습니다.',
  weight_reference_missing: '검수에 필요한 기준 무게가 등록되지 않았습니다.',
  weight_unavailable: '저울에서 실측 무게를 받지 못했습니다.',
  weight_unstable: '실측 무게가 아직 안정되지 않았습니다.',
  weight_mismatch: '실측 무게가 요청한 물품의 허용 범위를 벗어났습니다.',
  model_error: '판정 모델에서 오류가 발생했습니다.',
  ledger_changed: '장부의 미반납 수량이 변경됐습니다.',
};
const modelStageLabels = {
  decision: '거래 함수 호출', close_door: '대여함 문 제어',
  rag_answer: '준비물 답변', weekly_items: '주차 준비물 추출', guidance: '실행 결과 안내',
};

let current = null;
let stateOnline = false;
let modelOnline = false;
let sending = false;
let switchingModel = false;
let stateRevision = 0;
let heard = '';
let pending = null;
let selecting = false;
let drag = null;
let lastPreview = 0;
let resultKey = '';
let redisplayed = null;
let detectionKey = '';
let modelListKey = '';
let historyTimer;
let historyRevision = 0;

function text(id, value) {
  const element = byId(id);
  if (element.textContent !== value) element.textContent = value;
}

function message(id, value) {
  text(id, value || '');
  byId(id).hidden = !value;
}

function identityFields() {
  return Object.fromEntries(['group_number', 'student_id', 'representative_name'].map(name =>
    [name, form.elements.namedItem(name).value.trim()]));
}

function hasIdentity(fields = identityFields()) {
  return Object.values(fields).every(Boolean);
}

function itemName(id) {
  return presentation.item_labels[id] || id.replaceAll('_', ' ');
}

function modelName(id) {
  const selected = modelSelect.selectedOptions[0];
  return selected && selected.value === id ? selected.textContent :
    presentation.model_labels[id] || id || '';
}

function itemSummary(items) {
  return items.map(item => `${itemName(item.item || item.name)} ${item.quantity}개`).join(' · ');
}

function cameraCounts(boxes) {
  const counts = new Map();
  for (const box of boxes) counts.set(box.name, (counts.get(box.name) || 0) + 1);
  return [...counts].map(([name, quantity]) => ({name, quantity}));
}

function controls() {
  const recording = current?.voice_status === 'recording';
  const voiceBusy = ['starting', 'recording', 'transcribing'].includes(current?.voice_status);
  const locked = !stateOnline || !current || sending || switchingModel || current.running || voiceBusy;
  const canSelect = !locked && current?.camera === 'running' && !preview.hidden && preview.naturalWidth > 0;
  modelSelect.disabled = locked || !modelOnline || modelSelect.options.length < 2;
  byId('listen').dataset.recording = String(recording);
  text('listen-label', recording ? '녹음 끝내기' : '음성 녹음');
  byId('listen').disabled = recording ? !stateOnline || sending :
    locked || !hasIdentity() || !['ready', 'error'].includes(current?.voice_status);
  byId('tare').disabled = locked || !current?.scale.connected || current.scale.pending;
  byId('lcd-check').disabled = byId('tare').disabled;
  text('lcd-check', current?.result?.hardware?.lcd_error ? 'LCD 다시 표시' : 'LCD 점검');
  byId('select-region').disabled = !canSelect;
  byId('full-region').disabled = locked || !current?.region || isFullRegion(current.region);
  if (!canSelect && selecting) setSelection(false);
  for (const input of form.querySelectorAll('input, textarea')) input.disabled = locked;
  for (const button of exampleButtons) button.disabled = locked;
  if (byId('demo-user')) byId('demo-user').disabled = locked;
}

function syncModel(id) {
  if (id && Array.from(modelSelect.options).some(option => option.value === id)) modelSelect.value = id;
}

async function loadModels() {
  try {
    const response = await fetch('/api/models', {cache: 'no-store', signal: AbortSignal.timeout(6000)});
    if (!response.ok) throw new Error('판정 모델 서버에 다시 연결 중입니다.');
    const data = await response.json();
    const key = JSON.stringify(data.models);
    if (key !== modelListKey && !switchingModel) {
      modelSelect.replaceChildren(...data.models.map(model => new Option(model.label, model.id)));
      modelListKey = key;
    }
    modelOnline = !data.error;
    if (!switchingModel) syncModel(data.selected_model);
    message('model-error', data.error);
  } catch (error) {
    modelOnline = false;
    message('model-error', '판정 모델 서버에 다시 연결 중입니다.');
  } finally {
    controls();
    setTimeout(loadModels, modelOnline ? 18000 : 4500);
  }
}

async function switchModel() {
  const id = modelSelect.value;
  const previous = current?.selected_model;
  switchingModel = true;
  controls();
  try {
    const body = await post('model', {model: id});
    stateRevision++;
    if (current) current.selected_model = body.selected_model;
    syncModel(body.selected_model);
    message('model-error', '');
  } catch (error) {
    syncModel(previous);
    message('model-error', error.message);
  } finally {
    switchingModel = false;
    controls();
  }
}

function isFullRegion(region) {
  return fullRegion.every((value, index) => value === region[index]);
}

function imageBounds() {
  if (preview.hidden || !preview.naturalWidth || !preview.naturalHeight) return null;
  const view = video.getBoundingClientRect();
  const scale = Math.min(view.width / preview.naturalWidth, view.height / preview.naturalHeight);
  if (!scale) return null;
  const width = preview.naturalWidth * scale;
  const height = preview.naturalHeight * scale;
  return {view, width, height, left: (view.width - width) / 2, top: (view.height - height) / 2};
}

function drawRegion() {
  const region = drag?.region ?? current?.region;
  const bounds = imageBounds();
  regionBox.hidden = !bounds || !region || (!drag && isFullRegion(region));
  if (regionBox.hidden) return;
  const [left, top, right, bottom] = region;
  Object.assign(regionBox.style, {
    left: bounds.left + left * bounds.width + 'px',
    top: bounds.top + top * bounds.height + 'px',
    width: (right - left) * bounds.width + 'px',
    height: (bottom - top) * bounds.height + 'px',
  });
}

function setSelection(enabled) {
  selecting = enabled;
  if (!enabled && drag) {
    const {pointerId} = drag;
    drag = null;
    if (video.hasPointerCapture(pointerId)) video.releasePointerCapture(pointerId);
  }
  video.dataset.select = String(enabled);
  byId('select-region').setAttribute('aria-pressed', String(enabled));
  byId('region-hint').hidden = !enabled;
  drawRegion();
}

function point(event, clamp = false) {
  const bounds = imageBounds();
  if (!bounds) return null;
  const x = (event.clientX - bounds.view.left - bounds.left) / bounds.width;
  const y = (event.clientY - bounds.view.top - bounds.top) / bounds.height;
  if (!clamp && (x < 0 || x > 1 || y < 0 || y > 1)) return null;
  return [Math.min(1, Math.max(0, x)), Math.min(1, Math.max(0, y))];
}

function selectionBounds(a, b) {
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
}

function renderDetection(items, ready) {
  const key = ready ? JSON.stringify(items) : '';
  if (key === detectionKey) return;
  detectionKey = key;
  if (!ready || !items.length) {
    text('detected', ready ? '감지된 물품 없음' : '감지 결과 대기 중');
    return;
  }
  byId('detected').replaceChildren(...items.map(item => {
    const tag = document.createElement('span');
    tag.className = 'item-tag';
    const quantity = document.createElement('b');
    quantity.textContent = `${item.quantity}개`;
    tag.append(itemName(item.name), quantity);
    return tag;
  }));
}

function renderDevices() {
  const {scale, camera, voice_status: voice} = current;
  text('preview-note', camera === 'running' ? '새 카메라 영상 대기 중' : current.camera_message);
  text('grams', scale.grams == null ? '—' : scale.grams.toFixed(2));
  text('scale-status', scale.grams == null ? scale.message : scale.stable ? '안정된 측정값' : '무게 안정 대기 중');
  renderDetection(current.detected, current.scan_ready);
  const lines = scale.lcd_lines || [];
  text('lcd-line-1', lines[0] || '—');
  text('lcd-line-2', lines[1] || '');
  const lcdFault = scale.lcd?.startsWith('ERR LCD_');
  if (current.running || !scale.connected || lcdFault || (redisplayed && redisplayed !== current.result?.operation)) {
    message('lcd-feedback', '');
    redisplayed = null;
  }
  text('lcd-status', lcdFault ? scale.lcd + ' · 연결 확인 필요' : lines.some(Boolean) ?
    'Uno에서 수신한 표시' : '표시 수신 대기 중');
  message('voice', ['starting', 'recording', 'transcribing', 'error'].includes(voice) ? current.voice_message : '');
}

function renderHistoryRows(id, records, emptyMessage) {
  const rows = records.map(({loan, date, quantity}) => {
    const row = document.createElement('tr');
    const values = [loan.group_number, loan.student_id, loan.borrower, date || '—', itemName(loan.item), `${quantity}개`];
    for (const value of values) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    }
    return row;
  });
  if (!rows.length) {
    const row = document.createElement('tr');
    const cell = document.createElement('td');
    cell.colSpan = 6;
    cell.className = 'history-empty';
    cell.textContent = emptyMessage;
    row.append(cell);
    rows.push(row);
  }
  byId(id).replaceChildren(...rows);
}

function refreshHistory({clear = false} = {}) {
  clearTimeout(historyTimer);
  const fields = identityFields();
  const revision = ++historyRevision;
  const history = byId('history-records');
  if (clear || !hasIdentity(fields)) history.hidden = true;
  if (!hasIdentity(fields)) {
    message('history-message', '조 번호·학번·이름을 입력하면 해당 대여자의 내역을 표시합니다.');
    return;
  }
  if (clear) message('history-message', '장부에서 거래 내역을 읽고 있습니다.');
  historyTimer = setTimeout(async () => {
    try {
      const data = await post('history', fields);
      if (revision !== historyRevision) return;
      const loans = new Map(data.loans.map(loan => [loan.loan_id, loan]));
      renderHistoryRows('history-loans', data.loans.map(loan => ({loan, date: loan.borrowed_on, quantity: loan.quantity})), '대여 기록이 없습니다.');
      renderHistoryRows('history-returns', data.loan_returns.map(entry => ({
        loan: loans.get(entry.loan_id), date: entry.returned_on, quantity: entry.quantity,
      })), '반납 기록이 없습니다.');
      history.hidden = false;
      message('history-message', '');
    } catch (error) {
      if (revision === historyRevision) {
        history.hidden = true;
        message('history-message', error.message);
      }
    }
  }, 350);
}

function recordedVerdict(call) {
  const fn = call?.function;
  if (!fn || !['transaction_success', 'transaction_failure'].includes(fn.name)) return null;
  try {
    const args = typeof fn.arguments === 'string' ? JSON.parse(fn.arguments) : fn.arguments;
    if (!args || typeof args !== 'object' || Array.isArray(args)) return null;
    return {name: fn.name, arguments: args};
  } catch (error) {
    return null;
  }
}

function transactionStatus(result, displayPending) {
  if (Number.isInteger(result.failed_model_call_index)) return '함수 호출 실패';
  if (result.error || displayPending) {
    return result.ledger_saved ? '장부 기록 완료 · 장치 확인 필요' : '적용 확인 필요';
  }
  return result.ledger_saved ? '장부 기록 완료' : '장부 미기록';
}

function modelStageLabel(call) {
  return modelStageLabels[call?.stage] || 'Qwen 함수 호출';
}

function modelResponseText(response) {
  const assistant = response.message;
  const tools = assistant?.tool_calls;
  const hasTools = Array.isArray(tools) ? tools.length > 0 : tools != null;
  return typeof assistant?.content === 'string' && assistant.content && !hasTools ?
    assistant.content : JSON.stringify(assistant || response, null, 2);
}

function renderFailedResponse(calls, index) {
  const failed = calls[index];
  const received = failed?.response ? failed : calls.slice(0, index).reverse().find(call => call.response);
  const stage = modelStageLabel(failed);
  if (!received) {
    text('result-response-note', `${stage}에서 Qwen 응답을 받지 못했습니다.`);
    return;
  }
  const source = modelStageLabel(received);
  const note = received === failed ? `${stage} 응답` : `${stage}에서 응답을 받지 못해 앞선 ${source} 응답을 표시합니다.`;
  const cutoff = received.response.finish_reason === 'length' && '토큰 한도에서 출력 종료';
  text('result-response-note', [note, cutoff, '개인정보 가림'].filter(Boolean).join(' · '));
  message('result-response-text', modelResponseText(received.response));
}

async function renderEvidence(result, key) {
  const show = (input, output) => {
    text('evidence-input', input);
    text('evidence-output', output);
    byId('evidence-input').scrollTop = 0;
    byId('evidence-output').scrollTop = 0;
  };
  const id = result?.training_log?.match(/^training\/([a-f0-9]{32})\.json$/)?.[1];
  const failedIndex = result?.failed_model_call_index;
  if (!id) {
    show('보낸 메시지가 없습니다.', '받은 응답이 없습니다.');
    if (Number.isInteger(failedIndex)) text('result-response-note', 'Qwen 응답 기록을 찾을 수 없습니다.');
    return;
  }
  show('보낸 메시지를 불러오는 중입니다.', '받은 응답을 불러오는 중입니다.');
  try {
    const response = await fetch(`/api/evidence/${id}`, {cache: 'no-store', signal: AbortSignal.timeout(6000)});
    if (!response.ok) throw new Error('실행 로그를 읽지 못했습니다.');
    const log = await response.json();
    if (resultKey !== key) return;
    const calls = log.model_calls || [];
    if (Number.isInteger(failedIndex)) renderFailedResponse(calls, failedIndex);
    const exchanges = calls.map((call, index) => {
      const heading = calls.length > 1 ? `${index + 1}. ${modelStageLabel(call)}\n` : '';
      const input = call.request?.messages?.map(entry => typeof entry.content === 'string' ?
        `[${entry.role}]\n${entry.content}` : JSON.stringify(entry, null, 2)).join('\n\n');
      const output = [call.response && modelResponseText(call.response), call.error].filter(Boolean).join('\n\n');
      return {input: heading + (input || '보낸 메시지가 없습니다.'), output: heading + (output || '받은 응답이 없습니다.')};
    });
    show(exchanges.map(exchange => exchange.input).join('\n\n') || '보낸 메시지가 없습니다.',
      exchanges.map(exchange => exchange.output).join('\n\n') || '받은 응답이 없습니다.');
  } catch (error) {
    if (resultKey !== key) return;
    show('보낸 메시지를 불러오지 못했습니다.', '받은 응답을 불러오지 못했습니다.');
    if (Number.isInteger(failedIndex)) text('result-response-note', 'Qwen 응답 기록을 불러오지 못했습니다.');
  }
}

function renderRagSources(sources = []) {
  const entries = sources.map((source, index) => {
    const detail = document.createElement('details');
    detail.className = 'detail';
    const title = document.createElement('summary');
    const last = source.line_count;
    const range = last === 1 ? '1' : `1–${last}`;
    title.textContent = `[${index + 1}] ${source.file} · ${source.page}페이지 · ${range}줄` +
      (source.truncated ? ' · 일부 발췌' : '');
    const excerpt = document.createElement('pre');
    excerpt.tabIndex = 0;
    excerpt.setAttribute('aria-label', `${source.file} ${source.page}페이지 발췌문`);
    excerpt.textContent = source.text.split('\n').slice(0, last).map((line, i) =>
      `${String(i + 1).padStart(String(last).length)}  ${line}`).join('\n');
    detail.append(title, excerpt);
    return detail;
  });
  byId('rag-source-list').replaceChildren(...entries);
  byId('rag-sources').hidden = !entries.length;
}

function renderResult() {
  const running = current?.running;
  const result = running ? null : current?.result;
  const restored = Boolean(redisplayed && redisplayed === result?.operation);
  const key = running ? 'running' : (result?.training_log || result?.operation || 'idle') + (restored ? '-lcd' : '');
  if (key === resultKey) return;
  resultKey = key;

  let title = '판정할 요청을 기다리고 있습니다.';
  let note = 'Qwen의 판단과 사유가 여기에 표시됩니다.';
  let outcome = '대기 중';
  let tone = 'wait';
  const transaction = ['borrow', 'return', 'transaction'].includes(result?.action);
  const label = {borrow: '대여', return: '반납'}[result?.action] || '거래';
  const validationRejected = Boolean(result?.validation_rejection);
  const verdict = validationRejected ? result.execution_results?.transaction :
    transaction ? recordedVerdict(result.model_output?.tool_calls?.[0]) : null;
  const recorded = result?.recorded_verdict;
  const args = (verdict || recorded)?.arguments;
  const hardware = result?.hardware;
  const displayPending = hardware?.lcd_error && !restored;
  const devices = result?.execution_results?.devices || [];
  const servo = devices.find(call => call.name === 'set_servo');
  const doorStatus = {open: '문 열림', closed: '문 닫힘'}[servo?.door_state];
  const failedCall = Number.isInteger(result?.failed_model_call_index);
  if (running) {
    title = 'Jetson에서 요청을 처리하고 있습니다.';
    note = '판정과 장치 응답이 도착하면 여기에 표시됩니다.';
    outcome = '처리 중';
  } else if (transaction) {
    if (verdict) {
      const action = args.action === 'borrow' ? '대여' : '반납';
      const decision = verdict.name === 'transaction_success' ? '승인' : '불가';
      title = `${validationRejected ? "검수 결과" : "Qwen 판단"} · ${action} ${decision}`;
    } else {
      title = recorded ? `이전에 기록된 ${label} 승인` : `${label} 판정 확인 필요`;
    }
    note = decisionReasons[args?.reason] || args?.reason || '';
    outcome = transactionStatus(result, displayPending);
    tone = result.ledger_saved ? (result.error || displayPending ? 'wait' : 'ok') : 'error';
  } else if (result?.action === 'rag' && result.answer) {
    title = '실습 자료 조회 결과';
    note = '';
    const hasSources = result.rag_sources?.length > 0;
    outcome = hasSources ? '조회 완료' : '근거 없음';
    tone = hasSources ? 'ok' : 'wait';
  } else if (result?.model_output?.tool_calls?.[0]?.function?.name === 'set_servo') {
    title = 'Qwen이 대여함 문 닫기를 요청했습니다.';
    note = '';
    outcome = doorStatus || (hardware?.servo ? '장치 응답 확인' : '적용 확인 필요');
    tone = hardware?.servo ? 'ok' : 'error';
  } else if (result?.error) {
    title = '요청을 처리하지 못했습니다.';
    note = '';
    outcome = failedCall ? '함수 호출 실패' : '확인 필요';
    tone = 'error';
  }
  byId('result').dataset.tone = tone;
  text('outcome', outcome);
  text('decision', title);
  message('decision-note', note);
  message('answer', result?.answer);
  message('result-error', [result?.error,
    displayPending && (result.ledger_saved
      ? '장부에 이미 기록했습니다. 거래를 다시 요청하지 말고 LCD 다시 표시를 누르세요.'
      : '거래 당시 LCD 표시가 실패했습니다. LCD 다시 표시로 문구만 재전송할 수 있습니다.')].filter(Boolean).join(' '));
  byId('result-response').hidden = !failedCall;
  text('result-response-note', failedCall ? '실행 로그에서 Qwen 응답을 읽고 있습니다.' : '');
  message('result-response-text', '');

  byId('result-checks').hidden = !transaction;
  if (transaction) {
    const input = result.model_input;
    const weight = input?.weight_sensor;
    text('result-camera', Array.isArray(input?.yolo) ? itemSummary(cameraCounts(input.yolo)) || '감지된 물품 없음' : '검수 입력 없음');
    const measurement = Number.isFinite(weight?.grams) ? `${weight.grams.toFixed(2)} g` : '측정값 없음';
    text('result-weight', [measurement, weight?.status === 'unstable' && '안정 대기'].filter(Boolean).join(' · '));
    const led = hardware?.led?.match(/R=(\d).*G=(\d)/);
    const lcd = restored ? 'LCD 재표시 응답 확인' :
      hardware?.lcd ? (hardware.lcd_failures?.length ? 'LCD 재시도 응답 확인' : 'LCD 표시 확인') :
      devices.some(call => call.name === 'set_lcd') ? 'LCD 표시 미확인' : '';
    const servoStatus = doorStatus || (hardware?.servo ? '서보 명령 응답 확인' : servo && '문 동작 미확인');
    text('result-ledger', result.ledger_saved ? '기록 완료' : '기록 없음');
    text('result-hardware', [led && (led[2] === '1' ? '초록 LED' : led[1] === '1' ? '빨강 LED' : 'LED 꺼짐'),
      lcd, servoStatus].filter(Boolean).join(' · ') || '장치 응답 없음');
  }
  const items = [['처리', args?.processed_items], ['부족', args?.missing_items], ['초과', args?.extra_items]];
  message('result-items', items.filter(([, rows]) => rows?.length).map(([name, rows]) => `${name} ${itemSummary(rows)}`).join(' / '));
  const remaining = result?.loan_db?.flatMap(row => row.items);
  message('remaining', remaining ? (remaining.length ? `미반납 ${itemSummary(remaining)}` : '미반납 물품 없음') : '');
  message('execution-info', [result?.input_source, modelName(result?.model),
    Number.isFinite(result?.duration_s) && `${result.duration_s.toFixed(1)}초`, result?.log_error].filter(Boolean).join(' · '));
  renderRagSources(result?.rag_sources);
  renderEvidence(result, key);
  if (result?.ledger_saved) refreshHistory();
}

async function pollState() {
  const revision = stateRevision;
  try {
    const response = await fetch('/api/state', {cache: 'no-store', signal: AbortSignal.timeout(5500)});
    if (!response.ok) throw new Error('장치 상태를 읽지 못했습니다.');
    const state = await response.json();
    if (revision !== stateRevision) return;
    current = state;
    stateOnline = true;
    message('connection-error', '');
    if (!switchingModel) syncModel(state.selected_model);
    if (state.input_source === 'C270 마이크' && state.transcript && heard !== state.transcript) {
      command.value = heard = state.transcript;
    }
    if (pending && state.result?.operation === pending.id) pending = null;
    renderDevices();
    renderResult();
  } catch (error) {
    stateOnline = false;
    message('connection-error', 'Jetson 시연 화면에 다시 연결 중입니다.');
  } finally {
    setTimeout(pollState, 550);
    controls();
    drawRegion();
  }
}

async function post(action, payload) {
  const response = await fetch('/api/' + action, {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload), signal: AbortSignal.timeout(6000)});
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || '요청에 실패했습니다.');
  return body;
}

async function send(action, payload = {}) {
  if (!stateOnline || sending) return;
  sending = true;
  controls();
  const errorId = ['region', 'tare', 'lcd-check'].includes(action) ? 'inspection-error' : 'request-error';
  message(errorId, '');
  if (['lcd-check', 'execute', 'listen', 'tare'].includes(action)) message('lcd-feedback', '');
  if (action === 'lcd-check') redisplayed = null;
  try {
    const response = await post(action, payload);
    stateRevision++;
    if (action === 'listen') {
      current.voice_status = 'starting';
      heard = '';
      command.value = '';
    }
    if (action === 'finish-recording' && current.voice_status === 'recording') current.voice_status = 'transcribing';
    if (action === 'tare') current.scale.pending = true;
    if (action === 'lcd-check' && response.ack === 'OK LCD DISPLAY' &&
        (current.result?.operation ?? null) === payload.operation && !current.running) {
      if (current.result?.hardware?.lcd_error) redisplayed = payload.operation;
      message('lcd-feedback', 'LCD 응답을 받았습니다. 장치의 두 줄을 확인하세요. 장부와 서보는 그대로입니다.');
      renderResult();
    }
    if (action === 'execute') {
      current.running = true;
      pending = null;
      renderResult();
    }
    if (action === 'region') {
      current.region = response.region;
      current.scan_ready = false;
      renderDetection([], false);
    }
  } catch (error) {
    message(errorId, error.name === 'TimeoutError' ? 'Jetson의 응답을 기다리고 있습니다. 장치 상태를 확인해 주세요.' : error.message);
  } finally {
    sending = false;
    controls();
    drawRegion();
  }
}

async function updatePreview() {
  let next;
  try {
    if (document.hidden || !stateOnline || current?.camera !== 'running') return;
    const response = await fetch('/preview.jpg', {cache: 'no-store', signal: AbortSignal.timeout(3500)});
    if (response.status !== 200) return;
    next = URL.createObjectURL(await response.blob());
    const frame = new Image();
    frame.src = next;
    await frame.decode();
    const previous = preview.src;
    preview.src = next;
    next = undefined;
    lastPreview = performance.now();
    if (previous.startsWith('blob:')) URL.revokeObjectURL(previous);
  } catch (error) {
    if (next) URL.revokeObjectURL(next);
  } finally {
    const visible = lastPreview > 0 && performance.now() - lastPreview < 3600 && current?.camera === 'running';
    preview.hidden = !visible;
    byId('preview-note').hidden = visible;
    setTimeout(updatePreview, 300);
    controls();
    drawRegion();
  }
}

video.addEventListener('pointerdown', event => {
  if (!selecting || drag || event.button !== 0) return;
  const start = point(event);
  if (!start) return;
  drag = {pointerId: event.pointerId, start, region: selectionBounds(start, start)};
  video.setPointerCapture(event.pointerId);
  drawRegion();
});
video.addEventListener('pointermove', event => {
  if (drag?.pointerId !== event.pointerId) return;
  const end = point(event, true);
  if (!end) return;
  drag.region = selectionBounds(drag.start, end);
  drawRegion();
});
video.addEventListener('pointerup', event => {
  if (drag?.pointerId !== event.pointerId) return;
  const end = point(event, true);
  const region = end && selectionBounds(drag.start, end);
  setSelection(false);
  if (region) send('region', {region});
});
function cancelDrag(event) {
  if (drag?.pointerId === event.pointerId) setSelection(false);
}
video.addEventListener('pointercancel', cancelDrag);
video.addEventListener('lostpointercapture', cancelDrag);
preview.addEventListener('load', () => { controls(); drawRegion(); });
window.addEventListener('resize', drawRegion);
document.addEventListener('keydown', event => {
  if (selecting && event.key === 'Escape') setSelection(false);
});
byId('select-region').onclick = () => setSelection(!selecting);
byId('full-region').onclick = () => send('region', {region: fullRegion});
byId('listen').onclick = () => {
  if (current?.voice_status === 'recording') send('finish-recording');
  else if (hasIdentity()) send('listen', {...identityFields(), kit_on_scale: byId('kit-on-scale').checked});
};
byId('tare').onclick = () => send('tare');
byId('lcd-check').onclick = () => send('lcd-check', {operation: current?.result?.operation ?? null});
modelSelect.onchange = switchModel;
for (const name of Object.keys(identityFields())) {
  form.elements.namedItem(name).addEventListener('input', () => {
    controls();
    refreshHistory({clear: true});
  });
}
for (const button of exampleButtons) {
  button.onclick = () => {
    command.value = button.dataset.command;
    command.focus();
    controls();
  };
}
if (byId('demo-user')) {
  byId('demo-user').onclick = () => {
    for (const [field, value] of Object.entries(presentation.sample_user)) form.elements.namedItem(field).value = value;
    controls();
    refreshHistory({clear: true});
  };
}
form.onsubmit = event => event.preventDefault();
command.addEventListener('keydown', event => {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing || event.keyCode === 229) return;
  event.preventDefault();
  if (!command.value.trim() || command.disabled || current?.scale.pending) return;
  if (!hasIdentity()) {
    form.reportValidity();
    message('request-error', '조 번호·학번·이름을 입력해 주세요.');
    return;
  }
  const payload = {...identityFields(), user_command: command.value, kit_on_scale: byId('kit-on-scale').checked,
    model: current.selected_model};
  const signature = JSON.stringify(payload);
  if (pending?.signature !== signature) {
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), byte => byte.toString(16).padStart(2, '0')).join('');
    pending = {signature, id};
  }
  send('execute', {...payload, operation: pending.id});
});

if (document.fullscreenEnabled) {
  const fullscreen = byId('fullscreen');
  fullscreen.hidden = false;
  fullscreen.onclick = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
    } catch (error) {
      fullscreen.hidden = true;
    }
  };
  document.addEventListener('fullscreenchange', () => {
    text('fullscreen', document.fullscreenElement ? '전체 화면 종료' : '전체 화면');
    drawRegion();
  });
}

pollState();
loadModels();
updatePreview();
