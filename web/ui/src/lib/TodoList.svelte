<script>
  let { items = [] } = $props();
  let checked = $state({});
  function tg(i) { checked = { ...checked, [i]: !checked[i] }; }
</script>

{#if items.length > 0}
  <div class="tl">
    <div class="hd"><span class="t">待办建议</span></div>
    {#each items as item, i}
      <button class="it" class:done={checked[i]} onclick={() => tg(i)}>
        <span class="cb">
          {#if checked[i]}
            <svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="8" fill="var(--accent)" stroke="var(--accent)" stroke-width="1.5"/><path d="M6 9l2 2 4-4" fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
          {:else}
            <svg width="18" height="18" viewBox="0 0 18 18"><circle cx="9" cy="9" r="8" fill="none" stroke="var(--border)" stroke-width="1.5"/></svg>
          {/if}
        </span>
        <span class="tx">{item}</span>
      </button>
    {/each}
  </div>
{/if}

<style>
  .tl { }

  .hd {
    margin-bottom: 8px;
  }

  .t {
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }

  .it {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 7px 0;
    text-align: left;
    width: 100%;
    min-height: 32px;
    transition: opacity 150ms;
  }

  .it:hover {
    opacity: 0.85;
  }

  .cb {
    flex-shrink: 0;
    margin-top: 1px;
    line-height: 1;
    min-width: 18px;
  }

  .tx {
    font-size: 0.75rem;
    color: var(--text-secondary);
    line-height: 1.45;
  }

  .done .tx {
    color: var(--text-muted);
    text-decoration: line-through;
  }
</style>
