import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import type { AuthResponse, User } from "@/types/auth";

export const authQueryKeys = {
  me: ["auth", "me"] as const,
};

export function useCurrentUser() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  const setUser = useAuthStore((s) => s.setUser);

  return useQuery({
    queryKey: authQueryKeys.me,
    enabled: isAuthenticated,
    queryFn: async () => {
      const { data } = await api.get<User>("/auth/me/");
      setUser(data);
      return data;
    },
  });
}

export function useLogin() {
  const setSession = useAuthStore((s) => s.setSession);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: { email: string; password: string }) => {
      const { data } = await api.post<AuthResponse>("/auth/login/", payload);
      return data;
    },
    onSuccess: (data) => {
      setSession(data.user, data.tokens);
      queryClient.setQueryData(authQueryKeys.me, data.user);
    },
  });
}

export function useRegister() {
  const setSession = useAuthStore((s) => s.setSession);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: {
      email: string;
      password: string;
      first_name: string;
      last_name: string;
    }) => {
      const { data } = await api.post<AuthResponse>("/auth/register/", payload);
      return data;
    },
    onSuccess: (data) => {
      setSession(data.user, data.tokens);
      queryClient.setQueryData(authQueryKeys.me, data.user);
    },
  });
}

export function useLogout() {
  const refreshToken = useAuthStore((s) => s.refreshToken);
  const clearSession = useAuthStore((s) => s.clearSession);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async () => {
      if (refreshToken) {
        await api.post("/auth/logout/", { refresh: refreshToken });
      }
    },
    onSettled: () => {
      clearSession();
      queryClient.clear();
    },
  });
}

export function useVerifyEmail() {
  return useMutation({
    mutationFn: async (token: string) => {
      const { data } = await api.post<{ detail: string }>("/auth/email/verify/", { token });
      return data;
    },
  });
}

export function useResendVerification() {
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.post<{ detail: string }>("/auth/email/resend/");
      return data;
    },
  });
}

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: async (email: string) => {
      const { data } = await api.post<{ detail: string }>("/auth/password/reset/", { email });
      return data;
    },
  });
}

export function useConfirmPasswordReset() {
  return useMutation({
    mutationFn: async (payload: { token: string; new_password: string }) => {
      const { data } = await api.post<{ detail: string }>("/auth/password/reset/confirm/", payload);
      return data;
    },
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: async (payload: { current_password: string; new_password: string }) => {
      const { data } = await api.post<{ detail: string }>("/auth/password/change/", payload);
      return data;
    },
  });
}

export function useUpdateProfile() {
  const setUser = useAuthStore((s) => s.setUser);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (payload: {
      first_name?: string;
      last_name?: string;
      bio?: string;
      job_title?: string;
      timezone?: string;
    }) => {
      const { data } = await api.patch<User>("/auth/me/", payload);
      return data;
    },
    onSuccess: (user) => {
      setUser(user);
      queryClient.setQueryData(authQueryKeys.me, user);
    },
  });
}

export function useUploadAvatar() {
  const setUser = useAuthStore((s) => s.setUser);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append("avatar", file);
      const { data } = await api.post<User>("/auth/me/avatar/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: (user) => {
      setUser(user);
      queryClient.setQueryData(authQueryKeys.me, user);
    },
  });
}
