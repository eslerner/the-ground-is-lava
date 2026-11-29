import { useEffect, useState, useRef } from 'react';

const STORAGE_KEY = 'the_ground_is_lava_high_score';

export default function App() {
  const [highScore, setHighScore] = useState<number>(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    return saved ? parseInt(saved, 10) : 0;
  });
  const [lastScore, setLastScore] = useState<number | null>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    const handleMessage = (event: MessageEvent) => {
      try {
        const data = typeof event.data === 'string' ? JSON.parse(event.data) : event.data;
        if (data?.type === 'GAME_OVER' && typeof data.score === 'number') {
          setLastScore(data.score);
          setHighScore((prev) => {
            const updated = Math.max(prev, data.score);
            localStorage.setItem(STORAGE_KEY, updated.toString());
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

  return (
    <main style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '2rem', fontFamily: 'sans-serif' }}>
      <h1>The Ground is Lava</h1>
      
      <div style={{ display: 'flex', gap: '2rem', marginBottom: '1rem', fontSize: '1.2rem' }}>
        <div><strong>High Score:</strong> {highScore}</div>
        {lastScore !== null && <div><strong>Last Run:</strong> {lastScore}</div>}
      </div>

      <iframe
        ref={iframeRef}
        onLoad={focusGame}
        src={`${import.meta.env.BASE_URL}game-build/index.html`}
        title="The Ground is Lava"
        width={800}
        height={600}
        style={{ border: '2px solid #333', borderRadius: '8px' }}
        allow="autoplay; fullscreen"
      />
    </main>
  );
}
