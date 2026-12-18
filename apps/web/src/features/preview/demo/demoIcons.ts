const iconPaths: Record<string, string> = {
  bolt: '<path d="M13 2 4.5 13.5H11l-1 8.5 8.5-11.5H12l1-8.5Z" fill="currentColor" stroke="none"/>',
  shield:
    '<path d="M12 3 5.5 5.8v5.4c0 4.1 2.7 7.4 6.5 8.8 3.8-1.4 6.5-4.7 6.5-8.8V5.8L12 3Z"/><path d="m9.2 11.8 2 2 3.6-3.8"/>',
  chart: '<path d="M5 20h14"/><path d="M7 16v-4"/><path d="M12 16V6"/><path d="M17 16V9"/>',
  headphones:
    '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3.5" y="13.5" width="4" height="6" rx="2"/><rect x="16.5" y="13.5" width="4" height="6" rx="2"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 1.8"/>',
  target:
    '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1" fill="currentColor"/>',
  layers:
    '<path d="m12 3 8.5 4.5L12 12 3.5 7.5 12 3Z"/><path d="m4 12 8 4.2 8-4.2"/><path d="m4 16.5 8 4.2 8-4.2"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  play: '<path d="M8.5 5.8v12.4L19 12 8.5 5.8Z" fill="currentColor" stroke="none"/>',
  arrow: '<path d="M4 12h15"/><path d="m13 6 6 6-6 6"/>',
  sparkle:
    '<path d="M12 3.5 13.8 9l5.7 1.8-5.7 1.8L12 18.5l-1.8-5.9-5.7-1.8L10.2 9 12 3.5Z" fill="currentColor" stroke="none"/>',
  x: '<path d="m6 6 12 12"/><path d="m18 6-12 12"/>',
};

export function demoIcon(name: string, size = 18): string {
  const body = iconPaths[name] ?? iconPaths.check;
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
}

export function brandMark(): string {
  return '<svg width="18" height="18" viewBox="0 0 32 32" fill="none" aria-hidden="true"><path d="M15.1 4.4c.4-.8 1.5-.8 1.9 0l9.2 18.4c.6 1.1-.2 2.4-1.5 2.4h-5c-.6 0-1.2-.3-1.5-.9L16 20l-2.2 4.3c-.3.6-.9.9-1.5.9h-5c-1.3 0-2.1-1.3-1.5-2.4L15.1 4.4Z" fill="currentColor"/></svg>';
}

export function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
