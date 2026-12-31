import { useStore } from '@nanostores/react'

import { cn } from '@/lib/utils'
import { $brandLogo } from '@/store/branding'

import { BrandGlyph } from './brand-glyph'

/** The app's badge: the person's own logo when they set one (store/branding.ts), else the mark on the
 *  app icon's rounded tile. Size via className (default size-14). */
export function BrandMark({ className, ...props }: React.ComponentProps<'span'>) {
  const logo = useStore($brandLogo)

  return (
    <span className={cn('inline-flex size-14 shrink-0 items-center justify-center', className)} {...props}>
      {logo && <img alt="" className="size-full object-contain" src={logo.url} />}
      {logo === null && (
        <span className="brand-tile">
          <BrandGlyph className="size-full" />
        </span>
      )}
    </span>
  )
}
