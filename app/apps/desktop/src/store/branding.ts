/**
 * The app as the person named and dressed it: its name, logo and background picture
 * (Settings › Appearance). A machine-level preference beside the accent and the artwork; the pictures
 * are files the main process keeps, which this window loads as blob URLs.
 */

import {
  type BrandImageKind,
  type Branding,
  BRANDING_KEY,
  cleanBrandName,
  DEFAULT_BRANDING,
  parseBranding
} from '@hermes/shared/branding'
import { atom, computed } from 'nanostores'

import { brandText } from '@/lib/brand-text'
import { persistentAtom } from '@/lib/persisted'

export const $branding = persistentAtom<Branding>(BRANDING_KEY, DEFAULT_BRANDING, {
  decode: parseBranding,
  encode: value => (JSON.stringify(value) === JSON.stringify(DEFAULT_BRANDING) ? null : JSON.stringify(value))
})

/** The person's name for the app, or empty while it keeps its own. */
export const $brandName = computed($branding, branding => branding.name)

/** Fixed wording (a page's name) saying the app's name as the person set it, at the time of the call. */
export const appText = (text: string): string => brandText(text, $brandName.get())

const patchBranding = (patch: Partial<Branding>) => $branding.set({ ...$branding.get(), ...patch })

export const setBrandName = (name: string) => patchBranding({ name: cleanBrandName(name) })
export const setBackgroundStrength = (backgroundStrength: number) => patchBranding({ backgroundStrength })

/** Pictures are files on this computer, so only the app itself can keep them. */
export const brandImagesSupported = () => Boolean(window.hermesDesktop?.branding)

export async function setBrandImage(kind: BrandImageKind, image: Blob): Promise<void> {
  const bridge = window.hermesDesktop?.branding

  if (!bridge) {
    throw new Error('branding pictures need the desktop app')
  }

  patchBranding({ [kind]: await bridge.saveImage(kind, new Uint8Array(await image.arrayBuffer())) })
}

export const clearBrandImage = (kind: BrandImageKind) => patchBranding({ [kind]: null })

export interface BrandImage {
  url: string
  width: number
  height: number
}

async function loadImage(kind: BrandImageKind, file: string): Promise<BrandImage | null> {
  const bytes = await window.hermesDesktop?.branding?.readImage(kind, file)

  if (!bytes) {
    return null
  }

  const url = URL.createObjectURL(new Blob([new Uint8Array(bytes)]))
  const image = new Image()
  image.src = url

  try {
    await image.decode()

    return { url, width: image.naturalWidth, height: image.naturalHeight }
  } catch {
    URL.revokeObjectURL(url)

    return null
  }
}

/** The stored picture as this window draws it: `undefined` while it loads, null without one. */
function brandImage(kind: BrandImageKind) {
  const $image = atom<BrandImage | null | undefined>($branding.get()[kind] ? undefined : null)
  const $file = computed($branding, branding => branding[kind])

  $file.subscribe(file => {
    const show = (next: BrandImage | null) => {
      const previous = $image.get()

      if ($file.get() !== file) {
        return
      }

      $image.set(next)

      if (previous) {
        URL.revokeObjectURL(previous.url)
      }
    }

    if (file) {
      void loadImage(kind, file)
        .catch(() => null)
        .then(show)
    } else {
      show(null)
    }
  })

  return $image
}

export const $brandLogo = brandImage('logo')
export const $brandBackground = brandImage('background')

/** main.tsx: the window is titled with the person's name for the app; Electron mirrors it natively. */
export function installBrandTitle(): () => void {
  const stock = document.title

  return $brandName.subscribe(name => {
    document.title = name || stock
  })
}
