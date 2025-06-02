import React, { useState, useEffect } from 'react';
import { Menu, Bell, Sun, User, Moon } from 'lucide-react';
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
  const [isDark, setIsDark] = useState(false);
  const [orderId, setOrderId] = useState(null);  
  const [selectedBank, setSelectedBank] = useState(null);
  const [banks, setBanks] = useState([]);
  const [methodsError, setMethodsError] = useState(null);

  const location = useLocation();
  const [paymentParams, setPaymentParams] = useState(null);

  useEffect(() => {
  }, [orderId]);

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

  const toggleTheme = () => setIsDark(prev => !prev);

  const theme = createTheme({
    palette: { mode: isDark ? 'dark' : 'light' },
  });

  const [step, setStep] = useState(1);
  const steps = [
    {
      title: 'Выберите метод оплаты',
      content: (
        <PaymentMethods
          onNext={() => setStep(2)}
          setSelectedBank={setSelectedBank}
          selectedBank={selectedBank}
          setBanks={setBanks}
          paymentParams={paymentParams}
          onError={setMethodsError}
        />
      ),
    },
    {
      title: 'Оплата по карте',
      content: (
        <CardForm
          onPaid={() => setStep(3)}
          selectedBank={selectedBank}
          banks={banks}
          setOrderId={id => {
            setOrderId(id);
          }}
          paymentParams={paymentParams}
        />
      ),
    },
    {
      title: 'Загрузите чек',
      content: (
        <ScreenshotUpload
          orderId={orderId}         
          onNext={() => setStep(4)}
        />
      ),
    },
    
    { title: 'Подтверждение', content: <Confirmation paymentParams={paymentParams}/> },
  ];
  
  return (
    <ThemeProvider theme={theme}>
      <div className="min-h-screen bg-gray-50 text-gray-900 dark:bg-gray-900 dark:text-white flex flex-col">
        <Navbar isDark={isDark} toggleTheme={toggleTheme} />
        <div className="flex-1 flex items-center justify-center p-4">
          <Card className="w-full max-w-xl bg-white dark:bg-gray-800 text-black dark:text-white">
            <CardHeader>
              <CardTitle className="text-2xl">{steps[step - 1].title}</CardTitle>
            </CardHeader>
            <CardContent className="mt-4">{steps[step - 1].content}</CardContent>
            {step !== 3 && step !== 4 && (
              <CardFooter className="flex justify-between pt-4">
                <Button variant="outline" onClick={() => setStep(step - 1)} disabled={step === 1}>
                  Назад
                </Button>
                <Button
                  onClick={() => setStep(step + 1)}
                  disabled={step === steps.length || (step === 1 && methodsError === 'Нет доступных банков для оплаты')}
                >
                  Далее
                </Button>
              </CardFooter>
            )}
          </Card>
        </div>
      </div>
    </ThemeProvider>
  );
}

function PaymentMethods({
  onNext,
  setSelectedBank,
  selectedBank,
  setBanks,
  paymentParams,
  onError, 
}) {
  const [methods, setMethods] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let isMounted = true;
    if (paymentParams === null) return;

    if (paymentParams.merchant_id) {
      async function fetchContracts() {
        try {
          const merchant_id = paymentParams.merchant_id;
          const response = await fetch(`/merchant/${merchant_id}/contracts/`);
          if (!response.ok) throw new Error(`Ошибка сети: ${response.statusText}`);
          const json = await response.json();

          if (!isMounted) return;

          setBanks(json.directions || []);

          const uniqueBanks = (json.directions || [])
            .map(dir => dir.give_away.bank)
            .filter(b => b && b.name)
            .reduce((acc, b) => {
              if (!acc.find(x => x.id === b.id)) acc.push(b);
              return acc;
            }, []);

          if (uniqueBanks.length === 0) {
            setError('Нет доступных банков для оплаты');
            onError && onError('Нет доступных банков для оплаты');
            return;
          }

          onError && onError(null);
          setMethods(
            uniqueBanks.map(b => ({
              id: b.id,
              name: b.name,
              logo: b.logo || null,
            }))
          );
        } catch (err) {
          if (isMounted) {
            console.error(err);
            setError('Нет доступных банков для оплаты');
            onError && onError('Нет доступных банков для оплаты');
          }
        } finally {
          if (isMounted) setLoading(false);
        }
      }
      fetchContracts();
    } else {
      setError('ID мерчанта не указан');
      onError && onError('ID мерчанта не указан');
      setLoading(false);
    }

    return () => {
      isMounted = false;
    };
  }, [paymentParams, setBanks, onError]);

  if (loading) return <p>Загрузка...</p>;
  if (error)
    return (
      <div className="p-4 bg-red-100 border border-red-400 text-red-700 rounded-md">
        <p>{error}</p>
      </div>
    );

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-6">
      {methods.map(({ id, name, logo }) => (
        <button
          key={id}
          onClick={() => {
            setSelectedBank(name);
            onNext();
          }}
          className={`
            inline-flex items-center gap-2 px-2 py-1.5 border rounded-md shadow-sm transition
            ${selectedBank === name
              ? 'border-blue-500 bg-blue-50'
              : 'border-gray-200 hover:border-blue-400 hover:bg-gray-50'}
          `}
        >
          {logo && (
            <img
              src={logo}
              alt={`${name} logo`}
              className="h-5 w-5 object-contain"
            />
          )}
          <span className="text-sm font-medium whitespace-nowrap">{name}</span>
        </button>
      ))}
    </div>
  );
}

function CardForm({ onPaid, selectedBank, banks, setOrderId, paymentParams }) {
  const [timeLeft, setTimeLeft] = useState(15 * 60);
  const [showConfirm, setShowConfirm] = useState(false);
  const [requisites, setRequisites] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const timer = setInterval(() => setTimeLeft(t => (t > 0 ? t - 1 : 0)), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!selectedBank || !paymentParams) return;
    
    async function submitOrder() {
      setLoading(true);
      setError(null);
      try {
        const direction = banks.find(d => d.give_away.bank.name === selectedBank);
        if (!direction || !direction.contracts.length) {
          throw new Error('Контракт не найден');
        }
        const contract = direction.contracts[0].contract_id;
        const { invid, sum } = paymentParams;

        const body = { contract_id: contract, invid, sum };
        const res = await fetch('/merchant/submit-order/', {
          method: 'POST',
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify(body),
        });
        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || 'Ошибка создания заявки');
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
  }, [selectedBank, banks, paymentParams]);


  const formatTime = sec => {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  };

  const handlePaidClick = () => setShowConfirm(true);
  const confirmPayment = () => {
    setShowConfirm(false);
    onPaid();
  };

  if (loading) return <p>Загрузка реквизитов…</p>;
  if (error) return <p className="text-red-500">{error}</p>;
  const { card_number, phone_number, fio } = requisites || {};
  const sum = paymentParams?.sum || "0.00";

  return (
    <div className="relative space-y-4 text-left">
      <p className="text-purple-400 text-sm">Время на оплату: {formatTime(timeLeft)}</p>

      {!selectedBank && banks.length > 0 && (
        <div className="space-y-2">
          <p className="text-sm text-gray-300">Выберите банк:</p>
          {banks.map((d, idx) => (
            <Button
              key={idx}
              className="w-full bg-blue-600 hover:bg-blue-700"
              onClick={() => setSelectedBank(d.give_away.bank.name)}
            >
              {d.give_away.bank.name}
            </Button>
          ))}
        </div>
      )}

      {selectedBank && (
        <>
          <ol className="space-y-2 list-decimal list-inside text-sm text-gray-300">
            <li>Откройте приложение вашего банка и перейдите в перевод</li>
            <li>Скопируйте нужные реквизиты ниже</li>
          </ol>

          {card_number && <CopyBlock label="Номер карты" value={card_number} />}
          {phone_number && (
            <div className="flex items-center space-x-2 text-sm">
              <p>Телефон:</p>
              <Button
                size="sm"
                onClick={() => navigator.clipboard.writeText(phone_number)}
                className="text-xs bg-gray-700 hover:bg-gray-600"
              >
                {phone_number}
              </Button>
            </div>
          )}
          {fio && <p className="text-sm">ФИО: {fio}</p>}

          <Button className="w-full bg-green-600 hover:bg-green-700 mt-2" onClick={handlePaidClick}>
            Я оплатил
          </Button>
        </>
      )}

    
      {showConfirm && (
        <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
          <div className="bg-white dark:bg-gray-700 rounded p-6 max-w-sm text-center space-y-4">
            <p className="font-medium">
              Подтвердите действие:<br />
              вы уверены, что хотите подтвердить оплату суммы {sum}?
            </p>
            <div className="flex justify-around pt-2">
              <Button variant="outline" onClick={() => setShowConfirm(false)}>
                Отмена
              </Button>
              <Button onClick={confirmPayment}>Подтвердить</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}


function CopyBlock({ label, value }) {
  return (
    <div className="bg-gray-800 rounded p-4 space-y-2">
      <p className="text-sm text-gray-400">{label}</p>
      <div className="flex items-center justify-between">
        <p className="text-lg font-mono">{value}</p>
        <Button
          size="sm"
          onClick={() => navigator.clipboard.writeText(value)}
          className="text-xs bg-gray-700 hover:bg-gray-600"
        >
          Копировать
        </Button>
      </div>
    </div>
  );
}


function ScreenshotUpload({ orderId, onNext }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleUpload = async () => {
    if (!orderId) {
      console.error('❌ [ScreenshotUpload] orderId не задан! Прерываю upload.');
      setError('orderId не задан, невозможно загрузить скриншот');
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

      onNext();
    } catch (err) {
      console.error(err);
      setError('Не удалось загрузить скриншот');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4 text-center">
      <p>Прикрепите скриншот квитанции:</p>
      <input
        type="file"
        accept="image/*"
        onChange={e => setFile(e.target.files?.[0] || null)}
      />
      {file && <p className="text-sm text-gray-400">Выбрано: {file.name}</p>}
      {error && <p className="text-red-500">{error}</p>}
      <Button
        className="mt-4"
        onClick={handleUpload}
        disabled={!file || loading}
      >
        {loading ? 'Загрузка...' : 'Прикрепить файл и продолжить'}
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
      <p>Сделка</p>
      <p className="text-3xl font-semibold">{paymentParams.sum}</p>
      <p>Платёж успешно выполнен!</p>
    </div>
  );
}