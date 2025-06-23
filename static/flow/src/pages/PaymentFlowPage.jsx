import React, { useState, useEffect } from 'react';
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  CardFooter,
  Button,
} from '@/components/ui';
import { Navbar } from '@/components/Navbar';
import { createTheme, ThemeProvider } from '@mui/material/styles';
import { useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      // Проверяем, начинается ли cookie с нужного имени
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

export default function PaymentFlowPage() {
  const [isDark, setIsDark] = useState(true);
  const [orderId, setOrderId] = useState(null);
  const [selectedMethod, setSelectedMethod] = useState(null);
  const [contracts, setContracts] = useState([]);
  const [methodsError, setMethodsError] = useState(null);

  const location = useLocation();
  const [paymentParams, setPaymentParams] = useState(null);
  const { t } = useTranslation();

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const invid = params.get('invid');
    const sum   = params.get('sum');
    const merchant_id = params.get('merchant_id');
    if (invid && sum && merchant_id) {
      setPaymentParams({ invid, sum, merchant_id });
    }
  }, [location.search]);

  useEffect(() => {
    const saved = localStorage.getItem('theme');
    setIsDark(saved === 'dark');
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (isDark) root.classList.add('dark');
    else root.classList.remove('dark');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
  }, [isDark]);

  const theme = createTheme({ palette: { mode: isDark ? 'dark' : 'light' } });

  const [step, setStep] = useState(1);
  const steps = [
    {
      title: t('step1_title'),
      content: (
        <PaymentMethods
          onNext={() => setStep(2)}
          selectedMethod={selectedMethod}
          setSelectedMethod={setSelectedMethod}
          setContracts={setContracts}
          paymentParams={paymentParams}
          onError={setMethodsError}
        />
      ),
    },
    {
      title: t('step2_title'),
      content: (
        <CardForm
          onPaid={() => setStep(3)}
          selectedMethod={selectedMethod}
          contracts={contracts}
          setOrderId={setOrderId}
          paymentParams={paymentParams}
        />
      ),
    },
    {
      title: t('step3_title'),
      content: (
        <ScreenshotUpload
          orderId={orderId}
          onNext={() => setStep(4)}
        />
      ),
    },
    {
      title: t('step4_title'),
      content: <Confirmation paymentParams={paymentParams} />, 
    },
  ];

  return (
    <ThemeProvider theme={theme}>
      <div className="min-h-screen bg-gray-50 text-gray-900 dark:bg-gray-900 dark:text-white flex flex-col">
        <Navbar isDark={isDark} toggleTheme={() => setIsDark(!isDark)} />
        <div className="flex-1 flex items-center justify-center p-4">
          <Card className="w-full max-w-xl bg-white dark:bg-gray-800 text-black dark:text-white">
            <CardHeader>
              <CardTitle className="text-2xl">{steps[step - 1].title}</CardTitle>
            </CardHeader>
            <CardContent className="mt-4">{steps[step - 1].content}</CardContent>
            {step < 3 && (
              <CardFooter className="flex justify-between pt-4">
                <Button variant="outline" onClick={() => setStep(step - 1)} disabled={step === 1}>
                  {t('button_back')}
                </Button>
                <Button onClick={() => setStep(step + 1)} disabled={step === 1 && !!methodsError}>
                  {t('button_next')}
                </Button>
              </CardFooter>
            )}
          </Card>
        </div>
      </div>
    </ThemeProvider>
  );
}

function PaymentMethods({ onNext, selectedMethod, setSelectedMethod, setContracts, paymentParams, onError }) {
  const [methods, setMethods] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const { t } = useTranslation();

  useEffect(() => {
    if (!paymentParams) return;
    let isMounted = true;

    async function fetchContracts() {
      try {
        const { merchant_id } = paymentParams;
        const res = await fetch(`/merchant/${merchant_id}/contracts/`);
        if (!res.ok) throw new Error(`Error ${res.status}`);
        const json = await res.json();
        if (!isMounted) return;
    
        // Сохраняем полные данные
        setContracts(json.directions || []);
    
        // Извлекаем все ways как объекты {code, name}
        const allWayObjs = json.directions.flatMap(dir =>
          dir.contracts.flatMap(c => c.ways || [])
        );
        console.log('💡 All way objects:', allWayObjs);
    
        if (!allWayObjs.length) {
          console.warn('⚠️ No ways in contract, falling back to default methods');
          const fallback = [
            { code: 'card',         name: t('payment.card_button') },
            { code: 'sbp',          name: t('payment.sbp_button') },
          ];
          const mappedFallback = fallback.map(({ code, name }) => ({ id: code, label: name }));
          setMethods(mappedFallback);
          onError(null);
          setLoading(false);
          return;
        }
    
        // Убираем дубликаты по code
        const uniqueWayMap = allWayObjs.reduce((acc, { code, name }) => {
          if (!acc.has(code)) acc.set(code, name);
          return acc;
        }, new Map());
    
        // Формируем список кнопок
        const mapped = Array.from(uniqueWayMap.entries()).map(([code, name]) => ({
          id:    code,  // код передаётся в запрос как way
          label: name,  // человекочитаемое название кнопки
        }));
    
        console.log('💡 Mapped payment buttons:', mapped);
        setMethods(mapped);
        onError(null);
      } catch (e) {
        console.error(e);
        const msg = e.message || t('error_no_banks');
        setError(msg);
        onError(msg);
      } finally {
        isMounted && setLoading(false);
      }
    }
    

    fetchContracts();
    return () => { isMounted = false; };
  }, [paymentParams, setContracts, onError, t]);

  if (loading) return <p>{t('loading')}</p>;
  if (error)   return <p className="text-red-500">{error}</p>;

  return (
    <div className="grid grid-cols-2 gap-4">
      {methods.map(({ id, label }) => (
        <Button
          key={id}
          className={`w-full py-2 ${selectedMethod === id ? 'bg-blue-600' : 'bg-gray-200'}`}
          onClick={() => { setSelectedMethod(id); onNext(); }}
        >
          {label}
        </Button>
      ))}
    </div>
  );
}


function CardForm({ onPaid, selectedMethod, contracts, setOrderId, paymentParams }) {
  const [timeLeft, setTimeLeft] = useState(15 * 60);
  const [showConfirm, setShowConfirm] = useState(false);
  const [requisites, setRequisites] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const { t } = useTranslation();

  useEffect(() => {
    const timer = setInterval(() => setTimeLeft(t => (t > 0 ? t - 1 : 0)), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!selectedMethod) return;
    setLoading(true);
    setError(null);
    
    console.log('🔍 Selected method:', selectedMethod);
    async function submitOrder() {
      // Find the first contract whose .ways includes the selectedMethod
      let foundContract = null;
      for (const dir of contracts) {
        for (const c of dir.contracts) {
          if (
            Array.isArray(c.ways) &&
            c.ways.some(w => w.code === selectedMethod)   // ← UPDATED
          ) {
            foundContract = c;
            break;
          }
        }
        if (foundContract) break;
      }

      if (!foundContract) {
        setError('Не удалось найти способ оплаты');
        setLoading(false);
        return;
      }
      try {
        const way = selectedMethod
        const { contract_id } = foundContract;
        const { invid, sum } = paymentParams;
        const res = await fetch('/merchant/submit-order/', {
          method: 'POST',
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify({ contract_id, invid, sum, way}),
        });

        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || t('error_order_creation'));
        }
        const data = await res.json();
        setOrderId(data.id);
        setRequisites(data.requisite);
      } catch (e) {
        console.error(e);
        setError(e.message);
      } finally {
        setLoading(false);
      }
    }
  
    submitOrder();
  }, [selectedMethod, contracts, paymentParams, t]);
  
  const formatTime = sec => {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  };

  const handlePaidClick = () => setShowConfirm(true);
  const confirmPayment = () => { setShowConfirm(false); onPaid(); };

  if (loading) return <p>{t('loading_requisites')}</p>;
  if (error)   return <p className="text-red-500">{error}</p>;

  const { card_number, phone_number, fio, bank } = requisites;
  const sum = paymentParams?.sum;

  return (
    <div className="relative space-y-4 text-left">
      <p className="text-purple-400 text-sm">
        {t('payment.time_left')}: {formatTime(timeLeft)}
      </p>

      <ol className="space-y-2 list-decimal list-inside text-sm text-gray-300">
        <li>{t('payment.steps.open_bank_app')}</li>
        <li>{t('payment.steps.copy_requisites')}</li>
      </ol>

      {/* Bank logo */}
      {bank?.logo && <img src={bank.logo} alt={`${bank.name} logo`} className="h-6 w-6" />}

      {/* Для «По номеру карты» */}
      {selectedMethod?.includes('card') && (                                                  
        <CopyBlock label={t('payment.card_number')} value={card_number} />                   
      )}

      {/* Для «СБП» */}
      {selectedMethod?.includes('sbp') && (                                                   
        <div className="flex items-center space-x-2 text-sm">                                
          <p>{t('payment.phone')}:</p>                                                       
          <Button size="sm" onClick={() => navigator.clipboard.writeText(phone_number)} 
                  className="text-xs bg-gray-700 hover:bg-gray-600">
            {phone_number}
          </Button>
        </div>
      )}

      {fio && <p className="text-sm">{t('payment.fio')}: {fio}</p>}

      <Button className="w-full mt-2 bg-green-600 hover:bg-green-700" onClick={handlePaidClick}>
        {t('payment.paid_button')}
      </Button>

      {showConfirm && (
        <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
          <div className="bg-white dark:bg-gray-700 rounded p-6 max-w-sm text-center space-y-4">
            <p className="font-medium">
              {t('payment.confirm_action')}<br />
              {t('payment.confirm_payment_sum', { sum })}
            </p>
            <div className="flex justify-around pt-2">
              <Button variant="outline" onClick={() => setShowConfirm(false)}>
                {t('payment.cancel')}
              </Button>
              <Button onClick={confirmPayment}>{t('payment.confirm')}</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function CopyBlock({ label, value }) {
  const { t } = useTranslation();
  return (
    <div className="bg-gray-800 rounded p-4 space-y-2">
      <p className="text-sm text-gray-400">{label}</p>
      <div className="flex items-center justify-between">
        <p className="text-lg font-mono">{value}</p>
        <Button size="sm" onClick={() => navigator.clipboard.writeText(value)} className="text-xs bg-gray-700 hover:bg-gray-600">
          {t('copy')}
        </Button>
      </div>
    </div>
  );
}



function ScreenshotUpload({ orderId, onNext }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const { t, i18n } = useTranslation();

  const handleUpload = async () => {
    if (!orderId) {
      console.error('❌ [ScreenshotUpload] orderId не задан! Прерываю upload.');
      setError(t('error_no_orderId') || 'orderId не задан, невозможно загрузить скриншот');
      return;
    }
    if (!file) {
      console.warn('⚠️ [ScreenshotUpload] Нет файла, нечего загружать');
      return;
    }
  
    setLoading(true);
    setError(null);
  
    const formData = new FormData();
    formData.append('screenshot', file);
  
    try {
      const res = await fetch(`/api/order/${orderId}/upload_screenshot/`, {
        method: 'PATCH',
        credentials: 'include',
        headers: {
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: formData,
      });
  
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || res.statusText);
      }     

      const ct = res.headers.get('Content-Type') || '';
      if (!ct.includes('application/json')) {
        const text = await res.text();
        console.error('Ожидался JSON, пришёл не‑JSON:', text);
        throw new Error('Некорректный ответ сервера');
      }
      onNext();
    } catch (err) {
      console.error(err);
      setError(t('error_upload_screenshot') || 'Не удалось загрузить скриншот');
    } finally {
      setLoading(false);
    }
  };
  

  return (
    <div className="space-y-4 text-center">
      <p>{t('step3_title')}</p>
      <input
        type="file"
        accept="image/*"
        onChange={e => setFile(e.target.files?.[0] || null)}
      />
      {file && (
        <p className="text-sm text-gray-400">
          {t('selected')}: {file.name}
        </p>
      )}
      {error && <p className="text-red-500">{error}</p>}
      <Button
        className="mt-4"
        onClick={handleUpload}
        disabled={!file || loading}
      >
        {loading ? t('loading') : t('button')}
      </Button>
    </div>
  );
  
}

function Confirmation() {
  const [paymentParams, setPaymentParams] = useState({
    invid: null,
    sum: null,
    merchant_id: null,
  });
  const { t, i18n } = useTranslation();

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setPaymentParams({
      invid: params.get('invid'),
      sum: params.get('sum'),
      merchant_id: params.get('merchant_id'),
    });
  }, []);

  return (
    <div className="text-center space-y-4">
      <p className="text-3xl font-semibold">{paymentParams.sum}</p>
      <p>{t('payment_success')}</p>

    </div>
  );
}