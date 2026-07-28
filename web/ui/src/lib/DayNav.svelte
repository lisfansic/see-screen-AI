<script>
  import DayPicker from './DayPicker.svelte';
  let { currentDate = '', availableDates = [], onDateChange = () => {} } = $props();
  let pickerOpen = $state(false);

  function fmt(ds) {
    if(!ds)return'';
    const[y,m,d]=ds.split('-').map(Number);
    const dt=new Date(y,m-1,d);
    const wd=['周日','周一','周二','周三','周四','周五','周六'];
    const now=new Date();const yd=new Date(now);yd.setDate(yd.getDate()-1);
    const today=dt.toDateString()===now.toDateString();
    const yesterday=dt.toDateString()===yd.toDateString();
    const lb=today?'今天':yesterday?'昨天':'';
    return `${y}.${String(m).padStart(2,'0')}.${String(d).padStart(2,'0')} ${wd[dt.getDay()]} ${lb}`;
  }
  function pv(){const i=availableDates.indexOf(currentDate);if(i<availableDates.length-1)onDateChange(availableDates[i+1])}
  function nx(){const i=availableDates.indexOf(currentDate);if(i>0)onDateChange(availableDates[i-1])}
</script>

<nav class="nav">
  <div class="row">
    <button class="ar" onclick={pv} disabled={availableDates.indexOf(currentDate)>=availableDates.length-1} aria-label="前一天">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 18l-6-6 6-6"/></svg>
    </button>
    <button class="dt" onclick={()=>pickerOpen=!pickerOpen}>
      <span class="dtx">{fmt(currentDate)}</span>
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>
    </button>
    <button class="ar" onclick={nx} disabled={availableDates.indexOf(currentDate)<=0} aria-label="后一天">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 6l6 6-6 6"/></svg>
    </button>
  </div>
</nav>
{#if pickerOpen}<DayPicker {availableDates} selectedDate={currentDate} onSelect={(d)=>{onDateChange(d);pickerOpen=false}} onClose={()=>pickerOpen=false}/>{/if}

<style>
  .nav{position:sticky;top:0;z-index:30;padding:10px 0;background:var(--bg-glass);backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);border-bottom:1px solid var(--border)}
  .row{display:flex;align-items:center;justify-content:center;gap:14px;max-width:1200px;margin:0 auto}
  .ar{color:var(--text-muted);width:32px;height:32px;display:flex;align-items:center;justify-content:center;border-radius:var(--radius-sm);transition:color 150ms var(--ease-out),background 150ms var(--ease-out)}
  .ar:hover:not(:disabled){color:var(--text-primary);background:var(--bg-elevated)}
  .ar:disabled{opacity:0.2;cursor:default}
  .dt{display:flex;align-items:center;gap:8px;padding:5px 14px;border:1px solid var(--border);border-radius:var(--radius-full);transition:border-color 150ms var(--ease-out),background 150ms var(--ease-out)}
  .dt:hover{border-color:var(--border-hover);background:var(--bg-elevated)}
  .dtx{font-family:var(--font-mono);font-size:0.75rem;font-weight:500;color:var(--text-primary);font-variant-numeric:tabular-nums}
</style>
