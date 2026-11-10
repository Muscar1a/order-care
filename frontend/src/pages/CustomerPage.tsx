import React from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CustomerView } from '../components/customer/CustomerView';

export const CustomerPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const orderId = searchParams.get('orderId') || undefined;

  return (
    <CustomerView
      initialOrderId={orderId}
      onNavigateToShopping={() => {
        navigate('/shopping');
      }}
    />
  );
};
