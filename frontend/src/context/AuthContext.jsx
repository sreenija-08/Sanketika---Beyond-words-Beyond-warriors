import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  AUTH_TOKEN_KEY,
  AUTH_USER_KEY,
  getCurrentUserProfile,
  getStoredAuthToken,
  loginUser,
  registerUser
} from '../services/api';
import { useLanguage } from './LanguageContext';

const AuthContext = createContext(null);

function clearAuthStorage() {
  try {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    localStorage.removeItem(AUTH_USER_KEY);
    sessionStorage.removeItem(AUTH_TOKEN_KEY);
    sessionStorage.removeItem(AUTH_USER_KEY);
  } catch {
    // Ignore storage access edge cases
  }
}

function stopActiveMediaAndSpeech() {
  try {
    document.querySelectorAll('video').forEach((videoEl) => {
      if (videoEl && videoEl.srcObject) {
        const stream = videoEl.srcObject;
        if (typeof stream.getTracks === 'function') {
          stream.getTracks().forEach((track) => track.stop());
        }
        videoEl.srcObject = null;
      }
    });
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  } catch {
    // Non-fatal cleanup
  }
}

export const AuthProvider = ({ children }) => {
  const navigate = useNavigate();
  const location = useLocation();
  const isLoggingOutRef = useRef(false);
  const { setCurrentLang } = useLanguage();

  const [token, setToken] = useState(() => getStoredAuthToken());
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem(AUTH_USER_KEY) || sessionStorage.getItem(AUTH_USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [isInitializing, setIsInitializing] = useState(() => Boolean(getStoredAuthToken()));
  const [sessionVerified, setSessionVerified] = useState(false);

  useEffect(() => {
    if (location.pathname === '/') {
      isLoggingOutRef.current = false;
    }
  }, [location.pathname]);

  const persistSession = useCallback((accessToken, userProfile, rememberMe = true) => {
    clearAuthStorage();
    isLoggingOutRef.current = false;

    const storage = rememberMe ? localStorage : sessionStorage;
    storage.setItem(AUTH_TOKEN_KEY, accessToken);
    if (userProfile) {
      storage.setItem(AUTH_USER_KEY, JSON.stringify(userProfile));
    }
    setToken(accessToken);
    setUser(userProfile);
    setSessionVerified(true);
  }, []);

  const clearSessionOnly = useCallback(() => {
    clearAuthStorage();
    stopActiveMediaAndSpeech();
    setToken(null);
    setUser(null);
    setSessionVerified(false);
  }, []);

  const logout = useCallback(
    ({ redirect = true } = {}) => {
      isLoggingOutRef.current = Boolean(redirect);
      clearAuthStorage();
      setCurrentLang('en');          // the next person on this browser does not inherit this user's saved language
      stopActiveMediaAndSpeech();
      setToken(null);
      setUser(null);
      setSessionVerified(false);
      if (redirect) {
        navigate('/', { replace: true });
      }
    },
    [navigate, setCurrentLang]
  );

  // Sync logout across browser tabs cleanly
  useEffect(() => {
    const onStorageChange = (e) => {
      if (e.key === AUTH_TOKEN_KEY && !e.newValue) {
        clearSessionOnly();
      }
    };
    window.addEventListener('storage', onStorageChange);
    return () => window.removeEventListener('storage', onStorageChange);
  }, [clearSessionOnly]);

  // Validate persisted token against real /api/auth/me endpoint on load
  useEffect(() => {
    let active = true;
    const verifySession = async () => {
      const stored = getStoredAuthToken();
      if (!stored) {
        if (active) {
          setSessionVerified(false);
          setIsInitializing(false);
        }
        return;
      }
      const res = await getCurrentUserProfile(stored);
      if (!active) return;
      if (res.ok && res.user) {
        setUser(res.user);
        setSessionVerified(true);
        const targetStorage = localStorage.getItem(AUTH_TOKEN_KEY) ? localStorage : sessionStorage;
        targetStorage.setItem(AUTH_USER_KEY, JSON.stringify(res.user));
      } else {
        // Invalid, expired, or unverified JWT must never authorize protected UI
        clearSessionOnly();
      }
      setIsInitializing(false);
    };
    verifySession();
    return () => {
      active = false;
    };
  }, [clearSessionOnly]);

  const login = useCallback(
    async ({ email, password, rememberMe = true }) => {
      const loginRes = await loginUser({ email, password });
      if (!loginRes.ok) {
        return { ok: false, message: loginRes.message };
      }

      const accessToken = loginRes.tokenData.access_token;
      const profileRes = await getCurrentUserProfile(accessToken);
      if (!profileRes.ok || !profileRes.user) {
        clearSessionOnly();
        return {
          ok: false,
          message: profileRes.message || 'Unable to verify user session with backend.'
        };
      }

      persistSession(accessToken, profileRes.user, rememberMe);
      return { ok: true, user: profileRes.user };
    },
    [clearSessionOnly, persistSession]
  );

  // After a profile save: refresh the signed-in user shown in the header and stored for the next page load.
  const updateUser = useCallback((patch) => {
    setUser(prev => {
      if (!prev) return prev;
      const next = { ...prev, ...patch };
      const storage = localStorage.getItem(AUTH_TOKEN_KEY) ? localStorage : sessionStorage;
      storage.setItem(AUTH_USER_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  // The language saved in the profile becomes the app language at sign-in (the header buttons still switch it).
  const savedLanguage = user?.preferred_language;
  useEffect(() => {
    if (sessionVerified && ['en', 'te', 'hi'].includes(savedLanguage)) setCurrentLang(savedLanguage);
  }, [sessionVerified, user?.id, savedLanguage, setCurrentLang]);

  const register = useCallback(async ({ name, email, password, passwordConfirmation }) => {
    const res = await registerUser({
      name,
      email,
      password,
      password_confirmation: passwordConfirmation
    });
    if (!res.ok) {
      return { ok: false, message: res.message };
    }
    return { ok: true, user: res.user };
  }, []);

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        isAuthenticated: Boolean(token && user && sessionVerified),
        isInitializing,
        isLoggingOutRef,
        login,
        register,
        logout,
        clearSessionOnly,
        updateUser
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }
  return ctx;
};
