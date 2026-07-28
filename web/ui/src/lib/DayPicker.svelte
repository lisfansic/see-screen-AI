<script>
  let { availableDates = [], selectedDate = '', onSelect = () => {}, onClose = () => {} } = $props();
  let vy = $state(new Date().getFullYear()), vm = $state(new Date().getMonth());
  const MON = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月'];
  const WD = ['日', '一', '二', '三', '四', '五', '六'];

  $effect(() => {
    if (selectedDate) {
      const parts = selectedDate.split('-');
      if (parts.length === 3) {
        vy = Number(parts[0]);
        vm = Number(parts[1]) - 1;
      }
    }
  });

  function dim(y, m) { return new Date(y, m + 1, 0).getDate(); }
  function fd(y, m) { return new Date(y, m, 1).getDay(); }

  function pick(d) {
    const ds = `${vy}-${String(vm + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    if (availableDates.includes(ds)) onSelect(ds);
  }

  function pm() { if (vm === 0) { vm = 11; vy--; } else vm--; }
  function nm() { if (vm === 11) { vm = 0; vy++; } else vm++; }

  function hkd(e) { if (e.key === 'Escape') onClose(); }
  function closeOnBackdrop(e) { if (e.currentTarget === e.target) onClose(); }
</script>

<svelte:window onkeydown={hkd} />

<button class="bk" onclick={onClose} aria-label="关闭日期选择器"></button>
<div class="pk" role="dialog" aria-label="日期" tabindex="-1">
  <div class="hd">
    <button class="nb" onclick={pm} aria-label="上一月">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M15 18l-6-6 6-6"/></svg>
    </button>
    <span class="ml">{vy}年 {MON[vm]}</span>
    <button class="nb" onclick={nm} aria-label="下一月">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 6l6 6-6 6"/></svg>
    </button>
  </div>
  <div class="wk">
    {#each WD as d}<span class="wd">{d}</span>{/each}
  </div>
  <div class="ds">
    {#each Array(fd(vy, vm)).fill(null) as _}
      <span class="dy e"></span>
    {/each}
    {#each Array(dim(vy, vm)).fill(null) as _, i}
      {@const day = i + 1}
      {@const ds = `${vy}-${String(vm + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`}
      {@const has = availableDates.includes(ds)}
      {@const sel = ds === selectedDate}
      {#if has}
        <button class="dy av" class:sel onclick={() => pick(day)}>{day}</button>
      {:else}
        <span class="dy ua">{day}</span>
      {/if}
    {/each}
  </div>
</div>

<style>
  .bk {
    position: fixed;
    inset: 0;
    z-index: 90;
    background: rgba(0, 0, 0, 0.3);
    border: none;
    cursor: default;
    animation: fi 150ms ease-out;
  }

  .pk {
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    z-index: 100;
    background: var(--bg-elevated);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-lg);
    padding: 18px;
    width: 280px;
    animation: si 200ms var(--ease-out);
  }

  .hd {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 14px;
  }

  .ml {
    font-size: 0.78rem;
    color: var(--text-primary);
    font-weight: 600;
  }

  .nb {
    color: var(--text-muted);
    width: 32px;
    height: 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: var(--radius-sm);
    transition: color 150ms, background 150ms;
    min-width: auto;
    min-height: auto;
  }

  .nb:hover {
    color: var(--text-primary);
    background: var(--bg-surface);
  }

  .wk {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    text-align: center;
    margin-bottom: 4px;
  }

  .wd {
    font-size: 0.6rem;
    color: var(--text-muted);
    padding: 4px 0;
    font-weight: 500;
  }

  .ds {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    text-align: center;
    gap: 2px;
  }

  .dy {
    aspect-ratio: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.7rem;
    border-radius: var(--radius-sm);
    font-variant-numeric: tabular-nums;
  }

  .av {
    color: var(--text-primary);
    cursor: pointer;
    transition: background 150ms;
  }

  .av:hover {
    background: var(--bg-surface);
  }

  .sel {
    background: var(--accent);
    color: #fff;
    font-weight: 600;
  }

  .sel:hover {
    background: var(--accent-strong);
    color: #fff;
  }

  .ua {
    color: var(--text-muted);
    opacity: 0.25;
  }

  .e {
    visibility: hidden;
  }

  @keyframes fi {
    from { opacity: 0; }
    to { opacity: 1; }
  }

  @keyframes si {
    from { opacity: 0; transform: translate(-50%, -50%) scale(0.92); }
    to { opacity: 1; transform: translate(-50%, -50%) scale(1); }
  }
</style>
