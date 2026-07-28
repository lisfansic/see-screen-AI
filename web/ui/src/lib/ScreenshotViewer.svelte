<script>
  let { screenshots = [], initialIndex = 0, onClose = () => {} } = $props();
  let ci = $state(0);

  function setIdx(v) { ci = v; }

  function hkd(e) {
    if (e.key === 'Escape') { onClose(); return; }
    if (e.key === 'ArrowLeft') { ci = Math.max(0, ci - 1); e.preventDefault(); }
    if (e.key === 'ArrowRight') { ci = Math.min(screenshots.length - 1, ci + 1); e.preventDefault(); }
  }

  $effect(() => { setIdx(initialIndex); });
</script>

<svelte:window onkeydown={hkd} />

{#if screenshots.length > 0}
  <div class="ol" role="dialog" aria-label="截图">
    <button class="cl" onclick={onClose} aria-label="关闭">
      <svg width="22" height="22" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
    </button>

    {#if screenshots.length > 1}
      <button class="nv nl" onclick={() => ci = Math.max(0, ci - 1)} disabled={ci === 0} aria-label="上一张">
        <svg width="28" height="28" viewBox="0 0 24 24"><path d="M15 18l-6-6 6-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
      <button class="nv nr" onclick={() => ci = Math.min(screenshots.length - 1, ci + 1)} disabled={ci === screenshots.length - 1} aria-label="下一张">
        <svg width="28" height="28" viewBox="0 0 24 24"><path d="M9 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
      <span class="ct">{ci + 1}/{screenshots.length}</span>
    {/if}

    {#key ci}
      <img class="im" src={screenshots[ci]} alt="截图" />
    {/key}
  </div>
{/if}

<style>
  .ol {
    position: fixed;
    inset: 0;
    z-index: 200;
    background: rgba(0, 0, 0, 0.94);
    display: flex;
    align-items: center;
    justify-content: center;
    animation: fi 200ms ease-out;
    padding: 48px;
  }

  .cl {
    position: absolute;
    top: 20px;
    right: 20px;
    color: var(--text-muted);
    width: 44px;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    transition: background 150ms, color 150ms;
  }

  .cl:hover {
    background: rgba(255, 255, 255, 0.06);
    color: var(--text-primary);
  }

  .nv {
    position: absolute;
    top: 50%;
    transform: translateY(-50%);
    color: var(--text-muted);
    width: 48px;
    height: 48px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    transition: background 150ms, color 150ms;
    z-index: 10;
  }

  .nv:hover:not(:disabled) {
    background: rgba(255, 255, 255, 0.06);
    color: var(--text-primary);
  }

  .nv:disabled {
    opacity: 0.2;
    cursor: default;
  }

  .nl { left: 20px; }
  .nr { right: 20px; }

  .ct {
    position: absolute;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%);
    color: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 0.75rem;
  }

  .im {
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    border-radius: var(--radius-sm);
    animation: ii 250ms var(--ease-out);
  }

  @keyframes fi {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  @keyframes ii {
    from { opacity: 0; transform: scale(0.92); }
    to { opacity: 1; transform: scale(1); }
  }
</style>
