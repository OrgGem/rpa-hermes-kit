// Applies the person's branding (shared/src/branding.ts) to what the main process owns: the name on
// a new window, the taskbar / Dock icon and the tray. Everything inside a window is the renderer's.
import { app, BrowserWindow, ipcMain, nativeImage } from 'electron'

import { type Branding, BRANDING_KEY, parseBranding } from '../../shared/src/branding'

import { brandImagePath, pruneBrandImages, readBrandImage, saveBrandImage } from './brand-images'

const STOCK_NAME = 'Hermes'

interface Options {
  /** The directory of the machine's UI preferences store. */
  root: string
  values: Record<string, string> | undefined
  /** The app icon now, the person's logo first. */
  getIconPath: () => string | undefined
  /** What the Dock shows without a logo; null leaves the bundle's own icon alone. */
  getStockDockIconPath: () => null | string | undefined
  /** The name or the icon changed: refresh whatever else shows them. */
  onChange: () => void
}

export function createNativeBranding(options: Options) {
  let branding: Branding = parseBranding(options.values?.[BRANDING_KEY])

  const logoPath = () => brandImagePath(options.root, 'logo', branding.logo)

  const applyDockIcon = () => {
    const icon = logoPath() ?? options.getStockDockIconPath()

    if (icon) {
      app.dock?.setIcon(icon)
    }
  }

  const applyIcon = () => {
    const icon = nativeImage.createFromPath(options.getIconPath() ?? '')

    if (icon.isEmpty()) {
      return
    }

    if (process.platform === 'darwin') {
      applyDockIcon()

      return
    }

    for (const window of BrowserWindow.getAllWindows()) {
      if (!window.isDestroyed()) {
        window.setIcon(icon)
      }
    }
  }

  ipcMain.handle('hermes:branding:save-image', (_event, kind, bytes) => saveBrandImage(options.root, kind, bytes))
  ipcMain.handle('hermes:branding:read-image', (_event, kind, file) => readBrandImage(options.root, kind, file))

  return {
    name: () => branding.name || STOCK_NAME,
    logoPath,
    applyPreferences: (values: Record<string, string>) => {
      const previous = branding
      branding = parseBranding(values[BRANDING_KEY])

      if (previous.logo !== branding.logo) {
        applyIcon()
      }

      if (previous.logo !== branding.logo || previous.name !== branding.name) {
        options.onChange()
      }
    },
    /** Once per launch, before any window can store a new picture. */
    prune: () => pruneBrandImages(options.root, branding)
  }
}
