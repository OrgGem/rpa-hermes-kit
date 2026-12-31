/**
 * Whether a recorded process is still alive: a pid is reused, so a record names
 * the pid and its creation time. Process facts are injected, so the same rule
 * serves this machine's repair lock and the scripts that read a remote one.
 */

/** A claim naming OUR pid is ours only within this creation-time slack (rounding to 3 dp). */
export const OWN_CT_EPSILON_S = 0.005

/** |recorded - actual| creation-time slack for any other pid, in seconds. */
export const CREATE_TIME_TOLERANCE_S = 2.0

/** Ceiling for an identity whose creation time is unknown (v1 marker, or unreadable). */
export const V1_MAX_AGE_S = 1200

/**
 * State of one (pid, recorded ct) identity:
 * - `ours`: our own pid at our exact incarnation (5 ms);
 * - `match`: another live pid whose creation time matches within 2 s;
 * - `unknown`: another live pid with no ct to compare (v1 or unreadable), inside the v1 ceiling;
 * - `dead`: gone, zombie, pid 0, reused pid, past the ceiling, or a previous incarnation of us.
 */
export type IdentityState = 'ours' | 'match' | 'unknown' | 'dead'

/** {@link JudgeEnv} whose process facts answer synchronously. */
export interface SyncJudgeEnv {
  ourPid: number
  ourCt: () => number | null
  isAlive: (pid: number) => boolean
  createTime: (pid: number) => number | null
  nowS: number
}

/**
 * The identity rule itself, the one copy every Desktop reader runs: the
 * async judge resolves the facts first, the module-init repair lock reads
 * them synchronously. `startedAt` anchors the v1 ceiling.
 */
export function identityStateSync(
  pid: number,
  recordedCt: number | null,
  startedAt: number,
  env: SyncJudgeEnv
): IdentityState {
  if (pid === 0) {
    return 'dead'
  }

  if (pid === env.ourPid) {
    // A7 rule 4: our pid is ours only at our exact incarnation; a no-ct claim
    // naming our pid is a previous incarnation, never live.
    const ourCt = env.ourCt()

    return recordedCt !== null && ourCt !== null && Math.abs(recordedCt - ourCt) <= OWN_CT_EPSILON_S ? 'ours' : 'dead'
  }

  if (!env.isAlive(pid)) {
    return 'dead'
  }

  const actual = recordedCt === null ? null : env.createTime(pid)

  if (recordedCt === null || actual === null) {
    return env.nowS - startedAt <= V1_MAX_AGE_S ? 'unknown' : 'dead'
  }

  return Math.abs(recordedCt - actual) <= CREATE_TIME_TOLERANCE_S ? 'match' : 'dead'
}

export function isLiveIdentity(state: IdentityState | null): boolean {
  return state === 'ours' || state === 'match' || state === 'unknown'
}
