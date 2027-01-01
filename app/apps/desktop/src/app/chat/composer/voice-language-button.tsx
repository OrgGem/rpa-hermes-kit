import { useStore } from '@nanostores/react'

import { $apiRequestScope } from '@/api/client'
import { useHermesConfigRecord } from '@/app/hooks/use-config-record'
import { useSettingSave } from '@/components/assistant-ui/use-setting-save'
import { Button } from '@/components/ui/button'
import { Tip } from '@/components/ui/tooltip'
import { useI18n } from '@/i18n'
import { cn } from '@/lib/utils'

import { GHOST_ICON_BTN } from './control-classes'
import { useComposerScope } from './scope'

const SETTING_KEY = 'stt.language'

/** The language you speak (`stt.language` of this chat's agent), beside the mic: one click moves between
 *  Vietnamese and English. Each recording reads the setting, so it counts from the next one. */
export function VoiceLanguageButton({ disabled }: { disabled: boolean }) {
  const { locale, t } = useI18n()
  const scope = useComposerScope()
  const ambient = useStore($apiRequestScope)

  // The owner a dictation from this composer is sent to.
  const owner = {
    connectionId: scope.connectionId || ambient.connectionId || '',
    profile: scope.profile || ambient.profile || ''
  }

  const { data: config, refetch } = useHermesConfigRecord(owner)
  const { change, value } = useSettingSave({ fields: undefined, owner, refetch, settingKey: SETTING_KEY })
  const saved = (config?.stt as undefined | { language?: unknown })?.language
  const current = String(value ?? saved ?? '')
  const next = current === 'vi' ? 'en' : 'vi'
  const names = new Intl.DisplayNames(locale, { type: 'language' })
  const label = t.composer.speakLanguage(names.of(next) ?? next)

  return (
    <Tip hoverable label={label} placement="control">
      <Button
        aria-label={label}
        className={cn(GHOST_ICON_BTN, 'text-[0.6875rem] font-semibold')}
        data-language={current}
        data-slot="voice-language"
        disabled={disabled || !config}
        onClick={() => change(next)}
        size="icon"
        type="button"
        variant="ghost"
      >
        {config && (current || 'auto').toUpperCase()}
      </Button>
    </Tip>
  )
}
