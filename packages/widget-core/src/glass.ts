// The card cannot blur the page itself, because browsers may not let a blur see through an iframe.

export interface Glass {
  show(open: boolean): void;
  remove(): void;
}

export function trackGlass(doc: Document, iframe: HTMLIFrameElement, card: HTMLElement): Glass {
  const win = doc.defaultView ?? window;
  const glass = doc.createElement('div');
  glass.id = 'sa-widget-glass';
  doc.body.appendChild(glass);

  // Uses the card's layout box; the layer's CSS copies the card's open animation.
  const place = () => {
    const frame = iframe.getBoundingClientRect();
    const box: [string, number][] = [
      ['left', frame.left + card.offsetLeft], ['top', frame.top + card.offsetTop],
      ['width', card.offsetWidth], ['height', card.offsetHeight],
    ];
    for (const [prop, px] of box) glass.style.setProperty(prop, `${px}px`, 'important');
  };
  const observer = new (card.ownerDocument.defaultView ?? win).ResizeObserver(place);
  observer.observe(card);
  win.addEventListener('resize', place);

  return {
    show(open) {
      place();
      glass.classList.toggle('open', open);
    },
    remove() {
      observer.disconnect();
      win.removeEventListener('resize', place);
      glass.remove();
    },
  };
}
