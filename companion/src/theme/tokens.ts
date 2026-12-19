export const themes = {
  dark: {
    background: '#101014', surface: '#1C1C24', elevated: '#24242E', text: '#F5F5F7',
    secondary: '#A8A8B4', border: '#34343E', accent: '#B49AFF', accentText: '#101014',
    accentMuted: '#302642', success: '#4ADE80', warning: '#F5BE68', danger: '#FF919C',
  },
  light: {
    background: '#F7F7FA', surface: '#FFFFFF', elevated: '#EFEFF5', text: '#191922',
    secondary: '#626270', border: '#DDDDE6', accent: '#7651C7', accentText: '#FFFFFF',
    accentMuted: '#EDE6FA', success: '#167D43', warning: '#925500', danger: '#B42335',
  },
} as const;
export type Palette = (typeof themes)[keyof typeof themes];
