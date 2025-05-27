## `POST /api/order/receive-status/`

Прием статуса заявки от трейдера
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


## `POST /api/appeals/receive-status/`

Прием статуса апелляции от трейдера

#### Request Body

| Параметр    | Тип     | Обязательный | Описание                          | Пример                     |
|--------------|----------|----------|--------------------------------------|-----------------------------------|
| `appeal_id`       | string   | Да       | id апелляции | "3fa85f64-5717-4562-b3fc-2c963f66afa6"               |
| `signature`       | string   | Да       | SHA256 signature  | "3db10ac55122554ac8bc1aef93e091d46085e163a74eee4952e40e58f6ab155c"              |
| `trader`      | string   | Да      | ID трейдера       | "3d67e167-398b-4c12-9bf6-bd05e8cf426c" |
| `status`      | string   | Да      | новый статус апелляции      | "approved" |

#### Формула Сигнатуры
```php
$signature = hash('sha256', "{$apikey}:{$order_id}:{$appeal_id}");
```

#### Пример запроса
```
curl -X 'POST' \
  'https://goatx.me/api/appeals/receive_status/' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -H 'X-CSRFTOKEN: PwlQTi39LNSng3ZJyhwvJ6tUpzRqlRyvco8Q8DuAwkReOdrX1x0eEm9twMap08jj' \
  -d '{
  "appeal_id": "0692e4a7-e395-44a8-af63-2e67e728d237",
  "trader": "7f5cb791-64e0-439a-8022-3efa8fbee5b7",
  "signature": "b86ae3e9af3c5de23b1e8503256eb2228b8ad125ad7e52f776ebc1492d6d0bdc",
   "status": "approved"
}'
```

#### Пример ответа
200: ```{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "status": "cancelled"
}```

400: Bad Request

404: Not Found