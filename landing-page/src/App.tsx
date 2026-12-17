import React, { useEffect, useState } from 'react';
import { Routes, Route } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {BackgroundEffect} from './components/BackgroundEffect';
import { MoveUp } from 'lucide-react';
import LandingPage from './components/LandingPage';
import PrivacyPolicy from './pages/PrivacyPolicy';
import TermsAndConditions from './pages/TermsAndConditions';
import EULA from './pages/EULA';
import Install from './pages/Install';

const ScrollProgress: React.FC = () => {
  const [scrollProgress, setScrollProgress] = useState(0);

  useEffect(() => {
    const updateScrollProgress = () => {
      const scrollPx = document.documentElement.scrollTop;
      const winHeightPx = document.documentElement.scrollHeight - document.documentElement.clientHeight;
      const scrolled = scrollPx / winHeightPx;
      setScrollProgress(scrolled);
    };

    window.addEventListener('scroll', updateScrollProgress);
    return () => window.removeEventListener('scroll', updateScrollProgress);
  }, []);

  return (
    <motion.div
      className="fixed top-0 left-0 right-0 h-1 bg-gradient-to-r from-libr-accent1 to-libr-accent2 z-50 origin-left"
      style={{ scaleX: scrollProgress }}
    />
  );
};

const BackToTop: React.FC = () => {
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    const toggleVisibility = () => {
      if (window.pageYOffset > 300) {
        setIsVisible(true);
      } else {
        setIsVisible(false);
      }
    };

    window.addEventListener('scroll', toggleVisibility);
    return () => window.removeEventListener('scroll', toggleVisibility);
  }, []);

  const scrollToTop = () => {
    window.scrollTo({
      top: 0,
      behavior: 'smooth'
    });
  };

  return (
    <AnimatePresence>
      {isVisible && (
        <motion.button
          initial={{ opacity: 0, scale: 0 }}
          animate={{ opacity: 1, scale: 1 }}
          exit={{ opacity: 0, scale: 0 }}
          onClick={scrollToTop}
          className="fixed bottom-8 right-8 w-12 h-12 bg-libr-secondary text-libr-primary rounded-xl shadow-lg hover:shadow-xl transition-all duration-200 flex items-center justify-center z-40"
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.9 }}
        >
          <MoveUp className='w-5'/>
        </motion.button>
      )}
    </AnimatePresence>
  );
};

const App: React.FC = () => {
  // Start from the saved theme, or from the system theme on a first visit,
  // so the apply effect below never overwrites a saved 'light' with 'dark'.
  const [isDarkMode, setIsDarkMode] = useState<boolean>(() => {
    const savedTheme = localStorage.getItem('libr-theme');
    if (savedTheme === 'dark') return true;
    if (savedTheme === 'light') return false;
    return window.matchMedia('(prefers-color-scheme: dark)').matches;
  });

  useEffect(() => {
    // Apply theme
    document.documentElement.classList.toggle('dark', isDarkMode);
    document.documentElement.style.colorScheme = isDarkMode ? 'dark' : 'light';
    localStorage.setItem('libr-theme', isDarkMode ? 'dark' : 'light');
    
    // Update meta theme-color for mobile browsers
    const metaThemeColor = document.querySelector('meta[name="theme-color"]');
    if (metaThemeColor) {
      metaThemeColor.setAttribute('content', isDarkMode ? '#080c18' : '#fdfcf7');
    }
  }, [isDarkMode]);

  const toggleTheme = () => {
    setIsDarkMode(!isDarkMode);
  };

  useEffect(() => {
    // Add keyboard shortcut (Ctrl/Cmd + Shift + T) for theme toggle
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key === 'T') {
        event.preventDefault();
        setIsDarkMode(prev => !prev);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, []);

  useEffect(() => {
    // Disable horizontal scroll globally
    document.documentElement.style.overflowX = 'hidden';
    document.body.style.overflowX = 'hidden';
    // Optionally, remove scroll if previously set
    document.documentElement.style.width = '100%';
    document.body.style.width = '100%';
    return () => {
      document.documentElement.style.overflowX = '';
      document.body.style.overflowX = '';
      document.documentElement.style.width = '';
      document.body.style.width = '';
    };
  }, []);

  return (
    <>
      <BackgroundEffect />
      <div className="min-h-screen bg-libr-primary/50 text-foreground relative overflow-x-hidden">
        <ScrollProgress />
        <BackToTop />
        <main className="flex flex-col flex-nowrap">
          <Routes>
            <Route path="/" element={<LandingPage isDarkMode={isDarkMode} toggleTheme={toggleTheme} />} />
            <Route path="/privacy-policy" element={<PrivacyPolicy isDarkMode={isDarkMode} toggleTheme={toggleTheme} />} />
            <Route path="/terms-and-conditions" element={<TermsAndConditions isDarkMode={isDarkMode} toggleTheme={toggleTheme} />} />
            <Route path="/eula" element={<EULA isDarkMode={isDarkMode} toggleTheme={toggleTheme} />} />
            <Route path="/install" element={<Install isDarkMode={isDarkMode} toggleTheme={toggleTheme} />} />
          </Routes>
        </main>
      </div>
    </>
  );
};

export default App;
