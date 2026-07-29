'use client';

import { createElement, type ComponentType, type SVGProps } from 'react';
import { HugeiconsIcon, type IconSvgElement } from '@hugeicons/react';
import {
    Activity01Icon, Add01Icon, Analytics01Icon, ArrowDown01Icon, ArrowLeft01Icon, ArrowLeftDoubleIcon,
    ArrowUp01Icon, Brain01Icon, ChartUpIcon, 
    CreditCardIcon, DashboardSquare01Icon, InboxIcon, Layers01Icon,
    Logout03Icon, Menu01Icon, Moon02Icon, PlayCircleIcon, PuzzleIcon, Robot01Icon,
    Rocket01Icon, SearchList01Icon, Settings01Icon, ShieldCheckIcon,
    Sun01Icon, TestTube01Icon, Tick02Icon,
} from '@hugeicons/core-free-icons';

export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'ref'> {
    size?: number | string;
    strokeWidth?: number;
}

export type IconComponent = ComponentType<IconProps>;

export const ICON_SIZE = 20;
export const ICON_STROKE = 1.5;

export function hugeicon(glyph: IconSvgElement, name: string): IconComponent {
    // createElement, not JSX, so this stays a .ts file the test runner can load.
    function Icon({ size = ICON_SIZE, strokeWidth = ICON_STROKE, ...rest }: IconProps) {
        return createElement(HugeiconsIcon, { icon: glyph, size, strokeWidth, 'aria-hidden': true, ...rest });
    }
    Icon.displayName = name;
    return Icon;
}

export const RocketIcon = hugeicon(Rocket01Icon, 'RocketIcon');
export const DashboardIcon = hugeicon(DashboardSquare01Icon, 'DashboardIcon');
export const AgentsIcon = hugeicon(Robot01Icon, 'AgentsIcon');
export const UsageIcon = hugeicon(Activity01Icon, 'UsageIcon');
export const BillingIcon = hugeicon(CreditCardIcon, 'BillingIcon');
export const SettingsIcon = hugeicon(Settings01Icon, 'SettingsIcon');
export const PlatformIcon = hugeicon(ShieldCheckIcon, 'PlatformIcon');
export const PlaygroundIcon = hugeicon(PlayCircleIcon, 'PlaygroundIcon');
export const SourcesIcon = hugeicon(Layers01Icon, 'SourcesIcon');
export const TestingIcon = hugeicon(TestTube01Icon, 'TestingIcon');
export const AnalyticsIcon = hugeicon(Analytics01Icon, 'AnalyticsIcon');
export const ActivityIcon = hugeicon(InboxIcon, 'ActivityIcon');
export const GapsIcon = hugeicon(SearchList01Icon, 'GapsIcon');
export const MemoryIcon = hugeicon(Brain01Icon, 'MemoryIcon');
export const ImprovementIcon = hugeicon(ChartUpIcon, 'ImprovementIcon');
export const IntegrationsIcon = hugeicon(PuzzleIcon, 'IntegrationsIcon');

export const CollapseIcon = hugeicon(ArrowLeftDoubleIcon, 'CollapseIcon');
export const MenuIcon = hugeicon(Menu01Icon, 'MenuIcon');
export const ChevronDownIcon = hugeicon(ArrowDown01Icon, 'ChevronDownIcon');
export const ChevronUpIcon = hugeicon(ArrowUp01Icon, 'ChevronUpIcon');
export const BackIcon = hugeicon(ArrowLeft01Icon, 'BackIcon');
export const SunIcon = hugeicon(Sun01Icon, 'SunIcon');
export const MoonIcon = hugeicon(Moon02Icon, 'MoonIcon');
export const PlusIcon = hugeicon(Add01Icon, 'PlusIcon');
export const CheckIcon = hugeicon(Tick02Icon, 'CheckIcon');
export const SignOutIcon = hugeicon(Logout03Icon, 'SignOutIcon');
