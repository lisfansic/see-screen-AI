<script>
  let { label = '', value = '--', trend = '' } = $props();
</script>

<div class="card">
  <span class="value">{value}</span>
  <span class="label">{label}</span>
  {#if trend}
    <span class="trend">{trend}</span>
  {/if}
</div>

<style>
  .card {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 16px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
  }

  .value {
    font-family: var(--font-mono);
    font-size: 1.5rem;
    font-weight: 600;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums;
  }

  .label {
    font-size: 0.65rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-top: 4px;
  }

  .trend {
    font-size: 0.6rem;
    color: var(--accent-green);
    margin-top: 2px;
  }
</style>
