import { createContext, type PropsWithChildren, useContext } from 'react';
import { useColorScheme } from 'react-native';

import { useSettings } from '@/state/settings';

const light = {
  dark: false,
  bg: '#F5F7F6', surface: '#FFFFFF', sunken: '#EBEFED', line: '#DFE6E3', grid: '#DCEBE7', margin: '#E79A8D',
  ink: '#13231F', ink2: '#52645E', ink3: '#6F807A',
  accent: '#0A7A69', accentPressed: '#075F52', onAccent: '#FFFFFF', accentSoft: '#D9F0EB', accentInk: '#075F52',
  danger: '#B93A2B', dangerSoft: '#FBE8E5', warn: '#7A5200', warnSoft: '#FCF1D8', shadow: '#17362F',
};
const dark: typeof light = {
  dark: true,
  bg: '#0E1614', surface: '#17211E', sunken: '#202D29', line: '#2A3834', grid: '#22322D', margin: '#7D463D',
  ink: '#EAF2EF', ink2: '#AABAB4', ink3: '#8A9B95',
  accent: '#3CC4AB', accentPressed: '#63D6C0', onAccent: '#06251F', accentSoft: '#173B34', accentInk: '#7FE0CD',
  danger: '#F2897B', dangerSoft: '#3A1F1B', warn: '#EBC26B', warnSoft: '#362B14', shadow: '#000000',
};
export type Theme = typeof light;

export const space = { xs: 4, s: 8, m: 12, l: 16, xl: 24, xxl: 32 } as const;
export const radius = { s: 10, m: 14, l: 20, pill: 999 } as const;
export const font = { regular: 'Onest_400Regular', medium: 'Onest_500Medium', semibold: 'Onest_600SemiBold', bold: 'Onest_700Bold' } as const;
/** Ширина колонки на планшетах и в вебе */
export const COLUMN = 640;

const Ctx = createContext<Theme>(light);

export function ThemeProvider({ children }: PropsWithChildren) {
  const system = useColorScheme();
  const { theme } = useSettings();
  const isDark = theme === 'dark' || (theme === 'system' && system === 'dark');
  return <Ctx.Provider value={isDark ? dark : light}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);

export function softShadow(t: Theme, level: 1 | 2 = 1) {
  if (t.dark) return { borderWidth: 1, borderColor: t.line };
  return { boxShadow: level === 1 ? '0 1px 2px rgba(23,54,47,0.05), 0 4px 14px rgba(23,54,47,0.05)' : '0 -2px 28px rgba(23,54,47,0.12)' };
}
