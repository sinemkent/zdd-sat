# zdd-sat: ZDD tabanlı rezolüsyon ile SAT çözümü

Bu proje, Davis–Putnam değişken elemesini klozları tek tek işlemek yerine
**tüm kloz kümesi üzerinde, ZDD (Zero-suppressed Decision Diagram) ile sembolik
olarak** yapan bir SAT çözücüdür (Chatalic & Simon'ın ZRes yöntemi). ZDD
kütüphanesi de dahil her şey sıfırdan, saf Python ile yazılmıştır.

## Hangi araştırma açığı?

"ZDD tabanlı SAT çözümünde araştırma açıkları" dosyasında listelenen altı
açıktan **5. açık (deneysel kapsam)** hedeflenmiştir: ZDD tabanlı rezolüsyonun
güncel deneysel tabanı neredeyse yalnızca güvercin yuvası formüllerinden
oluşuyor. Bu proje yöntemi beş UNSAT ailesinde ve rastgele 3-SAT'ta ölçer, bir
CDCL çözücüyle (CaDiCaL) karşılaştırır.

Yan katkılar:

- **4. açık (sıra seçimi):** eleme sırası için üç strateji karşılaştırılır
  (`natural`, `mincount`, `random`).
- **1. açık (ispat üretimi):** çözücü UNSAT sonucunu DRAT ispatı olarak
  kaydedebilir (`--proof`). Bunun bir sınırı var: ispat, rezolventleri tek tek
  yazdığı için ZDD'nin sağladığı sıkıştırmayı kaybeder. Bu yüzden yalnızca küçük
  örneklerde uygulanabilir. Bu sınırın kendisi de 1. açığın neden zor olduğunu
  gösteriyor.

## Yöntem

Klozlar literal kümeleri olarak tek bir ZDD'de tutulur (+x ve ¬x ayrı ZDD
değişkenleridir). Her adımda bir x değişkeni elenir:

```
Fp = x içeren klozlar (x çıkarılmış)      Fn = ¬x içeren klozlar (¬x çıkarılmış)
R  = x'i hiç içermeyen klozlar
F' = R ⊎ minimal(Fp ⊗ Fn)
```

- `⊗` (`ZDD.product`): tüm çiftlerin birleşimi. Hem v hem ¬v içeren
  totolojiler özyineleme sırasında atılır.
- `minimal` / `nosup`: kapsanan (subsumed) klozları siler.
- `⊎` (`ZDD.sf_union`): subsumption'sız birleşim.

Boş kloz ortaya çıkarsa formül UNSAT, hiç kloz kalmazsa SAT'tır. x yalnızca
tek işaretle geçiyorsa (*unate*), Fp ya da Fn boştur ve x'li klozlar
rezolvent üretmeden silinir. Asıl iş **binate** değişkenlerde, yani hem x hem
¬x olarak geçen değişkenlerde yapılır.

## Kurulum ve kullanım

```bash
pip install -r requirements.txt          # sadece testler ve karşılaştırma için

python -m generators php 6 -o php6.cnf   # formül üret
python -m zres php6.cnf --strategy mincount --timeout 60
python -m zres php6.cnf --proof php6.drat   # DRAT ispatı da yaz
python -m pytest -q                       # testler
python benchmarks/run.py --timeout 60     # deney -> benchmarks/results.csv
```

Çözücü çıktısı: `s UNSAT` ve adım sayısı, en büyük ZDD düğüm sayısı, en yüksek
kloz sayısı, süre gibi istatistikler (JSON).

## Formül aileleri (`generators/families.py`)

| Aile | Açıklama | Beklenen |
|---|---|---|
| `php` | n+1 güvercin, n yuva | UNSAT |
| `tseitin_grid` | n×n ızgarada tek yüklü Tseitin (parite) formülü | UNSAT |
| `urquhart` | rastgele 3-düzenli grafta Tseitin (Urquhart benzeri) | UNSAT |
| `mutilated` | iki köşesi kesik n×n satranç tahtasını domino ile döşeme | UNSAT |
| `parity` | aynı XOR'un iki farklı zincirle hem 0 hem 1 kodlanması | UNSAT |
| `random3sat` | rastgele 3-SAT, kloz/değişken = 4.26 | SAT/UNSAT |

## Doğrulama

- ZDD işlemleri (birleşim, fark, çarpım, subsumption) rastgele ailelerde
  Python `set` sonuçlarıyla karşılaştırılır.
- Çözücü, 400 rastgele küçük formülde ve üç stratejinin hepsinde kaba kuvvet
  çözümüyle aynı sonucu verir.
- Üretilen DRAT ispatları, testlerdeki basit bir RUP denetleyicisiyle
  doğrulanır. `drat-trim` PATH'te varsa (ya da `DRAT_TRIM` ortam değişkeniyle
  verilirse) ispatlar onunla da kontrol edilir.

## İlk gözlemler (20 sn zaman sınırı)

| Formül | Strateji | Sonuç | En büyük ZDD (düğüm) | En yüksek kloz sayısı |
|---|---|---|---|---|
| parity n=40 | natural | UNSAT, 0,06 sn | 544 | 274 877 906 982 |
| parity n=40 | mincount | UNSAT, 1,1 sn | 544 | 553 648 128 |
| php n=7 | natural | UNSAT, 19,7 sn | 4 193 | 823 697 |
| php n=7 | mincount | UNSAT, 17,5 sn | 6 871 | 28 434 |
| php n=8 | ikisi de | zaman aşımı | — | — |

- ZDD, parite formüllerinde yüz milyarlarca klozu birkaç yüz düğümle
  temsil ediyor. Bu, açık kloz listesiyle çalışan DP'nin asla yapamayacağı bir şey.
- Güvercin yuvası rezolüsyon için bilinen zor bir aile ve burada sınır
  çabuk geliyor.
- Eleme sırası kloz sayısını 30 kata kadar değiştiriyor, ama düğüm sayısını
  her zaman küçültmüyor. "Kloz sayısı" ile "ZDD boyutu" farklı hedefler.

## Sınırlar

- Saf Python, yani C tabanlı ZDD paketlerinden (CUDD vb.) çok daha yavaş.
  Mutlak süreler değil, aileler ve stratejiler arasındaki **göreli** farklar
  anlamlıdır.
- SAT sonucu için model (değer ataması) üretilmez.
- ZDD değişken sırası sabittir (DIMACS değişken numarası).

## Kaynaklar

- P. Chatalic, L. Simon. *ZRes: The old Davis–Putnam procedure meets ZBDD*, CADE 2000.
- S. Minato. *Zero-suppressed BDDs for set manipulation in combinatorial problems*, DAC 1993.
- M. Heule, W. Hunt, N. Wetzler. *DRAT-trim*, SAT 2014.
