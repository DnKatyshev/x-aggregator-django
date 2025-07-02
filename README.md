**❌ GOATX**

### API Документация для Интеграции с Мерчантом

### 1\. Введение

Перед началом интеграции требуется получить доступы от аккаунта мерчанта через администратора платформы.

Передайте данные для регистрации на платформе

* Login
* Email

В состав доступов будет входить:

* Password
* API ключ
* Merchant ID
* Merchant contract ID

Вход в личный кабинет мерчанта производится по ссылке [goatx.me](https://goatx.me/) по Login и Password.

---

**2\. Методы Интеграции**

## `POST /api/order/`

Создает заявку по контракту с валидацией подписи.

**Request Body**

| Параметр | Тип | Обязательный | Описание | Пример |
| --- | --- | --- | --- | --- |
| `contract` | string | Да | ID контракта | "13c9ab06-ca33-48a7-9e7d-3ea5beb4fca9" |
| `invid` | string | Да | Уникальный идентификатор заказа | "a9df4244-7b82-421e-b492-fa0b3d19283e" |
| `sum` | string | Да | Сумма платежа | "1200" |
| `signature` | string | Да | SHA256 signature | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c" |
| `way` | string | Нет | Выбранный платежный метод | "card" или "sbp" |
| `card` | string | Нет | номер карты получателя при выводе | "4111111111111111" |

#### Формула Сигнатуры

```php
$signature = hash('sha256', "{$login}:{$sum}:{$invid}:{$api_key}");
```
Если не указать  `way`  то может прийти любой реквизит как "card" так и "sbp"

#### Пример запроса

```
curl -X 'POST' \
  'https://goatx.me/api/order/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: b30cvnilJ53vXlVyf7TtEaJ0W7ZcHcUQnNset0ztVUiIdHh2MXIKxZ4QWPrx79YY' \
  -d '{
  "contract": "13c9ab06-ca33-48a7-9e7d-3ea5beb4fca9",
  "invid": "a9df4244-7b82-421e-b492-fa0b3d19283e",
  "sum": "1200.00",
  "signature": "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c",
}'
```

#### Пример ответа

201: Заявка успешно создана

```
{
  "incoming_amount": 1200,
  "status": "pending",
  "rate": 80.00,
  "invid": "a9df4244-7b82-421e-b492-fa0b3d19283e",
  "currency": "mts_rub",
  "requisite": {
    "card_number": "1111111111111112",
    "fio": "Иванов Иван Иванович"
  },
  "way": "card",
  "country": "RUS",
  "stock_market": "Rapira",
  "id": "b03ef06b-be7b-48c6-8569-eac3fb6e6a3b",
  "created_at": "2025-06-18T11:45:17.151168+00:00"
}
```

400: Ошибка валидации или неверная сигнатура

404: Контракт не найден

## `POST /api/order/raw/`

Создает заявку от имени мерчанта с валидацией подписи.

Если не указать  `way`  то может прийти любой реквизит как "card" так и "sbp"

#### Request Body

| Параметр | Тип | Обязательный | Описание | Пример |
| --- | --- | --- | --- | --- |
| `currency` | string | Да | Валюта платежа | "RUB" |
| `merchant` | string | Да | ID мерчанта | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |
| `invid` | string | Да | Уникальный идентификатор заказа | "a9df4244-7b82-421e-b492-fa0b3d19283e" |
| `sum` | string | Да | Сумма платежа | "1200" |
| `way` | string | Нет | Выбранный платежный метод | "card" или "sbp" |
| `signature` | string | Да | SHA256 signature | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c" |
| `operation` | string | Нет | Тип операции | "Пополнение" |
| `card` | string | Нет | номер карты получателя при выводе | "4111111111111111" |

#### Формула Сигнатуры

```php
$signature = hash('sha256', "{$login}:{$sum}:{$invid}:{$api_key}");
```

#### Пример запроса

```
curl -X 'POST' \
  'https://goatx.me/api/order/raw/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: b30cvnilJ53vXlVyf7TtEaJ0W7ZcHcUQnNset0ztVUiIdHh2MXIKxZ4QWPrx79YY' \
  -d '{
  "currency": "RUB",
  "merchant": "3d67e167-398b-4c12-9bf6-bd05e8cf426c",
  "invid": "a9df4244-7b82-421e-b492-fa0b3d19283e",
  "sum": "1200",
  "way": "card",
  "signature": "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c",
  "operation": "Пополнение",
}'
```

#### Пример ответа

201: Заявка успешно создана

```
{
  "incoming_amount": 1200,
  "status": "pending",
  "invid": "a9df4244-7b82-421e-b492-fa0b3d19283e",
  "requisite": {
    "card_number": "1111 1111 1111 1199",
    "fio": "Иванов Иван Иванович"
  },
  "currency": "vtb_rub",
  "way": "card",
  "country": "RUS",
  "stock_market": "Rapira",
  "rate": 80.0,
  "id": "8cb8dd6c-216e-4444-9ee9-8ff05b5c5a4b",
  "created_at": "2025-06-18T13:20:13.492095+00:00"
}
```

400: Ошибка валидации или неверная сигнатура или не найден контракт

404: Мерчант не найден

## `POST /api/order/check/`

Получить статус по заявки

#### Request Body

| Параметр | Тип | Обязательный | Описание | Пример |
| --- | --- | --- | --- | --- |
| `contract` | string | Да | id контракта | "87a5c280-d2ba-4e0a-b5df-999971b0b835" |
| `invid` | string | Да | id заявки | "17302459245" |
| `signature` | string | Да | SHA256 signature | "60e85af7f505a4f69b9c9df3696d716db588effbed9cb17dff679613a7511703" |

#### Формула Сигнатуры

```python
hash('sha256', f'{login}:{invid}:{api_key}')
```

#### Пример запроса

```
curl -X 'POST' \
  'https://goatx.me/api/order/check/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: 5ErHUQqrc6nGL5qztNtv2I5snlhUcPyWm2L3DOL9LCN63XX102GIPskqYGAotLvr' \
  -d '{
  "contract": "87a5c280-d2ba-4e0a-b5df-999971b0b835",
  "invid": "17302459245",
  "signature": "60e85af7f505a4f69b9c9df3696d716db588effbed9cb17dff679613a7511703"
}'
```

#### Пример ответа

200:

```json
{
  "incoming_amount": 3002,
  "status": "pending",
  "rate": 81.00,
  "invid": "32165ewf56134vg",
  "currency": "sber_rub",
  "requisite": {
    "card_number": "2202000000000000",
    "fio": "Руслан"
  },
  "way": "card",
  "country": "RUS",
  "stock_market": "Rapira",
  "id": "8cb8dd6c-216e-4444-9ee9-8ff05b5c5a4b",
  "created_at": "2025-06-18T13:20:13.492095+00:00"
}
```

400: Bad Request

404: Not Found

## `GET /api/data/currencies/`

Получить список банков и валют

#### Пример запроса

```
curl -X 'GET' \
  'https://goatx.me/api/data/currencies/' \
  -H 'accept: application/json' \
  -H 'X-CSRFTOKEN: 5ErHUQqrc6nGL5qztNtv2I5snlhUcPyWm2L3DOL9LCN63XX102GIPskqYGAotLvr'
```

#### Пример ответа

200:

```json
[
  {
    "id": 1,
    "code": "sber_rub",
    "name": "Сбер_Рубль",
    "asset": {
      "name": "Рубль",
      "code": "RUB"
    },
    "bank": {
      "name": "СБЕР",
      "code": "sber",
      "code_nspk": "100000000111",
      "country": {
        "name": "Россия",
        "code": "RUS"
      }
    }
  }
]
```

В рамках интеграции с нашим платежным флоу последовательность действий такова:



1. Клиент (браузер мерчанта) формирует параметры `sum`, `invid`, `merchant_id`, `timestamp` и рассчитывает подпись:
2. Формат строки для signature (без пробелов): sum:invid:api_key:timestamp:merchant_id
3. Отправляет GET‑запрос на `/merchant/check/` с query‑параметрами
```
   ?sum=<sum>&invid=<invid>&merchant_id=<merchant_id>&timestamp=<timestamp>&signature=<signature>
```
   Сервер проверяет подпись и корректность `timestamp` (предел допустимого отклонения - 1 секунда): если разница между текущим временем и переданным `timestamp` превышает 1 000 мс, подпись считается просроченной.

   1. Если подпись верна - возвращает HTTP 200 и JSON
      * ```
           { "ok": true, "url": "/merchant/?…&signature=…" }
        ```
      * если нет - возвращает ошибку 400 с описанием

   2. Клиент получает из ответа поле `url` и перенаправляет пользователя на него, запускается React приложение оплаты.

   

**2\. Методы Интеграции**

### GET /merchant/check/

Проверяет корректность подписи от мерчанта и при успехе возвращает React-страницу для оплаты. Используется для верификации на клиентской стороне и запуска фронтового платежного флоу.

**Query-параметры**

| Параметр | Тип | Обязательный | Описание | Пример |
| --- | --- | --- | --- | --- |
| invid | string | Да | Уникальный идентификатор заказа | "test" |
| sum | string | Да | Сумма платежа | "1310.00" |
| merchant_id | string | Да | UUID мерчанта | "12b41a9b-6b40-439e-aebe-5405ce7dc38e" |
| timestamp | string | Да | Текущее время UTC в миллисекундах | `"1751390673000"` |
| signature | string | Да | Сигнатура | "adaeba52fbf99ee4bc16f8e5a7d9b5596121636c07fed1c5314f12ae074f312e" |

**Формула подписи**

```
signature = SHA256_HEX("{sum}:{invid}:{api_key}:{timestamp}:{merchant_id}")
```

## 3\. Пример полного скрипта интеграции на Python

```python
import hashlib
from datetime import datetime, timezone
import requests

# Настройки
BASE_URL    = "https://goatx.me"
ENDPOINT    = "/merchant/check/"
FULL_URL    = f"{BASE_URL}{ENDPOINT}"

# Тестовые данные мерчанта
sum_         = "1300.00"
invid        = "test"
merchant_id  = "k7451e0c-2248-4a90-99be-172d63cf5060"
api_key      = "a2545a396e034abd109d5dcaedbb816486a8a99ec82e878089fd19e07a283d1e"

# Генерация timestamp
timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)

# Рассчитываем подпись
raw_string = f"{sum_}:{invid}:{api_key}:{timestamp}:{merchant_id}"
signature  = hashlib.sha256(raw_string.encode()).hexdigest()

# Параметры запроса
params = {
    "sum":         sum_,
    "invid":       invid,
    "merchant_id": merchant_id,
    "timestamp":   str(timestamp),
    "signature":   signature,
}

# Отправляем запрос
response = requests.get(FULL_URL, params=params)

# Обработка ответа
if response.status_code == 200:
    data = response.json()
    if data.get("ok"):
        payment_url = data["url"]
        print("Перенаправляем пользователя на:", payment_url)
    else:
        print("Ошибка:", data)
else:
    print("Ошибка запроса:", response.status_code, response.text)
```

  

**Пример запроса через терминал:**

```bash
curl -v -G "https://goatx.me/merchant/check/" \
  --data-urlencode "sum=1300.00" \
  --data-urlencode "invid=test" \
  --data-urlencode "merchant_id=f7451e0c-2248-4a90-99be-172d63cf5060" \
  --data-urlencode "timestamp=1751390673000" \
  --data-urlencode "signature=adaeba52fbf99ee4bc16f8e5a7d9b5596121636c07fed1c5314f12ae074f312e"
```

При корректных данных вернётся:

```json
{
  "ok": true,
  "url": "/merchant/?sum=1300.00&invid=test&merchant_id=f7451e0c-2248-4a90-99be-172d63cf5060&timestamp=1751390673000&signature=..."
}
```


## `POST /api/appeals/`

Создает апелляцию

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `order_id`       | string   | Да       | id ордера | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `sum`        | string  | Да      | Сумма платежа                       | "1200"                           |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |
| `is_repeat_payment`      | boolean   | Да      | являеться ли апелляцией по повторному платежу на старые реквизиты     | true |
| `files`       | array of string   | Да       | список code`ов файлов, которые загрузили, через add-file | ["3fa85f64-5717-4562-b3fc-2c963f66afa6", ]               |


#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$apikey}:{$order_id}:{$sum}");
```

#### Пример запроса
```
curl -X 'POST' \
  'https://goatx.me/api/appeals/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: YpPFQlIwohVA8601XVwTuPI62Rkf1fODa9hHOYZEA6aNosmvuLlanE3W2zMArcSL' \
  -d '{
  "order_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "sum": "1200",
  "signature": "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c",
  "merchant": "3d67e167-398b-4c12-9bf6-bd05e8cf426c",
  "is_repeat_payment": true
}'
```

#### Пример ответа
201
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "order": "string",
  "sum": 9223372036854776000,
  "user": "string",
  "status": "cancelled",
  "created_datetime": "2025-05-09T14:31:16.384Z",
  "modified_datetime": "2025-05-09T14:31:16.384Z",
  "expiration_datetime": "2025-05-09T14:31:16.384Z",
  "is_repeat_payment": true
}
```

401: Bad Request


## `POST /api/appeals/add-file/`

Добавить файл к будущей апелляции

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `file`       | file or string   | Да       | файл/base64, который хотите загрузить | file.png or base64             |
| `filename`       | string   | нет       | имя файла (если отправляете b64) | "image.png"               |
| `type`        | string  | Да      | тип файла - video|image|document                       | "image"                           |
| `side`      | string   | Да      | сторона апелляции -   merchant|trader    | "trader" |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |
| `order_id`       | string   | Да       | id ордера | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$apikey}:{$order_id}:{$merchant_id}");
```

#### Пример запроса
```
curl -X 'POST' \
  'https://goatx.me/api/appeals/add-file/' \
  -H 'accept: application/json' \
  -H 'X-CSRFTOKEN: YpPFQlIwohVA8601XVwTuPI62Rkf1fODa9hHOYZEA6aNosmvuLlanE3W2zMArcSL' \
  -F 'type=image' \
  -F 'side=trader' \
  -F 'order_id=24eedcf2-d051-4944-a093-de822d2784c0' \
  -F 'signature=3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c' \
  -F 'appeal_id=3fa85f64-5717-4562-b3fc-2c963f66afa6' \
  -F 'merchant=3d67e167-398b-4c12-9bf6-bd05e8cf426c' \
  -F 'file=file.jpg'
```

#### Пример ответа
201: 
`{
    "message": "Файл успешно добавлен",
    "file": {
        "code": "9e9dc6b2-07b6-48f4-ae57-358d99b0f262",
        "file_url": "someurl",
        "type": "image",
        "side": "merchant",
        "created_datetime": "2025-05-21T18:35:19.157468+03:00"
    }
}
`

400: Bad Request


## `POST /api/appeals/check-status/`

Получить статус по апелляции

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `appeal_id`       | string   | Да       | id апелляции | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$apikey}:{$order_id}:{$appeal_id}");
```

#### Пример запроса
```
curl -X 'POST' \
  'https://goatx.me/api/appeals/check-status/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: YpPFQlIwohVA8601XVwTuPI62Rkf1fODa9hHOYZEA6aNosmvuLlanE3W2zMArcSL' \
  -d '{
  "appeal_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "merchant": "3d67e167-398b-4c12-9bf6-bd05e8cf426c",
  "signature": "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"
}'
```

#### Пример ответа
200: ```{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "cancelled"
}```

400: Bad Request

404: Not Found

#### Appeal status:
`approved`, `pending`, `cancelled`