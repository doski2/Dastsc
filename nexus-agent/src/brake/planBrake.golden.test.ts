import { describe, expect, it } from 'vitest';
import fixtures from './planBrake.goldenFixtures.json';
import { planBrake } from './planBrake';
import type { BrakePlanProfile, BrakePlanStepDetail } from './types';

const CLASS323_PROFILE: BrakePlanProfile = {
  physics_config: {
    max_braking_decel: 1.1,
    brake_fill_time_s: 5,
  },
  specs: {
    notches_throttle_brake: [
      { value: -1.0, label: 'EMG' },
      { value: -0.75, label: 'B3' },
      { value: -0.5, label: 'B2' },
      { value: -0.25, label: 'B1' },
      { value: 0.0, label: 'OFF' },
      { value: 0.25, label: 'P1' },
    ],
  },
};

const MPH_TO_MS = 0.44704;

function assertStepsMatchGolden(
  golden: { notch: string; distNeeded: number; distStart: number }[],
  v4Steps: BrakePlanStepDetail[],
  toleranceM = 0.5,
): void {
  expect(v4Steps.length).toBe(golden.length);
  for (let i = 0; i < golden.length; i++) {
    expect(v4Steps[i].notch).toBe(golden[i].notch);
    expect(v4Steps[i].distanceM).toBeCloseTo(golden[i].distNeeded, toleranceM);
    expect(v4Steps[i].distStart).toBeCloseTo(golden[i].distStart, toleranceM);
  }
}

describe('planBrake golden regression (frozen V3 reference)', () => {
  it('station stop — flat, Class 323', () => {
    const v4 = planBrake(
      {
        speedMs: 29.9,
        distanceToTargetM: 900,
        targetSpeedMs: 0,
        massT: 180,
        lengthM: 120,
        gradientPermille: 2,
        consistType: 1,
        profile: CLASS323_PROFILE,
      },
      'STATION',
    );

    expect(v4).not.toBeNull();
    assertStepsMatchGolden(fixtures.stationFlat, v4!.steps);
  });

  it('speed limit reduction — uphill gradient', () => {
    const v4 = planBrake(
      {
        speedMs: 29.9,
        distanceToTargetM: 650,
        targetSpeedMs: 40 * MPH_TO_MS,
        massT: 180,
        lengthM: 120,
        gradientPermille: 8,
        consistType: 1,
        profile: CLASS323_PROFILE,
      },
      'SPEED_LIMIT',
    );

    expect(v4).not.toBeNull();
    assertStepsMatchGolden(fixtures.limitUphill, v4!.steps);
  });

  it('learned decel per notch matches frozen reference', () => {
    const stats = {
      B2: { avg_decel: 0.68, samples: 4 },
      B3: { avg_decel: 0.95, samples: 6 },
    };
    const v4 = planBrake(
      {
        speedMs: 29.9,
        distanceToTargetM: 1100,
        targetSpeedMs: 0,
        massT: 180,
        lengthM: 120,
        gradientPermille: 2,
        consistType: 1,
        profile: CLASS323_PROFILE,
        brakeStats: stats,
      },
      'STATION',
    );

    expect(v4).not.toBeNull();
    assertStepsMatchGolden(fixtures.stationLearned, v4!.steps);
    expect(v4!.steps.find(s => s.notch === 'B2')?.usingLearned).toBe(true);
  });

  it('downhill requires longer distances than uphill', () => {
    const uphill = planBrake(
      {
        speedMs: 29.9,
        distanceToTargetM: 1000,
        targetSpeedMs: 0,
        massT: 180,
        lengthM: 120,
        gradientPermille: 10,
        consistType: 1,
        profile: CLASS323_PROFILE,
      },
      'STATION',
    );
    const downhill = planBrake(
      {
        speedMs: 29.9,
        distanceToTargetM: 1000,
        targetSpeedMs: 0,
        massT: 180,
        lengthM: 120,
        gradientPermille: -10,
        consistType: 1,
        profile: CLASS323_PROFILE,
      },
      'STATION',
    );

    const b2Up = uphill!.steps.find(s => s.notch === 'B2')!;
    const b2Down = downhill!.steps.find(s => s.notch === 'B2')!;
    expect(b2Down.distanceM).toBeGreaterThan(b2Up.distanceM);
    expect(b2Up.distanceM).toBeCloseTo(fixtures.uphillB2DistNeeded, 0.5);
    expect(b2Down.distanceM).toBeCloseTo(fixtures.downhillB2DistNeeded, 0.5);
  });
});
