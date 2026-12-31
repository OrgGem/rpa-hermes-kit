/**
 * Fail-closed saved-state compatibility (D7b) gate for Desktop bundle activation (HACORE-893).
 *
 * Runs a candidate `hermes update --check-state-compat` binary (or inspects the statically
 * parsed `state_compat.py` + `_schema_ddl.py` inside a staged AppImage or macOS update ZIP via
 * `hermes_cli.update_state_compat.check_state_compat_for_tree`) and strictly validates the
 * `schema: 1` JSON report. Any transport failure, timeout, signal, non-zero exit, invalid JSON,
 * trailing garbage, unknown schema, or non-compatible profile fails closed.
 */
import { type ChildProcess, execFile, spawn } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

import { INSTALL_STAMP, type InstallStamp } from './install-stamp'
import { bundledPayload, type PayloadInfo, payloadPythonPath } from './payload-backend'
import { mountFreeEnv } from './relaunch-target'
import { explainUpdateStop, type UpdateStopExplanation } from './update-stop-remedy'

export const STATE_COMPAT_BLOCKED_EXIT = 4
export const DEFAULT_STATE_COMPAT_TIMEOUT_MS = 15_000
// A new build does not open until this answers, so a slow computer must not read as a refusal.
const ACTIVATION_STATE_COMPAT_TIMEOUT_MS = 5 * 60_000
const DEFAULT_MAX_STDOUT_BYTES = 1024 * 1024
const MAX_STDERR_BYTES = 8 * 1024
const MAX_SNIPPET_CHARS = 240
const KILL_GRACE_MS = 2_000
const TASKKILL_TIMEOUT_MS = 5_000

// Strip ANSI escapes without a literal control character in the regex (lint-friendly).
const ANSI_ESCAPE = new RegExp(`${String.fromCharCode(0x1b)}\\[[0-9;]*[A-Za-z]`, 'g')
const BEARER_SECRET = /\bBearer\s+\S+/gi
const ENV_ASSIGNMENT_SECRET = /\b([A-Za-z_][A-Za-z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Za-z0-9_]*)=[^\s'"]+/gi
const OPENAI_KEY_PREFIX = /\bsk-[A-Za-z0-9_-]{8,}/g

const INCOMPATIBLE_STATUSES = new Set(['incompatible_downgrade', 'incompatible_upgrade'])
const VALID_COMPAT_TARGET_STATES = new Set(['ok', 'pre_state_compat'])

const RUNNING_COMPAT_PYTHON =
  'from hermes_cli.update_state_compat import run_check_state_compat; run_check_state_compat()'

export type StateCompatStopClass = 'incompatible_saved_state' | 'state_compat_unverified'

export interface BlockedStateCompatProfile {
  profile: string
  status: string
  blockingFeatures: string[]
  reason: string
}

export interface StateCompatOk {
  ok: true
  status: 'compatible'
  targetVersion: string | null
  profilesChecked: number
  reason: string
}

export interface StateCompatBlocked {
  ok: false
  stopClass: StateCompatStopClass
  status: string
  reason: string
  explanation: UpdateStopExplanation
  blockedProfiles: BlockedStateCompatProfile[]
}

export type StateCompatCheckResult = StateCompatOk | StateCompatBlocked

export interface StateCompatCommandResult {
  exitCode: number | null
  signal: NodeJS.Signals | null
  stdout: string
  stderr: string
  error?: Error | null
  timedOut?: boolean
}

export interface StateCompatRunnerOptions {
  env: NodeJS.ProcessEnv
  cwd?: string
  timeoutMs: number
  maxBuffer: number
}

export type StateCompatRunner = (
  command: string,
  args: readonly string[],
  options: StateCompatRunnerOptions
) => Promise<StateCompatCommandResult>

export interface CheckStateCompatOptions {
  /** Candidate CLI executable (e.g. bundled `bin/hermes`, or Python when using `prefixArgs`/`args`). */
  command: string
  /** Optional arguments placed before `['update', '--check-state-compat']`. */
  prefixArgs?: readonly string[]
  /** Full argument override (used by internal static tree/archive probes). */
  args?: readonly string[]
  /** Target `HERMES_HOME` (never mutates `process.env`). */
  hermesHome: string
  /** Base environment to clone (default `process.env`). */
  baseEnv?: NodeJS.ProcessEnv
  /** Additional env vars merged before forcing `HERMES_HOME`. */
  extraEnv?: NodeJS.ProcessEnv
  cwd?: string
  /** Bounded subprocess timeout in ms (default `15_000`). */
  timeoutMs?: number
  /** Injectable subprocess runner for deterministic tests. */
  run?: StateCompatRunner
}

export type StateCompatStamp = Readonly<Partial<Pick<InstallStamp, 'payload' | 'runtime'>>> | null

export interface CheckBundledPayloadStateCompatOptions {
  resourcesPath?: string
  payloadRoot?: string
  installStamp?: StateCompatStamp
  hermesHome: string
  baseEnv?: NodeJS.ProcessEnv
  timeoutMs?: number
  platform?: NodeJS.Platform
  run?: StateCompatRunner
}

export type TreeProbePayload = Pick<PayloadInfo, 'root' | 'repoDir' | 'sitePackages' | 'storePython' | 'toolsDir'>

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function explanationFor(stopClass: StateCompatStopClass): UpdateStopExplanation {
  return (
    explainUpdateStop(stopClass) ?? {
      message: 'Hermes kept your install: saved-state compatibility could not be verified',
      detail: 'Nothing was changed: your previous Hermes install was left active.'
    }
  )
}

function sanitizeSnippet(raw: string): string {
  const cleaned = raw
    .replace(ANSI_ESCAPE, '')
    .replace(BEARER_SECRET, 'Bearer <redacted>')
    .replace(ENV_ASSIGNMENT_SECRET, '$1=<redacted>')
    .replace(OPENAI_KEY_PREFIX, 'sk-<redacted>')
    .split(/\r?\n/)
    .map(line => line.trim())
    .filter(Boolean)
    .join(' | ')
    .replace(/\s+/g, ' ')
    .trim()

  if (cleaned.length <= MAX_SNIPPET_CHARS) {
    return cleaned
  }

  return `${cleaned.slice(0, MAX_SNIPPET_CHARS - 1)}…`
}

function errorSummary(error: Error): string {
  const code = (error as NodeJS.ErrnoException).code
  const message = sanitizeSnippet(error.message || '')

  if (typeof code === 'string' && code && !message.includes(code)) {
    return message ? `${code}: ${message}` : code
  }

  return message || String(code ?? 'unknown error')
}

export function isStateCompatStopClass(value: string | null | undefined): value is StateCompatStopClass {
  return value === 'incompatible_saved_state' || value === 'state_compat_unverified'
}

export function stateCompatBlocked(
  stopClass: StateCompatStopClass,
  reason: string,
  opts?: { status?: string; blockedProfiles?: BlockedStateCompatProfile[] }
): StateCompatBlocked {
  return {
    ok: false,
    stopClass,
    status: opts?.status ?? stopClass,
    reason,
    explanation: explanationFor(stopClass),
    blockedProfiles: opts?.blockedProfiles ?? []
  }
}

export function unverifiedStateCompat(reason: string): StateCompatBlocked {
  return stateCompatBlocked('state_compat_unverified', reason, { status: 'unverified' })
}

export function formatBlockedProfiles(profiles: readonly BlockedStateCompatProfile[]): string {
  return profiles
    .map(entry => {
      const features = entry.blockingFeatures.length > 0 ? `: ${entry.blockingFeatures.join(', ')}` : ''

      return `${entry.profile} (${entry.status}${features})`
    })
    .join('; ')
}

export function formatStateCompatBlockDetail(result: StateCompatBlocked, pauseNotice: string): string {
  const parts = [pauseNotice, result.explanation.detail]

  if (result.blockedProfiles.length > 0) {
    const lines = result.blockedProfiles.map(entry => {
      const features = entry.blockingFeatures.length > 0 ? ` [${entry.blockingFeatures.join(', ')}]` : ''
      const note = entry.reason ? ` — ${entry.reason}` : ''

      return `• ${entry.profile}: ${entry.status}${features}${note}`
    })

    parts.push(`Affected profiles:\n${lines.join('\n')}`)
  }

  if (result.reason) {
    parts.push(`Details: ${result.reason}`)
  }

  return parts.join('\n\n')
}

export function formatStateCompatBlockSummary(result: StateCompatBlocked): string {
  return `${result.explanation.message}. Automatic activation paused; your previous install stayed active. ${result.reason}`
}

function appendBoundedUtf8(chunks: Buffer[], totalBytes: number, chunk: Buffer, limit: number): number {
  if (totalBytes >= limit) {
    return totalBytes + chunk.length
  }

  const remaining = limit - totalBytes
  chunks.push(chunk.length <= remaining ? chunk : chunk.subarray(0, remaining))

  return totalBytes + chunk.length
}

function isChildAlive(child: ChildProcess): boolean {
  return child.exitCode === null && child.signalCode === null
}

function killSingleChild(child: ChildProcess, signal: NodeJS.Signals): void {
  if (!isChildAlive(child)) {
    return
  }

  try {
    child.kill(signal)
  } catch {
    // Process already exited.
  }
}

function signalPosixGroup(child: ChildProcess, signal: 'SIGTERM' | 'SIGKILL'): void {
  if (child.pid) {
    try {
      // A detached POSIX process group outlives its leader while any descendant holds it.
      process.kill(-child.pid, signal)

      return
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ESRCH') {
        return
      }
    }
  }

  killSingleChild(child, signal)
}

function killWindowsTree(child: ChildProcess): void {
  if (!child.pid || !isChildAlive(child)) {
    return
  }

  try {
    // Enumerate descendants with taskkill /T before TerminateProcess can sever the root PID.
    const killer = execFile(
      'taskkill',
      ['/PID', String(child.pid), '/T', '/F'],
      { windowsHide: true, timeout: TASKKILL_TIMEOUT_MS },
      error => {
        if (error) {
          killSingleChild(child, 'SIGKILL')
        }
      }
    )

    killer.unref?.()
  } catch {
    killSingleChild(child, 'SIGKILL')
  }
}

function releaseChildHandles(child: ChildProcess): void {
  child.stdout?.destroy()
  child.stderr?.destroy()
  child.unref?.()
}

export function defaultRunStateCompatCommand(
  command: string,
  args: readonly string[],
  options: StateCompatRunnerOptions
): Promise<StateCompatCommandResult> {
  return new Promise<StateCompatCommandResult>(resolve => {
    const stdoutChunks: Buffer[] = []
    const stderrChunks: Buffer[] = []
    let stdoutBytes = 0
    let stderrBytes = 0
    let timedOut = false
    let overflowed = false
    let terminating = false
    let settled = false
    let graceTimer: NodeJS.Timeout | undefined

    let child: ChildProcess

    try {
      child = spawn(command, [...args], {
        cwd: options.cwd,
        env: options.env,
        detached: process.platform !== 'win32',
        shell: false,
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe']
      })
    } catch (error) {
      resolve({
        exitCode: null,
        signal: null,
        stdout: '',
        stderr: '',
        error: error instanceof Error ? error : new Error(String(error))
      })

      return
    }

    const buildResult = (
      exitCode: number | null,
      signal: NodeJS.Signals | null,
      includeStdout: boolean
    ): StateCompatCommandResult => {
      const stderr = Buffer.concat(stderrChunks).toString('utf8')

      if (overflowed && !timedOut) {
        return {
          exitCode,
          signal,
          stdout: '',
          stderr,
          error: new Error(`stdout exceeded ${options.maxBuffer} byte limit`),
          timedOut: false
        }
      }

      return {
        exitCode,
        signal,
        stdout: includeStdout && !timedOut ? Buffer.concat(stdoutChunks).toString('utf8') : '',
        stderr,
        timedOut
      }
    }

    const finish = (result: StateCompatCommandResult): void => {
      if (settled) {
        return
      }

      settled = true
      clearTimeout(timeoutTimer)

      if (graceTimer) {
        clearTimeout(graceTimer)
      }

      resolve(result)
    }

    const terminate = (): void => {
      if (settled || terminating) {
        return
      }

      terminating = true
      clearTimeout(timeoutTimer)

      if (process.platform === 'win32') {
        killWindowsTree(child)
      } else {
        signalPosixGroup(child, 'SIGTERM')
      }

      graceTimer = setTimeout(() => {
        if (process.platform !== 'win32') {
          signalPosixGroup(child, 'SIGKILL')
        }

        // A descendant that escaped the process group (or survived taskkill) can hold stdio open so
        // `close` never fires; close our pipe ends and settle so startup stays bounded.
        releaseChildHandles(child)
        finish(buildResult(child.exitCode, child.signalCode, false))
      }, KILL_GRACE_MS)

      graceTimer.unref?.()
    }

    const timeoutTimer = setTimeout(() => {
      timedOut = true
      terminate()
    }, options.timeoutMs)

    timeoutTimer.unref?.()

    child.stdout?.on('data', (chunk: Buffer) => {
      if (settled || overflowed || timedOut) {
        return
      }

      stdoutBytes = appendBoundedUtf8(stdoutChunks, stdoutBytes, chunk, options.maxBuffer)

      if (stdoutBytes > options.maxBuffer) {
        overflowed = true
        terminate()
      }
    })

    child.stderr?.on('data', (chunk: Buffer) => {
      if (settled || overflowed || timedOut) {
        return
      }

      stderrBytes = appendBoundedUtf8(stderrChunks, stderrBytes, chunk, MAX_STDERR_BYTES)
    })

    child.once('error', error => {
      finish({
        exitCode: null,
        signal: null,
        stdout: '',
        stderr: Buffer.concat(stderrChunks).toString('utf8'),
        error,
        timedOut
      })
    })

    child.once('close', (exitCode, signal) => {
      finish(buildResult(exitCode, signal, true))
    })
  })
}

function parseProfiles(raw: unknown[]): { blocked: BlockedStateCompatProfile[]; malformed: boolean } {
  const blocked: BlockedStateCompatProfile[] = []

  for (const item of raw) {
    if (!isPlainObject(item) || typeof item.profile !== 'string' || !item.profile || typeof item.status !== 'string') {
      return { blocked: [], malformed: true }
    }

    if (item.status === 'compatible' && item.compatible === true) {
      continue
    }

    const blockingFeatures = Array.isArray(item.blocking_features)
      ? item.blocking_features.filter((feat): feat is string => typeof feat === 'string' && feat.length > 0)
      : []

    blocked.push({
      profile: sanitizeSnippet(item.profile) || 'unknown',
      status: sanitizeSnippet(item.status) || 'unverified',
      blockingFeatures: blockingFeatures.map(sanitizeSnippet).filter(Boolean),
      reason: typeof item.reason === 'string' ? sanitizeSnippet(item.reason) : ''
    })
  }

  return { blocked, malformed: false }
}

function formatBlockedReason(parsed: Record<string, unknown>, blocked: readonly BlockedStateCompatProfile[]): string {
  const base = typeof parsed.reason === 'string' ? sanitizeSnippet(parsed.reason) : ''
  const profileSummary = formatBlockedProfiles(blocked)

  if (base && profileSummary) {
    return `${base}: ${profileSummary}`
  }

  if (profileSummary) {
    return `blocked profile(s): ${profileSummary}`
  }

  return base || 'target release failed saved-state compatibility check'
}

function parseTransportFailure(result: StateCompatCommandResult): StateCompatBlocked | null {
  if (result.timedOut) {
    return unverifiedStateCompat('saved-state compatibility check timed out')
  }

  if (result.error) {
    return unverifiedStateCompat(`could not run saved-state compatibility check: ${errorSummary(result.error)}`)
  }

  if (result.signal !== null) {
    return unverifiedStateCompat(`saved-state compatibility check terminated by signal ${result.signal}`)
  }

  return null
}

function parseJsonReportObject(
  result: StateCompatCommandResult,
  exitLabel: string
): { parsed: Record<string, unknown> } | { failure: StateCompatBlocked } {
  const trimmed = result.stdout.trim()
  const stderrNote = sanitizeSnippet(result.stderr)
  const suffix = stderrNote ? ` (${stderrNote})` : ''

  if (!trimmed) {
    return {
      failure: unverifiedStateCompat(`saved-state compatibility check returned no JSON (${exitLabel})${suffix}`)
    }
  }

  let parsed: unknown

  try {
    parsed = JSON.parse(trimmed)
  } catch {
    return {
      failure: unverifiedStateCompat(`saved-state compatibility check returned invalid JSON (${exitLabel})${suffix}`)
    }
  }

  if (!isPlainObject(parsed)) {
    return {
      failure: unverifiedStateCompat(
        `saved-state compatibility check returned a non-object JSON payload (${exitLabel})`
      )
    }
  }

  return { parsed }
}

function isCompatibleReport(
  parsed: Record<string, unknown>,
  exitCode: number | null,
  status: string,
  profileCount: number,
  blockedCount: number
): boolean {
  const targetState = isPlainObject(parsed.target) && typeof parsed.target.state === 'string' ? parsed.target.state : ''
  const noStopClass = parsed.stop_class === undefined || parsed.stop_class === null

  return (
    exitCode === 0 &&
    parsed.compatible === true &&
    status === 'compatible' &&
    noStopClass &&
    VALID_COMPAT_TARGET_STATES.has(targetState) &&
    profileCount > 0 &&
    blockedCount === 0
  )
}

function classifyBlockedReport(
  parsed: Record<string, unknown>,
  blocked: BlockedStateCompatProfile[],
  exitCode: number | null,
  exitLabel: string,
  status: string
): StateCompatBlocked {
  const stopClassRaw = typeof parsed.stop_class === 'string' ? parsed.stop_class : null

  if (
    exitCode === STATE_COMPAT_BLOCKED_EXIT &&
    parsed.compatible === false &&
    INCOMPATIBLE_STATUSES.has(status) &&
    stopClassRaw === 'incompatible_saved_state'
  ) {
    return stateCompatBlocked('incompatible_saved_state', formatBlockedReason(parsed, blocked), {
      status,
      blockedProfiles: blocked
    })
  }

  const baseReason = formatBlockedReason(parsed, blocked)
  const detail =
    exitCode !== 0 && exitCode !== STATE_COMPAT_BLOCKED_EXIT
      ? `${baseReason} (${exitLabel})`
      : parsed.compatible === true
        ? `inconsistent saved-state compatibility report (${exitLabel}, status=${status || 'missing'})`
        : baseReason

  return stateCompatBlocked('state_compat_unverified', detail, {
    status: status || 'unverified',
    blockedProfiles: blocked
  })
}

export function parseStateCompatOutput(result: StateCompatCommandResult): StateCompatCheckResult {
  const transportFailure = parseTransportFailure(result)

  if (transportFailure) {
    return transportFailure
  }

  const exitLabel = result.exitCode === null ? 'unknown exit code' : `exit ${result.exitCode}`
  const jsonResult = parseJsonReportObject(result, exitLabel)

  if ('failure' in jsonResult) {
    return jsonResult.failure
  }

  const { parsed } = jsonResult

  if (parsed.schema !== 1) {
    return unverifiedStateCompat(
      `unsupported saved-state compatibility report schema: ${String(parsed.schema)} (${exitLabel})`
    )
  }

  if (!Array.isArray(parsed.profiles)) {
    return unverifiedStateCompat('saved-state compatibility report is missing a valid profiles list')
  }

  const { blocked, malformed } = parseProfiles(parsed.profiles)

  if (malformed) {
    return unverifiedStateCompat('saved-state compatibility report contains a malformed profile entry')
  }

  const status = typeof parsed.status === 'string' ? parsed.status : ''

  if (isCompatibleReport(parsed, result.exitCode, status, parsed.profiles.length, blocked.length)) {
    const targetVersion =
      isPlainObject(parsed.target) && typeof parsed.target.version === 'string' ? parsed.target.version : null

    return {
      ok: true,
      status: 'compatible',
      targetVersion,
      profilesChecked: parsed.profiles.length,
      reason: typeof parsed.reason === 'string' ? sanitizeSnippet(parsed.reason) : 'compatible'
    }
  }

  return classifyBlockedReport(parsed, blocked, result.exitCode, exitLabel, status)
}

export async function checkStateCompat(options: CheckStateCompatOptions): Promise<StateCompatCheckResult> {
  if (!options.command || options.command.includes('\0')) {
    return unverifiedStateCompat('candidate CLI path is missing or invalid')
  }

  if (!options.hermesHome || options.hermesHome.includes('\0')) {
    return unverifiedStateCompat('HERMES_HOME is missing or invalid')
  }

  const timeoutMs =
    typeof options.timeoutMs === 'number' && Number.isFinite(options.timeoutMs) && options.timeoutMs > 0
      ? options.timeoutMs
      : DEFAULT_STATE_COMPAT_TIMEOUT_MS
  const args = options.args ? [...options.args] : [...(options.prefixArgs ?? []), 'update', '--check-state-compat']
  const env: NodeJS.ProcessEnv = {
    ...(options.baseEnv ?? process.env),
    ...(options.extraEnv ?? {}),
    HERMES_HOME: options.hermesHome
  }
  const run = options.run ?? defaultRunStateCompatCommand

  try {
    const result = await run(options.command, args, {
      env,
      cwd: options.cwd,
      timeoutMs,
      maxBuffer: DEFAULT_MAX_STDOUT_BYTES
    })

    return parseStateCompatOutput(result)
  } catch (error) {
    return unverifiedStateCompat(
      `saved-state compatibility check threw unexpectedly: ${errorSummary(error instanceof Error ? error : new Error(String(error)))}`
    )
  }
}

export function resolveBundledPayloadSafely(
  resourcesPath: string | undefined,
  installStamp: StateCompatStamp = INSTALL_STAMP
): PayloadInfo | null {
  if (!resourcesPath || installStamp?.payload !== 'bundled' || !installStamp.runtime?.commands?.hermes) {
    return null
  }

  try {
    return bundledPayload(resourcesPath, installStamp as Readonly<InstallStamp>)
  } catch {
    return null
  }
}

export async function checkBundledPayloadStateCompat(
  options: CheckBundledPayloadStateCompatOptions
): Promise<StateCompatCheckResult> {
  const resourcesPath = options.payloadRoot ? path.dirname(options.payloadRoot) : options.resourcesPath
  const payload = resolveBundledPayloadSafely(resourcesPath, options.installStamp ?? INSTALL_STAMP)

  if (!payload?.shim) {
    return unverifiedStateCompat('bundled payload CLI launcher is unavailable for compatibility check')
  }

  return checkPayloadStateCompat(payload, options)
}

/** Ask the build in `payload` whether it can read every agent's saved state. */
export async function checkPayloadStateCompat(
  payload: PayloadInfo,
  options: Omit<CheckBundledPayloadStateCompatOptions, 'resourcesPath' | 'payloadRoot' | 'installStamp'>
): Promise<StateCompatCheckResult> {
  const baseEnv = options.baseEnv ?? process.env
  const windows = (options.platform ?? process.platform) === 'win32'

  // A passing check lets CLI links switch to this launcher, which the POSIX probe below does not run.
  if (!windows) {
    try {
      fs.accessSync(payload.shim, fs.constants.X_OK)
    } catch (error) {
      return unverifiedStateCompat(
        `bundled payload CLI launcher cannot run: ${errorSummary(error instanceof Error ? error : new Error(String(error)))}`
      )
    }
  }

  // The Windows launcher reads the shipped bytecode by itself; the POSIX one hides it behind a cache folder.
  const probe: Pick<CheckStateCompatOptions, 'command' | 'args' | 'baseEnv' | 'extraEnv'> =
    windows
      ? {
          command: payload.shim,
          baseEnv: mountFreeEnv(baseEnv, payload.shim),
          extraEnv: { HERMES_RUNTIME_DIR: payload.toolsDir }
        }
      : {
          command: payload.storePython,
          args: ['-P', '-c', RUNNING_COMPAT_PYTHON],
          ...payloadProbeEnv(payload, baseEnv)
        }

  return checkStateCompat({
    ...probe,
    hermesHome: options.hermesHome,
    timeoutMs: options.timeoutMs ?? ACTIVATION_STATE_COMPAT_TIMEOUT_MS,
    run: options.run
  })
}

/**
 * Bundles ship compiled Python beside its sources. A bytecode cache folder hides those files, and an AppImage
 * mounts at a new path on every launch, so with one each check compiled everything again and timed out (#176269).
 */
function payloadProbeEnv(payload: TreeProbePayload, baseEnv: NodeJS.ProcessEnv) {
  const cleanEnv: NodeJS.ProcessEnv = { ...mountFreeEnv(baseEnv, payload.storePython) }
  delete cleanEnv.PYTHONHOME
  delete cleanEnv.PYTHONPYCACHEPREFIX

  return {
    baseEnv: cleanEnv,
    extraEnv: {
      PYTHONPATH: payloadPythonPath(payload),
      PYTHONDONTWRITEBYTECODE: '1',
      HERMES_RUNTIME_DIR: payload.toolsDir
    }
  }
}
