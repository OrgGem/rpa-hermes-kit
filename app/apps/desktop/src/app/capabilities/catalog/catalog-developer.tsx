import type { ReactNode } from 'react'

import { useI18n } from '@/i18n'

/** The page's own management actions, at the foot of every catalog. */
export function CatalogDeveloper({ actions }: { actions?: ReactNode }) {
  const { t } = useI18n()

  if (!actions) {
    return null
  }

  return (
    <section data-catalog-section="developer">
      <header className="catalog-section-heading"><h2>{t.catalog.developer.heading}</h2></header>
      <div className="catalog-developer-management">{actions}</div>
    </section>
  )
}
