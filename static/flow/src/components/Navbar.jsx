// components/Navbar.jsx
import React from 'react';
import { Menu, Bell, Sun, User, Moon } from 'lucide-react';
import { Button } from '@/components/ui';

export function Navbar({ isDark, toggleTheme }) {
  return (
    <header className="bg-white dark:bg-gray-900 text-gray-900 dark:text-white shadow-md sticky top-0 z-10">
      <div className="max-w-7xl mx-auto px-4 py-3 flex justify-between items-center">
        <div className="flex items-center space-x-4">
          <Button variant="ghost" as="a" href="#">
            <Menu className="text-current" />
          </Button>
          <h1 className="text-xl font-semibold">Payments</h1>
        </div>
        <div className="flex items-center space-x-4">
          <Button variant="ghost" onClick={toggleTheme} aria-label="Toggle Theme">
            {isDark ? <Sun /> : <Moon />}
          </Button>
          <Button variant="ghost" as="a" href="#" className="hover:text-blue-500">
            <Bell />
          </Button>
          <Button variant="ghost" as="a" href="#" className="hover:text-blue-500">
            <User />
          </Button>
        </div>
      </div>
    </header>
  );
}
