export const ACTIVITY_TYPES = [
  { id: 'coding',   color: 'var(--accent)',         label: '编程' },
  { id: 'browsing', color: 'var(--accent-orange)',  label: '浏览' },
  { id: 'reading',  color: 'var(--accent-pink)',    label: '阅读' },
  { id: 'meeting',  color: 'var(--accent-amber)',   label: '会议' },
  { id: 'idle',     color: 'var(--text-muted)',     label: '空闲' },
  { id: 'other',    color: 'var(--text-secondary)', label: '其他' },
];

const _byId = Object.fromEntries(ACTIVITY_TYPES.map(t => [t.id, t]));

export function activityColor(id) {
  return (_byId[id] || _byId.other).color;
}

export function activityLabel(id) {
  return (_byId[id] && _byId[id].label) || id;
}
