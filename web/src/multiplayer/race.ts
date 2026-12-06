// One two-player race: how it starts, how the rival is doing, who won.

import type { Difficulty } from '../scores/highScores.ts';

/** A race both players start together; the seed gives both the same lava. */
export type RaceStart = { id: string; seed: number; difficulty: Difficulty };

/**
 * Where a runner is and how it looks; the game's PlayerPose (entities/pose.py),
 * with its field names.
 */
export type PlayerPose = {
  x: number;
  z: number;
  crouching: boolean;
  facing_right: boolean;
  frame: number;
  visible: boolean;
};

/** The other player's latest progress (and runner) in the current race. */
export type Rival = {
  score: number;
  lives: number;
  finished: boolean;
  connected: boolean;
  pose: PlayerPose | null;
};

export type RaceOutcome = 'won' | 'lost' | 'tied';

export function newRace(difficulty: Difficulty, random: () => number): RaceStart {
  return {
    id: Math.floor(random() * 2 ** 48).toString(36),
    seed: Math.floor(random() * 2 ** 31),
    difficulty,
  };
}

/** The rival as a race begins: still in, nothing scored yet. */
export function freshRival(): Rival {
  return { score: 0, lives: 0, finished: false, connected: true, pose: null };
}

/**
 * How the race went for this player, once it's decided: both players are out
 * (higher score wins), or the rival left without finishing (this player wins).
 * null while this player or the rival is still playing.
 */
export function raceOutcome(myScore: number | null, rival: Rival | null): RaceOutcome | null {
  if (myScore === null || rival === null) return null;
  if (!rival.finished) return rival.connected ? null : 'won';
  if (myScore === rival.score) return 'tied';
  return myScore > rival.score ? 'won' : 'lost';
}
