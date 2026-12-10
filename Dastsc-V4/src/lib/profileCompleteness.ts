export type ProfileCompletenessLevel = 'gold' | 'inherited' | 'stub' | 'broken';

export interface ProfileCompleteness {
  level: ProfileCompletenessLevel;
  score: number;
  warnings: string[];
  picked_id: string;
  extends: string | null;
  calibrated: boolean;
  brake_samples: number;
}

const MIN_CALIBRATED_SAMPLES = 9;

function totalBrakeSamples(byNotch: Record<string, { samples?: number }> | undefined): number {
  if (!byNotch) return 0;
  return Object.values(byNotch).reduce((sum, entry) => sum + (entry.samples ?? 0), 0);
}

function scoreLevel(
  level: ProfileCompletenessLevel,
  calibrated: boolean,
): number {
  if (level === 'broken') return 10;
  if (level === 'gold') return calibrated ? 98 : 92;
  if (level === 'inherited') return calibrated ? 88 : 76;
  return calibrated ? 45 : 30;
}

/** Usa runtime.profile_completeness del backend; no recalcula nivel en cliente. */
export function deriveProfileCompleteness(
  profile: {
    id?: string;
    runtime?: { profile_completeness?: ProfileCompleteness };
  } | null | undefined,
  brakeStatsByNotch?: Record<string, { samples?: number }>,
): ProfileCompleteness | null {
  if (!profile?.id) return null;

  const backend = profile.runtime?.profile_completeness;
  if (!backend) return null;

  const samples = totalBrakeSamples(brakeStatsByNotch);
  if (samples > 0 && samples !== backend.brake_samples) {
    const calibrated = samples >= MIN_CALIBRATED_SAMPLES;
    return {
      ...backend,
      brake_samples: samples,
      calibrated,
      score: scoreLevel(backend.level, calibrated),
    };
  }
  return backend;
}

export function completenessLabel(level: ProfileCompletenessLevel): string {
  switch (level) {
    case 'gold':
      return 'Completo';
    case 'inherited':
      return 'Heredado';
    case 'stub':
      return 'Stub';
    case 'broken':
      return 'Roto';
  }
}

export function completenessTone(level: ProfileCompletenessLevel): {
  badge: string;
  border: string;
  text: string;
} {
  switch (level) {
    case 'gold':
      return {
        badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
        border: 'border-emerald-500/25 bg-emerald-500/5',
        text: 'text-emerald-200/90',
      };
    case 'inherited':
      return {
        badge: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
        border: 'border-cyan-500/25 bg-cyan-500/5',
        text: 'text-cyan-200/90',
      };
    case 'stub':
      return {
        badge: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
        border: 'border-amber-500/25 bg-amber-500/5',
        text: 'text-amber-200/90',
      };
    case 'broken':
      return {
        badge: 'bg-red-500/15 text-red-300 border-red-500/30',
        border: 'border-red-500/25 bg-red-500/5',
        text: 'text-red-200/90',
      };
  }
}

export function shouldShowCompletenessAlert(
  completeness: ProfileCompleteness | null,
): boolean {
  if (!completeness) return false;
  return completeness.level === 'stub' || completeness.level === 'broken';
}
