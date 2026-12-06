import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  difficulties,
  holderStorageKey,
  isNewHighScore,
  legacyStorageKey,
  loadHighScores,
  loadHolders,
  parseGameOver,
  recordScore,
  saveHolder,
  storageKey,
  type ScoreStorage,
} from './highScores.ts';
import { NameChecker, inappropriateNameError } from './playerNames.ts';

/** In-memory stand-in for localStorage. */
function fakeStorage(initial: Record<string, string> = {}): ScoreStorage & {
  items: Map<string, string>;
} {
  const items = new Map(Object.entries(initial));
  return {
    items,
    getItem: (key) => items.get(key) ?? null,
    setItem: (key, value) => {
      items.set(key, value);
    },
    removeItem: (key) => {
      items.delete(key);
    },
  };
}

describe('storage keys', () => {
  it('gives each difficulty its own key', () => {
    const keys = difficulties().map(storageKey);
    assert.equal(new Set(keys).size, 3);
    assert.ok(!keys.includes(legacyStorageKey()));
  });

  it('lists difficulties easiest first, matching the game', () => {
    assert.deepEqual(difficulties(), ['easy', 'mid', 'hard']);
  });
});

describe('loadHighScores', () => {
  it('starts every difficulty at 0', () => {
    assert.deepEqual(loadHighScores(fakeStorage()), { easy: 0, mid: 0, hard: 0 });
  });

  it('reads each difficulty separately', () => {
    const storage = fakeStorage({
      [storageKey('easy')]: '40',
      [storageKey('mid')]: '25',
      [storageKey('hard')]: '9',
    });
    assert.deepEqual(loadHighScores(storage), { easy: 40, mid: 25, hard: 9 });
  });

  it('treats corrupt or negative saved values as no score', () => {
    const storage = fakeStorage({
      [storageKey('easy')]: 'banana',
      [storageKey('mid')]: '-5',
    });
    assert.deepEqual(loadHighScores(storage), { easy: 0, mid: 0, hard: 0 });
  });

  it('moves the old single high score to HARD and deletes the old key', () => {
    const storage = fakeStorage({ [legacyStorageKey()]: '31' });
    assert.deepEqual(loadHighScores(storage), { easy: 0, mid: 0, hard: 31 });
    assert.equal(storage.items.get(storageKey('hard')), '31');
    assert.ok(!storage.items.has(legacyStorageKey()));
  });

  it('keeps an existing HARD score rather than overwrite it with the old one', () => {
    const storage = fakeStorage({
      [legacyStorageKey()]: '31',
      [storageKey('hard')]: '12',
    });
    assert.equal(loadHighScores(storage).hard, 12);
    assert.ok(!storage.items.has(legacyStorageKey()));
  });
});

describe('parseGameOver', () => {
  it('reads the JSON string the game posts', () => {
    const message = JSON.stringify({ type: 'GAME_OVER', score: 7, difficulty: 'mid' });
    assert.deepEqual(parseGameOver(message), { score: 7, difficulty: 'mid' });
  });

  it('accepts an already-parsed object', () => {
    assert.deepEqual(parseGameOver({ type: 'GAME_OVER', score: 3, difficulty: 'easy' }), {
      score: 3,
      difficulty: 'easy',
    });
  });

  it('ignores anything that is not a complete GAME_OVER message', () => {
    for (const data of [
      'not json',
      null,
      42,
      { type: 'SOMETHING_ELSE', score: 3, difficulty: 'easy' },
      { type: 'GAME_OVER', score: '3', difficulty: 'easy' },
      { type: 'GAME_OVER', score: 3 },
      { type: 'GAME_OVER', score: 3, difficulty: 'impossible' },
    ]) {
      assert.equal(parseGameOver(data), null, JSON.stringify(data));
    }
  });
});

describe('recordScore', () => {
  it('raises only the difficulty that was played', () => {
    const storage = fakeStorage();
    const before = { easy: 10, mid: 10, hard: 10 };
    const after = recordScore(before, { score: 15, difficulty: 'easy' }, storage);

    assert.deepEqual(after, { easy: 15, mid: 10, hard: 10 });
    assert.deepEqual([...storage.items], [[storageKey('easy'), '15']]);
  });

  it('an EASY score never counts as a HARD high score', () => {
    const storage = fakeStorage();
    const after = recordScore(
      { easy: 0, mid: 0, hard: 5 },
      { score: 99, difficulty: 'easy' },
      storage,
    );
    assert.equal(after.hard, 5);
    assert.equal(loadHighScores(storage).hard, 0);
  });

  it('leaves scores and storage alone when the run did not beat the best', () => {
    const storage = fakeStorage();
    const before = { easy: 0, mid: 20, hard: 0 };
    for (const score of [20, 3]) {
      assert.equal(recordScore(before, { score, difficulty: 'mid' }, storage), before);
    }
    assert.equal(storage.items.size, 0);
  });

  it('round-trips through storage', () => {
    const storage = fakeStorage();
    const afterHard = recordScore(
      loadHighScores(storage),
      { score: 8, difficulty: 'hard' },
      storage,
    );
    recordScore(afterHard, { score: 30, difficulty: 'easy' }, storage);
    assert.deepEqual(loadHighScores(storage), { easy: 30, mid: 0, hard: 8 });
  });
});

describe('high score holders', () => {
  const nobody = { easy: null, mid: null, hard: null };
  const names = new NameChecker();

  it('gives each difficulty its own name key, apart from the score keys', () => {
    const keys = difficulties().map(holderStorageKey);
    assert.equal(new Set(keys).size, 3);
    for (const difficulty of difficulties()) {
      assert.ok(!keys.includes(storageKey(difficulty)));
    }
  });

  it('starts with nobody named', () => {
    assert.deepEqual(loadHolders(fakeStorage(), names), nobody);
  });

  it('saves the tidied name for that difficulty only', () => {
    const storage = fakeStorage();
    const saved = saveHolder(nobody, 'mid', '  Lava   Queen ', storage, names);
    assert.deepEqual(saved, { ok: true, holders: { ...nobody, mid: 'Lava Queen' } });
    assert.deepEqual([...storage.items], [[holderStorageKey('mid'), 'Lava Queen']]);
    assert.deepEqual(loadHolders(storage, names), { ...nobody, mid: 'Lava Queen' });
  });

  it('refuses an inappropriate name, saves nothing, and asks for a new one', () => {
    const storage = fakeStorage();
    const saved = saveHolder(nobody, 'easy', 'sh1thead', storage, names);
    assert.deepEqual(saved, { ok: false, error: inappropriateNameError() });
    assert.equal(storage.items.size, 0);
  });

  it('refuses an empty name', () => {
    const storage = fakeStorage();
    assert.equal(saveHolder(nobody, 'easy', '   ', storage, names).ok, false);
    assert.equal(storage.items.size, 0);
  });

  it('a second try with a good name succeeds', () => {
    const storage = fakeStorage();
    assert.equal(saveHolder(nobody, 'hard', 'fuuuck', storage, names).ok, false);
    const retry = saveHolder(nobody, 'hard', 'Emily', storage, names);
    assert.equal(retry.ok && retry.holders.hard, 'Emily');
  });

  it('beating a high score removes the old name', () => {
    const storage = fakeStorage({
      [storageKey('easy')]: '10',
      [holderStorageKey('easy')]: 'Old Champ',
      [holderStorageKey('hard')]: 'Hard Champ',
    });
    recordScore(loadHighScores(storage), { score: 11, difficulty: 'easy' }, storage);
    assert.deepEqual(loadHolders(storage, names), { ...nobody, hard: 'Hard Champ' });
  });

  it('keeps the holder when the high score was not beaten', () => {
    const storage = fakeStorage({
      [storageKey('easy')]: '10',
      [holderStorageKey('easy')]: 'Champ',
    });
    recordScore(loadHighScores(storage), { score: 10, difficulty: 'easy' }, storage);
    assert.equal(loadHolders(storage, names).easy, 'Champ');
  });

  it('drops a stored name that fails the check (e.g. edited by hand)', () => {
    const storage = fakeStorage({
      [holderStorageKey('easy')]: 'bitch',
      [holderStorageKey('mid')]: '<b>x</b>',
      [holderStorageKey('hard')]: 'Fine Name',
    });
    assert.deepEqual(loadHolders(storage, names), { easy: null, mid: null, hard: 'Fine Name' });
  });
});

describe('isNewHighScore', () => {
  it('needs a strictly higher score on the same difficulty', () => {
    const scores = { easy: 5, mid: 10, hard: 0 };
    assert.equal(isNewHighScore(scores, { score: 11, difficulty: 'mid' }), true);
    assert.equal(isNewHighScore(scores, { score: 10, difficulty: 'mid' }), false);
    assert.equal(isNewHighScore(scores, { score: 6, difficulty: 'hard' }), true);
  });
});
