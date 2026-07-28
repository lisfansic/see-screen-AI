<script>
  import Sidebar from './lib/Sidebar.svelte';
  import TodayPage from './lib/TodayPage.svelte';
  import SettingsPanel from './lib/SettingsPanel.svelte';

  let availableDates = $state([]);
  let currentDate = $state('');
  let chatFocus = $state(0);
  let settingsOpen = $state(false);
  let cancelled = false;

  let sidebarActivities = $state([]);
  let sidebarSummary = $state({});

  let sidebarWidth = $state(280);
  let rightPanelWidth = $state(300);

  let dragRegion = $state(null);
  let dragStartX = $state(0);
  let dragStartW = $state(0);

  const MIN_SIDEBAR = 200, MAX_SIDEBAR = 420;
  const MIN_RIGHT = 240, MAX_RIGHT = 500;

  $effect(() => { cancelled = false; loadDates(); return () => { cancelled = true; }; });

  async function loadDates() {
    try {
      const r = await fetch('/api/summaries'); const d = await r.json();
      const items = d.items || []; const dates = items.map(i => i.date).sort().reverse();
      if (cancelled) return;
      availableDates = dates;
      if (dates.length > 0 && !currentDate) currentDate = dates[0];
    } catch (_) { if (!cancelled) availableDates = []; }
  }

  function onDateChange(d) { currentDate = d; }

  function onDataUpdate(activities, summary) {
    sidebarActivities = activities;
    sidebarSummary = summary;
  }

  function focusChat() { chatFocus++; }

  function startSidebarDrag(e) {
    dragRegion = 'sidebar';
    dragStartX = e.clientX;
    dragStartW = sidebarWidth;
  }

  function startRightDrag(e) {
    dragRegion = 'right';
    dragStartX = e.clientX;
    dragStartW = rightPanelWidth;
  }

  function onDragMove(e) {
    if (!dragRegion) return;
    const delta = e.clientX - dragStartX;
    if (dragRegion === 'sidebar') {
      sidebarWidth = Math.min(MAX_SIDEBAR, Math.max(MIN_SIDEBAR, dragStartW + delta));
    } else if (dragRegion === 'right') {
      rightPanelWidth = Math.min(MAX_RIGHT, Math.max(MIN_RIGHT, dragStartW - delta));
    }
  }

  function endDrag() { dragRegion = null; }

  function hkd(e) {
    if ((e.key === 'k' || e.key === 'K') && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      focusChat();
    }
  }
</script>

<svelte:window onkeydown={hkd} onmousemove={onDragMove} onmouseup={endDrag} />

<div class="app-shell" class:dragging={dragRegion !== null}>
  <Sidebar width={sidebarWidth} {currentDate} {availableDates} activities={sidebarActivities} summary={sidebarSummary} {onDateChange} onSettings={() => settingsOpen = true} />

  <button class="drag-handle" class:active={dragRegion === 'sidebar'} onmousedown={startSidebarDrag} aria-label="拖拽调整侧栏宽度"></button>

  <main class="main" style="margin-left:0; min-width:0;">
    {#if currentDate}
      <TodayPage date={currentDate} key={currentDate} {onDataUpdate} {chatFocus} {rightPanelWidth} startRightDrag={startRightDrag} isDragging={dragRegion === 'right'} />
    {:else}
      <div class="wl">
        <svg class="wl-icon" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
        <p class="w1">等待数据采集</p>
        <p class="w2">保持屏幕活动，系统将自动记录和分析</p>
      </div>
    {/if}
  </main>
</div>

<SettingsPanel open={settingsOpen} onClose={() => settingsOpen = false} />

<style>
  .app-shell {
    display: flex;
    height: 100vh;
  }

  .app-shell.dragging {
    cursor: col-resize;
    user-select: none;
  }

  .drag-handle {
    width: 6px;
    flex-shrink: 0;
    cursor: col-resize;
    background: transparent;
    transition: background 150ms var(--ease-out);
    z-index: 40;
    position: relative;
    min-width: 6px;
    min-height: auto;
    padding: 0;
    border: none;
  }

  .drag-handle::after {
    content: '';
    position: absolute;
    inset: 0 -4px;
  }

  .drag-handle:hover,
  .drag-handle.active {
    background: var(--accent-subtle);
  }

  .main {
    flex: 1;
    height: 100vh;
    overflow-y: auto;
    min-width: 0;
  }

  .wl {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 100%;
    gap: 12px;
  }

  .wl-icon {
    opacity: 0.4;
  }

  .w1 {
    font-size: 0.95rem;
    font-weight: 600;
    color: var(--text-primary);
  }

  .w2 {
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  @media (max-width: 768px) {
    .app-shell {
      flex-direction: column;
    }

    .drag-handle {
      display: none;
    }

    .main {
      height: auto;
      flex: 1;
      min-height: 0;
    }
  }
</style>
