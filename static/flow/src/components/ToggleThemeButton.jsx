import { Sun, Moon } from 'lucide-react';
import { useTheme } from '../ThemeContext';

function ToggleThemeButton() {
  const { theme, toggleTheme } = useTheme();

  return (
    <button
      onClick={toggleTheme}
      aria-label="Toggle Theme"
      className="p-2 rounded-md bg-gray-300 dark:bg-gray-800 text-black dark:text-white"
    >
      {theme === 'dark' ? <Sun size={20} /> : <Moon size={20} />}
    </button>
  );
}

export default ToggleThemeButton;
