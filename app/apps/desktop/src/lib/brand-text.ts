// The app's own name inside its copy. Every catalog and copy module writes "Hermes"; once the person
// gives the app a name (store/branding.ts) the same copy says that name instead.
import { isRecord } from '@hermes/shared/i18n'

/** The product's names, except the ones that name something else the person can look up or open. */
const PRODUCT_NAME_RE = /\bHermes(?: Agent| Desktop)?\b(?! (?:Bench|CLI|Cloud|Light|Mobile|Portal)\b)/g

// Marks a "Hermes" that arrived as an argument (a chat title, a file): the person's words, kept as is.
const KEEP = '\u2063'
const shield = (value: unknown) =>
  typeof value === 'string' ? value.replaceAll('Hermes', `Her${KEEP}mes`) : value

export const brandText = (text: string, name: string): string =>
  name ? text.replace(PRODUCT_NAME_RE, () => name) : text

const branded = new WeakMap<object, { name: string; value: unknown }>()

/** `copy` with the app's name put in, however it nests. Memoized, so an unchanged name answers the same object. */
export function brandCopy<T>(copy: T, name: string): T {
  if (!name) {
    return copy
  }

  if (typeof copy === 'string') {
    return brandText(copy, name) as T
  }

  if (typeof copy !== 'function' && !Array.isArray(copy) && !isRecord(copy)) {
    return copy
  }

  const cached = branded.get(copy as object)

  if (cached?.name === name) {
    return cached.value as T
  }

  let value: unknown

  if (typeof copy === 'function') {
    value = (...args: unknown[]) => {
      const result: unknown = copy(...args.map(shield))

      return typeof result === 'string' ? brandText(result, name).replaceAll(KEEP, '') : brandCopy(copy(...args), name)
    }
  } else if (Array.isArray(copy)) {
    value = copy.map(item => brandCopy<unknown>(item, name))
  } else {
    value = Object.fromEntries(Object.entries(copy as object).map(([key, item]) => [key, brandCopy<unknown>(item, name)]))
  }

  branded.set(copy as object, { name, value })

  return value as T
}
