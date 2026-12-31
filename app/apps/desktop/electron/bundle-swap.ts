/**
 * Is the app bundle on disk still the one this process loaded?
 *
 * Compares the install stamp read at boot with the one on disk now. A different
 * commit, or a different builtAt at the same commit, means a plain relaunch
 * loads a newer build. A missing stamp on either side (dev runs) or a fallback
 * all-zero commit reports "not swapped".
 */

import { isFallbackCommit } from './bundle-skew'

export interface BundleSwapStamp {
  /** write-build-stamp.mjs build timestamp — differs on every rebuild. */
  builtAt: null | string
  commit: string | null
  /** write-build-stamp.mjs source tag — 'fallback' means the commit is fake. */
  source?: null | string
}

/** True only on positive proof that the bundle on disk is not the running one. */
export function detectBundleSwap(running: BundleSwapStamp | null, onDisk: BundleSwapStamp | null): boolean {
  if (!running?.commit || !onDisk?.commit) {
    return false
  }

  if (running.source === 'fallback' || isFallbackCommit(running.commit)) {
    return false
  }

  if (onDisk.source === 'fallback' || isFallbackCommit(onDisk.commit)) {
    return false
  }

  if (running.commit !== onDisk.commit) {
    return true
  }

  return running.builtAt !== onDisk.builtAt
}
