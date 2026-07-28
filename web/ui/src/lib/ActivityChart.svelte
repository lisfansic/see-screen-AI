<script>
  let { segments = [] } = $props();
  const R = 46;
  const C = 2 * Math.PI * R;

  let total = $derived(segments.reduce((s, seg) => s + seg.value, 0));

  function ss(seg, i) {
    const cum = segments.slice(0, i).reduce((s, seg) => s + seg.value, 0);
    const r = total > 0 ? seg.value / total : 0;
    const dl = C * r;
    const off = C - (C * cum / (total || 1));
    return `stroke-dasharray: ${dl} ${C - dl}; stroke-dashoffset: ${-off};`;
  }

  function fmt(sec) {
    const m = Math.round(sec / 60);
    return m >= 60 ? `${Math.floor(m / 60)}h${m % 60}m` : `${m}m`;
  }
</script>

<div class="wrap">
  <div class="donut">
    <svg viewBox="0 0 120 120" width="120" height="120">
      <circle cx="60" cy="60" r="46" fill="none" stroke="var(--border)" stroke-width="6" />
      {#each segments as seg, i}
        <circle cx="60" cy="60" r="46" fill="none" stroke={seg.color} stroke-width="6" stroke-linecap="round" transform="rotate(-90 60 60)" style={ss(seg, i)} />
      {/each}
    </svg>
    <div class="center">
      <span class="num">{total > 0 ? fmt(total) : '--'}</span>
    </div>
  </div>
  <div class="legend">
    {#each segments as seg}
      <div class="leg">
        <span class="dot" style="background:{seg.color}"></span>
        <span class="name">{seg.label}</span>
      </div>
    {/each}
  </div>
</div>

<style>
  .wrap {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
    padding: 4px 0;
  }

  .donut {
    position: relative;
  }

  .center {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    pointer-events: none;
  }

  .num {
    font-family: var(--font-mono);
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums;
  }

  .legend {
    display: flex;
    flex-direction: column;
    gap: 4px;
    width: 100%;
    padding: 0 4px;
  }

  .leg {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
  }

  .name {
    font-size: 0.65rem;
    color: var(--text-secondary);
  }
</style>
