import type { ComponentProps } from 'react'

import { cn } from '@/lib/utils'

import { ActivityIndicator } from './activity-indicator'

interface LoaderProps extends Omit<ComponentProps<'div'>, 'children'> {
  label?: string
}

/** The activity wheel for a page or panel waiting on something. `className` sizes its box; the wheel
 *  itself stays small in a large one. */
export function Loader({ className, label = 'Loading', role = 'status', ...props }: LoaderProps) {
  return (
    <div
      {...props}
      aria-label={props['aria-label'] ?? label}
      className={cn('inline-grid size-10 place-items-center text-(--ui-text-tertiary)', className)}
      role={role}
    >
      <ActivityIndicator className="size-full max-h-7 max-w-7" />
    </div>
  )
}
