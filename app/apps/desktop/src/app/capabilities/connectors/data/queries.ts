import type { ConnectorAccountRow, ConnectorToolsResult } from '@hermes/shared'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useMemo } from 'react'

import { GATEWAY_NOT_CONNECTED_MESSAGE } from '@/api/client'
import type { ProfileScope } from '@/hermes'
import { translateNow } from '@/i18n'
import { queryClient } from '@/lib/query-client'
import { notifyError } from '@/store/notifications'
import { $gatewayState } from '@/store/session'

import { toolReadStatus } from '../derive-tools'
import type { HostedConnectorInput, HostedPhase, LocalServerInput, ToolInput, ToolsEditorStatus } from '../types'

import { type ConnectorPolicyView, EMPTY_POLICY, pluginServerRows } from './join'
import {
  CONNECTOR_GC_TIME,
  CONNECTOR_LIFETIMES,
  connectorToolsQueryKey,
  invalidateConnectorApp,
  PLUGIN_SERVERS_STALE_TIME,
  pluginServersQueryKey
} from './keys'
import { seedOptions } from './persist'
import { asConnectorError, connectorTools, listMcpServers, mcpServerStatus } from './rpc'

const CONNECTING_RETRIES = 5

const retryWhileConnecting = (count: number, error: Error): boolean =>
  count < CONNECTING_RETRIES && error.message === GATEWAY_NOT_CONNECTED_MESSAGE

const read = (of: keyof typeof CONNECTOR_LIFETIMES) => ({
  gcTime: CONNECTOR_GC_TIME,
  refetchOnWindowFocus: CONNECTOR_LIFETIMES[of].focusRefetch,
  retry: retryWhileConnecting,
  retryDelay: (attempt: number) => Math.min(8000, 1000 * 2 ** attempt),
  staleTime: CONNECTOR_LIFETIMES[of].staleTime
})

/**
 * The account read as one state every entry path reads. `pending`: no list yet and a read is underway
 * (a first read, or a retry after a failure). `failed`: no list and the read stopped with an error, so
 * only a new read can help. `ready`: a list is held, empty or not; a background refresh, or its failure,
 * keeps the list it had (an account missing from it is judged by `accountsLoaded`).
 */
export type AccountsReadStatus = 'failed' | 'pending' | 'ready'

export function accountsReadStatus(read: { data: unknown; isError: boolean; isFetching: boolean }): AccountsReadStatus {
  if (read.data !== undefined) {
    return 'ready'
  }

  return read.isError && !read.isFetching ? 'failed' : 'pending'
}

export interface HostedConnectorsView {
  accounts: readonly ConnectorAccountRow[]
  /** The account list has answered and no read is in flight, so an account missing from it is gone. */
  accountsLoaded: boolean
  /** Where the account list stands; see `accountsReadStatus`. */
  accountsStatus: AccountsReadStatus
  listSlugs: ReadonlySet<string>
  phase: HostedPhase
  policy: ConnectorPolicyView
  refetch: () => void
  retryRules: () => void
  rows: HostedConnectorInput[]
  rulesFailed: boolean
  rulesSignedOut: boolean
  titles: Record<string, string>
}

// Hosted apps ran through a Nous account, which this kit does not have: the pages list local servers only.
const NO_HOSTED_CONNECTORS: HostedConnectorsView = {
  accounts: [],
  accountsLoaded: true,
  accountsStatus: 'ready',
  listSlugs: new Set(),
  phase: 'ready',
  policy: EMPTY_POLICY,
  refetch: () => undefined,
  retryRules: () => undefined,
  rows: [],
  rulesFailed: false,
  rulesSignedOut: false,
  titles: {}
}

export function useHostedConnectors(_scope: ProfileScope): HostedConnectorsView {
  return NO_HOSTED_CONNECTORS
}

const NO_PLUGIN_SERVERS: LocalServerInput[] = []

export function usePluginServers(scope: ProfileScope, enabled = true): LocalServerInput[] {
  const plugins = useQuery({
    enabled,
    gcTime: CONNECTOR_GC_TIME,
    queryFn: async () => {
      const [list, runtime] = await Promise.all([listMcpServers(scope), mcpServerStatus(scope)])

      return pluginServerRows({ runtime: runtime.servers, servers: list.servers })
    },
    queryKey: pluginServersQueryKey(scope),
    retry: (count, error) =>
      count < 3 && error instanceof Error && error.message.includes(GATEWAY_NOT_CONNECTED_MESSAGE),
    retryDelay: 800,
    staleTime: PLUGIN_SERVERS_STALE_TIME
  })

  useEffect(() => {
    if (!enabled) {
      return
    }

    const queryKey = pluginServersQueryKey(scope)

    return $gatewayState.listen((next, prev) => {
      if (prev !== 'open' && next === 'open' && queryClient.getQueryState(queryKey)?.status === 'error') {
        void queryClient.invalidateQueries({ queryKey })
      }
    })
  }, [enabled, scope])

  return plugins.data ?? NO_PLUGIN_SERVERS
}

export function connectorToolsQueryOptions(scope: ProfileScope, slug: string) {
  return {
    ...read('tools'),
    ...seedOptions<ConnectorToolsResult>(scope, 'tools', slug),
    queryFn: () => connectorTools(scope, slug),
    queryKey: connectorToolsQueryKey(scope, slug)
  }
}

export interface ConnectorToolsView {
  refresh: () => void
  retry: () => void
  signedOut: boolean
  status: ToolsEditorStatus | null
  tools: ToolInput[]
}

export function useConnectorTools(scope: ProfileScope, slug: null | string, listHasApp: boolean): ConnectorToolsView {
  const key = connectorToolsQueryKey(scope, slug ?? '')
  const options = useMemo(() => connectorToolsQueryOptions(scope, slug ?? ''), [scope, slug])

  const tools = useQuery({ ...options, enabled: slug !== null })

  const revalidate = useMutation({
    mutationFn: () => connectorTools(scope, slug ?? '', true),
    onError: error => notifyError(error, translateNow('connectorsPage.page.refreshFailed')),
    onSuccess: data => queryClient.setQueryData(key, data)
  })

  const error = tools.error === null ? null : asConnectorError(tools.error)
  const reason = error === null ? null : (error.reason ?? 'CONNECTOR_REQUEST_FAILED')

  return {
    refresh: () => revalidate.mutate(),
    retry: () => invalidateConnectorApp(scope, slug ?? ''),
    signedOut: reason === 'NEEDS_NOUS_AUTH',
    status:
      slug === null
        ? null
        : toolReadStatus({ hasData: tools.data !== undefined, listHasApp, pending: tools.isPending, reason }),
    tools: tools.data?.tools ?? []
  }
}
