import { TokenStore } from './TokenStore'

test('keeps the token across instances until cleared', () => {
  new TokenStore().set('abc')

  expect(new TokenStore().get()).toBe('abc')

  new TokenStore().clear()
  expect(new TokenStore().get()).toBeNull()
})
