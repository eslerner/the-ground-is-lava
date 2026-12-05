import { useEffect, useState, useRef } from 'react';
import './Game.css';
import {
  difficulties,
  loadHighScores,
  parseGameOver,
  recordScore,
  type GameResult,
  type HighScores,
} from './highScores.ts';

type LockableOrientation = ScreenOrientation & {
  lock?: (orientation: 'landscape') => Promise<void>;
};

export default function App() {
  const [highScores, setHighScores] = useState<HighScores>(() =>
    loadHighScores(localStorage),
  );
  const [lastRun, setLastRun] = useState<GameResult | null>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  // iPhone Safari can't fullscreen an iframe, so only offer it where it works.
  const canFullscreen = typeof document !== 'undefined' && document.fullscreenEnabled;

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

  // Keep keyboard focus inside the Pygame canvas when clicked
  const focusGame = () => {
    iframeRef.current?.focus();
  };

  // Fill the whole screen with the game and, where the browser allows it
  // (Android Chrome), keep it in landscape.
  const goFullscreen = async () => {
    const frame = iframeRef.current;
    if (!frame) return;
    try {
      await frame.requestFullscreen();
      await (screen.orientation as LockableOrientation).lock?.('landscape');
    } catch {
      // Fullscreen or orientation lock refused; the responsive layout still works.
    }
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
        onLoad={focusGame}
        src={`${import.meta.env.BASE_URL}game-build/index.html`}
        title="The Ground is Lava"
        allow="autoplay; fullscreen"
        allowFullScreen
      />

      {canFullscreen && (
        <button type="button" className="fullscreen-button" onClick={goFullscreen}>
          Play fullscreen
        </button>
      )}
    </main>
  );
}
