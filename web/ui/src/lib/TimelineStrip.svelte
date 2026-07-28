<script>
  import TimelineEvent from './TimelineEvent.svelte';

  let { loading = false, activities = [], onScreenshotClick = () => {} } = $props();
</script>

<div class="strip">
  <div class="head">
    <span class="title">活动时间线</span>
    {#if activities.length > 0}
      <span class="count">{activities.length} 项</span>
    {/if}
  </div>
  <div class="list">
    {#if loading}
      {#each Array(3).fill(null) as _}
        <div class="skel"><div class="sl w30"></div><div class="sl"></div></div>
      {/each}
    {:else if activities.length === 0}
      <p class="empty">暂无活动</p>
    {:else}
      {#each activities as a}
        <TimelineEvent activity={a} {onScreenshotClick} />
      {/each}
    {/if}
  </div>
</div>

<style>
  .strip { }

  .head {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
  }

  .title {
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--text-secondary);
  }

  .count {
    font-family: var(--font-mono);
    font-size: 0.6rem;
    color: var(--text-muted);
    background: var(--bg-surface);
    padding: 2px 8px;
    border-radius: var(--radius-full);
  }

  .list {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .empty {
    color: var(--text-muted);
    font-size: 0.75rem;
    padding: 20px 0;
    text-align: center;
  }

  .skel {
    background: var(--bg-surface);
    border-radius: var(--radius-md);
    padding: 14px;
    margin-bottom: 4px;
    border: 1px solid var(--border);
    animation: pl 1.5s ease-in-out infinite;
  }

  .sl {
    height: 10px;
    background: var(--border);
    border-radius: 3px;
    margin-bottom: 6px;
  }

  .sl.w30 { width: 30%; }

  @keyframes pl {
    0%, 100% { opacity: .4; }
    50% { opacity: .7; }
  }
</style>
