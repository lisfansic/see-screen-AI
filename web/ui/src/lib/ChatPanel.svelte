<script>
  import { onMount } from 'svelte';

  let { focusSignal = 0 } = $props();
  let messages = $state([]);
  let input = $state('');
  let loading = $state(false);
  let errorMessage = $state('');
  let inputEl = $state(null);

  $effect(() => {
    if (focusSignal > 0 && inputEl) {
      inputEl.focus();
      inputEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  });

  onMount(async () => {
    try {
      const r = await fetch('/api/chat/messages');
      const data = await r.json();
      if (data.messages) messages = data.messages;
    } catch (e) {
      errorMessage = '加载消息历史失败';
    }
  });

  async function send() {
    if (!input.trim()) return;
    const msg = input.trim();
    messages = [...messages, { role: 'user', content: msg }];
    input = '';
    const ai = messages.length;
    messages = [...messages, { role: 'assistant', content: '' }];
    let fc = '';
    loading = true;
    try {
      const r = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: msg }),
      });
      const rd = r.body.getReader();
      const dc = new TextDecoder();
      while (true) {
        const { done, value } = await rd.read();
        if (done) break;
        fc += dc.decode(value, { stream: true });
        messages = messages.with(ai, { role: 'assistant', content: fc });
      }
    } catch (e) {
      errorMessage = '流式请求失败，尝试非流式回复...';
      try {
        const r = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: msg }),
        });
        const d = await r.json();
        messages = messages.with(ai, { role: 'assistant', content: d.reply });
        errorMessage = '';
      } catch (e2) {
        errorMessage = '无法连接服务器，请检查网络';
        messages = messages.with(ai, { role: 'assistant', content: '错误：无法连接' });
      }
    }
    loading = false;
  }

  function dismissError() {
    errorMessage = '';
  }

  function ikd(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
  }
</script>

<div class="chat">
  <div class="chat-header">
    <span class="chat-dot"></span>
    <span class="chat-title">AI 对话</span>
  </div>

  {#if errorMessage}
    <div class="chat-error" onclick={dismissError} role="alert">
      <span>{errorMessage}</span>
      <button class="dismiss-btn" aria-label="关闭">&times;</button>
    </div>
  {/if}

  <div class="chat-messages">
    {#if messages.length === 0}
      <div class="chat-empty">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/></svg>
        <p>向 AI 询问...</p>
      </div>
    {/if}
    {#each messages as m}
      {@const isUser = m.role === 'user'}
      <div class="msg-row" class:user={isUser}>
        {#if !isUser}
          <span class="avatar-ai">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="var(--accent)"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
          </span>
        {/if}
        <div class="msg" class:user={isUser}>{m.content}</div>
      </div>
    {/each}
    {#if loading}
      <div class="msg-row">
        <span class="avatar-ai">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="var(--accent)"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
        </span>
        <div class="msg typing">
          <span class="dot"></span><span class="dot"></span><span class="dot"></span>
        </div>
      </div>
    {/if}
  </div>

  <div class="chat-input-row">
    <input bind:value={input} bind:this={inputEl} onkeydown={ikd} placeholder="输入消息..." />
    <button class="send-btn" onclick={send} disabled={!input.trim()} aria-label="发送">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>
    </button>
  </div>
</div>

<style>
  .chat {
    display: flex;
    flex-direction: column;
    min-height: 320px;
    flex: 1;
  }

  .chat-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
    flex-shrink: 0;
  }

  .chat-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent);
  }

  .chat-title {
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--text-secondary);
  }

  .chat-messages {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 12px;
    background: var(--bg-default);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    margin-bottom: 10px;
    min-height: 160px;
    max-height: 360px;
  }

  .chat-empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    flex: 1;
    color: var(--text-muted);
    font-size: 0.72rem;
    padding: 20px;
  }

  .msg-row {
    display: flex;
    gap: 8px;
    align-items: flex-start;
  }

  .msg-row.user {
    justify-content: flex-end;
  }

  .avatar-ai {
    flex-shrink: 0;
    width: 24px;
    height: 24px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--accent-subtle);
    border-radius: var(--radius-sm);
  }

  .msg {
    padding: 8px 12px;
    border-radius: var(--radius-md);
    font-size: 0.74rem;
    line-height: 1.5;
    max-width: 85%;
    word-break: break-word;
  }

  .msg:not(.user) {
    background: var(--bg-surface);
    color: var(--text-secondary);
    border: 1px solid var(--border);
  }

  .msg.user {
    background: var(--accent);
    color: #fff;
  }

  .msg.typing {
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 10px 14px;
  }

  .msg.typing .dot {
    width: 5px;
    height: 5px;
    border-radius: 50%;
    background: var(--text-muted);
    animation: bounce 1.2s infinite;
  }

  .msg.typing .dot:nth-child(2) { animation-delay: .2s; }
  .msg.typing .dot:nth-child(3) { animation-delay: .4s; }

  @keyframes bounce {
    0%, 60%, 100% { transform: translateY(0); }
    30% { transform: translateY(-4px); }
  }

  .chat-input-row {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }

  .chat-input-row input {
    flex: 1;
    padding: 8px 14px;
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-full);
    color: var(--text-primary);
    font-size: 0.74rem;
    outline: none;
    transition: border-color 150ms var(--ease-out);
    min-height: 40px;
  }

  .chat-input-row input:focus {
    border-color: var(--accent);
  }

  .chat-input-row input::placeholder {
    color: var(--text-muted);
  }

  .send-btn {
    flex-shrink: 0;
    width: 40px;
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    background: var(--accent);
    color: #fff;
    transition: opacity 150ms var(--ease-out), transform 150ms var(--ease-out);
  }

  .send-btn:hover:not(:disabled) {
    opacity: 0.9;
    transform: scale(1.05);
  }

  .send-btn:disabled {
    opacity: 0.3;
    cursor: default;
  }

  .chat-error {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 8px 14px;
    margin-bottom: 8px;
    background: #fef2f2;
    border: 1px solid #fecaca;
    border-radius: var(--radius-md);
    color: #b91c1c;
    font-size: 0.72rem;
    cursor: pointer;
  }

  .dismiss-btn {
    background: none;
    border: none;
    color: #b91c1c;
    font-size: 1.1rem;
    cursor: pointer;
    padding: 0 0 0 8px;
    line-height: 1;
  }
</style>
