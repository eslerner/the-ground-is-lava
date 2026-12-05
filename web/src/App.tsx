import { useEffect, useState, useRef } from 'react';
import './Game.css';

type LockableOrientation = ScreenOrientation & {
  lock?: (orientation: 'landscape') => Promise<void>;
};

export default function App() {
  const storageKey = 'the_ground_is_lava_high_score';
  const [highScore, setHighScore] = useState<number>(() => {
    const saved = localStorage.getItem(storageKey);
    return saved ? parseInt(saved, 10) : 0;
  });
  const [lastScore, setLastScore] = useState<number | null>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);
  // iPhone Safari can't fullscreen an iframe, so only offer it where it works.
  const canFullscreen = typeof document !== 'undefined' && document.fullscreenEnabled;

  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      try {
        const data = typeof event.data === 'string' ? JSON.parse(event.data) : event.data;
        if (data?.type === 'GAME_OVER' && typeof data.score === 'number') {
          setLastScore(data.score);
          setHighScore((prev) => {
            const updated = Math.max(prev, data.score);
            localStorage.setItem(storageKey, updated.toString());
            return updated;
          });
        }
      } catch {
        // Ignore unrelated postMessage events (e.g., browser extensions)
      }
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
          <div><strong>High Score:</strong> {highScore}</div>
          {lastScore !== null && <div><strong>Last Run:</strong> {lastScore}</div>}
        </div>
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
