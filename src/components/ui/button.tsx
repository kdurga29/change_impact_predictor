import * as React from 'react';
import { Slot } from '@radix-ui/react-slot';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';
const variants = cva('button', { variants: { variant: { default: '', outline: 'outline', ghost: 'ghost' }, size: { default: '', sm: 'small' } }, defaultVariants: { variant:'default', size:'default' } });
export function Button({className, variant, size, asChild = false, ...props}: React.ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof variants> & {asChild?:boolean}) {
  const Component = asChild ? Slot : 'button';
  return <Component className={cn(variants({variant,size}),className)} {...props}/>;
}
