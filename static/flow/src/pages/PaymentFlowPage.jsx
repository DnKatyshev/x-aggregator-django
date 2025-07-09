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
import { useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { setTheme, getInitialTheme } from '../themeUtils';
import ToggleThemeButton from '../components/ToggleThemeButton'
import { validateInvid, extractOriginalInvid } from '../invidUtils';

function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

export default function PaymentFlowPage() {
  const [isDark, setIsDark] = useState(getInitialTheme());
  const [orderId, setOrderId] = useState(null);
  const [contracts, setContracts] = useState([]);
  const [methodsError, setMethodsError] = useState(null);
  const [paymentParams, setPaymentParams] = useState(() => {
    const saved = sessionStorage.getItem('paymentParams');
    return saved ? JSON.parse(saved) : null;
  });
  const [step, setStep] = useState(() => {
    const saved = sessionStorage.getItem('paymentStep');
    return saved ? Number(saved) : 1;
  });
  const [selectedMethod, setSelectedMethod] = useState(() => {
    return sessionStorage.getItem('paymentMethod') || null;
  });
  const [orderData, setOrderData] = useState(() => {
    const stored = sessionStorage.getItem('orderData');
    return stored ? JSON.parse(stored) : { orderId: null, requisites: null };
  });

  const location = useLocation();
  const navigate = useNavigate();
  const { t } = useTranslation();

  useEffect(() => {
    setTheme(isDark);
  }, [isDark]);

  useEffect(() => {
    if (!location.search) return;
  
    const params = new URLSearchParams(location.search);
    const rawInvid = params.get('invid');
    const timestamp = params.get('timestamp');
  
    if (!rawInvid || !timestamp) {
      navigate('/error/invalid-invid', { replace: true });
      return;
    }
  
    const validRaw = validateInvid(rawInvid, Number(timestamp));
  
    if (!validRaw) {
      navigate('/error/invalid-invid', { replace: true });
      return;
    }
  
    const invid = extractOriginalInvid(rawInvid);
  
    const allParams = {
      ...Object.fromEntries(params.entries()),
      invid,             
    };
  
    setPaymentParams(allParams);
    sessionStorage.setItem('paymentParams', JSON.stringify(allParams));
    navigate(location.pathname, { replace: true });
  }, [location.search, location.pathname, navigate]);
  
  
  useEffect(() => {
    sessionStorage.setItem('paymentStep', step);
  }, [step]);
  
  useEffect(() => {
    if (selectedMethod) {
      sessionStorage.setItem('paymentMethod', selectedMethod);
    }
  }, [selectedMethod]);
  
  useEffect(() => {
    sessionStorage.setItem('orderData', JSON.stringify(orderData));
  }, [orderData]);


  // Re-fetch contracts on refresh when coming to step 2
  useEffect(() => {
    if (paymentParams && selectedMethod && contracts.length === 0) {
      console.log("paymentParams:", paymentParams);
      let active = true;
      (async () => {
        const res = await fetch(
          `/merchant/${paymentParams.merchant_id}/contracts/?invid=${paymentParams.invid}`
        );
        if (res.ok && active) {
          const json = await res.json();
          setContracts(json.directions || []);
        }
      })();
      return () => { active = false; };
    }
  }, [paymentParams, selectedMethod]);

  if (!paymentParams) return <p className="text-center mt-4">{t('loading')}</p>;

  const goToStep = n => setStep(n);

  const steps = [
    {
      title: t('step1_title'),
      content: (
        <PaymentMethods
          onNext={() => goToStep(2)}
          selectedMethod={selectedMethod}
          setSelectedMethod={setSelectedMethod}
          setContracts={setContracts}
          paymentParams={paymentParams}
          setPaymentParams={setPaymentParams}
          onError={setMethodsError}
        />
      ),
    },
    {
      title: selectedMethod === 'sbp'
        ? t('payment.sbp_full_name')
        : t('step2_title'),
      content: (
        <CardForm
          onPaid={() => goToStep(3)}
          selectedMethod={selectedMethod}
          contracts={contracts}
          orderId={orderId}
          setOrderId={setOrderId}
          paymentParams={paymentParams}
          orderData={orderData}
          setOrderData={setOrderData}
          contractId={
            contracts
              .flatMap(d => d.contracts)
              .find(c => c.ways.some(w => w.code === selectedMethod))
              ?.contract_id
          }
        />
      ),
    },
    {
      title: t('step3_title'),
      content: <ScreenshotUpload orderId={orderData?.orderId} onNext={() => goToStep(4)} />,
    },
    {
      title: t('step4_title'),
      content: <Confirmation paymentParams={paymentParams} />,
    },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-white dark:bg-gray-900 text-black dark:text-white">
        <Navbar isDark={isDark} toggleTheme={() => setIsDark(!isDark)} />
        <div className="flex-1 flex items-center justify-center p-4">
          <Card className="w-full max-w-xl bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-700 shadow-lg">
            <CardHeader>
              <CardTitle className="text-2xl text-gray-800 dark:text-gray-100">
                {steps[step - 1].title}
              </CardTitle>
            </CardHeader>
            <CardContent className="text-gray-700 dark:text-gray-200">
              {steps[step - 1].content}
            </CardContent>
            {step < 3 && (
              <CardFooter className="flex justify-between pt-4">
                <Button
                  variant="outline"
                  onClick={() => goToStep(step - 1)}
                  disabled={step === 1}
                >
                  {t('button_back')}
                </Button>
                <Button
                  onClick={() => goToStep(step + 1)}
                  className="bg-blue-600 text-white hover:bg-blue-700"
                  disabled={step === 1 && !!methodsError}
                >
                  {t('button_next')}
                </Button>
              </CardFooter>
            )}
          </Card>
        </div>
      </div>
  );
}  

function PaymentMethods({ onNext, selectedMethod, setSelectedMethod, setContracts, paymentParams, setPaymentParams, onError }) {
  const { t } = useTranslation();
  const [methods, setMethods] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!paymentParams) return;

    let active = true;

    const fetchContracts = async () => {
      console.log('▶ Fetching contracts for merchant:', paymentParams.merchant_id);

      try {
        const res = await fetch(
          `/merchant/${paymentParams.merchant_id}/contracts/?invid=${paymentParams.invid}`
        );
        console.log('▶ Response status:', res.status); 

        if (!res.ok) throw new Error(`Ошибка ${res.status}`);

        const json = await res.json();
        if (!active) return;

        console.log('▶ Contracts response:', json); 

        setContracts(json.directions || []);

        const updatedParams = {
          ...paymentParams,
          contract_signature: json.signature,
          return_url: json.return_url ?? null,
        };

        setPaymentParams(updatedParams);
        sessionStorage.setItem('paymentParams', JSON.stringify(updatedParams));
        console.log('▶ Updated paymentParams saved to sessionStorage'); 
        const allWays = json.directions
          ?.flatMap(d => d.contracts)
          ?.flatMap(c => (Array.isArray(c.ways) ? c.ways : [c.ways]))
          ?.map(w => w.code);

        const codes = Array.from(new Set(allWays));
        const mapped = codes.map(code => ({
          id: code,
          label: t(`payment.${code}_button`)
        }));

        console.log('▶ Available payment methods:', mapped); 

        setMethods(mapped);
        onError(null);
      } catch (e) {
        console.error('⛔ Error fetching contracts:', e); 
        setError(e.message);
        onError(e.message);
      } finally {
        if (active) {
          setLoading(false);
          console.log('✔ Fetch finished'); 
        }
      }
    };

    fetchContracts();

    return () => {
      active = false;
      console.log('⚠ useEffect cleanup'); 
    };
  }, [paymentParams]);

  if (loading) return <p>{t('loading')}</p>;
  if (error) return <p className="text-red-500">{error}</p>;

  return (
    <div className="grid grid-cols-2 gap-4">
      {methods.map(({ id, label }) => (
        <Button
          key={id}
          className={`w-full py-2 ${selectedMethod === id ? 'bg-blue-600' : 'bg-gray-200'}`}
          onClick={() => {
            setSelectedMethod(id);
            onNext();
          }}
        >
          {label}
        </Button>
      ))}
    </div>
  );
}

function CardForm({ onPaid, selectedMethod, contracts, orderId, setOrderId, paymentParams, orderData, setOrderData, contractId }) {
  const { t } = useTranslation();
  const [timeLeft, setTimeLeft] = useState(15 * 60);
  const [showConfirm, setShowConfirm] = useState(false);
  const [isConfirmed, setIsConfirmed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showProcessingMessage, setShowProcessingMessage] = useState(false);

  // Таймер обратного отсчёта
  useEffect(() => {
    const timer = setInterval(() => setTimeLeft(t => (t > 0 ? t - 1 : 0)), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
  
    console.log('useEffect start', { selectedMethod, orderData });
  
    if (selectedMethod && !orderData.requisites) {
      setOrderId(null);
  
      (async () => {
        setLoading(true);
        setError(null);
  
        console.log('Submitting order...', {
          contract_id: contractId,
          invid: paymentParams.invid,
          sum: paymentParams.sum,
          way: selectedMethod,
        });
  
        try {
          const res = await fetch('/merchant/submit-order/', {
            method: 'POST',
            credentials: 'include',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify({
              contract_id: contractId,
              invid: paymentParams.invid,
              sum: paymentParams.sum,
              way: selectedMethod,
            }),
          });
  
          console.log('Response status:', res.status);
  
          if (!res.ok) {
            const err = await res.json();
            console.error('Error response body:', err);
            throw new Error(err.detail || t('error_order_creation'));
          }
  
          const data = await res.json();
          console.log('Order created, response data:', data);
  
          if (active) {
            setOrderData({ orderId: data.id, requisites: data.requisite });
            setOrderId(data.id);
            console.log('State updated:', {
              orderId: data.id,
              requisites: data.requisite,
            });
          }
        } catch (e) {
          console.error('Fetch error:', e);
          if (active) setError(e.message);
        } finally {
          console.log('Finished submitting order');
          if (active) setLoading(false);
        }
      })();
    }
  
    return () => {
      active = false;
      console.log('useEffect cleanup');
    };
  }, [selectedMethod, contractId, paymentParams, orderData, t]);
  
  
  useEffect(() => {
    if (orderData?.orderId && !orderId) {
      setOrderId(orderData.orderId);
    }
  }, [orderData, orderId]);

  // Polling статуса каждые 10 сек
  useEffect(() => {
    if (!orderData.orderId) return;
  
    const timeout = setTimeout(() => {
      setShowProcessingMessage(true);
    }, 30000); // 30 сек
  
    let interval = setInterval(async () => {
      try {
        const res = await fetch('/api/order/check/', {
          method: 'POST',
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify({
            contract: contractId,
            invid: paymentParams.invid,
            signature: paymentParams.contract_signature,
          }),
        });
        if (!res.ok) throw new Error('Ошибка проверки статуса');
        const data = await res.json();
        console.log("[CardForm] status response:", data);
  
        if (data.status === 'confirmed') {
          setIsConfirmed(true);
          clearInterval(interval);
          clearTimeout(timeout); // отменяем сообщение
        }
      } catch (e) {
        console.error(e);
      }
    }, 10000);
  
    return () => {
      clearInterval(interval);
      clearTimeout(timeout);
    };
  }, [orderData.orderId, contractId, paymentParams]);
  

  // Если ошибка при создании заказа
  if (error) return <p className="text-red-500">{error}</p>;

  // Показываем спиннер пока нет requisites
  if (!orderData.requisites) return (
    // <<< changed: reuse saved requisites loader
    <p>{t('loading_requisites')}</p>
  );

  const formatTime = sec => {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  };
  
  return (
    <div className="relative space-y-4 text-left">
      <p className="text-purple-400 text-sm">
        {t('payment.time_left')}: {formatTime(timeLeft)}
      </p>
      <ol className="space-y-2 list-decimal list-inside text-sm text-gray-300">
        <li>{t('payment.steps.open_bank_app')}</li>
        <li>{t('payment.steps.copy_requisites')}</li>
      </ol>
      {/* Отображаем сохранённые реквизиты из orderData.requisites */}
      {orderData.requisites.bank?.logo && (
        <img src={orderData.requisites.bank.logo} alt={orderData.requisites.bank.name} className="h-6 w-6" />
      )}
      {selectedMethod.includes('card') && (
        <CopyBlock label={t('payment.card_number')} value={orderData.requisites.card_number} />
      )}
      {selectedMethod.includes('sbp') && (
        <div className="flex items-center space-x-2 text-sm">
          <p>{t('payment.phone')}:</p>
          <Button size="sm" onClick={() => navigator.clipboard.writeText(orderData.requisites.phone_number)}>
            {orderData.requisites.phone_number}
          </Button>
        </div>
      )}
      {!isConfirmed && showProcessingMessage && (
        <p className="text-yellow-400 text-sm">{t('payment.processing')}</p>
      )}      
      {orderData.requisites.fio && <p className="text-sm">{t('payment.fio')}: {orderData.requisites.fio}</p>}
      {isConfirmed && (
        <Button
          className="w-full mt-2 bg-green-600 hover:bg-green-700"
          onClick={() => setShowConfirm(true)}
        >
          {t('payment.paid_button')}
        </Button>
      )}
      {showConfirm && (
        <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
          <div className="bg-white dark:bg-gray-700 rounded p-6 max-w-sm text-center space-y-4">
            <p className="font-medium">
              {t('payment.confirm_action')}<br />
              {t('payment.confirm_payment_sum', { sum: paymentParams.sum })}
            </p>
            <div className="flex justify-around pt-2">
              <Button variant="outline" onClick={() => setShowConfirm(false)}>
                {t('payment.cancel')}
              </Button>
              <Button onClick={() => { setShowConfirm(false); onPaid(); }}>{t('payment.confirm')}</Button>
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

function Confirmation({ paymentParams }) {
  const { t } = useTranslation();

  useEffect(() => {
    if (!paymentParams.return_url) return;

    const timer = setTimeout(() => {
      window.location.href = paymentParams.return_url;
    }, 3000);

    return () => clearTimeout(timer);
  }, [paymentParams.return_url]);

  return (
    <div className="text-center space-y-4">
      <p className="text-3xl font-semibold">{paymentParams.sum}</p>
      <p>{t('payment_success')}</p>
    </div>
  );
}
