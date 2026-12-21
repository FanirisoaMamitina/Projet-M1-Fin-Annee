'use client'

import { cloneElement, createContext, isValidElement, useContext, type ComponentProps, type ReactElement, type ReactNode } from 'react'
import { Controller, FormProvider, type ControllerProps, type FieldPath, type FieldValues } from 'react-hook-form'
import { cn } from '@/lib/utils'

const Form = FormProvider

type FormFieldContextValue = { name: string; invalid: boolean }
const FormFieldContext = createContext<FormFieldContextValue | null>(null)

function FormField<TFieldValues extends FieldValues, TName extends FieldPath<TFieldValues>>(props: ControllerProps<TFieldValues, TName>) {
  return <Controller {...props} render={(fieldProps) => <FormFieldContext.Provider value={{ name: props.name, invalid: fieldProps.fieldState.invalid }}>{props.render(fieldProps)}</FormFieldContext.Provider>} />
}

function useFormField() {
  const context = useContext(FormFieldContext)
  if (!context) throw new Error('Form field components must be used inside FormField.')
  const id = `field-${context.name.replaceAll('.', '-').replaceAll('[', '-').replaceAll(']', '')}`
  return { ...context, id }
}

function FormItem({ className, ...props }: ComponentProps<'div'>) {
  return <div className={cn('grid gap-2', className)} {...props} />
}

function FormLabel({ className, ...props }: ComponentProps<'label'>) {
  const field = useFormField()
  return <label htmlFor={field.id} className={cn('text-sm font-medium leading-none', className)} {...props} />
}

function FormControl({ className, children, ...props }: ComponentProps<'div'> & { children: ReactNode }) {
  const field = useFormField()
  const describedBy = `${field.id}-description ${field.id}-message`
  const control = isValidElement(children)
    ? cloneElement(children as ReactElement<{ id?: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }>, {
        id: field.id,
        'aria-describedby': describedBy,
        'aria-invalid': field.invalid,
      })
    : children
  return <div className={className} {...props}>{control}</div>
}

function FormDescription({ className, ...props }: ComponentProps<'p'>) {
  const field = useFormField()
  return <p id={`${field.id}-description`} className={cn('text-xs text-muted-foreground', className)} {...props} />
}

function FormMessage({ className, children, ...props }: ComponentProps<'p'>) {
  const field = useFormField()
  if (!children) return null
  return <p id={`${field.id}-message`} role="alert" className={cn('text-sm text-destructive', className)} {...props}>{children}</p>
}

export { Form, FormField, FormItem, FormLabel, FormControl, FormDescription, FormMessage }
