// What travels where in a two-player game:
//   game -> page:   GameMessage, by postMessage (see src/network in the game)
//   page -> game:   LobbySnapshot, as JSON in sessionStorage
//   page <-> page:  PeerMessage, over the PeerJS connection

import { decodeMessage } from '../browser/messages.ts';
import { isDifficulty, parseGameOver, type Difficulty } from '../scores/highScores.ts';
import type { PlayerPose, RaceOutcome, RaceStart, Rival } from './race.ts';

export type GameMessage =
  | { type: 'PLAYER_MODE'; players: 1 | 2 }
  | { type: 'START_REQUEST'; difficulty: Difficulty }
  | { type: 'PROGRESS'; score: number; lives: number }
  | { type: 'POSE'; pose: PlayerPose }
  | { type: 'JOIN'; code: string }
  | { type: 'COPY_INVITE' }
  | { type: 'GAME_OVER'; score: number; difficulty: Difficulty };

export type PeerMessage =
  | { kind: 'start'; race: RaceStart }
  | { kind: 'start-request'; difficulty: Difficulty }
  | { kind: 'progress'; score: number; lives: number }
  | { kind: 'pose'; pose: PlayerPose }
  | { kind: 'finished'; score: number };

export type LobbyRole = 'none' | 'host' | 'guest';

/** Mirrors LobbyPhase in the game's config/data_structs.py. */
export type LobbyStatus = 'idle' | 'connecting' | 'waiting' | 'ready' | 'racing' | 'error';

/** Mirrors InviteStatus: how the last copy of the invite link went. */
export type InviteStatus = 'none' | 'copied' | 'failed';

/** The lobby as the game (and this page) sees it. */
export type LobbySnapshot = {
  role: LobbyRole;
  status: LobbyStatus;
  code: string | null;
  start: RaceStart | null;
  rival: Rival | null;
  myScore: number | null;
  outcome: RaceOutcome | null;
  invite: InviteStatus;
  error: string | null;
};

export function idleLobby(): LobbySnapshot {
  return {
    role: 'none',
    status: 'idle',
    code: null,
    start: null,
    rival: null,
    myScore: null,
    outcome: null,
    invite: 'none',
    error: null,
  };
}

function isCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0;
}

function isPosition(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

/** A runner's pose, or null if any field is missing or the wrong kind. */
export function parsePose(value: unknown): PlayerPose | null {
  const pose = decodeMessage(value);
  if (pose === null) return null;
  const { x, z, crouching, facing_right, frame, visible } = pose;
  const valid =
    isPosition(x) &&
    isPosition(z) &&
    typeof crouching === 'boolean' &&
    typeof facing_right === 'boolean' &&
    isCount(frame) &&
    typeof visible === 'boolean';
  return valid ? { x, z, crouching, facing_right, frame, visible } : null;
}

/** A message from the game, or null for anything else. */
export function parseGameMessage(data: unknown): GameMessage | null {
  const gameOver = parseGameOver(data);
  if (gameOver) return { type: 'GAME_OVER', ...gameOver };

  const message = decodeMessage(data);
  if (message === null) return null;
  const { type, players, difficulty, score, lives, code } = message;
  if (type === 'PLAYER_MODE' && (players === 1 || players === 2)) {
    return { type, players };
  }
  if (type === 'POSE') {
    const pose = parsePose(message.pose);
    return pose && { type, pose };
  }
  if (type === 'JOIN' && typeof code === 'string') {
    return { type, code };
  }
  if (type === 'COPY_INVITE') {
    return { type };
  }
  if (type === 'START_REQUEST' && isDifficulty(difficulty)) {
    return { type, difficulty };
  }
  if (type === 'PROGRESS' && isCount(score) && isCount(lives)) {
    return { type, score, lives };
  }
  return null;
}

function parseRace(value: unknown): RaceStart | null {
  const race = decodeMessage(value);
  if (race === null) return null;
  const { id, seed, difficulty } = race;
  if (typeof id !== 'string' || id === '' || !isCount(seed) || !isDifficulty(difficulty)) {
    return null;
  }
  return { id, seed, difficulty };
}

/** A message from the other player, or null if it isn't a valid one. */
export function parsePeerMessage(data: unknown): PeerMessage | null {
  const message = decodeMessage(data);
  if (message === null) return null;
  const { kind, difficulty, score, lives } = message;
  if (kind === 'start') {
    const race = parseRace(message.race);
    return race && { kind, race };
  }
  if (kind === 'start-request' && isDifficulty(difficulty)) {
    return { kind, difficulty };
  }
  if (kind === 'progress' && isCount(score) && isCount(lives)) {
    return { kind, score, lives };
  }
  if (kind === 'pose') {
    const pose = parsePose(message.pose);
    return pose && { kind, pose };
  }
  if (kind === 'finished' && isCount(score)) {
    return { kind, score };
  }
  return null;
}
