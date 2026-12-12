# نواة ناسخ الموحدة

نواة محلية خفيفة بلا إنترنت وبلا اعتماديات خارجية. تستقبل النص الملصوق وملفات TXT وMarkdown وHTML وDOCX الواضحة، وتحفظها داخل تصنيفات مسبقة، ثم تبحث فيها عبر SQLite FTS5.

لا تدعم النواة PDF المصور أو OCR أو النماذج الدلالية الثقيلة. تطبيق Android يستخدم هذا المجلد نفسه مباشرة عبر Chaquopy؛ لا توجد نسخة Python ثانية داخل التطبيق.

## تشغيل CLI

```bash
python3 cli.py folder "سوابق مدنية"
python3 cli.py paste 1 "النص القانوني هنا"
python3 cli.py add 1 /path/to/note.txt
python3 cli.py search "العقد"
```
