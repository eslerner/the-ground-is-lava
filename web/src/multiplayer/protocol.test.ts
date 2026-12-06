import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { idleLobby, parseGameMessage, parsePeerMessage, parsePose } from './protocol.ts';

const POSE = { x: 300, z: 12.5, crouching: false, facing_right: true, frame: 2, visible: true };

describe('idleLobby', () => {
  it('is an empty, idle lobby', () => {
    assert.deepEqual(idleLobby(), {
      role: 'none',
      status: 'idle',
      code: null,
      start: null,
      rival: null,
      myScore: null,
      outcome: null,
      invite: 'none',
      error: null,
    });
  });
});

describe('parseGameMessage', () => {
  it('reads every message the game posts, as JSON or objects', () => {
    const cases = [
      { type: 'PLAYER_MODE', players: 1 },
      { type: 'PLAYER_MODE', players: 2 },
      { type: 'START_REQUEST', difficulty: 'easy' },
      { type: 'PROGRESS', score: 4, lives: 2 },
      { type: 'POSE', pose: POSE },
      { type: 'JOIN', code: 'ABC234' },
      { type: 'COPY_INVITE' },
      { type: 'GAME_OVER', score: 9, difficulty: 'hard' },
    ];
    for (const message of cases) {
      assert.deepEqual(parseGameMessage(JSON.stringify(message)), message);
      assert.deepEqual(parseGameMessage(message), message);
    }
  });

  it('rejects anything else', () => {
    const cases = [
      'junk',
      null,
      { type: 'PLAYER_MODE', players: 3 },
      { type: 'START_REQUEST', difficulty: 'insane' },
      { type: 'PROGRESS', score: -1, lives: 2 },
      { type: 'PROGRESS', score: 1.5, lives: 2 },
      { type: 'PROGRESS', score: 1 },
      { type: 'POSE', pose: { ...POSE, x: 'left' } },
      { type: 'JOIN', code: 5 },
      { type: 'SOMETHING' },
    ];
    for (const data of cases) assert.equal(parseGameMessage(data), null, JSON.stringify(data));
  });
});

describe('parsePeerMessage', () => {
  const race = { id: 'r1', seed: 5, difficulty: 'mid' };

  it('reads every message the other player sends', () => {
    const cases = [
      { kind: 'start', race },
      { kind: 'start-request', difficulty: 'hard' },
      { kind: 'progress', score: 3, lives: 1 },
      { kind: 'pose', pose: POSE },
      { kind: 'finished', score: 12 },
    ];
    for (const message of cases) {
      assert.deepEqual(parsePeerMessage(message), message);
      assert.deepEqual(parsePeerMessage(JSON.stringify(message)), message);
    }
  });

  it('rejects broken or unknown messages', () => {
    const cases = [
      42,
      { kind: 'start' },
      { kind: 'start', race: { ...race, id: '' } },
      { kind: 'start', race: { ...race, seed: 'x' } },
      { kind: 'start', race: { ...race, difficulty: 'x' } },
      { kind: 'start-request', difficulty: 7 },
      { kind: 'progress', score: 3 },
      { kind: 'pose' },
      { kind: 'finished' },
      { kind: 'dance' },
    ];
    for (const data of cases) assert.equal(parsePeerMessage(data), null, JSON.stringify(data));
  });
});

describe('parsePose', () => {
  it('reads a complete pose', () => {
    assert.deepEqual(parsePose(POSE), POSE);
    assert.deepEqual(parsePose(JSON.stringify(POSE)), POSE);
  });

  it('rejects poses with a missing or wrong field', () => {
    const broken = [
      null,
      { ...POSE, x: -1 },
      { ...POSE, x: Number.POSITIVE_INFINITY },
      { ...POSE, z: 'up' },
      { ...POSE, crouching: 1 },
      { ...POSE, facing_right: 'yes' },
      { ...POSE, frame: 1.5 },
      { ...POSE, visible: undefined },
    ];
    for (const pose of broken) assert.equal(parsePose(pose), null, JSON.stringify(pose));
  });
});
