/* lang-form.js — AR/EN for form.html (source text = English) and form2.html (source text = Arabic).
   Works by remembering each text node's original (source) text and swapping it for the
   translation on every `langchange`. Input VALUES (what is sent to WhatsApp) are never translated. */
(function () {
    var D = window.I18N_DICT = window.I18N_DICT || { ar: {}, en: {} };

    // ---- English -> Arabic (form.html) ----
    var AR = {
        "Form": "نموذج", "Get Start": "ابدأ الآن", "Next": "التالي", "Previous": "السابق", "Send": "إرسال",
        "Your Name": "اسمك", "Name": "الاسم", "Your Age": "سنك", "Age": "السن", "Your Email": "الإيميل بتاعك", "Email": "الإيميل",
        "Please enter a valid email address with the domain @gmail.com": "اكتب إيميل صحيح بنهاية @gmail.com",
        "Your Height?": "طولك؟", "Your Weight?": "وزنك؟", "How did you hear about us?": "عرفتنا منين؟",
        "Did you have any of these issues with your ex coach?": "هل واجهت أي مشكلة من دي مع مدربك السابق؟",
        "Workouts were too tough": "التمارين كانت صعبة أوي", "No follow-up": "مفيش متابعة", "Didn't motivate me": "مكانش بيحفزني", "Nutrition plan was costly": "النظام الغذائي كان مكلف",
        "Have you followed a diet before?": "هل اتبعت دايت قبل كده؟", "Yes": "نعم", "No": "لا",
        "If yes, how long ago was your last diet?": "لو آه، آخر دايت كان من امتى؟",
        "Less than 1 month": "أقل من شهر", "1–3 months ago": "من ١ لـ ٣ شهور", "3–6 months ago": "من ٣ لـ ٦ شهور", "More than 6 months ago": "من أكتر من ٦ شهور",
        "What usually causes you to break your diet?": "إيه اللي غالباً بيخليك تكسر الدايت؟",
        "Supplements you take currently:": "المكملات اللي بتاخدها حالياً:",
        "Are you currently exercising?": "هل بتتمرن حالياً؟", "Sometimes": "أحياناً", "Regularly": "بانتظام",
        "How long have you been consistently training?": "بقالك قد إيه بتتمرن بانتظام؟",
        "Less than 6 months": "أقل من ٦ شهور", "6 months – 1 year": "من ٦ شهور لسنة", "1 – 2 years": "من سنة لسنتين", "More than 2 years": "أكتر من سنتين",
        "Do you have diabetes or high blood pressure?": "هل عندك سكر أو ضغط؟",
        "Choose up to 3 types of protein you like:": "اختار لحد ٣ أنواع بروتين بتحبهم:",
        "Chicken Breast": "صدور فراخ", "Red Meat": "لحمة حمراء", "Tilapia Fillet": "فيليه بلطي", "Salmon": "سالمون", "Eggs": "بيض", "Cottage Cheese": "جبنة قريش", "green yogurt": "زبادي يوناني", "Green yogurt": "زبادي يوناني",
        "Choose up to 3 carbohydrate sources you prefer?": "اختار لحد ٣ مصادر كربوهيدرات بتفضلها:",
        "White Rice": "رز أبيض", "Brown Toast": "توست أسمر", "Potatoes": "بطاطس", "Sweet Potatoes": "بطاطا", "Oats": "شوفان", "Pasta": "مكرونة", "Rice Cakes": "رايس كيك",
        "Select up to two types of nuts you like:": "اختار لحد نوعين مكسرات بتحبهم:",
        "Almonds": "لوز", "Peanuts": "فول سوداني", "Hazelnuts": "بندق", "Cashews": "كاجو", "Walnuts": "عين جمل", "Macadamia Nuts": "مكاديميا", "Pistachios": "فستق",
        "Select up to 2 types of fruits you like:": "اختار لحد نوعين فاكهة بتحبهم:",
        "Strawberries": "فراولة", "Pineapple": "أناناس", "Cantaloupe": "كانتلوب", "Kiwi": "كيوي", "Green Apple": "تفاح أخضر",
        "What is your typical daily meal without any diet restrictions?": "إيه أكلك اليومي المعتاد من غير أي دايت؟",
        "What foods would you like to include in your diet?": "إيه الأكلات اللي نفسك تتحط في نظامك؟",
        "Foods You Can't Eat?": "الأكلات اللي مبتقدرش تاكلها؟",
        "Your Goal During the Follow-up Period?": "هدفك خلال فترة المتابعة؟",
        "Weight Loss": "خسارة وزن", "Gain Muscle Mass": "زيادة كتلة عضلية", "Get Shredded": "تنشيف", "Fat Loss & Gain Muscles": "حرق دهون وبناء عضل",
        "Do you prefer training at home or at the gym?": "بتفضل تتمرن في البيت ولا في الجيم؟", "Home": "البيت", "Gym": "الجيم",
        "Number of Meals?": "عدد الوجبات؟", "3 meals": "٣ وجبات", "4 meals": "٤ وجبات", "5 meals": "٥ وجبات", "6 meals": "٦ وجبات",
        "How Many Days Per Week Do You want To Training ?": "عايز تتمرن كام يوم في الأسبوع؟",
        "3 days per week": "٣ أيام في الأسبوع", "3-5 days per week": "من ٣ لـ ٥ أيام في الأسبوع", "More than 5 days per week": "أكتر من ٥ أيام في الأسبوع",
        "What package did you choose in terms of pricing ?": "اخترت أنهي باقة؟",
        "Training Program Only": "برنامج تمرين فقط", "Nutrition Program Only": "برنامج تغذية فقط", "Vip": "VIP", "Gold": "الذهبية"
    };
    // ---- Arabic -> English (form2.html) ----
    var EN = {
        "التالي": "Next", "السابق": "Previous", "إرسال": "Send", "عدد الأيام": "Number of days", "نعم": "Yes", "لا": "No",
        "من اصل عدد ايام المطلوبة كام يوم ذهبت فعلاً للتمرين": "Out of the required training days, how many days did you actually train?",
        "هل أكملت جميع تمارين الكارديو المطلوبة؟": "Did you complete all the required cardio sessions?",
        "هل هناك تمارين لم تستطع القيام بها؟ إذا كان الجواب نعم، ما هي؟": "Were there any exercises you couldn't do? If yes, which ones?",
        "هل هناك أي تمارين تسببت في ألم أو إزعاج؟": "Did any exercise cause pain or discomfort?",
        "ما هي المدة التي تنهي فيها التمرين عادة؟": "How long does your workout usually take?",
        "هل تشعر بأي تعب أو خمول قبل أو أثناء التمرين؟": "Do you feel any tiredness or sluggishness before or during your workout?",
        "ما هي الأسباب التي تمنعك من الالتزام بأيام التمرين المطلوبة؟": "What stops you from sticking to the required training days?",
        "ما هي نسبة التزامك بالدايت بالمئة؟": "What percentage of your diet did you stick to?",
        "هل قمت بأكل أي شيء خارج الجدول؟ الرجاء تحديد الأيام، النوع، والكمية.": "Did you eat anything outside the plan? Please state the days, the type and the amount.",
        "هل تشعر بالملل من نظامك الغذائي الحالي؟ يرجى شرح السبب.": "Are you bored of your current diet? Please explain why.",
        "هل يوجد صنف معين من الطعام تفضل عدم تضمينه في خطة الوجبات القادمة؟": "Is there any food you'd rather not have in your next meal plan?",
        "يرجى سرد أسباب عدم الالتزام بالدايت، حتى نتمكن من تجنبها في الخطة القادمة:": "Please list the reasons you didn't stick to the diet so we can avoid them in your next plan:",
        "كم لتر من الماء تشرب يوميًا؟": "How many liters of water do you drink per day?",
        "ما هي عدد ساعات نومك اليومية؟": "How many hours do you sleep per day?",
        "هل تعاني من أي ضغوطات عائلية أو عملية؟": "Are you under any family or work pressure?",
        "Form": "Form", "Get Start": "Get Started"
    };
    var QN = /^(?:Question|السؤال)\s+(\d+)$/;

    D.ar["form.alert"] = "من فضلك جاوب على كل الأسئلة قبل ما تكمل.";
    D.en["form.alert"] = "Please answer all questions before proceeding.";
    D.ar["form.saveerr"] = "مقدرناش نحفظ إجاباتك، جرب تاني من فضلك.";
    D.en["form.saveerr"] = "We couldn't save your answers. Please try again.";
    D.ar["form.title"] = "نموذج | الكابتن عاصم التميمي";
    D.en["form.title"] = "Form | Captain Assem Altamimy";

    var srcLang = document.documentElement.getAttribute('data-form-src') === 'ar' ? 'ar' : 'en';

    function tr(src, lang) {
        var key = src.trim(); if (!key) return src;
        var m = QN.exec(key);
        if (m) { return lang === 'ar' ? 'السؤال ' + I18N.num(m[1]) : 'Question ' + m[1]; }
        var out = key;
        if (srcLang === 'en') { out = lang === 'ar' ? (AR[key] || key) : key; }
        else { out = lang === 'en' ? (EN[key] || key) : key; }
        return src.replace(key, out);
    }

    function walk(lang) {
        var w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
            acceptNode: function (n) {
                var p = n.parentNode; if (!p) return NodeFilter.FILTER_REJECT;
                var tag = p.nodeName; if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'TEXTAREA') return NodeFilter.FILTER_REJECT;
                if (p.closest && p.closest('.sb-header')) return NodeFilter.FILTER_REJECT;
                return n.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
            }
        }), n, list = [];
        while ((n = w.nextNode())) list.push(n);
        list.forEach(function (n) {
            if (n._src == null) n._src = n.nodeValue;
            var v = tr(n._src, lang); if (v !== n.nodeValue) n.nodeValue = v;
        });
        document.querySelectorAll('[placeholder],[title],input[type="button"]').forEach(function (el) {
            ['placeholder', 'title'].forEach(function (a) {
                if (!el.hasAttribute(a)) return;
                var k = '_src_' + a; if (el[k] == null) el[k] = el.getAttribute(a);
                el.setAttribute(a, tr(el[k], lang));
            });
            if (el.type === 'button') { if (el._srcv == null) el._srcv = el.value; el.value = tr(el._srcv, lang); }
        });
        var h = document.title; if (!document._tsrc) document._tsrc = h;
        document.title = I18N.t('form.title');
    }

    document.addEventListener('langchange', function (e) { walk(e.detail && e.detail.lang || I18N.lang); });
})();
