import React, { useState, useEffect } from 'react';
import { Menu, Bell, Sun, User } from 'lucide-react';
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  CardFooter,
  Button,
} from '@/components/ui';

export default function PaymentFlowPage() {
  const [step, setStep] = useState(1);

  function next() {
    if (step < steps.length) setStep(step + 1);
  }

  function prev() {
    if (step > 1) setStep(step - 1);
  }

  // 1. Define steps *after* next()/prev() so we can pass next into CardForm
  const steps = [
    { title: 'Выберите метод оплаты', content: <PaymentMethods /> },
    {
      title: 'Введите данные карты',
      content: <CardForm onPaid={next} />,
    },
    { title: 'Подтвердите оплату', content: <Confirmation /> },
  ];

  return (
    <div className="min-h-screen bg-gray-900 text-white flex flex-col">
      {/* Header */}
      <header className="flex items-center justify-between p-4">
        <div className="flex items-center space-x-4">
          <Button variant="ghost" as="a" href="#">
            <Menu />
          </Button>
          <h1 className="text-xl font-semibold">Payments</h1>
        </div>
        <div className="flex items-center space-x-4">
          <Button variant="ghost" as="a" href="#" className="hover:text-blue-400">
            <Sun />
          </Button>
          <Button variant="ghost" as="a" href="#" className="hover:text-blue-400">
            <Bell />
          </Button>
          <Button variant="ghost" as="a" href="#" className="hover:text-blue-400">
            <User />
          </Button>
          <Button variant="ghost" as="a" href="#" className="hover:text-blue-400">
            <Menu />
          </Button>
        </div>
      </header>

      {/* Flow Box */}
      <div className="flex-1 flex items-center justify-center p-4">
        <Card className="w-full max-w-xl">
          <CardHeader>
            <CardTitle className="text-2xl">{steps[step - 1].title}</CardTitle>
            <div className="mt-2 h-1 bg-gray-800 rounded">
              <div
                className="h-1 bg-blue-500 rounded"
                style={{ width: `${(step / steps.length) * 100}%` }}
              />
            </div>
          </CardHeader>

          <CardContent className="mt-4">
            {steps[step - 1].content}
          </CardContent>

          {/* 2. Only show Prev/Next on steps other than 2 */}
          {step !== 2 && (
            <CardFooter className="flex justify-between pt-4">
              <Button variant="outline" onClick={prev} disabled={step === 1}>
                Назад
              </Button>
              <Button onClick={next} disabled={step === steps.length}>
                Далее
              </Button>
            </CardFooter>
          )}
        </Card>
      </div>
    </div>
  );
}

function PaymentMethods() {
  const methods = ['OTP', 'VTB', 'Сбербанк', 'Альфа-банк', 'МТС', 'СБП', 'Любой банк'];
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
      {methods.map((m) => (
        <Button key={m} className="w-full py-4" variant="secondary">
          {m}
        </Button>
      ))}
    </div>
  );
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
