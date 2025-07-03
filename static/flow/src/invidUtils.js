const SUFFIX_LENGTH = 8; 
const BASE36 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';
/**
 * Кодирует число n в base36 строку фиксированной длины.
 * Если n слишком велико — берёт n % (36**length).
 */
function toBase36(n, length = SUFFIX_LENGTH) {
  const mod = Math.pow(36, length);
  n = n % mod;
  let s = '';

  for (let i = 0; i < length; i++) {
    s = BASE36[n % 36] + s;
    n = Math.floor(n / 36);
  }

  return s;
}

//Извлекает оригинальный invid из сгенерированного токена.
export function extractOriginalInvid(encodedInvid) {
  return encodedInvid.slice(1, -SUFFIX_LENGTH);
}

// Проверяет, что переданный encodedInvid соответствует данному timestamp.
export function validateInvid(encodedInvid, timestamp) {
  const tsStr = timestamp.toString();
  const expectedPrefix = tsStr.startsWith('1') ? 'O' : 'X';

  if (encodedInvid[0] !== expectedPrefix) {
    return false;
  }

  const actualSuffix = encodedInvid.slice(-SUFFIX_LENGTH);
  const expectedSuffix = toBase36(timestamp);
  return actualSuffix === expectedSuffix;
}

