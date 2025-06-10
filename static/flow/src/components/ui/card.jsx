import React from 'react';
import { cn } from '@/components/ui/utils.js';

export function Card({ className = '', theme = 'light', ...props }) {
  return (
    <div
      data-slot="card"
      className={cn(
        "flex flex-col gap-6 rounded-xl border py-6 shadow-sm transition-colors",
        "bg-card text-card-foreground border-border",
        "dark:bg-card dark:text-card-foreground dark:border-border",
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({ className = '', ...props }) {
  return (
    <div
      data-slot="card-header"
      className={cn(
        "@container/card-header grid auto-rows-min grid-rows-[auto_auto] items-start gap-1.5 px-6 has-data-[slot=card-action]:grid-cols-[1fr_auto] [.border-b]:pb-6 transition-colors",
        "dark:border-border dark:text-card-foreground",
        className
      )}
      {...props}
    />
  );
}

export function CardTitle({ className = '', ...props }) {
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

export function CardDescription({ className = '', ...props }) {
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

export function CardAction({ className = '', ...props }) {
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

export function CardContent({ className = '', ...props }) {
  return (
    <div
      data-slot="card-content"
      className={cn("px-6 transition-colors", className)}
      {...props}
    />
  );
}

export function CardFooter({ className = '', ...props }) {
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
