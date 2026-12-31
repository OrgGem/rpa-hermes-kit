import './branding-settings.css'

import { BACKGROUND_STRENGTH, BRAND_NAME_MAX, type BrandImageKind } from '@hermes/shared/branding'
import { useStore } from '@nanostores/react'
import { useRef, useState } from 'react'

import { BrandMark } from '@/components/brand-mark'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Slider } from '@/components/ui/slider'
import { useI18n } from '@/i18n'
import { BRAND_IMAGE_ACCEPT, prepareBrandImage } from '@/lib/brand-image-file'
import { triggerHaptic } from '@/lib/haptics'
import {
  $brandBackground,
  $branding,
  $brandName,
  brandImagesSupported,
  clearBrandImage,
  setBackgroundStrength,
  setBrandImage,
  setBrandName
} from '@/store/branding'
import { notifyError } from '@/store/notifications'
import { usePortalShell } from '@/store/shell-variant'

import { $artworkChoice, chooseArtwork, CUSTOM_ARTWORK, NO_ARTWORK } from '../redesign/artwork'

import { brandingCopy } from './branding-copy'
import { ListRow } from './primitives'
import { SETTING_IDS, settingElementId } from './settings-manifest'

const ids = SETTING_IDS.appearance
// The stock name, on purpose not from the catalog: the catalog already says the person's name.
const STOCK_NAME = 'Hermes'

const useBrandingCopy = () => brandingCopy(useI18n().locale)

/** Saved when the field is left or Enter is pressed: the whole app re-reads its copy on a new name. */
function BrandNameRow() {
  const copy = useBrandingCopy()
  const [title, description] = copy.name
  const name = useStore($brandName)
  const [draft, setDraft] = useState<null | string>(null)

  const commit = () => {
    if (draft !== null) {
      setBrandName(draft)
      setDraft(null)
    }
  }

  return (
    <ListRow
      action={
        <Input
          aria-label={title}
          maxLength={BRAND_NAME_MAX}
          onBlur={commit}
          onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
              event.preventDefault()
              commit()
            }
          }}
          placeholder={STOCK_NAME}
          value={draft ?? name}
        />
      }
      description={description}
      id={settingElementId(ids.brandName)}
      title={title}
    />
  )
}

interface PictureButtonProps {
  kind: BrandImageKind
  label: string
  onSaved?: () => void
}

function PictureButton({ kind, label, onSaved }: PictureButtonProps) {
  const copy = useBrandingCopy()
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)

  const pick = async (file: File) => {
    setBusy(true)

    try {
      await setBrandImage(kind, await prepareBrandImage(kind, file))
      onSaved?.()
    } catch (error) {
      notifyError(error, copy.failed)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button disabled={busy} onClick={() => input.current?.click()} size="sm" variant="secondary">
        {label}
      </Button>
      <input
        accept={BRAND_IMAGE_ACCEPT}
        aria-label={label}
        className="hidden"
        data-brand-image={kind}
        onChange={event => {
          const file = event.target.files?.[0]
          event.target.value = ''

          if (file) {
            void pick(file)
          }
        }}
        ref={input}
        type="file"
      />
    </>
  )
}

function BrandLogoRow() {
  const copy = useBrandingCopy()
  const [title, description] = copy.logo
  const { logo } = useStore($branding)

  return (
    <ListRow
      action={
        <div className="branding-actions">
          <BrandMark className="size-10" />
          <PictureButton kind="logo" label={logo ? copy.replace : copy.choose} />
          {logo && (
            <Button
              onClick={() => {
                triggerHaptic('selection')
                clearBrandImage('logo')
              }}
              size="sm"
              variant="ghost"
            >
              {copy.reset}
            </Button>
          )}
        </div>
      }
      description={description}
      id={settingElementId(ids.brandLogo)}
      title={title}
    />
  )
}

function BrandBackgroundRow() {
  const copy = useBrandingCopy()
  const [title, description] = copy.background
  const [strengthTitle, strengthDescription] = copy.strength
  const { background, backgroundStrength } = useStore($branding)
  const picture = useStore($brandBackground)
  const shown = useStore($artworkChoice) === CUSTOM_ARTWORK

  return (
    <>
      <ListRow
        action={
          <div className="branding-actions">
            {picture && <img alt="" className="branding-background-thumb" src={picture.url} />}
            {background && !shown && (
              <Button onClick={() => chooseArtwork(CUSTOM_ARTWORK)} size="sm" variant="secondary">
                {copy.show}
              </Button>
            )}
            <PictureButton
              kind="background"
              label={background ? copy.replace : copy.choose}
              onSaved={() => chooseArtwork(CUSTOM_ARTWORK)}
            />
            {background && (
              <Button
                onClick={() => {
                  triggerHaptic('selection')
                  clearBrandImage('background')

                  if (shown) {
                    $artworkChoice.set(NO_ARTWORK)
                  }
                }}
                size="sm"
                variant="ghost"
              >
                {copy.remove}
              </Button>
            )}
          </div>
        }
        description={description}
        id={settingElementId(ids.brandBackground)}
        title={title}
      />
      {background && shown && (
        <ListRow
          action={
            <div className="branding-actions">
              <Slider
                aria-label={strengthTitle}
                max={BACKGROUND_STRENGTH.max}
                min={BACKGROUND_STRENGTH.min}
                onChange={event => setBackgroundStrength(Number(event.target.value))}
                step={BACKGROUND_STRENGTH.step}
                value={backgroundStrength}
              />
              <span className="branding-strength">{backgroundStrength}%</span>
            </div>
          }
          description={strengthDescription}
          title={strengthTitle}
        />
      )}
    </>
  )
}

/** The app's own name and pictures, a run of rows for the Appearance page. The pictures are files the
 *  desktop app keeps, and only the redesigned shell has a canvas to paint a background on. */
export function BrandingRows() {
  const portal = usePortalShell()
  const pictures = brandImagesSupported()

  return (
    <>
      <BrandNameRow />
      {pictures && <BrandLogoRow />}
      {pictures && portal && <BrandBackgroundRow />}
    </>
  )
}
