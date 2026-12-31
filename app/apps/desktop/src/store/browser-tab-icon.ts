/**
 * The favicon of the browser-hosted Desktop (Webapp): the avatar of the agent whose chat is on
 * screen, so tabs held open on different agents can be told apart.
 *
 * Like the chat's agent chip it needs a second agent to be worth saying, and like every avatar it
 * belongs to the redesign; otherwise the tab keeps the Hermes icon.
 */

import { computed } from 'nanostores'

import { chatAgentCount } from '@/lib/chat-agent-identity'
import { hostHas } from '@/lib/host-capabilities'

import { setTabIcon } from './browser-tab-attention'
import { $browserTabAgent } from './browser-tab-title'
import { $fleetRoster } from './fleet-roster'
import {
  $portalAgentAvatars,
  $portalAgentPhotos,
  avatarInitial,
  type ResolvedPortalAgentAvatar,
  resolvePortalAgentAvatar
} from './portal-agent-avatar'
import { $profileColors, $profiles } from './profile'
import { $portalShell } from './shell-variant'

interface TabAvatar extends ResolvedPortalAgentAvatar {
  initial: string
}

const ICON_SIZE = 64

const $tabAvatar = computed(
  [
    $portalShell,
    $profiles,
    $fleetRoster,
    $browserTabAgent,
    $portalAgentAvatars,
    $profileColors,
    // Read inside `resolvePortalAgentAvatar`.
    $portalAgentPhotos
  ],
  (portal, profiles, roster, agent, avatars, colors) =>
    portal && chatAgentCount(profiles, roster) > 1
      ? {
          ...resolvePortalAgentAvatar(agent.profile, avatars, colors, undefined, agent.connectionId),
          initial: avatarInitial(agent.profile) ?? 'H'
        }
      : null
)

/** `AgentOrb` (agent-orb.css) on a canvas: the photo, or the agent's initial on its colour. */
function drawAvatar(avatar: ResolvedPortalAgentAvatar, initial: string, photo?: HTMLImageElement): null | string {
  const canvas = document.createElement('canvas')

  canvas.width = canvas.height = ICON_SIZE
  const context = canvas.getContext('2d')

  if (!context) {
    return null
  }

  const middle = ICON_SIZE / 2

  context.arc(middle, middle, middle, 0, Math.PI * 2)
  context.clip()

  if (photo) {
    const { naturalHeight: height, naturalWidth: width } = photo
    const edge = Math.min(width, height)

    context.drawImage(photo, (width - edge) / 2, (height - edge) / 2, edge, edge, 0, 0, ICON_SIZE, ICON_SIZE)
  } else {
    context.fillStyle = avatar.mask.hue
    context.fillRect(0, 0, ICON_SIZE, ICON_SIZE)
    context.fillStyle = '#ffffff'
    context.font = `600 ${ICON_SIZE * 0.52}px -apple-system, Inter, system-ui, sans-serif`
    context.textAlign = 'center'
    context.textBaseline = 'middle'
    context.fillText(initial, middle, middle * 1.05)
  }

  return canvas.toDataURL('image/png')
}

/** Keep the favicon on the focused agent. A no-op outside a browser host; returns the unsubscribe. */
export function installBrowserTabIcon(): () => void {
  if (!hostHas('tabTitleStatus')) {
    return () => {}
  }

  const hermesIcon = document.querySelector<HTMLLinkElement>('link[rel~="icon"]')?.href

  if (!hermesIcon) {
    return () => {}
  }

  let wanted: null | TabAvatar = null

  const unsub = $tabAvatar.subscribe(avatar => {
    // The session list behind the focused agent changes far more often than its avatar does.
    if (
      avatar?.image === wanted?.image &&
      avatar?.initial === wanted?.initial &&
      avatar?.mask === wanted?.mask
    ) {
      return
    }

    wanted = avatar

    if (!avatar) {
      setTabIcon(hermesIcon)

      return
    }

    if (!avatar.image) {
      setTabIcon(drawAvatar(avatar, avatar.initial) ?? hermesIcon)

      return
    }

    const image = new Image()

    // Only the latest agent's photo may land, however the loads finish.
    image.onload = () => {
      if (wanted !== avatar) {
        return
      }

      setTabIcon(drawAvatar(avatar, avatar.initial, image) ?? hermesIcon)
    }
    image.onerror = () => wanted === avatar && setTabIcon(hermesIcon)
    image.src = avatar.image
  })

  return () => {
    unsub()
    wanted = null
  }
}
