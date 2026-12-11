/**
 * Centralized icon system. Import icons from here only, never directly from lucide-react,
 * so the icon set can be swapped in one place.
 */
import {
  Activity, AlertTriangle, BarChart3, BookOpen, Briefcase, CheckCircle2, ChevronDown,
  Compass, FileText, Home, Info, LayoutDashboard, LogOut, Menu, PlayCircle, PlusCircle,
  Search, Settings, Tag, Users, X, XCircle, Inbox, Globe, Lightbulb, Route, Target, Gauge,
  MessageSquare, SlidersHorizontal, ArrowRight, Bug, Code2, ClipboardCheck, Palette, Layers,
  Rocket, Building2, Accessibility, Bot, Check, Minus, Clock, Users2, HelpCircle, Newspaper, FileCode2, Eye, EyeOff, Mail, ArrowLeft, Bell, User,
  type LucideIcon, type LucideProps,
} from 'lucide-react';

export const icons = {
  home: Home,
  dashboard: LayoutDashboard,
  newTest: PlusCircle,
  simulation: PlayCircle,
  report: FileText,
  agents: Users,
  howItWorks: Compass,
  useCases: Briefcase,
  pricing: Tag,
  resources: BookOpen,
  settings: Settings,
  logout: LogOut,
  menu: Menu,
  close: X,
  chevronDown: ChevronDown,
  search: Search,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: XCircle,
  info: Info,
  empty: Inbox,
  activity: Activity,
  chart: BarChart3,
  globe: Globe,
  lightbulb: Lightbulb,
  route: Route,
  target: Target,
  gauge: Gauge,
  message: MessageSquare,
  sliders: SlidersHorizontal,
  arrowRight: ArrowRight,
  bug: Bug,
  bell: Bell,
  user: User,
  code: Code2,
  qa: ClipboardCheck,
  design: Palette,
  product: Layers,
  rocket: Rocket,
  building: Building2,
  accessibility: Accessibility,
  bot: Bot,
  check: Check,
  minus: Minus,
  clock: Clock,
  community: Users2,
  help: HelpCircle,
  blog: Newspaper,
  api: FileCode2,
  eye: Eye,
  eyeOff: EyeOff,
  mail: Mail,
  arrowLeft: ArrowLeft,
} as const satisfies Record<string, LucideIcon>;

export type IconName = keyof typeof icons;

interface IconProps extends Omit<LucideProps, 'ref'> {
  name: IconName;
}

export function Icon({ name, size = 20, strokeWidth = 2, ...rest }: IconProps) {
  const Component = icons[name];
  return <Component size={size} strokeWidth={strokeWidth} aria-hidden={rest['aria-label'] ? undefined : true} {...rest} />;
}
