// The window's background: the theme's plain canvas, or the person's own picture (Settings ›
// Appearance). portal-artwork.css paints it; this module decides which one and mirrors it onto <html>.
import { computed } from 'nanostores'

import { persistentAtom } from '@/lib/persisted'
import { $brandBackground, $branding, type BrandImage } from '@/store/branding'
import { $portalShell } from '@/store/shell-variant'

/** No picture: the canvas colour alone. */
export const NO_ARTWORK = 'none'

/** The person's own picture (store/branding.ts), on whichever theme is on. */
export const CUSTOM_ARTWORK = 'custom'

export type ArtworkChoice = typeof CUSTOM_ARTWORK | typeof NO_ARTWORK

export const ARTWORK_CHOICE_KEY = 'hermes.desktop.portalArtwork.v1'

/** Earlier builds stored the name of a drawn artwork here; those no longer ship and read as none. */
export const $artworkChoice = persistentAtom<ArtworkChoice>(ARTWORK_CHOICE_KEY, NO_ARTWORK, {
  decode: raw => (raw === CUSTOM_ARTWORK ? CUSTOM_ARTWORK : NO_ARTWORK),
  encode: value => value
})

export function chooseArtwork(artwork: ArtworkChoice): void {
  $artworkChoice.set(artwork)
}

/** The rails and status bar show this much more of the picture than the panels do, never all of it:
 *  their labels sit straight on it. */
const RAIL_EXTRA = 20
const RAIL_MAX = 85
/** A conversation shows this share of what the other panels show. */
const CONVERSATION_SHARE = 0.7

/** The person's picture as portal-artwork.css reads it: its address, its size, and the veils over it.
 *  The panels lie on the already veiled canvas, so theirs make up the rest of the way to `strength`. */
function paintPicture(root: HTMLElement, picture: BrandImage | null | undefined, strength: number): void {
  const rail = Math.min(RAIL_MAX, strength + RAIL_EXTRA)
  const veil = (visible: number) => `${(100 - visible).toFixed(1)}%`
  const values = picture && {
    '--brand-background': `url("${picture.url}")`,
    '--brand-background-w': String(picture.width),
    '--brand-background-h': String(picture.height),
    '--brand-veil-canvas': veil(rail),
    '--brand-veil-panel': veil((100 * strength) / rail),
    '--brand-veil-conversation': veil((100 * CONVERSATION_SHARE * strength) / rail)
  }

  root.toggleAttribute('data-brand-background', Boolean(values))

  for (const name of [
    '--brand-background',
    '--brand-background-w',
    '--brand-background-h',
    '--brand-veil-canvas',
    '--brand-veil-panel',
    '--brand-veil-conversation'
  ] as const) {
    if (values) {
      root.style.setProperty(name, values[name])
    } else {
      root.style.removeProperty(name)
    }
  }
}

/** Mirrors the choice onto `<html data-artwork-dark/-light>` before the first paint. Classic windows
 *  get none. */
export function installArtworkAttributes(root: HTMLElement = document.documentElement): () => void {
  return computed(
    [$portalShell, $artworkChoice, $brandBackground, $branding],
    (portal, choice, picture, { backgroundStrength }) => ({
      backgroundStrength,
      picture: portal && choice === CUSTOM_ARTWORK ? picture : null,
      portal
    })
  ).subscribe(({ backgroundStrength, picture, portal }) => {
    paintPicture(root, picture, backgroundStrength)

    if (portal) {
      root.dataset.artworkDark = root.dataset.artworkLight = picture ? CUSTOM_ARTWORK : NO_ARTWORK
    } else {
      delete root.dataset.artworkDark
      delete root.dataset.artworkLight
    }
  })
}
