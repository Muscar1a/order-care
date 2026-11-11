import React, { useState, useEffect } from 'react';
import {
  ShoppingBag,
  ShoppingCart,
  Search,
  X,
  Plus,
  Minus,
  Trash2,
  Check,
  Star,
  Truck,
  ArrowRight,
  Sparkles,
  Bot,
  Copy,
  ExternalLink,
  Loader2,
  AlertCircle,
  Filter,
} from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { catalogApi } from '../../api';
import type { ProductItem, CategoryItem, CartItem, CheckoutOutput } from '../../types';

interface ShoppingViewProps {
  onNavigateToOrder?: (orderId: string) => void;
  onNavigateToSupport?: () => void;
}

export const ShoppingView: React.FC<ShoppingViewProps> = ({
  onNavigateToOrder,
  onNavigateToSupport,
}) => {
  const { lang, t } = useLanguage();

  const [products, setProducts] = useState<ProductItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState<string>('default');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Cart state
  const [cart, setCart] = useState<CartItem[]>([]);
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [paymentType, setPaymentType] = useState<'credit_card' | 'boleto' | 'voucher' | 'debit_card'>('credit_card');
  const [isCheckingOut, setIsCheckingOut] = useState(false);

  // Detail Modal
  const [selectedProduct, setSelectedProduct] = useState<ProductItem | null>(null);

  // Checkout Success
  const [checkoutSuccess, setCheckoutSuccess] = useState<CheckoutOutput | null>(null);
  const [copiedOrderId, setCopiedOrderId] = useState(false);

  // Quick feedback toast
  const [addedProductId, setAddedProductId] = useState<string | null>(null);

  // Load products
  const fetchProducts = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const res = await catalogApi.getProducts({
        category: selectedCategory !== 'all' ? selectedCategory : undefined,
        search: searchQuery.trim() || undefined,
        sort_by: sortBy !== 'default' ? sortBy : undefined,
      });
      setProducts(res.products || []);
      if (res.categories && res.categories.length > 0) {
        setCategories(res.categories);
      }
    } catch (err: unknown) {
      console.error('Failed to load products:', err);
      setError(err instanceof Error ? err.message : 'Không thể tải danh mục sản phẩm');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, [selectedCategory, sortBy]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    fetchProducts();
  };

  const handleAddToCart = (product: ProductItem, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    setCart((prev) => {
      const existing = prev.find((item) => item.product.product_id === product.product_id);
      if (existing) {
        return prev.map((item) =>
          item.product.product_id === product.product_id
            ? { ...item, quantity: Math.min(10, item.quantity + 1) }
            : item
        );
      }
      return [...prev, { product, quantity: 1 }];
    });
    setAddedProductId(product.product_id);
    setTimeout(() => setAddedProductId(null), 1500);
  };

  const handleUpdateQuantity = (productId: string, delta: number) => {
    setCart((prev) =>
      prev
        .map((item) => {
          if (item.product.product_id === productId) {
            const newQty = item.quantity + delta;
            return newQty > 0 ? { ...item, quantity: Math.min(10, newQty) } : null;
          }
          return item;
        })
        .filter((item): item is CartItem => item !== null)
    );
  };

  const handleRemoveFromCart = (productId: string) => {
    setCart((prev) => prev.filter((item) => item.product.product_id !== productId));
  };

  // Tally cart amounts
  const cartItemsCount = cart.reduce((sum, item) => sum + item.quantity, 0);
  const cartSubtotalCentavos = cart.reduce(
    (sum, item) => sum + item.product.price_centavos * item.quantity,
    0
  );
  const cartFreightCentavos = cart.reduce(
    (sum, item) => sum + item.product.freight_centavos * item.quantity,
    0
  );
  const cartTotalCentavos = cartSubtotalCentavos + cartFreightCentavos;

  const handleCheckout = async () => {
    if (cart.length === 0) return;
    try {
      setIsCheckingOut(true);
      const res = await catalogApi.checkout({
        items: cart.map((item) => ({
          product_id: item.product.product_id,
          quantity: item.quantity,
        })),
        payment_type: paymentType,
      });
      setCheckoutSuccess(res);
      setCart([]);
      setIsCartOpen(false);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Đặt hàng thất bại. Quý khách vui lòng thử lại.');
    } finally {
      setIsCheckingOut(false);
    }
  };

  const handleCopyOrderId = (orderId: string) => {
    navigator.clipboard.writeText(orderId);
    setCopiedOrderId(true);
    setTimeout(() => setCopiedOrderId(false), 2000);
  };

  const getCategoryColor = (cat: string) => {
    switch (cat) {
      case 'utilidades_domesticas':
        return 'from-amber-500 to-orange-500 text-amber-50';
      case 'cool_stuff':
      case 'eletronicos':
        return 'from-cyan-500 to-blue-500 text-cyan-50';
      case 'pet_shop':
        return 'from-emerald-500 to-teal-500 text-emerald-50';
      case 'beleza_saude':
        return 'from-pink-500 to-rose-500 text-pink-50';
      case 'ferramentas_jardim':
        return 'from-lime-500 to-green-600 text-lime-50';
      case 'consoles_games':
        return 'from-purple-500 to-indigo-600 text-purple-50';
      default:
        return 'from-blue-600 to-indigo-600 text-blue-50';
    }
  };

  return (
    <div className="w-full max-w-screen-2xl 2xl:max-w-(--breakpoint-2xl) mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-8">
      {/* Hero Header */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-r from-blue-900 via-indigo-900 to-slate-900 p-8 sm:p-10 text-white shadow-xl">
        <div className="absolute -right-10 -bottom-10 w-72 h-72 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 max-w-2xl space-y-4">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-blue-500/20 text-blue-200 text-xs font-semibold border border-blue-400/20 backdrop-blur-xs">
            <ShoppingBag className="w-3.5 h-3.5" />
            <span>{t('Cửa hàng Thương mại Điện tử Olist', 'Olist E-Commerce Store')}</span>
          </div>
          <h1 className="text-2xl sm:text-4xl font-extrabold tracking-tight text-white leading-tight">
            {t(
              'Mua sắm trực tiếp & Trải nghiệm Trợ lý AI',
              'Direct Shopping & Agentic AI Experience'
            )}
          </h1>
          <p className="text-sm text-blue-100/80 leading-relaxed">
            {t(
              'Khám phá danh mục sản phẩm chuẩn Brazil BRL. Khi hoàn tất đơn hàng, bạn có thể ngay lập tức trò chuyện với Trợ lý AI để tra cứu tiến độ, hỏi điều khoản giao nhận và yêu cầu hỗ trợ.',
              'Browse authentic Brazilian products priced in BRL. After checking out, seamlessly consult the AI Assistant to track delivery, review policy clauses, or dispute issues.'
            )}
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2 text-xs text-blue-200">
            <span className="flex items-center space-x-1.5 bg-white/10 px-3 py-1.5 rounded-xl border border-white/10">
              <Truck className="w-3.5 h-3.5 text-blue-300" />
              <span>{t('Giao tiêu chuẩn 14 ngày', 'Standard 14-day Delivery')}</span>
            </span>
            <span className="flex items-center space-x-1.5 bg-white/10 px-3 py-1.5 rounded-xl border border-white/10">
              <Bot className="w-3.5 h-3.5 text-emerald-400" />
              <span>{t('Trợ lý AI hỗ trợ 24/7', '24/7 AI Support & Policies')}</span>
            </span>
          </div>
        </div>
      </div>

      {/* Search, Filter & Cart Bar */}
      <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-4 bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
        {/* Search Input */}
        <form onSubmit={handleSearchSubmit} className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={t(
              'Tìm theo tên sản phẩm, ngành hàng, từ khóa...',
              'Search by product name, category, keyword...'
            )}
            className="w-full pl-10 pr-9 py-2 text-xs sm:text-sm rounded-xl border border-slate-200 focus:outline-hidden focus:ring-2 focus:ring-blue-500 bg-slate-50/50"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => {
                setSearchQuery('');
                catalogApi.getProducts({ category: selectedCategory !== 'all' ? selectedCategory : undefined }).then((res) => setProducts(res.products));
              }}
              className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </form>

        {/* Sort & Cart Button */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 text-xs text-slate-500">
            <Filter className="w-4 h-4 text-slate-400 hidden sm:block" />
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="py-2 px-3 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:outline-hidden focus:ring-2 focus:ring-blue-500"
            >
              <option value="default">{t('Sắp xếp: Mặc định', 'Sort: Default')}</option>
              <option value="price_asc">{t('Giá: Thấp đến Cao', 'Price: Low to High')}</option>
              <option value="price_desc">{t('Giá: Cao đến Thấp', 'Price: High to Low')}</option>
              <option value="rating">{t('Đánh giá: Cao nhất', 'Rating: Highest')}</option>
            </select>
          </div>

          {/* Cart Trigger Button */}
          <button
            type="button"
            onClick={() => setIsCartOpen(true)}
            className="relative flex items-center space-x-2 px-4 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-xl text-xs sm:text-sm font-semibold transition-all shadow-md shadow-blue-500/20 cursor-pointer"
          >
            <ShoppingCart className="w-4 h-4" />
            <span>{t('Giỏ hàng', 'Cart')}</span>
            {cartItemsCount > 0 && (
              <span className="ml-1 bg-white text-blue-700 text-[11px] font-bold px-1.5 py-0.2 rounded-full shadow-xs">
                {cartItemsCount}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* Category Pills Bar */}
      <div className="flex items-center space-x-2 overflow-x-auto pb-2 scrollbar-none">
        <button
          type="button"
          onClick={() => setSelectedCategory('all')}
          className={`shrink-0 px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
            selectedCategory === 'all'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'bg-white hover:bg-slate-100 text-slate-600 border border-slate-200'
          }`}
        >
          {t('Tất cả ngành hàng', 'All Categories')}
        </button>
        {categories.map((cat) => (
          <button
            key={cat.id}
            type="button"
            onClick={() => setSelectedCategory(cat.id)}
            className={`shrink-0 px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
              selectedCategory === cat.id
                ? 'bg-blue-600 text-white shadow-xs'
                : 'bg-white hover:bg-slate-100 text-slate-600 border border-slate-200'
            }`}
          >
            <span>{lang === 'vi' ? cat.name_vi : cat.name_en}</span>
            <span className="ml-1.5 text-[10px] opacity-70">({cat.count})</span>
          </button>
        ))}
      </div>

      {/* Loading & Error States */}
      {isLoading ? (
        <div className="py-20 flex flex-col items-center justify-center space-y-3">
          <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
          <span className="text-xs text-slate-500 font-medium">
            {t('Đang tải danh mục sản phẩm...', 'Loading product catalog...')}
          </span>
        </div>
      ) : error ? (
        <div className="p-6 bg-red-50 rounded-2xl border border-red-200 text-center space-y-2">
          <AlertCircle className="w-6 h-6 text-red-600 mx-auto" />
          <p className="text-xs font-medium text-red-800">{error}</p>
          <button
            type="button"
            onClick={fetchProducts}
            className="px-3 py-1.5 bg-red-600 text-white rounded-xl text-xs font-semibold hover:bg-red-700"
          >
            {t('Thử lại', 'Retry')}
          </button>
        </div>
      ) : products.length === 0 ? (
        <div className="py-20 text-center bg-white rounded-3xl border border-slate-200 p-8 space-y-3">
          <ShoppingBag className="w-10 h-10 text-slate-300 mx-auto" />
          <h3 className="text-sm font-bold text-slate-700">
            {t('Không tìm thấy sản phẩm phù hợp', 'No products found')}
          </h3>
          <p className="text-xs text-slate-400">
            {t('Vui lòng thử đổi từ khóa tìm kiếm hoặc chọn ngành hàng khác.', 'Try altering keywords or category filters.')}
          </p>
        </div>
      ) : (
        /* Products Grid */
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {products.map((product) => {
            const isAdded = addedProductId === product.product_id;
            return (
              <div
                key={product.product_id}
                onClick={() => setSelectedProduct(product)}
                className="group bg-white rounded-2xl border border-slate-200 hover:border-blue-400 hover:shadow-lg transition-all duration-200 flex flex-col overflow-hidden cursor-pointer"
              >
                {/* Product Card Top Visual */}
                <div
                  className={`h-40 bg-gradient-to-tr ${getCategoryColor(
                    product.category
                  )} p-4 flex flex-col justify-between relative`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-wider bg-black/25 px-2 py-0.5 rounded-md backdrop-blur-xs">
                      {lang === 'vi' ? product.category_name_vi : product.category_name_en}
                    </span>
                    {product.badge && (
                      <span className="text-[10px] font-bold bg-amber-400 text-amber-950 px-2 py-0.5 rounded-full shadow-xs">
                        {product.badge}
                      </span>
                    )}
                  </div>

                  <div className="flex items-end justify-between">
                    <div className="text-white/80 text-[11px] font-mono">
                      {product.length_cm}x{product.height_cm}x{product.width_cm} cm
                    </div>
                    <div className="w-10 h-10 rounded-xl bg-white/20 backdrop-blur-sm flex items-center justify-center text-white shadow-inner group-hover:scale-110 transition-transform">
                      <ShoppingBag className="w-5 h-5" />
                    </div>
                  </div>
                </div>

                {/* Card Content */}
                <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                  <div className="space-y-1.5">
                    <div className="flex items-center space-x-1 text-amber-500 text-xs">
                      <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
                      <span className="font-bold">{product.rating}</span>
                      <span className="text-slate-400 text-[11px]">({product.review_count})</span>
                    </div>

                    <h3 className="font-bold text-sm text-slate-900 group-hover:text-blue-600 transition-colors line-clamp-2">
                      {lang === 'vi' ? product.name_vi : product.name_en}
                    </h3>

                    <p className="text-xs text-slate-500 line-clamp-2">
                      {lang === 'vi' ? product.description_vi : product.description_en}
                    </p>
                  </div>

                  {/* Price & Action */}
                  <div className="pt-2 border-t border-slate-100 flex items-center justify-between">
                    <div>
                      <div className="text-base font-extrabold text-slate-900">
                        R$ {product.price_brl}
                      </div>
                      <div className="text-[10px] text-slate-400 flex items-center space-x-1">
                        <Truck className="w-3 h-3 text-slate-400" />
                        <span>+ Ship R$ {product.freight_brl}</span>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => handleAddToCart(product, e)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all flex items-center space-x-1 cursor-pointer shadow-xs ${
                        isAdded
                          ? 'bg-emerald-600 text-white'
                          : 'bg-blue-50 text-blue-700 hover:bg-blue-600 hover:text-white'
                      }`}
                    >
                      {isAdded ? (
                        <>
                          <Check className="w-3.5 h-3.5" />
                          <span>{t('Đã thêm', 'Added')}</span>
                        </>
                      ) : (
                        <>
                          <Plus className="w-3.5 h-3.5" />
                          <span>{t('Thêm giỏ', 'Add')}</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Slide-out Cart Drawer */}
      {isCartOpen && (
        <div className="fixed inset-0 z-50 overflow-hidden flex justify-end">
          <div
            className="fixed inset-0 bg-slate-900/40 backdrop-blur-xs transition-opacity"
            onClick={() => setIsCartOpen(false)}
          />

          <div className="relative w-full max-w-md bg-white shadow-2xl flex flex-col h-full z-10">
            {/* Drawer Header */}
            <div className="p-4 sm:p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
              <div className="flex items-center space-x-2">
                <ShoppingCart className="w-5 h-5 text-blue-600" />
                <h2 className="font-bold text-sm text-slate-900">
                  {t('Giỏ hàng của bạn', 'Shopping Cart')}
                </h2>
                <span className="text-xs bg-blue-100 text-blue-800 font-bold px-2 py-0.5 rounded-full">
                  {cartItemsCount} {t('món', 'items')}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setIsCartOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Cart Items List */}
            <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
              {cart.length === 0 ? (
                <div className="py-20 text-center space-y-3">
                  <ShoppingCart className="w-10 h-10 text-slate-300 mx-auto" />
                  <p className="text-xs text-slate-400 font-medium">
                    {t('Giỏ hàng đang trống.', 'Your cart is currently empty.')}
                  </p>
                  <button
                    type="button"
                    onClick={() => setIsCartOpen(false)}
                    className="text-xs font-semibold text-blue-600 hover:underline"
                  >
                    {t('Khám phá sản phẩm ngay', 'Explore products now')}
                  </button>
                </div>
              ) : (
                cart.map((item) => (
                  <div
                    key={item.product.product_id}
                    className="flex items-center justify-between p-3 rounded-xl border border-slate-100 hover:border-slate-200 bg-slate-50/50 space-x-3"
                  >
                    <div className="flex-1 space-y-1">
                      <h4 className="font-bold text-xs text-slate-900 line-clamp-1">
                        {lang === 'vi' ? item.product.name_vi : item.product.name_en}
                      </h4>
                      <div className="text-[11px] font-mono font-bold text-blue-600">
                        R$ {item.product.price_brl}
                      </div>
                    </div>

                    <div className="flex items-center space-x-1.5">
                      <button
                        type="button"
                        onClick={() => handleUpdateQuantity(item.product.product_id, -1)}
                        className="w-6 h-6 rounded-md bg-white border border-slate-200 flex items-center justify-center text-slate-600 hover:bg-slate-100"
                      >
                        <Minus className="w-3 h-3" />
                      </button>
                      <span className="w-6 text-center text-xs font-bold font-mono">
                        {item.quantity}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleUpdateQuantity(item.product.product_id, 1)}
                        className="w-6 h-6 rounded-md bg-white border border-slate-200 flex items-center justify-center text-slate-600 hover:bg-slate-100"
                      >
                        <Plus className="w-3 h-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleRemoveFromCart(item.product.product_id)}
                        className="p-1 text-slate-400 hover:text-red-500 ml-1"
                        title={t('Xóa', 'Remove')}
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Cart Footer & Checkout */}
            {cart.length > 0 && (
              <div className="p-4 sm:p-5 border-t border-slate-100 bg-slate-50/80 space-y-4">
                {/* Payment Option */}
                <div className="space-y-1.5">
                  <label className="text-xs font-bold text-slate-700">
                    {t('Phương thức thanh toán', 'Payment Method')}
                  </label>
                  <select
                    value={paymentType}
                    onChange={(e) => setPaymentType(e.target.value as any)}
                    className="w-full text-xs py-2 px-3 rounded-xl border border-slate-200 bg-white"
                  >
                    <option value="credit_card">{t('Thẻ tín dụng (Credit Card)', 'Credit Card')}</option>
                    <option value="boleto">{t('Boleto Bancário', 'Boleto Bancário')}</option>
                    <option value="voucher">{t('Phiếu mua hàng (Voucher)', 'Voucher')}</option>
                    <option value="debit_card">{t('Thẻ ghi nợ (Debit Card)', 'Debit Card')}</option>
                  </select>
                </div>

                {/* Money Breakdown */}
                <div className="space-y-1.5 text-xs text-slate-600">
                  <div className="flex justify-between">
                    <span>{t('Tạm tính tiền hàng', 'Items Subtotal')}:</span>
                    <span className="font-mono font-medium">R$ {(cartSubtotalCentavos / 100).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>{t('Phí giao hàng ước tính', 'Estimated Freight')}:</span>
                    <span className="font-mono font-medium">R$ {(cartFreightCentavos / 100).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-sm font-bold text-slate-900 pt-2 border-t border-slate-200">
                    <span>{t('Tổng thanh toán', 'Total Payment')}:</span>
                    <span className="font-mono text-blue-600">R$ {(cartTotalCentavos / 100).toFixed(2)}</span>
                  </div>
                </div>

                {/* Checkout Submit */}
                <button
                  type="button"
                  onClick={handleCheckout}
                  disabled={isCheckingOut}
                  className="w-full py-2.5 px-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-xl text-xs sm:text-sm font-bold transition-all shadow-md shadow-blue-500/20 flex items-center justify-center space-x-2 cursor-pointer disabled:opacity-50"
                >
                  {isCheckingOut ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>{t('Đang xử lý đơn hàng...', 'Processing Order...')}</span>
                    </>
                  ) : (
                    <>
                      <span>{t('Xác nhận đặt hàng', 'Place Order')}</span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Product Detail Modal */}
      {selectedProduct && (
        <div className="fixed inset-0 z-50 overflow-y-auto flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="relative w-full max-w-lg bg-white rounded-3xl shadow-2xl border border-slate-200 p-6 space-y-5 animate-in fade-in zoom-in-95 duration-150">
            <button
              type="button"
              onClick={() => setSelectedProduct(null)}
              className="absolute right-4 top-4 text-slate-400 hover:text-slate-600 p-1.5 rounded-xl hover:bg-slate-100"
            >
              <X className="w-5 h-5" />
            </button>

            <div className="space-y-2">
              <span className="text-[11px] font-bold uppercase tracking-wider bg-blue-100 text-blue-800 px-2.5 py-1 rounded-md">
                {lang === 'vi' ? selectedProduct.category_name_vi : selectedProduct.category_name_en}
              </span>
              <h2 className="text-lg font-bold text-slate-900">
                {lang === 'vi' ? selectedProduct.name_vi : selectedProduct.name_en}
              </h2>
            </div>

            <p className="text-xs text-slate-600 leading-relaxed">
              {lang === 'vi' ? selectedProduct.description_vi : selectedProduct.description_en}
            </p>

            {/* Spec Box */}
            <div className="grid grid-cols-2 gap-3 p-3 rounded-2xl bg-slate-50 border border-slate-100 text-xs">
              <div>
                <span className="text-slate-400 block text-[11px]">{t('Trọng lượng', 'Weight')}</span>
                <span className="font-semibold text-slate-700">{selectedProduct.weight_g} g</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">{t('Kích thước (D x C x R)', 'Dimensions (L x H x W)')}</span>
                <span className="font-semibold text-slate-700">
                  {selectedProduct.length_cm} x {selectedProduct.height_cm} x {selectedProduct.width_cm} cm
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">{t('Đánh giá thực tế', 'Rating Score')}</span>
                <span className="font-semibold text-amber-600">★ {selectedProduct.rating} / 5.0</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">{t('Chính sách hoàn hủy', 'Return Policy')}</span>
                <span className="font-semibold text-indigo-600">{t('Theo POL-02 & CANC-01', 'Per POL-02 & CANC-01')}</span>
              </div>
            </div>

            <div className="flex items-center justify-between pt-3 border-t border-slate-100">
              <div>
                <div className="text-xl font-black text-slate-900">
                  R$ {selectedProduct.price_brl}
                </div>
                <div className="text-xs text-slate-400">
                  + Phí vận chuyển R$ {selectedProduct.freight_brl}
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  handleAddToCart(selectedProduct);
                  setSelectedProduct(null);
                  setIsCartOpen(true);
                }}
                className="px-5 py-2.5 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-xl text-xs font-bold transition-all shadow-md shadow-blue-500/20 flex items-center space-x-1.5 cursor-pointer"
              >
                <ShoppingCart className="w-4 h-4" />
                <span>{t('Thêm & Xem giỏ hàng', 'Add & View Cart')}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Checkout Success Modal */}
      {checkoutSuccess && (
        <div className="fixed inset-0 z-50 overflow-y-auto flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="relative w-full max-w-md bg-white rounded-3xl shadow-2xl border border-slate-200 p-6 sm:p-8 space-y-6 text-center animate-in fade-in zoom-in-95 duration-200">
            <div className="w-16 h-16 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto shadow-inner">
              <Check className="w-8 h-8 stroke-[3]" />
            </div>

            <div className="space-y-1.5">
              <h2 className="text-xl font-extrabold text-slate-900">
                {t('Đặt hàng thành công!', 'Order Placed Successfully!')}
              </h2>
              <p className="text-xs text-slate-500">
                {t(
                  'Đơn hàng của bạn đã được ghi nhận vào cơ sở dữ liệu và đang ở trạng thái xử lý.',
                  'Your order has been recorded into the database and is currently processing.'
                )}
              </p>
            </div>

            {/* Order Summary Box */}
            <div className="p-4 rounded-2xl bg-slate-50 border border-slate-100 text-left space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-slate-200/60">
                <span className="text-xs text-slate-500">{t('Mã đơn hàng', 'Order ID')}:</span>
                <div className="flex items-center space-x-1 font-mono text-xs font-bold text-blue-600">
                  <span>{checkoutSuccess.order_id}</span>
                  <button
                    type="button"
                    onClick={() => handleCopyOrderId(checkoutSuccess.order_id)}
                    className="p-1 hover:bg-slate-200 rounded-sm text-slate-400 hover:text-slate-600"
                    title={t('Sao chép mã đơn', 'Copy Order ID')}
                  >
                    {copiedOrderId ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                  </button>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500">{t('Số lượng sản phẩm', 'Total Items')}:</span>
                <span className="font-semibold text-slate-800">{checkoutSuccess.items_count}</span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500">{t('Tổng tiền thanh toán', 'Total Payment')}:</span>
                <span className="font-mono font-bold text-slate-900">R$ {checkoutSuccess.order_total_brl}</span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-500">{t('Dự kiến giao hàng', 'Est. Delivery')}:</span>
                <span className="font-semibold text-indigo-600">{checkoutSuccess.estimated_delivery_date.slice(0, 10)}</span>
              </div>
            </div>

            {/* Handover to AI Support Assistant */}
            <div className="p-3.5 rounded-2xl bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-100 text-left space-y-2">
              <div className="flex items-center space-x-2 text-xs font-bold text-blue-900">
                <Sparkles className="w-4 h-4 text-blue-600" />
                <span>{t('Bạn muốn hỏi Trợ lý AI về đơn này?', 'Consult AI Assistant about this order?')}</span>
              </div>
              <p className="text-[11px] text-blue-700/80 leading-normal">
                {t(
                  'Bạn có thể hỏi ngay về lộ trình vận chuyển, điều kiện hủy đơn hoặc các chính sách bảo vệ người mua liên quan.',
                  'Ask questions regarding shipping milestones, cancellation rules, or dispute resolution policies right away.'
                )}
              </p>
            </div>

            {/* Actions */}
            <div className="space-y-2">
              <button
                type="button"
                onClick={() => {
                  const oid = checkoutSuccess.order_id;
                  setCheckoutSuccess(null);
                  if (onNavigateToOrder) {
                    onNavigateToOrder(oid);
                  } else if (onNavigateToSupport) {
                    onNavigateToSupport();
                  }
                }}
                className="w-full py-2.5 px-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-white rounded-xl text-xs font-bold transition-all shadow-md shadow-blue-500/20 flex items-center justify-center space-x-2 cursor-pointer"
              >
                <Bot className="w-4 h-4" />
                <span>{t('Trò chuyện với Trợ lý AI về đơn này', 'Chat with AI Assistant about this order')}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>

              <button
                type="button"
                onClick={() => setCheckoutSuccess(null)}
                className="w-full py-2 px-4 text-xs font-semibold text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-xl"
              >
                {t('Tiếp tục mua sắm', 'Continue Shopping')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
