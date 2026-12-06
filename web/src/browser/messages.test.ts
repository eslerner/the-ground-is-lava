import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { decodeMessage } from './messages.ts';

describe('decodeMessage', () => {
  it('parses JSON strings', () => {
    assert.deepEqual(decodeMessage('{"type":"X","n":1}'), { type: 'X', n: 1 });
  });

  it('passes plain objects through', () => {
    const message = { type: 'X' };
    assert.equal(decodeMessage(message), message);
  });

  it('rejects anything that is not an object', () => {
    for (const data of ['not json', '[1]', '3', 'null', null, undefined, 4, [1], true]) {
      assert.equal(decodeMessage(data), null, String(data));
    }
  });
});
