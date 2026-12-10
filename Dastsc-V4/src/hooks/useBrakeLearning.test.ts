import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createMockSnapshot, type TelemetrySnapshot } from '@nexus/kernel';
import type { ActiveBrakeEvent, BrakeLearningRefs, BrakeLearningTickResult } from '@nexus/agent';
import * as utils from '../lib/brakeLearningUtils';
import { useBrakeLearning } from './useBrakeLearning';

vi.mock('../lib/brakeLearningUtils', async importOriginal => {
  const real = await importOriginal<typeof import('../lib/brakeLearningUtils')>();
  return {
    ...real,
    tickBrakeLearning: vi.fn(),
    buildBrakeEventPayloadForProfile: vi.fn(),
    postBrakeEvent: vi.fn(),
  };
});

const tick = vi.mocked(utils.tickBrakeLearning);
const buildPayload = vi.mocked(utils.buildBrakeEventPayloadForProfile);
const post = vi.mocked(utils.postBrakeEvent);

const ACTIVE = { confirmed: true, samples: [] } as unknown as ActiveBrakeEvent;
const PROFILE = { id: 'test' } as utils.LearningProfile;

/** El motor de aprendizaje simulado: devuelve si hay frenada abierta y si toca enviar. */
function engine(activeEvent: ActiveBrakeEvent | null, submit?: BrakeLearningTickResult['submit']) {
  tick.mockImplementation((refs: BrakeLearningRefs) => ({
    refs: { ...refs, activeEvent },
    submit,
  }) as BrakeLearningTickResult);
}

function render(snapshot: TelemetrySnapshot, enabled = true, onPosted = vi.fn()) {
  const hook = renderHook(
    ({ snap, on }: { snap: TelemetrySnapshot; on: boolean }) =>
      useBrakeLearning(snap, PROFILE, on, onPosted),
    { initialProps: { snap: snapshot, on: enabled } },
  );
  return { ...hook, onPosted };
}

describe('useBrakeLearning', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    tick.mockReset();
    buildPayload.mockReset();
    post.mockReset();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('deshabilitado no hace nada, ni con el reloj', () => {
    engine(ACTIVE);
    render(createMockSnapshot(), false);
    act(() => { vi.advanceTimersByTime(2000); });
    expect(tick).not.toHaveBeenCalled();
  });

  it('procesa cada cambio de velocidad, no los re-render sin cambios', () => {
    engine(null);
    const snap = createMockSnapshot({ speedMs: 20 });
    const { rerender } = render(snap);
    expect(tick).toHaveBeenCalledTimes(1);

    rerender({ snap: { ...snap }, on: true });
    expect(tick).toHaveBeenCalledTimes(1);

    rerender({ snap: { ...snap, speedMs: 19 }, on: true });
    expect(tick).toHaveBeenCalledTimes(2);
  });

  it('con una frenada abierta avanza con su propio reloj aunque la telemetría no cambie (F3)', () => {
    engine(ACTIVE);
    render(createMockSnapshot());
    expect(tick).toHaveBeenCalledTimes(1);

    act(() => { vi.advanceTimersByTime(1000); });
    expect(tick).toHaveBeenCalledTimes(1 + 4);
  });

  it('sin frenada abierta el reloj no hace nada', () => {
    engine(null);
    render(createMockSnapshot());
    act(() => { vi.advanceTimersByTime(1000); });
    expect(tick).toHaveBeenCalledTimes(1);
  });

  it('al cerrarse la frenada envía el evento y avisa si el backend lo guarda', async () => {
    const payload = { profile: 'test' } as unknown as ReturnType<typeof buildPayload>;
    buildPayload.mockReturnValue(payload);
    post.mockResolvedValue(true);
    engine(null, { event: ACTIVE, endSpeed: 0 });

    const { onPosted } = render(createMockSnapshot());
    await act(async () => { await Promise.resolve(); });

    expect(buildPayload).toHaveBeenCalledWith(ACTIVE, 0, PROFILE, expect.anything());
    expect(post).toHaveBeenCalledWith(payload);
    expect(onPosted).toHaveBeenCalledTimes(1);
  });

  it('si el backend rechaza el evento no avisa', async () => {
    buildPayload.mockReturnValue({} as ReturnType<typeof buildPayload>);
    post.mockResolvedValue(false);
    engine(null, { event: ACTIVE, endSpeed: 0 });

    const { onPosted } = render(createMockSnapshot());
    await act(async () => { await Promise.resolve(); });

    expect(post).toHaveBeenCalledTimes(1);
    expect(onPosted).not.toHaveBeenCalled();
  });

  it('si el evento no es válido no se envía', async () => {
    buildPayload.mockReturnValue(null);
    engine(null, { event: ACTIVE, endSpeed: 0 });

    render(createMockSnapshot());
    await act(async () => { await Promise.resolve(); });

    expect(post).not.toHaveBeenCalled();
  });
});
