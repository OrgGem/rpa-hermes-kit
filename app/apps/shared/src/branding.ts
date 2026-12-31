/**
 * The person's own branding of the desktop app: name, logo and background picture.
 *
 * One small JSON value in the machine's UI preferences, read by the renderer (what it draws) and by
 * Electron's main process (window titles, taskbar and tray icon). The pictures themselves are files
 * beside the store, named after their content; the value only names them.
 */

export const BRANDING_KEY = 'hermes.desktop.branding.v1'
export const BRAND_NAME_MAX = 40

export type BrandImageKind = 'background' | 'logo'

export interface Branding {
  /** Shown wherever the app says its own name; empty is the stock name. */
  name: string
  /** Stored picture file, or null for the stock mark. */
  logo: null | string
  background: null | string
  /** How much of the background picture shows through the panels, in percent. */
  backgroundStrength: number
}

export const BACKGROUND_STRENGTH = { min: 10, max: 60, step: 5, default: 35 } as const

export const DEFAULT_BRANDING: Branding = {
  name: '',
  logo: null,
  background: null,
  backgroundStrength: BACKGROUND_STRENGTH.default
}

const BRAND_IMAGE_FILE_RE: Record<BrandImageKind, RegExp> = {
  background: /^background-[0-9a-f]{16}\.(?:png|jpg|webp)$/,
  logo: /^logo-[0-9a-f]{16}\.png$/
}

/** A file name this feature wrote itself: anything else never reaches the disk. */
export const isBrandImageFile = (kind: BrandImageKind, value: unknown): value is string =>
  typeof value === 'string' && BRAND_IMAGE_FILE_RE[kind].test(value)

export function cleanBrandName(value: unknown): string {
  return typeof value === 'string'
    ? [...value.replace(/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/gu, ' ').replace(/\s+/g, ' ').trim()]
        .slice(0, BRAND_NAME_MAX)
        .join('')
        .trim()
    : ''
}

/** The stored value, with every damaged or foreign field back at its default. */
export function parseBranding(raw: null | string | undefined): Branding {
  let value: unknown = null

  try {
    value = JSON.parse(raw ?? 'null')
  } catch {
    // Damaged: the stock branding.
  }

  const { background, backgroundStrength, logo, name } = (value ?? {}) as Partial<Record<keyof Branding, unknown>>

  return {
    name: cleanBrandName(name),
    logo: isBrandImageFile('logo', logo) ? logo : null,
    background: isBrandImageFile('background', background) ? background : null,
    backgroundStrength:
      typeof backgroundStrength === 'number' && Number.isFinite(backgroundStrength)
        ? Math.min(BACKGROUND_STRENGTH.max, Math.max(BACKGROUND_STRENGTH.min, Math.round(backgroundStrength)))
        : BACKGROUND_STRENGTH.default
  }
}
