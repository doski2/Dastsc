import { renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { AgentAction, AgentTick, PolicyMode } from '@nexus/kernel';
import { AUTO_APPLY_RETRY_MS } from '@nexus/agent';
import type { CommandAck } from '../lib/commandTypes';
import { useAutoCommand } from './useAutoCommand';

vi.mock('./useSessionDiagnostic', () => ({
  logDiagnosticCommand: vi.fn(),
}));

const BRAKE: AgentAction = { command: 'VirtualBrake', value: 0.5, reason: 'plan:apply:B3' };

function agentTick(overrides: Partial<AgentTick> = {}): AgentTick {
  return {
    horizon: [],
    suggestedAction: BRAKE,
    blockedReason: undefined,
    ...overrides,
  } as AgentTick;
}

interface Props {
  policyMode: PolicyMode;
  backendAutoActive: boolean;
  backendConnected: boolean;
  gameLinked: boolean;
  agent: AgentTick;
  stillBraking: boolean;
  lastAck: CommandAck | null;
}

function setup(initial: Partial<Props> = {}) {
  const sendCommand = vi.fn();
  const onFallback = vi.fn();
  const props: Props = {
    policyMode: 'AUTO',
    backendAutoActive: false,
    backendConnected: true,
    gameLinked: true,
    agent: agentTick(),
    stillBraking: false,
    lastAck: null,
    ...initial,
  };
  const hook = renderHook((p: Props) => useAutoCommand({ ...p, sendCommand, onFallback }), {
    initialProps: props,
  });
  return { ...hook, props, sendCommand, onFallback };
}

const FAILED_COMMAND: CommandAck = {
  ok: false,
  error: 'write_failed',
  ackType: 'COMMAND_ACK',
  requestType: 'COMMAND',
};

describe('useAutoCommand', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(1_000_000);
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('envía la acción sugerida en AUTO', () => {
    const { sendCommand } = setup();
    expect(sendCommand).toHaveBeenCalledTimes(1);
    expect(sendCommand).toHaveBeenCalledWith(BRAKE);
  });

  it('no reenvía la misma muesca antes del reintento y sí después', () => {
    const { sendCommand, rerender, props } = setup();
    rerender({ ...props, agent: agentTick() });
    expect(sendCommand).toHaveBeenCalledTimes(1);

    vi.setSystemTime(1_000_000 + AUTO_APPLY_RETRY_MS);
    rerender({ ...props, agent: agentTick() });
    expect(sendCommand).toHaveBeenCalledTimes(2);
  });

  it('no reenvía la misma muesca si el freno ya está aplicado', () => {
    const { sendCommand, rerender, props } = setup();
    vi.setSystemTime(1_000_000 + AUTO_APPLY_RETRY_MS * 4);
    rerender({ ...props, agent: agentTick(), stillBraking: true });
    expect(sendCommand).toHaveBeenCalledTimes(1);
  });

  it.each<[string, Partial<Props>]>([
    ['SUGGEST', { policyMode: 'SUGGEST' }],
    ['ARM', { policyMode: 'ARM' }],
    ['AUTO en backend', { backendAutoActive: true }],
    ['backend desconectado', { backendConnected: false }],
    ['sin telemetría de TSC', { gameLinked: false }],
    ['agente bloqueado', { agent: agentTick({ blockedReason: 'no_profile' } as Partial<AgentTick>) }],
    ['evento SAFETY', { agent: agentTick({ horizon: [{ kind: 'SAFETY' }] } as Partial<AgentTick>) }],
    ['sin acción', { agent: agentTick({ suggestedAction: undefined } as Partial<AgentTick>) }],
  ])('no envía nada: %s', (_name, overrides) => {
    const { sendCommand } = setup(overrides);
    expect(sendCommand).not.toHaveBeenCalled();
  });

  it('al cambiar de política olvida el último mando enviado', () => {
    const { sendCommand, rerender, props } = setup();
    rerender({ ...props, policyMode: 'SUGGEST' });
    rerender({ ...props, policyMode: 'AUTO', agent: agentTick() });
    expect(sendCommand).toHaveBeenCalledTimes(2);
  });

  describe('fallback (F18)', () => {
    it('un COMMAND fallido en AUTO hace fallback', () => {
      const { onFallback, rerender, props } = setup();
      rerender({ ...props, lastAck: FAILED_COMMAND });
      expect(onFallback).toHaveBeenCalledTimes(1);
    });

    it('un AUTO_COMMAND_ACK fallido no hace fallback en la UI (lo hace el backend)', () => {
      const { onFallback, rerender, props } = setup();
      rerender({
        ...props,
        lastAck: { ok: false, error: 'write_failed', ackType: 'AUTO_COMMAND_ACK' },
      });
      expect(onFallback).not.toHaveBeenCalled();
    });

    it('un ACK fallido de otra petición (perfil) no hace fallback', () => {
      const { onFallback, rerender, props } = setup();
      rerender({
        ...props,
        lastAck: { ...FAILED_COMMAND, requestType: 'SELECT_PROFILE', error: 'profile_not_found' },
      });
      expect(onFallback).not.toHaveBeenCalled();
    });

    it('un fallo anterior no tumba AUTO al activarlo', () => {
      const { onFallback, rerender, props } = setup({
        policyMode: 'SUGGEST',
        lastAck: FAILED_COMMAND,
      });
      rerender({ ...props, policyMode: 'AUTO', lastAck: FAILED_COMMAND });
      expect(onFallback).not.toHaveBeenCalled();
    });

    it('fuera de AUTO un fallo no hace fallback', () => {
      const { onFallback, rerender, props } = setup({ policyMode: 'ARM' });
      rerender({ ...props, lastAck: FAILED_COMMAND });
      expect(onFallback).not.toHaveBeenCalled();
    });
  });
});
