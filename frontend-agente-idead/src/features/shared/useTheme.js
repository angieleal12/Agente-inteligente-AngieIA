// Hook auxiliar para leer y cambiar el tema visual desde cualquier componente.

import { useContext } from 'react';
import { ThemeContext } from './themeContext';

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme debe usarse dentro de ThemeProvider.');
  }
  return context;
}
