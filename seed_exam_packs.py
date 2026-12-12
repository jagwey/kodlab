#!/usr/bin/env python3
"""Seeds the 40 built-in Python exam questions (12 MCQ + 28 coding) into /packs/*.json and verifies solutions."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PACKS_DIR = BASE_DIR / "packs"


def build_packs() -> list[dict]:
    pack0 = {
        "id": "builtin_00_hizli_quiz",
        "title": "Hızlı Quiz: Python Sınav Tuzakları (Çoktan Seçmeli)",
        "description": "12 şıklı hızlı tarama: operatör önceliği, tek elemanlı demet, elif tuzağı, random gölgeleme, break/breakpoint, sözlük ve kapsam tuzakları.",
        "builtin": True,
        "order": 0,
        "exam_minutes": 15,
        "provider": "builtin",
        "question_mode": "mcq",
        "questions": [
            {
                "id": "a0_q1",
                "type": "mcq",
                "title": "Soru 1: Operatör Önceliği ve Bölme Tipleri",
                "topic": "Operatörler & Öncelik",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "a = 2 + 3 * 2 ** 2\n"
                    "b = 10 / 2\n"
                    "c = 10 // 3\n"
                    "print(a, type(b).__name__, c)"
                ),
                "options": [
                    "20 int 3",
                    "14 float 3",
                    "14 int 3",
                    "100 float 3.33",
                ],
                "correct_index": 1,
                "explanation": (
                    "Öncelik sırası `**` -> `*` -> `+` olduğundan `2 + 3 * 4 = 14` hesaplanır. "
                    "Python'da `/` bölmesi tam bölünse bile her zaman `float` (`5.0`) döndürür; "
                    "`//` ise tam sayı bölmesi yapar (`10 // 3 == 3`)."
                ),
                "hint": "Üs alma (`**`) çarpma ve toplamadan önce çalışır; `/` bölmesinin dönüş tipini unutma.",
            },
            {
                "id": "a0_q2",
                "type": "mcq",
                "title": "Soru 2: String Değişmezliği (Immutability)",
                "topic": "String İşlemleri",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ne olur?",
                "code_snippet": (
                    'metin = "python"\n'
                    'metin[0] = "S"\n'
                    "print(metin)"
                ),
                "options": [
                    "Sython yazdırır",
                    "SyntaxError hatası verir",
                    "TypeError hatası verir",
                    "IndexError hatası verir",
                ],
                "correct_index": 2,
                "explanation": (
                    "Python'da string'ler değiştirilemez (immutable) yapıdadır; `metin[0] = 'S'` ataması "
                    "`TypeError` fırlatır. İlk harfi değiştirmek için `'S' + metin[1:]` gibi yeni bir string üretilmelidir."
                ),
                "hint": "Python'da `str` nesnesinin tek bir karakteri indeks atamasıyla yerinde değiştirilebilir mi?",
            },
            {
                "id": "a0_q3",
                "type": "mcq",
                "title": "Soru 3: list.sort() vs sorted() Tuzağı",
                "topic": "Listeler",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "sayilar = [4, 1, 3]\n"
                    "a = sayilar.sort()\n"
                    "b = sorted([4, 1, 3])\n"
                    "print(a, b)"
                ),
                "options": [
                    "None [1, 3, 4]",
                    "[1, 3, 4] [1, 3, 4]",
                    "[1, 3, 4] None",
                    "[4, 1, 3] [1, 3, 4]",
                ],
                "correct_index": 0,
                "explanation": (
                    "`list.sort()` listeyi yerinde (in-place) sıralar ve daima `None` döndürür (`a = None`). "
                    "`sorted(...)` ise orijinal listeyi değiştirmeden sıralı yeni bir liste döndürür (`b = [1, 3, 4]`)."
                ),
                "hint": "Listeyi yerinde değiştiren metodun dönüş değeri nedir?",
            },
            {
                "id": "a0_q4",
                "type": "mcq",
                "title": "Soru 4: random.choices() ve random.sample()",
                "topic": "random Modülü",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "import random\n"
                    "random.seed(1)\n"
                    "x = random.choices([10, 20, 30], k=1)\n"
                    "y = random.sample([10, 20, 30], k=2)\n"
                    "print(type(x).__name__, len(set(y)))"
                ),
                "options": [
                    "int 2",
                    "tuple 2",
                    "list 1",
                    "list 2",
                ],
                "correct_index": 3,
                "explanation": (
                    "`random.choices(..., k=1)` her zaman `list` döndürür (tek eleman için `random.choice` kullanılır). "
                    "`random.sample(..., k=2)` tekrarsız seçim yaptığı için `len(set(y))` kesinlikle `2` olur. "
                    "(Not: Değişken veya dosya adını `random` yaparsan modülü gölgeler ve `AttributeError` alırsın.)"
                ),
                "hint": "`choices` (`k=1` olsa bile) hangi tipte değer döndürür? `sample` aynı elemanı tekrar seçebilir mi?",
            },
            {
                "id": "a0_q5",
                "type": "mcq",
                "title": "Soru 5: Tek Elemanlı Demet (Tuple) Tuzağı",
                "topic": "Demetler (Tuples)",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "a = (5)\n"
                    "b = (5,)\n"
                    "print(type(a).__name__, type(b).__name__)"
                ),
                "options": [
                    "tuple tuple",
                    "int tuple",
                    "int int",
                    "SyntaxError hatası verir",
                ],
                "correct_index": 1,
                "explanation": (
                    "Parantez tek başına gruplama operatörüdür; `(5)` yalnızca `int` tipinde `5` sayısıdır. "
                    "Tek elemanlı `tuple` tanımlamak için sonda virgül zorunludur: `(5,)`."
                ),
                "hint": "Python'da tek elemanlı demeti belirleyen işaret parantez mi yoksa virgül mü?",
            },
            {
                "id": "a0_q6",
                "type": "mcq",
                "title": "Soru 6: Sözlük .get() vs .setdefault() Farkı",
                "topic": "Sözlükler (Dict)",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    'd = {"a": 1}\n'
                    'x = d.get("b", 0)\n'
                    'y = d.setdefault("c", 9)\n'
                    'print(x, y, "b" in d, "c" in d)'
                ),
                "options": [
                    "0 9 True True",
                    "None 9 False True",
                    "0 9 False True",
                    "KeyError hatası verir",
                ],
                "correct_index": 2,
                "explanation": (
                    "`d['b']` olmayan anahtarda `KeyError` verir. `d.get('b', 0)` hata vermeden `0` döndürür "
                    "ama `'b'` anahtarını sözlüğe eklemez (`'b' in d == False`). "
                    "`d.setdefault('c', 9)` ise anahtar yoksa sözlüğe ekleyip `9` döndürür (`'c' in d == True`)."
                ),
                "hint": "İki metoddan hangisi sözlüğü değiştirmez, hangisi eksik anahtarı sözlüğe yazar?",
            },
            {
                "id": "a0_q7",
                "type": "mcq",
                "title": "Soru 7: Küme (Set) Kesişim, Fark ve Tekrarsızlık",
                "topic": "Kümeler (Sets)",
                "difficulty": "kolay",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "A = set([1, 2, 2, 3])\n"
                    "B = {2, 3, 4}\n"
                    "print(len(A), sorted(A & B), sorted(B - A))"
                ),
                "options": [
                    "4 [2, 3] [1]",
                    "3 [2, 3] [1]",
                    "3 [1, 2, 3, 4] [4]",
                    "3 [2, 3] [4]",
                ],
                "correct_index": 3,
                "explanation": (
                    "`set([1, 2, 2, 3])` tekrarlı `2` değerini tekilleştirip `{1, 2, 3}` yapar (`len(A) == 3`). "
                    "`A & B` kesişimi (`{2, 3}`), `B - A` ise B'de olup A'da olmayan fark kümesini (`{4}`) verir."
                ),
                "hint": "Kümeler tekrar eden elemanları temizler; `B - A` farkında hangi kümenin elemanları kalır?",
            },
            {
                "id": "a0_q8",
                "type": "mcq",
                "title": "Soru 8: Ardışık if vs if-elif-else Tuzağı",
                "topic": "Koşullar (if-elif-else)",
                "difficulty": "orta",
                "points": 8,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "puan = 92\n"
                    'sonuc = ""\n'
                    "if puan >= 85:\n"
                    '    sonuc += "A"\n'
                    "if puan >= 70:\n"
                    '    sonuc += "B"\n'
                    "else:\n"
                    '    sonuc += "C"\n'
                    "print(sonuc)"
                ),
                "options": [
                    "AB",
                    "A",
                    "ABC",
                    "B",
                ],
                "correct_index": 0,
                "explanation": (
                    "İkinci kontrol `elif` yerine ayrı bir `if` olduğu için hem `92 >= 85` (`'A'`) hem de "
                    "`92 >= 70` (`'B'`) blokları çalışır ve sonuç `'AB'` olur. Tek dal seçilmek isteniyorsa `elif` kullanılmalıdır."
                ),
                "hint": "İkinci koşulun `elif` değil, bağımsız bir `if` olduğuna dikkat et.",
            },
            {
                "id": "a0_q9",
                "type": "mcq",
                "title": "Soru 9: Döngülerde continue ve break Akışı",
                "topic": "Döngüler & break/continue",
                "difficulty": "orta",
                "points": 9,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "toplam = 0\n"
                    "for i in range(1, 6):\n"
                    "    if i == 2:\n"
                    "        continue\n"
                    "    if i == 4:\n"
                    "        break\n"
                    "    toplam += i\n"
                    "print(toplam)"
                ),
                "options": [
                    "10",
                    "8",
                    "4",
                    "13",
                ],
                "correct_index": 2,
                "explanation": (
                    "`i=1` toplama eklenir (`1`), `i=2` `continue` ile atlanır, `i=3` eklenir (`4`), "
                    "`i=4` olunca `break` döngüyü tamamen bitirir (`i=5` çalışmaz). "
                    "(Not: Döngüden çıkmak için `breakpoint` değil `break` kullanılır; `breakpoint()` hata ayıklayıcıyı açar.)"
                ),
                "hint": "`continue` yalnızca mevcut adımı atlar; `break` döngüyü tamamen durdurur.",
            },
            {
                "id": "a0_q10",
                "type": "mcq",
                "title": "Soru 10: global Değişken ve UnboundLocalError Kapsam Tuzağı",
                "topic": "Fonksiyonlar & Kapsam",
                "difficulty": "orta",
                "points": 9,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ne olur?",
                "code_snippet": (
                    "sayac = 10\n\n"
                    "def artir():\n"
                    "    sayac = sayac + 1\n"
                    "    return sayac\n\n"
                    "print(artir())"
                ),
                "options": [
                    "11 yazdırır",
                    "UnboundLocalError hatası verir",
                    "10 yazdırır",
                    "NameError hatası verir",
                ],
                "correct_index": 1,
                "explanation": (
                    "Fonksiyon gövdesinde `sayac = ...` ataması bulunduğu için Python `sayac`'ı yerel (local) değişken "
                    "sayar; sağ tarafta değeri okunurken henüz tanımlı olmadığından `UnboundLocalError` verir. "
                    "Dıştaki değişkeni değiştirmek için ilk satıra `global sayac` yazılmalıdır."
                ),
                "hint": "Bir fonksiyonun içinde atama yapılan bir değişken Python tarafından hangi kapsamda değerlendirilir?",
            },
            {
                "id": "a0_q11",
                "type": "mcq",
                "title": "Soru 11: range() Adımı ve Dilimleme (Slicing)",
                "topic": "range & Dilimleme",
                "difficulty": "orta",
                "points": 9,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "sayilar = list(range(2, 10, 2))\n"
                    'print(sayilar[1:3], "KOD"[::-1])'
                ),
                "options": [
                    "[4, 6] DOK",
                    "[2, 4, 6] DOK",
                    "[4, 6, 8] DOK",
                    "[4, 6] KOD",
                ],
                "correct_index": 0,
                "explanation": (
                    "`range(2, 10, 2)` üst sınır 10 hariç `[2, 4, 6, 8]` listesini üretir. "
                    "`sayilar[1:3]` bitiş indeksi 3 hariç 1. ve 2. elemanları alır (`[4, 6]`). "
                    "`\"KOD\"[::-1]` ise `-1` adımıyla metni ters çevirerek `DOK` üretir."
                ),
                "hint": "Hem `range(start, stop, step)` hem de dilimleme `[bas:bit]` üst sınırı hariç tutar.",
            },
            {
                "id": "a0_q12",
                "type": "mcq",
                "title": "Soru 12: divmod(), *args / **kwargs Tipleri ve lambda",
                "topic": "Fonksiyonlar, *args & lambda",
                "difficulty": "orta",
                "points": 9,
                "prompt": "Yukarıdaki Python kodu çalıştırıldığında ekrana ne yazdırılır?",
                "code_snippet": (
                    "def incele(*args, **kwargs):\n"
                    "    return (type(args).__name__, type(kwargs).__name__)\n\n"
                    "f = lambda x, y: divmod(x, y)\n"
                    "print(f(17, 5), incele(1, 2, a=3))"
                ),
                "options": [
                    "(3, 2) ('list', 'dict')",
                    "(3.4, 2) ('tuple', 'dict')",
                    "(2, 3) ('list', 'set')",
                    "(3, 2) ('tuple', 'dict')",
                ],
                "correct_index": 3,
                "explanation": (
                    "`divmod(17, 5)` tam bölüm `3` ve kalan `2` ile `(3, 2)` demetini döndürür. "
                    "Fonksiyonlarda `*args` pozisyonel argümanları `tuple`, `**kwargs` ise anahtarlı argümanları `dict` olarak toplar."
                ),
                "hint": "`divmod(a, b)` ne döndürür? `*args` ve `**kwargs` parametrelerinin Python tipleri nelerdir?",
            },
        ],
    }

    pack1 = {
        "id": "builtin_01_temeller",
        "title": "Aşama 1: Temeller, String & Veri Yapıları",
        "description": "Bölüm 1–13: Operatörler, bileşik atama, geometri, string metodları, listeler, random, demetler, sözlükler ve kümeler.",
        "builtin": True,
        "order": 1,
        "exam_minutes": 40,
        "provider": "builtin",
        "question_mode": "code",
        "questions": [
            {
                "id": "a1_q1_denklem",
                "title": "Soru 1: Matematiksel Denklem ve Yuvarlama",
                "topic": "Operatörler & Öncelik",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "Verilen `x` değeri için aşağıdaki matematiksel denklemi hesapla ve sonucu "
                    "`round(sonuc, 3)` ile 3 ondalık basamağa yuvarlayarak döndür.\n\n"
                    "Formül: ((2 - 3*x) / 5) + ((5 * (3*(x**2) - 4)) / (2*x - 4))"
                ),
                "traps": [
                    "Bölme ve çarpma önceliklerini parantez ile garantiye al.",
                    "Üs alma `*2` değil `**2` operatörüdür."
                ],
                "examples": "denklem_hesapla(5) -> 56.567\ndenklem_hesapla(1) -> 2.3",
                "starter_code": "def denklem_hesapla(x):\n    # Sonucu hesaplayıp round(sonuc, 3) döndür\n    pass\n",
                "solution_code": (
                    "def denklem_hesapla(x):\n"
                    "    sonuc = ((2 - 3 * x) / 5) + ((5 * (3 * (x ** 2) - 4)) / (2 * x - 4))\n"
                    "    return round(sonuc, 3)\n"
                ),
                "hint": "((2 - 3*x) / 5) + ((5 * (3*(x**2) - 4)) / (2*x - 4)) ifadesini hesaplayıp round(sonuc, 3) döndür.",
                "tests": [
                    {"name": "None kontrolü & x=5", "code": "res = denklem_hesapla(5)\nassert res is not None, 'Fonksiyon None döndürdü'\nassert res == 56.567, f'x=5 için beklenen 56.567, gelen: {res}'"},
                    {"name": "x=1 negatif payda durumu", "code": "res = denklem_hesapla(1)\nassert res == 2.3, f'x=1 için beklenen 2.3, gelen: {res}'"},
                    {"name": "x=0 başlangıç noktası", "code": "res = denklem_hesapla(0)\nassert res == 5.4, f'x=0 için beklenen 5.4, gelen: {res}'"}
                ]
            },
            {
                "id": "a1_q2_bilesik",
                "title": "Soru 2: Bileşik Atama & Tip Dönüşümü",
                "topic": "Bileşik Atama & Casting",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "Parametre `s` üzerine sırasıyla `s *= 2`, `s += 4`, `s /= 5` işlemlerini uygula.\n"
                    "Ardından `(s, str(int(s)) * 2)` şeklinde 2 elemanlı demet (tuple) döndür."
                ),
                "traps": [
                    "Python'da `/` bölmesi her zaman `float` döndürür.",
                    "`str(2) * 2` metni yan yana iki kez yazar: `'22'`."
                ],
                "examples": "bilesik_islem(3) -> (2.0, '22')\nbilesik_islem(8) -> (4.0, '44')",
                "starter_code": "def bilesik_islem(s):\n    # s *= 2, s += 4, s /= 5 uygula ve (s, str(int(s)) * 2) döndür\n    pass\n",
                "solution_code": (
                    "def bilesik_islem(s):\n"
                    "    s *= 2\n"
                    "    s += 4\n"
                    "    s /= 5\n"
                    "    return (s, str(int(s)) * 2)\n"
                ),
                "hint": "s *= 2; s += 4; s /= 5 sonrasında int(s) ile ondalığı atıp str(...) * 2 ile tekrarla.",
                "tests": [
                    {"name": "s=3 testi", "code": "res = bilesik_islem(3)\nassert res == (2.0, '22'), f'Beklenen (2.0, \"22\"), gelen: {res}'"},
                    {"name": "s=8 testi", "code": "res = bilesik_islem(8)\nassert res == (4.0, '44'), f'Beklenen (4.0, \"44\"), gelen: {res}'"}
                ]
            },
            {
                "id": "a1_q3_kosegen",
                "title": "Soru 3: İki Nokta Uzaklık & Köşegenden Kare Alanı",
                "topic": "Geometri Formülleri",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "`(x1, y1)` ve `(x2, y2)` noktaları arasındaki Öklid uzaklığı `d`'yi bir karenin köşegeni kabul et.\n"
                    "Karenin köşegeninden alanını (`(d / (2**0.5)) ** 2`) hesapla ve `(round(d, 2), round(alan, 2))` demetini döndür."
                ),
                "traps": [
                    "Ders notlarındaki `*2` yazım hatasına düşme — üs alma `**2` olmalı!",
                    "Karekök için `** 0.5` veya `math.sqrt` kullanabilirsin."
                ],
                "examples": "kare_kosegen_alan(0, 0, 3, 4) -> (5.0, 12.5)\nkare_kosegen_alan(1, 2, 4, 6) -> (5.0, 12.5)",
                "starter_code": "def kare_kosegen_alan(x1, y1, x2, y2):\n    # (round(d, 2), round(alan, 2)) döndür\n    pass\n",
                "solution_code": (
                    "def kare_kosegen_alan(x1, y1, x2, y2):\n"
                    "    d = (((x2 - x1) ** 2) + ((y2 - y1) ** 2)) ** 0.5\n"
                    "    alan = (d / (2 ** 0.5)) ** 2\n"
                    "    return (round(d, 2), round(alan, 2))\n"
                ),
                "hint": "d = ((x2 - x1)**2 + (y2 - y1)**2)**0.5 ve alan = (d / (2**0.5))**2.",
                "tests": [
                    {"name": "(0,0) - (3,4) üçgeni", "code": "assert kare_kosegen_alan(0, 0, 3, 4) == (5.0, 12.5)"},
                    {"name": "(1,2) - (4,6) kaydırılmış", "code": "assert kare_kosegen_alan(1, 2, 4, 6) == (5.0, 12.5)"},
                    {"name": "(0,0) - (1,1) birim kare", "code": "assert kare_kosegen_alan(0, 0, 1, 1) == (1.41, 1.0)"}
                ]
            },
            {
                "id": "a1_q4_string",
                "title": "Soru 4: String strip, Slicing & Tersten Büyütme",
                "topic": "String İşlemleri",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "1) `metin` başındaki ve sonundaki boşlukları temizle (`strip()`).\n"
                    "2) Temiz metnin ilk harfini `'S'` ile değiştir (`'S' + temiz[1:]`).\n"
                    "3) Temiz metni (orijinal ilk harfiyle!) tersten yazıp tamamen BÜYÜK harfe çevir.\n"
                    "4) `(degismis, ters_buyuk)` demetini döndür."
                ),
                "traps": [
                    "Python stringleri immutable'dır; `temiz[0] = 'S'` TypeError verir!",
                    "Tersten yazma için `temiz[::-1]` kullan."
                ],
                "examples": "string_operasyon('   python   ') -> ('Sython', 'NOHTYP')\nstring_operasyon('  kültür ') -> ('Sültür', 'RÜTLÜK')",
                "starter_code": "def string_operasyon(metin):\n    # (degismis, ters_buyuk) demetini döndür\n    pass\n",
                "solution_code": (
                    "def string_operasyon(metin):\n"
                    "    temiz = metin.strip()\n"
                    "    degismis = 'S' + temiz[1:]\n"
                    "    ters = temiz[::-1].upper()\n"
                    "    return (degismis, ters)\n"
                ),
                "hint": "temiz = metin.strip(); degismis = 'S' + temiz[1:]; ters = temiz[::-1].upper()",
                "tests": [
                    {"name": "python kelimesi", "code": "assert string_operasyon('   python   ') == ('Sython', 'NOHTYP')"},
                    {"name": "Türkçe karakter kültür", "code": "assert string_operasyon('  kültür ') == ('Sültür', 'RÜTLÜK')"}
                ]
            },
            {
                "id": "a1_q5_tarih",
                "title": "Soru 5: split('/') ile Tarih Parçalama",
                "topic": "String split & f-string",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "`'GG/AA/YYYY'` biçimindeki tarih metnini `'/'` karakterinden bölüp gün, ay, yıl değişkenlerine ayır.\n"
                    "`f'Yıl: {yil} | Ay: {ay} | Gün: {gun}'` biçiminde döndür."
                ),
                "traps": [
                    "Sıra ve boşluklara birebir uy: `Yıl: ... | Ay: ... | Gün: ...`.",
                    "Başında sıfır olan ayları (`'05'`) int'e çevirirsen `'5'` olur — string olarak bırak."
                ],
                "examples": "tarih_bicimle('26/11/2007') -> 'Yıl: 2007 | Ay: 11 | Gün: 26'",
                "starter_code": "def tarih_bicimle(tarih):\n    # 'Yıl: YYYY | Ay: AA | Gün: GG' döndür\n    pass\n",
                "solution_code": (
                    "def tarih_bicimle(tarih):\n"
                    "    gun, ay, yil = tarih.split('/')\n"
                    "    return f'Yıl: {yil} | Ay: {ay} | Gün: {gun}'\n"
                ),
                "hint": "gun, ay, yil = tarih.split('/') sonrası f-string ile formatla.",
                "tests": [
                    {"name": "26/11/2007 formatı", "code": "assert tarih_bicimle('26/11/2007') == 'Yıl: 2007 | Ay: 11 | Gün: 26'"},
                    {"name": "Sıfırlı gün/ay korunumu", "code": "assert tarih_bicimle('01/05/2026') == 'Yıl: 2026 | Ay: 05 | Gün: 01'"}
                ]
            },
            {
                "id": "a1_q6_liste",
                "title": "Soru 6: Liste sort, pop, del & reverse",
                "topic": "Listeler",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "Gelen `sayilar` listesinin orijinalini bozmadan kopyasını al:\n"
                    "1) Küçükten büyüğe sırala (`sort()`)\n"
                    "2) En büyük elemanı çıkar (`pop()`)\n"
                    "3) En küçük elemanı sil (`del yeni[0]`)\n"
                    "4) Listeyi ters çevir (`reverse()`) ve döndür."
                ),
                "traps": [
                    "`yeni = sayilar` referans kopyalar ve orijinal listeyi bozar! `sayilar.copy()` kullan.",
                    "`sort()` ve `reverse()` yerinde (in-place) çalışır, `None` döndürür."
                ],
                "examples": "liste_islem([5, 3, 7, 1, 9]) -> [7, 5, 3]",
                "starter_code": "def liste_islem(sayilar):\n    # Orijinali bozmadan kopya üzerinde sırala, en büyük/küçüğü at, ters çevir\n    pass\n",
                "solution_code": (
                    "def liste_islem(sayilar):\n"
                    "    yeni = sayilar.copy()\n"
                    "    yeni.sort()\n"
                    "    yeni.pop()\n"
                    "    del yeni[0]\n"
                    "    yeni.reverse()\n"
                    "    return yeni\n"
                ),
                "hint": "yeni = sayilar.copy(); yeni.sort(); yeni.pop(); del yeni[0]; yeni.reverse(); return yeni",
                "tests": [
                    {"name": "Orijinal liste korunumu & çıktı", "code": "orig = [5, 3, 7, 1, 9]\nres = liste_islem(orig)\nassert orig == [5, 3, 7, 1, 9], 'Orijinal listeyi değiştirdin!'\nassert res == [7, 5, 3], f'Beklenen [7, 5, 3], gelen: {res}'"},
                    {"name": "Negatif sayılarla test", "code": "assert liste_islem([10, -2, 4, 0]) == [4, 0]"}
                ]
            },
            {
                "id": "a1_q7_zar",
                "title": "Soru 7: random.choices ile Zar Olasılığı",
                "topic": "random Modülü",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "`import random` zaten hazır (veya fonksiyon içinde kullanabilirsin).\n"
                    "Eğer `seed is not None` ise `random.seed(seed)` çağır.\n"
                    "`range(1, 7)` zarıyla `random.choices(zar, k=n)` kullanarak `n` atış yap.\n"
                    "`(ortalama, bes_gelme_olasiligi, toplam_atis)` 3'lü demetini döndür."
                ),
                "traps": [
                    "`seed is not None` kontrolünü unutma (`seed=0` geçerli bir seed olabilir, `if seed:` yazma!).",
                    "`random.sample` benzersiz seçer, zar atışında tekrar mümkün olduğu için `random.choices(..., k=n)` kullan."
                ],
                "examples": "zar_simulasyonu(100, seed=42) -> (3.63, 0.21, 100)",
                "starter_code": "import random\n\ndef zar_simulasyonu(n, seed=None):\n    # (ortalama, bes_gelme_olasiligi, n) demetini döndür\n    pass\n",
                "solution_code": (
                    "import random\n\n"
                    "def zar_simulasyonu(n, seed=None):\n"
                    "    if seed is not None:\n"
                    "        random.seed(seed)\n"
                    "    zar = list(range(1, 7))\n"
                    "    atislar = random.choices(zar, k=n)\n"
                    "    return (sum(atislar) / len(atislar), atislar.count(5) / len(atislar), len(atislar))\n"
                ),
                "hint": "if seed is not None: random.seed(seed); zar = list(range(1, 7)); atislar = random.choices(zar, k=n)",
                "tests": [
                    {"name": "seed=42 ile 100 atış", "code": "import random as _r\nres = zar_simulasyonu(100, seed=42)\nassert isinstance(res, tuple) and len(res) == 3\n_r.seed(42)\nexp_rolls = _r.choices(list(range(1, 7)), k=100)\nexp = (sum(exp_rolls)/100, exp_rolls.count(5)/100, 100)\nassert abs(res[0] - exp[0]) < 1e-6 and abs(res[1] - exp[1]) < 1e-6 and res[2] == 100"},
                    {"name": "seed=0 edge case", "code": "res = zar_simulasyonu(50, seed=0)\nassert res[2] == 50"}
                ]
            },
            {
                "id": "a1_q8_demet",
                "title": "Soru 8: Demet Dilimleme & Tek Elemanlı Demet",
                "topic": "Demetler (Tuples)",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "`dm` demetinden `sil_idx` indeksindeki elemanı dilimleme (slicing) ile çıkar.\n"
                    "Kalan elemanları büyükten büyüğe değil, **büyükten küçüğe** sıralı bir `tuple` yap.\n"
                    "Sonuç olarak `(sirali_demet, (en_buyuk,))` döndür (ikinci eleman tek elemanlı tuple olmalı)."
                ),
                "traps": [
                    "`sorted(...)` daima `list` döndürür; `tuple(sorted(...))` ile demete çevir.",
                    "Tek elemanlı demette virgül zorunludur: `(maks,)` — `(maks)` sadece sayıdır!"
                ],
                "examples": "demet_islem((5, 2, 8, 1, 7), 2) -> ((7, 5, 2, 1), (7,))",
                "starter_code": "def demet_islem(dm, sil_idx):\n    # (ters_sirali_demet, (en_buyuk,)) döndür\n    pass\n",
                "solution_code": (
                    "def demet_islem(dm, sil_idx):\n"
                    "    yeni = dm[:sil_idx] + dm[sil_idx + 1:]\n"
                    "    sirali = tuple(sorted(yeni, reverse=True))\n"
                    "    tek = (max(yeni),)\n"
                    "    return (sirali, tek)\n"
                ),
                "hint": "yeni = dm[:sil_idx] + dm[sil_idx+1:]; sirali = tuple(sorted(yeni, reverse=True)); tek = (max(yeni),)",
                "tests": [
                    {"name": "Çıktı ve tip doğrulaması", "code": "res = demet_islem((5, 2, 8, 1, 7), 2)\nassert isinstance(res, tuple) and len(res) == 2\nassert isinstance(res[0], tuple), 'İlk eleman tuple olmalı!'\nassert isinstance(res[1], tuple) and len(res[1]) == 1, 'İkinci eleman tek elemanlı tuple olmalı!'\nassert res == ((7, 5, 2, 1), (7,))"},
                    {"name": "İlk elemanı silme (idx=0)", "code": "assert demet_islem((9, 3, 4), 0) == ((4, 3), (4,))"}
                ]
            },
            {
                "id": "a1_q9_sozluk",
                "title": "Soru 9: Sözlük get() vs setdefault() & pop()",
                "topic": "Sözlükler (Dict)",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "Gelen `sozluk` üzerinde sırasıyla:\n"
                    "1) `get_sonuc = sozluk.get('sehir', 'Bilinmiyor')` (sözlüğe EKLEMEDEN oku)\n"
                    "2) `bolum = sozluk.setdefault('bolum', 'MBB')` (yoksa `'MBB'` olarak EKLE)\n"
                    "3) `eski_yas = sozluk.pop('yas', None)` (varsa silip değerini al)\n"
                    "4) `(get_sonuc, bolum, eski_yas, sozluk)` döndür."
                ),
                "traps": [
                    "`.get()` sözlüğü değiştirmez, `.setdefault()` anahtar yoksa sözlüğe yazar.",
                    "`.pop('yas', None)` anahtar yoksa `KeyError` atmak yerine `None` döndürür."
                ],
                "examples": "sozluk_islem({'ad': 'Jagwey', 'yas': 18}) -> ('Bilinmiyor', 'MBB', 18, {'ad': 'Jagwey', 'bolum': 'MBB'})",
                "starter_code": "def sozluk_islem(sozluk):\n    # (get_sonuc, bolum, eski_yas, sozluk) döndür\n    pass\n",
                "solution_code": (
                    "def sozluk_islem(sozluk):\n"
                    "    get_sonuc = sozluk.get('sehir', 'Bilinmiyor')\n"
                    "    bolum = sozluk.setdefault('bolum', 'MBB')\n"
                    "    eski_yas = sozluk.pop('yas', None)\n"
                    "    return (get_sonuc, bolum, eski_yas, sozluk)\n"
                ),
                "hint": "Üç metodu sırasıyla çağırıp 4'lü demet olarak döndür.",
                "tests": [
                    {"name": "Temel get/setdefault/pop", "code": "soz = {'ad': 'Jagwey', 'yas': 18}\nres = sozluk_islem(soz)\nassert res is not None and len(res) == 4\ng, b, y, son = res\nassert g == 'Bilinmiyor' and 'sehir' not in son\nassert b == 'MBB' and son.get('bolum') == 'MBB'\nassert y == 18 and 'yas' not in son"},
                    {"name": "Mevcut anahtar korunumu", "code": "soz2 = {'sehir': 'İstanbul', 'bolum': 'CENG'}\ng, b, y, son = sozluk_islem(soz2)\nassert g == 'İstanbul' and b == 'CENG' and y is None"}
                ]
            },
            {
                "id": "a1_q10_kume",
                "title": "Soru 10: Küme (Set) İşlemleri",
                "topic": "Kümeler (Sets)",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "`A = set(liste_a)` ve `B = set(liste_b)` kümelerini oluştur.\n"
                    "Aşağıdaki 5 anahtarlı sözlüğü döndür:\n"
                    "- `'birlesim'`: A ∪ B\n"
                    "- `'kesisim'`: A ∩ B\n"
                    "- `'fark_ba'`: B - A\n"
                    "- `'ayrik_mi'`: A ile B ayrık mı (`isdisjoint`)\n"
                    "- `'alt_kume_mi'`: A, B'nin alt kümesi mi (`issubset`)"
                ),
                "traps": [
                    "Dikkat: `'fark_ba'` istendi — yani `A - B` değil `B - A`!",
                    "Boş küme `{}` değildir, `set()`tir."
                ],
                "examples": "kume_analizi([1,2,3,3], [2,3,4,5]) -> {'birlesim': {1,2,3,4,5}, 'kesisim': {2,3}, 'fark_ba': {4,5}, 'ayrik_mi': False, 'alt_kume_mi': False}",
                "starter_code": "def kume_analizi(liste_a, liste_b):\n    # İstenen 5 anahtarlı sözlüğü döndür\n    pass\n",
                "solution_code": (
                    "def kume_analizi(liste_a, liste_b):\n"
                    "    a = set(liste_a)\n"
                    "    b = set(liste_b)\n"
                    "    return {\n"
                    "        'birlesim': a | b,\n"
                    "        'kesisim': a & b,\n"
                    "        'fark_ba': b - a,\n"
                    "        'ayrik_mi': a.isdisjoint(b),\n"
                    "        'alt_kume_mi': a.issubset(b),\n"
                    "    }\n"
                ),
                "hint": "A, B = set(liste_a), set(liste_b); |, &, B.difference(A), isdisjoint, issubset kullan.",
                "tests": [
                    {"name": "Kesişen iki liste", "code": "res = kume_analizi([1, 2, 3, 3], [2, 3, 4, 5])\nassert res == {'birlesim': {1, 2, 3, 4, 5}, 'kesisim': {2, 3}, 'fark_ba': {4, 5}, 'ayrik_mi': False, 'alt_kume_mi': False}"},
                    {"name": "Alt küme ve ayrık küme kontrolü", "code": "res2 = kume_analizi([2, 3], [1, 2, 3, 4])\nassert res2['alt_kume_mi'] is True and res2['ayrik_mi'] is False\nres3 = kume_analizi([1, 2], [3, 4])\nassert res3['ayrik_mi'] is True"}
                ]
            }
        ]
    }

    pack2 = {
        "id": "builtin_02_kontrol_fonksiyon",
        "title": "Aşama 2: Koşullar, Döngüler & Fonksiyonlar",
        "description": "Bölüm 14–16: if-elif-else, for/while/break, 2D matrisler, Heron, Fibonacci, divmod, lambda, *args ve **kwargs.",
        "builtin": True,
        "order": 2,
        "exam_minutes": 45,
        "provider": "builtin",
        "question_mode": "code",
        "questions": [
            {
                "id": "a2_q1_cember",
                "title": "Soru 1: İki Çember Arasındaki Konum",
                "topic": "Koşullar (if-elif-else)",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "Merkezi orijinde, yarıçapları `r1 = 2` (`r1² = 4`) ve `r2 = 5` (`r2² = 25`) olan iki çember için `(x, y)` noktasının konumunu döndür:\n"
                    "- `4 < d < 25` -> `'arasinda'`\n"
                    "- `d == 4 or d == 25` -> `'sinirda'`\n"
                    "- `d > 25` -> `'disarida'`\n"
                    "- `d < 4` -> `'iceride'`"
                ),
                "traps": [
                    "`d = x**2 + y**2` alırsan karekök hassasiyet hatalarından kurtulursun.",
                    "Sınır durumlarını (`4` ve `25`) tam eşitlikle ayırmayı unutma."
                ],
                "examples": "cember_konum(4, 2) -> 'arasinda'\ncember_konum(3, 4) -> 'sinirda'",
                "starter_code": "def cember_konum(x, y):\n    # 'arasinda', 'sinirda', 'disarida' veya 'iceride' döndür\n    pass\n",
                "solution_code": (
                    "def cember_konum(x, y):\n"
                    "    d = x ** 2 + y ** 2\n"
                    "    if 4 < d < 25:\n"
                    "        return 'arasinda'\n"
                    "    elif d == 4 or d == 25:\n"
                    "        return 'sinirda'\n"
                    "    elif d > 25:\n"
                    "        return 'disarida'\n"
                    "    else:\n"
                    "        return 'iceride'\n"
                ),
                "hint": "d = x**2 + y**2 hesapla ve if / elif / else zinciriyle 4 durumu kontrol et.",
                "tests": [
                    {"name": "Halka arası & sınır noktaları", "code": "assert cember_konum(4, 2) == 'arasinda'\nassert cember_konum(2, 0) == 'sinirda'\nassert cember_konum(3, 4) == 'sinirda'"},
                    {"name": "İçeride & dışarıda noktaları", "code": "assert cember_konum(5, 2) == 'disarida'\nassert cember_konum(1, 1) == 'iceride'"}
                ]
            },
            {
                "id": "a2_q2_hazine",
                "title": "Soru 2: 3x3 Hazine Oyunu (if-elif-else)",
                "topic": "Koşullar & Sınır Kontrolü",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "3x3 tahtada (`1..3` arası satır ve sütun) hazine `(2, 1)` konumundadır:\n"
                    "- Satır veya sütun `1..3` dışındaysa -> `'gecersiz'`\n"
                    "- `satir == 2 and sutun == 1` -> `'kazandin'`\n"
                    "- Diğer geçerli konumlar -> `'kaybettin'`"
                ),
                "traps": [
                    "Ders notlarında 2 ayrı `if` kullanıldığı için `(4, 1)` hem geçersiz hem kaybettin sayılabiliyordu — mutlaka `if / elif / else` kullan!"
                ],
                "examples": "hazine_kontrol(2, 1) -> 'kazandin'\nhazine_kontrol(4, 1) -> 'gecersiz'",
                "starter_code": "def hazine_kontrol(satir, sutun):\n    # 'gecersiz', 'kazandin' veya 'kaybettin' döndür\n    pass\n",
                "solution_code": (
                    "def hazine_kontrol(satir, sutun):\n"
                    "    if satir < 1 or satir > 3 or sutun < 1 or sutun > 3:\n"
                    "        return 'gecersiz'\n"
                    "    elif satir == 2 and sutun == 1:\n"
                    "        return 'kazandin'\n"
                    "    else:\n"
                    "        return 'kaybettin'\n"
                ),
                "hint": "İlk if ile 1..3 aralığı dışını yakala, sonra elif ile (2, 1)'i kontrol et.",
                "tests": [
                    {"name": "Kazanma & kaybetme", "code": "assert hazine_kontrol(2, 1) == 'kazandin'\nassert hazine_kontrol(1, 3) == 'kaybettin'"},
                    {"name": "Geçersiz koordinatlar", "code": "assert hazine_kontrol(4, 1) == 'gecersiz'\nassert hazine_kontrol(0, 2) == 'gecersiz'"}
                ]
            },
            {
                "id": "a2_q3_carpim",
                "title": "Soru 3: for Döngüsü ile Aralık Çarpımı",
                "topic": "for Döngüsü",
                "difficulty": "kolay",
                "points": 10,
                "prompt": "`x`'ten `y`'ye kadar (`y` HARİÇ, yani `range(x, y)`) olan tam sayıların çarpımını hesaplayıp döndür.",
                "traps": [
                    "Çarpmanın etkisiz elemanı `1`'dir (`carpim = 0` başlatma!).",
                    "`range(x, y)` son değeri (`y`) dahil etmez."
                ],
                "examples": "aralik_carpim(2, 5) -> 24  (2 * 3 * 4)\naralik_carpim(1, 6) -> 120",
                "starter_code": "def aralik_carpim(x, y):\n    # range(x, y) içindeki sayıların çarpımını döndür\n    pass\n",
                "solution_code": (
                    "def aralik_carpim(x, y):\n"
                    "    carpim = 1\n"
                    "    for i in range(x, y):\n"
                    "        carpim *= i\n"
                    "    return carpim\n"
                ),
                "hint": "carpim = 1; for i in range(x, y): carpim *= i; return carpim",
                "tests": [
                    {"name": "2..5 aralığı", "code": "assert aralik_carpim(2, 5) == 24"},
                    {"name": "1..6 aralığı", "code": "assert aralik_carpim(1, 6) == 120"}
                ]
            },
            {
                "id": "a2_q4_kare_toplam",
                "title": "Soru 4: while True + break ile Kareler Toplamı",
                "topic": "while Döngüsü & break",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "`1² + 2² + 3² + ...` toplamı `esik` değerini **geçtiği** (`toplam > esik`) anda döngüyü `break` ile durdur.\n"
                    "`(eklenen_terim_sayisi, toplam)` demetini döndür."
                ),
                "traps": [
                    "Ders notlarında yanlışlıkla `breakpoint` yazılmıştı — doğrusu `break`!",
                    "Koşul `>=` değil `>` (eşik değerini geçtiği an)."
                ],
                "examples": "kare_toplam_esik(100) -> (7, 140)  (1+4+9+16+25+36+49=140)\nkare_toplam_esik(10) -> (3, 14)",
                "starter_code": "def kare_toplam_esik(esik):\n    # (sayac, toplam) demetini döndür\n    pass\n",
                "solution_code": (
                    "def kare_toplam_esik(esik):\n"
                    "    toplam = 0\n"
                    "    sayac = 0\n"
                    "    i = 1\n"
                    "    while True:\n"
                    "        if toplam > esik:\n"
                    "            break\n"
                    "        toplam += i ** 2\n"
                    "        i += 1\n"
                    "        sayac += 1\n"
                    "    return (sayac, toplam)\n"
                ),
                "hint": "toplam = 0, sayac = 0, i = 1 başlat; toplam > esik ise break, değilse toplam += i**2, i += 1, sayac += 1.",
                "tests": [
                    {"name": "esik=100 testi", "code": "assert kare_toplam_esik(100) == (7, 140)"},
                    {"name": "esik=10 testi", "code": "assert kare_toplam_esik(10) == (3, 14)"}
                ]
            },
            {
                "id": "a2_q5_matris",
                "title": "Soru 5: 2D Matris İç İçe Döngü",
                "topic": "İç İçe Döngüler & Matris",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "Verilen 2 boyutlu `A` listesini (kare veya dikdörtgen matris olabilir) satır satır dolaşarak "
                    "1-tabanlı indislerle `'A(i,j)=değer'` biçiminde bir string listesi döndür."
                ),
                "traps": [
                    "Dikdörtgen matrislerde (`[[10, 20, 30]]`) iç döngü `len(A)` değil `len(A[i])` kullanmalı!",
                    "İndisler 0-tabanlıdır, etikette `i+1` ve `j+1` yaz."
                ],
                "examples": "matris_etiketle([[1, 2], [3, 4]]) -> ['A(1,1)=1', 'A(1,2)=2', 'A(2,1)=3', 'A(2,2)=4']",
                "starter_code": "def matris_etiketle(A):\n    # ['A(1,1)=...', ...] listesini döndür\n    pass\n",
                "solution_code": (
                    "def matris_etiketle(A):\n"
                    "    sonuc = []\n"
                    "    for i in range(len(A)):\n"
                    "        for j in range(len(A[i])):\n"
                    "            sonuc.append(f'A({i + 1},{j + 1})={A[i][j]}')\n"
                    "    return sonuc\n"
                ),
                "hint": "for i in range(len(A)): for j in range(len(A[i])): sonuc.append(f'A({i+1},{j+1})={A[i][j]}')",
                "tests": [
                    {"name": "2x2 kare matris", "code": "assert matris_etiketle([[1, 2], [3, 4]]) == ['A(1,1)=1', 'A(1,2)=2', 'A(2,1)=3', 'A(2,2)=4']"},
                    {"name": "1x3 dikdörtgen matris", "code": "assert matris_etiketle([[10, 20, 30]]) == ['A(1,1)=10', 'A(1,2)=20', 'A(1,3)=30']"}
                ]
            },
            {
                "id": "a2_q6_faktoriyel",
                "title": "Soru 6: while ile Faktöriyel",
                "topic": "while Döngüsü",
                "difficulty": "kolay",
                "points": 10,
                "prompt": "`while` döngüsü kullanarak `k!` (faktöriyel) değerini hesapla ve döndür (`0! = 1`, `1! = 1`).",
                "traps": [
                    "`k == 0` olduğunda döngüye hiç girmeden `1` döndürmelisin."
                ],
                "examples": "faktoriyel_while(5) -> 120\nfaktoriyel_while(0) -> 1",
                "starter_code": "def faktoriyel_while(k):\n    # k! değerini while ile hesaplayıp döndür\n    pass\n",
                "solution_code": (
                    "def faktoriyel_while(k):\n"
                    "    sonuc = 1\n"
                    "    while k > 1:\n"
                    "        sonuc *= k\n"
                    "        k -= 1\n"
                    "    return sonuc\n"
                ),
                "hint": "sonuc = 1; while k > 1: sonuc *= k; k -= 1; return sonuc",
                "tests": [
                    {"name": "5! = 120", "code": "assert faktoriyel_while(5) == 120"},
                    {"name": "0! = 1 ve 1! = 1", "code": "assert faktoriyel_while(0) == 1\nassert faktoriyel_while(1) == 1"}
                ]
            },
            {
                "id": "a2_q7_fibonacci",
                "title": "Soru 7: Fibonacci Dizisi (Döngü)",
                "topic": "Döngüler & Çoklu Atama",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "`f(0)=0, f(1)=1, f(2)=1, f(3)=2, f(4)=3, f(5)=5 ...` tanımına göre "
                    "`n`. Fibonacci sayısını döngü ile hesaplayıp döndür."
                ),
                "traps": [
                    "`f(0)` değeri `0` olmalıdır.",
                    "Çoklu atama `f0, f1 = f1, f0 + f1` ile geçici değişkene gerek kalmaz."
                ],
                "examples": "fibonacci(0) -> 0\nfibonacci(8) -> 21",
                "starter_code": "def fibonacci(n):\n    # n. Fibonacci sayısını döndür\n    pass\n",
                "solution_code": (
                    "def fibonacci(n):\n"
                    "    f0, f1 = 0, 1\n"
                    "    for _ in range(n):\n"
                    "        f0, f1 = f1, f0 + f1\n"
                    "    return f0\n"
                ),
                "hint": "f0, f1 = 0, 1 başlat; range(n) boyunca f0, f1 = f1, f0 + f1 güncelle ve f0 döndür.",
                "tests": [
                    {"name": "f(0)..f(8) tam dizi", "code": "beklenen = [0, 1, 1, 2, 3, 5, 8, 13, 21]\nfor idx, val in enumerate(beklenen):\n    assert fibonacci(idx) == val, f'fibonacci({idx}) için beklenen {val}'"}
                ]
            },
            {
                "id": "a2_q8_heron_daire",
                "title": "Soru 8: Heron Üçgen Alanı & Varsayılan Parametreli Daire",
                "topic": "Fonksiyonlar & math",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "1) `heron_alani(a, b, c)`: `u = (a+b+c)/2`, `alan = math.sqrt(u*(u-a)*(u-b)*(u-c))` -> `round(alan, 2)` döndür. "
                    "Geçersiz üçgende (`a <= 0` veya `b <= 0` veya `c <= 0` veya `u <= a` veya `u <= b` veya `u <= c`) `None` döndür.\n"
                    "2) `daire_alani(r, pi=math.pi)`: `round(pi * (r ** 2), 2)` döndür."
                ),
                "traps": [
                    "Geçersiz üçgende `math.sqrt` negatif sayı alırsa `ValueError` verir; önce üçgen eşitsizliğini kontrol edip `None` dön!"
                ],
                "examples": "heron_alani(3, 4, 5) -> 6.0\nheron_alani(1, 2, 10) -> None\ndaire_alani(10, pi=3) -> 300.0",
                "starter_code": "import math\n\ndef heron_alani(a, b, c):\n    # Geçersiz üçgende None, geçerlide round(alan, 2) döndür\n    pass\n\ndef daire_alani(r, pi=math.pi):\n    # round(pi * r * r, 2) döndür\n    pass\n",
                "solution_code": (
                    "import math\n\n"
                    "def heron_alani(a, b, c):\n"
                    "    u = (a + b + c) / 2\n"
                    "    if a <= 0 or b <= 0 or c <= 0 or u <= a or u <= b or u <= c:\n"
                    "        return None\n"
                    "    alan = math.sqrt(u * (u - a) * (u - b) * (u - c))\n"
                    "    return round(alan, 2)\n\n"
                    "def daire_alani(r, pi=math.pi):\n"
                    "    return round(pi * (r ** 2), 2)\n"
                ),
                "hint": "u = (a+b+c)/2; u<=a or u<=b or u<=c ise return None; aksi halde round(math.sqrt(u*(u-a)*(u-b)*(u-c)), 2).",
                "tests": [
                    {"name": "Heron geçerli ve geçersiz üçgen", "code": "assert heron_alani(3, 4, 5) == 6.0\nassert heron_alani(1, 2, 10) is None, 'Geçersiz üçgen None döndürmeli'"},
                    {"name": "Daire alanı varsayılan ve özel pi", "code": "import math\nassert daire_alani(10) == round(math.pi * 100, 2)\nassert daire_alani(10, pi=3) == 300.0"}
                ]
            },
            {
                "id": "a2_q9_divmod_lambda",
                "title": "Soru 9: Çoklu Return + divmod() ve lambda",
                "topic": "divmod & lambda",
                "difficulty": "kolay",
                "points": 10,
                "prompt": (
                    "1) `dort_islem_divmod(x, y)`: `divmod(x, y)` kullanarak `(x + y, x * y, bolum, kalan)` 4'lü demetini döndür.\n"
                    "2) `kare_topla`: `None` yerine `lambda a, b: a**2 + b**2` şeklinde tek satırlık lambda fonksiyonu tanımla."
                ),
                "traps": [
                    "`kare_topla` çağrılabilir (`callable`) bir lambda olmalı."
                ],
                "examples": "dort_islem_divmod(17, 5) -> (22, 85, 3, 2)\nkare_topla(3, 4) -> 25",
                "starter_code": "def dort_islem_divmod(x, y):\n    # (toplam, carpim, bolum, kalan) döndür\n    pass\n\n# None yerine lambda yaz\nkare_topla = None\n",
                "solution_code": (
                    "def dort_islem_divmod(x, y):\n"
                    "    bolum, kalan = divmod(x, y)\n"
                    "    return (x + y, x * y, bolum, kalan)\n\n"
                    "kare_topla = lambda a, b: a ** 2 + b ** 2\n"
                ),
                "hint": "bolum, kalan = divmod(x, y); return x+y, x*y, bolum, kalan | kare_topla = lambda a, b: a**2 + b**2",
                "tests": [
                    {"name": "dort_islem_divmod testi", "code": "assert dort_islem_divmod(17, 5) == (22, 85, 3, 2)"},
                    {"name": "kare_topla lambda testi", "code": "assert callable(kare_topla), 'kare_topla lambda olmalı'\nassert kare_topla(3, 4) == 25"}
                ]
            },
            {
                "id": "a2_q10_args_kwargs",
                "title": "Soru 10: *args ve **kwargs Kullanımı",
                "topic": "*args & **kwargs",
                "difficulty": "orta",
                "points": 10,
                "prompt": (
                    "1) `args_toplam(*args)`: İstenen sayıda pozisyonel argümanın toplamını (`0` argümanda `0`) döndür.\n"
                    "2) `sepete_ekle(sepet, urun_adi, adet=1, **ozellikler)`: `sepet` listesine "
                    "`{'ürün_adi': urun_adi, 'adet': adet, 'özellikler': ozellikler}` sözlüğünü ekleyip `sepet`i döndür."
                ),
                "traps": [
                    "Anahtar isimlerindeki Türkçe karakterlere dikkat: `'ürün_adi'` ve `'özellikler'`!",
                    "`*args` bir `tuple`, `**ozellikler` ise bir `dict`tir."
                ],
                "examples": "args_toplam(1, 2, 3, 4) -> 10\nsepete_ekle([], 'Elma', 3, renk='kırmızı', fiyat=15)",
                "starter_code": "def args_toplam(*args):\n    pass\n\ndef sepete_ekle(sepet, urun_adi, adet=1, **ozellikler):\n    # Sözlüğü sepet.append(...) ile ekleyip sepet'i döndür\n    pass\n",
                "solution_code": (
                    "def args_toplam(*args):\n"
                    "    return sum(args)\n\n"
                    "def sepete_ekle(sepet, urun_adi, adet=1, **ozellikler):\n"
                    "    sepet.append({'ürün_adi': urun_adi, 'adet': adet, 'özellikler': ozellikler})\n"
                    "    return sepet\n"
                ),
                "hint": "sum(args) ve sepet.append({'ürün_adi': urun_adi, 'adet': adet, 'özellikler': ozellikler}); return sepet",
                "tests": [
                    {"name": "args_toplam dolu & boş", "code": "assert args_toplam(1, 2, 3, 4) == 10\nassert args_toplam() == 0"},
                    {"name": "sepete_ekle kwargs", "code": "s = []\nout = sepete_ekle(s, 'Elma', 3, renk='kırmızı', fiyat=15)\nassert out == [{'ürün_adi': 'Elma', 'adet': 3, 'özellikler': {'renk': 'kırmızı', 'fiyat': 15}}]"}
                ]
            }
        ]
    }

    pack3 = {
        "id": "builtin_03_deneme_sinavi",
        "title": "Aşama 3: Gerçek Python Deneme Sınavı (100p)",
        "description": "50 dakikalık gerçek sınav simülasyonu — Vize/Final barajı, string parçalama, çekiliş, sözlük/küme, örüntü, global sayaç ve tavşan simülasyonu.",
        "builtin": True,
        "order": 3,
        "exam_minutes": 50,
        "provider": "builtin",
        "question_mode": "code",
        "questions": [
            {
                "id": "a3_s1_not",
                "title": "Sınav 1: Vize / Final & Final Barajı",
                "topic": "Koşullar & Öncelik",
                "difficulty": "kolay",
                "points": 12,
                "prompt": (
                    "`ort = vize * 0.4 + final * 0.6` formülüyle ortalamayı hesapla.\n"
                    "BARAJ: `final < 50` ise ortalama kaç olursa olsun harf notu `'FF'`!\n"
                    "Değilse: `>= 85` `'AA'`, `>= 70` `'BB'`, `>= 55` `'CC'`, aksi `'FF'`.\n"
                    "`(round(ort, 2), harf)` döndür."
                ),
                "traps": [
                    "İlk `if final < 50:` kontrolünü en başa koy ki ortalama 67 bile olsa baraj koşulu ezsin!"
                ],
                "examples": "sinav_notu_hesapla(100, 45) -> (67.0, 'FF')\nsinav_notu_hesapla(60, 80) -> (72.0, 'BB')",
                "starter_code": "def sinav_notu_hesapla(vize, final):\n    # (round(ort, 2), harf) döndür\n    pass\n",
                "solution_code": (
                    "def sinav_notu_hesapla(vize, final):\n"
                    "    ort = round(vize * 0.4 + final * 0.6, 2)\n"
                    "    if final < 50:\n"
                    "        harf = 'FF'\n"
                    "    elif ort >= 85:\n"
                    "        harf = 'AA'\n"
                    "    elif ort >= 70:\n"
                    "        harf = 'BB'\n"
                    "    elif ort >= 55:\n"
                    "        harf = 'CC'\n"
                    "    else:\n"
                    "        harf = 'FF'\n"
                    "    return (ort, harf)\n"
                ),
                "hint": "ort = round(vize*0.4 + final*0.6, 2); ilk if final < 50: harf = 'FF'",
                "tests": [
                    {"name": "AA ve Final barajı FF", "code": "assert sinav_notu_hesapla(90, 90) == (90.0, 'AA')\nassert sinav_notu_hesapla(100, 45) == (67.0, 'FF'), 'Final < 50 barajı uygulanmadı!'"},
                    {"name": "BB ve CC sınırları", "code": "assert sinav_notu_hesapla(60, 80) == (72.0, 'BB')\nassert sinav_notu_hesapla(50, 60) == (56.0, 'CC')"}
                ]
            },
            {
                "id": "a3_s2_kayit",
                "title": "Sınav 2: Öğrenci Kodu Parçalama & Slicing",
                "topic": "String & Sözlük",
                "difficulty": "kolay",
                "points": 12,
                "prompt": (
                    "`'  2026-mbb-jaGwey  '` biçimindeki bir kayıt dizgesinin baş/son boşluklarını temizle, `'-'` ile parçala.\n"
                    "Şu 4 anahtarlı sözlüğü döndür:\n"
                    "- `'yil'`: tam sayı (`int`)\n"
                    "- `'bolum'`: tamamen BÜYÜK harf\n"
                    "- `'ad'`: İlk harf büyük, geri kalanı küçük (`'Jagwey'`)\n"
                    "- `'ters'`: kullanıcı adının tamamen küçük harfle tersten yazılışı (`'yewgaj'`)"
                ),
                "traps": [
                    "`'yil'` değeri string değil `int` olmalı!"
                ],
                "examples": "kayit_coz('  2026-mbb-jaGwey  ') -> {'yil': 2026, 'bolum': 'MBB', 'ad': 'Jagwey', 'ters': 'yewgaj'}",
                "starter_code": "def kayit_coz(kayit_str):\n    # {'yil': ..., 'bolum': ..., 'ad': ..., 'ters': ...} döndür\n    pass\n",
                "solution_code": (
                    "def kayit_coz(kayit_str):\n"
                    "    yil, bolum, kullanici = kayit_str.strip().split('-')\n"
                    "    ad = kullanici[0].upper() + kullanici[1:].lower()\n"
                    "    ters = kullanici.lower()[::-1]\n"
                    "    return {'yil': int(yil), 'bolum': bolum.upper(), 'ad': ad, 'ters': ters}\n"
                ),
                "hint": "yil, bolum, kullanici = kayit_str.strip().split('-'); ad = kullanici[0].upper() + kullanici[1:].lower()",
                "tests": [
                    {"name": "Standart kayıt çözümü", "code": "assert kayit_coz('  2026-mbb-jaGwey  ') == {'yil': 2026, 'bolum': 'MBB', 'ad': 'Jagwey', 'ters': 'yewgaj'}"},
                    {"name": "Farklı öğrenci adı", "code": "assert kayit_coz('2025-bm-aLi') == {'yil': 2025, 'bolum': 'BM', 'ad': 'Ali', 'ters': 'ila'}"}
                ]
            },
            {
                "id": "a3_s3_cekilis",
                "title": "Sınav 3: Benzersiz Çekiliş (random.sample + tuple)",
                "topic": "random.sample & Tuple",
                "difficulty": "orta",
                "points": 12,
                "prompt": (
                    "`1` ile `ust_sinir` (**dahil!**) arasından tekrar etmeyen `adet` adet sayı seç.\n"
                    "`seed is not None` ise `random.seed(seed)` ayarla.\n"
                    "Seçilenleri küçükten büyüğe sıralı bir `tuple` yapıp `(sirali_demet, en_kucuk, en_buyuk, round(ort, 2))` döndür."
                ),
                "traps": [
                    "`range(1, ust_sinir + 1)` — `+ 1` eklemezsen `ust_sinir` dahil olmaz!",
                    "Tekrarsız seçim için `random.sample` kullan, sonucu `tuple(sorted(...))` ile demete çevir."
                ],
                "examples": "cekilis_yap(25, 5, seed=7) -> ((5, 6, 11, 13, 24), 5, 24, 11.8)",
                "starter_code": "import random\n\ndef cekilis_yap(ust_sinir, adet, seed=None):\n    # (sirali_demet, en_kucuk, en_buyuk, round(ort, 2)) döndür\n    pass\n",
                "solution_code": (
                    "import random\n\n"
                    "def cekilis_yap(ust_sinir, adet, seed=None):\n"
                    "    if seed is not None:\n"
                    "        random.seed(seed)\n"
                    "    sec = sorted(random.sample(range(1, ust_sinir + 1), adet))\n"
                    "    demet = tuple(sec)\n"
                    "    return (demet, demet[0], demet[-1], round(sum(demet) / len(demet), 2))\n"
                ),
                "hint": "random.sample(range(1, ust_sinir + 1), adet) ve tuple(sorted(...)) kullan.",
                "tests": [
                    {"name": "seed=7 ile 25'ten 5 çekiliş", "code": "import random as _r\nres = cekilis_yap(25, 5, seed=7)\nassert isinstance(res, tuple) and len(res) == 4\nassert isinstance(res[0], tuple), 'Sıralı sonuç tuple olmalı!'\nassert len(set(res[0])) == 5, 'Sayılar benzersiz olmalı!'\n_r.seed(7)\nsec = sorted(_r.sample(range(1, 26), 5))\nassert res == (tuple(sec), sec[0], sec[-1], round(sum(sec)/5, 2))"}
                ]
            },
            {
                "id": "a3_s4_personel",
                "title": "Sınav 4: İç İçe Sözlük & Küme Kesişimi/Farkı",
                "topic": "Sözlük & Küme",
                "difficulty": "orta",
                "points": 12,
                "prompt": (
                    "`personeller` sözlüğündeki `hedef_dept` listesine `yeni_kisi`yi ekle (`hedef_dept` sözlükte yoksa oluştur!).\n"
                    "Ardından `(Yazilim & Tasarim kesişimi, Yazilim - Tasarim farkı)` küme demetini döndür."
                ),
                "traps": [
                    "`hedef_dept` sözlükte olmayabilir: `personeller.setdefault(hedef_dept, []).append(yeni_kisi)` kullan!"
                ],
                "examples": "personel_analiz({'Yazilim':['Ali','Can'], 'Tasarim':['Can']}, 'Yazilim', 'Deniz') -> ({'Can'}, {'Ali', 'Deniz'})",
                "starter_code": "def personel_analiz(personeller, hedef_dept, yeni_kisi):\n    # (kesisim_kumesi, yazilim_fark_tasarim) döndür\n    pass\n",
                "solution_code": (
                    "def personel_analiz(personeller, hedef_dept, yeni_kisi):\n"
                    "    personeller.setdefault(hedef_dept, []).append(yeni_kisi)\n"
                    "    yazilim = set(personeller.get('Yazilim', []))\n"
                    "    tasarim = set(personeller.get('Tasarim', []))\n"
                    "    return (yazilim & tasarim, yazilim - tasarim)\n"
                ),
                "hint": "personeller.setdefault(hedef_dept, []).append(yeni_kisi) sonra set(...) ile & ve - uygula.",
                "tests": [
                    {"name": "Mevcut departmana ekleme & küme analizi", "code": "p = {'Yazilim': ['Ali', 'Ayse', 'Can'], 'Tasarim': ['Can', 'Ece', 'Ali']}\nres = personel_analiz(p, 'Yazilim', 'Deniz')\nassert 'Deniz' in p['Yazilim']\nassert res == ({'Ali', 'Can'}, {'Ayse', 'Deniz'})"},
                    {"name": "Olmayan departman oluşturma (setdefault)", "code": "p2 = {'Yazilim': ['Ali'], 'Tasarim': ['Veli']}\npersonel_analiz(p2, 'IK', 'Selin')\nassert p2.get('IK') == ['Selin']"}
                ]
            },
            {
                "id": "a3_s5_cember_sinif",
                "title": "Sınav 5: Çember Sınıflandırma (for + if-elif)",
                "topic": "Döngü & Geometri",
                "difficulty": "orta",
                "points": 14,
                "prompt": (
                    "Verilen `[(x, y), ...]` noktalar listesini, merkezi orijin ve yarıçapı `r` olan çembere göre sınıflandır.\n"
                    "`{'ic': ..., 'uzerinde': ..., 'dis': ...}` sözlüğünü döndür."
                ),
                "traps": [
                    "Anahtar adları tam olarak `'ic'`, `'uzerinde'`, `'dis'` olmalı (Türkçe karakter yok).",
                    "`d2 = x**2 + y**2` ile `r2 = r**2` karşılaştırması karekök yuvarlama hatalarını önler."
                ],
                "examples": "noktalari_siniflandir([(1,1), (3,4), (5,0), (6,2), (0,0)], 5) -> {'ic': 2, 'uzerinde': 2, 'dis': 1}",
                "starter_code": "def noktalari_siniflandir(noktalar, r):\n    # {'ic': ..., 'uzerinde': ..., 'dis': ...} döndür\n    pass\n",
                "solution_code": (
                    "def noktalari_siniflandir(noktalar, r):\n"
                    "    sonuc = {'ic': 0, 'uzerinde': 0, 'dis': 0}\n"
                    "    r2 = r ** 2\n"
                    "    for x, y in noktalar:\n"
                    "        d2 = x ** 2 + y ** 2\n"
                    "        if d2 < r2:\n"
                    "            sonuc['ic'] += 1\n"
                    "        elif d2 == r2:\n"
                    "            sonuc['uzerinde'] += 1\n"
                    "        else:\n"
                    "            sonuc['dis'] += 1\n"
                    "    return sonuc\n"
                ),
                "hint": "r2 = r**2; for x, y in noktalar: d2 = x**2 + y**2 ile sayaçları artır.",
                "tests": [
                    {"name": "5 noktalı karma liste", "code": "assert noktalari_siniflandir([(1, 1), (3, 4), (5, 0), (6, 2), (0, 0)], 5) == {'ic': 2, 'uzerinde': 2, 'dis': 1}"},
                    {"name": "Boş liste durumu", "code": "assert noktalari_siniflandir([], 3) == {'ic': 0, 'uzerinde': 0, 'dis': 0}"}
                ]
            },
            {
                "id": "a3_s6_oruntu",
                "title": "Sınav 6: Örüntü Üretimi",
                "topic": "Döngüler & String",
                "difficulty": "orta",
                "points": 12,
                "prompt": (
                    "`i = 1` den `k + 1` e kadar (dahil!) her satırda `k` adet `(k * i)` sayısının tek boşlukla "
                    "ayrıldığı metinlerden oluşan listeyi döndür."
                ),
                "traps": [
                    "Satır sonlarında fazladan boşluk OLMAMALI (`' '.join(...)` veya `.strip()`).",
                    "Satır sayısı `k` değil `k + 1` adettir!"
                ],
                "examples": "oruntu_uret(3) -> ['3 3 3', '6 6 6', '9 9 9', '12 12 12']\noruntu_uret(2) -> ['2 2', '4 4', '6 6']",
                "starter_code": "def oruntu_uret(k):\n    # Satırlar listesini döndür\n    pass\n",
                "solution_code": (
                    "def oruntu_uret(k):\n"
                    "    return [' '.join([str(k * i)] * k) for i in range(1, k + 2)]\n"
                ),
                "hint": "for i in range(1, k + 2): ' '.join([str(k * i)] * k)",
                "tests": [
                    {"name": "k=3 örüntüsü", "code": "assert oruntu_uret(3) == ['3 3 3', '6 6 6', '9 9 9', '12 12 12']"},
                    {"name": "k=2 ve k=1 örüntüsü", "code": "assert oruntu_uret(2) == ['2 2', '4 4', '6 6']\nassert oruntu_uret(1) == ['1', '2']"}
                ]
            },
            {
                "id": "a3_s7_istatistik",
                "title": "Sınav 7: *args, **kwargs, divmod() & global Sayaç",
                "topic": "*args, **kwargs & global",
                "difficulty": "zor",
                "points": 14,
                "prompt": (
                    "Modül düzeyindeki `islem_sayaci = 0` değişkeni her çağrıda (argüman boş olsa bile!) 1 artmalı.\n"
                    "- `sayilar` boşsa `None` döndür.\n"
                    "- Doluysa: `toplam = sum(sayilar)`, `tam_ort, kalan = divmod(toplam, len(sayilar))`.\n"
                    "- `ayarlar.get('yuvarla', False)` `True` ise gerçek ortalamayı 1 basamağa, aksi hâlde 3 basamağa yuvarla.\n"
                    "- `(toplam, tam_ort, kalan, gercek_ort)` döndür."
                ),
                "traps": [
                    "Fonksiyonun ilk satırında `global islem_sayaci` kullanmazsan `UnboundLocalError` alırsın!",
                    "Boş çağrıda bile sayaç artmalı — sayacı artırdıktan sonra `if not sayilar: return None` yap."
                ],
                "examples": "istatistik_raporu(10, 20, 31) -> (61, 20, 1, 20.333)\nistatistik_raporu(10, 20, 31, yuvarla=True) -> (61, 20, 1, 20.3)",
                "starter_code": "islem_sayaci = 0\n\ndef istatistik_raporu(*sayilar, **ayarlar):\n    # global islem_sayaci kullan; boşta None, doluda 4'lü demet döndür\n    pass\n",
                "solution_code": (
                    "islem_sayaci = 0\n\n"
                    "def istatistik_raporu(*sayilar, **ayarlar):\n"
                    "    global islem_sayaci\n"
                    "    islem_sayaci += 1\n"
                    "    if not sayilar:\n"
                    "        return None\n"
                    "    toplam = sum(sayilar)\n"
                    "    adet = len(sayilar)\n"
                    "    tam_ort, kalan = divmod(toplam, adet)\n"
                    "    basamak = 1 if ayarlar.get('yuvarla', False) else 3\n"
                    "    gercek_ort = round(toplam / adet, basamak)\n"
                    "    return (toplam, tam_ort, kalan, gercek_ort)\n"
                ),
                "hint": "global islem_sayaci; islem_sayaci += 1; if not sayilar: return None; divmod(toplam, adet)",
                "tests": [
                    {"name": "Boş çağrı + global sayaç", "code": "islem_sayaci = 0\nassert istatistik_raporu() is None\nassert islem_sayaci == 1, 'Boş çağrıda da sayaç 1 artmalı!'"},
                    {"name": "yuvarla=False ve True + sayaç birikimi", "code": "islem_sayaci = 0\nassert istatistik_raporu() is None\nr1 = istatistik_raporu(10, 20, 31)\nassert r1 == (61, 20, 1, 20.333)\nr2 = istatistik_raporu(10, 20, 31, yuvarla=True)\nassert r2 == (61, 20, 1, 20.3)\nassert islem_sayaci == 3"}
                ]
            },
            {
                "id": "a3_s8_tavsan",
                "title": "Sınav 8: Tavşan Popülasyon Simülasyonu",
                "topic": "Döngü & Simülasyon",
                "difficulty": "orta",
                "points": 12,
                "prompt": (
                    "0. ayda `disi = 1`, `erkek = 1` ile başla. `0..n` (**n dahil!**) her ay için:\n"
                    "Eğer `ay >= 2` ise o anki her dişi 1 dişi + 1 erkek yavru doğurur (`yeni = disi; disi += yeni; erkek += yeni`).\n"
                    "Her ay `(ay, disi, erkek)` demetini `kayitlar` listesine ekle.\n"
                    "Sonuç olarak `(kayitlar, {'dişi': disi, 'erkek': erkek})` döndür."
                ),
                "traps": [
                    "`range(n + 1)` kullan (`n` ayı dahil!).",
                    "Sözlük anahtarı Türkçe `'dişi'` (noktalı `i` ile `'dişi'`)."
                ],
                "examples": "tavsan_simulasyonu(3) -> ([(0, 1, 1), (1, 1, 1), (2, 2, 2), (3, 4, 4)], {'dişi': 4, 'erkek': 4})",
                "starter_code": "def tavsan_simulasyonu(n):\n    # (kayitlar, {'dişi': disi, 'erkek': erkek}) döndür\n    pass\n",
                "solution_code": (
                    "def tavsan_simulasyonu(n):\n"
                    "    disi, erkek = 1, 1\n"
                    "    kayitlar = []\n"
                    "    for ay in range(n + 1):\n"
                    "        if ay >= 2:\n"
                    "            yeni = disi\n"
                    "            disi += yeni\n"
                    "            erkek += yeni\n"
                    "        kayitlar.append((ay, disi, erkek))\n"
                    "    return (kayitlar, {'dişi': disi, 'erkek': erkek})\n"
                ),
                "hint": "disi, erkek = 1, 1; for ay in range(n + 1): if ay >= 2: yeni = disi; disi += yeni; erkek += yeni; kayitlar.append((ay, disi, erkek))",
                "tests": [
                    {"name": "n=3 popülasyon artışı", "code": "assert tavsan_simulasyonu(3) == ([(0, 1, 1), (1, 1, 1), (2, 2, 2), (3, 4, 4)], {'dişi': 4, 'erkek': 4})"},
                    {"name": "n=0 başlangıç ayı", "code": "assert tavsan_simulasyonu(0) == ([(0, 1, 1)], {'dişi': 1, 'erkek': 1})"}
                ]
            }
        ]
    }

    for code_pack in (pack1, pack2, pack3):
        code_pack["questions"] = [
            {"id": q["id"], "type": "code", **{k: v for k, v in q.items() if k != "id"}}
            for q in code_pack["questions"]
        ]

    return [pack0, pack1, pack2, pack3]


def seed_all() -> list[dict]:
    PACKS_DIR.mkdir(parents=True, exist_ok=True)
    packs = build_packs()
    for pack in packs:
        target = PACKS_DIR / f"{pack['id']}.json"
        target.write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    return packs


def verify_all(packs: list[dict]) -> bool:
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    import runner

    total_q = 0
    passed_q = 0
    for pack in packs:
        print(f"=== {pack['title']} ===")
        for q in pack["questions"]:
            total_q += 1
            q_type = q.get("type", "code")
            if q_type == "mcq":
                errors: list[str] = []
                options = q.get("options")
                if not isinstance(options, list) or len(options) != 4:
                    errors.append("options must be a list of 4 items")
                else:
                    if not all(isinstance(opt, str) and opt.strip() for opt in options):
                        errors.append("all 4 options must be non-empty strings")
                    elif len({opt.strip() for opt in options}) != 4:
                        errors.append("all 4 options must be distinct")
                correct_index = q.get("correct_index")
                if (
                    not isinstance(correct_index, int)
                    or isinstance(correct_index, bool)
                    or not (0 <= correct_index <= 3)
                ):
                    errors.append("correct_index must be an int in 0..3")
                if not isinstance(q.get("prompt"), str) or not q["prompt"].strip():
                    errors.append("prompt must be a non-empty string")
                if not isinstance(q.get("explanation"), str) or not q["explanation"].strip():
                    errors.append("explanation must be a non-empty string")

                if not errors:
                    print(f"  [PASS] {q['id']} (MCQ)")
                    passed_q += 1
                else:
                    print(f"  [FAIL] {q['id']} (MCQ)")
                    for err in errors:
                        print(f"      - {err}")
            else:
                res = runner.run_question_tests(q["solution_code"], q["tests"], timeout=4.0)
                status = "PASS" if res.get("ok") else "FAIL"
                print(f"  [{status}] {q['id']} ({res.get('passed')}/{res.get('total')})")
                if res.get("ok"):
                    passed_q += 1
                else:
                    print(f"    Error: {res.get('error')}")
                    for t in res.get("results", []):
                        if not t.get("passed"):
                            print(f"      - {t.get('name')}: {t.get('error')}")
    print(f"\nVerified {passed_q}/{total_q} built-in questions.")
    return passed_q == total_q


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed built-in KodLab exam packs.")
    parser.add_argument("--verify", action="store_true", help="Verify all built-in solutions via runner.py")
    args = parser.parse_args()

    packs = seed_all()
    print(f"Seeded {len(packs)} packs into {PACKS_DIR}")
    if args.verify:
        ok = verify_all(packs)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
