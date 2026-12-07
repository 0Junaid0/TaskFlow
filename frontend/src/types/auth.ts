export interface UserProfile {
  avatar_url: string | null;
  bio: string;
  job_title: string;
  timezone: string;
}

export type PlatformRole = "standard_user" | "platform_admin";

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  platform_role?: PlatformRole;
  is_email_verified: boolean;
  is_suspended?: boolean;
  created_at: string;
  profile: UserProfile | null;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}

export interface AuthResponse {
  user: User;
  tokens: AuthTokens;
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, string[] | string>;
  };
}
