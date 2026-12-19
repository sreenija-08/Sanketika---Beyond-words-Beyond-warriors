import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { academyApi } from '../../services/academyApi';

// Loads the Academy catalog and the signed-in user's lesson statuses once for all Academy, Quizzes and Progress pages.
const AcademyContext = createContext(null);

export function AcademyProvider({ children }) {
  const [catalog, setCatalog] = useState(null);
  const [statuses, setStatuses] = useState({});
  const [error, setError] = useState(null);
  const [progressError, setProgressError] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setCatalog(await academyApi.catalog());
    } catch (e) {
      setError(e.message);
      return;
    }
    try {
      const p = await academyApi.lessonProgress();
      setStatuses(p.lessons || {});
      setProgressError(null);
    } catch (e) {
      setProgressError(e.message);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const setLessonStatus = useCallback(async (slug, status) => {
    const saved = await academyApi.setLessonStatus(slug, status);
    setStatuses(prev => ({ ...prev, [slug]: saved }));
    return saved;
  }, []);

  const unmarkLesson = useCallback(async (slug) => {
    const saved = await academyApi.unmarkLesson(slug);
    setStatuses(prev => ({ ...prev, [slug]: saved }));
    return saved;
  }, []);

  const value = useMemo(() => {
    const lessons = catalog?.lessons || [];
    const byModule = {};
    lessons.forEach(l => { (byModule[l.module] = byModule[l.module] || []).push(l); });
    const moduleProgress = (key) => {
      const list = byModule[key] || [];
      const completed = list.filter(l => statuses[l.slug]?.status === 'completed').length;
      const inProgress = list.filter(l => statuses[l.slug]?.status === 'in_progress').length;
      return { total: list.length, completed, inProgress, percent: list.length ? Math.round((100 * completed) / list.length) : 0 };
    };
    return {
      catalog, error, progressError, statuses, reload: load, setLessonStatus, unmarkLesson, byModule, moduleProgress,
      lessonBySlug: (slug) => lessons.find(l => l.slug === slug),
      statusOf: (slug) => statuses[slug]?.status || 'not_started'
    };
  }, [catalog, error, progressError, statuses, load, setLessonStatus, unmarkLesson]);

  return <AcademyContext.Provider value={value}>{children}</AcademyContext.Provider>;
}

export function useAcademy() {
  const ctx = useContext(AcademyContext);
  if (!ctx) throw new Error('useAcademy must be used inside <AcademyProvider>');
  return ctx;
}
