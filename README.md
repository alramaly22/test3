# Assem Altamimy – Django + Fawaterk payments

الموقع الستاتيك القديم اتحط جوه مشروع Django من غير ما التصميم يتغير. الدفع الأول، وبعده يفتح الفورم.

## الهيكل
```
config/            إعدادات Django (settings, urls, wsgi)
payments/          الدفع: models, admin, fawaterk.py (عميل البوابة), services.py, views.py, tests/
analytics/         تتبع الزوار + الداشبورد (stats.py, views.py, middleware.py)
pages/             صفحات HTML (بتتقدّم من Django عشان form.html يتحمي)
public/            css/ js/ image/  (بتتقدّم من جذر الموقع بواسطة WhiteNoise)
api/index.py       نقطة دخول Vercel
vercel.json, requirements.txt, .env.example
```

## رحلة العميل
1. `package.html` ← زرار "اشترك الآن" ← نافذة (الاسم/الإيميل/الموبايل) ← `POST /api/payments/checkout/`
2. السيرفر بيجيب السعر والعملة من جدول `Package` ويعمل `Order` بحالة PENDING ويطلب فاتورة من فواتيرك.
3. العميل يدفع على صفحة فواتيرك ويرجع لـ `/payment-return.html?order=<uuid>`.
4. الصفحة دي (والـ Webhook) **مش بيصدقوا الرجوع**: السيرفر بيسأل فواتيرك مباشرة (OAuth) عن حالة المعاملة ويقارن المبلغ والعملة، وبعدها بس يخلي الطلب PAID.
5. لما الطلب يبقى PAID، يتحول العميل لـ `/form.html?order=<uuid>`. أي رابط لطلب مش مدفوع بيتحول لصفحة التأكيد/الباقات.
6. إرسال الفورم بيحفظ الإجابات في `FormSubmission` مرتبطة بالطلب والباقة المدفوعة، وبعدها يكمل لواتساب زي الأول.

## المتغيرات (Environment Variables)
| الاسم | القيمة |
|---|---|
| `DJANGO_SECRET_KEY` | مفتاح عشوائي طويل: `python -c "import secrets;print(secrets.token_urlsafe(60))"` |
| `DJANGO_DEBUG` | `0` في الإنتاج |
| `DJANGO_ALLOWED_HOSTS` | `your-project.vercel.app,www.yourdomain.com` |
| `CSRF_TRUSTED_ORIGINS` | `https://your-project.vercel.app,https://www.yourdomain.com` |
| `SITE_URL` | `https://www.yourdomain.com` (بدون `/` في الآخر) |
| `DATABASE_URL` | رابط Neon (`postgresql://...?sslmode=require`) |
| `FAWATERK_CLIENT_ID` | `a36c3dd3-9e5b-42a6-b319-f335a21bdb46` |
| `FAWATERK_CLIENT_SECRET` | **أنت تضيفه** |
| `FAWATERK_API_KEY` | الـ Vendor Hash Key **أنت تضيفه** (للتحقق من توقيع الـ Webhook) |
| `FAWATERK_PROVIDER_KEY` | **أنت تضيفه** (محفوظ في الإعدادات، الـ hosted checkout مش بيحتاجه) |
| `FAWATERK_TOKEN_URL` | `https://app.fawaterk.com/oauth/token` |
| `FAWATERK_BASE_URL` | `https://app.fawaterk.com` (للتجربة استخدم رابط الـ staging بتاع فواتيرك) |

## Migrations على Neon
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export DATABASE_URL="postgresql://USER:PASS@HOST/DB?sslmode=require"
export DJANGO_SECRET_KEY="any-value-for-this-command"
python manage.py migrate            # بيعمل الجداول + بيضيف الباقات والأسعار الحالية (get_or_create: مش بيكتب فوق تعديلاتك)
python manage.py createsuperuser    # حساب لوحة الإدارة
```

## Webhooks (لوحة فواتيرك ← Integration)
- **الرابط الأساسي (JSON):** `https://YOUR-DOMAIN/api/payments/fawaterk_webhook_json/`
  (فواتيرك بتبعت JSON لو الرابط فيه `_json`)
- بديل form-urlencoded: `https://YOUR-DOMAIN/api/payments/fawaterk-webhook/`
- ضيفه لأحداث Paid و Failed و Cancelled. الـ Refund بيتسجل كـ "ignored".

## Vercel
1. ارفع المشروع على GitHub، وفي Vercel: **Add New → Project** واختار الريبو (Framework: *Other*، سيب Build/Output فاضيين).
2. **Settings → Environment Variables**: ضيف كل المتغيرات اللي فوق (Production).
3. Deploy. بعدها افتح `https://YOUR-DOMAIN/admin/`.
- ملفات الأدمن بتتقدم بدون `collectstatic` (WhiteNoise finders).
- أول طلب بعد فترة خمول ممكن يبقى أبطأ (Serverless).

## لوحة الإدارة `/admin/`
- **Packages:** الجدول بيتعدل مباشرة (list_editable): السعر، العملة EGP/SAR، Active، Visible. السعر الفاضي = الدفع أونلاين مقفول للباقة دي. المدة والاسم والوصف جوه صفحة الباقة.
- **Orders:** كل الطلبات وحالتها وبيانات العميل وإجابات الفورم (read-only).
- **Webhook events:** سجل كل Webhook اتعالج.
- **Visits:** سجل الزيارات الخام (للقراءة فقط).
- ملحوظة: الموقع فيه تصميم لأربع باقات (gold / vip / nutrition / training). إضافة `code` جديد محتاجة تصميم/ترجمة في الواجهة.


## الداشبورد `/dashboard/`
- للـ staff فقط: بتفتح بنفس حساب الأدمن (`createsuperuser`). أي حد تاني بيتحول لصفحة الدخول.
- **نظرة عامة:** زوار، مشاهدات، طلبات بدأت/اتدفعت، نسبة التحويل، الإيرادات (كل عملة لوحدها: EGP/SAR)، مقارنة بالفترة اللي قبلها، زوار دلوقتي (آخر ٥ دقايق)، رسم الزوار والإيرادات اليومية، رحلة العميل (زائر ← صفحة باقة ← بدأ الدفع ← دفع ← ملا الفورم)، حالة الطلبات، الأجهزة، أكتر الصفحات، مصادر الزيارات (+ حملات `?utm_source=`)، الدول، المتصفحات، الباقات الأكتر مبيعًا ومشاهدة، وآخر الطلبات.
- **الطلبات والعملاء:** فلترة بالحالة/الباقة، بحث بالاسم أو الإيميل أو الموبايل أو رقم الفاتورة، زرار واتساب، تصدير CSV، وصفحة تفاصيل لكل طلب فيها إجابات الفورم وسجل الـ Webhooks.
- **تتبع الزوار:** من السيرفر نفسه (من غير سكريبتات خارجية). بيتخزن: صفحة، مصدر، نوع الجهاز، المتصفح، الدولة (من هيدر Vercel) ومعرّف عشوائي في كوكي `vid`. **مش بيتخزن IP ولا الـ User-Agent.** الـ bots والصفحات الغير مفتوحة (مثلاً الفورم قبل الدفع) مش بتتحسب.
- الأرقام اللي تحت ٣٠ يوم بتتحسب بتوقيت القاهرة. لو عايز تحذف زيارات قديمة: من `/admin/analytics/visit/`.
- الاختبارات: `DJANGO_DEBUG=1 python manage.py test` (٤٨ اختبار).

## الاختبارات
```bash
DJANGO_DEBUG=1 python manage.py test payments     # اختبارات الدفع
```

## ⚠️ راجع قبل ما تشغّل Live
مقدرتش أوصل لتوثيق API v3 الرسمي من فواتيرك (الصفحة بتتحمل بالـ JavaScript). **توقيع الـ Webhook** مبني على صفحة Web Hook الرسمية (HMAC-SHA256 بالـ Hash Key)، لكن **مسارات v3 وأسماء الحقول** (`/api/v3/createTransaction`, `/api/v3/getTransactionData`, `cart_total`, `redirection_urls`, ...) من مصادر غير رسمية. كلها في ملف واحد: `payments/fawaterk.py`. جرّب معاملة واحدة على الـ staging وقارنها بالتوثيق قبل الإطلاق، وابعتلي أي اختلاف وأعدله في دقائق.

## أوامر Git
```bash
cd assem_django
git init                      # لو لسه مش ريبو
git add .
git status                    # اتأكد إن .env مش موجود في القائمة
git commit -m "Add Django backend with Fawaterk payments"
git branch -M main
git remote add origin https://github.com/YOUR_USER/YOUR_REPO.git
git push -u origin main
```


## الباكدجات (السعر قبل/بعد) — من لوحة الأدمن
- كل باقة ليها حقل **Price** (السعر اللي العميل بيدفعه فعلاً) وحقل **Old price** (السعر قبل الخصم — للعرض فقط، بيظهر مشطوب مع "وفر X").
- الدفع دايماً بيتحسب من `price` على السيرفر؛ `old_price` لازم يكون أكبر من `price`. سيب `old_price` فاضي لو مفيش خصم.
- الأسعار المبدئية (من migration 0003): تغذية 12 أسبوع 2000، الذهبية 3000 (قبل 4500)، VIP 4500 (قبل 6000). عدّلها من Admin → Packages.

## السرعة و SEO
- ضغط GZip، كاش للـ css/js/الصور، ورابط `?v=<hash>` تلقائي على ملفات css/js (بيتغير لما الملف يتغير).
- CSS الخارجي (خطوط/أيقونات) بيتحمّل بدون ما يوقف الرسم، الصور lazy، الصور الأساسية WebP، وpreload لصورة الهيرو.
- كل صفحة فيها canonical وOpen Graph وTwitter وJSON-LD (الأسعار من قاعدة البيانات)، و`/robots.txt` و`/sitemap.xml` ديناميك.
- الصفحات الخاصة (form, payment-return, admin, dashboard, api) عليها noindex.
- **مهم:** حط `SITE_URL=https://دومينك` في متغيرات Vercel عشان الـ canonical والـ sitemap يطلعوا بدومينك الصح، وبعدها ابعت الـ sitemap لـ Google Search Console.
