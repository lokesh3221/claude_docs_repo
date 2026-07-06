import { useTheme } from '@/contexts';

/**
 * Animated mesh gradient background overlay.
 * @param {{ gradient: { light: string, dark: string }, duration?: number }} props
 */
const MeshGradient = ({ gradient, duration = 14 }) => {
  const { theme } = useTheme();
  const bg = theme === 'dark' ? gradient.dark : gradient.light;

  return (
    <div
      className={`absolute inset-0 z-0 pointer-events-none `}
      style={{ background: bg }}
      aria-hidden="true"
    />
  );
};

export default MeshGradient;
