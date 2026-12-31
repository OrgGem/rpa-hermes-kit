/**
 * The names the app's buttons, panes and settings report themselves by, and recorders that keep nothing.
 *
 * Upstream counts these on an opted-in profile and shares the totals with Nous. This kit collects and
 * sends nothing: every recorder below is a no-op, with no state, storage or request behind it. The call
 * sites stay so that merging an upstream change does not conflict in every one of them.
 */

export type DesktopFeatureArea =
  | 'agents'
  | 'appearance_art_custom'
  | 'appearance_art_default'
  | 'appearance_art_none'
  | 'appearance_mode_auto'
  | 'appearance_mode_dark'
  | 'appearance_mode_light'
  | 'artifacts'
  | 'bot_mode'
  | 'browser_pane'
  | 'capabilities'
  | 'classic_sidebar'
  | 'command_center'
  | 'command_palette'
  | 'cron'
  | 'extension_page'
  | 'file_pane'
  | 'find_in_page'
  | 'interface_mode_advanced'
  | 'interface_mode_simple'
  | 'kanban'
  | 'messaging'
  | 'model_picker'
  | 'other'
  | 'profiles'
  | 'projects'
  | 'review_pane'
  | 'session_import'
  | 'session_picker'
  | 'session_search'
  | 'session_switcher'
  | 'settings_about'
  | 'settings_billing'
  | 'settings_config_advanced'
  | 'settings_config_appearance'
  | 'settings_config_browser'
  | 'settings_config_chat'
  | 'settings_config_memory'
  | 'settings_config_model'
  | 'settings_config_safety'
  | 'settings_config_voice'
  | 'settings_config_workspace'
  | 'settings_gateway'
  | 'settings_keybinds'
  | 'settings_keys'
  | 'settings_notifications'
  | 'settings_other'
  | 'settings_providers'
  | 'settings_sessions'
  | 'settings_vault'
  | 'sidebar_messaging_eligible'
  | 'sidebar_messaging_hidden'
  | 'sidebar_messaging_tooltip_shown'
  | 'simplified_sidebar'
  | 'skins'
  | 'starmap'
  | 'terminal_pane'
  | 'voice_conversation'
  | 'voice_dictation'
  | 'voice_read_aloud_on'
  | 'voice_read_aloud_played'
  | 'voice_wake_word_fired'
  | 'voice_wake_word_on'
  | 'webhooks'

export type DesktopFrictionKind =
  'backend_disconnect' | 'error_toast' | 'limit_card_shown' | 'notice_dismissed' | 'renderer_crash' | 'slow_frame'

/** notifyError's summary rules (store/notifications.ts) → category. */
export type ErrorToastCategory =
  | 'api_key_missing'
  | 'api_key_rejected'
  | 'disk_full'
  | 'gateway_auth_failed'
  | 'method_not_allowed'
  | 'microphone_permission'
  | 'other'
  | 'pool_slot_timeout'
  | 'restart_required'
  | 'rpc_out_of_sync'
  | 'storage_failure'
  | 'timeout'
  | 'unclassified'

export type DesktopNoticeId =
  | 'artifacts_partial_load'
  | 'background_queue_stuck'
  | 'backend_skew'
  | 'billing_banner'
  | 'billing_block'
  | 'build_discontinued'
  | 'client_behind'
  | 'composer_queue_stuck'
  | 'credits'
  | 'free_tier_notice'
  | 'gateway_error'
  | 'gui_skew'
  | 'install_method'
  | 'mcp_health'
  | 'model_warning'
  | 'other'
  | 'restored_draft'
  | 'runtime_not_ready'
  | 'session_compress'
  | 'terminal_backend'
  | 'tip'
  | 'update_available'
  | 'voice_live_unavailable'
  | 'voice_stop_hint'

export type SlowFrameBucket = '100ms_to_250ms' | '1s_to_5s' | '250ms_to_1s' | 'gte_5s'

export type DesktopFrictionDetail = DesktopNoticeId | ErrorToastCategory | 'free_plan_limit' | SlowFrameBucket

/** Button presses that dispatch no keybinding action get a stable id here (and
 *  in DESKTOP_BUTTON_ACTION_IDS on the backend). Everything else uses its
 *  KEYBIND_ACTIONS id (lib/keybinds/actions.ts). */
export const DESKTOP_BUTTON_ACTIONS = {
  composerAttach: 'composer.attach',
  composerVoiceOptions: 'composer.voice_options',
  messageCopy: 'message.copy',
  messageRetry: 'message.retry',
  sidebarEnableSettings: 'sidebar.simplified.enable_settings',
  sidebarDisable: 'sidebar.simplified.disable',
  viewPlans: 'view_plans',
  voiceReadAloudOff: 'voice.read_aloud.off',
  voiceReadAloudOn: 'voice.read_aloud.on',
  voiceWakeWordOff: 'voice.wake_word.off',
  voiceWakeWordOn: 'voice.wake_word.on'
} as const

export type DesktopActionVia = 'click' | 'menu' | 'palette' | 'shortcut' | 'state'

export type DesktopDislikeSignal =
  | 'cancelled'
  | 'feature_disabled'
  | 'quick_close'
  | 'rage_click'
  | 'setting_off_default'
  | 'sidebar_disabled_reason'
  | 'undo'

export type DesktopFlowId =
  | 'command_palette'
  | 'free_tier_sign_in'
  | 'keybind_capture'
  | 'model_picker'
  | 'project_create'
  | 'provider_oauth'
  | 'session_picker'
  | 'session_switcher'

export type DesktopFeatureToggle =
  | 'backdrop'
  | 'bot_activity_toasts'
  | 'composer_popout_gestures'
  | 'intro_splash'
  | 'native_notifications'
  | 'notification_kind'
  | 'reactions'
  | 'simplified_sidebar'
  | 'thread_timeline'
  | 'tips'
  | 'tours'
  | 'vibe_hearts'
  | 'read_aloud'
  | 'wake_word'

export type DesktopUndoTarget = 'closed_tab' | 'restored_draft'

export type DesktopMode = 'bots' | 'sessions'

/** Each recorder takes what its call site knows and drops it. */
const drop =
  <Args extends unknown[]>() =>
  (..._args: Args): void =>
    undefined

export const recordFeatureUse = drop<[area: DesktopFeatureArea, now?: number, opened?: boolean]>()
export const noteAreaClosed = drop<[area: DesktopFeatureArea]>()
export const trackArea = drop<[area: DesktopFeatureArea, open: boolean]>()
export const completeFlow = drop<[flow: DesktopFlowId]>()
export const recordFriction = drop<[kind: DesktopFrictionKind, detail: DesktopFrictionDetail]>()
export const recordDislike = drop<[signal: DesktopDislikeSignal, target?: string, setting?: string, profile?: null | string]>()
export const recordSettingsSaved = drop<[patch: unknown, published: Readonly<Record<string, unknown>>, profile?: null | string]>()
export const recordFeatureToggle = drop<[toggle: DesktopFeatureToggle, wasOn: boolean, isOn: boolean]>()
export const recordAction = drop<[action: string, via: DesktopActionVia]>()
