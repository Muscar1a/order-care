import React from 'react';
import { Outlet } from 'react-router-dom';
import { Navbar } from '../components/common/Navbar';

export const RootLayout: React.FC = () => {
  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-sans selection:bg-blue-100 text-slate-900">
      <Navbar />
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 bg-white py-4 px-4 sm:px-6 lg:px-8 text-center text-xs text-slate-400">
        <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>Order Care • Dual-Language Agentic AI Order Management</span>
          <span>FastAPI + PostgreSQL + pgvector + React 19 + Tailwind CSS</span>
        </div>
      </footer>
    </div>
  );
};
