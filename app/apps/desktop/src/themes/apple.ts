import { EMOJI_FALLBACK, THAI_SANS_FALLBACK } from './font-stacks'
import type { DesktopTheme } from './types'

/** The system's own face where it exists (San Francisco on macOS and iOS); Inter, bundled with the
 *  app, everywhere else. San Francisco itself cannot be redistributed. */
export const APPLE_SANS = `-apple-system, BlinkMacSystemFont, "Inter", ${THAI_SANS_FALLBACK}, system-ui, sans-serif, ${EMOJI_FALLBACK}`

/** The default look: neutral greys, one blue, system type. The redesigned shell draws its surfaces
 *  from app/redesign/tokens; this palette feeds everything that reads the theme's seeds. */
export const appleTheme: DesktopTheme = {
  name: 'apple',
  label: 'Apple',
  description: 'Neutral surfaces, system type and a single blue accent',
  colors: {
    background: '#ffffff',
    foreground: '#1d1d1f',
    card: '#ffffff',
    cardForeground: '#1d1d1f',
    muted: '#f0f0f3',
    mutedForeground: '#6e6e73',
    popover: '#ffffff',
    popoverForeground: '#1d1d1f',
    primary: '#0071e3',
    primaryForeground: '#ffffff',
    secondary: '#ececef',
    secondaryForeground: '#1d1d1f',
    accent: '#ececef',
    accentForeground: '#1d1d1f',
    border: '#dcdce0',
    input: '#c9c9ce',
    ring: '#0071e3',
    destructive: '#d70015',
    destructiveForeground: '#ffffff',
    sidebarBackground: '#f5f5f7',
    sidebarBorder: '#e3e3e7',
    userBubble: '#ececef',
    userBubbleBorder: '#ececef'
  },
  darkColors: {
    background: '#1c1c1e',
    foreground: '#f5f5f7',
    card: '#2c2c2e',
    cardForeground: '#f5f5f7',
    muted: '#2c2c2e',
    mutedForeground: '#a1a1a6',
    popover: '#2c2c2e',
    popoverForeground: '#f5f5f7',
    primary: '#409cff',
    primaryForeground: '#0b1a2b',
    secondary: '#3a3a3c',
    secondaryForeground: '#f5f5f7',
    accent: '#3a3a3c',
    accentForeground: '#f5f5f7',
    border: '#38383a',
    input: '#48484a',
    ring: '#409cff',
    destructive: '#ff6961',
    destructiveForeground: '#2b0b09',
    sidebarBackground: '#252527',
    sidebarBorder: '#323234',
    userBubble: '#3a3a3c',
    userBubbleBorder: '#3a3a3c'
  },
  typography: {
    fontSans: APPLE_SANS,
    fontUrl: '',
    lineHeight: '1.5',
    letterSpacing: '0'
  },
  // `--portal-skin-window` is the redesigned shell's window canvas (rails and band).
  customCSS: `
    :root {
      --ui-bg-chrome: var(--theme-background-seed);
      --ui-bg-elevated: var(--theme-elevated-seed);
      --portal-skin-window: #ececef;
    }
    :root.dark {
      --portal-skin-window: #161617;
    }
  `
}
