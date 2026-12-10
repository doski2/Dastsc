import type { AgentAction, AgentBrakeContext, AgentTick, BrakePlanStep, PolicyMode, TelemetrySnapshot, Urgency } from '@nexus/kernel';
import { describeLimitChain, formatDistance, formatSpeed, resolveChainedLimitTarget } from '@nexus/kernel';
import { resolveAgentConfig } from './brake/agentConfig';
import { applyZoneMarginM, isInApplyZone, LIMIT_PLANNING_HORIZON_M } from './brake/physics';
import {
  formatClusteredBrakeDetail,
  planBrakeForLimit,
  planBrakeForSignal,
  planBrakeForStation,
  selectUrgentBrakePlan,
  stationPlanHorizonM,
  toAgentBrakeContext,
  toKernelBrakeSteps,
} from './brake/planBrake';
import { signalRequiresFullStop } from './brake/signalUtils';
import type { BrakePlan, BrakePlanProfile, SnapshotBrakeContext } from './brake/types';
import { resolveSuggestedAction } from './command/commandBus';
import { buildHorizon } from './horizon';

const DEFAULT_MODE: PolicyMode = 'SUGGEST';

const DEFAULT_BRAKE_PROFILE: BrakePlanProfile = {
  physics_config: { max_braking_decel: 1.1, brake_fill_time_s: 5 },
  specs: {
    notches_throttle_brake: [
      { value: -0.75, label: 'B3' },
      { value: -0.5, label: 'B2' },
      { value: -0.25, label: 'B1' },
    ],
  },
};

function buildSnapshotBrakeCtx(brakeCtx: SnapshotBrakeContext): SnapshotBrakeContext {
  return {
    profile: brakeCtx.profile ?? DEFAULT_BRAKE_PROFILE,
    commandProfile: brakeCtx.commandProfile,
    brakeStats: brakeCtx.brakeStats,
  };
}

function resolveStationHorizonM(
  snapshot: TelemetrySnapshot,
  brakeCtx: SnapshotBrakeContext,
): number {
  const profile = brakeCtx.commandProfile ?? brakeCtx.profile ?? DEFAULT_BRAKE_PROFILE;
  return stationPlanHorizonM(
    snapshot.speedMs,
    profile,
    snapshot.train.massT,
    snapshot.train.consistType,
    snapshot.gradient,
  );
}

function wrapBrakePlanPresentation(plan: BrakePlan, gradient: number): {
  brakePlan: BrakePlanStep[];
  brakeContext: AgentBrakeContext;
} {
  return {
    brakePlan: toKernelBrakeSteps(plan),
    brakeContext: toAgentBrakeContext(plan, gradient),
  };
}

function estimateMarginS(distanceM: number, speedMs: number): number {
  return speedMs > 0.5 ? distanceM / speedMs : 0;
}

function formatBrakeAction(
  plan: BrakePlan,
  speedUnit: TelemetrySnapshot['speedUnit'],
  speedMs: number,
): { headline: string; detail: string; urgency: Urgency } {
  const step = plan.activeStep;
  if (!step) {
    return {
      headline: 'Plan de frenado no disponible',
      detail: 'Velocidad o distancia fuera de rango del modelo.',
      urgency: 'warn',
    };
  }

  const learned = step.usingLearned ? ' · decel aprendida' : '';
  const applyZoneM = applyZoneMarginM(speedMs, step.applyAtRemainingM);
  const pastDue = step.distStart < -applyZoneM;
  const applyNow = step.applyNow || isInApplyZone(step.distStart, applyZoneM);
  const isFinalStop = (plan.targetKind === 'STATION' || plan.targetKind === 'SIGNAL')
    && step.phase === 'stop';

  if (applyNow || pastDue) {
    const headline = plan.targetKind === 'STATION' && isFinalStop
      ? `${step.notch} — parada final`
      : plan.targetKind === 'SIGNAL' && isFinalStop
        ? `${step.notch} — parada en señal`
        : `${step.notch} — aplicar ahora`;
    return {
      headline,
      detail: isFinalStop
        ? `Objetivo a ${plan.distanceToTargetM.toFixed(0)} m · reducir a 0 ${speedUnit}`
        : `Frenada ${step.distanceM.toFixed(0)} m + ${plan.reactionMarginM.toFixed(0)} m margen${learned}`,
      urgency: pastDue ? 'critical' : 'warn',
    };
  }

  const distLabel = formatDistance(step.metersUntilActionM, speedUnit);
  return {
    headline: `${step.notch} en ~${distLabel}`,
    detail: `Objetivo a ${formatDistance(plan.distanceToTargetM, speedUnit)} · quedan ${step.applyAtRemainingM.toFixed(0)} m${learned}`,
    urgency: step.metersUntilActionM < 300 ? 'warn' : 'info',
  };
}

type PlannedBrake = ReturnType<typeof planBrakeForLimit>;

/** Planes de frenado de un tick, calculados como mucho una vez cada uno (F19). */
interface BrakePlanCache {
  limit(): PlannedBrake;
  station(): PlannedBrake;
  signal(): PlannedBrake;
}

function createBrakePlanCache(
  snapshot: TelemetrySnapshot,
  brakeCtx: SnapshotBrakeContext,
): BrakePlanCache {
  const ctx = buildSnapshotBrakeCtx(brakeCtx);
  const memo = new Map<keyof BrakePlanCache, PlannedBrake>();
  const once = (key: keyof BrakePlanCache, compute: () => PlannedBrake): PlannedBrake => {
    if (!memo.has(key)) memo.set(key, compute());
    return memo.get(key) as PlannedBrake;
  };
  return {
    limit: () => once('limit', () => planBrakeForLimit(snapshot, ctx)),
    station: () => once('station', () => planBrakeForStation(snapshot, ctx)),
    signal: () => once('signal', () => planBrakeForSignal(snapshot, ctx)),
  };
}

function resolveActiveBrakePlan(
  snapshot: TelemetrySnapshot,
  brakeCtx: SnapshotBrakeContext,
  plans: BrakePlanCache,
): {
  plan: BrakePlan | null;
  alternates: BrakePlan[];
  brakePlan?: BrakePlanStep[];
  brakeContext?: AgentBrakeContext;
} {
  const stationHorizonM = resolveStationHorizonM(snapshot, brakeCtx);

  const limit = snapshot.limits.next;
  const stationDist = snapshot.station.distanceM;

  const limitPlan =
    limit && limit.distanceM > 0 && limit.distanceM < LIMIT_PLANNING_HORIZON_M
      ? plans.limit()
      : null;

  const stationPlan =
    stationDist >= 0 && stationDist < stationHorizonM
      ? plans.station()
      : null;

  const signalDist = snapshot.signaling.distanceM;
  const signalPlan =
    signalRequiresFullStop(snapshot.signaling.aspect)
    && signalDist >= 0
    && signalDist < stationHorizonM
      ? plans.signal()
      : null;

  const wrap = (plan: BrakePlan) => ({
    plan,
    ...wrapBrakePlanPresentation(plan, snapshot.gradient),
  });

  const candidates = [limitPlan, stationPlan, signalPlan].filter(
    (plan): plan is BrakePlan => Boolean(plan?.activeStep),
  );
  if (!candidates.length) return { plan: null, alternates: [] };

  const selected = selectUrgentBrakePlan(candidates, snapshot);
  if (!selected) return { plan: null, alternates: candidates };
  const alternates = candidates.filter(p => p !== selected);
  return { ...wrap(selected), alternates };
}

function pickHeadline(
  snapshot: TelemetrySnapshot,
  horizon: ReturnType<typeof buildHorizon>,
  brakeCtx: SnapshotBrakeContext,
  plans: BrakePlanCache,
): {
  headline: string;
  detail: string;
  urgency: Urgency;
  marginM: number;
  brakePlan?: BrakePlanStep[];
  brakeContext?: AgentBrakeContext;
} {
  const stationHorizonM = resolveStationHorizonM(snapshot, brakeCtx);

  const safety = horizon.find(e => e.kind === 'SAFETY');
  if (safety) {
    return {
      headline: `${safety.label} — intervención requerida`,
      detail: 'Confirma el sistema de seguridad antes de continuar.',
      urgency: 'critical',
      marginM: 0,
    };
  }

  const signalStop = signalRequiresFullStop(snapshot.signaling.aspect)
    && snapshot.signaling.distanceM >= 0
    && snapshot.signaling.distanceM < stationHorizonM
    ? snapshot.signaling.distanceM
    : null;
  const stationStop = snapshot.station.distanceM >= 0
    && snapshot.station.distanceM < stationHorizonM
    ? snapshot.station.distanceM
    : null;

  const preferSignal = signalStop != null
    && (stationStop == null || signalStop <= stationStop);

  if (preferSignal && signalStop != null) {
    const signal = horizon.find(e => e.kind === 'SIGNAL');
    const marginM = signalStop;
    const plan = plans.signal();
    if (plan?.activeStep) {
      const action = formatBrakeAction(plan, snapshot.speedUnit, snapshot.speedMs);
      return {
        headline: `Señal ${signal?.label ?? 'DANGER'}: ${action.headline}`,
        detail: action.detail,
        urgency: action.urgency,
        marginM: plan.activeStep.metersUntilActionM || marginM,
        ...wrapBrakePlanPresentation(plan, snapshot.gradient),
      };
    }
    return {
      headline: `Señal ${signal?.label ?? 'DANGER'} — parada requerida`,
      detail: `Distancia ${formatDistance(marginM, snapshot.speedUnit)} · prepare frenada`,
      urgency: marginM < 400 ? 'warn' : 'info',
      marginM,
    };
  }

  const limit = horizon.find(e => e.kind === 'SPEED_LIMIT');
  if (limit && limit.distanceM < LIMIT_PLANNING_HORIZON_M) {
    const marginM = limit.distanceM;
    const chain = describeLimitChain(snapshot.limits, snapshot.speedUnit);
    const brakeTarget = resolveChainedLimitTarget(snapshot.limits);
    const target = brakeTarget?.speed
      ?? limit.targetSpeedDisplay
      ?? snapshot.limits.effective;
    const chainDetail = chain?.clustered && brakeTarget && brakeTarget.speed < chain.first.speed
      ? ` · cadena ${Math.round(chain.first.speed)}→${Math.round(chain.second.speed)} en +${Math.round(chain.gapM)} m`
      : '';
    const plan = plans.limit();
    if (plan?.activeStep) {
      const action = formatBrakeAction(plan, snapshot.speedUnit, snapshot.speedMs);
      return {
        ...action,
        marginM: plan.activeStep.metersUntilActionM || marginM,
        ...wrapBrakePlanPresentation(plan, snapshot.gradient),
        detail: `${action.detail}${chainDetail}`,
      };
    }
    const headlineTarget = chain?.clustered && brakeTarget && brakeTarget.speed < chain.first.speed
      ? `Reducir a ${Math.round(brakeTarget.speed)} ${snapshot.speedUnit} (cadena de límites)`
      : `Reducir a ${Math.round(target)} ${snapshot.speedUnit} en ~${formatDistance(marginM, snapshot.speedUnit)}`;
    return {
      headline: headlineTarget,
      detail: `Límite ${Math.round(snapshot.limits.effective)} → ${Math.round(target)} ${snapshot.speedUnit}${chainDetail} · gradiente ${snapshot.gradient > 0 ? '+' : ''}${(snapshot.gradient / 10).toFixed(2)}%`,
      urgency: chain?.clustered || marginM < 300 ? 'warn' : 'info',
      marginM,
    };
  }

  if (stationStop != null) {
    const marginM = stationStop;
    const plan = plans.station();
    if (plan?.activeStep) {
      const action = formatBrakeAction(plan, snapshot.speedUnit, snapshot.speedMs);
      const station = snapshot.station.nameOcr || 'estación';
      const detail = snapshot.station.eta
        ? `${action.detail} · horario ${snapshot.station.eta}`
        : action.detail;
      return {
        headline: `${station}: ${action.headline}`,
        detail,
        urgency: action.urgency,
        marginM: plan.activeStep.metersUntilActionM || marginM,
        ...wrapBrakePlanPresentation(plan, snapshot.gradient),
      };
    }
    return {
      headline: `Aproximación a ${snapshot.station.nameOcr || 'estación'}`,
      detail: snapshot.station.eta
        ? `Horario ${snapshot.station.eta} · prepare frenada de estación`
        : 'Prepare frenada de estación.',
      urgency: 'info',
      marginM,
    };
  }

  return {
    headline: 'Circulación supervisada',
    detail: `Velocidad ${formatSpeed(snapshot.speedDisplay)} ${snapshot.speedUnit} · límite actual ${Math.round(snapshot.limits.effective)}`,
    urgency: 'info',
    marginM: snapshot.limits.next?.distanceM ?? 9999,
  };
}

export function tickAgent(
  snapshot: TelemetrySnapshot,
  mode: PolicyMode = DEFAULT_MODE,
  brakeCtx: SnapshotBrakeContext = {},
): AgentTick {
  const horizon = buildHorizon(snapshot);
  const plans = createBrakePlanCache(snapshot, brakeCtx);
  const brakePresentation = resolveActiveBrakePlan(snapshot, brakeCtx, plans);
  const picked = pickHeadline(snapshot, horizon, brakeCtx, plans);
  const clusteredDetail = brakePresentation.plan
    ? formatClusteredBrakeDetail(snapshot, brakePresentation.plan)
    : null;
  const hasSafetyEvent = horizon.some(e => e.kind === 'SAFETY');
  const suggestedAction = resolveSuggestedAction(
    mode,
    brakePresentation.plan,
    brakeCtx.commandProfile,
    snapshot,
    hasSafetyEvent,
    brakePresentation.alternates,
  );

  let blockedReason: string | undefined;
  if (!snapshot.connected && mode === 'AUTO') {
    blockedReason = 'AUTO en pausa — sin telemetría TSC';
  } else if (mode === 'AUTO' && hasSafetyEvent) {
    blockedReason = 'AUTO suspendido — evento SAFETY';
  }

  return {
    t: snapshot.t,
    mode,
    headline: picked.headline,
    detail: clusteredDetail ?? picked.detail,
    urgency: picked.urgency,
    marginM: picked.marginM,
    marginS: estimateMarginS(picked.marginM, snapshot.speedMs),
    horizon,
    brakePlan: brakePresentation.brakePlan ?? picked.brakePlan,
    brakeContext: brakePresentation.brakeContext ?? picked.brakeContext,
    suggestedAction,
    blockedReason,
  };
}
