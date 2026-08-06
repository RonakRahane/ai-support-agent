export interface InlineSpan {
    kind: 'text' | 'strong' | 'em' | 'code' | 'link';
    text: string;
    href?: string;
}

export interface ListItem {
    key: string;
    spans: InlineSpan[];
    depth: number;
}

export type MessageBlock =
    | { kind: 'list'; key: string; ordered: boolean; items: ListItem[] }
    | { kind: 'table'; key: string; header: InlineSpan[][]; rows: InlineSpan[][][]; numeric: boolean[] }
    | { kind: 'blank'; key: string }
    | { kind: 'heading'; level: 2 | 3 | 4; key: string; spans: InlineSpan[] }
    | { kind: 'paragraph'; key: string; spans: InlineSpan[] };

export function cleanMessageContent(rawContent: string): { cleanText: string; thoughtText?: string } {
    if (!rawContent) return { cleanText: '' };

    const thoughtRegex = /<(?:thought|think)>([\s\S]*?)<\/(?:thought|think)>/gi;
    const match = thoughtRegex.exec(rawContent);
    let thoughtText: string | undefined = undefined;

    if (match && match[1]) {
        thoughtText = match[1].trim();
    }

    let cleanText = rawContent.replace(/<(?:thought|think)>[\s\S]*?<\/(?:thought|think)>/gi, '');
    cleanText = cleanText.replace(/<\/?(?:thought|think)>/gi, '');

    return { cleanText: cleanText.trim(), thoughtText };
}

export function normaliseMath(text: string): string {
    return text
        .replace(/\\text\{(.*?)\}/g, '$1')
        .replace(/\\left\(\\frac\{(.*?)\}\{(.*?)\}\\right\)/g, '($1 / $2)')
        .replace(/\\frac\{(.*?)\}\{(.*?)\}/g, '($1 / $2)')
        .replace(/\\times/g, '×')
        .replace(/\\mathbf\{(.*?)\}/g, '**$1**')
        .replace(/\$\$(.*?)\$\$/gs, (_, math) => math.trim())
        .replace(/\\\$/g, '$');
}

// Only http(s) links: a javascript: address from the model or a quoted document renders as text.
export function parseInline(text: string): InlineSpan[] {
    const spans: InlineSpan[] = [];
    const pattern = /(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\)|\*[^*\n]+?\*)/g;
    let last = 0;
    for (const m of text.matchAll(pattern)) {
        const at = m.index ?? 0;
        if (at > last) spans.push({ kind: 'text', text: text.slice(last, at) });
        const part = m[0];
        if (part.startsWith('**')) spans.push({ kind: 'strong', text: part.slice(2, -2) });
        else if (part.startsWith('`')) spans.push({ kind: 'code', text: part.slice(1, -1) });
        else if (part.startsWith('[')) {
            const close = part.indexOf('](');
            spans.push({ kind: 'link', text: part.slice(1, close), href: part.slice(close + 2, -1) });
        } else spans.push({ kind: 'em', text: part.slice(1, -1) });
        last = at + part.length;
    }
    if (last < text.length || spans.length === 0) spans.push({ kind: 'text', text: text.slice(last) });
    return spans;
}

const BULLET = /^([ \t]*)([*\-•]|\d{1,3}[.)])\s+(.*)$/;

const SEPARATOR_CELL = /^:?-+:?$/;

const FIGURE = /^[^\w]*[+-]?[\d,]+(\.\d+)?\s*(%|[a-z]{1,12}(\s[a-z]{1,12})?)?$/i;

export function numericColumns(header: string[], body: string[][]): boolean[] {
    return header.map((_, column) => {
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

export function messageBlocks(content: string): MessageBlock[] | null {
    const { cleanText } = cleanMessageContent(content);
    if (!cleanText) return null;

    const lines = normaliseMath(cleanText).split('\n');
    const blocks: MessageBlock[] = [];
    let listItems: ListItem[] = [];
    let listOrdered = false;
    let tableRows: string[][] = [];

    const flushList = (keySuffix: string | number) => {
        if (listItems.length > 0) {
            blocks.push({ kind: 'list', key: `ul-${keySuffix}`, ordered: listOrdered, items: listItems });
            listItems = [];
        }
    };

    const flushTable = (keySuffix: string | number) => {
        if (tableRows.length === 0) return;
        // Dropped here, not while reading, so the header stays row zero.
        const rows = tableRows.filter((row) => !row.every((cell) => SEPARATOR_CELL.test(cell.trim())));
        const header = rows[0];
        if (header) {
            const body = rows.slice(1);
            blocks.push({
                kind: 'table',
                key: `table-wrap-${keySuffix}`,
                header: header.map((cell) => parseInline(cell.trim())),
                rows: body.map((row) => row.map((cell) => parseInline(cell.trim()))),
                numeric: numericColumns(header, body),
            });
        }
        tableRows = [];
    };

    lines.forEach((line, idx) => {
        const trimmed = line.trim();

        if (trimmed.startsWith('|') && trimmed.endsWith('|') && trimmed.length > 2) {
            flushList(idx);
            tableRows.push(trimmed.split('|').slice(1, -1));
            return;
        }
        flushTable(idx);

        const bullet = BULLET.exec(line);
        if (bullet) {
            const ordered = /\d/.test(bullet[2]!);
            const depth = Math.min(3, Math.floor(bullet[1]!.replace(/\t/g, '  ').length / 2));
            if (listItems.length > 0 && depth === 0 && ordered !== listOrdered) flushList(idx);
            if (listItems.length === 0) listOrdered = ordered;
            listItems.push({ key: String(idx), spans: parseInline(bullet[3]!.trim()), depth });
            return;
        }

        flushList(idx);

        const heading = /^(#{1,4})\s+(.*)$/.exec(trimmed);
        if (!trimmed) {
            blocks.push({ kind: 'blank', key: `blank-${idx}` });
        } else if (heading) {
            const level = heading[1]!.length <= 2 ? 2 : heading[1]!.length === 3 ? 3 : 4;
            blocks.push({ kind: 'heading', level, key: String(idx), spans: parseInline(heading[2]!.trim()) });
        } else {
            blocks.push({ kind: 'paragraph', key: String(idx), spans: parseInline(trimmed) });
        }
    });

    flushList('final');
    flushTable('final');

    return blocks;
}
