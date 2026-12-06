// Messages arrive from postMessage (the game) and PeerJS (the other player)
// as JSON strings or plain objects. Both are decoded here, in one place.

/** The message as an object, or null if it isn't one (or isn't valid JSON). */
export function decodeMessage(data: unknown): Record<string, unknown> | null {
  let message = data;
  if (typeof message === 'string') {
    try {
      message = JSON.parse(message);
    } catch {
      return null;
    }
  }
  if (typeof message !== 'object' || message === null || Array.isArray(message)) {
    return null;
  }
  return message as Record<string, unknown>;
}
