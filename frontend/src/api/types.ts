/** Shapes returned by the backend API. */
export type Role = 'user' | 'admin'

export interface User {
  id: string
  email: string
  role: Role
}
