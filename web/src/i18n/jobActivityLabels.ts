// 与 SSE 中的固定活动标签一一对应。活动正文保留原值。
const keys = ['思考', '思考摘要', '模型思考中', '生成中', '正在接收响应', '调用工具', '重试中'] as const
type Labels = readonly [string, string, string, string, string, string, string]

const jobActivityLabels: Record<string, Labels> = {
  ar: ['التفكير', 'ملخص التفكير', 'النموذج يفكر', 'جارٍ التوليد', 'جارٍ تلقي الرد', 'جارٍ استدعاء الأداة', 'جارٍ إعادة المحاولة'],
  bg: ['Разсъждение', 'Резюме на разсъждението', 'Моделът разсъждава', 'Генериране', 'Получаване на отговор', 'Извикване на инструмент', 'Повторен опит'],
  bn: ['যুক্তি বিশ্লেষণ', 'যুক্তির সারাংশ', 'মডেল চিন্তা করছে', 'তৈরি হচ্ছে', 'উত্তর আসছে', 'টুল চালানো হচ্ছে', 'আবার চেষ্টা চলছে'],
  cs: ['Uvažování', 'Shrnutí úvah', 'Model uvažuje', 'Generování', 'Příjem odpovědi', 'Volání nástroje', 'Opakování pokusu'],
  da: ['Ræsonnement', 'Resumé af ræsonnement', 'Modellen tænker', 'Genererer', 'Modtager svar', 'Kalder værktøj', 'Prøver igen'],
  de: ['Überlegungen', 'Zusammenfassung der Überlegungen', 'Modell denkt nach', 'Wird generiert', 'Antwort wird empfangen', 'Werkzeug wird aufgerufen', 'Neuer Versuch läuft'],
  el: ['Συλλογισμός', 'Σύνοψη συλλογισμού', 'Το μοντέλο σκέφτεται', 'Γίνεται παραγωγή', 'Λήψη απάντησης', 'Κλήση εργαλείου', 'Νέα προσπάθεια'],
  en: ['Reasoning', 'Reasoning summary', 'Model is thinking', 'Generating', 'Receiving response', 'Calling tool', 'Retrying'],
  es: ['Razonamiento', 'Resumen del razonamiento', 'El modelo está razonando', 'Generando', 'Recibiendo respuesta', 'Llamando a la herramienta', 'Reintentando'],
  fa: ['استدلال', 'خلاصهٔ استدلال', 'مدل در حال تفکر است', 'در حال تولید', 'در حال دریافت پاسخ', 'در حال فراخوانی ابزار', 'در حال تلاش مجدد'],
  fi: ['Päättely', 'Päättelyn yhteenveto', 'Malli päättelee', 'Luodaan', 'Vastausta vastaanotetaan', 'Kutsutaan työkalua', 'Yritetään uudelleen'],
  fil: ['Pangangatwiran', 'Buod ng pangangatwiran', 'Nag-iisip ang modelo', 'Gumagawa', 'Tumatanggap ng tugon', 'Tinatawag ang tool', 'Sinusubukan muli'],
  fr: ['Raisonnement', 'Résumé du raisonnement', 'Le modèle réfléchit', 'Génération en cours', 'Réception de la réponse', 'Appel de l’outil', 'Nouvelle tentative'],
  he: ['חשיבה', 'סיכום החשיבה', 'המודל חושב', 'בתהליך יצירה', 'התשובה מתקבלת', 'הכלי מופעל', 'מתבצע ניסיון חוזר'],
  hi: ['तर्क', 'तर्क का सारांश', 'मॉडल सोच रहा है', 'तैयार हो रहा है', 'जवाब मिल रहा है', 'टूल चल रहा है', 'फिर से प्रयास जारी है'],
  hu: ['Következtetés', 'A következtetés összefoglalója', 'A modell gondolkodik', 'Generálás', 'Válasz fogadása', 'Eszköz meghívása', 'Újrapróbálkozás'],
  id: ['Penalaran', 'Ringkasan penalaran', 'Model sedang berpikir', 'Sedang membuat', 'Menerima respons', 'Memanggil alat', 'Mencoba lagi'],
  it: ['Ragionamento', 'Riepilogo del ragionamento', 'Il modello sta ragionando', 'Generazione in corso', 'Ricezione della risposta', 'Chiamata dello strumento', 'Nuovo tentativo in corso'],
  ja: ['推論', '推論の概要', 'モデルが思考中', '生成中', '応答を受信中', 'ツールを呼び出し中', '再試行中'],
  km: ['ការវែកញែក', 'សេចក្ដីសង្ខេបនៃការវែកញែក', 'ម៉ូដែលកំពុងគិត', 'កំពុងបង្កើត', 'កំពុងទទួលចម្លើយ', 'កំពុងហៅឧបករណ៍', 'កំពុងព្យាយាមម្ដងទៀត'],
  ko: ['추론', '추론 요약', '모델 추론 중', '생성 중', '응답 수신 중', '도구 호출 중', '재시도 중'],
  mr: ['तर्क', 'तर्काचा सारांश', 'मॉडेल विचार करत आहे', 'तयार होत आहे', 'प्रतिसाद मिळत आहे', 'साधन चालू आहे', 'पुन्हा प्रयत्न सुरू आहे'],
  ms: ['Penaakulan', 'Ringkasan penaakulan', 'Model sedang berfikir', 'Sedang menjana', 'Menerima respons', 'Memanggil alat', 'Mencuba semula'],
  my: ['ဆင်ခြင်သုံးသပ်မှု', 'ဆင်ခြင်သုံးသပ်မှု အနှစ်ချုပ်', 'မော်ဒယ် စဉ်းစားနေသည်', 'ဖန်တီးနေသည်', 'တုံ့ပြန်ချက် ရယူနေသည်', 'ကိရိယာ ခေါ်သုံးနေသည်', 'ထပ်ကြိုးစားနေသည်'],
  nl: ['Redenering', 'Samenvatting van de redenering', 'Model denkt na', 'Bezig met genereren', 'Antwoord ontvangen', 'Tool aanroepen', 'Opnieuw proberen'],
  no: ['Resonnering', 'Sammendrag av resonnering', 'Modellen tenker', 'Genererer', 'Mottar svar', 'Kaller verktøy', 'Prøver på nytt'],
  pl: ['Rozumowanie', 'Podsumowanie rozumowania', 'Model analizuje', 'Generowanie', 'Odbieranie odpowiedzi', 'Wywoływanie narzędzia', 'Ponawianie próby'],
  pt: ['Raciocínio', 'Resumo do raciocínio', 'O modelo está raciocinando', 'Gerando', 'Recebendo resposta', 'Chamando ferramenta', 'Tentando novamente'],
  ro: ['Raționament', 'Rezumatul raționamentului', 'Modelul raționează', 'Se generează', 'Se primește răspunsul', 'Se apelează instrumentul', 'Se reîncearcă'],
  ru: ['Рассуждение', 'Краткое изложение рассуждения', 'Модель обдумывает ответ', 'Генерация', 'Получение ответа', 'Вызов инструмента', 'Повторная попытка'],
  sr: ['Расуђивање', 'Сажетак расуђивања', 'Модел размишља', 'Генерисање', 'Пријем одговора', 'Позивање алата', 'Поновни покушај'],
  sv: ['Resonemang', 'Sammanfattning av resonemang', 'Modellen tänker', 'Genererar', 'Tar emot svar', 'Anropar verktyg', 'Försöker igen'],
  ta: ['பகுத்தறிதல்', 'பகுத்தறிதல் சுருக்கம்', 'மாதிரி சிந்திக்கிறது', 'உருவாக்குகிறது', 'பதில் பெறப்படுகிறது', 'கருவி அழைக்கப்படுகிறது', 'மீண்டும் முயல்கிறது'],
  te: ['తర్కం', 'తర్క సారాంశం', 'మోడల్ ఆలోచిస్తోంది', 'రూపొందిస్తోంది', 'స్పందన అందుతోంది', 'సాధనం అమలవుతోంది', 'మళ్లీ ప్రయత్నిస్తోంది'],
  th: ['การให้เหตุผล', 'สรุปการให้เหตุผล', 'โมเดลกำลังคิด', 'กำลังสร้าง', 'กำลังรับคำตอบ', 'กำลังเรียกใช้เครื่องมือ', 'กำลังลองใหม่'],
  tr: ['Akıl yürütme', 'Akıl yürütme özeti', 'Model düşünüyor', 'Üretiliyor', 'Yanıt alınıyor', 'Araç çağrılıyor', 'Yeniden deneniyor'],
  uk: ['Міркування', 'Підсумок міркувань', 'Модель міркує', 'Генерування', 'Отримання відповіді', 'Виклик інструмента', 'Повторна спроба'],
  ur: ['استدلال', 'استدلال کا خلاصہ', 'ماڈل سوچ رہا ہے', 'تیار ہو رہا ہے', 'جواب موصول ہو رہا ہے', 'ٹول چلایا جا رہا ہے', 'دوبارہ کوشش جاری ہے'],
  vi: ['Suy luận', 'Tóm tắt suy luận', 'Mô hình đang suy luận', 'Đang tạo nội dung', 'Đang nhận phản hồi', 'Đang gọi công cụ', 'Đang thử lại'],
  'zh-Hant': ['思考', '思考摘要', '模型思考中', '生成中', '正在接收回應', '呼叫工具', '重試中'],
}

export function jobActivityLabel(label: string, locale: string): string | undefined {
  const index = keys.findIndex(key => key === label)
  return jobActivityLabels[locale]?.[index]
}
