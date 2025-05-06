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

export default function PaymentFlowPage() {
  const [isDark, setIsDark] = useState(false);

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

  const toggleTheme = () => {
    setIsDark((prev) => !prev);
  };

  const theme = createTheme({
    palette: {
      mode: isDark ? 'dark' : 'light',
    },
  });

  const [step, setStep] = useState(1);
  const steps = [
    { title: 'Выберите метод оплаты', content: <PaymentMethods /> },
    { title: 'Введите данные карты', content: <CardForm onPaid={() => setStep(step + 1)} /> },
    { title: 'Подтвердите оплату', content: <Confirmation /> },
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

            {step !== 2 && (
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

export default function PaymentMethods() {
  const [methods, setMethods] = useState([])      // то, что придёт с бэкенда
  const [selected, setSelected] = useState(null)  // выбранный банк
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    async function fetchContracts() {
      try {
        const response = await fetch('/contracts/')       // ваш маршрут
        if (!response.ok) throw new Error(response.statusText)
        const json = await response.json()
        // ожидаем структуру { directions: [ { give_away: { bank: { name } }, … } ] }
        const banks = json.directions
          .map(dir => dir.give_away.bank)
          .filter(bank => bank && bank.name)             // убираем пустые
          // уникализируем по name
          .reduce((acc, bank) => {
            if (!acc.find(b => b.id === bank.id)) acc.push(bank)
            return acc
          }, [])
        setMethods(banks.map(b => ({ id: b.id, name: b.name })))
      } catch (err) {
        console.error(err)
        setError('Не удалось загрузить методы оплаты')
      } finally {
        setLoading(false)
      }
    }
    fetchContracts()
  }, [])

  if (loading) return <p>Загрузка...</p>
  if (error)   return <p className="text-red-500">{error}</p>

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
      {methods.map(({ id, name }) => {
        const isActive = id === selected
        return (
          <Button
            key={id}
            variant="outline"
            onClick={() => setSelected(id)}
            className={`
              w-full py-4 border transition-colors duration-200
              ${isActive
                ? 'selected'
                : 'border-gray-600 text-gray-200 hover:border-blue-500 hover:text-blue-500'
              }
            `}
          >
            {name}
          </Button>
        )
      })}
    </div>
  )
}

function CardForm({ onPaid }) {
  const [timeLeft, setTimeLeft] = useState(15 * 60); // 15 minutes

  useEffect(() => {
    const timer = setInterval(() => {
      setTimeLeft((t) => (t > 0 ? t - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const formatTime = (sec) => {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  };

  const cardNumber = '1111 1111 1111 1111';
  const amount = '1006 RUB';

  return (
    <div className="space-y-4 text-left">
      <p className="text-purple-400 text-sm">Время на оплату: {formatTime(timeLeft)}</p>

      <ol className="space-y-2 list-decimal list-inside text-sm text-gray-300">
        <li>Откройте приложение вашего банка и перейдите в перевод по номеру карты</li>
        <li>Скопируйте данные для перевода</li>
      </ol>

      <div className="bg-gray-800 rounded p-4 space-y-2">
        <p className="text-sm text-gray-400">Сбербанк</p>
        <div className="flex items-center justify-between">
          <p className="text-lg font-mono">{cardNumber}</p>
          <Button
            size="sm"
            onClick={() => navigator.clipboard.writeText(cardNumber)}
            className="text-xs bg-gray-700 hover:bg-gray-600"
          >
            Копировать
          </Button>
        </div>
      </div>

      <Button className="w-full bg-gradient-to-r from-green-400 to-blue-500 text-black">
        Пополнение Sber Pay
      </Button>

      <div className="flex items-center justify-between p-2 bg-gray-800 rounded">
        <p>Сумма:</p>
        <div className="flex items-center space-x-2">
          <p className="text-lg font-semibold">{amount}</p>
          <Button
            size="sm"
            onClick={() => navigator.clipboard.writeText(amount)}
            className="text-xs bg-gray-700 hover:bg-gray-600"
          >
            Копировать
          </Button>
        </div>
      </div>

      {/* 3. Use this button to advance to the next step */}
      <Button
        className="w-full bg-green-600 hover:bg-green-700 mt-2"
        onClick={onPaid}
      >
        Я оплатил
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
