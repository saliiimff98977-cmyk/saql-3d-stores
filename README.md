<p align="center">
  <img src="images/banner.jpg" alt="صقل: متاجر تفاعلية ثلاثية الأبعاد بالكود وحده" width="100%">
</p>

# 🧊 صَقْل: متاجر تفاعلية ثلاثية الأبعاد… بالكود وحده

**📺 الحلقة على يوتيوب: [شاهدها على قناة Python Arabic](https://youtu.be/JKZITJka0wk)**

هل رأيت متجرًا تنفتح فيه القطعة أمامك، تدوّرها بالفأرة، ويتغيّر لونها بضغطة؟ هذه الصفحات لم يُرسم فيها شيء بمولّد صور أو فيديو. كل مجسّم فيها مكتوب بلغة <bdi>C++</bdi>، ثم يعرضه المتصفح حيًّا بتقنية WebGL 2.

هذا المستودع هو ما وعدناكم به في الحلقة:

- حزمة السكيل «صَقْل» كما أرفقناها لـ Codex في الحلقة: [`SAQL-CPP-ONLY-NO-IMAGEGEN.zip`](SAQL-CPP-ONLY-NO-IMAGEGEN.zip). هذه **نسخة تاريخية** لا تحتوي الإصلاحات اللاحقة.
- النسخة الحالية المطوَّرة في المجلد [`skill/`](skill/)، وهي **تختلف عن ملف ZIP**. لتعبئتها: `python tools/package_skill.py` (الناتج `dist/saql-skill.zip`).
- [`ROADMAP.md`](ROADMAP.md) خارطة الطريق، و[`docs/BASELINE.md`](docs/BASELINE.md) خط الأساس.
- **طَحْن** في [`grinder/`](grinder/): مطحنة قهوة أصلية مفصّلة (نحو ٢٨٠ ألف مثلث) بمشهد عرض تفاعلي وتشريح للشفرات، تصوّر وليست منتجاً للبيع. لبناء حزمة تعمل دون خادم: `python tools/package_demo.py --example grinder`.
- **عيّنة هندسية** صغيرة للتجربة على جهازك: أباجورة من ثلاثة أسطح في المجلد [`example/`](example/). هي اختبار للمحرّك، لا منتج تجاري.
- روابط المتاجر الخمسة من الحلقة لتجرّبها بنفسك.

## 📑 المحتويات

1. [جرّب المتاجر بنفسك](#stores)
2. [ما هي «صَقْل»؟](#what)
3. [ابدأ في Codex كما في الحلقة](#codex)
4. [انشر متجرك على Hostinger عبر Hostinger Connector](#hostinger)
5. [نفس السكيل مع وكيل مجاني: OpenCode](#opencode)
6. [جرّب المثال الصغير على جهازك](#example)
7. [قبل أن تبدأ](#notes)
8. [محتوى المستودع](#files)
9. [الحقوق](#rights)
10. [ادعم المحتوى](#support)

<a name="stores"></a>
## 🛍️ 1. جرّب المتاجر بنفسك

<p align="center"><img src="images/stores.jpg" alt="المتاجر الخمسة" width="100%"></p>

| المتجر | ماذا تجرّب فيه؟ | الرابط |
| --- | --- | --- |
| لُقيمة | تنفتح الحلوى وتتمدّد الحشوة، تدوّرها بالسحب وتبدّل النكهات | [3d.pythonation.com/luqayma](https://3d.pythonation.com/luqayma/) |
| وَثْب | تفكّك الحذاء إلى أجزائه، وتخصّص فردة واحدة دون الأخرى | [3d.pythonation.com/wathb](https://3d.pythonation.com/wathb/) |
| صدى | تبدّل ألوان السماعة وتلاحظ الانعكاسات والظلال | [3d.pythonation.com/sada](https://3d.pythonation.com/sada/) |
| موج ون | تجربة صوتية مولّدة بالكود: شغّل العزل وأطفئه | [3d.pythonation.com/mawj-one](https://3d.pythonation.com/mawj-one/) |
| رَجّة | تختار النكهة، ترجّ القارورة فتختلط الطبقتان، ثم تنقر فتفترقان | [3d.pythonation.com/rajja](https://3d.pythonation.com/rajja/) |

كل المتاجر في صفحة واحدة: [3d.pythonation.com](https://3d.pythonation.com)

والمتجر الذي بناه Codex أمامكم في الحلقة ثم نشره عبر Hostinger: [abajoura.pythonation.com](https://abajoura.pythonation.com)

> هذه متاجر تجريبية: الأسعار والسلة للعرض فقط، ولا يوجد دفع حقيقي. وصوت «موج ون» محاكاة، وليس اختبارًا حقيقيًّا لعزل السماعة.

<a name="what"></a>
## 🧠 2. ما هي «صَقْل»؟

السكيل ملف تعليمات ومحرّك صغير يقرؤه وكيل البرمجة (Codex أو Claude Code أو OpenCode) قبل أن يبدأ. قاعدتها الأولى بسيطة: **لا مولّد صور في أي مرحلة**. كل صورة وكل مجسّم في الصفحة يخرج من كود <bdi>C++</bdi>.

<p align="center"><img src="images/how_it_works.jpg" alt="كيف تبنى الصفحة" width="100%"></p>

1. يكتب الوكيل الملف `product.cpp`، ويصف فيه المنتج بأسطح رياضية: شكل كل جزء وخامته ولونه، والمحور الذي يتحرك حوله.
2. يشغّل الأمر `python build.py`، فيترجم الكود ويشغّله ويتحقق من الشبكة، ثم يصيّر الصور الثابتة بمصيّر <bdi>C++</bdi> في `engine/render.cpp`.
3. الناتج ملف المجسّمات `generated/scene.js` وصور PNG للواجهة والخيارات.
4. يعرض الملف `engine/viewer.js` المجسّم نفسه حيًّا في المتصفح بـ WebGL 2: تدوير، فتح، وتبديل ألوان.
5. يتحقق `audit.py` أن كل صورة في الموقع خرجت من البناء، ويفتح `verify.py` الصفحة بعرضي الحاسوب والجوال ويجرّب الرحلة حتى السلة.

<a name="codex"></a>
## 🚀 3. ابدأ في Codex كما في الحلقة

<p align="center"><img src="images/codex.jpg" alt="نرفق السكيل في Codex ونكتب متجر أباجورة" width="70%"></p>

1. حمّل الملف [`SAQL-CPP-ONLY-NO-IMAGEGEN.zip`](SAQL-CPP-ONLY-NO-IMAGEGEN.zip) من هذا المستودع (نسخة الحلقة)، أو عبّئ النسخة الحالية كما في أعلى الصفحة.
2. افتح مشروعًا جديدًا فارغًا في [Codex](https://openai.com/codex/).
3. أرفق الملف واكتب طلبك، ولو كان كلمتين فقط: «متجر أباجورة».
4. انتظر حتى ينتهي البناء، ثم افتح المعاينة المحلية وجرّب المتجر.

وهناك طريقة ثانية: انسخ محتوى المجلد [`skill/`](skill/) إلى جذر مشروعك. ستجد فيه `AGENTS.md` لـ Codex و`CLAUDE.md` لـ Claude Code و`GEMINI.md`، وكلها تشير إلى `SKILL.md`. وفيه أيضًا نسخة جاهزة من السكيل في `.agents/skills/saql` و`.claude/skills/saql`.

**ما تحتاجه على جهازك:** Python 3 ومترجم <bdi>C++17</bdi> مثل g++ أو clang++ أو MSVC. لتحديد مسار المترجم استخدم المتغير `CXX`. لا مكتبات خارجية ولا تحميلات. الفحص الآلي في `verify.py` وحده يحتاج Playwright.

**الوقت:** في الحلقة عمل Codex قرابة نصف ساعة حتى خرجت أول نسخة كاملة، فلا تستعجل.

<a name="hostinger"></a>
## 🔌 4. انشر متجرك على Hostinger عبر Hostinger Connector

**🎁 حملة العام الجديد من Hostinger: [hostg.xyz/SHKXT](https://www.hostg.xyz/SHKXT)، واستخدم الكود `PYTHONARABIC10` لخصم إضافي.**

<p align="center"><img src="images/connector.jpg" alt="أمر الربط من لوحة Hostinger" width="100%"></p>

1. من لوحة hPanel افتح **Dev tools** ثم **API**، ثم **Connect your tools**.
2. اختر وكيلك (في الحلقة اخترنا Codex)، ثم **Manual setup**، وانسخ أمر الربط. هذا الأمر الذي ظهر لنا:

```bash
codex mcp add hostinger -- npx -y @hostinger/mcp
```

3. شغّل الأمر (في الحلقة لصقناه في محادثة Codex نفسها)، ثم وافق على تسجيل الدخول من صفحة Hostinger في المتصفح. لا تحتاج إلى نسخ أي مفتاح API.
4. تأكّد أن الربط يعمل: اطلب من Codex «اعرض النطاقات في حسابي».
5. اطلب النشر: «انشر متجر أباجورة على نطاق فرعي من نطاقي».
6. للتعديل لاحقًا: اطلب التغيير من Codex وراجعه، ثم قل له «قم بدفع التحديث للموقع».

<p align="center"><img src="images/before_after.jpg" alt="قبل وبعد التحديث" width="100%"></p>

<a name="opencode"></a>
## 🆓 5. نفس السكيل مع وكيل مجاني: OpenCode

<p align="center"><img src="images/opencode.jpg" alt="دار البريوات من OpenCode" width="100%"></p>

في نهاية الحلقة أعطينا الحزمة نفسها لـ [OpenCode](https://opencode.ai) مع نموذج مجاني (DeepSeek V4.1 Flash من قائمة OpenCode Free)، فبنى متجرًا جديدًا بالكامل: «دار البريوات». الطريقة نفسها: أرفق الملف واكتب طلبك.

> ⚠️ **تنبيه:** قد تستهلك هذه المهارة عددًا كبيرًا من التوكنز، وقد تستنفد الحصة المجانية اليومية.

<a name="example"></a>
## 🧪 6. جرّب المثال الصغير على جهازك

<p align="center"><img src="images/example_lamp.jpg" alt="مثال الأباجورة" width="100%"></p>

في المجلد [`example/`](example/) أباجورة من ثلاثة أسطح (غطاء وعمود وقاعدة)، وصفحة فيها عارض حيّ: اسحب للتدوير، واختر لون الغطاء، ثم افتحها. اجمع ملفات السكيل والمثال في مجلد واحد، ثم ابنِ وشغّل:

```bash
mkdir lamp
cp -r skill/. lamp/
cp example/* lamp/
cd lamp
python build.py
python -m http.server 8000
```

ثم افتح `http://localhost:8000` في المتصفح. للفحص الآلي (يحتاج Playwright): `python audit.py` ثم `python verify.py --mode viewer`. على ويندوز انسخ محتوى `skill` ثم ملفات `example` إلى مجلد جديد بالطريقة التي تفضّلها، وشغّل آخر أمرين.

جرّبنا هذا المثال على Linux مع g++ وPython 3: البناء ينتج `generated/hero.png` وخمس صور لبقية الألوان وحالتي الإغلاق والفتح، والصفحة تعمل بـ WebGL 2.

<a name="notes"></a>
## ⚠️ 7. قبل أن تبدأ

- استهلاك التوكنز كبير، خصوصًا مع النماذج المجانية.
- البناء قد يطول، وراجع ما يكتبه الوكيل قبل تشغيله على جهازك.
- المتاجر هنا تجريبية: الأسعار والسلة للعرض فقط، ولا يوجد دفع حقيقي.
- العرض الحي يحتاج متصفحًا يدعم WebGL 2. إن لم يتوفر، تبقى الصورة المصيّرة مكانه.

<a name="files"></a>
## 📁 8. محتوى المستودع

```
saql-3d-stores/
├── SAQL-CPP-ONLY-NO-IMAGEGEN.zip   نسخة الحلقة التاريخية
├── ROADMAP.md · docs/BASELINE.md
├── tests/ · tools/                 اختبارات الانحدار والتعبئة
├── skill/                          النسخة الحالية من الحزمة
│   ├── SKILL.md                    تعليمات السكيل
│   ├── README.md                   دليل المحرّك والتحقق
│   ├── AGENTS.md · CLAUDE.md · GEMINI.md
│   ├── build.py · native.py        البناء والتصيير
│   ├── limits.py · LICENSE
│   ├── audit.py · verify.py        فحص الأصول والصفحة
│   ├── engine/                     saql.hpp · render.cpp · viewer.js
│   ├── references/studio-polish.md
│   ├── agents/openai.yaml
│   ├── .agents/skills/saql/        نسخة لـ Codex
│   └── .claude/skills/saql/        نسخة لـ Claude Code
├── example/                        مثال الأباجورة
│   ├── product.cpp
│   ├── views.json · journey.json
│   └── index.html
├── images/
└── LICENSE
```

<a name="rights"></a>
## 🙏 9. الحقوق

- الحلقة برعاية Hostinger (شراكة مدفوعة).
- الأداة Codex من OpenAI، وOpenCode مشروع مفتوح المصدر، ولكل منهما شروطه.
- ملفات هذا المستودع بترخيص MIT (انظر [`LICENSE`](LICENSE)).

<a name="support"></a>
## 🤝 10. ادعم المحتوى

- ضع ⭐ للمستودع إذا أفادك، وافتح Issue إذا وجدت خطأً أو عندك تحسين.
- ادعم القناة على [Patreon](https://www.patreon.com/pythonation) أو [PayPal](https://www.paypal.me/pythonation).
- تابعنا: [YouTube](https://www.youtube.com/@PythonArab) · [X](https://x.com/python_ar) · [Instagram](https://www.instagram.com/python.ar/) · [TikTok](https://www.tiktok.com/@pythonation) · [LinkedIn](https://www.linkedin.com/company/pythonation/) · [Facebook](https://facebook.com/pythonation)

ما المتجر الذي ستبنيه أولًا؟ اكتب لنا في تعليقات الحلقة.
