import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { freshRival, newRace, raceOutcome, type Rival } from './race.ts';

function rival(changes: Partial<Rival>): Rival {
  return { ...freshRival(), ...changes };
}

describe('newRace', () => {
  it('draws an id and a seed, and keeps the difficulty', () => {
    const values = [0.5, 0.25];
    const race = newRace('hard', () => values.shift() ?? 0);
    assert.deepEqual(race, {
      id: Math.floor(0.5 * 2 ** 48).toString(36),
      seed: Math.floor(0.25 * 2 ** 31),
      difficulty: 'hard',
    });
  });
});

describe('freshRival', () => {
  it('is still in, with nothing scored and no runner seen yet', () => {
    assert.deepEqual(freshRival(), {
      score: 0,
      lives: 0,
      finished: false,
      connected: true,
      pose: null,
    });
  });
});

describe('raceOutcome', () => {
  it('is undecided while either player is still playing', () => {
    assert.equal(raceOutcome(null, rival({ finished: true })), null);
    assert.equal(raceOutcome(10, null), null);
    assert.equal(raceOutcome(10, rival({ score: 3 })), null);
  });

  it('gives the win to the higher score once both are out', () => {
    assert.equal(raceOutcome(10, rival({ score: 3, finished: true })), 'won');
    assert.equal(raceOutcome(3, rival({ score: 10, finished: true })), 'lost');
    assert.equal(raceOutcome(5, rival({ score: 5, finished: true })), 'tied');
  });

  it('gives the win to the player who stayed when the rival leaves', () => {
    assert.equal(raceOutcome(2, rival({ score: 9, connected: false })), 'won');
  });
});
