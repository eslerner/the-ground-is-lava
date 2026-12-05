import { useEffect, useState, useRef } from 'react';
import './Game.css';
import {
  enterFullscreen,
  fullscreenOnTap,
  isPhone,
  type OrientationLock,
} from './fullscreen.ts';
import {
  difficulties,
  loadHighScores,
  parseGameOver,
  recordScore,
  type GameResult,
  type HighScores,
} from './highScores.ts';

export default function App() {
  const [highScores, setHighScores] = useState<HighScores>(() =>
    loadHighScores(localStorage),
  );
  const [lastRun, setLastRun] = useState<GameResult | null>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  const stopAutoFullscreenRef = useRef<(() => void) | null>(null);
  const phone = isPhone((query) => window.matchMedia(query));
  // Phones go fullscreen by themselves; desktops get a button where supported.
  const showFullscreenButton = !phone && document.fullscreenEnabled;

  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      // Unrelated postMessage events (e.g., browser extensions) parse to null.
      const result = parseGameOver(event.data);
      if (!result) return;
      setLastRun(result);
      setHighScores((prev) => recordScore(prev, result, localStorage));
    };

    window.addEventListener('message', handleMessage);
    return () => window.removeEventListener('message', handleMessage);
  }, []);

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
            </div>
          ))}
        </div>
        {lastRun !== null && (
          <div className="last-run">
            <strong>Last Run:</strong> {lastRun.score} on{' '}
            <span className="difficulty-label">{lastRun.difficulty}</span>
          </div>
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
