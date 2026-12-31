// The logo and background pictures the person chose for the app, as files in `branding/` beside the
// machine's UI preferences store, whose branding value (shared/src/branding.ts) names them. A file is
// named after its content and never rewritten, so a window that still shows the previous picture
// keeps it; files no longer named are removed at the next launch.
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'

import { type BrandImageKind, type Branding, isBrandImageFile } from '../../shared/src/branding'

const BRAND_IMAGE_DIR = 'branding'
const MAX_BYTES: Record<BrandImageKind, number> = { background: 16 * 1024 * 1024, logo: 2 * 1024 * 1024 }

const isKind = (value: unknown): value is BrandImageKind => value === 'background' || value === 'logo'

/** The picture's type by its own bytes, never by what the renderer calls it. */
function imageExtension(bytes: Buffer): null | string {
  if (bytes.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) {
    return 'png'
  }

  if (bytes.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff]))) {
    return 'jpg'
  }

  return bytes.toString('latin1', 0, 4) === 'RIFF' && bytes.toString('latin1', 8, 12) === 'WEBP' ? 'webp' : null
}

export function brandImagePath(root: string, kind: BrandImageKind, file: null | string): null | string {
  return isBrandImageFile(kind, file) ? path.join(root, BRAND_IMAGE_DIR, file) : null
}

export async function saveBrandImage(root: string, kind: unknown, payload: unknown): Promise<string> {
  if (!isKind(kind) || !(payload instanceof Uint8Array)) {
    throw new Error('unsupported picture')
  }

  const bytes = Buffer.from(payload.buffer, payload.byteOffset, payload.byteLength)
  const file = `${kind}-${createHash('sha256').update(bytes).digest('hex').slice(0, 16)}.${imageExtension(bytes)}`
  const target = brandImagePath(root, kind, file)

  if (!target) {
    throw new Error('unsupported picture')
  }

  if (bytes.length > MAX_BYTES[kind]) {
    throw new Error('picture is too large')
  }

  const temp = `${target}.${process.pid}.${Date.now()}.tmp`

  await fs.promises.mkdir(path.dirname(target), { recursive: true })

  try {
    await fs.promises.writeFile(temp, bytes, { mode: 0o600 })
    await fs.promises.rename(temp, target)
  } catch (error) {
    await fs.promises.rm(temp, { force: true })

    throw error
  }

  return file
}

/** The stored picture's bytes, or null when it is gone. */
export async function readBrandImage(root: string, kind: unknown, file: unknown): Promise<null | Uint8Array> {
  const target = isKind(kind) ? brandImagePath(root, kind, file as null | string) : null

  return target ? fs.promises.readFile(target).catch(() => null) : null
}

/** Remove the pictures `branding` no longer names. Only files this module wrote. */
export async function pruneBrandImages(root: string, branding: Branding): Promise<void> {
  const dir = path.join(root, BRAND_IMAGE_DIR)
  const files = await fs.promises.readdir(dir).catch(() => [])

  await Promise.all(
    files
      .filter(file => isBrandImageFile('logo', file) || isBrandImageFile('background', file))
      .filter(file => file !== branding.logo && file !== branding.background)
      .map(file => fs.promises.rm(path.join(dir, file), { force: true }).catch(() => undefined))
  )
}
