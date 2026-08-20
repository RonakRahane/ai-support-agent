const PRIVACY_SEEN_KEY = 'sa_widget_privacy_seen';

export function bindPrivacyNote(root: HTMLElement) {
  const note = root.querySelector('.sa-fin-privacy');
  if (!note) return;
  const store = root.ownerDocument.defaultView?.localStorage;
  try { if (store?.getItem(PRIVACY_SEEN_KEY)) { note.remove(); return; } } catch { /* unreadable storage: the note shows */ }
  note.querySelector('.sa-fin-privacy-x')?.addEventListener('click', () => {
    note.remove();
    try { store?.setItem(PRIVACY_SEEN_KEY, '1'); } catch { /* private mode: closed for this visit only */ }
  });
}
