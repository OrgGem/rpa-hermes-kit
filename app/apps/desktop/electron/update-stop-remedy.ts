/** Name the stop the updater already recorded, instead of a bare "exit 1" dialog. */

const UPDATES_GUIDE = 'https://hermes-agent.nousresearch.com/docs/getting-started/updating'
export const ROLLBACK_GUIDE = `${UPDATES_GUIDE}#rolling-back-to-an-older-release`

export interface UpdateStopExplanation {
  /** Dialog headline: says what happened to the install, not that it "failed". */
  message: string
  /** Dialog body: the stop, why it is the whole story, and where the way out is. */
  detail: string
}

/**
 * What each recorded stop means for the user, where the receipt alone is enough
 * to say it. Kept to the stops whose remedy the CLI already owns: a token with
 * no entry keeps the generic failure dialog rather than a guessed explanation.
 *
 * `downgrade_refused` is the refusal `hermes_cli/update_downgrade_guard.py`
 * prints before anything moves (the receipt records the exit, not that text), so
 * the remedy here is the one the guide names: follow the checkout's channel.
 */
const STOP_EXPLANATIONS: Record<string, UpdateStopExplanation> = {
  downgrade_refused: {
    message: 'Hermes kept your install: the offered release is older than it',
    detail:
      'The updater refused to move this install back to the release it offered, because that release predates the ' +
      'gateway runtime your session stores already use. Downgrading is unsupported, and nothing was changed: you are ' +
      'still on the version you had.\n\n' +
      'To follow this checkout instead of the release channel, run `hermes update --set-channel main`, or pick a ' +
      `channel in About ▸ Updates.\n\n${UPDATES_GUIDE}`
  },
  incompatible_saved_state: {
    message: 'Hermes kept your install: the target release cannot read saved state',
    detail:
      'The updater refused to move this install because at least one profile holds saved-state features the target ' +
      'release does not support. Nothing was changed: you are still on the version you had.\n\n' +
      'Open the update log to see the affected profile and blocking features. Finish or clear that work first, ' +
      'pick a matching channel in About ▸ Updates, or restore a snapshot taken before the ' +
      `change.\n\n${ROLLBACK_GUIDE}`
  },
  state_compat_unverified: {
    message: 'Hermes kept your install: saved-state compatibility could not be verified',
    detail:
      'The updater stopped before changing this install because it could not inspect a profile state database or ' +
      'the target release to verify saved-state compatibility. Nothing was changed: you are still on the version ' +
      'you had.\n\n' +
      'Open the update log (or run `hermes update --check-state-compat` to check local profile databases) for the ' +
      `exact error, then resolve it before retrying or picking a channel in About ▸ Updates.\n\n${ROLLBACK_GUIDE}`
  }
}

export function explainUpdateStop(stopClass: string | null): UpdateStopExplanation | null {
  return stopClass === null
    ? null
    : Object.prototype.hasOwnProperty.call(STOP_EXPLANATIONS, stopClass)
      ? STOP_EXPLANATIONS[stopClass]
      : null
}
