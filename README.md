# SynthID Remover

নিজের বানানো ছবি থেকে AI metadata / C2PA মুছুন, আর অদৃশ্য SynthID সিগন্যাল দুর্বল করার পরীক্ষা করুন।

সব প্রসেসিং ব্রাউজারেই হয় — ছবি কোনো সার্ভারে আপলোড হয় না।

## ওয়েব অ্যাপ

**লাইভ লিংক: https://fahim23221.github.io/SynthID-Remover/**

`index.html` ব্রাউজারে খুললেই চলে (ফোন/PC, অফলাইনেও)।

### মোড

- **Clean** — EXIF / XMP / C2PA Content Credentials মোছে (নিশ্চিত), পিক্সেল অপরিবর্তিত।
- **Light** — metadata + হালকা resample/recompress (পরীক্ষামূলক)।
- **Deep** — metadata + 8×8 DCT frequency disruption + হালকা noise, শক্তি ১–১০ (পরীক্ষামূলক)।

প্রতিটা ছবিতে আগে/পরে মার্কার রিপোর্ট, ফাইল কাঠামো, PSNR quality মাপ ও তুলনা স্লাইডার পাওয়া যায়। Gemini sparkle (নিচের ডান কোণ) মোছার পরীক্ষামূলক অপশনও আছে। আউটপুট: JPG / PNG / WebP, একসাথে অনেক ছবি।

## CLI সংস্করণ

`cli/synthid_remover.py` — Python (Pillow + NumPy) কমান্ড-লাইন সংস্করণ:

```bash
pip install pillow numpy
python3 cli/synthid_remover.py identify ছবি.png
python3 cli/synthid_remover.py clean ছবি.png --mode deep
python3 cli/synthid_remover.py batch ফোল্ডার --mode light
```

## সীমাবদ্ধতা (সত্যি কথা)

- **Metadata / C2PA মোছা নিশ্চিত** — ফাইল পিক্সেল থেকে নতুন করে বানানো হয়।
- **অদৃশ্য SynthID মোছার গ্যারান্টি নেই।** ওটা metadata নয়, পিক্সেলের ভিতরে লুকানো সিগন্যাল — crop/filter/compression সহ্য করার জন্যই বানানো। Light/Deep সেটা দুর্বল করার পরীক্ষামূলক চেষ্টা; প্রতিটা ফাইল Google-এর অফিসিয়াল SynthID Detector-এ যাচাই করুন।
- মার্কার-স্ক্যান শুধু metadata দেখে; "মার্কার নেই" মানে অদৃশ্য SynthID নেই — এমন নয়।
- Sparkle মোছা জটিল ব্যাকগ্রাউন্ডে ছাপ রাখতে পারে।

## দায়িত্বশীল ব্যবহার

এই টুল নিজের বানানো / নিজের মালিকানার কনটেন্টের জন্য। কিছু দেশে ও প্ল্যাটফর্মে AI লেবেল সরানোতে বিধিনিষেধ আছে — প্রযোজ্য নিয়ম দেখে নিন। AI কনটেন্টকে মানুষের তৈরি বলে চালানোর জন্য ব্যবহার করবেন না।
