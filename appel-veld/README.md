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

---

## Tipografie — VELDBOEK

Twee families, drie woff2-lêers, 92.5 kB latyn. Dit vervang Anton + Instrument
Serif + Archivo se ses lêers en 162.7 kB.

Die reël, in een sin:

> Die **merk** besit ornament, hoofletters en maksimum ink.
> **Fraunces** besit sinsvorm en gaan nooit bo 700 nie.
> **Archivo** besit elke hoofletter op die blad — altyd klein, altyd gespasieer.

| Rol | Gesig |
|---|---|
| Hero-antwoord | Fraunces 700, sinsvorm |
| Alle afdelingskoppe, sluitreël | Fraunces 600, sinsvorm |
| Redaksionele stem (vraag, aanhaling, terreinreël, telwoorde) | Fraunces kursief 500 |
| Alles anders — lyf, etikette, knoppies, nav, spesifikasies | Archivo 400/500/600 |

**Waarom Fraunces.** Die werklike woordmerk is 'n swaar, verweerde
hand-geletterde showcard-kapitaal — vet gehakte serifs, balterminale, bolvormige
komme. Dit is Windsor/Cooper-gebied, en Fraunces is 'n egte familielid daarvan
eerder as 'n bewering daaroor. Anton was 'n gratis Impact-kloon: die swakste
skakel op 'n blad wat andersins duur probeer lyk.

**Waarom sinsvorm.** Swaar hoofletters langs 'n merk wat self effektief
hoofletters is, is presies wat die ou hero na twee maatskappye laat lyk het.

**Wat gepen is en hoekom.** `opsz` is op 72 gepen en `SOFT`/`WONK` op 0. Fraunces
se `WONK`-verstek is 1.0 — die herkenbare skewe tekening is wat jy *per ongeluk*
kry. Hier kan dit glad nie aangeskakel word nie, wat die anti-pastiche-beheer is.
Die kursief is 'n gepende statiese snit (`opsz 24 / wght 500`) sonder `fvar`.

**Een reëlhoogte in plaas van vyf.** `--lead-display:1.02` vervang .84/.90/.92/
.95/.98. Fraunces 600 se ink bots onder .9885em, so 1.02 gee 0.0315em speling.

> **Reël vir toekomstige kopie:** 'n beklemtoonde **hoofletter** (Ê Ë Ô Û Á) reik
> tot .8942em bo die basislyn. Sit een in 'n vertoonstring en `--lead-display`
> moet 1.15 word. Geen huidige vertoonstring het een nie.

**Wat dit reggemaak het.** Die sluitreël, "Die hek staan oop.", het by 390px oor
twee reëls gewikkel en teen 'n reëlhoogte onder Anton se botspunt gebots. Dit meet
nou 331px in 353.2px en pas op **een** reël. Lopende sinne wat by die
UI-etiketgrootte gesit het (11.6px op mobiel) is na `--step-s` (14.06px) geskuif.
`--taupe-dim` was #5E5B51 = 2.89:1 op die grond, onder selfs die 3:1-vloer vir
groot teks; dit is nou #8A8474 = 5.26:1.

**Die versteekte val.** Drie SVG-`<text>`-nodes en een `ctx.font` het die familie
as 'n *aanbiedingsattribuut* hardgekodeer (`font-family="Anton, Impact,
sans-serif"`), waar geen CSS-veranderlike bykom nie. Laat val Anton uit die
skakel sonder om dié vier te verander, en die hangkaartjie en die buikband — op
die produkkunswerk self — word in letterlike Impact geteken.

**Wat om dop te hou.** Fraunces is modieus; dit sal vinniger dateer as 'n neutrale
gesig. Literata 600 is die lewende alternatief as dit ooit so voel. En die koppe
verloor kaphoogte: Anton se kap is .8594em teen Fraunces se .7000em, so by
dieselfde puntgrootte lyk hulle kleiner. As die gehegtheid aan Anton eintlik 'n
gehegtheid aan blote grootte was, sal dit soos 'n terugtrek lees.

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
