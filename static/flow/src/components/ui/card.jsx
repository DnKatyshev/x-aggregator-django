import React from 'react';
import { cn } from '@/lib/utils';

function Card({
  className = '',
  theme = 'light', // 'light' или 'dark'
  ...props
}) {
  return (
    <div
      data-slot="card"
      className={cn(
        // базовые стили
        "flex flex-col gap-6 rounded-xl border py-6 shadow-sm transition-colors",
        // светлая тема: используем ваши CSS-переменные
        "bg-card text-card-foreground border-border",
        // тёмная тема: Tailwind-классы, задающие переменные .dark
        "dark:bg-card dark:text-card-foreground dark:border-border",
        className
      )}
      {...props}
    />
  );
}

function CardHeader({ className = '', ...props }) {
  return (
    <div
      data-slot="card-header"
      className={cn(
        "@container/card-header grid auto-rows-min grid-rows-[auto_auto] " +
          "items-start gap-1.5 px-6 has-data-[slot=card-action]:grid-cols-[1fr_auto] " +
          "[.border-b]:pb-6 transition-colors",
        // Тёмная тема для контраста, если нужно
        "dark:border-border dark:text-card-foreground",
        className
      )}
      {...props}
    />
  );
}

function CardTitle({ className = '', ...props }) {
  return (
    <div
      data-slot="card-title"
      className={cn(
        "leading-none font-semibold transition-colors",
        "dark:text-card-foreground",
        className
      )}
      {...props}
    />
  );
}

function CardDescription({ className = '', ...props }) {
  return (
    <div
      data-slot="card-description"
      className={cn(
        "text-muted-foreground text-sm transition-colors",
        "dark:text-muted-foreground",
        className
      )}
      {...props}
    />
  );
}

function CardAction({ className = '', ...props }) {
  return (
    <div
      data-slot="card-action"
      className={cn(
        "col-start-2 row-span-2 row-start-1 self-start justify-self-end transition-colors",
        className
      )}
      {...props}
    />
  );
}

function CardContent({ className = '', ...props }) {
  return (
    <div
      data-slot="card-content"
      className={cn("px-6 transition-colors", className)}
      {...props}
    />
  );
}

function CardFooter({ className = '', ...props }) {
  return (
    <div
      data-slot="card-footer"
      className={cn(
        "flex items-center px-6 [.border-t]:pt-6 transition-colors",
        className
      )}
      {...props}
    />
  );
}

export {
  Card,
  CardHeader,
  CardFooter,
  CardTitle,
  CardAction,
  CardDescription,
  CardContent,
};
