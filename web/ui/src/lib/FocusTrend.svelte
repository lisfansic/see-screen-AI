<script>
  let { points = [] } = $props();
  const W = 200;
  const H = 60;
  const P = 6;

  let mx = $derived(Math.max(100, ...points.map(p => p.score)));
  let mn = $derived(Math.min(0, ...points.map(p => p.score)));

  function pts() {
    if (points.length < 2) return '';
    const r = mx - mn || 1;
    return points.map((p, i) => {
      const x = P + i / Math.max(points.length - 1, 1) * (W - 2 * P);
      const y = H - P - ((p.score - mn) / r) * (H - 2 * P);
      return `${x},${y}`;
    }).join(' ');
  }

  function area() {
    if (points.length < 2) return '';
    const r = mx - mn || 1;
    const ps = points.map((p, i) => {
      const x = P + i / Math.max(points.length - 1, 1) * (W - 2 * P);
      const y = H - P - ((p.score - mn) / r) * (H - 2 * P);
      return `${x},${y}`;
    });
    return `M${ps.join(' L')} L${W - P},${H - P} L${P},${H - P} Z`;
  }
</script>

<div class="trend">
  <svg viewBox={`0 0 ${W} ${H}`} width="100%" preserveAspectRatio="none">
    <defs>
      <linearGradient id="tf" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.2" />
        <stop offset="100%" stop-color="var(--accent)" stop-opacity="0" />
      </linearGradient>
    </defs>
    {#if points.length >= 2}
      <path d={area()} fill="url(#tf)" />
      <polyline points={pts()} fill="none" stroke="var(--accent)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
    {/if}
  </svg>

  {#if points.length > 0}
    <div class="labels">
      <span>{points[0].date.slice(5)}</span>
      <span>{points[points.length - 1].date.slice(5)}</span>
    </div>
  {/if}
</div>

<style>
  .trend { }

  .labels {
    display: flex;
    justify-content: space-between;
    margin-top: 4px;
    font-family: var(--font-mono);
    font-size: 0.55rem;
    color: var(--text-muted);
  }
</style>
