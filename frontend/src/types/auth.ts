import type { Role } from './enums';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UserRead {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserBrief {
  id: string;
  first_name: string;
  last_name: string;
  email?: string;
  role?: Role;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserRead;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}
