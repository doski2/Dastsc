export type {
  ActiveBrakeEvent,
  BrakeEventPayload,
  BrakeLearningContext,
  BrakeLearningInput,
  BrakeLearningRefs,
  BrakeLearningTickResult,
  BrakeSample,
} from '@nexus/agent';
export {
  brakeLearningContext,
  brakeLearningInput,
  buildBrakeEventPayload,
  tickBrakeLearning,
} from '@nexus/agent';
export { brakeApiUrl, profileId, toCommandProfile, type TrainProfileFields } from './profileBrake';

import type { ActiveBrakeEvent, BrakeEventPayload, BrakeLearningContext } from '@nexus/agent';
import { buildBrakeEventPayload as buildPayload } from '@nexus/agent';
import { brakeApiUrl, profileId, type TrainProfileFields } from './profileBrake';

export type LearningProfile = TrainProfileFields | null | undefined;

export function buildBrakeEventPayloadForProfile(
  event: ActiveBrakeEvent,
  endSpeed: number,
  profile: LearningProfile,
  context: BrakeLearningContext,
): BrakeEventPayload | null {
  return buildPayload(event, endSpeed, profileId(profile), context);
}

export async function postBrakeEvent(payload: BrakeEventPayload): Promise<boolean> {
  try {
    const res = await fetch(brakeApiUrl('/api/brake/event'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    return res.ok && !!data.ok;
  } catch {
    return false;
  }
}
