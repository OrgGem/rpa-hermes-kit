import { useStore } from '@nanostores/react'
import { useMemo, useState } from 'react'

import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import type { BackupTransferTranslations } from '@/i18n/types_backup_transfer'
import { type TransferEndpoint } from '@/lib/agent-transfer'
import { backup } from '@/lib/hermes-cloud-agents'
import { Archive } from '@/lib/icons'
import { $activeConnectionId } from '@/store/connections'
import { notifyError } from '@/store/notifications'
import { $settingsScopeProfile } from '@/store/settings-scope'
import { usePortalShell } from '@/store/shell-variant'

import { useHostSupport } from '../hooks/use-host-support'

import { ListRow, SettingsContent, SettingsSection } from './primitives'
import { SettingsCard, SettingsOverview } from './settings-card'

type Copy = BackupTransferTranslations

/** Why a card's action is off on this machine, under the card's own help line. */
function UnavailableNote({ copy }: { copy: Copy }) {
  return <p className="mt-2 text-xs text-muted-foreground">{copy.unavailableHere}</p>
}

/** `hermes backup` of the whole Hermes home, saved to a file the user picks. Off, with the reason,
 *  where the backend has no config.yaml to copy (`unavailable`). */
function BackupCard({
  copy,
  owner,
  pending,
  unavailable
}: {
  copy: Copy
  owner: TransferEndpoint
  pending: boolean
  unavailable: boolean
}) {
  const [busy, setBusy] = useState(false)
  const [lastLine, setLastLine] = useState('')
  const [result, setResult] = useState<{ archive: string; saved: boolean } | null>(null)

  const run = async () => {
    setBusy(true)
    setResult(null)

    try {
      setResult(await backup(owner, setLastLine))
    } catch (error) {
      notifyError(error, copy.backupFailed)
    } finally {
      setBusy(false)
      setLastLine('')
    }
  }

  const redesign = usePortalShell()

  const action = (
    <Button disabled={busy || pending || unavailable} onClick={() => void run()} variant="secondary">
      {busy ? copy.backupRunning : copy.backup}
    </Button>
  )

  const statusNotes = (
    <>
      {unavailable && <UnavailableNote copy={copy} />}
      {busy && lastLine && <p className="mt-2 truncate font-mono text-xs text-muted-foreground">{lastLine}</p>}
      {result && (
        <p className="mt-2 text-xs text-muted-foreground">
          {result.saved ? copy.backupSaved : copy.backupKept(result.archive)}
        </p>
      )}
    </>
  )

  if (redesign) {
    return (
      <SettingsCard>
        <ListRow
          action={action}
          below={unavailable || (busy && lastLine) || result ? statusNotes : undefined}
          description={copy.backupHelp}
          title={copy.backupTitle}
        />
      </SettingsCard>
    )
  }

  return (
    <SettingsSection icon={Archive} title={copy.backupTitle}>
      <div className="flex items-start gap-3">
        <p className="min-w-0 flex-1 text-xs text-muted-foreground">{copy.backupHelp}</p>
        {action}
      </div>
      {statusNotes}
    </SettingsSection>
  )
}

/**
 * Settings ▸ Backup. Acts on the profile Settings is editing on the active connection; the mount site
 * keys it by that owner, so a scope switch remounts it.
 */
export function BackupSettings() {
  const { t } = useI18n()
  const copy = t.settings.backup
  const profile = useStore($settingsScopeProfile)
  const connectionId = useStore($activeConnectionId)
  const owner = useMemo(() => ({ connectionId, profile }), [connectionId, profile])
  const redesign = usePortalShell()
  // Until the machine answers whether it has a config.yaml to copy, the backup does not start.
  const support = useHostSupport(profile)
  const card = <BackupCard copy={copy} owner={owner} pending={support.pending} unavailable={!support.configFile} />

  return <SettingsContent>{redesign ? <SettingsOverview>{card}</SettingsOverview> : card}</SettingsContent>
}
