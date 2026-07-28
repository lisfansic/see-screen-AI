<script>
  import DashboardHero from './DashboardHero.svelte';
  import LetterCard from './LetterCard.svelte';
  import TimelineStrip from './TimelineStrip.svelte';
  import TodoList from './TodoList.svelte';
  import ChatPanel from './ChatPanel.svelte';
  import ScreenshotViewer from './ScreenshotViewer.svelte';

  let { date = '', chatFocus = 0, rightPanelWidth = 300, startRightDrag = () => {}, isDragging = false, onDataUpdate = () => {} } = $props();
  let letter = $state(null), focusScore = $state(null), todos = $state([]), summaryTotalEvents = $state(null), activities = $state([]), allSummaries = $state([]), loadingSummary = $state(true), loadingActivities = $state(true);
  let generatingSummary = $state(false);
  let generateError = $state('');
  let generatePolling = $state(false);
  let viewerScreenshots = $state([]), viewerIndex = $state(0);

  $effect(() => {
    if (!date) return;
    const ctrl = new AbortController();
    loadSummary(date, ctrl.signal);
    loadActivities(date, ctrl.signal);
    loadAll(ctrl.signal);
    const t1 = setInterval(() => loadActivities(date, ctrl.signal, true), 15000);
    const t2 = setInterval(() => loadSummary(date, ctrl.signal, true), 60000);
    return () => { ctrl.abort(); clearInterval(t1); clearInterval(t2); };
  });

  $effect(() => {
    if (!loadingActivities) {
      onDataUpdate(activities, { focus_score: focusScore, total_events: summaryTotalEvents });
    }
  });

  async function loadSummary(d, sig, silent = false) {
    if (!silent) loadingSummary = true;
    try {
      const r = await fetch(`/api/summaries/${d}`, { signal: sig });
      const data = await r.json();
      if (!sig.aborted) {
        if (data.status === 'generating') {
          if (!generatePolling) startGeneratePolling(d);
        } else if (!data.error) {
          letter = data.summary || null;
          focusScore = data.focus_score ?? null;
          summaryTotalEvents = data.total_events ?? null;
          generatingSummary = false;
          generateError = '';
          generatePolling = false;
          if (data.todo_inferred) {
            try { todos = JSON.parse(data.todo_inferred); } catch (_) { todos = []; }
          }
        } else {
          letter = null; focusScore = null; summaryTotalEvents = null; todos = [];
        }
      }
    } catch (_) {}
    if (!sig.aborted) loadingSummary = false;
  }

  async function loadActivities(d, sig, silent = false) {
    if (!silent) loadingActivities = true;
    try {
      const r = await fetch(`/api/activities?from=${d}T00:00:00&to=${d}T23:59:59`, { signal: sig });
      const data = await r.json();
      if (!sig.aborted) activities = data.items || [];
    } catch (_) { if (!sig.aborted) activities = []; }
    if (!sig.aborted) loadingActivities = false;
  }

  async function loadAll(sig) {
    try {
      const r = await fetch('/api/summaries', { signal: sig });
      const data = await r.json();
      if (!sig.aborted) allSummaries = data.items || [];
    } catch (_) { if (!sig.aborted) allSummaries = []; }
  }

  let computedEventCount = $derived(activities.reduce((s, a) => {
    try { return s + JSON.parse(a.event_ids || '[]').length; } catch { return s + 1; }
  }, 0));

  let heroSummary = $derived({
    focus_score: focusScore ?? null,
    total_events: summaryTotalEvents ?? computedEventCount,
  });

  function startGeneratePolling(d) {
    if (generatePolling) return;
    generatePolling = true;
    generatingSummary = true;
    generateError = '';
    const poll = setInterval(async () => {
      try {
        const r = await fetch(`/api/summaries/${d}`);
        const data = await r.json();
        if (data.status === 'generating') return;
        clearInterval(poll);
        generatePolling = false;
        generatingSummary = false;
        if (!data.error) {
          letter = data.summary || null;
          focusScore = data.focus_score ?? null;
          summaryTotalEvents = data.total_events ?? null;
          if (data.todo_inferred) {
            try { todos = JSON.parse(data.todo_inferred); } catch (_) { todos = []; }
          }
        }
      } catch (_) {}
    }, 3000);
    setTimeout(() => { clearInterval(poll); generatePolling = false; generatingSummary = false; }, 180000);
  }

  async function generateSummary() {
    generatingSummary = true;
    generateError = '';
    try {
      const ctrl = new AbortController();
      const timeout = setTimeout(() => ctrl.abort(), 5000);
      const r = await fetch(`/api/summaries/generate?date=${encodeURIComponent(date)}`, { method: 'POST', signal: ctrl.signal });
      clearTimeout(timeout);
      const data = await r.json();
      if (data.status === 'generating') {
        startGeneratePolling(date);
      } else if (data.status === 'error') {
        generatingSummary = false;
        generateError = data.message || '生成失败';
      }
    } catch (_) {
      generatingSummary = false;
      generateError = '请求超时，请稍后再试';
    }
  }
</script>

<div class="page-layout" class:dragging={isDragging}>
  <div class="center-col">
    <DashboardHero summary={heroSummary} {activities} {allSummaries} />
    <TimelineStrip loading={loadingActivities} {activities} onScreenshotClick={(src) => { viewerScreenshots = [src]; viewerIndex = 0; }} />
  </div>

  <button class="drag-handle" class:active={isDragging} onmousedown={startRightDrag} aria-label="拖拽调整右侧面板宽度"></button>

  <aside class="right-panel" style="width:{rightPanelWidth}px">
    <div class="panel-inner">
      <LetterCard {letter} loading={loadingSummary} generating={generatingSummary} error={generateError} onGenerate={generateSummary} />
      <TodoList items={todos} />
      <ChatPanel focusSignal={chatFocus} />
    </div>
  </aside>
</div>

{#if viewerScreenshots.length > 0}
  <ScreenshotViewer screenshots={viewerScreenshots} initialIndex={viewerIndex} onClose={() => viewerScreenshots = []} />
{/if}

<style>
  .page-layout {
    display: flex;
    gap: 0;
    padding: 40px 48px 80px;
  }

  .page-layout.dragging {
    cursor: col-resize;
    user-select: none;
  }

  .center-col {
    flex: 1;
    min-width: 300px;
    display: flex;
    flex-direction: column;
    gap: 28px;
    padding-right: 18px;
  }

  .drag-handle {
    width: 6px;
    flex-shrink: 0;
    cursor: col-resize;
    background: transparent;
    transition: background 150ms var(--ease-out);
    z-index: 10;
    position: relative;
    margin-right: 6px;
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

  .right-panel {
    flex-shrink: 0;
    min-width: 240px;
    max-width: 500px;
  }

  .panel-inner {
    position: sticky;
    top: 24px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    max-height: calc(100vh - 48px);
    overflow-y: auto;
    padding: 20px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
  }

  @media (max-width: 1024px) {
    .page-layout {
      flex-direction: column;
      padding: 32px 24px 80px;
      gap: 0;
    }

    .center-col {
      padding-right: 0;
    }

    .drag-handle {
      display: none;
    }

    .right-panel {
      width: 100% !important;
      min-width: 0;
      max-width: none;
      flex-shrink: 1;
    }

    .panel-inner {
      position: static;
      max-height: none;
    }
  }

  @media (max-width: 768px) {
    .page-layout {
      padding: 24px 16px 80px;
    }

    .panel-inner {
      padding: 16px;
    }
  }
</style>
