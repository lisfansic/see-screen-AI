<script>
  let { letter = null, loading = false, generating = false, error = '', onGenerate = () => {} } = $props();
</script>

<div class="brief">
  <div class="brief-inner">
    <div class="head">
      <span class="accent-line"></span>
      <span class="title">AI 分析简报</span>
    </div>
    <div class="body">
      {#if loading || generating}
        <span class="pulse">
          {generating ? '后台生成中' : '分析中'}<span class="dots"><span>.</span><span>.</span><span>.</span></span>
        </span>
      {:else if error}
        <div class="empty-state">
          <p class="error-msg">{error}</p>
          <button class="generate-btn retry" onclick={onGenerate}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/></svg>
            <span>重试</span>
          </button>
        </div>
      {:else if letter}
        <p class="text">{letter}</p>
      {:else}
        <div class="empty-state">
          <p class="empty">暂无数据</p>
          <button class="generate-btn" onclick={onGenerate}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
            <span>生成 AI 简报</span>
          </button>
        </div>
      {/if}
    </div>
  </div>
</div>

<style>
  .brief {
    border-radius: var(--radius-lg);
    background: var(--bg-surface);
    border: 1px solid var(--border);
    overflow: hidden;
    position: relative;
  }

  .brief::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: linear-gradient(90deg, var(--accent), var(--accent-strong), var(--accent-orange));
    opacity: 0.8;
  }

  .brief-inner {
    padding: 20px 22px;
  }

  .head {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 10px;
  }

  .accent-line {
    width: 4px;
    height: 16px;
    border-radius: 2px;
    background: var(--accent);
  }

  .title {
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-secondary);
  }

  .body {
    font-size: 0.8rem;
    line-height: 1.7;
    color: var(--text-secondary);
  }

  .text {
    white-space: pre-wrap;
  }

  .empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    padding: 8px 0;
  }

  .empty {
    color: var(--text-muted);
    font-size: 0.78rem;
  }

  .error-msg {
    color: var(--accent-red);
    font-size: 0.72rem;
    text-align: center;
  }

  .generate-btn {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 18px;
    background: var(--accent-subtle);
    color: var(--accent-strong);
    border: 1px solid var(--accent);
    border-radius: var(--radius-md);
    font-size: 0.72rem;
    font-weight: 600;
    transition: background 150ms var(--ease-out), transform 150ms var(--ease-out);
  }

  .generate-btn:hover {
    background: var(--accent);
    color: #fff;
  }

  .generate-btn.retry {
    border-color: var(--accent-red);
    color: var(--accent-red);
    background: transparent;
  }

  .generate-btn.retry:hover {
    background: var(--accent-red);
    color: #fff;
  }

  .pulse {
    color: var(--text-muted);
  }

  .dots span {
    animation: p 1.2s infinite;
    opacity: 0;
  }

  .dots span:nth-child(2) { animation-delay: .2s; }
  .dots span:nth-child(3) { animation-delay: .4s; }

  @keyframes p {
    0%, 60% { opacity: 0; }
    100% { opacity: 1; }
  }
</style>
