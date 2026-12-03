// Drag-to-dock sideline controller with magnetic edge attraction and FLIP undock.

export interface DockControllerOptions {
  dragEl: HTMLElement;
  targetEl: HTMLElement;
  isInsideIframe?: boolean;
  baseTransform?: string;
  canDrag?: () => boolean;
  onDock?: (docked: boolean, side?: 'left' | 'right') => void;
  onClick?: () => void;
}

const CLICK_MAX_MS = 500;
const CLICK_MAX_PX = 8;
const DRAG_MIN_PX = 10;
const MAGNET_ENTER = 140;
const MAGNET_LEAVE = 180;

export function attachSidelineDock({
  dragEl,
  targetEl,
  isInsideIframe = false,
  baseTransform = '',
  canDrag,
  onDock,
  onClick,
}: DockControllerOptions): () => void {
  const win = targetEl.ownerDocument.defaultView ?? window;

  const ps = (k: string, v: string) => targetEl.style.setProperty(k, v, 'important');
  const us = (k: string) => targetEl.style.removeProperty(k);

  let isDragging = false;
  let isDocked = false;
  let isMagnetized = false;
  let magnetSide: 'left' | 'right' = 'right';

  let startHostX = 0;
  let startHostY = 0;
  let maxTravel = 0;
  let pointerId = -1;
  let downAt = 0;
  let blockClick = false;

  // Snapshot of pre-dock inline cssText (never overwritten while docked)
  let savedCssText = targetEl.style.cssText;

  const onDown = (e: PointerEvent) => {
    if (e.button !== 0) return;
    const target = e.target as HTMLElement | null;
    if (target?.closest('button,a,select')) return;
    if (!isInsideIframe && target?.closest('input,textarea')) return;
    if (canDrag && !canDrag()) return;
    if (isInsideIframe && target?.closest('textarea')) e.preventDefault();

    pointerId = e.pointerId;

    if (isInsideIframe) {
      const rect = targetEl.getBoundingClientRect();
      startHostX = rect.left + e.clientX;
      startHostY = rect.top + e.clientY;
    } else {
      startHostX = e.clientX;
      startHostY = e.clientY;
    }

    maxTravel = 0;
    isDragging = false;
    isMagnetized = false;

    // Only capture original styles when starting from the un-docked state
    if (!isDocked) {
      savedCssText = targetEl.style.cssText;
    }

    downAt = Date.now();
    try { dragEl.setPointerCapture(pointerId); } catch { /* ignore */ }
  };

  const onMove = (e: PointerEvent) => {
    if (e.pointerId !== pointerId) return;

    let hostX: number;
    let hostY: number;
    if (isInsideIframe) {
      const rect = targetEl.getBoundingClientRect();
      hostX = rect.left + e.clientX;
      hostY = rect.top + e.clientY;
    } else {
      hostX = e.clientX;
      hostY = e.clientY;
    }

    const dx = hostX - startHostX;
    const dy = hostY - startHostY;
    const travel = Math.hypot(dx, dy);
    maxTravel = Math.max(maxTravel, travel);

    if (!isDragging) {
      if (travel < DRAG_MIN_PX) return;
      isDragging = true;
      ps('transition', 'none');
      dragEl.classList.add('sa-dragging');
      try { (dragEl.ownerDocument.activeElement as HTMLElement)?.blur(); } catch { /* ignore */ }
    }

    if (isDocked) {
      ps('top', `${Math.max(20, Math.min(win.innerHeight - 70, hostY - 24))}px`);
      return;
    }

    const distRight = win.innerWidth - hostX;
    const distLeft = hostX;
    const startDistRight = win.innerWidth - startHostX;
    const startDistLeft = startHostX;

    const canSnapRight = (startDistRight >= 100 || dx > 20) && distRight < (isMagnetized && magnetSide === 'right' ? MAGNET_LEAVE : MAGNET_ENTER);
    const canSnapLeft = (startDistLeft >= 100 || dx < -20) && distLeft < (isMagnetized && magnetSide === 'left' ? MAGNET_LEAVE : MAGNET_ENTER);

    // Magnetic edge attraction: snaps to edge and smoothly morphs into sidebar
    if (canSnapRight || canSnapLeft) {
      const side: 'left' | 'right' = canSnapRight ? 'right' : 'left';
      const snapTop = Math.max(30, Math.min(win.innerHeight - 80, hostY - 24));

      if (!isMagnetized || magnetSide !== side) {
        isMagnetized = true;
        magnetSide = side;

        targetEl.classList.add('sa-docked-sideline', `sa-docked-${side}`);
        targetEl.classList.remove(side === 'right' ? 'sa-docked-left' : 'sa-docked-right');

        ps('transition', 'width .28s cubic-bezier(0.19, 1, 0.22, 1), height .28s cubic-bezier(0.19, 1, 0.22, 1), transform .26s cubic-bezier(0.19, 1, 0.22, 1), border-radius .25s ease, opacity .2s ease');

        const w = isInsideIframe ? '20px' : '5px';
        const h = isInsideIframe ? '48px' : '42px';

        ps('width', w);
        ps('max-width', w);
        ps('min-width', w);
        ps('height', h);
        ps('min-height', h);
        ps('border-radius', '999px');
        ps('bottom', 'auto');
        ps('transform', 'none');
        ps('top', `${snapTop}px`);

        const edgeOffset = isInsideIframe ? '0' : '10px';
        if (side === 'right') {
          ps('right', edgeOffset);
          ps('left', 'auto');
        } else {
          ps('left', edgeOffset);
          ps('right', 'auto');
        }

        onDock?.(true, side);
      } else {
        ps('transition', 'none');
        ps('top', `${snapTop}px`);
      }
      return;
    }

    // Detach from magnet if user drags back into page center
    if (isMagnetized) {
      isMagnetized = false;
      targetEl.classList.remove('sa-docked-sideline', 'sa-docked-left', 'sa-docked-right');
      targetEl.style.cssText = savedCssText;

      ps('transition', 'width .24s cubic-bezier(0.19, 1, 0.22, 1), height .24s cubic-bezier(0.19, 1, 0.22, 1), border-radius .2s ease');
      const prefix = baseTransform ? `${baseTransform} ` : '';
      ps('transform', `${prefix}translate3d(${dx}px,${dy}px,0)`);

      onDock?.(false);
      return;
    }

    // Free dragging
    ps('transition', 'none');
    const prefix = baseTransform ? `${baseTransform} ` : '';
    ps('transform', `${prefix}translate3d(${dx}px,${dy}px,0)`);
  };

  const onUp = (e: PointerEvent) => {
    if (e.pointerId !== pointerId) return;
    pointerId = -1;
    try { dragEl.releasePointerCapture(e.pointerId); } catch { /* ignore */ }
    dragEl.classList.remove('sa-dragging');

    if (!isDragging) {
      if (isDocked) {
        blockClick = true;
        setTimeout(() => { blockClick = false; }, 250);
        undock();
        return;
      }
      const isQuickTap = Date.now() - downAt < CLICK_MAX_MS && maxTravel < CLICK_MAX_PX;
      if (!isQuickTap) {
        blockClick = true;
        setTimeout(() => { blockClick = false; }, 100);
        return;
      }
      onClick?.();
      return;
    }

    blockClick = true;
    setTimeout(() => { blockClick = false; }, 100);
    isDragging = false;

    // Released while magnetically attracted: lock into docked state
    if (isMagnetized) {
      isDocked = true;
      isMagnetized = false;
      us('transition');
      onDock?.(true, magnetSide);
      return;
    }

    if (isDocked) {
      us('transition');
      return;
    }

    // Released outside magnetic zone: spring back to home position
    ps('transition', 'transform .42s cubic-bezier(0.19, 1, 0.22, 1)');
    ps('transform', baseTransform || 'none');
    win.setTimeout(() => {
      us('transition');
      if (!baseTransform) us('transform');
    }, 450);
  };

  function undock() {
    isDocked = false;
    isMagnetized = false;

    const firstRect = targetEl.getBoundingClientRect();
    targetEl.classList.remove('sa-docked-sideline', 'sa-docked-left', 'sa-docked-right');
    targetEl.style.cssText = savedCssText;
    onDock?.(false);

    const lastRect = targetEl.getBoundingClientRect();
    const dx = firstRect.left - lastRect.left;
    const dy = firstRect.top - lastRect.top;

    ps('transition', 'none');
    const prefix = baseTransform ? `${baseTransform} ` : '';
    ps('transform', `${prefix}translate3d(${dx}px,${dy}px,0)`);
    void targetEl.offsetHeight;

    win.requestAnimationFrame(() => {
      ps('transition', 'transform .44s cubic-bezier(0.19, 1, 0.22, 1)');
      ps('transform', baseTransform || 'none');

      win.setTimeout(() => {
        us('transition');
        if (!baseTransform) us('transform');
      }, 460);
    });
  }

  const onClickCapture = (e: MouseEvent) => {
    if (blockClick) {
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  };

  dragEl.addEventListener('pointerdown', onDown);
  dragEl.addEventListener('pointermove', onMove);
  dragEl.addEventListener('pointerup', onUp);
  dragEl.addEventListener('pointercancel', onUp);
  dragEl.addEventListener('click', onClickCapture, true);

  return () => {
    dragEl.removeEventListener('pointerdown', onDown);
    dragEl.removeEventListener('pointermove', onMove);
    dragEl.removeEventListener('pointerup', onUp);
    dragEl.removeEventListener('pointercancel', onUp);
    dragEl.removeEventListener('click', onClickCapture, true);
  };
}
