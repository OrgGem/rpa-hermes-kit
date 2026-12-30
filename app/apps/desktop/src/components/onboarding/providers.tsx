import { RowButton } from '@/components/ui/row-button'
import { useI18n } from '@/i18n'
import { Check, ChevronRight, Terminal } from '@/lib/icons'
import { PROVIDER_DISPLAY_NAMES } from '@/lib/model-status-label'
import type { OAuthProvider } from '@/types/hermes'

// Titles live in PROVIDER_DISPLAY_NAMES (shared with the model pill); this is only the order.
const PROVIDER_ORDER: Record<string, number> = {
  'internal-llm': -1,
  'openai-codex': 0,
  anthropic: 1,
  'google-ai-ultra': 2,
  'claude-code': 3
}

export const providerTitle = (p: OAuthProvider) => PROVIDER_DISPLAY_NAMES[p.id] ?? p.name
const orderOf = (p: OAuthProvider) => PROVIDER_ORDER[p.id] ?? 99

export const sortProviders = (providers: OAuthProvider[]) =>
  [...providers].sort((a, b) => orderOf(a) - orderOf(b) || a.name.localeCompare(b.name))

function ConnectedTag() {
  const { t } = useI18n()

  return (
    <span className="inline-flex items-center gap-1 bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
      <Check className="size-3" />
      {t.onboarding.connected}
    </span>
  )
}

const PROVIDER_ROW_CLASS =
  'group flex w-full items-center justify-between gap-3 rounded-[6px] px-3 py-2.5 text-left transition-colors hover:bg-(--ui-control-hover-background)'

/** Quick-key row for API-key providers (Fireworks leads the expanded list after Nous, OpenRouter further down). */
export function KeyProviderRow({ onClick, pitch, title }: { onClick: () => void; pitch: string; title: string }) {
  return (
    <RowButton className={PROVIDER_ROW_CLASS} onClick={onClick}>
      <div className="min-w-0">
        <span className="text-[length:var(--conversation-text-font-size)] font-semibold">{title}</span>
        <p className="mt-1 text-xs leading-5 text-muted-foreground">{pitch}</p>
      </div>
      <ChevronRight className="size-4 text-muted-foreground transition group-hover:text-foreground" />
    </RowButton>
  )
}

/** Onboarding row for the managed local runtime: no account, no key — the
 *  destination is the Local Models pane where install/download live. */
export function LocalModelsProviderRow({ onClick }: { onClick: () => void }) {
  const { t } = useI18n()

  return (
    <KeyProviderRow onClick={onClick} pitch={t.onboarding.localModelsPitch} title={t.onboarding.localModelsTitle} />
  )
}

/** Signed-in account email for a provider row, from the status the backend
 *  reports. Falls back to an email-shaped source label. */
/** Signed in: a token that is no free-tier identity, and for an external CLI a login that is actually there. */
export function providerSignedIn(provider: Pick<OAuthProvider, 'status'>): boolean {
  const status = provider.status

  return Boolean(status?.logged_in) && status?.free_tier !== true && status?.auth_verified !== false
}

export function connectedAccountEmail(provider: Pick<OAuthProvider, 'status'>): null | string {
  const direct = provider.status?.email?.trim() || provider.status?.account_email?.trim()

  if (direct) {
    return direct
  }

  const label = provider.status?.source_label?.trim()

  return label && label.includes('@') ? label : null
}

export function ProviderRow({
  onSelect,
  provider
}: {
  onSelect: (provider: OAuthProvider) => void
  provider: OAuthProvider
}) {
  const { t } = useI18n()
  const loggedIn = providerSignedIn(provider)
  const Trail = provider.flow === 'external' && !provider.cli_login ? Terminal : ChevronRight
  const email = connectedAccountEmail(provider)

  return (
    <RowButton className={PROVIDER_ROW_CLASS} onClick={() => onSelect(provider)}>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-[length:var(--conversation-text-font-size)] font-semibold">
            {!loggedIn && provider.sign_in_label ? provider.sign_in_label : providerTitle(provider)}
          </span>
          {loggedIn ? <ConnectedTag /> : null}
        </div>
        {loggedIn && email ? <p className="mt-0.5 truncate text-xs font-medium text-foreground/85">{email}</p> : null}
        <p className="mt-1 text-xs leading-5 text-muted-foreground">
          {(loggedIn && provider.subtitle) ||
            (provider.cli_login ? t.onboarding.cliSignIn.rowSubtitle : t.onboarding.flowSubtitles[provider.flow])}
        </p>
      </div>
      <Trail className="size-4 text-muted-foreground transition group-hover:text-foreground" />
    </RowButton>
  )
}
