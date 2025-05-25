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
import sha256 from 'crypto-js/sha256';

function getCookie(name) {
  const matches = document.cookie.match(
    new RegExp('(?:^|; )' + name.replace(/([.$?*|{}()[\]\\/+^])/g, '\\$1') + '=([^;]*)')
  );
  return matches ? decodeURIComponent(matches[1]) : undefined;
}

export default function PaymentFlowPage() {
  const [isDark, setIsDark] = useState(false);
  const [orderId, setOrderId] = useState(null);  
  const [selectedBank, setSelectedBank] = useState(null);
  const [banks, setBanks] = useState([]);

  useEffect(() => {
    console.log(`🕵️‍♀️ [PaymentFlowPage] Сейчас orderId =`, orderId);
  }, [orderId]);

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
            console.log(`✅ [CardForm] Получен orderId =`, id);
            setOrderId(id);
          }}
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
    
    { title: 'Подтверждение', content: <Confirmation /> },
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
                <Button onClick={() => setStep(step + 1)} disabled={step === steps.length}>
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

function PaymentMethods({ onNext, setSelectedBank, selectedBank, setBanks }) {
  const [methods, setMethods] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    async function fetchContracts() {
      try {
        const merchant_id = "22fa0a7c-5fb3-4be7-9c11-3d6ad5a67051";
        const response = await fetch(`/merchant/${merchant_id}/contracts/`);
        if (!response.ok) throw new Error(response.statusText);
        const json = await response.json();

        // Сохраняем directions для следующих шагов
        setBanks(json.directions);

        // Извлекаем уникальные банки с логотипами
        const uniqueBanks = json.directions
          .map(dir => dir.give_away.bank)
          .filter(b => b && b.name)
          .reduce((acc, b) => {
            if (!acc.find(x => x.id === b.id)) acc.push(b);
            return acc;
          }, []);

        // Формируем массив с нужными полями
        setMethods(uniqueBanks.map(b => ({
          id: b.id,
          name: b.name,
          logo: b.logo  // URL логотипа, например '/media/banks/raiffeisen.png'
        })));
      } catch (err) {
        console.error(err);
        setError('Не удалось загрузить методы оплаты');
      } finally {
        setLoading(false);
      }
    }
    fetchContracts();
  }, [setBanks]);

  if (loading) return <p>Загрузка...</p>;
  if (error)   return <p className="text-red-500">{error}</p>;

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
            flex flex-col items-center p-4 border rounded-lg shadow-sm transition
            ${selectedBank === name 
              ? 'border-blue-500 bg-blue-50' 
              : 'border-gray-200 hover:border-blue-400 hover:bg-gray-50'}
          `}
        >
          {logo && (
            <img
              src={logo}
              alt={`${name} logo`}
              className="h-12 mb-2 object-contain"
            />
          )}
          <span className="mt-1 text-sm font-medium">{name}</span>
        </button>
      ))}
    </div>
  );
}


function CardForm({ onPaid, selectedBank, banks, setOrderId }) {
  const [timeLeft, setTimeLeft] = useState(15 * 60);
  const [showConfirm, setShowConfirm] = useState(false);
  const [requisites, setRequisites] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const merchant_id = "22fa0a7c-5fb3-4be7-9c11-3d6ad5a67051";
  const login = "admin1";

  useEffect(() => {
    const timer = setInterval(() => setTimeLeft(t => (t > 0 ? t - 1 : 0)), 1000);
    return () => clearInterval(timer);
  }, []);

  const generateSignature = (sum, invid, apiKey) => {
    const raw = `${login}:${sum}:${invid}:${apiKey}`;
    console.log("raw signture ", raw);
    return sha256(raw).toString();
  };

  useEffect(() => {
    if (!selectedBank) return;

    async function createOrderForBank() {
      try {
        const direction = banks.find(d => d.give_away.bank.name === selectedBank);
        if (!direction || !direction.contracts.length) {
          throw new Error('Контракт не найден');
        }

        const invid = "test";
        const sum = "1000.00";
        const apiKey = "463829d5c389de0b66c1534c75332661d58fe0fb5f924af7ba777466b5979e47";

        const contract = direction.contracts[0].contract_id;
        const body = {
          contract,
          invid,
          sum,
          signature: generateSignature(sum, invid, apiKey),
        };

        console.log("📤 Sending order:", JSON.stringify(body));

        const res = await fetch('/api/order/', {
          method: 'POST',
          credentials: 'include',             // передаём куки
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),  // токен из куки
          },
          body: JSON.stringify(body),
        });
        
        console.log("📥 Response:", res);

        if (!res.ok) {
          const err = await res.json();
          console.log(res.text, ". Line 205")
          throw new Error(err.signature || res.statusText);
        }

        const data = await res.json();
        console.log("✅ Order created:", data);
        setOrderId(data.id);
        setRequisites(data.requisite);
      } catch (err) {
        console.error("❌ Ошибка при создании ордера:", err);
        setError('Не удалось создать ордер');
      } finally {
        setLoading(false);
      }
    }

    createOrderForBank();
  }, [selectedBank, banks]); // Make sure banks is included in the dependency array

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
  console.log("requisites", requisites);
  const { card_number, phone_number, fio } = requisites || {};
  const sum = "1000.00"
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

  useEffect(() => {
    console.log(`📥 [ScreenshotUpload] Пропс orderId =`, orderId);
  }, [orderId]);

  const handleUpload = async () => {
    console.log('🚀 [ScreenshotUpload] Начало handleUpload');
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
  return (
    <div className="text-center space-y-4">
      <p>Сделка № test105</p>
      <p className="text-3xl font-semibold">1006 RUB</p>
      <p>Платёж успешно выполнен!</p>
    </div>
  );
}
