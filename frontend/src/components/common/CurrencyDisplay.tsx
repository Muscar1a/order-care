import React from 'react';

interface CurrencyDisplayProps {
  centavos: number;
  currency?: string;
  className?: string;
}

export const CurrencyDisplay: React.FC<CurrencyDisplayProps> = ({
  centavos,
  currency = 'BRL',
  className = '',
}) => {
  const value = (centavos / 100).toLocaleString('pt-BR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  return (
    <span className={`font-mono font-semibold tracking-tight ${className}`}>
      <span className="text-xs text-slate-500 mr-1">{currency}</span>
      <span>R$ {value}</span>
    </span>
  );
};
