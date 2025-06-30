import React, { useState } from 'react';
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
      const cookies = document.cookie.split(';');
      for (let c of cookies) {
        c = c.trim();
        if (c.startsWith(name + '=')) {
          cookieValue = decodeURIComponent(c.substring(name.length + 1));
          break;
        }
      }
    }
    return cookieValue;
  }
  
  const csrfToken = getCookie('csrftoken');
  
export default function MerchantTestForm() {
  const [invid, setInvid] = useState('');
  const [sum, setSum] = useState('');
  const [merchantId, setMerchantId] = useState('');
  const [signature, setSignature] = useState('');
  const [logs, setLogs] = useState([]);

  function log(msg) {
    setLogs(prev => [...prev, msg]);
    console.log(msg);
  }

  const handleTest = async () => {
    try {
      setLogs([]); // очищаем лог при новом запуске
      log('→ Отправка /merchant/verify-payment/');
      
      const res = await fetch('/merchant/verify-payment/', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCookie('csrftoken'),
        },
        body: JSON.stringify({ invid, sum, merchant_id: merchantId, signature, timestamp }),
      });
      
      if (!res.ok) {
        log(`Ошибка: ${res.status}`);
        log('❌ Ошибка: ' + res.statusText);
        return;
      }
      
      const { redirect_url } = await res.json();
        log('✅ Успешно: redirect_url from /merchant/verify-payment/:\n' + redirect_url);
      window.location.href = redirect_url;  // ← сам редиректим браузер
      

    } catch (e) {
      log('❌ Ошибка: ' + e.message);
    }
  };
  

  return (
    <div className="container d-flex justify-content-center align-items-center min-vh-100">
      <div className="card p-5 shadow-sm" style={{ width: '100%', maxWidth: '480px' }}>
        <h3 className="text-center mb-4">Merchant Test Form</h3>

        <div className="mb-3">
          <label className="form-label">invid</label>
          <input
            type="text"
            className="form-control"
            value={invid}
            onChange={e => setInvid(e.target.value)}
            placeholder="Enter invoice ID"
          />
        </div>

        <div className="mb-3">
          <label className="form-label">sum</label>
          <input
            type="text"
            className="form-control"
            value={sum}
            onChange={e => setSum(e.target.value)}
            placeholder="Enter amount"
          />
        </div>
        <div className="mb-3">
            <label className="form-label">Merchant ID</label>
            <input
                type="text"
                className="form-control"
                value={merchantId}
                onChange={e => setMerchantId(e.target.value)}
                placeholder="Enter merchant ID"
            />
        </div>
        <div className="mb-4">
        <div
            className="alert alert-secondary py-2 px-3 mb-2"
            role="alert"
            style={{ fontSize: '0.875rem' }}
        >
            <span className="text-muted">
            Формат строки для подписи (без пробелов): <code>sum:invid:api_key:merchant_id</code>
            </span>
        </div>

        <div>
            <label className="form-label">Signature</label>
            <input
            type="text"
            className="form-control"
            value={signature}
            onChange={e => setSignature(e.target.value)}
            placeholder="Enter signature"
            />
        </div>
        </div>



        <div className="d-grid mb-4">
        <button
            onClick={handleTest}
            className="btn btn-lg"
            style={{
                backgroundColor: '#ffffff',
                color: '#000',
                border: '1px solid #ced4da',
                boxShadow: '0 2px 4px rgba(0, 0, 0, 0.05)',
                borderRadius: '0.375rem',
            }}
            >
            Verify & Submit
</button>

        </div>

        <h5 className="mb-2">Logs</h5>
        <div
          className="border rounded bg-white p-3"
          style={{ height: '220px', overflowY: 'auto', fontSize: '0.85rem', wordBreak: 'break-word' }}
        >
          {logs.map((entry, idx) => (
            <div key={idx} className="mb-1">{entry}</div>
          ))}
        </div>
      </div>
    </div>
  );
}
