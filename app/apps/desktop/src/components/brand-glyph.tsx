/** The app's mark: an H of two pills and their link, drawn in `currentColor`. The same drawing is in
 *  the app icon (scripts/generate_app_icons.py) and in lib/boot-failure.ts. */
export function BrandGlyph({ className }: { className?: string }) {
  return (
    <svg aria-hidden="true" className={className} fill="currentColor" viewBox="0 0 24 24">
      <rect height="13" rx="1.7" width="3.4" x="6.3" y="5.5" />
      <rect height="13" rx="1.7" width="3.4" x="14.3" y="5.5" />
      <rect height="3.2" width="6" x="9" y="10.4" />
    </svg>
  )
}
