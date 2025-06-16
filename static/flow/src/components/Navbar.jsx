import React from 'react';
import { Sun, Moon } from 'lucide-react';
import { Button } from '@/components/ui';
import { useTranslation } from 'react-i18next';

export function Navbar({ isDark, toggleTheme }) {
  const { i18n } = useTranslation();
  return (
    <header className="bg-white dark:bg-gray-900 text-gray-900 dark:text-white shadow-md sticky top-0 z-10">
      <div className="max-w-7xl mx-auto px-4 py-3 flex justify-between items-center">
        <div className="flex items-center space-x-4">
          <h1 className="text-xl font-semibold">GOATX</h1>
        </div>
        <div className="flex items-center space-x-4">
          {/* Theme toggle */}
          <Button variant="ghost" onClick={toggleTheme} aria-label="Toggle Theme">
            {isDark ? <Sun /> : <Moon />}
          </Button>
          <div className="flex justify-end items-center p-4 space-x-3">
            <button
              onClick={() => i18n.changeLanguage('ru')}
              title="Русский"
              className={`text-2xl ${i18n.language === 'ru' ? 'opacity-100' : 'opacity-50'}`}
            >
              🇷🇺
            </button>
            <button
              onClick={() => i18n.changeLanguage('hy')}
              title="Հայերեն"
              className={`text-2xl ${i18n.language === 'hy' ? 'opacity-100' : 'opacity-50'}`}
            >
              🇦🇲
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
