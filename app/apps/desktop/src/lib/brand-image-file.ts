// Prepares a picture the person picked for the app's branding: whatever the browser can decode
// (SVG and GIF included) becomes one still bitmap of a sensible size, so nothing but pixels is kept.
import type { BrandImageKind } from '@hermes/shared/branding'

export const BRAND_IMAGE_ACCEPT = 'image/png,image/jpeg,image/webp,image/svg+xml,image/gif,image/avif,image/bmp'

/** The app icon's grid: Windows and Linux ask for up to 256px, the Dock for 512. */
const LOGO_SIZE = 512
/** The longer side of a stored background: sharp on a 1440p window, a couple of MB at most. */
const BACKGROUND_MAX_SIDE = 2560
const BACKGROUND_QUALITY = 0.88

async function decode(file: Blob): Promise<HTMLImageElement> {
  const url = URL.createObjectURL(file)
  const image = new Image()
  image.src = url

  try {
    await image.decode()

    return image
  } finally {
    URL.revokeObjectURL(url)
  }
}

function render(width: number, height: number, draw: (context: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(width))
  canvas.height = Math.max(1, Math.round(height))
  const context = canvas.getContext('2d')

  if (!context) {
    throw new Error('no canvas')
  }

  context.imageSmoothingQuality = 'high'
  draw(context)

  return canvas
}

const encode = (canvas: HTMLCanvasElement, type: string, quality?: number) =>
  new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(blob => (blob ? resolve(blob) : reject(new Error('picture could not be encoded'))), type, quality)
  )

/** A logo is centred on a transparent square; a background keeps its shape. Rejects what is not a picture. */
export async function prepareBrandImage(kind: BrandImageKind, file: Blob): Promise<Blob> {
  const image = await decode(file)
  // An SVG may carry no size of its own.
  const width = image.naturalWidth || LOGO_SIZE
  const height = image.naturalHeight || LOGO_SIZE

  if (kind === 'logo') {
    const scale = LOGO_SIZE / Math.max(width, height)
    const [w, h] = [width * scale, height * scale]

    return encode(
      render(LOGO_SIZE, LOGO_SIZE, context =>
        context.drawImage(image, (LOGO_SIZE - w) / 2, (LOGO_SIZE - h) / 2, w, h)
      ),
      'image/png'
    )
  }

  const scale = Math.min(1, BACKGROUND_MAX_SIDE / Math.max(width, height))

  return encode(
    render(width * scale, height * scale, context => context.drawImage(image, 0, 0, width * scale, height * scale)),
    'image/webp',
    BACKGROUND_QUALITY
  )
}
