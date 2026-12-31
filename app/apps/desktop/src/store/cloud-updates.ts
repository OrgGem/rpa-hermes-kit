/**
 * This kit offers no in-app update: every surface that asks here hides its update controls.
 */

import { isHermesCloudUrl } from '@hermes/shared'
import { computed } from 'nanostores'

import type { HermesConnection } from '@/global'
import type { UpdateTarget } from '@/lib/update-copy'
import { $connection } from '@/store/session'

/** Native Desktop whose active backend is a Hermes Cloud agent. */
export function connectedToHermesCloud(connection: HermesConnection | null): boolean {
  return connection?.mode === 'remote' && (connection.remoteKind === 'cloud' || isHermesCloudUrl(connection.baseUrl))
}

/**
 * Whether the app must offer no update for `target`. Always, in this kit: a new version comes as a new
 * zip, and Hermes' own updater would replace the kit's files with the upstream ones.
 */
export function cloudOwnsUpdates(_target: UpdateTarget, _connection?: HermesConnection | null): boolean {
  return true
}

/**
 * The target a generic "Update Hermes" command acts on: the connected backend
 * in remote mode, unless Hermes Cloud owns it — then this machine's own app.
 */
export function updateTargetFor(connection: HermesConnection | null): UpdateTarget {
  return connection?.mode === 'remote' && !cloudOwnsUpdates('backend', connection) ? 'backend' : 'client'
}

/** Per target: true while every update control for it must stay hidden. */
export const $cloudOwnsUpdates = computed($connection, connection => ({
  backend: cloudOwnsUpdates('backend', connection),
  client: cloudOwnsUpdates('client', connection)
}))
