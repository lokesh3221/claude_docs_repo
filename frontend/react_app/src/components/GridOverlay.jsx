import { useTheme } from '@/contexts';
import { GRID_OVERLAY } from '@/utils';

/**
 * Subtle grid-line overlay that sits behind page content.
 */
const GridOverlay = () => {
  const { theme } = useTheme();
  const lines = theme === 'dark' ? GRID_OVERLAY.dark : GRID_OVERLAY.light;

  return (
    <div
      className="absolute inset-0 z-0 pointer-events-none"
      style={{
        backgroundImage: lines,
        backgroundSize: '48px 48px',
        maskImage: 'radial-gradient(ellipse 80% 80% at 50% 50%, black 30%, transparent 80%)',
      }}
      aria-hidden="true"
    />
  );
};

export default GridOverlay;
