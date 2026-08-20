// Uses screen coordinates because the iframe moves under the pointer as it grows.
export function attachResizeGrip(
  doc: Document,
  box: HTMLElement,
  onLeft: boolean,
  onSize: (width: number, height: number) => void,
  spread = 1,
) {
  const win = doc.defaultView;
  if (!win) return;
  const grips: [string, number, number][] = [['t', 0, 1]];
  if (spread > 1 || !onLeft) grips.push(['l', -1, 0], ['tl', -1, 1]);
  if (spread > 1 || onLeft) grips.push(['r', 1, 0], ['tr', 1, 1]);

  for (const [side, x, y] of grips) {
    const grip = doc.createElement('div');
    grip.className = `sa-rz ${side}`;
    grip.setAttribute('aria-hidden', 'true');
    box.appendChild(grip);

    grip.addEventListener('pointerdown', (down: PointerEvent) => {
      down.preventDefault();
      grip.setPointerCapture(down.pointerId);
      const start = { x: down.screenX, y: down.screenY, w: win.innerWidth, h: win.innerHeight };
      box.classList.add('resizing');
      box.style.cursor = win.getComputedStyle(grip).cursor;
      grip.onpointermove = (ev: PointerEvent) =>
        onSize(start.w + (ev.screenX - start.x) * x * spread, start.h + (start.y - ev.screenY) * y);
      grip.onpointerup = grip.onlostpointercapture = () => {
        grip.onpointermove = grip.onpointerup = grip.onlostpointercapture = null;
        box.classList.remove('resizing');
        box.style.cursor = '';
      };
    });
  }
}
