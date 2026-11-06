import React, { useState, useMemo } from 'react';
import {
  Lock,
  Mail,
  User,
  Eye,
  EyeOff,
  AlertCircle,
  Loader2,
  CheckCircle2,
  XCircle,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';

interface LoginViewProps {
  onSuccess: (role: string) => void;
}

export const LoginView: React.FC<LoginViewProps> = ({ onSuccess }) => {
  const { login, register, isLoading, error: authError } = useAuth();
  const { t } = useLanguage();

  const [mode, setMode] = useState<'signin' | 'signup'>('signin');

  // Sign In state
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [showLoginPassword, setShowLoginPassword] = useState(false);

  // Sign Up state
  const [registerName, setRegisterName] = useState('');
  const [registerEmail, setRegisterEmail] = useState('');
  const [registerPassword, setRegisterPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showRegisterPassword, setShowRegisterPassword] = useState(false);
  const [agreeTerms, setAgreeTerms] = useState(true);

  const [localError, setLocalError] = useState<string | null>(null);

  // Validate Email
  const isEmailValid = (email: string) => {
    return /^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$/.test(email.trim());
  };

  // Password Strength Calculation
  const passwordChecks = useMemo(() => {
    const p = registerPassword;
    return {
      length: p.length >= 8,
      caseMix: /[a-z]/.test(p) && /[A-Z]/.test(p),
      digitsAndSpecial: /\d/.test(p) && /[^A-Za-z0-9]/.test(p),
    };
  }, [registerPassword]);

  const passwordStrengthScore = useMemo(() => {
    let score = 0;
    if (passwordChecks.length) score += 1;
    if (passwordChecks.caseMix) score += 1;
    if (passwordChecks.digitsAndSpecial) score += 1;
    return score;
  }, [passwordChecks]);

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);

    const email = loginEmail.trim();
    if (!email || !loginPassword) {
      setLocalError(t('Vui lòng nhập đầy đủ Email và mật khẩu.', 'Please enter both Email and password.'));
      return;
    }

    try {
      await login(email, loginPassword);
      onSuccess('customer');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('Đăng nhập thất bại.', 'Login failed.');
      setLocalError(msg);
    }
  };

  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);

    const name = registerName.trim();
    const email = registerEmail.trim();

    if (!name || !email || !registerPassword || !confirmPassword) {
      setLocalError(t('Vui lòng điền đầy đủ các trường thông tin.', 'Please fill in all required fields.'));
      return;
    }

    if (!isEmailValid(email)) {
      setLocalError(t('Địa chỉ Email không đúng định dạng chuẩn.', 'Please provide a valid email address.'));
      return;
    }

    if (passwordStrengthScore < 3) {
      setLocalError(
        t(
          'Mật khẩu chưa đáp ứng tiêu chuẩn an toàn (tối thiểu 8 ký tự, có chữ hoa, chữ thường, số và ký tự đặc biệt).',
          'Password does not meet complexity requirements (min 8 chars, uppercase, lowercase, numbers & special characters).'
        )
      );
      return;
    }

    if (registerPassword !== confirmPassword) {
      setLocalError(t('Mật khẩu xác nhận không trùng khớp.', 'Passwords do not match.'));
      return;
    }

    if (!agreeTerms) {
      setLocalError(t('Vui lòng đồng ý với điều khoản dịch vụ để tiếp tục.', 'Please agree to Terms of Service.'));
      return;
    }

    try {
      await register(email, registerPassword, name);
      onSuccess('customer');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('Đăng ký thất bại.', 'Registration failed.');
      setLocalError(msg);
    }
  };

  return (
    <div className="min-h-[calc(100vh-8rem)] flex items-center justify-center p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-xl border border-slate-200 overflow-hidden">
        {/* Header Branding */}
        <div className="bg-gradient-to-r from-blue-600 to-indigo-600 px-6 py-6 text-center text-white">
          <div className="w-12 h-12 bg-white/10 backdrop-blur-xs rounded-xl flex items-center justify-center mx-auto mb-3 shadow-inner">
            <ShieldCheck className="w-6 h-6 text-white" />
          </div>
          <h2 className="text-xl font-bold tracking-tight">Order Care</h2>
          <p className="text-xs text-blue-100 mt-1">
            {t('Hệ thống dịch vụ khách hàng & Quản lý đơn hàng AI', 'AI Customer Care & Order Management System')}
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="grid grid-cols-2 border-b border-slate-200 bg-slate-50 text-xs font-semibold">
          <button
            type="button"
            onClick={() => {
              setMode('signin');
              setLocalError(null);
            }}
            className={`py-3 text-center transition-all ${
              mode === 'signin'
                ? 'bg-white text-blue-600 border-b-2 border-blue-600 font-bold shadow-2xs'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            {t('Đăng nhập', 'Sign In')}
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('signup');
              setLocalError(null);
            }}
            className={`py-3 text-center transition-all ${
              mode === 'signup'
                ? 'bg-white text-blue-600 border-b-2 border-blue-600 font-bold shadow-2xs'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            {t('Đăng ký tài khoản', 'Create Account')}
          </button>
        </div>

        <div className="p-6 sm:p-8">
          {/* Error Message Box */}
          {(localError || authError) && (
            <div className="mb-5 p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700 flex items-start space-x-2 animate-in fade-in">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{localError || authError}</span>
            </div>
          )}

          {/* SIGN IN FORM */}
          {mode === 'signin' && (
            <form onSubmit={handleLoginSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('Địa chỉ Email', 'Email Address')}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <Mail className="w-4 h-4" />
                  </div>
                  <input
                    type="text"
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                    placeholder="name@example.com"
                    autoComplete="username"
                    required
                    className="w-full pl-9 pr-3.5 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                    disabled={isLoading}
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="block text-xs font-semibold text-slate-700">
                    {t('Mật khẩu', 'Password')}
                  </label>
                </div>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <Lock className="w-4 h-4" />
                  </div>
                  <input
                    type={showLoginPassword ? 'text' : 'password'}
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    placeholder="••••••••••••"
                    autoComplete="current-password"
                    required
                    className="w-full pl-9 pr-10 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                    disabled={isLoading}
                  />
                  <button
                    type="button"
                    onClick={() => setShowLoginPassword(!showLoginPassword)}
                    className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
                  >
                    {showLoginPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg shadow-md hover:shadow-lg transition-all flex items-center justify-center space-x-2 disabled:opacity-50"
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>{t('Đang xác thực bảo mật...', 'Authenticating securely...')}</span>
                    </>
                  ) : (
                    <span>{t('Đăng nhập', 'Sign In')}</span>
                  )}
                </button>
              </div>

              <div className="text-center pt-3">
                <span className="text-xs text-slate-500">
                  {t('Chưa có tài khoản?', "Don't have an account?")}{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setMode('signup');
                      setLocalError(null);
                    }}
                    className="text-blue-600 font-semibold hover:underline"
                  >
                    {t('Đăng ký ngay', 'Register here')}
                  </button>
                </span>
              </div>
            </form>
          )}

          {/* SIGN UP FORM */}
          {mode === 'signup' && (
            <form onSubmit={handleRegisterSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('Họ và tên', 'Full Name')}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <User className="w-4 h-4" />
                  </div>
                  <input
                    type="text"
                    value={registerName}
                    onChange={(e) => setRegisterName(e.target.value)}
                    placeholder="Nguyễn Văn A"
                    required
                    className="w-full pl-9 pr-3.5 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                    disabled={isLoading}
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('Địa chỉ Email', 'Email Address')}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <Mail className="w-4 h-4" />
                  </div>
                  <input
                    type="email"
                    value={registerEmail}
                    onChange={(e) => setRegisterEmail(e.target.value)}
                    placeholder="name@example.com"
                    required
                    className="w-full pl-9 pr-3.5 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                    disabled={isLoading}
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('Mật khẩu', 'Password')}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <Lock className="w-4 h-4" />
                  </div>
                  <input
                    type={showRegisterPassword ? 'text' : 'password'}
                    value={registerPassword}
                    onChange={(e) => setRegisterPassword(e.target.value)}
                    placeholder="Tối thiểu 8 ký tự"
                    required
                    className="w-full pl-9 pr-10 py-2 text-sm rounded-lg border border-slate-300 focus:outline-hidden focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition-colors"
                    disabled={isLoading}
                  />
                  <button
                    type="button"
                    onClick={() => setShowRegisterPassword(!showRegisterPassword)}
                    className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600"
                  >
                    {showRegisterPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>

                {/* Password Strength Meter */}
                {registerPassword.length > 0 && (
                  <div className="mt-2 space-y-1.5 p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-slate-500">{t('Độ an toàn mật khẩu:', 'Password strength:')}</span>
                      <span
                        className={`font-semibold ${
                          passwordStrengthScore === 3
                            ? 'text-emerald-600'
                            : passwordStrengthScore === 2
                            ? 'text-amber-600'
                            : 'text-rose-600'
                        }`}
                      >
                        {passwordStrengthScore === 3
                          ? t('Mạnh', 'Strong')
                          : passwordStrengthScore === 2
                          ? t('Trung bình', 'Fair')
                          : t('Yếu', 'Weak')}
                      </span>
                    </div>

                    <div className="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden flex">
                      <div
                        className={`h-full transition-all duration-300 ${
                          passwordStrengthScore === 3
                            ? 'w-full bg-emerald-500'
                            : passwordStrengthScore === 2
                            ? 'w-2/3 bg-amber-500'
                            : 'w-1/3 bg-rose-500'
                        }`}
                      />
                    </div>

                    <div className="grid grid-cols-1 gap-1 text-[10px] text-slate-600 pt-1">
                      <div className="flex items-center space-x-1">
                        {passwordChecks.length ? (
                          <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                        ) : (
                          <XCircle className="w-3 h-3 text-slate-400" />
                        )}
                        <span>{t('Tối thiểu 8 ký tự', 'At least 8 characters')}</span>
                      </div>
                      <div className="flex items-center space-x-1">
                        {passwordChecks.caseMix ? (
                          <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                        ) : (
                          <XCircle className="w-3 h-3 text-slate-400" />
                        )}
                        <span>{t('Gồm chữ hoa (A-Z) và chữ thường (a-z)', 'Uppercase & lowercase letters')}</span>
                      </div>
                      <div className="flex items-center space-x-1">
                        {passwordChecks.digitsAndSpecial ? (
                          <CheckCircle2 className="w-3 h-3 text-emerald-500" />
                        ) : (
                          <XCircle className="w-3 h-3 text-slate-400" />
                        )}
                        <span>{t('Gồm chữ số (0-9) và ký tự đặc biệt (!@#$...)', 'Numbers & special characters')}</span>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {t('Xác nhận mật khẩu', 'Confirm Password')}
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <Lock className="w-4 h-4" />
                  </div>
                  <input
                    type="password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="••••••••••••"
                    required
                    className={`w-full pl-9 pr-3.5 py-2 text-sm rounded-lg border transition-colors ${
                      confirmPassword && confirmPassword !== registerPassword
                        ? 'border-rose-300 focus:ring-rose-500 focus:border-rose-500'
                        : 'border-slate-300 focus:ring-blue-500 focus:border-blue-500'
                    }`}
                    disabled={isLoading}
                  />
                </div>
              </div>

              <div className="flex items-start space-x-2 pt-1">
                <input
                  type="checkbox"
                  id="agreeTerms"
                  checked={agreeTerms}
                  onChange={(e) => setAgreeTerms(e.target.checked)}
                  className="mt-0.5 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                <label htmlFor="agreeTerms" className="text-xs text-slate-600 cursor-pointer">
                  {t(
                    'Tôi đồng ý với Điều khoản dịch vụ và Chính sách bảo mật dữ liệu của Order Care.',
                    'I agree to Order Care Terms of Service and Privacy Policy.'
                  )}
                </label>
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={isLoading}
                  className="w-full py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold rounded-lg shadow-md hover:shadow-lg transition-all flex items-center justify-center space-x-2 disabled:opacity-50"
                >
                  {isLoading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>{t('Đang tạo tài khoản...', 'Creating account...')}</span>
                    </>
                  ) : (
                    <span>{t('Đăng ký tài khoản', 'Sign Up')}</span>
                  )}
                </button>
              </div>

              <div className="text-center pt-3">
                <span className="text-xs text-slate-500">
                  {t('Đã có tài khoản?', 'Already have an account?')}{' '}
                  <button
                    type="button"
                    onClick={() => {
                      setMode('signin');
                      setLocalError(null);
                    }}
                    className="text-blue-600 font-semibold hover:underline"
                  >
                    {t('Đăng nhập', 'Sign In')}
                  </button>
                </span>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
