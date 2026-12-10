import { useCallback, useEffect, useRef } from 'react';
import type { TelemetrySnapshot } from '@nexus/kernel';
import {
  brakeLearningContext,
  brakeLearningInput,
  buildBrakeEventPayloadForProfile,
  postBrakeEvent,
  tickBrakeLearning,
  toCommandProfile,
  type ActiveBrakeEvent,
  type BrakeLearningRefs,
  type LearningProfile,
} from '../lib/brakeLearningUtils';

const LEARNING_CLOCK_MS = 250;

export function useBrakeLearning(
  snapshot: TelemetrySnapshot,
  profile: LearningProfile,
  enabled: boolean,
  onEventPosted?: () => void,
): void {
  const learningRefs = useRef<BrakeLearningRefs>({
    prevSpeed: snapshot.speedMs,
    prevSpeedChangeTime: Date.now(),
    activeEvent: null,
  });

  const profileRef = useRef<LearningProfile>(profile);
  profileRef.current = profile;

  const contextRef = useRef(brakeLearningContext(snapshot));
  contextRef.current = brakeLearningContext(snapshot);

  const onEventPostedRef = useRef(onEventPosted);
  onEventPostedRef.current = onEventPosted;

  const submitEvent = useCallback(async (event: ActiveBrakeEvent, endSpeed: number) => {
    const payload = buildBrakeEventPayloadForProfile(
      event,
      endSpeed,
      profileRef.current,
      contextRef.current,
    );
    if (!payload) return;

    const ok = await postBrakeEvent(payload);
    if (ok) onEventPostedRef.current?.();
  }, []);

  const snapshotRef = useRef(snapshot);
  snapshotRef.current = snapshot;

  const runTick = useCallback(() => {
    const result = tickBrakeLearning(
      learningRefs.current,
      brakeLearningInput(snapshotRef.current),
      toCommandProfile(profileRef.current),
      Date.now(),
    );

    learningRefs.current = result.refs;

    if (result.submit) {
      void submitEvent(result.submit.event, result.submit.endSpeed);
    }
  }, [submitEvent]);

  useEffect(() => {
    if (!enabled) return;
    runTick();
  }, [
    snapshot.speedMs,
    snapshot.tripDistanceM,
    snapshot.brake.combined,
    snapshot.brake.position,
    enabled,
    runTick,
  ]);

  // Reloj propio: confirmación (CONFIRM_SECS) y cierre (RELEASE_SECS) dependen del tiempo,
  // no solo de cambios de snapshot. Sin esto, con velocidad/freno estables el evento
  // quedaba abierto y no se enviaba (F3).
  useEffect(() => {
    if (!enabled) return undefined;
    const id = setInterval(() => {
      if (learningRefs.current.activeEvent) runTick();
    }, LEARNING_CLOCK_MS);
    return () => clearInterval(id);
  }, [enabled, runTick]);
}
