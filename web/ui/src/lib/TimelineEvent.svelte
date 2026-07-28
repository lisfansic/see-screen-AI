<script>
  import { activityColor, activityLabel } from './activityTypes';

  let { activity = {}, onScreenshotClick = () => {} } = $props();

  function toLocalTime(ts) {
    if (!ts) return '';
    const d = new Date(ts.includes('Z') ? ts : ts + 'Z');
    if (isNaN(d.getTime())) return ts.slice(11, 19);
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
  }

  let st = $derived(toLocalTime(activity.start_ts));
  let et = $derived(toLocalTime(activity.end_ts));
  let tk = $derived(activity.activity || 'other');

  let dur = $derived.by(() => {
    if (!activity.start_ts || !activity.end_ts) return '';
    const diff = new Date(activity.end_ts) - new Date(activity.start_ts);
    const totalSec = diff / 1000;
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const sec = totalSec % 60;
    if (h > 0) return `${h}h ${m}m ${Math.floor(sec)}s`;
    if (m > 0) return `${m}m ${Math.floor(sec)}s`;
    if (sec >= 1) return `${Math.floor(sec)}s`;
    return `${sec.toFixed(1)}s`;
  });

  let su = $derived.by(() => {
    if (!activity.screenshot) return '';
    return `/screenshots/${activity.screenshot.replace(/.*[/\\]/, '')}`;
  });
</script>

<div class="ev">
  <div class="card">
    <div class="card-left">
      <div class="top-row">
        <div class="time-badge">
          <span class="time">{st}</span>
          <span class="sep">&ndash;</span>
          <span class="time">{et}</span>
          {#if dur}
            <span class="dur">{dur}</span>
          {/if}
        </div>
        <span class="badge" style="color:{activityColor(tk)}; background:{activityColor(tk)}16; border:1px solid {activityColor(tk)}30">
          {activityLabel(tk)}
        </span>
      </div>
      {#if activity.description}
        <p class="desc">{activity.description}</p>
      {/if}
    </div>
    {#if su}
      <button class="thumb-wrap" onclick={() => onScreenshotClick(su)} aria-label="查看截图">
        <img src={su} alt="" loading="lazy" />
      </button>
    {/if}
  </div>
</div>

<style>
  .ev {
    animation: in 250ms var(--ease-out) both;
  }

  .card {
    display: flex;
    gap: 14px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    padding: 14px 16px;
    transition: border-color 150ms var(--ease-out), background 150ms var(--ease-out);
  }

  .card:hover {
    border-color: var(--border-hover);
    background: var(--bg-elevated);
  }

  .card-left {
    flex: 1;
    min-width: 0;
  }

  .top-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 4px;
  }

  .time-badge {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .time {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    color: var(--text-secondary);
    font-variant-numeric: tabular-nums;
  }

  .sep {
    color: var(--text-muted);
    font-size: 0.68rem;
  }

  .dur {
    font-family: var(--font-mono);
    font-size: 0.62rem;
    color: var(--text-muted);
    background: var(--bg-elevated);
    padding: 1px 8px;
    border-radius: var(--radius-full);
    border: 1px solid var(--border);
  }

  .badge {
    font-size: 0.62rem;
    font-weight: 600;
    padding: 3px 10px;
    border-radius: var(--radius-full);
    letter-spacing: 0.02em;
    white-space: nowrap;
    flex-shrink: 0;
  }

  .desc {
    font-size: 0.78rem;
    color: var(--text-secondary);
    line-height: 1.55;
    margin-top: 6px;
  }

  .thumb-wrap {
    flex-shrink: 0;
    width: 140px;
    height: 90px;
    border-radius: var(--radius-sm);
    overflow: hidden;
    border: 1px solid var(--border);
    cursor: pointer;
    transition: border-color 150ms var(--ease-out);
    min-width: auto;
    min-height: auto;
    padding: 0;
  }

  .thumb-wrap:hover {
    border-color: var(--accent);
  }

  .thumb-wrap img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }

  @media (max-width: 600px) {
    .thumb-wrap { width: 100px; height: 70px; }
  }

  @keyframes in {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
  }
</style>
