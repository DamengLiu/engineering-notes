import assert from 'node:assert/strict';
import { test } from 'node:test';
import { events } from './src/stream.ts';

test('UTF-8 分片、心跳、多行 data 和连续事件', async () => {
  const bytes = new TextEncoder().encode(
    ': ping\r\n\r\nevent: output\r\ndata: {"text":\r\ndata: "学"}\r\n\r\ndata: {"end":true}\n\n',
  );
  for (let split = 1; split < bytes.length; split++) {
    const body = new ReadableStream({
      start(controller) {
        controller.enqueue(bytes.slice(0, split));
        controller.enqueue(bytes.slice(split));
        controller.close();
      },
    });
    const values = [];
    for await (const value of events(body)) values.push(value);
    assert.deepEqual(values, [{ text: '学' }, { end: true }]);
  }
});
