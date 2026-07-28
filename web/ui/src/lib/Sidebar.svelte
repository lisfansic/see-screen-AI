<script>
  import DayPicker from './DayPicker.svelte';
  import { activityColor, activityLabel } from './activityTypes';

  let { currentDate = '', availableDates = [], activities = [], summary = {}, onDateChange = () => {}, onSettings = () => {}, width = 280 } = $props();

  let pickerOpen = $state(false);

  function fmt(ds) {
    if (!ds) return '';
    const [y, m, d] = ds.split('-').map(Number);
    const dt = new Date(y, m - 1, d);
    const wd = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
    const now = new Date(); const yd = new Date(now); yd.setDate(yd.getDate() - 1);
    const today = dt.toDateString() === now.toDateString();
    const yesterday = dt.toDateString() === yd.toDateString();
    const lb = today ? '今天' : yesterday ? '昨天' : '';
    return `${y}.${String(m).padStart(2, '0')}.${String(d).padStart(2, '0')} ${wd[dt.getDay()]}${lb ? ' ' + lb : ''}`;
  }

  function pv() {
    if (!currentDate || availableDates.length === 0) return;
    const i = availableDates.indexOf(currentDate);
    if (i >= 0 && i < availableDates.length - 1) onDateChange(availableDates[i + 1]);
  }

  function nx() {
    if (!currentDate || availableDates.length === 0) return;
    const i = availableDates.indexOf(currentDate);
    if (i > 0) onDateChange(availableDates[i - 1]);
  }

  function toLocalTimeShort(ts) {
    if (!ts) return '';
    const d = new Date(ts.includes('Z') ? ts : ts + 'Z');
    if (isNaN(d.getTime())) return ts.slice(11, 19);
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
  }

  function totalMinutes(acts) {
    return acts.reduce((s, a) => s + (a.duration_s || 0), 0);
  }

  function formatDuration(s) {
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    if (h > 0) return `${h}h ${m}m ${Math.floor(sec)}s`;
    if (m > 0) return `${m}m ${Math.floor(sec)}s`;
    if (sec >= 1) return `${Math.floor(sec)}s`;
    return `${sec.toFixed(1)}s`;
  }
</script>

<aside class="sidebar" style="width:{width}px">
  <div class="sidebar-inner">
    <div class="brand">
      <span class="brand-dot"></span>
      <span class="brand-text">see-screen</span>
      <button class="settings-btn" onclick={onSettings} aria-label="设置">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-2 2 2 2 0 01-2-2v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83 0 2 2 0 010-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 01-2-2 2 2 0 012-2h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 010-2.83 2 2 0 012.83 0l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 012-2 2 2 0 012 2v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 0 2 2 0 010 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9a1.65 1.65 0 001.51 1H21a2 2 0 012 2 2 2 0 01-2 2h-.09a1.65 1.65 0 00-1.51 1z"/></svg>
      </button>
    </div>

    <div class="date-section">
      <div class="date-nav">
        <button class="nav-btn left" onclick={pv} disabled={availableDates.indexOf(currentDate) >= availableDates.length - 1} aria-label="前一天">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>
        </button>

        <button class="date-pill" onclick={() => pickerOpen = !pickerOpen}>
          <span class="date-main">{fmt(currentDate).split(' ').slice(0, 3).join(' ')}</span>
          <span class="date-sub">{fmt(currentDate).split(' ').slice(3).join(' ')}</span>
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>
        </button>

        <button class="nav-btn right" onclick={nx} disabled={availableDates.indexOf(currentDate) <= 0} aria-label="后一天">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>
        </button>
      </div>
    </div>

    {#if summary.focus_score != null}
      <div class="quick-stats">
        <div class="qs-item">
          <span class="qs-value">{summary.focus_score ?? '--'}</span>
          <span class="qs-label">专注度</span>
        </div>
        <div class="qs-item">
          <span class="qs-value">{summary.total_events ?? '--'}</span>
          <span class="qs-label">事件数</span>
        </div>
        <div class="qs-item">
          <span class="qs-value">{formatDuration(totalMinutes(activities))}</span>
          <span class="qs-label">活跃</span>
        </div>
      </div>
    {/if}

    {#if activities.length > 0}
      <div class="mini-timeline">
        <span class="section-label">时间线</span>
        <div class="mini-list">
          {#each activities.slice(0, 20) as a}
            <div class="mini-item" title={activityLabel(a.activity || 'other')}>
              <span class="mini-dot" style="background:{activityColor(a.activity)}"></span>
              <span class="mini-time">{toLocalTimeShort(a.start_ts)}</span>
              <span class="mini-name">{activityLabel(a.activity || 'other')}</span>
            </div>
          {/each}
          {#if activities.length > 20}
            <span class="mini-more">+{activities.length - 20} 更多</span>
          {/if}
        </div>
      </div>
    {/if}

    <div class="sidebar-spacer"></div>
  </div>
</aside>

{#if pickerOpen}
  <DayPicker {availableDates} selectedDate={currentDate} onSelect={(d) => { onDateChange(d); pickerOpen = false; }} onClose={() => pickerOpen = false} />
{/if}

<style>
  .sidebar {
    flex-shrink: 0;
    height: 100vh;
    position: sticky;
    top: 0;
    z-index: 30;
    background: var(--bg-glass);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
  }

  .sidebar-inner {
    display: flex;
    flex-direction: column;
    height: 100%;
    padding: 20px 16px;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 24px;
    padding: 0 4px;
  }

  .settings-btn {
    margin-left: auto;
    color: var(--text-muted);
    width: 32px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--radius-sm);
    transition: color 150ms var(--ease-out), background 150ms var(--ease-out);
  }

  .settings-btn:hover {
    color: var(--text-primary);
    background: var(--bg-elevated);
  }

  .brand-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
    box-shadow: 0 0 8px var(--accent-glow);
  }

  .brand-text {
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--text-primary);
    letter-spacing: -0.01em;
  }

  .date-section {
    margin-bottom: 20px;
  }

  .date-nav {
    display: flex;
    align-items: center;
    gap: 4px;
  }

  .nav-btn {
    flex-shrink: 0;
    width: 32px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--radius-sm);
    color: var(--text-muted);
    transition: color 150ms var(--ease-out), background 150ms var(--ease-out);
  }

  .nav-btn:hover:not(:disabled) {
    color: var(--text-primary);
    background: var(--bg-elevated);
  }

  .nav-btn:disabled {
    opacity: 0.2;
    cursor: default;
  }

  .date-pill {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px;
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    min-height: auto;
    min-width: auto;
    transition: border-color 150ms var(--ease-out), background 150ms var(--ease-out);
  }

  .date-pill:hover {
    border-color: var(--border-hover);
    background: var(--bg-elevated);
  }

  .date-main {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    font-weight: 500;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums;
  }

  .date-sub {
    font-size: 0.62rem;
    color: var(--text-muted);
  }

  .date-pill svg {
    margin-left: auto;
    color: var(--text-muted);
    flex-shrink: 0;
  }

  .quick-stats {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-bottom: 20px;
    padding: 12px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
  }

  .qs-item {
    text-align: center;
  }

  .qs-value {
    display: block;
    font-family: var(--font-mono);
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums;
  }

  .qs-label {
    display: block;
    font-size: 0.58rem;
    font-weight: 500;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 2px;
  }

  .mini-timeline {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .section-label {
    display: block;
    font-size: 0.6rem;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 8px;
    padding: 0 4px;
  }

  .mini-list {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 1px;
  }

  .mini-item {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 8px;
    border-radius: var(--radius-sm);
    cursor: default;
    transition: background 100ms var(--ease-out);
  }

  .mini-item:hover {
    background: var(--bg-elevated);
  }

  .mini-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    flex-shrink: 0;
  }

  .mini-time {
    font-family: var(--font-mono);
    font-size: 0.58rem;
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
    flex-shrink: 0;
    width: 34px;
  }

  .mini-name {
    font-size: 0.65rem;
    color: var(--text-secondary);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .mini-more {
    font-size: 0.58rem;
    color: var(--text-muted);
    padding: 4px 8px;
  }

  .sidebar-spacer {
    flex: 0 1 0;
  }

  @media (max-width: 768px) {
    .sidebar {
      position: relative;
      width: 100% !important;
      min-width: 0;
      max-width: none;
      height: auto;
      flex-shrink: 0;
      border-right: none;
      border-bottom: 1px solid var(--border);
    }

    .sidebar-inner {
      padding: 12px 16px;
      gap: 12px;
    }

    .brand { margin-bottom: 0; display: none; }
    .date-section { margin-bottom: 0; }
    .quick-stats { margin-bottom: 0; }
    .mini-timeline { display: none; }
    .sidebar-spacer { display: none; }
  }
</style>
