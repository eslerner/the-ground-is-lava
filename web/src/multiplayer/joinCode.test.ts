import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  inviteLink,
  joinCodeAlphabet,
  joinCodeFromUrl,
  joinCodeLength,
  newJoinCode,
  normalizeJoinCode,
  peerIdFor,
} from './joinCode.ts';

describe('newJoinCode', () => {
  it('makes a code of the right length from the readable alphabet', () => {
    let n = 0;
    const code = newJoinCode(() => (n++ % 10) / 10);
    assert.equal(code.length, joinCodeLength());
    assert.ok([...code].every((c) => joinCodeAlphabet().includes(c)));
  });

  it('uses the whole alphabet, first to last', () => {
    assert.equal(newJoinCode(() => 0), 'AAAAAA');
    assert.equal(newJoinCode(() => 0.9999), '999999');
  });

  it('leaves out look-alike characters', () => {
    for (const c of '01ILO') assert.ok(!joinCodeAlphabet().includes(c), c);
  });
});

describe('normalizeJoinCode', () => {
  it('accepts any case, spaces and dashes', () => {
    assert.equal(normalizeJoinCode(' abc-234 '), 'ABC234');
    assert.equal(normalizeJoinCode('ab c2 34'), 'ABC234');
  });

  it('rejects wrong lengths and characters', () => {
    for (const input of ['', 'ABC23', 'ABC2345', 'ABC10O', 'ABC23!']) {
      assert.equal(normalizeJoinCode(input), null, input);
    }
  });
});

describe('invite links', () => {
  it('maps a code to its host peer id', () => {
    assert.equal(peerIdFor('ABC234'), 'the-ground-is-lava-ABC234');
  });

  it('adds the code to the page address, keeping the path', () => {
    assert.equal(
      inviteLink('https://example.com/game/?x=1#top', 'ABC234'),
      'https://example.com/game/?x=1&join=ABC234',
    );
  });

  it('replaces an earlier code', () => {
    assert.equal(
      inviteLink('https://example.com/?join=ZZZZZZ', 'ABC234'),
      'https://example.com/?join=ABC234',
    );
  });

  it('reads the code back out of a link', () => {
    assert.equal(joinCodeFromUrl('https://example.com/?join=abc234'), 'ABC234');
    assert.equal(joinCodeFromUrl('https://example.com/'), null);
    assert.equal(joinCodeFromUrl('https://example.com/?join=nope'), null);
  });
});
