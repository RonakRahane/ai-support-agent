import { test } from 'node:test';
import assert from 'node:assert/strict';

import { takeSseFrames } from '../app/features/testing/sse.ts';

const frame = (type: string, data: unknown) => `event: ${type}\ndata: ${JSON.stringify(data)}\n\n`;

test('complete frames come out in order and the buffer empties', () => {
    const { frames, rest } = takeSseFrames(frame('status', { text: 'Searching' }) + frame('token', { text: 'You ' }));

    assert.deepEqual(frames.map((f) => f.type), ['status', 'token']);
    assert.equal(frames[1]!.data.text, 'You ');
    assert.equal(rest, '');
});

test('a frame cut in half is held back, then completed by the next chunk', () => {
    const whole = frame('token', { text: 'have 30 days' });
    const cut = Math.floor(whole.length / 2);

    const first = takeSseFrames(whole.slice(0, cut));
    assert.deepEqual(first.frames, []);
    assert.equal(first.rest, whole.slice(0, cut));

    const second = takeSseFrames(first.rest + whole.slice(cut));
    assert.deepEqual(second.frames.map((f) => f.data.text), ['have 30 days']);
    assert.equal(second.rest, '');
});

test('a complete frame followed by the start of another gives one frame and a remainder', () => {
    const { frames, rest } = takeSseFrames(frame('token', { text: 'a' }) + 'event: token\ndata: {"text":"b');

    assert.deepEqual(frames.map((f) => f.data.text), ['a']);
    assert.equal(rest, 'event: token\ndata: {"text":"b');
});

test('a payload that is not JSON is dropped rather than guessed at', () => {
    // A malformed frame is dropped, not repaired: a repaired customer-facing answer is a fabricated one.
    const { frames } = takeSseFrames('event: token\ndata: {"text":\n\n' + frame('token', { text: 'ok' }));

    assert.deepEqual(frames.map((f) => f.data.text), ['ok']);
});

test('a frame missing either half is dropped', () => {
    const { frames } = takeSseFrames(
        'data: {"text":"no event line"}\n\n' + 'event: token\n\n' + frame('token', { text: 'ok' }),
    );

    assert.deepEqual(frames.map((f) => f.data.text), ['ok']);
});

test('keep-alive blank separators do not produce frames', () => {
    const { frames, rest } = takeSseFrames('\n\n\n\n');
    assert.deepEqual(frames, []);
    assert.equal(rest, '');
});
