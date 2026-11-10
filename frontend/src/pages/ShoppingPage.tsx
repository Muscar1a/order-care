import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ShoppingView } from '../components/shopping/ShoppingView';

export const ShoppingPage: React.FC = () => {
  const navigate = useNavigate();

  return (
    <ShoppingView
      onNavigateToOrder={(orderId) => {
        navigate(`/customer?orderId=${encodeURIComponent(orderId)}`);
      }}
      onNavigateToSupport={() => {
        navigate('/customer');
      }}
    />
  );
};
