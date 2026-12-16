# 🪰 Erfenis-Radar

**Jou persoonlike radar vir skaars erfenisstukke.** Erfenis-Radar hou Suid-Afrikaanse veilinghuise,
antiekwinkels, bob shop, Gumtree, eBay, Britse veilings en die nuus dop. Die oomblik dat iets
waardevols verskyn (Kruger ponde, ZAR-munte, Kruger- of Churchill-briewe, Boereoorlog-items,
Voortrekker-Bybels, Pierneef …), kry jy 'n boodskap op jou foon. Soos 'n vlieg op 'n drol.

---

## 🚀 Begin in 3 stappe

1. **Installeer Python** (eenmalig): <https://www.python.org/downloads/>
   *Windows: merk die blokkie **"Add python.exe to PATH"** tydens die installering.*
2. **Dubbelkliek op `BEGIN_RADAR.bat`** (Windows) of `begin_radar.sh` (Mac/Linux).
   Die eerste keer neem dit een minuut. Jou blaaier maak die kontrolepaneel oop
   by **<http://localhost:8765>**.
3. **Koppel jou foon** onder ⚙️ *Instellings → Telegram*. Volg die 5 stappe op die skerm.

Los die swart venster oop: so lank as dit oop is, skandeer die radar elke 15 minute.

## 📱 Wat jy op jou foon kry

```
🔥 WARM VONDS  (telling 16)
Lot 101: 1898 ZAR Single 9 Pond, NGC MS62
💰 R 450 000
🏛 Russell Kaplan Auctioneers
🔎 ZAR-munte & Kruger ponde · single 9, ngc, ms6*
👉 Maak oop
```

* **🔥 Warm** (telling 11+): kom altyd deur, ook in jou stil ure.
* **⭐ Nuwe vonds** (telling 7+): kom dadelik deur (of die oggend, as stil ure aan is).
* Alles vanaf telling 4 wys op die paneel.
* Onder elke boodskap is knoppies **⭐ Merk** en **✕ Verberg**: tik en dis gedoen.

## 📲 Op jou iPhone

Daar is twee maniere, en hulle werk saam:

### 1. Telegram-opdragte: werk oral (ook weg van die huis)

Stel eers Telegram op (Instellings → Telegram, 5 minute). Dan kan jy vir jou bot tik:

| Opdrag | Wat dit doen |
|---|---|
| `/warm` | Wys net die warm vondste 🔥 |
| `/nuut` | Die nuutste vondste |
| `/gemerk` | Jou ⭐ gemerkte stukke |
| `/soek kruger brief` | Soek in al die vondste (of tik net die woorde) |
| `/status` | Hoe gaan dit met die radar? Watter bronne het probleme? |
| `/skandeer` | Skandeer nou dadelik |
| `/voeg https://…` | Hou 'n nuwe veiling of winkel dop |
| `/woord voortrekker kis` | Laat die radar ook na hierdie woorde soek |
| `/stil` | Stil ure in die nag aan of af |
| `/app` | Kry die skakel om die app op jou iPhone te sit |

💡 **Kortpad:** sien jy 'n werf in Safari wat die radar moet dophou? Tik **Deel** → **Telegram** → kies
jou bot. Die radar voeg dit self by en laat weet jou.

Die bot antwoord net vir *jou* Telegram-gesprek. Ander mense wat jou bot vind, kry niks.

### 2. Die volle paneel as 'n app op jou tuisskerm (dieselfde Wi-Fi)

1. Op die rekenaar: **Instellings → 📲 Gebruik op jou iPhone** → merk **Foon-toegang aan**.
   *Windows vra dalk of Python op die netwerk mag kommunikeer: kies **Allow / Toelaat**
   (privaat netwerk).*
2. Maak jou iPhone se **Kamera** oop en rig dit op die QR-kode. Tik die skakel.
3. In Safari: **Deel** → **Voeg by tuisskerm** → **Voeg by**. Nou het jy 'n 📡 Radar-app.
4. Vra die app 'n PIN, tik die 6 syfers wat op die rekenaar wys (een keer).

Veiligheid: net jou rekenaar kom sonder sleutel in. 'n Foon moet die QR-kode skandeer of die PIN
ken; na 8 verkeerde PINs is daardie toestel 15 minute uitgesluit. Foon verloor? Druk
**🔑 Nuwe PIN & sleutel** en alle fone moet weer koppel. Skakel foon-toegang af, en die paneel
luister weer net op die rekenaar.

**Weg van die huis met die volle paneel?** Installeer die gratis **Tailscale**-app op die rekenaar
en op die iPhone (dieselfde rekening). Gebruik dan die rekenaar se Tailscale-adres, bv.
`http://100.x.y.z:8765`, met dieselfde PIN. Moenie die poort op jou router oopmaak nie: Tailscale is
veiliger.

*Onthou:* die radar loop op jou rekenaar. Is die rekenaar af of slaap dit, dan is daar geen nuwe
vondste of Telegram-antwoorde nie. Stel die rekenaar se slaapmodus op "nooit" terwyl dit
ingeprop is, of gebruik die wolk-opsie hieronder vir boodskappe.

## 🧠 Hoe besluit die radar wat waardevol is?

Die radar het 'n ingeboude **kennisbank** met 10 onderwerpe en meer as 300 sleutelwoorde in Afrikaans,
Engels en Nederlands:

| Onderwerp | Voorbeelde van wat dit soek |
|---|---|
| 🪙 ZAR-munte & Kruger ponde | Single 9, Veldpond, Burgerspond, Sammy Marks-tickey, dubbel-as, Te Velde-note, Griqua-tokens |
| 👴 Paul Kruger | S.J.P. Kruger, Oom Paul, handtekeninge, briewe, Bybels, pype |
| 🐂 Retief & Voortrekkers | Piet Retief, Dingane, Bloedrivier, Pretorius, Maritz, Voortrekker-kiste |
| 🎖 Anglo-Boereoorlog | QSA/KSA, Boer POW-snywerk, ZARPS, Staatsartillerie, Mafeking/Ladysmith-beleg, De Wet, De la Rey |
| 🎩 Winston Churchill | Getekende briewe, *London to Ladysmith*, ontsnapping uit Pretoria |
| ⚔️ Britse oorloglegendes | Baden-Powell, Roberts, Kitchener, Victoria Cross, Rorke's Drift, Nelson |
| 📖 Bybels & ou boeke | Statebybel, kanselbybels, familiebybels, 1933 Afrikaanse Bybel, Hugenote-Bybels |
| ✉️ Dokumente, seëls & papiergeld | ZAR-dokumente, Stellaland, Mafeking "blueprints", beleg-note |
| 🖼 SA-meesters (kuns) | Pierneef, Irma Stern, Laubser, Sekoto, Baines, Van Wouw, Wenning |
| 🪑 Kaapse antiek & silwer | Kaapse silwer, stinkhout, jonkmanskas, wakis, VOC |

**Die telling** = die beste sleutelwoord se punte + bonusse vir ekstra treffers, "versterkers"
(*handtekening, brief, NGC, provenance, boedel*) en 'n ou jaartal (1600–1910),
**minus** strafpunte vir *replika, restrike, reproduction, giclée, paperback* ens.

Dit verstaan "valse vriende": *Churchill China*-teekoppies, die *Kruger-wildtuin*,
*Krugerrande*, *Nelson Mandela* en *Kitchener, Ontario* word geïgnoreer.

Jy kan alles self verander onder 📜 **My soeklys**: sleutelwoorde byvoeg, punte gee
(`veldpond = 10`) of hele onderwerpe byvoeg (bv. "Jan Smuts").

## 🏛 Bronne

Die radar begin met 23 bronne, waaronder:

* **Nuus:** Google Nuus (SA en VK), Bing Nuus, en veilinghuis-persberigte (bv. Bassani se muntveilings)
* **Aanlyn markte:** bob shop, Gumtree (*elke* nuwe advertensie in Antiek & Versamelstukke), eBay, eBay UK
* **Veilinghuise:** Russell Kaplan (en BidLive), Old Johannesburg Warehouse, Strauss & Co, Aspire,
  Stephan Welz & Co, 5th Avenue, Ashbey's, Claremart, Bernardi, Rudd's, Antiquarian Auctions,
  the-saleroom (honderde Britse huise) en Noonans

**Voeg enige webwerf by met een klik:** plak die adres by 🏛 *Bronne → Slim byvoeg*. Die radar
vind self uit of dit 'n Shopify-winkel, 'n WooCommerce-winkel, 'n RSS-voer of 'n gewone bladsy is.

> **Eerlik:** hierdie bronne kon nie vooraf van die bou-omgewing af getoets word nie (die webwerwe
> was nie bereikbaar daarvandaan nie). Die eerste skandering op jou rekenaar wys by elke bron 🟢 of 🔴.
> As 'n webwerf outomatiese besoeke blokkeer of sy adres verander het, skakel dit af of plak 'n
> beter adres (bv. die bladsy met hul *nuutste lotte*).

### 🌍 Die hele internet: Google Alerts

1. Gaan na <https://www.google.com/alerts> en tik bv. `"Kruger pond" OR "Veldpond"`.
2. Klik *Wys opsies* → **Lewer aan: RSS-voer** → *Skep waarskuwing*.
3. Klik regs op die RSS-ikoon → *Kopieer skakel*, en plak dit by **Bronne → Slim byvoeg**.

## 🔄 Hoe dit "self opdateer"

* **Skandeer aanhoudend** volgens skedule, met elke bron op sy eie interval.
* **Herbereken alles** sodra jy jou soeklys verander. Ou items wat nou eers pas, wys op die paneel,
  maar stuur nie 'n boodskap nie, want hulle is nie nuut op die webwerf nie.
* **Ontdek nuwe bronne:** veilinghuise wat in nuusberigte oor jou onderwerpe opduik, word onder
  *Bronne → Nuwe bronne ontdek* voorgestel.
* **Bron-gesondheid:** as 'n bron wat gewerk het 3 keer misluk, kry jy een waarskuwing.
* **Program-opdaterings:** as die gids met `git` afgelaai is, haal `BEGIN_RADAR` elke keer die
  nuutste weergawe. Nuwe onderwerpe en bronne in 'n opdatering word by jou lys gevoeg, maar dié wat
  jy verwyder het, bly weg.

## ☁️ 24/7 in die wolk (opsioneel)

Wil jy boodskappe kry selfs as jou rekenaar af is? Gebruik GitHub Actions. Sien
[`wolk/erfenis-radar.yml`](wolk/erfenis-radar.yml) vir die stappe: kopieer die lêer, voeg jou
Telegram-token as "Secret" by, en klaar. Dit is gratis vir 'n publieke repo. Vir 'n privaat repo is
elke 2 uur binne die gratis minute.
*Let wel:* sommige webwerwe blokkeer wolk-bedieners. Die beste is 'n ou skootrekenaar of 'n
Raspberry Pi by die huis wat permanent aan is.

## ⚠️ Beskerm jouself (lees dit!)

* **Vervalsings:** vals Kruger ponde (bv. die 1968 "Kruger-miljoene") en vals 1895 ZAR-halfponde is
  gedokumenteer. Koop skaars munte gegradeer (NGC/PCGS) of laat dit eers onafhanklik waardeer.
  Vir handtekeninge (Churchill, Kruger): vra vir herkoms en 'n sertifikaat van 'n erkende kenner.
* **Koste bo die hamerprys:** SA-veilings hef gewoonlik 'n koperspremie van 10–20% plus BTW.
* **Uitvoer:** erfenisvoorwerpe mag nie sonder 'n **SAHRA-permit** uit Suid-Afrika uitgevoer word
  nie (Wet op Nasionale Erfenishulpbronne 25 van 1999, artikel 32).
* **Vuurwapens** (bv. ZAR- of OVS-Mausers) vereis 'n lisensie of 'n amptelike deaktiveringsertifikaat.
* **Wees 'n goeie gas:** die radar wag tussen besoeke aan dieselfde werf en respekteer elke werf
  se `robots.txt`. Moenie die intervalle te kort stel nie, anders kan webwerwe jou blokkeer.

## 🛠 Vir die tegnies-geneigdes

```bash
python -m radar                     # paneel + agtergrond-skandering
python -m radar skandeer            # een skandering (bv. vir cron)
python -m radar toets https://…     # wys wat die radar op 'n bladsy sien, met tellings
python -m unittest discover -s toetse -t .   # toetse
```

Jou data (soeklys, bronne, instellings en databasis) is in die `data/`-gids. Maak 'n rugsteun
daarvan as jy na 'n ander rekenaar skuif. Die kontrolepaneel luister net op jou eie rekenaar
(127.0.0.1). Dit luister net op die plaaslike netwerk (0.0.0.0) as jy **Foon-toegang** aanskakel,
en dan net met die QR-sleutel of PIN. Die verbinding op jou Wi-Fi is gewone `http`, so gebruik
dit op jou eie huisnetwerk, nie op openbare Wi-Fi nie (gebruik daar Telegram of Tailscale).
