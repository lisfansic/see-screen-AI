<script>
  import ActivityChart from './ActivityChart.svelte';
  import FocusTrend from './FocusTrend.svelte';
  import { activityColor, activityLabel } from './activityTypes';

  let { summary = {}, activities = [], allSummaries = [] } = $props();

  let totalActiveMinutes = $derived(activities.reduce((sum, a) => sum + (a.duration_s || 0), 0));

  function formatDuration(s) {
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    if (h > 0) return `${h}h ${m}m ${Math.floor(sec)}s`;
    if (m > 0) return `${m}m ${Math.floor(sec)}s`;
    if (sec >= 1) return `${Math.floor(sec)}s`;
    return `${sec.toFixed(1)}s`;
  }

  let activitySegments = $derived.by(() => {
    const g = {};
    for (const a of activities) { const t = a.activity || 'other'; g[t] = (g[t] || 0) + (a.duration_s || 0); }
    return Object.entries(g).map(([t, s]) => ({ color: activityColor(t), label: activityLabel(t), value: s }));
  });

  let trendPoints = $derived(allSummaries.slice(0, 14).reverse().map(s => ({ date: s.date, score: s.focus_score ?? 0 })));
</script>

<div class="hero">
  <div class="section-header">
    <h2 class="section-title">今日概览</h2>
  </div>

  <div class="stats-row">
    <div class="stat-card">
      <span class="stat-value">{summary.focus_score ?? '--'}</span>
      <span class="stat-label">专注度</span>
    </div>
    <div class="stat-card">
      <span class="stat-value">{summary.total_events ?? '--'}</span>
      <span class="stat-label">事件数</span>
    </div>
    <div class="stat-card">
      <span class="stat-value">{formatDuration(totalActiveMinutes)}</span>
      <span class="stat-label">活跃时长</span>
    </div>
  </div>

  <div class="charts-row">
    <div class="chart-box">
      <span class="chart-label">活动分布</span>
      <ActivityChart segments={activitySegments} />
    </div>
    <div class="chart-box">
      <span class="chart-label">专注趋势</span>
      {#if trendPoints.length > 0}
        <FocusTrend points={trendPoints} />
      {:else}
        <p class="hint">暂无数据</p>
      {/if}
    </div>
  </div>
</div>

<style>
  .hero {
    display: flex;
    flex-direction: column;
    gap: 28px;
  }

  .section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .section-title {
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--text-secondary);
    letter-spacing: -0.01em;
  }

  .stats-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }

  .stat-card {
    text-align: center;
    padding: 20px 12px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    transition: border-color 150ms var(--ease-out), background 150ms var(--ease-out);
  }

  .stat-card:hover {
    border-color: var(--border-hover);
    background: var(--bg-elevated);
  }

  .stat-value {
    display: block;
    font-family: var(--font-mono);
    font-size: 1.8rem;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.03em;
    line-height: 1;
  }

  .stat-label {
    display: block;
    font-size: 0.65rem;
    font-weight: 500;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-top: 6px;
  }

  .charts-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }

  .chart-box {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 20px;
  }

  .chart-label {
    display: block;
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-bottom: 14px;
  }

  .hint {
    color: var(--text-muted);
    font-size: 0.72rem;
    text-align: center;
    padding: 12px 0;
  }

  @media (max-width: 768px) {
    .stats-row {
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
    }
    .stat-value { font-size: 1.4rem; }
    .charts-row { grid-template-columns: 1fr; }
  }
</style>
