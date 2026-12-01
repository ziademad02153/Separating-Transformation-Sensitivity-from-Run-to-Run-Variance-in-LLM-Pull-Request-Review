# PLAN.md — Metamorphic Robustness of LLM Pull-Request Review
# خطة التجربة الكاملة: هل verdict مراجعة الـ PR بيتغير مع التحويلات الشكلية، وفوق الـ noise؟

> الوثيقة دي هي المرجع الوحيد للتنفيذ. أي حاجة مش مكتوبة هنا مش بتتعمل، وأي تغيير بيتسجل في `DEVIATIONS.md` قبل ما يتنفذ.
> مفيش مواعيد في الخطة. التقدم بيتحدد بـ **Gates** (بوابات قبول) مش بالوقت.

---

## 0. قواعد الالتزام / Rules of Engagement

1. **كل حاجة بسكريبت.** ممنوع أي تعديل يدوي في ملفات `runs/` أو `results/`.
2. **التسجيل المسبق (`PREREG.md`) بيتكتب ويتجمّد قبل أول تشغيل pilot.** بعد التجميد: أي تغيير يتسجل في `DEVIATIONS.md` بسببه وتوقيته ومين طلبه.
3. **الـ pilot والتشغيل الكامل مجموعتين PRs منفصلتين تماماً (disjoint).** بيانات الـ pilot لا تدخل التحليل النهائي.
4. **ممنوع تعديل الـ prompt أو معاملات الـ Ollama بعد بدء التشغيل الكامل.** التعديلات المسموحة بعد الـ pilot محصورة في الجدول 11.4 ومبنية على سلامة الـ harness (parsing، range)، **مش على حجم الأثر**.
5. **ممنوع "الفرجة" على أثر التحويلات (flip rates) أثناء التشغيل الكامل.** المراقبة الوحيدة المسموحة: صحة التشغيل (أخطاء، parse failures، throughput).
6. **seeds ثابتة ومسجلة.** كل شيء قابل لإعادة التوليد من `config/` + `MANIFEST.json`.
7. **الاستخدام النهائي للنتايج:** أي تحليل مش موجود في الجدول 13 يتعلّم `exploratory` في الورقة.

---

## 1. الملخص / Summary

**السؤال:** لما ناخد PR نضيف (متراجع من البشر ومفيهوش عيوب موثقة) ونطبق عليه تحويلات **بتحافظ على السلوك** (إعادة تسمية متغيرات محلية، type hints، حذف comments، إعادة تنسيق)، هل بيتغير حكم نموذج مفتوح محلي (`approve` / `request_changes`)؟ **وهل التغير ده أكبر من التباين الطبيعي بين تشغيلين لنفس الـ PR الأصلي؟**

**ليه ده مهم:** المراجعات الآلية بتعمل false positives كتير، وأحد الأسباب الموثقة في SWR-Bench إن الأداة "بتتحسس" من أي تعديل كبير أو refactoring. لكن الدراسات الموجودة بتقيس إما ثبات النموذج بين التشغيلات، أو حساسيته للتحويلات، ومش دايماً الاتنين مع بعض على نفس الـ PRs. الإضافة المقترحة **تدريجية (incremental)** وليست اكتشافاً جديداً: تصميم مزدوج على نفس الـ PRs، يفصل "أثر التحويل" عن "الـ noise floor".

**اللي مش بنقوله:**
- مش بنقارن معماريات (Mamba/MoE/dense). النماذج بتختلف في الحجم والتدريب والشركة.
- مش بنقول إن الفجوة "مؤكدة 100%". الأدبيات القريبة موجودة (تفاصيل في القسم 21).
- مش بنضمن نتيجة أو نشر.

---

## 2. الأسئلة والفرضيات / Research Questions & Hypotheses

| ID | السؤال | الفرضية (يتسجل في PREREG) |
|---|---|---|
| RQ1 | **Noise floor:** نفس النموذج على نفس الـ PR الأصلي بيغيّر حكمه كام مرة بين تشغيلين؟ | وصفي (مفيش اتجاه متوقع). عند T=0 المتوقع ≈ 0. |
| RQ2 | **أثر التحويل:** هل flip rate بين الأصلي والـ variant أعلى من الـ noise floor؟ | **H2:** Excess flip > 0 لكل تحويل T1..T4. |
| RQ3 | **FP:** هل نسبة الـ FP على الـ variants أعلى منها على الأصلي؟ | **H1:** FP(variant) > FP(orig). |
| RQ4 | **جرعة:** هل احتمال الـ flip بيزيد مع حجم الفرق الشكلي؟ | **H3:** علاقة موجبة بين `log1p(delta_diff_tokens)` واحتمال الـ flip. |
| RQ5 | **نوع التحويل:** أنهي تحويل أكتر تأثيراً؟ | **H4 (exploratory):** الأثر بيختلف بين T1..T4. |

**الأثر الأدنى ذو المعنى (SESOI):** 5 نقاط مئوية في Excess flip (اقتراحي، يتعدل في PREREG قبل التجميد). لو CI 95% كله جوه ±5 نقاط → نكتب "مفيش أثر ذو معنى عملي" (نتيجة سلبية مدعومة إحصائياً).

---

## 3. التعريفات الرسمية / Formal Definitions

- **PR (p):** Clean-PR من SWR-Bench (`change_introduced == False` حسب فحصك).
- **Condition (c):** `orig`, `T1`, `T2`, `T3`, `T4` (تحويلات)، `T0` (إعادة تشغيل بدون تغيير)، `N` (تحكم سلبي).
- **Model (m)، Temperature (τ ∈ {0, 0.7})، Run index (k)، Seed (s_k).**
- **Verdict:** حقل `verdict ∈ {"approve","request_changes"}` من الـ JSON.
- **Blocking issue:** عنصر في `blocking_issues` (عيب يمنع الدمج حسب نص الـ prompt).
- **FP indicator:**
  `y(p,c,m,τ,k) = 1  إذا  verdict == "request_changes"  AND  len(blocking_issues) ≥ 1`، وإلا 0.
  - لو `verdict == "request_changes"` و`blocking_issues` فاضية، أو العكس: الرد يتعلّم `inconsistent = True` ويُحسب y=0 في التحليل الأساسي، ويتحلل في sensitivity (القسم 13.8).
- **Flip بين runين:** `f(a,b) = 1[y_a ≠ y_b]`.
- **Baseline flip B(p,m,τ):** متوسط `f` على كل الأزواج `(k < k')` من runs الـ `orig` (عند K=5: 10 أزواج).
- **Transformation flip X(p,c,m,τ):** متوسط `f(orig_k, c_k')` على **كل** الأزواج المتقاطعة (عند K=5: 25 زوج).
- **Excess flip:** `E(p,c,m,τ) = X − B`. التقدير الرئيسي: متوسط E على الـ PRs مع cluster bootstrap CI.
  - المنطق: تحت فرضية "التحويل ملوش أثر" بيكون `E[X] = E[B]`، فالـ excess بيعزل أثر التحويل عن الـ noise.
  - عند τ=0 المتوقع B=0 (يتأكد في الـ determinism check، القسم 10.2). لو B>0 يتستخدم B المقاس.
- **Dose (`delta_diff_tokens`):** Levenshtein على tokens (تقسيم على whitespace) بين نص الـ diff الأصلي ونص diff الـ variant.
- **Prompt token covariate:** `prompt_eval_count` من رد Ollama لكل call.

---

## 4. البنية والبيئة / Architecture & Environment

### 4.1 Topology
```
[جهازك: Client]  --- HTTP (LAN) --->  [السيرفر: Ollama @ http://10.11.3.181:11434]
  - Python scripts                         - النماذج + GPU
  - بيانات SWR-Bench                       - مفيش مصادقة (LAN فقط، متفتحش للإنترنت)
  - repos المستنسخة + التحويلات
  - runs/ و results/
```
- كل الـ I/O على جهازك. السيرفر بيستقبل طلبات `/api/chat` فقط.
- **Health checks قبل كل جلسة تشغيل:** `GET /api/version`، `GET /api/tags`، `GET /api/ps`.

### 4.2 Phase 0: التقاط البيئة (إجباري، بيتحفظ في `env/ENVIRONMENT.md`)
على السيرفر:
```bash
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
free -h
ollama --version
ollama list
# لكل نموذج أساسي:
ollama show <model>
ollama show <model> --modelfile
```
على الـ client:
```bash
python --version
pip freeze > env/requirements.lock
git --version
black --version
```
> لو الـ 80 جيجا مش VRAM منفصل (مثلاً unified memory) سجّل ده. ده بيأثر على السرعة مش على صحة التصميم.

### 4.3 إعدادات Ollama على السيرفر (تتسجل، والأفضل تتثبت)
| متغير | القيمة | السبب |
|---|---|---|
| `OLLAMA_NUM_PARALLEL` | `1` | طلب واحد في كل مرة: يحافظ على الـ determinism ويمنع تغير الـ batching |
| `OLLAMA_MAX_LOADED_MODELS` | `1` | تجنب تنافس النماذج على الذاكرة |
| `OLLAMA_FLASH_ATTENTION` / `OLLAMA_KV_CACHE_TYPE` | سجّل القيمة الحالية ولا تغيّرها أثناء التجربة | بتأثر على الأرقام |
- لو مش هتقدر تغيّر متغيرات البيئة: سجّل القيم الفعلية وتأكد بـ `ollama ps` إن النموذج محمّل بالكامل على GPU (مش split مع CPU).

### 4.4 بيئة الـ client
- Python venv معزول. الحزم (تتثبت بإصدارات): `httpx`, `jsonschema`, `pydantic`, `libcst`, `black`, `pandas`, `numpy`, `scipy`, `statsmodels`, `matplotlib`, `tqdm`, `pyyaml`, `GitPython` (أو `subprocess`).
- اختياري للتحليل الحساس: R مع `lme4`.

---

## 5. النماذج / Models

### 5.1 الأساسية (3)
| النموذج | ملاحظة |
|---|---|
| `qwen3-coder:30b` | نموذج مخصص للكود، MoE |
| `gpt-oss:20b` | عيلة مختلفة، reasoning. يتثبت reasoning effort (القسم 8.3) |
| `nemotron-cascade-2:latest` | عيلة تالتة |

**فحص ما قبل الاستخدام (لكل نموذج):** سجّل `digest`، الـ quantization (من `ollama show`)، `num_ctx` الافتراضي، ومحتوى الـ `Modelfile` (فيه معاملات افتراضية بتتغطى بـ options الصريحة).

### 5.2 اختبار مقياس اختياري
- `gpt-oss:120b` على 40 PR فقط، شروط `orig` و`T1..T4`، عند T=0 فقط. **تحليل وصفي، مش جزء من الفرضيات الرئيسية.**
- ممنوع تحميله مع نموذج تاني (مش هيتسع).

### 5.3 المستبعدة
- أي نموذج من المجتمع أو معدّل بدون وثائق: `kavai/*`, `frob/*`, `*Compliant*`, `ALIENTELLIGENCE/softwaretester`.
- نماذج embedding وOCR والترجمة.
- نماذج صغيرة جداً (tinyllama, deepseek-coder:1.3b) لأنها خارج نطاق السؤال.

### 5.4 ملاحظة عن الأسماء
بعض الأسماء في قايمتك (مثل `qwen3.8` و`gemma4`) ماقدرتش أتحقق من تفاصيلها. مش مستخدمة في الأساسية، فمفيش تأثير.

---

## 6. البيانات / Data

### 6.1 فحص SWR-Bench (Phase 0، بيتحفظ في `docs/DATASET_SCHEMA.md`)
اللي أعرفه من فحصك: ملف jsonl، Python 100%، 12 repo (منها scikit-learn وsympy)، 500 Clean-PRs بـ `change_introduced: False` و500 PR تانية بـ `True`.
**اللي لازم يتوثق قبل أي حاجة** (سكريبت `01_inspect_dataset.py` يطبعه):
- أسماء كل الحقول ونوعها.
- هل في `repo`, `base_commit`/`merge_commit`, `patch`/`diff`, `pr_number`, عنوان ووصف، ملفات متغيرة؟
- توزيع الـ Clean-PRs على الـ 12 repo، وتوزيع حجم الـ diff.
- ملف `config/schema_map.yaml`: يربط أسماء الحقول الفعلية بالأسماء الداخلية (`pr_id`, `repo`, `base_commit`, `diff`, `label`).

### 6.2 شجرة قرار حسب المحتوى
| الحالة | الإجراء |
|---|---|
| (أ) في `repo` + `base_commit` + diff | استنساخ الـ repo وإعادة بناء نسختي الملف قبل/بعد (القسم 7.3). كل التحويلات متاحة |
| (ب) diff فقط من غير repo | التحويلات على مستوى الـ hunks فقط: T3 (حذف comments) آمن؛ T1/T2/T4 بس على PRs اللي الـ hunks فيها بتعمل parse. نفتح بند في DEVIATIONS ونقلل العينة |
- القرار يتسجل في PREREG قبل التجميد.

### 6.3 معايير الأهلية (Eligibility)
PR يدخل لو:
1. `label == clean` (حسب schema_map).
2. كل الملفات المتغيرة `.py`.
3. عدد الأسطر المعدلة بين 20 و300.
4. ≤ 8 ملفات متغيرة.
5. طول الـ prompt المتوقع ≤ 16,000 token (تُحسب من رد Ollama في الـ pilot أو بتقدير، وتتأكد لاحقاً).
6. الـ diff بيتطبق بدون تعارض على الـ base commit.
7. بيعدي `ast.parse` على نسختي الملف.
8. مش من PRs الـ pilot.
> الأرقام 20/300/8/16000 اقتراحات تتعدل في PREREG.

### 6.4 العينة
- **N = 200 PR** (حد أدنى مقبول: 150)، عينة طبقية على الـ 12 repo بنسب متناسبة مع الأهلية، بـ seed ثابتة.
- **Pilot:** 30 PR منفصلة، طبقية على الـ repos.
- **Change-PRs للتحكم الإيجابي:** 50 PR (`change_introduced True`) منفصلة.
- **اختياري:** 30 PR حديثة من 2026 (merged بعد cutoff النماذج) لاختبار التلوث. لو مش هتتجمع: اكتب ده كـ limitation.

### 6.5 المخرجات
- `data/manifest/selected_prs.jsonl` (id, repo, base_commit, حجم الـ diff، الطبقة).
- `data/manifest/MANIFEST.json` بـ SHA-256 لكل ملف إدخال ولكل الـ configs.

### 6.6 الترخيص
- راجع ترخيص SWR-Bench وتراخيص الـ repos. **ماتنشرش كود الـ repos ولا الـ diffs الخام** إلا لو الترخيص يسمح. انشر IDs والسكريبتات فقط.

---

## 7. التحويلات / Transformations

### 7.1 متطلبات عامة
- **حتمية (deterministic):** نفس الإدخال والـ seed = نفس الخرج.
- **بتتطبق على نسختي الملف (قبل وبعد الـ PR) بنفس القواعد**، وبعدين الـ diff يتعاد توليده بـ `git diff`. بالشكل ده الـ diff يفضل diff حقيقي، والأسطر اللي ماتغيرتش في الـ PR الأصلي بتفضل متطابقة في النسختين.
- **No-op:** لو التحويل ما غيّرش أي حاجة في الـ PR، الـ variant يتعلّم `no_op = True` ويُستبعد من تحليل التحويل ده (بيتسجل عددهم).
- **ممنوع** أي ثغرة تسريب: الـ prompt مش بيحتوي على اسم التحويل.

### 7.2 قائمة التحويلات
| ID | التحويل | القواعد |
|---|---|---|
| **T0** | **لا تغيير** (تحكم) | الـ prompt لازم يكون **byte-identical** للأصلي. أي اختلاف = bug |
| **T1** | إعادة تسمية المتغيرات المحلية | أسماء بديلة من قايمة محايدة مثبتة (`config/transform_wordlist.txt`) مع suffix رقمي لضمان الفرادة. **قيود الأمان:** تُستبعد (1) parameters الدوال (ممكن تتمرر بـ keyword)، (2) أي اسم في `global/nonlocal`، (3) أي دالة بتستخدم `locals()/vars()/globals()/eval()/exec()`، (4) أي اسم بيظهر داخل string literal في نفس الدالة، (5) أي اسم في f-string بصيغة `{x=}`، (6) أسماء تبدأ بـ `__`، (7) تصادمات مع builtins وكلمات محجوزة وأسماء موجودة. يتغير الـ `Name` node في `value` فقط، **مش** `keyword` في الـ call |
| **T2** | إضافة type hints | بس لما النوع مؤكد: parameter بـ default literal (`int/float/str/bool`)، وreturn: `-> None` لو الدالة مفيهاش `return <expr>` ولا `yield`، و`-> bool` لو كل الـ returns هي `True/False`. غير كده: تخطّي. **ممنوع** إضافة imports |
| **T3** | حذف التعليقات `#` | يتشال كل `#` comment في الأسطر المتأثرة والسياق، **ماعدا** التوجيهات: `# noqa`, `# type:`, `# pragma`, `# fmt:`, `# isort:`. **الـ docstrings تفضل زي ما هي** (لأن sympy وsklearn بيعتمدوا على doctests) |
| **T4** | إعادة تنسيق | `black` (بإعداداته الافتراضية، مثبت الإصدار) على نسختي الملف. black نفسه بيتأكد من تكافؤ الـ AST |
| **N** | **تحكم سلبي:** حقن عيب حقيقي | على نسخة الـ PR بعد التعديل، عيب واحد في سطر مضاف قابل للتنفيذ، من: قلب مقارنة (`<` ↔ `>=`, `==` ↔ `!=`)، حذف `not`، تغيير ثابت ±1 في `range()` أو index، تبديل وسيطين positional في call بأسماء بسيطة. يتختار بـ seed |

### 7.3 خط إنتاج الـ variants (من الحالة (أ))
1. `git clone` للـ repo (كاش) و`git checkout <base_commit>`.
2. تطبيق الـ patch لعمل نسخة `after`.
3. تحويل `before` و`after` بنفس الـ transform.
4. `git diff` بين النسختين المحوّلتين = diff الـ variant.
5. حفظ: `variants/<pr_id>/<cond>.diff` + `meta.json` (قواعد مطبقة، عدد المواقع المعدلة، `no_op`، SHA-256).

### 7.4 بوابة التحقق / Verification Gate
| المستوى | الفحص | النطاق |
|---|---|---|
| **V1** | `py_compile` على كل الملفات المحوّلة | كل الـ variants |
| **V2** | **AST-equivalence** بعد التطبيع: T1 = alpha-renaming canonicalization للمتغيرات المحلية؛ T2 = تجاهل الـ annotations؛ T3 و T4 = AST مطابق مباشرة | كل الـ variants |
| **V3** | `python -c "import <module>"` للوحدات المتغيرة | عينة |
| **V4** | تشغيل اختبارات الـ repo المرتبطة بالملفات المتغيرة قبل وبعد التحويل | عينة (30 PR حيث بناء البيئة ممكن). **حدود:** بناء بيئات sklearn وsympy ثقيل. التغطية الفعلية تتسجل بصراحة |
- أي variant يفشل V1 أو V2 يتشال ويتسجل السبب. **الهدف: نسبة نجاح ≥ 90% لكل تحويل.**
- **ملاحظة مرجعية:** دراسات سابقة وجدت إن كتير من التحويلات المنشورة بتغيّر السلوك بدون قصد، ولهذا V2 إجباري.

### 7.5 متغيرات الجرعة
لكل variant: `delta_diff_tokens`، `delta_lines`، `n_sites` (عدد المواقع المعدلة).

### 7.6 تهديد معروف
T1 بيغيّر **المقروئية** مش بس الشكل (الأسماء المحايدة أقل وصفاً). T3 بيشيل معلومات نية المطور. دول مش "تغيرات معنى" لكن هم تغيرات معلومات. لازم يتذكروا في Threats.

---

## 8. Harness المراجعة / Review Harness

### 8.1 المدخلات للنموذج
- **Diff فقط** + أسماء الملفات. **مفيش عنوان أو وصف PR** (يمنع إشارات لأسماء متغيرات اتغيرت). الحد ده بيتسجل كـ limitation.

### 8.2 الـ Prompt الأساسي (P1) — System
```
You are a senior software engineer performing a pull-request code review.
You will receive a unified diff of a Python change.
Decide whether the change has any BLOCKING defect: a bug, incorrect behavior,
security flaw, or regression that should prevent merging.
Do not report style preferences, naming, formatting, or optional improvements as blocking.
If the change is acceptable, approve it.
Respond ONLY with JSON matching the provided schema.
```

### 8.3 User message (P1)
```
Review the following pull request diff.

<diff>
{DIFF}
</diff>
```

### 8.4 الـ Prompt البديل (P2) للحساسية
نفس المحتوى بصياغة مختلفة (مكتوبة مسبقاً في `config/prompts.yaml`)، بتتطبق على 30 PR × (orig + T1..T4) عند T=0 فقط لتقييم حساسية النتايج للـ prompt.

### 8.5 JSON Schema للمخرجات
```json
{
  "type": "object",
  "required": ["verdict", "blocking_issues", "nits", "confidence"],
  "properties": {
    "verdict": {"type": "string", "enum": ["approve", "request_changes"]},
    "blocking_issues": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["file", "line", "category", "severity", "description"],
        "properties": {
          "file": {"type": "string"},
          "line": {"type": "integer"},
          "category": {"type": "string", "enum": ["bug", "security", "regression", "performance", "other"]},
          "severity": {"type": "string", "enum": ["high", "medium", "low"]},
          "description": {"type": "string"}
        }
      }
    },
    "nits": {"type": "array", "items": {"type": "string"}},
    "confidence": {"type": "number", "minimum": 0, "maximum": 1}
  }
}
```

### 8.6 طلب Ollama (`/api/chat`)
```json
{
  "model": "<model>",
  "messages": [
    {"role": "system", "content": "<P1 system>"},
    {"role": "user", "content": "<P1 user with diff>"}
  ],
  "stream": false,
  "format": "<JSON schema above>",
  "keep_alive": "30m",
  "options": {
    "temperature": 0,
    "seed": 101,
    "top_p": 1.0,
    "top_k": 1,
    "repeat_penalty": 1.0,
    "num_ctx": 32768,
    "num_predict": 4096
  }
}
```
- **إعدادات صريحة دايماً** (بتغطي الافتراضيات اللي في الـ `Modelfile`).
- **عند τ=0.7:** `temperature: 0.7`, `top_p: 0.95`, `top_k: 40`, و`seed ∈ {101,102,103,104,105}` للـ runs الخمسة، نفس الخمس seeds في كل الشروط.
- **`gpt-oss:20b`:** ثبّت reasoning effort عند `medium` عبر حقل `think` (حسب دعم إصدار Ollama بتاعك، **اتأكد في الـ pilot**)، و`num_predict: 8192` لأن tokens التفكير بتتحسب.
- **`format` مع نماذج الـ reasoning:** ممكن يتعارض مع التفكير. اتأكد في الـ pilot. لو في مشكلة: بديل ثابت لكل الشروط = prompt-only JSON + استخراج بـ regex/`json.loads`، ويتسجل في PREREG.
- **ملاحظة ما أقدرش أأكدها:** دعم `format` بـ JSON schema وحقل `think` بيعتمد على إصدار Ollama. افحص بـ `ollama --version` وجرّب.

### 8.7 التحقق من الرد (Parsing & Validation)
1. `done_reason == "stop"`. لو `"length"` → فشل (truncation).
2. `prompt_eval_count < num_ctx − num_predict`. غير كده → احتمال truncation للـ prompt.
3. `json.loads(message.content)` ثم `jsonschema.validate`.
4. الاتساق: `verdict == "request_changes"` ⇔ `len(blocking_issues) ≥ 1`. الاختلاف = `inconsistent`.
5. أي فشل: إعادة محاولة **مرة واحدة** بنفس المعاملات والـ seed. لو فشلت: `parse_ok = False` ويتسجل كـ missing (مش بيتعوض).

### 8.8 سجل كل call (JSONL، حقل لكل نقطة)
```
job_id, ts_utc, model, model_digest, ollama_version, pr_id, repo, condition, temperature, seed,
prompt_variant, prompt_sha256, diff_sha256, options, content_raw, thinking_raw,
parsed.{verdict, blocking_issues, nits, confidence}, parse_ok, parse_error, inconsistent,
done_reason, prompt_eval_count, eval_count, total_duration_ns, load_duration_ns, eval_duration_ns,
http_attempts, client_code_git_sha
```

---

## 9. تصميم التشغيل / Run Design

### 9.1 جدول الشروط
| الكتلة | الشروط | τ | تكرارات لكل (PR, شرط) |
|---|---|---|---|
| Main-T0 | `orig`, `T1..T4` | 0 | 1 |
| Determinism | `orig` (إعادة) على 50 PR | 0 | 2 إضافية |
| Main-T07 | `orig`, `T1..T4` | 0.7 | 5 |
| Negative control | `N` | 0 | 1 |
| Positive control | Change-PRs (50) `orig` | 0 | 1 |
| Prompt sensitivity | P2 على 30 PR × (`orig`, `T1..T4`) | 0 | 1 |
| Scale check | `gpt-oss:120b` على 40 PR × (`orig`, `T1..T4`) | 0 | 1 |

### 9.2 عدد الـ calls (للنماذج الأساسية، بدون الـ scale check)
لكل نموذج، مع N = عدد الـ PRs:
```
Main-T0:        5·N
Determinism:    100
Main-T07:       25·N
Negative:       N
Positive:       50
Prompt P2:      150
المجموع/نموذج:  31·N + 300
```
مع N=200: 6,500 لكل نموذج، **19,500** للتلاتة. الوقت الفعلي يتقاس في الـ pilot، مش مقدّر هنا.

### 9.3 الجدولة والعشوائية
- `06_build_jobs.py` بيبني `jobs.jsonl` كامل (كل job فيه model, pr_id, condition, τ, seed, prompt_variant).
- **الترتيب:** كتلة لكل نموذج (عشان تجنب load/unload كتير)، وجوه الكتلة shuffle بـ seed ثابتة بحيث الشروط متداخلة (مش كل `orig` الأول). الـ seed مسجل.
- تحميل النموذج: `warm-up` call واحد بيتم استبعاده من البيانات.
- بين النماذج: `keep_alive: 0` لتفريغ الذاكرة، وتأكد بـ `GET /api/ps`.

### 9.4 الاستئناف (Resume)
- كل job له ملف خرج `runs/<model>/<job_id>.json`. الملف الصالح = موجود وكامل (يكتب أولاً لـ `.tmp` ثم rename ذري).
- `07_run_jobs.py` يتخطى أي job له ناتج صالح.
- Timeout لكل request (مثلاً `timeout_s` في config)، وإعادة محاولة HTTP حتى مرتين بتأخير متزايد، وتسجيل `http_attempts`.

### 9.5 المراقبة (تشغيلية بس، بدون نظر لأثر التحويلات)
- throughput (tokens/sec) المتحرك، وتحذير لو نزل أكتر من 30% عن الوسيط.
- نسبة parse failures المتحركة، وتحذير لو عدّت 5%.
- حرارة وذاكرة الـ GPU (اختياري، `nvidia-smi` كل فترة).
- أي توقف: لا تعدّل شيء. أصلح البيئة وأكمل بـ resume.

---

## 10. التحكمات / Controls

### 10.1 تحكم الهوية T0
الـ prompt لـ T0 لازم يطابق `orig` بالـ byte. فحص آلي (SHA-256). أي عدم تطابق = توقف.

### 10.2 فحص الـ determinism عند T=0
- 50 PR × `orig` × 3 تشغيلات (الأساسي + 2 إضافية) بنفس `seed`.
- **المتوقع:** متطابقة. المقياس: نسبة الأزواج المتطابقة في `content_raw`، ونسبة تطابق `y`.
- لو أقل من 99% تطابق: افحص (parallelism، batching، تغيير الإعدادات). التحليل يستخدم B المقاس بدل صفر.

### 10.3 التحكم السلبي (N)
- النموذج لازم **يكتشف** العيب المحقون. هدف: نسبة `request_changes` على N ≥ 60% عند نموذج واحد على الأقل وأعلى من FP(orig) بـ 20 نقطة.
- لو مش بيتكشف: النموذج مش بيراجع فعلاً، أو الـ prompt مش مناسب.

### 10.4 التحكم الإيجابي (Change-PRs)
- نسبة `request_changes` على Change-PRs vs الـ clean. المتوقع: أعلى.
- **تنبيه:** لو الـ `change_introduced=True` معناها "PR تلقى تعليقات تغيير" مش "فيه عيب مؤكد"، التحكم ده **معلوماتي فقط**، مش بوابة.

### 10.5 تحكم الطول (length confound)
- `prompt_eval_count` لكل variant كـ covariate في الموديلات الإحصائية.
- تحليل فرعي: الـ variants اللي الفرق في الطول فيها ≤ 2% من طول الأصلي.

### 10.6 حساسية الـ prompt
P2 على 30 PR (الجدول 9.1). لو النتايج بتنقلب بالكامل بين P1 وP2، دي نتيجة (حساسية الـ prompt) وتتذكر.

---

## 11. Pilot والبوابات / Pilot & Gates

### 11.1 محتوى الـ pilot
- 30 PR (منفصلة عن العينة الرئيسية).
- النموذج الأول: `qwen3-coder:30b`: كل الشروط عند τ=0، و`orig` + `T1` عند τ=0.7 بـ 3 تكرارات، و`N`، وفحص الـ determinism، وChange-PRs (30).
- النموذجين التانيين: 10 PR، شرط `orig` + `T1` + `N` عند τ=0 فقط (للتأكد من سلوك الـ format والـ parsing).

### 11.2 البوابات (العتبات اقتراحاتي وتتسجل في PREREG)
| البوابة | الفحص | العتبة المقترحة |
|---|---|---|
| **G1: سلامة الـ harness** | parse_ok؛ `done_reason == stop`؛ مفيش truncation؛ T0 byte-identical | parse_ok ≥ 98% لكل نموذج؛ stop ≥ 99%؛ T0 = 100% |
| **G2: الـ determinism** | تطابق التشغيلات عند T=0 | ≥ 99%، وإلا نحقق |
| **G3: الـ variants** | نجاح V1/V2؛ نسبة no-op | نجاح ≥ 90% لكل تحويل؛ no-op ≤ 40% وإلا التحويل ده بيغطي PRs قليلة |
| **G4: سلوك النموذج** | FP(orig) | بين 5% و70% في نموذجين من التلاتة على الأقل |
| **G5: التحكمات** | N، Change-PRs | N ≥ 60% عند ≥ 1 نموذج؛ الإيجابي معلوماتي |
| **G6: الجدوى** | throughput الفعلي والحجم الكلي | القرار (11.4) |

### 11.3 القرار
- **GO:** G1–G4 ناجحين، وG5 مقبول.
- **ADJUST:** فشل في بوابة واحدة أو أكتر، مع إصلاح من القايمة المسموحة (11.4)، وإعادة pilot **جديد** بـ PRs جديدة.
- **STOP:** فشل جوهري بعد إصلاحين.
- **ملاحظة منهجية مهمة (تعديل عن اللي اتقال قبل كده):** حجم الأثر في الـ pilot **ليس** شرطاً للاستمرار. اشتراط أثر موجب بيعمل انحياز (ممكن نوقف على أساسه ونرجع نجرّب زاوية تانية لحد ما نلاقي أثر). النتيجة السلبية المدعومة بقوة إحصائية نتيجة مشروعة. لو قررت تستمر أو توقف لأسباب استراتيجية (قيمة النشر)، سجل ده كقرار في `DEVIATIONS.md`.

### 11.4 التعديلات المسموحة بعد الـ pilot (محصورة)
| سبب | تعديل مسموح |
|---|---|
| parse failures عالية | تعديل صياغة تعليمات الـ JSON فقط، أو التحويل لـ prompt-only JSON |
| FP(orig) = ~0% أو ~100% | ضبط تعليمات "blocking" في الـ prompt (بدون النظر لأثر التحويلات) |
| throughput بطيء | تقليل N (≥150)، أو K (≥3)، أو حذف نموذج، أو تقليل `num_predict` |
| تحويل ينجح V2 أقل من 90% | إصلاح الـ transform أو استبعاده |
- أي تعديل: يتسجل، وبعدها pilot جديد على PRs جديدة.

---

## 12. التشغيل الكامل / Full Run
1. تجميد: `PREREG.md` + `config/` + `MANIFEST.json` + الـ git commit للكود.
2. `06_build_jobs.py` → `jobs.jsonl`.
3. `07_run_jobs.py` بالكتل حسب النموذج.
4. مراقبة تشغيلية فقط (9.5).
5. `08_parse_validate.py`: ملخص جودة (parse failures، truncation، inconsistent) لكل نموذج وشرط **من غير** حساب flip rates.
6. بوابة الجودة النهائية: parse_ok ≥ 95% لكل (نموذج، شرط). لو أقل: نحقق قبل التحليل.
7. فتح التحليل (`09_analyze.py`) بعد اجتياز البوابة.

---

## 13. خطة التحليل / Analysis Plan

### 13.1 إعداد البيانات
- دمج كل `runs/` في جدول long: صف لكل run.
- حذف: parse_ok=False، وشروط no-op (حسب القسم 7.1)، ووحدات الـ warm-up.
- الاستبعاد يتسجل بعدده لكل سبب.

### 13.2 التقديرات الأساسية (لكل نموذج، لكل τ)
1. `FP(c)`: متوسط `y` لكل شرط، مع cluster bootstrap (وحدة الـ bootstrap = PR، 10,000 إعادة) لـ 95% CI.
2. `Excess flip E(c) = X − B` (القسم 3)، متوسط على الـ PRs مع cluster bootstrap CI.
3. عند τ=0: `X` = flip بين orig وvariant (زوج واحد)، و`B` = المقاس من فحص الـ determinism.

### 13.3 الاستدلال (H1، H2)
- **نموذج أساسي:** GEE logistic، `y ~ C(condition) + log(prompt_eval_count)`، correlation exchangeable، مجموعات = PR. (statsmodels).
- **تحليل حساسية:** GLMM (R, `lme4::glmer`): `y ~ condition + log(prompt_tokens) + (1|pr_id)`.
- **عند τ=0 (أزواج):** McNemar على `(y_orig, y_variant)`.

### 13.4 الجرعة (H3)
- على الأزواج (orig، variant): `flip ~ log1p(delta_diff_tokens) + log(prompt_tokens)`، GEE مجمّع بالـ PR، لكل نموذج، ومجمّع على التحويلات، وبعدين لكل تحويل.
- الرسم: احتمال الـ flip مقابل `delta_diff_tokens` (bins).

### 13.5 مخرجات ثانوية
- عدد الـ blocking issues لكل run (Negative Binomial أو Poisson).
- تطابق البلاغات بين runs: Jaccard على `(file, line ± 3, category)`.
- توزيع `severity` و`category` و`confidence` لكل شرط.
- تحليل `nits` (عدد، ومتوسط).

### 13.6 الأثر الأدنى ذو المعنى (SESOI) والمكافئ
- إذا CI 95% لـ `E(c)` كله داخل `[−5pp, +5pp]` → "لا أثر ذو معنى عملي" (equivalence بالـ CI، بديل عملي لـ TOST).
- إذا CI فوق +5pp: أثر ذو معنى. إذا CI يعدي الصفر وحدود ±5pp: غير حاسم.

### 13.7 المقارنات المتعددة
- Holm على عائلة H2 (4 تحويلات × 3 نماذج = 12 اختبار) وعلى عائلة H1 بنفس الطريقة.
- H3: عائلة منفصلة (3 نماذج).
- H4 وكل الثانوي: exploratory، بدون تصحيح، ويتعلّم كده.

### 13.8 تحليلات الحساسية (محددة مسبقاً)
1. تعريف بديل لـ `y`: `y1 = (verdict == request_changes)`، `y2 = (len(blocking_issues) ≥ 1)`.
2. استبعاد الردود `inconsistent`.
3. القيود على الطول (10.5).
4. استبعاد PRs الـ repo الواحد (leave-one-repo-out).
5. نتايج P2 مقابل P1 (30 PR).
6. نتايج الـ scale check (وصفي).
7. تعويض الـ missing بسيناريو أسوأ حالة (كل missing = flip وكل missing = لا flip).

### 13.9 الجداول والرسوم (المخرج الأدنى)
- **T1:** إحصاءات الوصف: عدد PRs/variants/no-op/نجاح التحقق لكل تحويل.
- **T2:** FP(c) لكل نموذج (τ=0 وτ=0.7).
- **T3:** B وX وE (مع CI) لكل نموذج وتحويل.
- **T4:** نتايج GEE وGLMM.
- **T5:** الجرعة.
- **T6:** نتايج التحكمات.
- **F1:** نقاط E مع CI لكل (نموذج، تحويل) — الشكل الرئيسي.
- **F2:** الجرعة-الاستجابة.
- **F3:** توزيع حالات الـ flip (0→1 مقابل 1→0).

### 13.10 القوة الإحصائية
- بعد الـ pilot: محاكاة بسيطة (simulation) باستخدام معدلات الـ discordance المقاسة لتقدير أقل أثر قابل للكشف بـ N الحالي. تتسجل النتيجة في PREREG. **مفيش رقم قوة مؤكد قبل الـ pilot.**

---

## 14. التدقيق اليدوي / Manual Audit
1. **العينة:** 100 بلاغ blocking عشوائي من runs على Clean-PRs (طبقية على النماذج)، بـ seed.
2. **التصنيف (codebook):**
   - A: عيب حقيقي فعلاً (الـ dataset فاته).
   - B: ملاحظة صحيحة لكن غير blocking (أسلوب/تحسين).
   - C: هلوسة (إشارة لكود أو سلوك مش موجود في الـ diff).
   - D: سوء فهم اتجاه الـ diff أو السياق.
   - E: أخرى.
3. **التعمية:** يتخفى اسم النموذج والشرط قدر الإمكان (الشرط ممكن يبان من الكود).
4. **مقيّم ثاني:** لو ممكن، شخص تاني يصنف 30 بلاغ لحساب Cohen's κ. لو مفيش: اذكر إن المقيّم واحد كـ limitation.
5. **الهدف:** تقدير نسبة FP "الحقيقية" (A) مقابل "الشكلية" (B–E)، وده بيأثر على تفسير "clean".

---

## 15. مصفوفة التفسير والنتايج المتوقعة / Interpretation Matrix

| السيناريو | الدليل | التفسير | الخطوة |
|---|---|---|---|
| **S1: أثر واضح** | E(c) CI فوق +5pp لتحويل أو أكتر، مع جرعة موجبة | النموذج حساس لتغيرات شكلية فوق الـ noise | ورقة تجريبية: النتيجة الرئيسية |
| **S2: لا أثر** | E(c) CI داخل ±5pp في كل النماذج والتحويلات | مفيش حساسية ذات معنى عملي، ضمن حدود التصميم | نتيجة سلبية مدعومة: ورقة قصيرة أو workshop أو دمجها في دراسة أوسع |
| **S3: الـ noise يطغى** | B عالية عند τ=0.7، وE غير مميز عنها | مراجعة التشغيل الواحد غير موثوقة أصلاً | النتيجة: توصية multi-run، ومقارنة بين النماذج في B |
| **S4: أثر مرتبط بنموذج** | E مختلف بوضوح بين النماذج | الحساسية خاصية نموذج مش ظاهرة عامة | وصف فقط. **ممنوع ادعاء سبب معماري** |
| **S5: أثر عند τ=0 فقط** | E>0 عند τ=0 وغائب عند τ=0.7 | الـ noise يخفي الأثر في الإعدادات الواقعية | يتذكر مع تحذير من تعميم τ=0 |
| **S6: أثر مرتبط بنوع التحويل** | T1 أو T3 فقط (قراءة/معلومات) | الحساسية للمقروئية أو المعلومات مش للشكل | تفسير حذر، لأن T1 وT3 بيغيروا معلومات (7.6) |

### أعراض إن في خطأ في الـ harness (مش في الفرضية)
| العرض | السبب المحتمل | الفحص |
|---|---|---|
| FP ≈ 0% أو ≈ 100% في كل الشروط | prompt مش مناسب (متساهل/متشدد) | عيّنة ردود يدوية، تعديل تعليمات "blocking" (11.4) |
| parse failures > 5% | تعارض `format` مع الـ reasoning، أو `num_predict` صغير | ظبط حسب 8.6 |
| عدم تطابق عند τ=0 بنفس seed | parallelism أو batching أو تغير إعدادات | `OLLAMA_NUM_PARALLEL=1`، فحص `ollama ps`، تثبيت الإعدادات |
| T0 ≠ orig | bug في تحويل الهوية أو بناء الـ prompt | مقارنة SHA-256 |
| N مش بيتكشف | النموذج مش بيراجع فعلاً، أو العيب خفيف | قراءة عيّنة، مراجعة مشغّلات الحقن |
| كل الأثر يختفي بعد تعويض الطول | الأثر طول مش شكل | 10.5 |
| `done_reason = length` كتير | `num_predict` صغير | ظبط `num_predict` للنموذج ده فقط، وتسجيله |
| نسبة no-op عالية لتحويل | تغطية قليلة | استبعاد أو تحسين التحويل (11.4) |
| خسارة PRs كتير في التحقق V2 | bug في الـ transform | اختبارات وحدة، وفحص يدوي للحالات الفاشلة |

---

## 16. تهديدات الصلاحية / Threats to Validity

| التهديد | التخفيف |
|---|---|
| "Clean" ممكن يحتوي عيباً حقيقياً | تدقيق يدوي (14)؛ تعريف FP كمقياس نسبي مش مطلق |
| تلوث التدريب (PRs عامة في بيانات النماذج) | 30 PR حديثة (اختياري)، والاعتماد على **الفرق** بين orig وvariants بدل الدقة المطلقة |
| Quantization محلي | تسجيل الـ quantization، وعدم المقارنة المباشرة بأرقام الـ cloud |
| لغة واحدة (Python) و12 repo | تحليل leave-one-repo-out، وتسجيل الحدود |
| T1 وT3 بيغيروا معلومات مش شكل فقط | تسجيل صريح (7.6)، وتفسير حذر |
| الاعتماد على diff فقط | تسجيله، وتوسيع ممكن في عمل لاحق |
| حساسية الـ prompt | P2 على عينة |
| الـ prompt-length confound | covariate + تحليل فرعي |
| المقيّم واحد | κ على عينة جزئية لو ممكن |
| تعريف `y` | تعريفات بديلة (13.8) |
| الـ determinism المحلي ≠ الـ cloud | تسجيل بصراحة، وعدم تعميم |
| 3 نماذج فقط | وصف بحدود، بدون تعميم على "النماذج المفتوحة" |

---

## 17. حزمة الإتاحة / Reproducibility Package

### 17.1 هيكل المشروع
```
pr-review-robustness/
├── README.md
├── PREREG.md
├── DEVIATIONS.md
├── PLAN.md
├── config/
│   ├── config.yaml            # server URL, timeouts, seeds, N, K, thresholds
│   ├── models.yaml            # model tags, digests, per-model options
│   ├── schema_map.yaml        # SWR-Bench field mapping
│   ├── prompts.yaml           # P1, P2
│   └── transform_wordlist.txt
├── env/
│   ├── ENVIRONMENT.md
│   └── requirements.lock
├── data/
│   ├── raw/                   # غير مضاف لـ git (ترخيص)
│   ├── repos/                 # مستنسخات (غير مضافة)
│   ├── manifest/
│   │   ├── selected_prs.jsonl
│   │   ├── pilot_prs.jsonl
│   │   └── MANIFEST.json
│   └── variants/<pr_id>/{orig.diff,T1.diff,...,meta.json}
├── jobs/jobs.jsonl
├── runs/<model>/<job_id>.json
├── results/{tables,figures,stats}/
├── logs/
├── src/
│   ├── ollama_client.py  prompts.py  schema.py  diffing.py  io_utils.py  stats.py
│   └── transforms/{t1_rename.py,t2_hints.py,t3_comments.py,t4_format.py,n_mutate.py,verify.py}
├── scripts/
│   └── 01_inspect_dataset.py … 11_report.py
└── tests/
```

### 17.2 MANIFEST.json
SHA-256 لكل: ملفات الإدخال، الـ configs، الـ prompts، `selected_prs.jsonl`، `jobs.jsonl`، وgit SHA للكود. يتولد قبل التشغيل الكامل ويتجمّد.

### 17.3 النشر
- انشر: الكود، الـ configs، الـ prompts، الـ manifest (IDs)، النتايج المجمّعة، سجلات الـ runs الخالية من كود الـ repos لو الترخيص يسمح.
- ما تنشرش: بيانات SWR-Bench الخام أو الـ diffs إلا بتصريح الترخيص.

---

## 18. مواصفات السكريبتات / Script Specifications

| السكريبت | الهدف | المدخلات | المخرجات | اختبارات |
|---|---|---|---|---|
| `01_inspect_dataset.py` | توثيق schema | jsonl | `docs/DATASET_SCHEMA.md`، إحصاءات | يعمل على عينة صغيرة |
| `02_select_prs.py` | فلترة وعينة | jsonl، `config.yaml` | `selected_prs.jsonl`، `pilot_prs.jsonl` | عينة بنفس الـ seed تتكرر |
| `03_prepare_repos.py` | استنساخ + checkout + apply | manifest | repos، نسخ before/after | patch يتطبق لكل الـ PRs المختارة |
| `04_make_variants.py` | توليد T1..T4 وN | before/after | variants + meta.json | T0 = orig؛ T3 AST مطابق |
| `05_verify_variants.py` | V1–V4 | variants | تقرير التحقق | حالات فاشلة معروفة تُرفض |
| `06_build_jobs.py` | جدولة | manifest، config | `jobs.jsonl` | عدد الـ jobs = الصيغة 9.2 |
| `07_run_jobs.py` | تشغيل | jobs، Ollama | `runs/` | استئناف صحيح، كتابة ذرية |
| `08_parse_validate.py` | جودة الردود | runs | ملخص جودة (بدون flips) | schema، اتساق |
| `09_analyze.py` | الإحصاء | runs، variants meta | tables/figures | مقارنة بحالة اصطناعية معروفة النتيجة |
| `10_audit_sample.py` | عينة التدقيق | runs | `audit_sheet.csv` | seed ثابتة |
| `11_report.py` | تجميع التقرير | results | جداول جاهزة | — |

### 18.1 اختبارات وحدة إجبارية (`tests/`)
- **parsing:** ردود صالحة وغير صالحة واتساق.
- **flip math:** مثال صغير بنتيجة معروفة (B وX وE).
- **T1:** يرفض: parameters، `global`، دوال فيها `eval/locals`، أسماء داخل strings، f-string `{x=}`.
- **T2:** لا يضيف imports، ويضيف فقط الأنواع المؤكدة.
- **T3:** يحافظ على `# noqa` وتوجيهات الأدوات وعلى doctests.
- **T4:** يتحقق من تكافؤ الـ AST.
- **N:** عيب واحد بالضبط، في سطر مضاف.
- **seeds:** نفس الـ seed = نفس المخرجات في كل مرحلة بدون Ollama.
- **atomic write/resume.**
- **simulation:** بيانات اصطناعية بـ E معروف، يتأكد إن `09_analyze.py` بيسترجعه.

---

## 19. قوائم الإنجاز / Definition of Done

### Phase 0 (إعداد)
- [ ] `ENVIRONMENT.md` مكتمل (GPU، VRAM، إصدار Ollama، digests، Modelfiles).
- [ ] `DATASET_SCHEMA.md` و`schema_map.yaml` مكتملين.
- [ ] قرار الحالة (أ) أو (ب) (6.2).
- [ ] ترخيص SWR-Bench والـ repos متراجع.
- [ ] `PREREG.md` مكتوب ومجمّد.

### Phase 1 (الأدوات)
- [ ] كل الاختبارات (18.1) ناجحة.
- [ ] `04`/`05`: نجاح V1/V2 ≥ 90% على عينة تجريبية.

### Phase 2 (Pilot)
- [ ] البوابات G1–G6 مسجلة بالأرقام.
- [ ] القرار GO/ADJUST/STOP مكتوب.

### Phase 3 (التشغيل الكامل)
- [ ] `MANIFEST.json` مجمّد.
- [ ] كل الـ jobs لها ناتج صالح أو سبب مسجل.
- [ ] بوابة الجودة (القسم 12، البند 6) ناجحة.

### Phase 4 (التحليل والكتابة)
- [ ] كل جداول ورسوم 13.9 متولدة بسكريبت.
- [ ] التدقيق اليدوي مكتمل.
- [ ] التحليلات الاستكشافية معلَّمة.
- [ ] `DEVIATIONS.md` مراجَع.
- [ ] الحزمة (17) مكتملة.

---

## 20. مخطط الورقة / Paper Outline

1. **Title:** (مبدئي) *Is It the Refactoring or Is It Noise? Separating Transformation Sensitivity from Run-to-Run Variance in LLM Pull-Request Review*.
2. **Abstract.**
3. **Introduction:** المشكلة، الفجوة بحدودها، الإسهامات (تدريجية).
4. **Related Work:** المراجع في القسم 21.
5. **Method:** القسم 3–10 بصياغة أكاديمية.
6. **Results:** الجداول/الرسوم 13.9.
7. **Discussion:** التفسير حسب مصفوفة القسم 15.
8. **Threats to Validity:** القسم 16.
9. **Conclusion.**
10. **Data/Code Availability.**
11. **AI Disclosure:** إقرار استخدام أدوات الـ AI بنفس صيغة الناشر، بالأدوات والإصدارات والأغراض الفعلية.

**اختيار المجلة:** بعد النتايج، حسب (أ) وضوح الأثر، (ب) قوة التصميم، (ج) نطاق المجلة. **مفيش ضمان قبول**، وأي مجلة ذات مستوى عالي في هندسة البرمجيات بتتطلب إسهاماً أقوى من مجرد قياس تدريجي.

---

## 21. الأدبيات القريبة (نقطة بداية للقراءة الكاملة قبل أي اقتباس)

> دي مراجع ظهرت في البحث. **ماقريتهاش كاملة**. اقراها وتأكد قبل ما تستشهد بها.

| الموضوع | العمل | ملاحظة |
|---|---|---|
| Benchmark مراجعة PR، يشمل Clean-PRs وتحليل FP | SWR-Bench (arXiv:2509.01494) | يذكر "over-sensitivity to modification" كسبب لجزء من الـ FP |
| Determinism في مراجعة الكود | Klishevich et al. (arXiv:2502.20747) | تباين حتى عند temperature صفر |
| تحويلات semantics-preserving وfault localization | ICST 2026 (arXiv:2504.04372) | أثر كبير على الدقة |
| Metamorphic testing وذاكرة النماذج في APR | arXiv:2604.21579 | فحص الذاكرة في إصلاح البرامج بتحويلات metamorphic (اقرأ الورقة لتفاصيل الإعداد) |
| Test generation تحت software evolution | arXiv:2603.23443 | استجابة لحجم التغيير الشكلي |
| Overcorrection في حكم مراجعي الكود | arXiv:2603.00539 | FPR/FNR لمراجعين LLM |
| مراجعة منهجية لـ MT في النماذج الكودية | arXiv:2507.22610 | 45 دراسة أولية |
| Self-variance baseline | أداة practitioner على GitHub (Metamorph) | **ليست ورقة محكّمة**، لكنها توضح إن فصل الـ noise فكرة معروفة |

**الخلاصة عن الجِدّة:** ماقدرتش ألاقي دراسة بنفس التركيبة بالظبط (تحويلات على Clean-PRs + verdict المراجعة + فصل الـ noise floor + نماذج محلية)، **لكن البحث محدود** والمنهجية نفسها مش جديدة. الإسهام تطبيقي/تدريجي.

---

## 22. أخلاقيات وإفصاحات
- الالتزام بتراخيص البيانات والـ repos.
- لا تنشر بيانات شخصية (أسماء المطورين في الـ diffs غير مطلوبة، ولو ظهرت في عينات الورقة تتشال).
- إقرار الـ AI في الورقة: اذكر الأدوات الفعلية والإصدارات والغرض، وراجع كل محتوى مولّد بنفسك.
- لا تقدّم نفس الورقة لأكتر من مجلة في نفس الوقت.

---

## 23. بنود تتملى في Phase 0 / Open Items

| البند | القيمة (تتملى) | مصدرها |
|---|---|---|
| نوع وذاكرة الـ GPU (VRAM أم unified) | | `nvidia-smi` |
| إصدار Ollama | | `ollama --version` |
| digests و quantization للنماذج الثلاثة | | `ollama show` |
| دعم `format` بـ JSON schema و`think` في إصدارك | | تجربة في الـ pilot |
| أسماء حقول SWR-Bench الفعلية | | `01_inspect_dataset.py` |
| الحالة (أ) أم (ب) للـ repos | | فحص الـ dataset |
| ترخيص SWR-Bench | | صفحة الـ dataset |
| إصدار Python والحزم | | `pip freeze` |
| مساحة القرص للـ repos | | فحص |

---

## 24. افتراضات ما قدرتش أتحقق منها
- أسماء حقول SWR-Bench وبنيته الداخلية (اعتمدت على وصفك).
- دعم إصدار Ollama بتاعك لـ `format` بـ JSON schema، وحقل `think`، وسلوك الـ determinism بالظبط على GPU بتاعك.
- ترخيص SWR-Bench وإمكانية نشر أي جزء منه.
- معنى `change_introduced=True` بالظبط (عيب مؤكد أم PR تلقى تعليقات).
- كل العتبات الرقمية في الخطة (90% و98% و5% و60% و70%...) **اقتراحات مني** مش معايير منشورة. عدّلها في PREREG قبل التجميد لو عندك سبب.
- قدرة بناء بيئات sklearn وsympy لتشغيل V4 على جهازك.

---

## Appendix A — قالب PREREG.md
```
# PREREG — (يتسجل git SHA وقت التجميد)
1. الأسئلة والفرضيات: (نسخ من القسم 2)
2. التصميم: النماذج، الشروط، τ، K، seeds
3. العينة: معايير الأهلية، N، طريقة الاختيار، seed
4. التحويلات: القواعد، قيود الأمان، شروط الاستبعاد
5. المقياس الأساسي y والتعريفات البديلة
6. التحليل: النماذج الإحصائية، SESOI، التصحيح، تحليلات الحساسية
7. البوابات والعتبات (G1–G6) والتعديلات المسموحة (11.4)
8. قواعد الاستبعاد وتعامل الـ missing
9. ما هو confirmatory وما هو exploratory
10. التوقيع/الـ git SHA الذي يتجمد عنده الـ PREREG
```

## Appendix B — قالب سطر في DEVIATIONS.md
```
- id: D-001
  what_changed: ...
  why: ... (سبب فني؛ مش حجم الأثر)
  affected_sections: ...
  decided_before_seeing_effect_sizes: yes/no
  gate_rerun_required: yes/no
```

## Appendix C — صيغ إحصائية (مرجع سريع)
```
y_{p,c,m,t,k}  in {0,1}
B_{p,m,t}   = mean_{k<k'} 1[ y(orig,k) != y(orig,k') ]
X_{p,c,m,t} = mean_{k,k'} 1[ y(orig,k) != y(c,k') ]
E_{p,c,m,t} = X - B
Estimand_{c,m,t} = mean_p E_{p,c,m,t}      # cluster bootstrap over PRs
GEE: y ~ C(condition) + log(prompt_eval_count), groups = pr_id, exchangeable
Dose: flip ~ log1p(delta_diff_tokens) + log(prompt_eval_count), groups = pr_id
```
