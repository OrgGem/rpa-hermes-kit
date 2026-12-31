import { cn } from '@/lib/utils'

import { ActivityIndicator } from './activity-indicator'

interface GlyphSpinnerProps {
  ariaLabel?: string
  className?: string
  /** Freeze the animation while the spinner stays mounted — for a caller that
   *  keeps it in the tree through a fade-out and does not want it animating
   *  once it is no longer the thing being waited on. */
  paused?: boolean
}

/** The activity wheel at the size of one glyph of the text it sits in, coloured by it. */
export function GlyphSpinner({ ariaLabel = 'Loading', className, paused = false }: GlyphSpinnerProps) {
  return (
    <span
      aria-label={ariaLabel}
      className={cn('inline-flex items-center justify-center leading-none', className)}
      role="status"
    >
      <ActivityIndicator className="size-[1em] shrink-0" paused={paused} />
    </span>
  )
}
