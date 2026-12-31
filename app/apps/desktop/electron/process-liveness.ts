/**
 * Is a process still the one that wrote a record? A pid is reused, so a record
 * names a pid and that process's creation time; both must match.
 * The rule itself lives in `process-identity.ts`, shared with the scripts
 * that read a remote machine's marker.
 */

import fs from 'fs'
import { execFileSync } from 'node:child_process'

import { identityStateSync, isLiveIdentity } from './process-identity'

/** .NET ticks (100 ns since 0001-01-01) at the unix epoch. */
const DOTNET_UNIX_EPOCH_TICKS = 621_355_968_000_000_000

// True only if a host process with this pid is currently alive. Signal 0 does
// not deliver a signal — it just probes existence/permission. ESRCH => dead;
// EPERM => alive but owned by another user (still "alive" for our purposes).
// NOT zombie-aware on its own; see `posixProcessState`.
export function isPidAlive(pid: number, kill: typeof process.kill = process.kill.bind(process)) {
  if (!Number.isInteger(pid) || pid <= 0) {
    return false
  }

  try {
    kill(pid, 0)

    return true
  } catch (err: any) {
    return Boolean(err && err.code === 'EPERM')
  }
}

/**
 * Single-letter process state (`ps` style) for a kill(0)-alive pid, or null
 * when it cannot be determined. A ZOMBIE answers signal 0 like a live process
 * (#77259, #120635, #125932). Failures return null (fail-open to alive).
 */
export function posixProcessState(pid: number): string | null {
  if (process.platform === 'linux') {
    try {
      const stat = fs.readFileSync(`/proc/${pid}/stat`, 'utf8')
      const commEnd = stat.lastIndexOf(')')
      const state = commEnd >= 0 ? stat.slice(commEnd + 2, commEnd + 3) : ''

      return state || null
    } catch {
      return null
    }
  }

  if (process.platform === 'darwin') {
    try {
      const out = execFileSync('ps', ['-o', 'stat=', '-p', String(pid)], {
        encoding: 'utf8',
        timeout: 5000
      })

      return out.trim().charAt(0) || null
    } catch {
      return null
    }
  }

  return null
}

function isZombieState(state: string | null | undefined): boolean {
  return Boolean(state && state.toUpperCase().startsWith('Z'))
}

let linuxClockTicks: number | null = null

function linuxCreateTime(pid: number): number | null {
  try {
    const stat = fs.readFileSync(`/proc/${pid}/stat`, 'utf8')

    const fields = stat
      .slice(stat.lastIndexOf(')') + 1)
      .trim()
      .split(/\s+/)

    // Field 22 of /proc/<pid>/stat (starttime, clock ticks since boot) is index
    // 19 once pid and comm are stripped.
    const ticks = Number(fields[19])
    const btime = Number(/^btime\s+(\d+)/m.exec(fs.readFileSync('/proc/stat', 'utf8'))?.[1])

    if (!Number.isFinite(ticks) || !Number.isFinite(btime)) {
      return null
    }

    if (linuxClockTicks === null) {
      try {
        linuxClockTicks =
          Number(execFileSync('getconf', ['CLK_TCK'], { encoding: 'utf8', timeout: 2000 }).trim()) || 100
      } catch {
        linuxClockTicks = 100
      }
    }

    return btime + ticks / linuxClockTicks
  } catch {
    return null
  }
}

/**
 * `ps -o lstart=` creation time (the macOS source; procps prints the same).
 * Printed in UTC and parsed as UTC (A1): local time is ambiguous for an hour
 * at every DST fall-back and can put a live owner 3600 s off its record.
 */
export function psCreateTime(pid: number): number | null {
  try {
    return parsePsLstart(execFileSync('ps', psLstartArgs(pid), { encoding: 'utf8', env: psLstartEnv(), timeout: 5000 }))
  } catch {
    return null
  }
}

function psLstartArgs(pid: number): string[] {
  return ['-o', 'lstart=', '-p', String(pid)]
}

function psLstartEnv(): NodeJS.ProcessEnv {
  return { ...process.env, LC_ALL: 'C', LANG: 'C', TZ: 'UTC0' }
}

function parsePsLstart(stdout: string | null): number | null {
  const out = String(stdout ?? '').trim()
  const ms = out ? Date.parse(`${out.replace(/\s+/g, ' ')} GMT`) : NaN

  return Number.isFinite(ms) ? ms / 1000 : null
}

/**
 * Windows creation time through CIM (A1): `Win32_Process.CreationDate` is read
 * with limited query rights, so it answers for SYSTEM, elevated and other-user
 * processes where `Get-Process .StartTime` is access-denied.
 */
function windowsCreateTimeCommand(pid: number): string[] {
  return [
    '-NoProfile',
    '-NonInteractive',
    '-Command',
    `(Get-CimInstance Win32_Process -Filter 'ProcessId=${pid}' -ErrorAction Stop).CreationDate.ToUniversalTime().Ticks`
  ]
}

function dotnetTicksToUnix(stdout: unknown): number | null {
  const ticks = Number(String(stdout ?? '').trim())

  return Number.isFinite(ticks) && ticks > 0 ? (ticks - DOTNET_UNIX_EPOCH_TICKS) / 1e7 : null
}

function ownCreateTime(): number | null {
  const ms = (process as { getCreationTime?: () => number | null }).getCreationTime?.()

  return typeof ms === 'number' && Number.isFinite(ms) && ms > 0 ? ms / 1000 : null
}

/**
 * Synchronous variant for module-init callers (desktop-installation's repair
 * lock). On Windows a foreign pid costs one blocking powershell spawn, so only
 * use it on a rare path.
 */
export function processCreateTimeSync(pid: number): number | null {
  if (!isPidAlive(pid)) {
    return null
  }

  if (process.platform === 'linux') {
    return linuxCreateTime(pid)
  }

  if (process.platform === 'darwin') {
    return psCreateTime(pid)
  }

  if (process.platform !== 'win32') {
    return null
  }

  // Electron's own GetProcessTimes; plain Node (tests, tooling) has no
  // getCreationTime and falls through to CIM like any other pid.
  const own = pid === process.pid ? ownCreateTime() : null

  if (own !== null) {
    return own
  }

  try {
    return dotnetTicksToUnix(
      execFileSync('powershell.exe', windowsCreateTimeCommand(pid), {
        encoding: 'utf8',
        timeout: 15_000,
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'ignore']
      })
    )
  } catch {
    return null
  }
}

/** This process's creation time without a spawn when Electron can tell it (plain Node probes). */
export function ownCreateTimeSync(): number | null {
  return ownCreateTime() ?? processCreateTimeSync(process.pid)
}

/**
 * The judge's identity rule (A7 rule 4) for a lock holder, synchronously, for
 * the module-init repair lock: our own pid is live only at this exact
 * incarnation, and an identity with no comparable creation time is live only
 * within the v1 ceiling counted from `writtenAtS` (the lock's mtime).
 * `createTime` lets a polling caller probe each holder once per wait.
 */
export function lockHolderIsLiveSync(
  pid: number,
  recordedCt: number | null,
  writtenAtS: number,
  createTime: (pid: number) => number | null = processCreateTimeSync
): boolean {
  return isLiveIdentity(
    identityStateSync(pid, recordedCt, writtenAtS, {
      ourPid: process.pid,
      ourCt: ownCreateTimeSync,
      isAlive: candidate => isPidAlive(candidate) && !isZombieState(posixProcessState(candidate)),
      createTime,
      nowS: Date.now() / 1000
    })
  )
}

export function formatCreateTime(seconds: number): string {
  return seconds.toFixed(3)
}
