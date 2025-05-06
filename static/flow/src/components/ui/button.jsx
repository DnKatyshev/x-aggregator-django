import React from 'react';
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";

// Определяем варианты кнопки с поддержкой темы и активного состояния
const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 outline-none focus-visible:ring-2 focus-visible:ring-offset-2",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/90",
        destructive: "bg-destructive text-white hover:bg-destructive/90",
        outline:
          "border border-gray-600 bg-background text-gray-200 dark:border-gray-400 dark:bg-background-dark dark:text-gray-300",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/80",
        ghost: "bg-transparent hover:bg-accent hover:text-accent-foreground dark:hover:bg-accent-dark",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "h-9 px-4 py-2",
        sm: "h-8 px-3 text-sm",
        lg: "h-10 px-6 text-lg",
        icon: "h-9 w-9 p-2",
      },
      active: {
        true: "",
        false: "",
      },
    },
    compoundVariants: [
      {
        variant: "outline",
        active: false,
        className: "hover:border-blue-500 hover:text-blue-500",
      },
      {
        variant: "outline",
        active: true,
        className: "border-blue-500 text-blue-500",
      },
      {
        variant: "outline",
        active: true,
        className: "hover:border-blue-500 hover:text-blue-500",
      },
    ],
    defaultVariants: {
      variant: "default",
      size: "default",
      active: false,
    },
  }
);

function Button({
  className = "",
  variant,
  size,
  isActive = false,
  asChild = false,
  ...props
}) {
  const Comp = asChild ? Slot : "button";
  const classes = buttonVariants({ variant, size, active: isActive });

  return (
    <Comp
      data-slot="button"
      className={`${classes} ${className}`}
      {...props}
    />
  );
}

export { Button, buttonVariants };
