#  ❌ GOATX 
### API Документация для Интеграции с Мерчантом
### 1. Введение
Перед началом интеграции требуется получить доступы от аккаунта мерчанта через администратора платформы. 
В состав доступов будет входить:
-   ID
-   Login
-   Password
-   Email
-   API ключ

Вход в личный кабинет мерчанта производится по ссылке [goatx.me](https://goatx.me/) по Login и Password.

---
### 2. Методы Интеграции

## `POST /api/order/`

Создает заявку по контракту с валидацией подписи.

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `contract`   | string   | Да      | ID контракта                          | "13c9ab06-ca33-48a7-9e7d-3ea5beb4fca9"                   |
| `invid`      | string   | Да      | Уникальный идентификатор заказа       | "a9df4244-7b82-421e-b492-fa0b3d19283e" |
| `sum`        | string  | Да      | Сумма платежа                       | "1200"                           |
| `signature`  | string   | Да      | SHA256 signature   | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c" |
| `card`       | string   | Нет       | номер карты получателя при выводе  | "4111111111111111"               |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$login}:{$sum}:{$invid}:{$api_key}");
```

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
  "sum": "1200",
  "signature": "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c",
  "card": "4111111111111111"
}'
```

#### Пример ответа
201: 'Заявка успешно создана'

400: Ошибка валидации или неверная сигнатура

404: Контракт не найден

## `POST /api/order/raw/`

Создает заявку от имени мерчанта с валидацией подписи.

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `currency`   | string   | Да      | Валюта платежа                        | "RUB"                   |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |
| `invid`      | string   | Да      | Уникальный идентификатор заказа       | "a9df4244-7b82-421e-b492-fa0b3d19283e" |
| `sum`        | string  | Да      | Сумма платежа                       | "1200"                           |
| `bank`        | string  | Да      | Банк или выбранный платежный метод                       | "sber"                           |
| `signature`  | string   | Да      | SHA256 signature    | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c" |
| `operation`       | string   | Нет       | Тип операции  | "Пополнение"               |
| `card`       | string   | Нет       | номер карты получателя при выводе  | "4111111111111111"               |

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
  "bank": "sber",
  "signature": "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c",
  "operation": "Пополнение",
  "card": "4111111111111111"
}'
```

#### Пример ответа
201: Заявка успешно создана

400: Ошибка валидации или неверная сигнатура

404: Мерчант не найден

## `POST /api/order/receive-status/`

Прием статуса заявки от платежки/провайдера
#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `order_id`       | string   | Да       | id ордера | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `status`       | string   | Да       | статус, который трейдер хочет передать | "confirmed"               |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$amount}:{$order_id}:{$api_key}");
```

#### Пример запроса
```
curl -X 'POST' \
  'https://goatx.me/api/order/receive-status/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: b30cvnilJ53vXlVyf7TtEaJ0W7ZcHcUQnNset0ztVUiIdHh2MXIKxZ4QWPrx79YY' \
  -d '{
  "order_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "confirmed",
  "signature": "some-signature"
}'
```

#### Пример ответа
200: Статус обновлён'

400: Неверные данные (нет order_id, status, signature)

403: {"detail": "Учетные данные не были предоставлены."}

404: Заявка не найдена

## `POST /api/appeals/`

Создает аппеляцию

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `order_id`       | string   | Да       | id ордера | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `sum`        | string  | Да      | Сумма платежа                       | "1200"                           |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |
| `is_repeat_payment`      | boolean   | Да      | являеться ли аппеляцией по повторному платежу на старые реквизиты     | true |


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
  "files": [
    {
      "id": 0,
      "file_url": "string",
      "type": "check",
      "category": "photo",
      "side": "merchant",
      "created_datetime": "2025-05-09T14:31:16.384Z",
      "signature": "string"
    }
  ],
  "created_datetime": "2025-05-09T14:31:16.384Z",
  "modified_datetime": "2025-05-09T14:31:16.384Z",
  "expiration_datetime": "2025-05-09T14:31:16.384Z",
  "is_repeat_payment": true,
  "signature": "string"
}
```

401: Bad Request


## `POST /api/appeals/add_file/`

Добавить файл к существующей аппеляции

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `file`       | file   | Да       | файл, который хотите загрузить | file.png              |
| `type`        | string  | Да      | тип файла - check|extract|video                       | "check"                           |
| `category`       | string   | Да       | категория файла - photo|screenshot|file|video | "photo"              |
| `side`      | string   | Да      | сторона аппеляции -   merchant|trader    | "trader" |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `appeal_id`       | string   | Да       | id аппеляции | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$apikey}:{$order_id}:{$appeal_id}");
```

#### Пример запроса
```
curl -X 'POST' \
  'https://goatx.me/api/appeals/add_file/' \
  -H 'accept: application/json' \
  -H 'X-CSRFTOKEN: YpPFQlIwohVA8601XVwTuPI62Rkf1fODa9hHOYZEA6aNosmvuLlanE3W2zMArcSL' \
  -F 'type=check' \
  -F 'category=photo' \
  -F 'side=trader' \
  -F 'signature=3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c' \
  -F 'appeal_id=3fa85f64-5717-4562-b3fc-2c963f66afa6' \
  -F 'merchant=3d67e167-398b-4c12-9bf6-bd05e8cf426c' \
  -F 'file=@/path/to/your/file.jpg'
```

#### Пример ответа
201: File successfully added

400: Bad Request

## `POST /api/appeals/check_status/`

Получить статус по апплеяции

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `appeal_id`       | string   | Да       | id аппеляции | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `merchant`      | string   | Да      | ID мерчанта       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$apikey}:{$order_id}:{$appeal_id}");
```

#### Пример запроса
```
curl -X 'POST' \
  'http://127.0.0.1:8000/appeals/check_status/' \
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