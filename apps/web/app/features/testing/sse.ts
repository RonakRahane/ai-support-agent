export interface SseFrame {
    type: string;
    data: Record<string, unknown>;
}

export function takeSseFrames(buffer: string): { frames: SseFrame[]; rest: string } {
    const chunks = buffer.split('\n\n');
    const rest = chunks.pop() ?? '';
    const frames: SseFrame[] = [];

    for (const chunk of chunks) {
        if (!chunk.trim()) continue;

        let type = '';
        let data = '';
        for (const line of chunk.split('\n')) {
            if (line.startsWith('event: ')) type = line.slice(7);
            else if (line.startsWith('data: ')) data = line.slice(6);
        }

        if (!type || !data) continue;

        try {
            frames.push({ type, data: JSON.parse(data) as Record<string, unknown> });
        } catch {
            // Bad JSON is dropped, not repaired: a repaired answer would be a made-up one.
        }
    }

    return { frames, rest };
}
