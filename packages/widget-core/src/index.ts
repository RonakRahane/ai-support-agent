export {
  DEFAULT_AGENT_NAME,
  DESIGN_DEFAULTS,
  DESIGN_FIELDS,
  DESIGN_LIMITS,
  HEX_PATTERN,
  LAUNCHER_ICONS,
  LAUNCHER_LAYOUTS,
  LAUNCHER_POSITIONS,
  LAUNCHER_SHAPES,
  LAUNCHER_STYLES,
  readDesign,
  resolveDesign,
  sameDesign,
  type DesignField,
  type DesignOverrides,
  type LauncherLayout,
  type LauncherPosition,
  type ResolvedWidget,
  type WidgetDesign,
} from './config';

export { CSP_HELP, mountWidget, type MountOptions } from './mount';
export { createApi, type AgentResponse, type InboundMessage, type WidgetApi } from './transport';
export { getBubbleStyles, getWidgetStyles } from './styles';
export { createChatPanel, type ChatConfig, type ChatPanel } from './chat/panel';
