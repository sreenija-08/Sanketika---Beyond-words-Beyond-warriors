import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

/**
 * Protects authenticated routes from unauthenticated access and browser-back exposure.
 * During an explicit logout transition, redirects cleanly to `/` instead of `/login`.
 */
const ProtectedRoute = ({ children }) => {
  const { isAuthenticated, isInitializing, isLoggingOutRef } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center space-y-3 text-slate-600">
        <Loader2 className="w-7 h-7 animate-spin text-teal-600" aria-hidden="true" />
        <p className="text-sm font-medium">Verifying your Sanketika session...</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    if (isLoggingOutRef?.current) {
      return <Navigate to="/" replace />;
    }
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  return children;
};

export default ProtectedRoute;
