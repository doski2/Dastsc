import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { WS_RECONNECT_MS } from '@nexus/kernel';
import { NEXUS_WS_URL } from '../lib/backendUrl';
import { useAgent } from './useAgent';

vi.mock('./useSessionDiagnostic', () => ({
  useSessionDiagnostic: vi.fn(),
  logDiagnosticAutoFallback: vi.fn(),
  logDiagnosticCommand: vi.fn(),
}));

vi.mock('../lib/sessionDiagnostic', () => ({
  sessionDiagnostic: { bindWebSocket: vi.fn(), log: vi.fn() },
}));

/** WebSocket mínimo controlado por el test. */
class FakeWebSocket {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  static instances: FakeWebSocket[] = [];

  readyState = FakeWebSocket.CONNECTING;
  sent: Record<string, unknown>[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(public url: string) {
    FakeWebSocket.instances.push(this);
  }

  send(data: string) {
    this.sent.push(JSON.parse(data) as Record<string, unknown>);
  }

  close() {
    if (this.readyState === FakeWebSocket.CLOSED) return;
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.();
  }

  // Helpers del test
  open() {
    this.readyState = FakeWebSocket.OPEN;
    this.onopen?.();
  }

  receive(message: Record<string, unknown>) {
    this.onmessage?.({ data: JSON.stringify(message) } as MessageEvent);
  }

  sentTypes() {
    return this.sent.map(m => m.type);
  }
}

function latestSocket(): FakeWebSocket {
  const ws = FakeWebSocket.instances[FakeWebSocket.instances.length - 1];
  if (!ws) throw new Error('no WebSocket');
  return ws;
}

function connected(policy?: 'SUGGEST' | 'ARM' | 'AUTO') {
  if (policy) localStorage.setItem('nexus-v4-policy-mode', policy);
  const hook = renderHook(() => useAgent());
  const ws = latestSocket();
  act(() => ws.open());
  return { ...hook, ws };
}

describe('useAgent', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    FakeWebSocket.instances = [];
    localStorage.clear();
    vi.stubGlobal('WebSocket', FakeWebSocket);
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 404 })));
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('conecta a la URL del backend y sincroniza política y gradiente al abrir', () => {
    const { result, ws } = connected();
    expect(ws.url).toBe(NEXUS_WS_URL);
    expect(result.current.isBackendConnected).toBe(true);
    expect(ws.sent).toContainEqual({ type: 'SET_POLICY', mode: 'SUGGEST' });
    expect(ws.sentTypes()).toContain('SET_GRADIENT_SIGN');
  });

  it('la conexión la marca el socket, no el INIT (F10)', () => {
    const { result } = renderHook(() => useAgent());
    const ws = latestSocket();
    act(() => ws.receive({ type: 'INIT', available_profiles: [] }));
    expect(result.current.isBackendConnected).toBe(false);

    act(() => ws.open());
    expect(result.current.isBackendConnected).toBe(true);
  });

  it('al cerrarse marca desconectado y reconecta', () => {
    const { result, ws } = connected();
    act(() => ws.close());
    expect(result.current.isBackendConnected).toBe(false);
    expect(result.current.isGameLinked).toBe(false);

    act(() => { vi.advanceTimersByTime(WS_RECONNECT_MS); });
    expect(FakeWebSocket.instances).toHaveLength(2);
  });

  it('INIT carga los perfiles disponibles', () => {
    const { result, ws } = connected();
    act(() => ws.receive({
      type: 'INIT',
      available_profiles: [{ id: 'a', name: 'A' }, { id: 'b', name: 'B' }],
      active_profile: null,
      active_profile_id: null,
    }));
    expect(result.current.availableProfiles.map(p => p.id)).toEqual(['a', 'b']);
  });

  it('POLICY_CHANGED del backend actualiza la política y la guarda', () => {
    const { result, ws } = connected('AUTO');
    act(() => ws.receive({ type: 'POLICY_CHANGED', policyMode: 'SUGGEST', backendAutoActive: false }));
    expect(result.current.policyMode).toBe('SUGGEST');
    expect(localStorage.getItem('nexus-v4-policy-mode')).toBe('SUGGEST');
  });

  it('pasar a SUGGEST purga SendCommand en el backend', () => {
    const { result, ws } = connected('AUTO');
    act(() => result.current.setPolicyMode('SUGGEST'));
    expect(ws.sent).toContainEqual({ type: 'SET_POLICY', mode: 'SUGGEST' });
    expect(ws.sentTypes()).toContain('PURGE_SEND_COMMAND');
  });

  it('un COMMAND fallido en AUTO vuelve a SUGGEST (F18)', () => {
    const { result, ws } = connected('AUTO');
    act(() => ws.receive({
      type: 'COMMAND_ACK', ok: false, error: 'write_failed', requestType: 'COMMAND',
    }));
    expect(result.current.policyMode).toBe('SUGGEST');
    expect(ws.sentTypes()).toContain('PURGE_SEND_COMMAND');
  });

  it('un AUTO_COMMAND_ACK fallido no cambia la política en la UI', () => {
    const { result, ws } = connected('AUTO');
    act(() => ws.receive({ type: 'AUTO_COMMAND_ACK', ok: false, error: 'write_failed' }));
    expect(result.current.lastCommandAck?.ackType).toBe('AUTO_COMMAND_ACK');
    expect(result.current.policyMode).toBe('AUTO');
  });

  it('sendCommand con el socket cerrado devuelve un ACK de error local', () => {
    const { result } = renderHook(() => useAgent());
    act(() => result.current.sendCommand({ command: 'VirtualBrake', value: 0.5, reason: 't' }));
    expect(result.current.lastCommandAck).toMatchObject({
      ok: false, error: 'websocket_closed', requestType: 'COMMAND',
    });
  });

  it('HEARTBEAT con gameLinked=false marca el juego desconectado', () => {
    const { result, ws } = connected();
    act(() => ws.receive({ type: 'HEARTBEAT', gameLinked: false, timestamp: 1 }));
    expect(result.current.snapshot.connected).toBe(false);
    expect(result.current.isGameLinked).toBe(false);
  });
});
