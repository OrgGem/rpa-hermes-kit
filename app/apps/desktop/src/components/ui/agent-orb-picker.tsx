import { useEffect, useRef } from 'react'

import { Button } from '@/components/ui/button'
import { PORTAL_AGENT_MASKS, portalAgentSwatch } from '@/lib/portal-profile-color'
import { clampAvatarIndex } from '@/store/portal-agent-avatar'

import { AGENT_AVATAR_GLYPHS } from './agent-avatar-glyphs'
import { AgentOrb } from './agent-orb'

export interface AgentOrbPickerProps {
  /** Currently selected symbol (0 is the initial). */
  index: number
  /** Whether the tinted look is on. */
  inverted: boolean
  /** Currently resolved mask color (hex/hsl or mask id; null = default). */
  color: null | string
  /** Optional profile name for fallback resolution. */
  profile?: null | string
  /** Disable color changes (e.g. locked default agent if needed). */
  disableColors?: boolean
  /** Show the symbol grid. */
  showGrid?: boolean
  /** Label for the color swatch group (a11y). */
  colorLabel?: string
  /** Label for the symbol grid (a11y). */
  artworkLabel?: string
  /** Callback when user picks a symbol. */
  onIndex: (index: number) => void
  /** Callback when user toggles the tinted look. */
  onInverted: (inverted: boolean) => void
  /** Callback when user picks one of the 8 theme color masks. */
  onColor: (hue: string) => void
}

/** Symbol, colour and tinted-look picker for Agent Settings and Bot Mode dialogs. */
export function AgentOrbPicker({
  artworkLabel = 'Avatar symbol',
  color,
  colorLabel = 'Avatar color',
  disableColors = false,
  index,
  inverted,
  onColor,
  onIndex,
  onInverted,
  profile,
  showGrid = true
}: AgentOrbPickerProps) {
  const currentMask = portalAgentSwatch(color)
  const clampedIndex = clampAvatarIndex(index)
  const gridRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!showGrid || !gridRef.current) {
      return
    }

    const active = gridRef.current.querySelector<HTMLElement>('[aria-pressed="true"]')

    if (active && typeof active.scrollIntoView === 'function') {
      active.scrollIntoView({ block: 'nearest' })
    }
  }, [showGrid])

  return (
    <div className="portal-orb-picker" data-slot="agent-orb-picker">
      <div className="portal-orb-picker-controls">
        <div aria-label={colorLabel} className="portal-orb-mask-row" role="group">
          {PORTAL_AGENT_MASKS.map(mask => (
            <button
              aria-label={mask.label}
              aria-pressed={mask.id === currentMask.id}
              className="portal-orb-mask-btn"
              disabled={disableColors && mask.id !== currentMask.id}
              key={mask.id}
              onClick={() => onColor(mask.hue)}
              style={{ ['--agent-swatch-color' as string]: mask.token }}
              type="button"
            />
          ))}
        </div>

        <div className="portal-orb-picker-actions">
          <Button
            aria-pressed={inverted}
            className="text-sm"
            onClick={() => onInverted(!inverted)}
            size="sm"
            type="button"
            variant={inverted ? 'default' : 'secondary'}
          >
            Tinted
          </Button>
        </div>
      </div>

      {showGrid ? (
        <div aria-label={artworkLabel} className="portal-orb-grid" ref={gridRef} role="group">
          {AGENT_AVATAR_GLYPHS.map((_, i) => (
            <button
              aria-label={i ? `Symbol ${i}` : 'Initial'}
              aria-pressed={i === clampedIndex}
              className="portal-orb-grid-item"
              key={i}
              onClick={() => onIndex(i)}
              type="button"
            >
              <AgentOrb
                className="size-full"
                color={currentMask.hue}
                image={null}
                index={i}
                inverted={inverted}
                profile={profile}
              />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}
