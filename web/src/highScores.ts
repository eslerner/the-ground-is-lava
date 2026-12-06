// High scores are kept separately for each difficulty, so an EASY run never
// competes with a HARD one. Pure functions over a small storage interface, so
// they run (and are tested) without a browser.

import type { NameChecker } from './playerNames.ts';

/** What saving and loading names needs from a NameChecker. */
export type NameCheckerLike = Pick<NameChecker, 'check'>;

export type Difficulty = 'easy' | 'mid' | 'hard';

export type HighScores = Record<Difficulty, number>;

export type GameResult = { score: number; difficulty: Difficulty };

/** Who holds each difficulty's high score (null: not named yet). */
export type HighScoreHolders = Record<Difficulty, string | null>;

/** The parts of localStorage this module uses. */
export interface ScoreStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

/** Difficulties in menu order, easiest first. */
export function difficulties(): Difficulty[] {
  return ['easy', 'mid', 'hard'];
}

export function isDifficulty(value: unknown): value is Difficulty {
  return difficulties().includes(value as Difficulty);
}

export function storageKey(difficulty: Difficulty): string {
  return `the_ground_is_lava_high_score_${difficulty}`;
}

export function holderStorageKey(difficulty: Difficulty): string {
  return `the_ground_is_lava_high_score_name_${difficulty}`;
}

/** Where the single, pre-difficulty high score used to be saved. */
export function legacyStorageKey(): string {
  return 'the_ground_is_lava_high_score';
}

function readScore(storage: ScoreStorage, key: string): number | null {
  const saved = storage.getItem(key);
  if (saved === null) return null;
  const score = parseInt(saved, 10);
  return Number.isFinite(score) && score >= 0 ? score : null;
}

/**
 * Load every difficulty's high score (0 if none yet).
 *
 * A score saved before difficulties existed was earned with what are now the
 * HARD settings, so it moves to HARD (unless HARD already has a score).
 */
export function loadHighScores(storage: ScoreStorage): HighScores {
  const legacy = readScore(storage, legacyStorageKey());
  if (legacy !== null) {
    if (readScore(storage, storageKey('hard')) === null) {
      storage.setItem(storageKey('hard'), legacy.toString());
    }
    storage.removeItem(legacyStorageKey());
  }

  const scores = {} as HighScores;
  for (const difficulty of difficulties()) {
    scores[difficulty] = readScore(storage, storageKey(difficulty)) ?? 0;
  }
  return scores;
}

/** Read a GAME_OVER message from the game, or null for anything else. */
export function parseGameOver(data: unknown): GameResult | null {
  let message = data;
  if (typeof message === 'string') {
    try {
      message = JSON.parse(message);
    } catch {
      return null;
    }
  }
  if (typeof message !== 'object' || message === null) return null;

  const { type, score, difficulty } = message as Record<string, unknown>;
  if (type !== 'GAME_OVER' || typeof score !== 'number' || !isDifficulty(difficulty)) {
    return null;
  }
  return { score, difficulty };
}

/** True if the run beat its difficulty's high score. */
export function isNewHighScore(scores: HighScores, result: GameResult): boolean {
  return result.score > scores[result.difficulty];
}

/**
 * Apply a finished game: raise that difficulty's high score if it was beaten,
 * saving only the score that changed. Other difficulties are untouched. The
 * previous holder's name is removed, since they no longer hold it.
 */
export function recordScore(
  scores: HighScores,
  result: GameResult,
  storage: ScoreStorage,
): HighScores {
  if (!isNewHighScore(scores, result)) return scores;
  storage.setItem(storageKey(result.difficulty), result.score.toString());
  storage.removeItem(holderStorageKey(result.difficulty));
  return { ...scores, [result.difficulty]: result.score };
}

/**
 * Load who holds each high score. A saved name that no longer passes the
 * name check (edited storage, or a word added to the block list) is dropped.
 */
export function loadHolders(storage: ScoreStorage, names: NameCheckerLike): HighScoreHolders {
  const holders = {} as HighScoreHolders;
  for (const difficulty of difficulties()) {
    const saved = storage.getItem(holderStorageKey(difficulty));
    const check = saved === null ? null : names.check(saved);
    holders[difficulty] = check?.ok ? check.name : null;
  }
  return holders;
}

export type SaveHolderResult =
  | { ok: true; holders: HighScoreHolders }
  | { ok: false; error: string };

/**
 * Name the holder of a difficulty's high score. Refused (nothing saved) if
 * the name fails the check, with the reason to show the player.
 */
export function saveHolder(
  holders: HighScoreHolders,
  difficulty: Difficulty,
  rawName: string,
  storage: ScoreStorage,
  names: NameCheckerLike,
): SaveHolderResult {
  const check = names.check(rawName);
  if (!check.ok) return check;
  storage.setItem(holderStorageKey(difficulty), check.name);
  return { ok: true, holders: { ...holders, [difficulty]: check.name } };
}
