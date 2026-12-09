import type { WidgetApi } from '../transport';
import { COULD_NOT_REACH_A_PERSON, offerMarkup, offlineEmailMarkup, personCardMarkup, type PersonCardMode } from './markup';
import { setHTML } from '../html';

export function createCards(
  doc: Document,
  api: WidgetApi,
  agentId: string,
  cards: Map<string, HTMLElement>,
  announce: (text: string) => void,
  requestPerson: (anchor: HTMLElement | null) => Promise<void>,
) {
  function iconButton(className: string, svg: string, label: string): HTMLButtonElement {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = className;
    setHTML(b, svg);
    b.title = label;
    b.setAttribute('aria-label', label);
    return b;
  }

  function thanksCard(note: string): HTMLElement {
    const el = doc.createElement('div');
    el.className = 'sa-fin-card';
    el.textContent = note ? 'Thank you — that goes straight to the team.' : 'Thank you — noted.';
    return el;
  }

  function offerCard(humanAvailable: boolean, anchor: HTMLElement): HTMLElement {
    const el = doc.createElement('div');
    el.className = 'sa-fin-card sa-fin-offer';
    setHTML(el, offerMarkup(humanAvailable));

    const decline = el.querySelector('.sa-fin-offer-no');
    decline?.addEventListener('click', () => {
      el.replaceWith(doc.createTextNode(''));
    });

    const accept = el.querySelector('.sa-fin-offer-yes') as HTMLButtonElement | null;
    accept?.addEventListener('click', () => {
      if (!accept) return;
      accept.disabled = true;

      if (humanAvailable) {
        el.replaceWith(personCard('', undefined, 'pending'));
        void requestPerson(anchor);
        return;
      }

      const form = doc.createElement('div');
      form.className = 'sa-fin-card sa-fin-person';
      setHTML(form, offlineEmailMarkup());
      el.replaceWith(form);
      const field = form.querySelector('input') as HTMLInputElement | null;
      field?.focus();
      form.querySelector('form')?.addEventListener('submit', (event) => {
        event.preventDefault();
        const email = (field?.value || '').trim();
        if (!email) return;
        const submit = form.querySelector('button[type="submit"]') as HTMLButtonElement | null;
        if (submit) submit.disabled = true;
        void api.requestPerson(agentId, email).then((result) => {
          form.replaceWith(
            result && result.ticket_id
              ? personCard(result.ticket_id, `Thanks — the team will reply to ${email}.`, 'sent')
              : failedCard(result?.error),
          );
        });
      });
    });

    return el;
  }

  function failedCard(message = COULD_NOT_REACH_A_PERSON): HTMLElement {
    const el = doc.createElement('div');
    el.className = 'sa-fin-card sa-fin-person';
    const line = doc.createElement('p');
    line.className = 'sa-fin-card-line';
    line.textContent = message;
    el.appendChild(line);
    announce(message);
    return el;
  }

  function personCard(ticket: string, sentence: string | undefined, how: PersonCardMode): HTMLElement {
    const el = doc.createElement('div');
    el.className = 'sa-fin-card sa-fin-person';
    setHTML(el, personCardMarkup(sentence, how));
    if (ticket && how !== 'pending') cards.set(ticket, el);
    if (sentence) announce(sentence);
    const form = el.querySelector('form');
    form?.addEventListener('submit', (e) => {
      e.preventDefault();
      const email = (form.querySelector('input') as HTMLInputElement).value.trim();
      if (!email) return;
      const send = form.querySelector('button') as HTMLButtonElement | null;
      if (send) send.disabled = true;
      void api.requestPerson(agentId, email, '').then((result) => {
        form.replaceWith(doc.createTextNode(''));
        const line = doc.createElement('p');
        line.className = 'sa-fin-card-line';
        line.textContent = result ? `The team will reply to ${email}.` : COULD_NOT_REACH_A_PERSON;
        el.appendChild(line);
        announce(line.textContent);
      });
    });
    return el;
  }

  return [iconButton, thanksCard, offerCard, personCard] as const;
}
