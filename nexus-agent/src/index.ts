export { buildHorizon } from './horizon';
export { tickAgent } from './tick';
export {
  buildBrakeCommand,
  isBrakeApplied,
  isBrakeReleased,
  resetSpeedLimitCoastLatch,
  resolveCombinedControlName,
  resolveSuggestedAction,
  usesSplitBrakeLayout,
} from './command/commandBus';
export {
  AUTO_APPLY_RETRY_MS,
  AUTO_RELEASE_RETRY_MS,
  shouldDispatchAutoCommand,
  type AutoCommandDispatchState,
} from './command/autoCommandDispatch';
export {
  estimateBrakeNotchForLearning,
  estimateBrakeNotchFromCombined,
  estimateBrakeNotchFromPosition,
  isBrakeEngagedForLearning,
} from './brake/brakeLearning';
export {
  brakeLearningContext,
  brakeLearningInput,
  buildBrakeEventPayload,
  tickBrakeLearning,
  type ActiveBrakeEvent,
  type BrakeEventPayload,
  type BrakeLearningContext,
  type BrakeLearningInput,
  type BrakeLearningRefs,
  type BrakeLearningTickResult,
  type BrakeSample,
} from './brake/brakeLearningSession';
export {
  resolveLearnedEntry,
  speedBandFromMs,
  SPEED_BAND_HIGH_MS,
  SPEED_BAND_MED_MS,
} from './brake/brakeStats';
export {
  planBrake,
  planBrakeForLimit,
  planBrakeForSignal,
  planBrakeForStation,
  toKernelBrakeSteps,
  toAgentBrakeContext,
} from './brake/planBrake';
export {
  APPLY_NOW_MARGIN_M,
  DEFAULT_MAX_BRAKE_DECEL,
  PLANNING_DECEL_AVG_WEIGHT,
  gravityAcceleration,
} from './brake/physics';
export {
  planningDecelFromStats,
  reactionMarginM,
} from './brake/planBrake';
export type {
  AgentConfig,
  AgentBrakeConfig,
  AgentStationConfig,
  BrakePlan,
  BrakePlanProfile,
  BrakePlanStepDetail,
  BrakeStatsBandEntry,
  BrakeStatsByNotch,
  BrakeStatsEntry,
  CommandProfile,
  PlanBrakeInput,
  SnapshotBrakeContext,
  SpeedBand,
} from './brake/types';
export { resolveAgentConfig } from './brake/agentConfig';
