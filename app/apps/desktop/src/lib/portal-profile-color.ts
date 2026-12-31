// The colours the redesign gives agents, instead of the classic hashed hues. A profile's colour (its
// pick or its hash from profile-color.ts, which classic keeps using) snaps to the nearest one by hue.

export type PortalAgentMaskId = 'blue' | 'violet' | 'pink' | 'red' | 'orange' | 'yellow' | 'green' | 'cyan'

export interface PortalAgentSwatch {
  id: PortalAgentMaskId
  label: string
  /** The colour's hex, which is what a pick stores. */
  hue: string
  /** Its CSS custom property (`--portal-orb-mask-*`). */
  token: string
}

const MASKS: readonly { at: number; swatch: PortalAgentSwatch }[] = [
  {
    at: 215,
    swatch: {
      hue: '#0a84ff',
      id: 'blue',
      label: 'Blue',
      token: 'var(--portal-orb-mask-blue, #0a84ff)'
    }
  },
  {
    at: 280,
    swatch: {
      hue: '#af52de',
      id: 'violet',
      label: 'Violet',
      token: 'var(--portal-orb-mask-violet, #af52de)'
    }
  },
  {
    at: 345,
    swatch: {
      hue: '#ff2d55',
      id: 'pink',
      label: 'Pink',
      token: 'var(--portal-orb-mask-pink, #ff2d55)'
    }
  },
  {
    at: 3,
    swatch: {
      hue: '#ff3b30',
      id: 'red',
      label: 'Red',
      token: 'var(--portal-orb-mask-red, #ff3b30)'
    }
  },
  {
    at: 33,
    swatch: {
      hue: '#ff9500',
      id: 'orange',
      label: 'Orange',
      token: 'var(--portal-orb-mask-orange, #ff9500)'
    }
  },
  {
    at: 50,
    swatch: {
      hue: '#eab000',
      id: 'yellow',
      label: 'Yellow',
      token: 'var(--portal-orb-mask-yellow, #eab000)'
    }
  },
  {
    at: 135,
    swatch: {
      hue: '#34c759',
      id: 'green',
      label: 'Green',
      token: 'var(--portal-orb-mask-green, #34c759)'
    }
  },
  {
    at: 190,
    swatch: {
      hue: '#32ade6',
      id: 'cyan',
      label: 'Cyan',
      token: 'var(--portal-orb-mask-cyan, #32ade6)'
    }
  }
]

/** The default agent, and any colour without a readable hue: the brand blue mask. */
const BRAND = MASKS[0]!.swatch

/** All eight colours, in picker order. */
export const PORTAL_AGENT_MASKS: readonly PortalAgentSwatch[] = MASKS.map(entry => entry.swatch)

/** The eight hexes, blue first. */
export const PORTAL_AGENT_HUES: readonly string[] = PORTAL_AGENT_MASKS.map(swatch => swatch.hue)

export function portalAgentMaskById(id: null | string | undefined): PortalAgentSwatch | null {
  if (!id) {
    return null
  }

  return PORTAL_AGENT_MASKS.find(swatch => swatch.id === id) ?? null
}

function hexHue(hex: string): null | number {
  const value = hex.length === 4 ? hex.replace(/(\w)/g, '$1$1').slice(1) : hex.slice(1)

  if (!/^[\da-f]{6}$/i.test(value)) {
    return null
  }

  const [r, g, b] = [0, 2, 4].map(i => Number.parseInt(value.slice(i, i + 2), 16) / 255) as [number, number, number]
  const max = Math.max(r, g, b)
  const delta = max - Math.min(r, g, b)

  if (!delta) {
    return null
  }

  const sector = max === r ? ((g - b) / delta + 6) % 6 : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4

  return sector * 60
}

function colorHue(color: string): null | number {
  const hsl = /^hsla?\(\s*(-?[\d.]+)/i.exec(color.trim())

  if (hsl) {
    return ((Number(hsl[1]) % 360) + 360) % 360
  }

  return color.trim().startsWith('#') ? hexHue(color.trim()) : null
}

const hueDistance = (a: number, b: number) => Math.min(Math.abs(a - b), 360 - Math.abs(a - b))

/** The redesign's mask swatch for a profile colour (`resolveProfileColor`); null is the default agent. */
export function portalAgentSwatch(color: null | string | undefined): PortalAgentSwatch {
  if (!color) {
    return BRAND
  }

  const trimmed = color.trim().toLowerCase()
  const exact = PORTAL_AGENT_MASKS.find(
    swatch => swatch.id === trimmed || swatch.hue === trimmed
  )

  if (exact) {
    return exact
  }

  const hue = colorHue(trimmed)

  if (hue === null) {
    return BRAND
  }

  return MASKS.reduce((best, entry) => (hueDistance(entry.at, hue) < hueDistance(best.at, hue) ? entry : best)).swatch
}
