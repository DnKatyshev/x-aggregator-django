import React, { useState } from 'react';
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

  const steps = [
    { title: 'Выберите метод оплаты', content: <PaymentMethods /> },
    { title: 'Введите данные карты', content: <CardForm /> },
    { title: 'Подтвердите оплату', content: <Confirmation /> },
  ];

  function next() {
    if (step < steps.length) setStep(step + 1);
  }

  function prev() {
    if (step > 1) setStep(step - 1);
  }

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

          <CardFooter className="flex justify-between pt-4">
            <Button variant="outline" onClick={prev} disabled={step === 1}>
              Назад
            </Button>
            <Button onClick={next} disabled={step === steps.length}>
              Далее
            </Button>
          </CardFooter>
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


function CardForm() {
  return (
    <form className="space-y-4">
      <input
        type="text"
        placeholder="Номер карты"
        className="w-full p-2 bg-gray-800 rounded"
      />
      <div className="flex space-x-4">
        <input
          type="text"
          placeholder="MM/YY"
          className="flex-1 p-2 bg-gray-800 rounded"
        />
        <input
          type="text"
          placeholder="CVC"
          className="w-24 p-2 bg-gray-800 rounded"
        />
      </div>
    </form>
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
