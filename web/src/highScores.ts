// High scores are kept separately for each difficulty, so an EASY run never
// competes with a HARD one. Pure functions over a small storage interface, so
// they run (and are tested) without a browser.

export type Difficulty = 'easy' | 'mid' | 'hard';

export type HighScores = Record<Difficulty, number>;

export type GameResult = { score: number; difficulty: Difficulty };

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

/**
 * Apply a finished game: raise that difficulty's high score if it was beaten,
 * saving only the score that changed. Other difficulties are untouched.
 */
export function recordScore(
  scores: HighScores,
  result: GameResult,
  storage: ScoreStorage,
): HighScores {
  if (result.score <= scores[result.difficulty]) return scores;
  storage.setItem(storageKey(result.difficulty), result.score.toString());
  return { ...scores, [result.difficulty]: result.score };
}
