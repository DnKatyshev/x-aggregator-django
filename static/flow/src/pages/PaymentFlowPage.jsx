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
import { useLocation, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';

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
  const [isDark, setIsDark] = useState(true);
  const [step, setStep] = useState(1);
  const [orderId, setOrderId] = useState(null);
  const [selectedMethod, setSelectedMethod] = useState(null);
  const [contracts, setContracts] = useState([]);
  const [methodsError, setMethodsError] = useState(null);
  const [paymentParams, setPaymentParams] = useState(null);

  const location = useLocation();
  const navigate = useNavigate();
  const { t } = useTranslation();

  // Извлекаем URL-параметры: invid, sum, merchant_id, signature и step
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const invid = params.get('invid');
    const sum = params.get('sum');
    const merchant_id = params.get('merchant_id');
    const stepParam = parseInt(params.get('step'), 10);
    if (invid && sum && merchant_id ) {
      setPaymentParams({ invid, sum, merchant_id });
    }
    if (stepParam >= 1 && stepParam <= 4) {
      setStep(stepParam);
    }
  }, [location.search]);

  // Тема (dark/light)
  useEffect(() => {
    const stored = localStorage.getItem('theme');
    setIsDark(stored === 'dark');
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark);
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
  }, [isDark]);

  const theme = createTheme({ palette: { mode: isDark ? 'dark' : 'light' } });

  // Переход между шагами и сохранение в URL
  const goToStep = newStep => {
    setStep(newStep);
    const params = new URLSearchParams(location.search);
    params.set('step', newStep);
    navigate({ search: params.toString() }, { replace: true });
  };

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
          setOrderId={setOrderId}
          paymentParams={paymentParams}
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
      content: <ScreenshotUpload orderId={orderId} onNext={() => goToStep(4)} />,
    },
    {
      title: t('step4_title'),
      content: <Confirmation paymentParams={paymentParams} />,
    },
  ];

  return (
    <ThemeProvider theme={theme}>
      <div className="min-h-screen flex flex-col bg-gray-50 dark:bg-gray-900">
        <Navbar isDark={isDark} toggleTheme={() => setIsDark(!isDark)} />
        <div className="flex-1 flex items-center justify-center p-4">
          <Card className="w-full max-w-xl">
            <CardHeader>
              <CardTitle className="text-2xl">
                {steps[step - 1].title}
              </CardTitle>
            </CardHeader>
            <CardContent>{steps[step - 1].content}</CardContent>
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
                  disabled={step === 1 && !!methodsError}
                >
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
  const { t } = useTranslation();
  const [methods, setMethods] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!paymentParams) return;
    let active = true;
    (async () => {
      try {
        // Получаем контракты и подпись
        const res = await fetch(`/merchant/${paymentParams.merchant_id}/contracts/`);
        if (!res.ok) throw new Error(`Ошибка ${res.status}`);
        const json = await res.json();
        if (!active) return;
        setContracts(json.directions || []);
        // Сохраняем подпись в paymentParams через URL
        const sig = json.signature;
        const params = new URLSearchParams(location.search);
        params.set('signature', sig);
        window.history.replaceState(null, '', `?${params.toString()}`);
        // Собираем уникальные способы оплаты
        const codes = Array.from(
          new Set(
            json.directions.flatMap(d =>
              d.contracts.flatMap(c => c.ways.map(w => w.code))
            )
          )
        );
        const mapped = codes.map(code => ({ id: code, label: t(`payment.${code}_button`) }));
        setMethods(mapped);
        onError(null);
      } catch (e) {
        setError(e.message);
        onError(e.message);
      } finally {
        active && setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [paymentParams]);

  if (loading) return <p>{t('loading')}</p>;
  if (error) return <p className="text-red-500">{error}</p>;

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

function CardForm({ onPaid, selectedMethod, contracts, setOrderId, paymentParams, contractId }) {
  const { t } = useTranslation();
  const [timeLeft, setTimeLeft] = useState(15 * 60);
  const [showConfirm, setShowConfirm] = useState(false);
  const [requisites, setRequisites] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Таймер обратного отсчёта
  useEffect(() => {
    const timer = setInterval(() => setTimeLeft(t => (t > 0 ? t - 1 : 0)), 1000);
    return () => clearInterval(timer);
  }, []);

  // Создание заказа
  useEffect(() => {
    if (!selectedMethod) return;
    let active = true;
    (async () => {
      setLoading(true);
      setError(null);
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
        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || t('error_order_creation'));
        }
        const data = await res.json();
        active && setOrderId(data.id);
        active && setRequisites(data.requisite);
      } catch (e) {
        active && setError(e.message);
      } finally {
        active && setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [selectedMethod]);

  // Polling статуса каждые 10 сек
  useEffect(() => {
    if (!orderId) return;
    const interval = setInterval(async () => {
      try {
        const res = await fetch('/check/', {
          method: 'POST',
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify({
            contract: contractId,
            invid: paymentParams.invid,
            signature: paymentParams.signature,
          }),
        });
        if (!res.ok) throw new Error('Ошибка проверки статуса');
        const data = await res.json();
        if (data.status === 'paid') {
          clearInterval(interval);
          onPaid();
        }
      } catch (e) {
        console.error(e);
      }
    }, 10000);
    return () => clearInterval(interval);
  }, [orderId]);

  if (loading) return <p>{t('loading_requisites')}</p>;
  if (error) return <p className="text-red-500">{error}</p>;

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
      {requisites && requisites.bank?.logo && (
        <img src={requisites.bank.logo} alt={requisites.bank.name} className="h-6 w-6" />
      )}
      {selectedMethod.includes('card') && (
        <CopyBlock label={t('payment.card_number')} value={requisites.card_number} />
      )}
      {selectedMethod.includes('sbp') && (
        <div className="flex items-center space-x-2 text-sm">
          <p>{t('payment.phone')}:</p>
          <Button size="sm" onClick={() => navigator.clipboard.writeText(requisites.phone_number)}>
            {requisites.phone_number}
          </Button>
        </div>
      )}
      {requisites.fio && <p className="text-sm">{t('payment.fio')}: {requisites.fio}</p>}
      <Button className="w-full mt-2 bg-green-600 hover:bg-green-700" onClick={() => setShowConfirm(true)}>
        {t('payment.paid_button')}
      </Button>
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