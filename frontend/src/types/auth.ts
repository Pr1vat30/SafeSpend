/** Mirrors the DTOs of the profile module (backend/app/api/dto/profile/schema.py). */

export interface User {
  id_user: number;
  name: string;
  surname: string;
  email: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number; // seconds
}

export interface RegisterInput {
  name: string;
  surname: string;
  email: string;
  password: string;
  privacy_accepted: boolean;
  disclaimer_accepted: boolean;
  is_adult: boolean;
}
