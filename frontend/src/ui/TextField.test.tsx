import { render, screen } from '@testing-library/react'
import { TextField } from './TextField'

test('input is labelled and its error is announced with it', () => {
  render(<TextField label="Email" error="Email is already registered" />)

  const input = screen.getByLabelText('Email')
  expect(input).toHaveAttribute('aria-invalid', 'true')
  expect(input).toHaveAccessibleDescription('Email is already registered')
})

test('no error means a valid field', () => {
  render(<TextField label="Email" />)

  expect(screen.getByLabelText('Email')).not.toHaveAttribute('aria-invalid')
})
