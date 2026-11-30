import * as React from "react";

import { cn } from "@/lib/utils";

export interface BadgeProps {
  className?: string;
  variant?: string;
  style?: React.CSSProperties;
  children?: React.ReactNode;
}

const variantClasses: Record<string, string> = {
  default:
    "rounded text-xs font-medium px-2 py-1 border border-border bg-background text-muted-foreground",
  secondary:
    "rounded text-xs font-medium px-2 py-1 border border-border bg-secondary text-secondary-foreground",
  outline:
    "rounded text-xs font-medium px-2 py-1 border border-border bg-transparent text-muted-foreground",
  danger:
    "rounded text-xs font-medium px-2 py-1 border border-destructive bg-destructive text-destructive-foreground",
  open: "rounded text-xs font-medium px-2 py-1 border border-free/20 bg-free/10 text-free",
  closed:
    "rounded text-xs font-medium px-2 py-1 border border-closed/20 bg-closed/10 text-closed",
  partially_paid:
    "rounded text-xs font-medium px-2 py-1 border border-occupied/20 bg-occupied/10 text-occupied",
  paid: "rounded text-xs font-medium px-2 py-1 border border-paid/20 bg-paid/10 text-paid",
  cancelled:
    "rounded text-xs font-medium px-2 py-1 border border-destructive bg-destructive text-destructive-foreground",
};

const Badge = React.forwardRef<HTMLSpanElement, BadgeProps>(
  ({ className, variant = "default", children, style, ...props }, ref) => {
    return (
      <span
        ref={ref}
        className={cn(
          variantClasses[variant] ?? variantClasses.default,
          className,
        )}
        style={style}
        {...props}
      >
        {children}
      </span>
    );
  },
);

Badge.displayName = "Badge";

export { Badge };
