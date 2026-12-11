# فرّاز | Farraz
## نظام وكيل ذكي لتصنيف النفايات وتوصيات إعادة التدوير
## Agentic AI-Based Waste Classification and Smart Recycling Recommendation System

نموذج برمجي متكامل (Software Prototype) لمشروع تخرج — جامعة بيشة، كلية الحاسبات وتقنية المعلومات.
A complete software prototype for a graduation project — University of Bisha, CCIT.

---

## المكونات | Components

| الطبقة | التقنية |
|---|---|
| الواجهة (عربي/إنجليزي، RTL) | TypeScript + React (مجمّعة بـ esbuild) |
| الـ API والوكلاء | Python + FastAPI |
| نموذج التصنيف | ResNet18 بالتعلم المنقول على TrashNet (6 فئات) |
| قاعدة البيانات | SQL (SQLite عبر SQLAlchemy — 10 كيانات) |

## النتائج الفعلية | Real measured results

تقييم حقيقي على كامل TrashNet (2,527 صورة، 2026-12-02):
Real evaluation on the full TrashNet dataset (2,527 images, 2026-12-02):

- **Accuracy: 98.18%** — macro Precision 97.93% — macro Recall 98.24% — macro F1 98.08%
- لكل فئة انظر `evaluation/results.json` (يشمل مصفوفة الالتباس)
- حد الثقة τ = 0.90 اختير من تحليل المفاضلة (تغطية 96.8% ودقة 99.14% عند القبول). التفاصيل في `results.json:tau_tradeoff`.
- ملاحظة منهجية: تقسيمة تدريب النموذج الأصلي غير منشورة، فهذه الأرقام تقييم على TrashNet وليست اختبارًا على بيانات لم يرها النموذج إطلاقًا. لإعادة التدريب بتقسيمة موثقة: `training/train.py`.

اختبارات النظام: **9/9 ناجحة** (تشمل الحالات الأربع: موثقة، ثقة منخفضة، قاعدة قديمة، فشل تحقق) — انظر `evaluation/test_results.txt`.
System tests: **9/9 passing** — see `evaluation/test_results.txt`.

## التشغيل | Run

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # Windows | على ويندوز
# source .venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
# ملاحظة: عند أول تشغيل يُنزّل النموذج تلقائيًا من Hugging Face إن لم يكن موجودًا في model/
# Note: on first run the model checkpoint downloads automatically from Hugging Face if missing
# افتح | open: http://localhost:8000
```

حسابات جاهزة | Seeded accounts:
- مسؤول | admin: `admin@farraz.sa` / `Admin#123`
- أنشئ حساب مستخدم من شاشة التسجيل | register a user from the UI

## الخدمات البيئية وسوق المستعمل | Community services

- سجّل طلب جمع فائض الطعام أو بلاغ تسرب أو طلب سيارة، وحدد الإحداثيات من GPS أو الخريطة أو الحقول اليدوية. تُحفظ الطلبات في SQLite وتظهر في شاشة المتابعة.
- في تبويب الخدمات البيئية، يضيف المسؤول نقاط الخدمة والمركبات الموثقة ويحدّث إحداثياتها وأرقام اتصالها ويُراجع الطلبات. يُختار أقرب سجل مناسب بالمسافة المستقيمة. يبدأ الدليل فارغًا. تُعرض آخر المواقع المدخلة، ويبدأ الاتصال عبر الهاتف. لا يوجد إرسال آلي أو تتبع حي دون تكامل رسمي مع الجهة المشغلة.
- فرز فائض الطعام يوجّه الطلب إلى مراجعة جهة تبرع غذائي أو مختص بتغذية الحيوانات، أو يوقف التوزيع للمراجعة. التحقق من السلامة وقبول الجمع ضمن مسؤولية الجهة المستلمة.
- يمكن للمستخدمين المسجلين عرض الأثاث والأجهزة والأدوات المنزلية للبيع أو التبرع، وتصفية الإعلانات ومراسلة صاحب العرض. يستطيع صاحب الإعلان إغلاقه عند انتهاء العرض.
- تستخدم الخريطة Leaflet وخرائط OpenStreetMap وتحتاج إلى الإنترنت لعرض البلاطات. يحتاج تحديد الموقع من المتصفح إلى إذن وإلى HTTPS عند النشر.

## المعمارية | Architecture

```
المتصفح (TypeScript/React) → FastAPI → [بوابة الثقة → الاسترجاع → التوصية → التحقق → التفسير / الرفض] → SQL
Browser (TypeScript/React) → FastAPI → [Confidence Gate → Retrieval → Recommendation → Verification → Explanation / Fallback] → SQL
```

النتائج الأربع المعرفة | Four defined outcomes (Table 3-4):
- `verified` — ثقة ≥ τ وقاعدة حديثة وتحقق ناجح
- `fallback_a` — ثقة منخفضة أو فئة غير مدعومة (لا نصيحة)
- `fallback_b` — لا قاعدة حديثة (إرشاد عام مؤهل فقط)
- `fallback_c` — فشل التحقق (حجب + تعليم لمراجعة المسؤول)

كل قرار يسجل في `AGENT_TRACE_LOG` ويظهر للمستخدم في «مسار قرارات الوكلاء».
Every decision is logged to `AGENT_TRACE_LOG` and viewable in the UI.

## قاعدة المعرفة | Knowledge base

مصادر حقيقية موثقة بتاريخ تحقق: US EPA (3 صفحات إرشاد رسمية) والمركز الوطني لإدارة النفايات (موان) للقواعد المحلية السعودية بحذر (check_locally). مناطق: الرياض، جدة، بيشة. يديرها المسؤول من لوحة التحكم.
Real sourced rules: US EPA guidance (3 official pages) + Saudi MWAN for cautious local rules. Regions: Riyadh, Jeddah, Bisha. Admin-managed.

## هيكل المشروع | Layout

```
backend/app/         FastAPI + SQLAlchemy + agents workflow
backend/app/static/  الواجهة المجمعة | built frontend
backend/tests/       اختبارات حقيقية | real tests
frontend/src/        كود الواجهة (TypeScript/React)
model/               النموذج + config.json (τ)
training/train.py    كود التدريب بالتعلم المنقول
evaluation/          نتائج التقييم والاختبارات الفعلية
```

## ترخيص النموذج | Model licence

`tonghahaha/trashnet-resnet18` — MIT. Dataset: TrashNet (garythung/trashnet).
