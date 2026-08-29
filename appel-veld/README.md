# APPEL — DIE VELDHEK

Privaat webwinkel-konsep vir APPEL, premium Suid-Afrikaanse veldgoed.
Een selfstandige bladsy, geen bou-stap nodig, geen eksterne bates behalwe Google Fonts.

```
appel-veld/
├── appel-veld.html   ← die bron. Geen <html>/<head>/<body>-omhulsel nie.
├── index.html        ← gegenereer: dieselfde bladsy met 'n volledige dokument-omhulsel
├── build.js          ← node build.js  → skryf index.html
└── README.md
```

Redigeer **`appel-veld.html`** en loop `node build.js`. Open dan `index.html`.
Die bron word sonder omhulsel geskryf sodat dieselfde lêer direk as 'n Artifact
gepubliseer kan word.

---

## Die idee

Die koopreis is nie kopie op 'n bladsy nie — dit **is** die koppelvlak:

| Stap | Waar dit in die bladsy sit |
|---|---|
| **Kies jou veld** | Die *veldhek*: ses terreine (droë rivierbed, gebreekte lig, klip, gras, stof, skadu). Elke terrein gee die patroon 'n ander vormtaal. |
| **Kies jou spoor** | Sewe DRAERSPOOR-patrone, elk in sy dier se eie kleurtonaliteit. |
| **Trek aan. Gaan uit.** | Kous, kep en papierband word regstreeks met die gekose patroon gevul. |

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

## Ranger vellie × Jim Green

Plat-vektor sy-aansig. Room-khaki bo-leer, olyfgroen APPEL-merk met helder oranje
skadulyne (die misdruk is doelbewus), en sunburst-oranje stiksel.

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
* **Anton** (growwe woordmerk, via `feTurbulence` + `feDisplacementMap`),
  **Instrument Serif** (redaksionele stem), **Archivo** (lyf en koppelvlak).
* Die woordmerk sny homself op die **ink-kas** (`measureText`), nie op die font se
  reëlkas nie, sodat daar geen leë rand bo-oor die letters is nie.

## Mobiel

Onder 860 px word die spoor-afdeling herrangskik na **verhoog → veldrail →
spoorrail → inligting**, met horisontale snap-relings in plaas van drie lang
blokke onder mekaar. Die relings kry `min-width:0` sodat hulle nie die rooster
oopdruk nie.

## Wat die bladsy nie doen nie

Geen pryse, geen voorraadgetalle, geen aftellers, geen resensies, geen tegniese
prestasiebewerings. Alles op die bladsy is ontwerp- en materiaalbedoeling.
