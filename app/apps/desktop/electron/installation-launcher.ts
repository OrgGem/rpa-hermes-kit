import { execFile, type ExecFileOptions, spawnSync, type SpawnSyncOptions, type SpawnSyncReturns } from 'node:child_process'
import { existsSync, realpathSync, statSync } from 'node:fs'
import os from 'node:os'
import path from 'node:path'

import { resolveProbeTimeoutMs } from './backend-probes'
import { platformDefaultHermesHome } from './data-paths'

/** Historical layouts still matter when uninstalling or migrating a source install. */
export function resolveVenvDir(updateRoot: string): string {
  for (const name of ['venv', '.venv']) {
    const candidate: string = path.join(updateRoot, name)

    try {
      if (statSync(candidate).isDirectory()) {
        return candidate
      }
    } catch {
      // Try the other supported layout, then retain the legacy diagnostic path.
    }
  }

  return path.join(updateRoot, 'venv')
}

function stagedFileExists(candidate: string): boolean {
  try {
    return statSync(candidate).isFile()
  } catch {
    return false
  }
}

export interface InstallationLauncherIdentity {
  launcher: string | null
  /** A historical launcher whose identity `--version` timed out: unknown, not absent (#79087). */
  timedOut: string | null
}

/** resolveInstallationLauncher, keeping "a candidate did not answer in time" visible. */
export function resolveInstallationLauncherIdentity(
  updateRoot: string,
  isWindows: boolean = process.platform === 'win32',
  hermesHome: string = process.env.HERMES_HOME ?? ''
): InstallationLauncherIdentity {
  const staged: string | null = stagedInstallationLauncher(updateRoot, isWindows)

  if (staged) {
    return { launcher: staged, timedOut: null }
  }

  const realRoot: string | null = realpathOrNull(updateRoot)
  let timedOut: string | null = null

  for (const candidate of realRoot ? historicalLauncherCandidates(updateRoot, isWindows, hermesHome) : []) {
    const probe: LauncherDirectoryProbe = probeLauncherInstallDirectory(candidate, updateRoot)

    if (probe.root === realRoot) {
      return { launcher: candidate, timedOut: null }
    }

    timedOut ??= probe.timedOut ? candidate : null
  }

  return { launcher: legacyInstallationLauncher(updateRoot, isWindows), timedOut }
}

/**
 * resolveInstallationLauncher for callers on Electron's main thread that run
 * repeatedly (the About/version refresh): the historical user-bin rung proves
 * identity with the launcher's own `--version`, which may take seconds, so it
 * runs asynchronously here and never stalls the event loop.
 */
export async function resolveInstallationLauncherAsync(
  updateRoot: string,
  isWindows: boolean = process.platform === 'win32',
  hermesHome: string = process.env.HERMES_HOME ?? ''
): Promise<string | null> {
  const staged: string | null = stagedInstallationLauncher(updateRoot, isWindows)

  if (staged) {
    return staged
  }

  const realRoot: string | null = realpathOrNull(updateRoot)

  for (const candidate of realRoot ? historicalLauncherCandidates(updateRoot, isWindows, hermesHome) : []) {
    if ((await launcherInstallDirectoryAsync(candidate, updateRoot)) === realRoot) {
      return candidate
    }
  }

  return legacyInstallationLauncher(updateRoot, isWindows)
}

function stagedInstallationLauncher(updateRoot: string, isWindows: boolean): string | null {
  const names: string[] = isWindows ? ['hermes.exe', 'hermes.cmd'] : ['hermes']

  return names.map(name => path.join(updateRoot, '.hermes', 'bin', name)).find(stagedFileExists) ?? null
}

// Earlier PM installers published only to user-bin. Trust that historical
// launcher only after its existing version surface proves exact source identity.
function historicalLauncherCandidates(updateRoot: string, isWindows: boolean, hermesHome: string): string[] {
  if (!stagedFileExists(path.join(updateRoot, 'hermes_cli', '_launchers.py'))) {
    return []
  }

  return userBinLaunchers(isWindows, hermesHome, isWindows ? [path.join(path.dirname(updateRoot), 'bin')] : [])
}

// An old shim is a migration rung, never a damaged PM install fallback.
function legacyInstallationLauncher(updateRoot: string, isWindows: boolean): string | null {
  if (existsSync(path.join(updateRoot, 'pm'))) {
    return null
  }

  const legacy: string = path.join(updateRoot, 'venv', isWindows ? 'Scripts' : 'bin', isWindows ? 'hermes.exe' : 'hermes')

  return stagedFileExists(legacy) ? legacy : null
}

function realpathOrNull(target: string): string | null {
  try {
    return realpathSync(target)
  } catch {
    return null
  }
}

// cmd.exe re-parses its command line, so a launcher path carrying any of
// these would change the command instead of naming a file.
const CMD_UNSAFE_PATH: RegExp = /["%&|<>^\r\n]/

/** Published user-bin launchers, at fixed locations: a GUI launch's PATH may omit them. */
function userBinLaunchers(isWindows: boolean, hermesHome: string, extraDirs: string[] = []): string[] {
  const names: string[] = isWindows ? ['hermes.exe', 'hermes.cmd'] : ['hermes']
  const defaultHome: string = platformDefaultHermesHome(os.homedir(), process.env, isWindows ? 'win32' : 'linux')

  const dirs: string[] = isWindows
    ? [path.join(hermesHome || defaultHome, 'bin'), path.join(defaultHome, 'bin'), ...extraDirs]
    : [path.join(os.homedir(), '.local', 'bin'), path.join(hermesHome || defaultHome, 'bin'), ...extraDirs]

  return [...new Set(dirs)]
    .flatMap((dir: string): string[] => names.map((name: string): string => path.join(dir, name)))
    .filter(stagedFileExists)
}

/**
 * A source install outside the canonical root (install.sh --dir, a
 * setup-hermes.sh clone) is reachable only through the user-bin launcher it
 * published. Return the install directory that launcher reports, when it is a
 * Hermes source tree; the caller still resolves and probes it by root.
 */
export function userLauncherInstallRoot(
  isWindows: boolean = process.platform === 'win32',
  hermesHome: string = process.env.HERMES_HOME ?? ''
): { launcher: string; root: string } | null {
  return discoverUserLauncherInstall(isWindows, hermesHome).found
}

export interface UserLauncherDiscovery {
  found: { launcher: string; root: string } | null
  /** A published launcher whose `--version` timed out: its install is unknown, not absent (#79087). */
  timedOut: string | null
}

/** userLauncherInstallRoot, keeping "a launcher exists but did not answer in time" visible. */
export function discoverUserLauncherInstall(
  isWindows: boolean = process.platform === 'win32',
  hermesHome: string = process.env.HERMES_HOME ?? ''
): UserLauncherDiscovery {
  let timedOut: string | null = null

  for (const launcher of userBinLaunchers(isWindows, hermesHome)) {
    const probe: LauncherDirectoryProbe = probeLauncherInstallDirectory(launcher)

    if (probe.root && existsSync(path.join(probe.root, 'hermes_cli', 'main.py'))) {
      return { found: { launcher, root: probe.root }, timedOut: null }
    }

    timedOut ??= probe.timedOut ? launcher : null
  }

  return { found: null, timedOut }
}

export function launcherTargetsInstallation(launcher: string, root: string): boolean {
  try {
    const reported: string | null = launcherInstallDirectory(launcher, root)

    return reported !== null && reported === realpathSync(root)
  } catch {
    return false
  }
}

// A launcher's install directory cannot move while this process lives, and the
// backend resolver runs once per surface (startup, TUI resume, pool backends, and
// every tick of reensureDuringRestart), so the HERMES_DESKTOP_HERMES rung memoizes
// each launcher's root. The probe is async: `--version` may take seconds (it also
// runs the passive update check) and must never stall Electron's main thread.
// Concurrent resolves share one in-flight probe. A miss (no `Install directory:`
// line, a timeout, a launcher mid-replacement) is cached only briefly, so it is
// neither permanent nor re-spawned on every resolve.
export const LAUNCHER_ROOT_MISS_TTL_MS = 60_000
const launcherInstallRoots = new Map<string, Promise<string | undefined>>()
const launcherRootMisses = new Map<string, number>()

/** The root a launcher reports, memoized: ticketRuntimeFor() mints gateway
 *  tickets from a command backend only when it names its installation root. */
export function launcherInstallRoot(launcher: string): Promise<string | undefined> {
  const missedAt = launcherRootMisses.get(launcher)

  if (missedAt !== undefined && Date.now() - missedAt < LAUNCHER_ROOT_MISS_TTL_MS) {
    return Promise.resolve(undefined)
  }

  const cached = launcherInstallRoots.get(launcher)

  if (cached) {return cached}

  const flight = launcherInstallDirectoryAsync(launcher).then(root => {
    if (root === null) {
      launcherInstallRoots.delete(launcher)
      launcherRootMisses.set(launcher, Date.now())

      return undefined
    }

    launcherRootMisses.delete(launcher)

    return root
  })

  launcherInstallRoots.set(launcher, flight)

  return flight
}

interface LauncherVersionProbe { command: string; args: string[]; options: SpawnSyncOptions }

// Node refuses to exec a .cmd directly (CVE-2024-27980), and `shell:true`
// would hand an interpolated path to cmd.exe wholesale. Invoke cmd.exe
// explicitly instead: a fixed argv, the path quoted verbatim and screened
// for cmd metacharacters, and nothing else for the shell to interpret.
function launcherVersionProbe(launcher: string, root?: string): LauncherVersionProbe | null {
  const viaCmd: boolean = process.platform === 'win32' && /\.cmd$/i.test(launcher)

  if (viaCmd && CMD_UNSAFE_PATH.test(launcher)) {
    return null
  }

  return {
    command: viaCmd ? (process.env.ComSpec ?? 'cmd.exe') : launcher,
    args: viaCmd ? ['/d', '/s', '/c', `""${launcher}" --version"`] : ['--version'],
    options: {
      cwd: root,
      // Same knob as the usability probe: a stalled machine must not be able to
      // time out ticket minting while the runtime probe still succeeds.
      timeout: resolveProbeTimeoutMs(),
      windowsHide: true,
      windowsVerbatimArguments: viaCmd,
      env: root ? { ...process.env, HERMES_INSTALL_ROOT: root } : process.env
    }
  }
}

function reportedInstallDirectory(stdout: string): string | null {
  const reported: string | undefined = /^Install directory: (.+)$/m.exec(stdout)?.[1]?.trim()

  return reported ? realpathSync(reported) : null
}

interface LauncherDirectoryProbe {
  root: string | null
  timedOut: boolean
}

function probeLauncherInstallDirectory(launcher: string, root?: string): LauncherDirectoryProbe {
  try {
    const probe: LauncherVersionProbe | null = launcherVersionProbe(launcher, root)

    if (!probe) {return { root: null, timedOut: false }}
    const result: SpawnSyncReturns<string> = spawnSync(probe.command, probe.args, { ...probe.options, encoding: 'utf8' })
    const timedOut: boolean = (result.error as NodeJS.ErrnoException | undefined)?.code === 'ETIMEDOUT'

    return { root: result.error || result.status !== 0 ? null : reportedInstallDirectory(result.stdout), timedOut }
  } catch {
    return { root: null, timedOut: false }
  }
}

/** The real install directory a launcher's `--version` reports, or null. */
export function launcherInstallDirectory(launcher: string, root?: string): string | null {
  return probeLauncherInstallDirectory(launcher, root).root
}

/** launcherInstallDirectory without blocking the caller's event loop. */
function launcherInstallDirectoryAsync(launcher: string, root?: string): Promise<string | null> {
  const probe: LauncherVersionProbe | null = launcherVersionProbe(launcher, root)

  if (!probe) {return Promise.resolve(null)}

  return new Promise(resolve => {
    try {
      execFile(probe.command, probe.args, { ...probe.options, encoding: 'utf8' } as ExecFileOptions, (error, stdout) => {
        try {
          resolve(error ? null : reportedInstallDirectory(String(stdout)))
        } catch {
          resolve(null)
        }
      })
    } catch {
      resolve(null)
    }
  })
}

/**
 * Electron/Chromium internal switches that must NOT be replayed on re-exec:
 * runtime artifacts of THIS launch, not user intent (#45205). `--no-sandbox` is deliberately kept — it is
 * the user's sandbox opt-out and the signal that makes a relaunch safe when
 * chrome-sandbox isn't setuid.
 */
export const INTERNAL_ARG_PREFIXES = [
  '--type=',
  '--user-data-dir=',
  '--enable-features=',
  '--disable-features=',
  '--field-trial-handle=',
  '--enable-logging',
  '--log-file=',
  '--disable-gpu-sandbox',
  '--lang=',
  '--inspect',
  '--remote-debugging-port='
]

/** Filter Electron internals from process.argv.slice(1) so the relaunched
 * app replays only user/launcher intent (deep links, app flags). */
export function collectRelaunchArgs(argv: unknown): string[] {
  if (!Array.isArray(argv)) {
    return []
  }

  return argv.filter((arg): arg is string => {
    if (typeof arg !== 'string' || arg.length === 0) {
      return false
    }

    return !INTERNAL_ARG_PREFIXES.some(prefix =>
      prefix.endsWith('=') ? arg.startsWith(prefix) : arg === prefix || arg.startsWith(prefix + '=')
    )
  })
}
