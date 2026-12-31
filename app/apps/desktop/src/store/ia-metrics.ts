/** The sidebar and settings counterpart of store/desktop-metrics.ts: named actions, and recorders that keep nothing. */
import type { DesktopActionVia } from './desktop-metrics'
import type { IaAction } from './ia-metrics-contract'

export function recordIaAction(_action: IaAction, _via: DesktopActionVia = 'click'): void {}

/** The recorder for an operation whose outcome arrives later. */
export function captureIaRecorder(_via: DesktopActionVia = 'state'): (action: IaAction) => void {
  return () => undefined
}
