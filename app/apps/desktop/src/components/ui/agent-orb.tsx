import './agent-orb.css'

import { useStore } from '@nanostores/react'
import type { CSSProperties } from 'react'

import { BrandGlyph } from '@/components/brand-glyph'
import { cn } from '@/lib/utils'
import {
  $portalAgentAvatars,
  $portalAgentPhotos,
  avatarInitial,
  resolvePortalAgentAvatar
} from '@/store/portal-agent-avatar'
import { $profileColors } from '@/store/profile'

import { AGENT_AVATAR_GLYPHS } from './agent-avatar-glyphs'

export interface AgentOrbProps {
  /** Agent/profile name used to resolve the stored symbol, tinted flag and colour. */
  profile?: null | string
  /** Optional explicit color (hex/hsl or mask id) overriding `$profileColors`. */
  color?: null | string
  /** Optional explicit symbol index overriding the stored one (0 is the initial). */
  index?: number
  /** The tinted look: a pale fill with the symbol in the colour. */
  inverted?: boolean
  /** Optional synced `BotMeta.shape` (`orb:<index>` / `orb:<index>:inv`). */
  shape?: null | string
  /** Optional custom uploaded/generated image URL; when set, renders circular photo. */
  image?: null | string
  /** Optional owning connection: its appearance record wins over the bare (legacy) one. */
  connectionId?: null | string
  /** Edge in px; omit to let CSS class dimensions drive the circle size. */
  size?: number
  className?: string
}

/** An agent's round avatar: its initial or a symbol in white on its colour, or the person's photo. */
export function AgentOrb({
  className,
  color,
  connectionId,
  image,
  index,
  inverted,
  profile,
  shape,
  size
}: AgentOrbProps) {
  const storedAvatars = useStore($portalAgentAvatars)
  useStore($portalAgentPhotos)
  const profileColors = useStore($profileColors)
  const resolved = resolvePortalAgentAvatar(
    profile,
    storedAvatars,
    profileColors,
    {
      ...(color !== undefined ? { color } : {}),
      ...(image !== undefined ? { image } : {}),
      ...(index !== undefined ? { index } : {}),
      ...(inverted !== undefined ? { inverted } : {}),
      ...(shape !== undefined ? { shape } : {})
    },
    connectionId
  )

  const Glyph = AGENT_AVATAR_GLYPHS[resolved.index]
  const initial = avatarInitial(profile)
  const style: CSSProperties = {
    ...(size ? { height: size, width: size } : {}),
    ['--agent-orb-mask' as string]: resolved.mask.token
  }

  return (
    <span
      aria-hidden
      className={cn('portal-agent-orb', className)}
      data-avatar-index={resolved.image ? undefined : resolved.index}
      data-inverted={resolved.inverted && !resolved.image ? 'true' : undefined}
      data-mask={resolved.mask.id}
      data-slot="agent-orb"
      style={style}
    >
      {resolved.image ? (
        <img alt="" className="portal-agent-orb-photo" src={resolved.image} />
      ) : (
        <svg className="portal-agent-orb-symbol" viewBox="0 0 24 24">
          {Glyph ? (
            <Glyph height={12.5} strokeWidth={2} width={12.5} x={5.75} y={5.75} />
          ) : initial ? (
            <text dominantBaseline="central" fill="currentColor" textAnchor="middle" x="12" y="12.4">
              {initial}
            </text>
          ) : (
            <BrandGlyph />
          )}
        </svg>
      )}
    </span>
  )
}
