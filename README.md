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

- **4. açık (sıra seçimi):** eleme sırası için dört strateji var (`natural`,
  `mincount`, `random` ve bu projede önerilen `minnodes`). Deneyde ilk ikisiyle
  `minnodes` karşılaştırılıyor.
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
¬x olarak geçen değişkenlerde yapılır. Çözücü her adımda değişkenin binate mi
unate mi olduğunu, kaç rezolvent üretildiğini ve bunların kaçının subsumption'dan
sonra formüle eklendiğini kaydeder (`--trace` ile adım adım görülebilir).

### Eleme sırası stratejileri

| Strateji | Seçim kuralı |
|---|---|
| `natural` | ZDD'nin kökündeki değişken (en küçük numara). Kökteki değişkeni elemek en ucuz işlemdir. |
| `mincount` | Klasik DP sezgisi: eleme sonrası kloz sayısı artışı en az olan değişken. |
| `minnodes` | **Bu projede önerilen.** Unate değişken varsa önce o elenir. Yoksa köke en yakın 4 değişken gerçekten elenir ve sonuçta ZDD'si en küçük kalan seçilir. Kloz sayısına bakmaz. |
| `random` | Rastgele (karşılaştırma için). |

## Kurulum ve kullanım

```bash
pip install -r requirements.txt          # sadece testler ve karşılaştırma için

python -m generators php 6 -o php6.cnf   # formül üret
python -m zres php6.cnf --strategy mincount --timeout 60
python -m zres php6.cnf --proof php6.drat   # DRAT ispatı da yaz
python -m pytest -q                       # testler
python benchmarks/run.py --timeout 30     # deney -> benchmarks/results.csv
python benchmarks/plot.py                 # grafikler -> results/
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

## Sonuçlar

Tüm ham veriler `benchmarks/results.csv` dosyasında. Her çalıştırmanın zaman
sınırı 30 sn, ZDD düğüm tablosunun sınırı 2 milyon düğüm. Yeniden üretmek için:
`python benchmarks/run.py --timeout 30 && python benchmarks/plot.py`

![Aileye göre çözüm süresi](results/time_by_family.png)

![Sıkıştırma oranı](results/compression.png)

### Bulgular

**1. Parite formüllerinde ZRes, CDCL'yi açık farkla geçiyor.** CaDiCaL n=40,
80 ve 160'ta 30 saniye içinde sonuç veremedi. ZRes (natural sıra) aynı formülleri
0,08 sn, 0,36 sn ve 1,5 sn'de çözdü. Sebebi şu: eleme sırasında ara formül 10^44
mertebesinde kloza ulaşıyor ama ZDD bunları birkaç bin düğümle temsil ediyor.
Açık kloz listesiyle çalışan bir yöntem bu aşamaya hiç gelemez. CDCL ise XOR
yapısını göremediği için üstel zaman harcıyor.

**2. Urquhart benzeri ve ızgara Tseitin formüllerinde ZRes, CaDiCaL ile aynı
ölçekte.** n=60 Urquhart örneğinde ZRes 0,19 sn, CaDiCaL 0,26 sn sürdü. Bu
aileler de parite tabanlı.

**3. Güvercin yuvası, kesik satranç tahtası ve rastgele 3-SAT'ta ZRes kaybediyor.**
Güvercin yuvasında süre her adımda yaklaşık 10 kat artıyor ve n=8 hiçbir
stratejiyle çözülemiyor. CaDiCaL aynı örneği 0,35 sn'de çözüyor.

**4. Literatürdeki tek aile (güvercin yuvası), yöntemin en kötü göründüğü
ailelerden biri.** Bu, 5. açığın neden önemli olduğunu gösteriyor. Sadece
güvercin yuvasına bakan bir değerlendirme, yöntemin parite tabanlı ailelerdeki
gücünü tamamen kaçırır.

**5. Binate değişkenler: ZRes'in iyi ve kötü olduğu aileleri ayıran ölçü.**

- **Unate kısayolu yok.** Yapılandırılmış UNSAT ailelerinin hepsinde elemelerin
  %100'ü binate. Rastgele 3-SAT'ta bile en fazla birkaç unate değişken çıkıyor.
  Yani bu formüllerde her eleme gerçek rezolüsyon işi gerektiriyor.
- **Rezolventlerin ne kadarı kalıyor, aileleri ikiye ayırıyor.** Aşağıdaki
  grafik, binate elemelerde üretilen rezolventlerin yüzde kaçının subsumption'dan
  sonra formüle eklendiğini gösteriyor. ZRes'in iyi olduğu ailelerde
  (parite %100, ızgara %100, Urquhart %73) rezolventlerin çoğu kalıyor. Kötü
  olduğu ailelerde (kesik satranç tahtası %23, rastgele 3-SAT %2,7, güvercin
  yuvası %0,1) neredeyse hepsi üretilip hemen atılıyor.

![Rezolventlerin kalma oranı](results/subsumption.png)

Yorum şöyle: ZDD, düzenli yapıdaki büyük kloz kümelerini sıkıştırmakta çok iyi.
Ama üretilen rezolventlerin çoğu başka klozlarca kapsanıyorsa, sembolik çarpım
ve subsumption adımları sonunda atılacak devasa ara kümeler üzerinde çalışıyor.
Bu sadece 6 ailede gözlenen bir ilişki, nedensellik kanıtı değil. Ama hangi
formülde ZDD tabanlı eleme denenmeye değer, sorusuna ucuz bir ön gösterge
olabilir.

**6. Sıra stratejisi: tek bir kazanan yok (4. açık).**

- `mincount` kloz sayısını çoğu zaman 10–1000 kat düşürüyor ama süreyi neredeyse
  her yapılandırılmış ailede uzatıyor. Örneğin kesik satranç tahtası n=10'da
  natural 1,1 sn ve 998 düğüm, mincount 25 sn ve 7 737 düğüm. Kloz sayısı
  küçülürken ZDD büyüyebiliyor.
- Önerdiğimiz `minnodes`, kloz sayısını hiç hesaba katmadan doğrudan ZDD boyutuna
  bakıyor. Yapılandırılmış ailelerde natural'a yakın hızla daha küçük ZDD
  buluyor: Urquhart n=60'ta 2 438 yerine 450 düğüm (aynı süre), kesik satranç
  tahtası n=10'da 998 yerine 897 düğüm, güvercin yuvası n=6'da 1 462 yerine
  1 165 düğüm. Ama bakış-ileri maliyeti yüzünden süre çoğu ailede yaklaşık 2
  kat artıyor.
- Rastgele 3-SAT'ta ise en iyi strateji `mincount`: n=40'ı sadece o çözebiliyor.
  Bu ailede ZDD sıkıştırma sağlamadığı için kloz sayısı, ZDD boyutunun iyi bir
  tahmini oluyor.

Sonuç olarak doğru sıra kuralı formülün yapısına bağlı. Yapılandırılmış
formüllerde ZDD boyutunu, yapısız formüllerde kloz sayısını hedeflemek
gerekiyor. 5. bulgudaki kalma oranı, hangisinin seçileceğine karar vermek için
bir aday ölçü. Bunu otomatikleştirmek açık bir soru olarak duruyor.

### Bu sonuçları okurken

ZRes saf Python, CaDiCaL ise C++ ile yazılmış optimize bir çözücü. Bu yüzden
mutlak süreleri karşılaştırmak ZRes'in aleyhine. Asıl anlamlı olan büyüme
eğilimleri, yani grafiklerdeki eğimler. Parite ailesinde ZRes bu dezavantaja
rağmen kazanıyor.

## Sınırlar

- Saf Python, yani C tabanlı ZDD paketlerinden (CUDD vb.) çok daha yavaş.
  Mutlak süreler değil, aileler ve stratejiler arasındaki **göreli** farklar
  anlamlıdır.
- SAT sonucu için model (değer ataması) üretilmez.
- ZDD değişken sırası sabittir (DIMACS değişken numarası).
- Her aile tek bir tohum (seed) ile üretildi. Rastgele aileler için birden
  fazla tohumla tekrar etmek sonuçları güçlendirir.

## Kaynaklar

- P. Chatalic, L. Simon. *ZRes: The old Davis–Putnam procedure meets ZBDD*, CADE 2000.
- S. Minato. *Zero-suppressed BDDs for set manipulation in combinatorial problems*, DAC 1993.
- M. Heule, W. Hunt, N. Wetzler. *DRAT-trim*, SAT 2014.
