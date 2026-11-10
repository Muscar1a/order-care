import React from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, Home } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

export const NotFoundPage: React.FC = () => {
  const navigate = useNavigate();
  const { t } = useLanguage();

  return (
    <div className="min-h-[60vh] flex flex-col items-center justify-center px-4 text-center">
      <div className="w-16 h-16 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center mb-4 border border-amber-200">
        <AlertCircle className="w-8 h-8" />
      </div>
      <h1 className="text-2xl font-bold text-slate-800 mb-2">404 - {t('Không tìm thấy trang', 'Page Not Found')}</h1>
      <p className="text-sm text-slate-500 max-w-md mb-6">
        {t(
          'Đường dẫn bạn yêu cầu không tồn tại hoặc đã được di chuyển.',
          'The requested URL does not exist or has been moved.'
        )}
      </p>
      <button
        onClick={() => navigate('/shopping')}
        className="flex items-center space-x-2 px-4 py-2 rounded-xl bg-blue-600 text-white font-medium text-sm hover:bg-blue-700 transition shadow-sm"
      >
        <Home className="w-4 h-4" />
        <span>{t('Về trang chủ', 'Go to Home')}</span>
      </button>
    </div>
  );
};
