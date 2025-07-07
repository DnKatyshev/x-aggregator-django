const InvalidInvid = () => {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-gray-100 px-4">
        <div className="bg-white shadow-xl rounded-2xl p-8 max-w-md text-center">
        <h1 className="text-3xl font-bold text-red-600 mb-4">Некорректная ссылка</h1>
        <p className="text-gray-700 text-lg">
        Указанный адрес недействителен. <br /> Возможно, вы перешли по ошибочной ссылке.
        </p>
        </div>
      </div>
    );
  };
  
  export default InvalidInvid;
  