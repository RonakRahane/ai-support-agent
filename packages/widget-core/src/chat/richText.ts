// Builds nodes with textContent, never innerHTML, so text cannot inject markup; links are http(s) only.
export function setRichText(el: HTMLElement, text: string): void {
  const doc = el.ownerDocument;
  el.textContent = '';
  const lines = text.replace(/\r/g, '').split('\n');

  let para: string[] = [];
  let table: string[][] = [];
  let lists: HTMLElement[] = [];

  const flushPara = () => {
    if (!para.length) return;
    const p = doc.createElement('p');
    inline(p, para.join(' '), doc);
    el.appendChild(p);
    para = [];
  };
  const flushLists = () => { lists = []; };
  const flushTable = () => {
    const rows = table.filter((r) => !r.every((c) => /^:?-+:?$/.test(c.trim())));
    table = [];
    if (!rows.length) return;
    const numeric = numericColumns(rows.slice(1));
    const wrap = doc.createElement('div');
    wrap.className = 'sa-md-table';
    const t = doc.createElement('table');
    rows.forEach((cells, i) => {
      const tr = doc.createElement('tr');
      cells.forEach((cell, column) => {
        const td = doc.createElement(i === 0 ? 'th' : 'td');
        if (numeric[column]) td.className = 'sa-num';
        inline(td, cell.trim(), doc);
        tr.appendChild(td);
      });
      t.appendChild(tr);
    });
    wrap.appendChild(t);
    el.appendChild(wrap);
  };

  for (const raw of lines) {
    const line = raw.replace(/\s+$/, '');
    const trimmed = line.trim();

    // A row still streaming in may lack its closing pipe; it counts as a row so the table does not jump.
    if (trimmed.startsWith('|') && (trimmed.endsWith('|') || table.length) && trimmed.length > 1) {
      flushPara(); flushLists();
      table.push(trimmed.slice(1, trimmed.endsWith('|') ? -1 : undefined).split('|'));
      continue;
    }
    flushTable();

    const item = /^([ \t]*)([-*•]|\d{1,3}[.)])\s+(.*)$/.exec(line);
    if (item) {
      flushPara();
      const depth = Math.min(3, Math.floor(item[1]!.replace(/\t/g, '  ').length / 2));
      const ordered = /\d/.test(item[2]!);
      lists.length = Math.min(lists.length, depth + 1);
      let list = lists[depth];
      if (!list || (depth === 0 && list.tagName.toLowerCase() !== (ordered ? 'ol' : 'ul'))) {
        list = doc.createElement(ordered ? 'ol' : 'ul');
        const parentItem = depth > 0 ? lists[depth - 1]?.lastElementChild : null;
        (parentItem ?? el).appendChild(list);
        lists[depth] = list;
      }
      const li = doc.createElement('li');
      inline(li, item[3]!.trim(), doc);
      list.appendChild(li);
      continue;
    }
    flushLists();

    const heading = /^(#{1,4})\s+(.*)$/.exec(trimmed);
    if (heading) {
      flushPara();
      const h = doc.createElement(heading[1]!.length <= 2 ? 'h3' : 'h4');
      inline(h, heading[2]!.trim(), doc);
      el.appendChild(h);
      continue;
    }
    if (!trimmed) { flushPara(); continue; }
    para.push(trimmed);
  }
  flushPara(); flushTable();
}

const FIGURE = /^[^\w]*[+-]?[\d,]+(\.\d+)?\s*(%|[a-z]{1,12}(\s[a-z]{1,12})?)?$/i;

// Twin of numericColumns in apps/web/app/features/testing/markdown.ts; keep the two in sync.
export function numericColumns(body: string[][]): boolean[] {
    const width = body.reduce((w, row) => Math.max(w, row.length), 0);
    return Array.from({ length: width }, (_, column) => {
        let seen = 0;
        for (const row of body) {
            const cell = (row[column] ?? '').trim();
            if (!cell || cell === '—' || cell === '-') continue;
            if (!FIGURE.test(cell)) return false;
            seen += 1;
        }
        return seen > 0;
    });
}

const INLINE = /(\*\*([^*]+)\*\*)|(`([^`]+)`)|(\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))|(\*([^*\n]+)\*)/g;

function inline(el: HTMLElement, line: string, doc: Document): void {
  let last = 0;
  for (const m of line.matchAll(INLINE)) {
    const at = m.index ?? 0;
    if (at > last) el.appendChild(doc.createTextNode(line.slice(last, at)));
    if (m[2] !== undefined) {
      const b = doc.createElement('strong'); b.textContent = m[2]; el.appendChild(b);
    } else if (m[4] !== undefined) {
      const c = doc.createElement('code'); c.textContent = m[4]; el.appendChild(c);
    } else if (m[6] !== undefined && m[7] !== undefined) {
      const a = doc.createElement('a');
      a.textContent = m[6]; a.href = m[7]; a.target = '_blank'; a.rel = 'noopener noreferrer';
      el.appendChild(a);
    } else if (m[9] !== undefined) {
      const i = doc.createElement('em'); i.textContent = m[9]; el.appendChild(i);
    }
    last = at + m[0].length;
  }
  if (last < line.length) el.appendChild(doc.createTextNode(line.slice(last)));
}
