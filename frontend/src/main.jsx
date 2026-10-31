import { createRoot } from 'react-dom/client';
import App from './App';
import { ToastProvider } from './components/ToastProvider';
import { MetadataProvider } from './config/MetadataContext';
import { I18nProvider } from './i18n/I18nContext';
import { ThemeProvider } from './i18n/ThemeContext';
import './styles.css';

createRoot(document.getElementById('root')).render(
  <ThemeProvider>
    <I18nProvider>
      <MetadataProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </MetadataProvider>
    </I18nProvider>
  </ThemeProvider>,
);
