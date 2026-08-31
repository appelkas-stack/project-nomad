# APPEL — DIE VELDHEK

Privaat webwinkel-konsep vir APPEL, premium Suid-Afrikaanse veldgoed.
Een selfstandige bladsy. Buiten Google Fonts is daar geen eksterne bates nie —
die foto's word tydens die bou as data-URI's ingebed.

```
appel-veld/
├── appel-veld.html   ← die bron. Geen <html>/<head>/<body>-omhulsel nie.
├── beelde/           ← die foto's: elk 'n .webp plus 'n .webp.b64-sylêer
├── artifact.html     ← gegenereer: liggaam-alleen, met die foto's ingebed
├── index.html        ← gegenereer: dieselfde, met 'n volledige dokument-omhulsel
├── build.js          ← node build.js  → skryf albei
└── README.md
```

Redigeer **`appel-veld.html`** en loop `node build.js`.

* Open **`index.html`** om dit plaaslik te sien.
* Publiseer **`artifact.html`** as 'n Artifact — die Artifact-omhulsel voeg self
  die dokumentskelet by, daarom moet daardie lêer liggaam-alleen bly.

Die bron self bevat geen base64 nie. `build.js` lees `beelde/*.webp.b64` en spuit
dit by die `<!--BEELDE-->`-merker in as CSS-veranderlikes (`--b-hero`,
`--b-terrein`, `--b-produkte`, `--b-hek`), sodat die bron leesbaar bly en 'n diff
nie een reël van 90 kB is nie.

---

## Die idee

Die koopreis is nie kopie op 'n bladsy nie — dit **is** die koppelvlak:

| Stap | Waar dit in die bladsy sit |
|---|---|
| **Kies jou veld** | Die *veldhek*: ses terreine (droë rivierbed, gebreekte lig, klip, gras, stof, skadu). Elke terrein gee die patroon 'n ander vormtaal. |
| **Kies jou spoor** | Sewe DRAERSPOOR-patrone, elk in sy dier se eie kleurtonaliteit. |
| **Trek aan. Gaan uit.** | Kous, kep en papierband word regstreeks met die gekose patroon gevul. |

KOPSKADU is 'n **trucker**: die voorpanele en die klep dra die spoor, die
agterpanele is gaas in die donkerste gare, en die APPEL-merk sit op 'n
seshoekige patch.

---

## DRAERSPOOR — die patroonenjin

Alles word in die blaaier gegenereer. Geen prente, geen SVG-paaie met die hand geteken nie.

* **Presies drie kleure per spoor.** Dit is 'n vervaardigingsbeperking, nie 'n smaakkeuse nie: die patroon moet as 'n regte jacquard-breisel loop. Die enjin kan nie 'n vierde waarde uitreik nie — die basiskleur vul die tegel, en daarna is daar net drie vulle.
* **Saadgedrewe.** `mulberry32` + periodieke waarderuis. Dieselfde spoor + terrein + skaal gee altyd dieselfde patroon.
* **Naatloos.** Die ruislattice vou om homself, en elke vorm word by elke tegel-skuif geteken wat die tegel werklik oorvleuel (`emit()`). Die tegel pas dus per konstruksie teen homself.
* **Vier lae, in volgorde:** basisvul → middelmassa → basis-erosie (byt in die middelmassa) → donkerste massa → interlock. Die `COV`-tabel hou die dekking naby 1/3 elk, sodat die basisgare bly asemhaal.
* **Trosmassas.** Elke massa is 'n kort geslote loop van 3–7 oorvleuelende blobbe. Dit gee die gevingerde, vertakkende rand van egte camo in plaas van amoebe-kolle.
* **Vormtaal per terrein.** Rivierbed = vloedveld-linte; klip = kompakte brokke met hoë randfrekwensie; gras = vloedbelynde bande; stof = fyn geklonterde spikkels; skadu = breë lobbe; gebreekte lig = skuins skerwe.

### Die verborge vorm

Elke spoor het 'n stel **oop, gedeeltelike kontoere** — 'n horingdraai, 'n ruglyn, 'n
skouerboog, 'n spoormerk. Dit word **nooit geteken nie**. Dit word gebruik om die
plasing van die donkerste massas te bevoordeel: effens groter, in lyn met die
kontoer se raaklyn, en met gapings wat deur ruis bepaal word.

Daar is dus geen oë, geen gesigte en geen volledige silhoeët nie — net 'n
belyning wat die oog by die tweede kyk oppik.

**Tweede kyk** teken die gidse as 'n oranje haarlyn *op die skerm*. Dit is 'n
koppelvlak-laag, nie deel van die breisel nie, en die bladsy sê dit ook so.

---

## Die spore

| Spoor | Gare (3) | Wat wegkruip |
|---|---|---|
| KUDULYN 01 | droë sand · warm taupe · diep horingbruin | horingdraai + skouerlyn |
| RATELSKADU 02 | houtskoolswart · asgrys · vuil room | lae lyf + ligter rug |
| VYFSPOOR *(beperk)* | diep veldgroen · stofbruin · beenwit | vyf spoormerke, oor twee kouse verdeel |
| BUFFEL | donkergrys · swart · modderbruin | boss-sweep + skouermassa |
| LEEU | goudbruin · brand-umber · skadubruin | maanhaarrand + skouerblad |
| LUIPERD | droë oker · sand · byna-swart | rosette-trosse + stertfragment |
| RENOSTER | stofgrys · leiklipgrys · donker klip | horingbasis + velplooie |

VYFSPOOR loop as 'n paar: drie merke op die een kous, twee op die ander. Die
`Linkerkous`/`Regterkous`-wisselaar wys albei.

---

## Fotografie

Twee sprite-velle en twee los beelde dra al die foto's:

| Bate | Inhoud |
|---|---|
| `hero.webp` | bosveld teen laaste lig, agter die gegenereerde camo in die hero |
| `terrein.webp` | 6 plate van 200×150 — rivierbed, gebroke lig, klip, gras, stof, skadu |
| `produkte.webp` | 8 selle: vellie (groot), kep, sokkies, vellie-paar, breimakro, papierband, boks, veldhek |
| `hek.webp` | die veldhek op sy eie |

Die velle word met `background-position` uitgesny (`.p-*` en `.t-*`). Die uitgang
kry sy **eie** beeld eerder as 'n sel uit die vel: 'n vaste sprite-skaal kan nie
'n blok van enige verhouding dek nie, en dan lek die buursel in.

### Die merk bo-op die foto

Die produkfoto's is doelbewus met **leë** leerlappe, leë papier en 'n leë kaart
gemaak. Die werklike APPEL-woordmerk word daarna as `<use href="#appelMerk">`
bo-oor gelê en per foto in persentasies gepositioneer (`.m-vellie`, `.m-kep`,
`.m-band`, `.m-boks`). Die alternatief — letters aanvaar wat 'n beeldmodel geraai
het — sou die een ding verniel wat die handelsmerk werklik besit.

Elke merk-houer (`.merk-hou`) sluit die foto presies in, sodat daardie
persentasies teen die foto meet en nie teen 'n paneel met opvulling nie.

---

## Ranger vellie × Jim Green

Foto van 'n **enkelhoë ryg-stewel** in room-khaki ruwe-kant-buite suede, met
sunburst-oranje stiksel en veters. Die APPEL-merk word in olyf op die ovaal
leerlap gelê, met helder oranje skadulyne daaragter — dieselfde oranje as die
stiksel.

Die afdeling is as **prototipe** gemerk. Daar is doelbewus **geen** bewerings oor
beskikbaarheid, prys, materiaalprestasie of vennootskapsvoorwaardes nie — net
ontwerpbedoeling.

---

## Ontwerpstelsel

* **Een wêreld: veld-nag.** Geen tema-wisselaar nie. Die palet word eksplisiet op
  `:root` geskryf en die `body` verf sy eie agtergrond, sodat die bladsy op enige
  gasheer-grond hou.
* **Roet #0A0C0B, been #EBE4D4, sand #C9B48B, veldgroen #1B2A21, leiklip #233D4C.**
  Ember **#FD802E** is 'n haarlyn, 'n stiksel, een woord — nooit 'n vlak nie.
* **Die egte APPEL-woordmerk**, nie 'n fontnabootsing nie. Die bron-JPEG is
  verwerk tot twee bates: 'n groot RGBA-PNG (been-uitknip-letters, donker
  verweerde ink, deursigtige agtergrond) vir die hero, en 'n klein alfa-masker
  van net die lettervorms wat oral elders as `<use href="#appelMerk">` met
  `feFlood`-tinte hergebruik word — nav, vellie, boks en mailer. Die
  agtergrond is met 'n verseëlde vloedvul verwyder sodat die verweerde
  tekstuur nie na binne lek nie.
* **Fotografie teenoor tekening.** Waar die bladsy 'n regte produk moet wys, wys
  dit 'n foto. Waar dit 'n *stelsel* moet verduidelik — hoe die band vou, hoe die
  buikband sit — bly dit 'n diagram, want 'n diagram sê dit duideliker.
* **Instrument Serif** (redaksionele stem) en **Archivo** (lyf en koppelvlak).

## Mobiel

Onder 860 px word die spoor-afdeling herrangskik na **verhoog → veldrail →
spoorrail → inligting**, met horisontale snap-relings in plaas van drie lang
blokke onder mekaar. Die relings kry `min-width:0` sodat hulle nie die rooster
oopdruk nie.

Die terreinstrook doen dieselfde: onder 900 px word die ses plate 'n
snap-rolbaan van 44vw-tegels eerder as ses toe knypies. Die fotoparings val na
een kolom onder 760 px.

## Wat die bladsy nie doen nie

Geen pryse, geen voorraadgetalle, geen aftellers, geen resensies, geen tegniese
prestasiebewerings. Alles op die bladsy is ontwerp- en materiaalbedoeling.
