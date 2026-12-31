import { useEffect, useRef } from 'react'

import { usePaneVisible, useSplitVisible } from '@/components/pane-shell/pane-visibility'
import { type CompositorStepAnimationHandle, createCompositorStepAnimation } from '@/lib/shared-activity-clock'
import { cn } from '@/lib/utils'

const SPOKES = 8
const TURN_MS = 800

interface ActivityIndicatorProps {
  className?: string
  /** Freeze it while it stays mounted (a fade-out). */
  paused?: boolean
}

/**
 * The system-style activity wheel: eight spokes fading round, turned one spoke at a time. The turn is
 * one compositor-only Web Animation, so it costs no timer, no style recalculation and no re-render,
 * and it parks while its pane or window is hidden. Decorative: the caller names what it waits on.
 */
export function ActivityIndicator({ className, paused = false }: ActivityIndicatorProps) {
  const paneVisible = usePaneVisible()
  const splitVisible = useSplitVisible()
  const visible = paneVisible && splitVisible
  const wheelRef = useRef<HTMLSpanElement | null>(null)
  const handleRef = useRef<CompositorStepAnimationHandle | null>(null)
  const pausedRef = useRef(paused)
  pausedRef.current = paused

  useEffect(() => {
    const wheel = wheelRef.current

    if (!wheel || !visible) {
      return
    }

    const handle = createCompositorStepAnimation({
      durationMs: TURN_MS,
      initialPaused: pausedRef.current,
      keyframes: [{ transform: 'rotate(0deg)' }, { transform: 'rotate(360deg)' }],
      observe: wheel,
      steps: SPOKES,
      target: wheel
    })
    handleRef.current = handle

    return () => {
      handleRef.current = null
      handle.dispose()
    }
  }, [visible])

  useEffect(() => {
    handleRef.current?.setPaused(paused)
  }, [paused])

  return (
    <span aria-hidden="true" className={cn('inline-block size-4', className)} data-slot="activity-indicator" ref={wheelRef}>
      <svg className="block size-full" fill="currentColor" viewBox="0 0 24 24">
        {Array.from({ length: SPOKES }, (_, index) => (
          <rect
            height="6.4"
            key={index}
            opacity={0.18 + 0.82 * ((index + 1) / SPOKES) ** 1.6}
            rx="1.15"
            transform={`rotate(${(index * 360) / SPOKES} 12 12)`}
            width="2.3"
            x="10.85"
            y="1.4"
          />
        ))}
      </svg>
    </span>
  )
}
