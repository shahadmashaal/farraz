export type Lang = "ar" | "en";

const STRINGS = {
  heroTitle: { ar: "لكل قطعة وجهة.", en: "Every item has a place." },
  heroCopy: { ar: "صوّر قطعة من النفايات واعرف نوعها وكيف تجهّزها لإعادة التدوير.", en: "Photograph an item to identify its material and learn how to prepare it for recycling." },
  dragImage: { ar: "أو اسحب الصورة إلى هنا", en: "or drop an image here" },
  fileFormats: { ar: "JPEG أو PNG أو WebP · حتى 10 ميغابايت", en: "JPEG, PNG or WebP · up to 10 MB" },
  invalidImage: { ar: "اختر صورة بصيغة JPEG أو PNG أو WebP.", en: "Choose a JPEG, PNG or WebP image." },
  largeImage: { ar: "حجم الصورة يتجاوز 10 ميغابايت.", en: "This image exceeds 10 MB." },
  removeImage: { ar: "إزالة الصورة", en: "Remove image" },
  showPassword: { ar: "إظهار كلمة المرور", en: "Show password" },
  hidePassword: { ar: "إخفاء كلمة المرور", en: "Hide password" },
  copyRecommendation: { ar: "نسخ التوصية", en: "Copy recommendation" },
  copied: { ar: "تم النسخ", en: "Copied" },
  loading: { ar: "جارٍ التحميل…", en: "Loading…" },
  searchHistory: { ar: "ابحث حسب نوع النفايات أو التاريخ", en: "Search by material or date" },
  noMatches: { ar: "لا توجد نتائج مطابقة للبحث.", en: "No results match your search." },
  backToHistory: { ar: "العودة إلى السجل", en: "Back to history" },
  comment: { ar: "تعليق اختياري", en: "Optional comment" },
  uploadPreview: { ar: "معاينة الصورة المختارة", en: "Selected image preview" },

  appName: { ar: "فرّاز", en: "Farraz" },
  tagline: {
    ar: "نظام سعودي ذكي لتصنيف النفايات وتوصيات إعادة التدوير الموثقة",
    en: "A Saudi smart system for waste classification and verified recycling guidance",
  },
  login: { ar: "تسجيل الدخول", en: "Sign in" },
  register: { ar: "إنشاء حساب", en: "Create account" },
  logout: { ar: "تسجيل الخروج", en: "Sign out" },
  email: { ar: "البريد الإلكتروني", en: "Email" },
  password: { ar: "كلمة المرور", en: "Password" },
  name: { ar: "الاسم", en: "Name" },
  needAccount: { ar: "ليس لديك حساب؟ سجّل الآن", en: "No account? Register" },
  haveAccount: { ar: "لديك حساب؟ سجّل الدخول", en: "Have an account? Sign in" },
  uploadTitle: { ar: "صنّف نفايتك", en: "Classify your waste" },
  uploadHint: {
    ar: "التقط صورة أو ارفعها لعنصر واحد في إضاءة جيدة",
    en: "Capture or upload a photo of a single item in good light",
  },
  chooseImage: { ar: "اختر صورة", en: "Choose image" },
  takePhoto: { ar: "التقط بالكاميرا", en: "Take photo" },
  region: { ar: "المنطقة (اختياري)", en: "Region (optional)" },
  general: { ar: "إرشاد عام", en: "General guidance" },
  classifyBtn: { ar: "صنّف الآن", en: "Classify" },
  classifying: { ar: "جارٍ التحليل...", en: "Analysing..." },
  result: { ar: "النتيجة", en: "Result" },
  category: { ar: "نوع النفاية", en: "Waste type" },
  confidence: { ar: "درجة الثقة", en: "Confidence" },
  recommendation: { ar: "التوصية", en: "Recommendation" },
  explanation: { ar: "التفسير", en: "Explanation" },
  source: { ar: "المصدر", en: "Source" },
  verifiedOn: { ar: "آخر تحقق", en: "Last verified" },
  verifiedBadge: { ar: "توصية موثقة", en: "Verified recommendation" },
  fallbackA: { ar: "الصورة غير كافية", en: "Image not sufficient" },
  fallbackB: { ar: "إرشاد عام فقط", en: "General guidance only" },
  fallbackC: { ar: "حُجبت للمراجعة", en: "Withheld for review" },
  agentTrace: { ar: "مسار قرارات الوكلاء", en: "Agent decision trace" },
  history: { ar: "السجل", en: "History" },
  noHistory: { ar: "لا توجد عمليات سابقة", en: "No previous submissions" },
  feedbackQ: { ar: "ما مدى فائدة هذه التوصية؟", en: "How useful was this recommendation?" },
  sendFeedback: { ar: "إرسال التقييم", en: "Send rating" },
  feedbackSent: { ar: "شكرًا، سُجّل تقييمك", en: "Thanks, your rating was saved" },
  admin: { ar: "لوحة المسؤول", en: "Admin dashboard" },
  overview: { ar: "نظرة عامة", en: "Overview" },
  rules: { ar: "القواعد", en: "Rules" },
  categories: { ar: "الفئات", en: "Categories" },
  regions: { ar: "المناطق", en: "Regions" },
  sources: { ar: "المصادر", en: "Sources" },
  flags: { ar: "حالات معلّمة", en: "Flagged cases" },
  users: { ar: "المستخدمون", en: "Users" },
  images: { ar: "الصور", en: "Images" },
  active: { ar: "مفعّل", en: "Active" },
  inactive: { ar: "معطّل", en: "Inactive" },
  toggle: { ar: "تفعيل/تعطيل", en: "Toggle" },
  addRule: { ar: "إضافة قاعدة", en: "Add rule" },
  addCategory: { ar: "إضافة فئة", en: "Add category" },
  addRegion: { ar: "إضافة منطقة", en: "Add region" },
  addSource: { ar: "إضافة مصدر", en: "Add source" },
  save: { ar: "حفظ", en: "Save" },
  scopeLocal: { ar: "محلي", en: "Local" },
  scopeGeneral: { ar: "عام", en: "General" },
  statusMap: {
    ar: { recyclable: "قابل لإعادة التدوير", recyclable_with_prep: "قابل مع تحضير", check_locally: "تحقق محليًا", not_recyclable: "غير قابل لإعادة التدوير", compost: "تسميد" },
    en: { recyclable: "Recyclable", recyclable_with_prep: "Recyclable with preparation", check_locally: "Check locally", not_recyclable: "Not recyclable", compost: "Compost" },
  } as any,
  error: { ar: "حدث خطأ", en: "Something went wrong" },
};

export type Strings = typeof STRINGS;

export function t(lang: Lang, key: keyof Strings): string {
  const v = STRINGS[key];
  if (typeof v === "object" && v !== null && (v as any)[lang] !== undefined && typeof (v as any)[lang] === "string")
    return (v as any)[lang];
  return key as string;
}

export function statusLabel(lang: Lang, status: string): string {
  return (STRINGS.statusMap as any)[lang][status] ?? status;
}
