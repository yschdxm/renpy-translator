import { enUS, dateEnUS } from 'naive-ui'
import { tr } from './index'

// Naive UI 未提供以下语言包。覆盖当前使用的输入、列表和定时任务控件。
type Labels = [confirm: string, now: string, today: string, date: string, time: string,
  datetime: string, select: string, input: string, empty: string, loading: string,
  all: string, none: string, goto: string, page: string]
const labels: Record<string, Labels> = {
  bg: ['Потвърди', 'Сега', 'Днес', 'Изберете дата', 'Изберете час', 'Изберете дата и час', 'Изберете', 'Въведете стойност', 'Няма данни', 'Зареждане', 'Избери всички', 'Отмени избора', 'Към', 'страница'],
  bn: ['নিশ্চিত করুন', 'এখন', 'আজ', 'তারিখ বেছে নিন', 'সময় বেছে নিন', 'তারিখ ও সময় বেছে নিন', 'বেছে নিন', 'লিখুন', 'কোনো তথ্য নেই', 'লোড হচ্ছে', 'সব নির্বাচন করুন', 'সব অনির্বাচিত করুন', 'যান', 'পৃষ্ঠা'],
  el: ['Επιβεβαίωση', 'Τώρα', 'Σήμερα', 'Επιλέξτε ημερομηνία', 'Επιλέξτε ώρα', 'Επιλέξτε ημερομηνία και ώρα', 'Επιλέξτε', 'Πληκτρολογήστε', 'Δεν υπάρχουν δεδομένα', 'Φόρτωση', 'Επιλογή όλων', 'Αποεπιλογή όλων', 'Μετάβαση', 'σελίδα'],
  fi: ['Vahvista', 'Nyt', 'Tänään', 'Valitse päivämäärä', 'Valitse aika', 'Valitse päivämäärä ja aika', 'Valitse', 'Kirjoita', 'Ei tietoja', 'Ladataan', 'Valitse kaikki', 'Poista kaikki valinnat', 'Siirry', 'sivu'],
  fil: ['Kumpirmahin', 'Ngayon', 'Ngayong araw', 'Pumili ng petsa', 'Pumili ng oras', 'Pumili ng petsa at oras', 'Pumili', 'Maglagay ng halaga', 'Walang data', 'Naglo-load', 'Piliin lahat', 'Alisin ang lahat ng pinili', 'Pumunta sa', 'pahina'],
  he: ['אישור', 'עכשיו', 'היום', 'בחירת תאריך', 'בחירת שעה', 'בחירת תאריך ושעה', 'בחירה', 'הזנת ערך', 'אין נתונים', 'בטעינה', 'בחירת הכול', 'ביטול כל הבחירות', 'מעבר אל', 'עמוד'],
  hi: ['पुष्टि करें', 'अभी', 'आज', 'तारीख चुनें', 'समय चुनें', 'तारीख और समय चुनें', 'चुनें', 'दर्ज करें', 'कोई डेटा नहीं', 'लोड हो रहा है', 'सभी चुनें', 'सभी का चयन हटाएँ', 'पर जाएँ', 'पृष्ठ'],
  hu: ['Megerősítés', 'Most', 'Ma', 'Válasszon dátumot', 'Válasszon időpontot', 'Válasszon dátumot és időpontot', 'Válasszon', 'Adjon meg értéket', 'Nincs adat', 'Betöltés', 'Összes kijelölése', 'Kijelölés törlése', 'Ugrás', 'oldal'],
  mr: ['पुष्टी करा', 'आत्ता', 'आज', 'तारीख निवडा', 'वेळ निवडा', 'तारीख आणि वेळ निवडा', 'निवडा', 'मूल्य टाका', 'माहिती नाही', 'लोड होत आहे', 'सर्व निवडा', 'सर्व निवडी रद्द करा', 'येथे जा', 'पृष्ठ'],
  ms: ['Sahkan', 'Sekarang', 'Hari ini', 'Pilih tarikh', 'Pilih masa', 'Pilih tarikh dan masa', 'Pilih', 'Masukkan nilai', 'Tiada data', 'Memuatkan', 'Pilih semua', 'Nyahpilih semua', 'Pergi ke', 'halaman'],
  my: ['အတည်ပြုရန်', 'ယခု', 'ယနေ့', 'ရက်စွဲရွေးပါ', 'အချိန်ရွေးပါ', 'ရက်စွဲနှင့် အချိန်ရွေးပါ', 'ရွေးပါ', 'ထည့်ပါ', 'ဒေတာမရှိပါ', 'ဖွင့်နေသည်', 'အားလုံးရွေးရန်', 'ရွေးထားသမျှ ပယ်ရန်', 'သို့သွားရန်', 'စာမျက်နှာ'],
  ro: ['Confirmă', 'Acum', 'Astăzi', 'Alege data', 'Alege ora', 'Alege data și ora', 'Alege', 'Introdu o valoare', 'Nu există date', 'Se încarcă', 'Selectează tot', 'Deselectează tot', 'Mergi la', 'pagină'],
  sr: ['Потврди', 'Сада', 'Данас', 'Изаберите датум', 'Изаберите време', 'Изаберите датум и време', 'Изаберите', 'Унесите вредност', 'Нема података', 'Учитавање', 'Изабери све', 'Поништи избор', 'Иди на', 'страница'],
  ta: ['உறுதிசெய்', 'இப்போது', 'இன்று', 'தேதியைத் தேர்ந்தெடுக்கவும்', 'நேரத்தைத் தேர்ந்தெடுக்கவும்', 'தேதியையும் நேரத்தையும் தேர்ந்தெடுக்கவும்', 'தேர்ந்தெடுக்கவும்', 'உள்ளிடவும்', 'தரவு இல்லை', 'ஏற்றுகிறது', 'அனைத்தையும் தேர்ந்தெடு', 'தேர்வை நீக்கு', 'செல்', 'பக்கம்'],
  te: ['నిర్ధారించు', 'ఇప్పుడు', 'ఈరోజు', 'తేదీని ఎంచుకోండి', 'సమయాన్ని ఎంచుకోండి', 'తేదీ, సమయాన్ని ఎంచుకోండి', 'ఎంచుకోండి', 'నమోదు చేయండి', 'డేటా లేదు', 'లోడ్ అవుతోంది', 'అన్నీ ఎంచుకోండి', 'అన్ని ఎంపికలు తీసివేయండి', 'వెళ్లండి', 'పేజీ'],
  ur: ['تصدیق کریں', 'ابھی', 'آج', 'تاریخ منتخب کریں', 'وقت منتخب کریں', 'تاریخ اور وقت منتخب کریں', 'منتخب کریں', 'درج کریں', 'کوئی ڈیٹا نہیں', 'لوڈ ہو رہا ہے', 'سب منتخب کریں', 'سب کا انتخاب ختم کریں', 'پر جائیں', 'صفحہ'],
}

export function additionalLocale(code: string) {
  const [confirm, now, today, selectDate, selectTime, datetimePlaceholder, select, input,
    description, loading, checkTableAll, uncheckTableAll, goto, selectionSuffix] = labels[code]
  const clear = tr('清空')
  const negativeText = tr('取消')
  const component = {
    ...enUS, name: code,
    global: { ...enUS.global, confirm, clear },
    Popconfirm: { positiveText: confirm, negativeText },
    DatePicker: {
      ...enUS.DatePicker, clear, confirm, today, now, selectDate, selectTime,
      datePlaceholder: selectDate, datetimePlaceholder,
    },
    TimePicker: { placeholder: selectTime, positiveText: confirm, negativeText, now, clear },
    Empty: { description },
    DataTable: { checkTableAll, uncheckTableAll, confirm, clear },
    Pagination: { goto, selectionSuffix },
    Select: { placeholder: select },
    Input: { placeholder: input },
    InputNumber: { placeholder: input },
    Log: { loading },
  }
  // 仅用本地日期生成月名、星期名。日期输入仍用固定数字格式。
  const names = (part: 'month' | 'weekday', width?: string) => new Intl.DateTimeFormat(code, {
    calendar: 'gregory', [part]: width === 'wide' ? 'long' : width === 'narrow' ? 'narrow' : 'short',
  })
  const date: typeof dateEnUS = {
    name: code,
    locale: {
      ...dateEnUS.locale, code,
      localize: {
        ...dateEnUS.locale.localize,
        month: (n, opts) => names('month', opts?.width).format(new Date(2023, n, 1)),
        day: (n, opts) => names('weekday', opts?.width).format(new Date(2023, 0, 1 + n)),
      },
    },
  }
  return [component, date] as const
}
