import { useStore } from '@nanostores/react'

import { $connection } from '@/store/session'

import { routeOwnerForPrimarySession, type SessionRouteOwner } from './route-session-state'
import { useChatOwner } from './use-chat-owner'
import { useSurfaceLocation } from './use-surface-location'

export interface ChatSurfaceOwner {
  /** The connection this chat runs on; null means the active/default connection. */
  ownerConnectionId: null | string
  /** The route's owner, shared with ChatRuntimeBoundary so both pick the same connection. */
  routeOwner: SessionRouteOwner | undefined
}

/**
 * Resolve a chat surface's owner once. A local list row can share an id with a routed remote chat, so
 * the surface's own route (the primary URL, or a tile's scoped connection) wins over the list row, and
 * an unknown owner falls back to the connection in front.
 */
export function useChatSurfaceOwner(
  isPrimary: boolean,
  selectedSessionId: null | string,
  surfaceConnectionId: null | string | undefined
): ChatSurfaceOwner {
  const location = useSurfaceLocation(isPrimary)
  const routeOwner = routeOwnerForPrimarySession(isPrimary, selectedSessionId, location)
  const chatOwner = useChatOwner(selectedSessionId)
  const connection = useStore($connection)
  const ambient = connection?.connectionId || (connection?.mode === 'local' ? 'local' : null)

  return {
    ownerConnectionId: routeOwner?.connectionId || surfaceConnectionId || chatOwner.connectionId || ambient,
    routeOwner
  }
}
