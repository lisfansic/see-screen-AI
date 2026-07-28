<script>
  let { open = false, onClose = () => {} } = $props();

  let summaryHour = $state(23);
  let summaryMinute = $state(30);
  let captureInterval = $state(5);
  let phashThreshold = $state(8);
  let histThreshold = $state(0.95);
  let semanticThreshold = $state(0.92);
  let vlmBackend = $state('openai');
  let eventsToday = $state(0);
  let screenshotsToday = $state(0);

  let saved = $state(false);
  let saving = $state(false);
  let loaded = $state(false);

  $effect(() => {
    if (open && !loaded) loadSettings();
  });

  async function loadSettings() {
    try {
      const r = await fetch('/api/settings');
      const d = await r.json();
      summaryHour = d.summary_hour ?? 23;
      summaryMinute = d.summary_minute ?? 30;
      captureInterval = d.capture_interval ?? 5;
      phashThreshold = d.phash_threshold ?? 8;
      histThreshold = d.hist_threshold ?? 0.95;
      semanticThreshold = d.semantic_threshold ?? 0.92;
      vlmBackend = d.vlm_backend ?? 'openai';
      eventsToday = d.events_today ?? 0;
      screenshotsToday = d.screenshots_today ?? 0;
      loaded = true;
    } catch (_) { loaded = true; }
  }

  async function save() {
    saving = true;
    saved = false;
    try {
      await fetch('/api/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ summary_hour: summaryHour, summary_minute: summaryMinute }),
      });
      saved = true;
      setTimeout(() => saved = false, 2000);
    } catch (_) {}
    saving = false;
  }

  function hkd(e) { if (e.key === 'Escape') onClose(); }
</script>

<svelte:window onkeydown={hkd} />

{#if open}
  <button class="backdrop" onclick={onClose} aria-label="关闭设置"></button>
  <aside class="panel">
    <div class="header">
      <h2>设置</h2>
      <button class="close-btn" onclick={onClose} aria-label="关闭">
        <svg width="16" height="16" viewBox="0 0 18 18"><path d="M4 4l10 10M14 4L4 14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
      </button>
    </div>

    <div class="content">
      <section>
        <h3>摘要自动生成</h3>
        <p class="desc">每日定时自动生成活动摘要和待办建议</p>
        <div class="time-row">
          <div class="time-input">
            <input type="number" bind:value={summaryHour} min="0" max="23" />
            <span class="time-label">时</span>
          </div>
          <span class="time-sep">:</span>
          <div class="time-input">
            <input type="number" bind:value={summaryMinute} min="0" max="59" />
            <span class="time-label">分</span>
          </div>
          <span class="time-tz">UTC</span>
          <button class="save-btn" onclick={save} disabled={saving}>
            {saved ? '已保存' : saving ? '...' : '保存'}
          </button>
        </div>
      </section>

      <section>
        <h3>关于</h3>
        <div class="info-grid">
          <div class="info-row">
            <span class="info-key">截图间隔</span>
            <span class="info-val">{captureInterval}s</span>
          </div>
          <div class="info-row">
            <span class="info-key">去重阈值</span>
            <span class="info-val">pHash≤{phashThreshold} hist≥{histThreshold} sem≥{semanticThreshold}</span>
          </div>
          <div class="info-row">
            <span class="info-key">LLM 后端</span>
            <span class="info-val">{vlmBackend}</span>
          </div>
          <div class="info-row">
            <span class="info-key">今日统计</span>
            <span class="info-val">{eventsToday} 事件 · {screenshotsToday} 截图</span>
          </div>
        </div>
      </section>
    </div>
  </aside>
{/if}

<style>
  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 60;
    background: rgba(0, 0, 0, 0.2);
    animation: fi 200ms ease-out;
    border: none;
    cursor: default;
  }

  .panel {
    position: fixed;
    top: 0;
    right: 0;
    bottom: 0;
    width: 400px;
    max-width: 92vw;
    z-index: 70;
    background: var(--bg-glass);
    backdrop-filter: blur(24px);
    -webkit-backdrop-filter: blur(24px);
    border-left: 1px solid var(--border);
    box-shadow: var(--shadow-lg);
    display: flex;
    flex-direction: column;
    animation: si 250ms var(--ease-out);
  }

  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 18px 22px;
    border-bottom: 1px solid var(--border);
  }

  .header h2 {
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--text-primary);
  }

  .close-btn {
    color: var(--text-muted);
    width: 32px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--radius-sm);
    transition: background 150ms, color 150ms;
  }

  .close-btn:hover {
    background: var(--bg-elevated);
    color: var(--text-primary);
  }

  .content {
    flex: 1;
    overflow-y: auto;
    padding: 22px;
    display: flex;
    flex-direction: column;
    gap: 28px;
  }

  section h3 {
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-primary);
    margin-bottom: 6px;
  }

  .desc {
    font-size: 0.68rem;
    color: var(--text-muted);
    margin-bottom: 14px;
    line-height: 1.5;
  }

  .time-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .time-input {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .time-input input {
    width: 56px;
    padding: 8px 10px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    color: var(--text-primary);
    font-size: 0.85rem;
    font-family: var(--font-mono);
    text-align: center;
    outline: none;
    transition: border-color 150ms;
    -moz-appearance: textfield;
  }

  .time-input input::-webkit-outer-spin-button,
  .time-input input::-webkit-inner-spin-button {
    -webkit-appearance: none;
    margin: 0;
  }

  .time-input input:focus {
    border-color: var(--accent);
  }

  .time-label {
    font-size: 0.72rem;
    color: var(--text-muted);
  }

  .time-sep {
    font-size: 0.85rem;
    color: var(--text-secondary);
  }

  .time-tz {
    font-size: 0.62rem;
    color: var(--text-muted);
    margin-left: 4px;
    margin-right: auto;
  }

  .save-btn {
    padding: 8px 16px;
    background: var(--accent);
    color: #fff;
    border-radius: var(--radius-md);
    font-size: 0.72rem;
    font-weight: 600;
    transition: opacity 150ms, background 150ms;
  }

  .save-btn:hover:not(:disabled) {
    opacity: 0.9;
  }

  .save-btn:disabled {
    opacity: 0.5;
    cursor: default;
  }

  .info-grid {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .info-row {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
  }

  .info-key {
    font-size: 0.68rem;
    color: var(--text-muted);
    flex-shrink: 0;
  }

  .info-val {
    font-size: 0.68rem;
    color: var(--text-secondary);
    text-align: right;
    word-break: break-all;
  }

  @keyframes fi {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  @keyframes si {
    from { transform: translateX(100%); }
    to { transform: translateX(0); }
  }
</style>
