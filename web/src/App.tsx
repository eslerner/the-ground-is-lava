import { useEffect, useState, useRef, type FormEvent } from 'react';
import './styles/Game.css';
import {
  enterFullscreen,
  fullscreenOnTap,
  isPhone,
  leaveFullscreen,
  type OrientationLock,
} from './browser/fullscreen.ts';
import {
  difficulties,
  isNewHighScore,
  loadHighScores,
  loadHolders,
  parseGameOver,
  recordScore,
  saveHolder,
  type GameResult,
  type HighScoreHolders,
  type HighScores,
} from './scores/highScores.ts';
import { NameChecker, nameLength } from './scores/playerNames.ts';
import { useMultiplayer } from './multiplayer/useMultiplayer.ts';

export default function App() {
  const [highScores, setHighScores] = useState<HighScores>(() =>
    loadHighScores(localStorage),
  );
  // Built once: it compiles the word lists, so it isn't rebuilt per render.
  const [nameChecker] = useState(() => new NameChecker());
  const [holders, setHolders] = useState<HighScoreHolders>(() =>
    loadHolders(localStorage, nameChecker),
  );
  const [lastRun, setLastRun] = useState<GameResult | null>(null);
  // A new high score waiting for its holder's name.
  const [unnamedRecord, setUnnamedRecord] = useState<GameResult | null>(null);
  const [nameDraft, setNameDraft] = useState('');
  const [nameError, setNameError] = useState<string | null>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const stopAutoFullscreenRef = useRef<(() => void) | null>(null);
  const phone = isPhone((query) => window.matchMedia(query));
  // Phones go fullscreen by themselves; desktops get a button where supported.
  const showFullscreenButton = !phone && document.fullscreenEnabled;
  // Two-player games: the lobby and its screens live inside the game.
  useMultiplayer();

  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      // Unrelated postMessage events (e.g., browser extensions) parse to null.
      const result = parseGameOver(event.data);
      if (!result) return;
      setLastRun(result);
      if (!isNewHighScore(highScores, result)) return;

      setHighScores(recordScore(highScores, result, localStorage));
      setHolders((prev) => ({ ...prev, [result.difficulty]: null }));
      setUnnamedRecord(result);
      setNameDraft('');
      setNameError(null);
      // The name box is on this page: step out of fullscreen to show it.
      void leaveFullscreen(document);
      try {
        const gameDocument = iframeRef.current?.contentDocument;
        if (gameDocument) void leaveFullscreen(gameDocument);
      } catch {
        // Game served from another site: it can't be fullscreen on its own.
      }
    };

    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, [highScores]);

  // Stop listening for fullscreen taps when the page goes away.
  useEffect(() => {
    const stopAutoFullscreen = stopAutoFullscreenRef;
    return () => stopAutoFullscreen.current?.();
  }, []);

  // Keep keyboard focus inside the Pygame canvas when clicked
  const focusGame = () => {
    iframeRef.current?.focus();
  };

  // On phones, the first tap inside the game (and any tap after leaving
  // fullscreen) makes the game page fullscreen and, on Android, landscape.
  // The game is served from this site, so its taps can be heard here; the
  // request is made by the game page itself, using its own tap.
  const startAutoFullscreen = () => {
    stopAutoFullscreenRef.current?.();
    stopAutoFullscreenRef.current = null;
    if (!phone) return;
    try {
      const gameWindow = iframeRef.current?.contentWindow;
      const gameDocument = iframeRef.current?.contentDocument;
      if (!gameWindow || !gameDocument) return;
      stopAutoFullscreenRef.current = fullscreenOnTap(gameWindow, () =>
        enterFullscreen(
          gameDocument.documentElement,
          gameDocument,
          gameWindow.screen.orientation as OrientationLock,
        ),
      );
    } catch {
      // Game served from another site: its taps can't be heard. The
      // responsive layout still fills the screen in landscape.
    }
  };

  const handleFrameLoad = () => {
    focusGame();
    startAutoFullscreen();
  };

  const submitName = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!unnamedRecord) return;
    const saved = saveHolder(
      holders,
      unnamedRecord.difficulty,
      nameDraft,
      localStorage,
      nameChecker,
    );
    if (!saved.ok) {
      setNameError(saved.error);
      return;
    }
    setHolders(saved.holders);
    setUnnamedRecord(null);
    setNameError(null);
    focusGame();
  };

  const skipName = () => {
    setUnnamedRecord(null);
    setNameError(null);
    focusGame();
  };

  // Desktop: fullscreen the game box on request.
  const goFullscreen = async () => {
    const frame = iframeRef.current;
    if (!frame) return;
    await enterFullscreen(frame, document, screen.orientation as OrientationLock);
    focusGame();
  };

  return (
    <main className="game-page">
      <header className="game-header">
        <h1>The Ground is Lava</h1>
        <div className="game-scores">
          <strong>High Scores:</strong>
          {difficulties().map((difficulty) => (
            <div key={difficulty}>
              <span className="difficulty-label">{difficulty}</span> {highScores[difficulty]}
              {holders[difficulty] !== null && (
                <span className="holder"> by {holders[difficulty]}</span>
              )}
            </div>
          ))}
        </div>
        {lastRun !== null && (
          <div className="last-run">
            <strong>Last Run:</strong> {lastRun.score} on{' '}
            <span className="difficulty-label">{lastRun.difficulty}</span>
          </div>
        )}
        {unnamedRecord !== null && (
          <form className="name-form" onSubmit={submitName} noValidate>
            <label htmlFor="holder-name">
              New <span className="difficulty-label">{unnamedRecord.difficulty}</span> high
              score: {unnamedRecord.score}! Enter your name:
            </label>
            <div className="name-row">
              <input
                id="holder-name"
                value={nameDraft}
                onChange={(event) => {
                  setNameDraft(event.target.value);
                  setNameError(null);
                }}
                maxLength={nameLength().max}
                autoComplete="nickname"
                autoFocus
                aria-invalid={nameError !== null}
                aria-describedby={nameError !== null ? 'holder-name-error' : undefined}
              />
              <button type="submit">Save</button>
              <button type="button" onClick={skipName}>
                Skip
              </button>
            </div>
            {nameError !== null && (
              <p id="holder-name-error" className="name-error" role="alert">
                {nameError}
              </p>
            )}
          </form>
        )}
      </header>

      <p className="rotate-hint">Turn your phone sideways for a bigger game.</p>

      <iframe
        ref={iframeRef}
        className="game-frame"
        onLoad={handleFrameLoad}
        src={`${import.meta.env.BASE_URL}game-build/index.html`}
        title="The Ground is Lava"
        allow="autoplay; fullscreen"
        allowFullScreen
      />

      {showFullscreenButton && (
        <button type="button" className="fullscreen-button" onClick={goFullscreen}>
          Play fullscreen
        </button>
      )}
    </main>
  );
}
