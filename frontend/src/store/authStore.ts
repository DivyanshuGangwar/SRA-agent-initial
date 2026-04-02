import { create } from 'zustand';
import { getUser, getIdToken, logout as amplifyLogout } from '@/lib/auth';

interface AuthState {
  isAuthenticated: boolean;
  isLoading: boolean;
  userId: string | null;
  email: string | null;
  checkAuth: () => Promise<void>;
  setAuthenticated: (userId: string, email: string) => void;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  isAuthenticated: false,
  isLoading: true,
  userId: null,
  email: null,

  checkAuth: async () => {
    try {
      const user = await getUser();
      if (user) {
        set({
          isAuthenticated: true,
          userId: user.userId,
          email: user.signInDetails?.loginId || null,
          isLoading: false,
        });
      } else {
        set({ isAuthenticated: false, isLoading: false, userId: null, email: null });
      }
    } catch {
      set({ isAuthenticated: false, isLoading: false, userId: null, email: null });
    }
  },

  setAuthenticated: (userId: string, email: string) => {
    set({ isAuthenticated: true, userId, email, isLoading: false });
  },

  logout: async () => {
    await amplifyLogout();
    set({ isAuthenticated: false, userId: null, email: null });
  },
}));
