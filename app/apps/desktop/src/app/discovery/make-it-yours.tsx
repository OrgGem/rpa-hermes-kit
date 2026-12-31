import { useStore } from '@nanostores/react'
import { useId } from 'react'

import { useI18n } from '@/i18n'
import { triggerHaptic } from '@/lib/haptics'
import { recordIaAction } from '@/store/ia-metrics'
import { themeModePick } from '@/store/ia-metrics-contract'
import { $visibleAccent, pickPortalAccent, PORTAL_ACCENTS } from '@/store/portal-accent'
import { $portalDensity, PORTAL_DENSITIES, setPortalDensity } from '@/store/portal-density'
import { useTheme } from '@/themes/context'

import { appearanceAdvancedCopy } from '../settings/appearance-advanced-copy'

import { CustomAccentSwatch } from './custom-accent-swatch'
import { useFirstTimeCopy } from './first-time-copy'
// Automatic follows the OS (`prefers-color-scheme`), the default for someone who has never picked.
const MODES = ['system', 'light', 'dark'] as const

/**
 * "Make it yours" (Figma 18695:18059): eight colours, automatic / light / dark, and comfortable
 * or compact spacing. Shared across
 * first-time onboarding, returning-user splash, and Settings › Appearance.
 */
export function MakeItYours() {
  const { locale, t } = useI18n()
  const copy = useFirstTimeCopy().splash.theme
  const [spacingTitle] = appearanceAdvancedCopy(locale).density
  const spacingLabels = {
    comfortable: t.settings.appearance.sessionDensityComfortable,
    compact: t.settings.appearance.sessionDensityCompact
  }
  const { mode, setMode } = useTheme()
  const density = useStore($portalDensity)
  const group = useId()

  return (
    <div className="discovery-welcome-card discovery-theme-controls">
      <div className="discovery-theme-controls-row">
        <AccentSwatches legend={copy.color} />
        <fieldset className="discovery-theme-modes">
          <legend className="sr-only">{t.settings.appearance.colorMode}</legend>
          {MODES.map(option => (
            <label className="discovery-theme-mode" key={option}>
              <input
                checked={mode === option}
                className="sr-only"
                name={`${group}-mode`}
                onChange={() => {
                  triggerHaptic('crisp')
                  setMode(option)
                  const pick = themeModePick(option)
                  if (pick) {
                    recordIaAction(pick)
                  }
                }}
                type="radio"
                value={option}
              />
              <span>{t.settings.modeOptions[option].label}</span>
            </label>
          ))}
        </fieldset>
      </div>
      <div className="discovery-theme-density-row">
        <span className="discovery-theme-density-label">{spacingTitle}</span>
        <fieldset className="discovery-theme-modes">
          <legend className="sr-only">{spacingTitle}</legend>
          {PORTAL_DENSITIES.map(value => (
            <label className="discovery-theme-mode" key={value}>
              <input
                checked={density === value}
                className="sr-only"
                name={`${group}-density`}
                onChange={() => {
                  triggerHaptic('crisp')
                  setPortalDensity(value)
                }}
                type="radio"
                value={value}
              />
              <span>{spacingLabels[value]}</span>
            </label>
          ))}
        </fieldset>
      </div>
    </div>
  )
}

/** The accent swatches, shared by Make it yours and Settings › Appearance › Accent. */
export function AccentSwatches({ legend }: { legend: string }) {
  const copy = useFirstTimeCopy().splash.theme
  const accent = useStore($visibleAccent)
  const group = useId()

  return (
    <fieldset className="discovery-theme-colors">
      <legend className="sr-only">{legend}</legend>
      {PORTAL_ACCENTS.map(color => (
        <label className="discovery-theme-color" data-accent={color} key={color} title={copy.colors[color]}>
          <input
            aria-label={copy.colors[color]}
            checked={accent === color}
            className="sr-only"
            name={`${group}-color`}
            onChange={() => {
              triggerHaptic('crisp')
              pickPortalAccent(color)
            }}
            type="radio"
            value={color}
          />
          <span aria-hidden className="discovery-theme-swatch" />
        </label>
      ))}
      <CustomAccentSwatch />
    </fieldset>
  )
}
