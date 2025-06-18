import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import LanguageDetector from 'i18next-browser-languagedetector';

// Загружаем JSON-файлы переводов
import translationRU from './locales/ru.json';
import translationHY from './locales/hy.json';

const resources = {
  ru: { translation: translationRU },
  hy: { translation: translationHY },
};

i18n
  .use(LanguageDetector) // автодетект языка браузера 
  .use(initReactI18next) // подключаем к React
  .init({
    resources,
    fallbackLng: 'ru',
    interpolation: { escapeValue: false },
    detection: {
      // Опционально: хранить выбор языка в localStorage
      order: ['localStorage', 'navigator'],
      caches: ['localStorage'],
    },
  });
  
export default i18n;
