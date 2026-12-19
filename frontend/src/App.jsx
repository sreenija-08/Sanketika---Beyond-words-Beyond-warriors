import React, { useState } from 'react';
import { Routes, Route, Navigate, useLocation, Outlet } from 'react-router-dom';
import AppLayout from './components/layout/AppLayout';
import DashboardPage from './pages/DashboardPage';
import LiveHub from './components/LiveHub';
import Scenarios from './components/Scenarios';
import { AcademyProvider } from './components/academy/AcademyContext';
import AcademyHome from './components/academy/AcademyHome';
import ModulePage from './components/academy/ModulePage';
import LessonPage from './components/academy/LessonPage';
import { PracticeHome, PracticeRunner } from './components/academy/PracticePage';
import { QuizzesHome, QuizRunner } from './components/academy/QuizPages';
import ProgressPage from './components/academy/ProgressPage';
import AiAssistant from './components/AiAssistant';
import AnalyticsDashboard from './components/AnalyticsDashboard';
import VideoDemonstrationModal from './components/VideoDemonstrationModal';
import ProtectedRoute from './components/ProtectedRoute';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage';
import ResetPasswordPage from './pages/ResetPasswordPage';
import VerifyEmailPage from './pages/VerifyEmailPage';
import TranslatorPage from './pages/TranslatorPage';
import ProfilePage from './pages/ProfilePage';
import { LanguageProvider } from './context/LanguageContext';
import { AuthProvider } from './context/AuthContext';

function AppShell() {
  const [isHighContrast, setIsHighContrast] = useState(false);
  const [activeVideo, setActiveVideo] = useState(null);
  const location = useLocation();

  const isStandaloneGlassRoute = [
    '/',
    '/login',
    '/register',
    '/forgot-password',
    '/reset-password',
    '/verify-email'
  ].includes(location.pathname);

  const toggleHighContrast = () => {
    setIsHighContrast(prev => !prev);
    if (!isHighContrast) {
      document.body.classList.add('high-contrast-mode');
    } else {
      document.body.classList.remove('high-contrast-mode');
    }
  };

  if (isStandaloneGlassRoute) {
    return (
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    );
  }

  return (
    <AppLayout isHighContrast={isHighContrast} toggleHighContrast={toggleHighContrast}>
        <Routes>
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/hub"
            element={
              <ProtectedRoute>
                <LiveHub />
              </ProtectedRoute>
            }
          />
          <Route
            path="/translator"
            element={
              <ProtectedRoute>
                <TranslatorPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/scenarios"
            element={
              <ProtectedRoute>
                <Scenarios onSelectVideo={setActiveVideo} />
              </ProtectedRoute>
            }
          />
          {/* ISL Academy, Quizzes and My Progress share one catalog + lesson-progress context. */}
          <Route
            element={
              <ProtectedRoute>
                <AcademyProvider>
                  <Outlet />
                </AcademyProvider>
              </ProtectedRoute>
            }
          >
            <Route path="/academy" element={<AcademyHome />} />
            <Route path="/academy/practice" element={<PracticeHome />} />
            <Route path="/academy/practice/:kind" element={<PracticeRunner />} />
            <Route path="/academy/quizzes" element={<Navigate to="/quizzes" replace />} />
            <Route path="/academy/:module" element={<ModulePage />} />
            <Route path="/academy/:module/:slug" element={<LessonPage />} />
            <Route path="/quizzes" element={<QuizzesHome />} />
            <Route path="/quizzes/:quizKey" element={<QuizRunner />} />
            <Route path="/progress" element={<ProgressPage />} />
          </Route>
          <Route
            path="/assistant"
            element={
              <ProtectedRoute>
                <AiAssistant />
              </ProtectedRoute>
            }
          />
          <Route
            path="/analytics"
            element={
              <ProtectedRoute>
                <AnalyticsDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <ProfilePage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>

      {/* Video Demonstration Modal */}
      <VideoDemonstrationModal
        videoItem={activeVideo}
        onClose={() => setActiveVideo(null)}
      />
    </AppLayout>
  );
}

function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <AppShell />
      </AuthProvider>
    </LanguageProvider>
  );
}

export default App;
