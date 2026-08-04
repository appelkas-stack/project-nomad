# Die Stil Wagter — Klankrigting

Geen tradisionele filmmusiek nie. Die klank moet voel asof die veld dit self gekomponeer het.

Alles word prosedureel gesintetiseer deur `scripts/generate-audio.mjs` — 7 stemme,
48kHz mono, 60s elk. Deterministies: dieselfde saad, dieselfde klank, elke keer.

```bash
npm run audio     # herbou al 7 stemme na public/audio/
```

---

## Die sewe lae

| Stem | Wat dit is | Waar dit leef |
|------|-----------|---------------|
| `drone.wav` | Lae volgehoue toon, F1, ses harmonieke, stadige asemhaling | Oral. Nooit afwesig. Groei van 5% na 40%. |
| `wind.wav` | Gefiltreerde ruis deur droë gras, gelaagde vlae | Oral, sterkste in die grastoneel (14–20s) en die finale wye skoot |
| `insects.wav` | 14 kriekies, elk met eie tempo en draergolf | Bedags vol. Word stil soos die Wagter nader kom. |
| `birds.wav` | Twee roepe. Net twee. | Korhaan by 8s (drie rasperige blaffe). Nagapie by 48s. |
| `breath.wav` | Kudu se uitasem; die Wagter se eie asemhaling | 27–36s (kudu), 36–45s (Wagter), 55.5–58s (laaste asem) |
| `earth.wav` | Voetstappe in stof, 'n tak wat kraak, 'n rimpeling, sub-hartklop | Voetspore 20–27s, kraak by 41.8s, water by 46.5s |
| `string.wav` | Enkele tjello frase. Agt note. Herhaal nooit. | Betree by 45s. Los nooit op nie. |

---

## Die spanningsboog

| Tyd | Wat gebeur |
|-----|-----------|
| 00–20 | Oop, lug, stil. Een kriekie, dan meer. Wind bou. |
| 20–36 | Spanning begin. Sub-hartklop onder die voetspore. Insekte word stil by 31s — dít is die teken. |
| 36–51 | Klimaks sone. Alle klank beheersd maar intens. Die tak kraak by 41.8s — die enigste skerp klank in die film. |
| 51–55 | Alles val weg. Net die drone en asem. Insekte: absoluut nul. |
| **55.0–55.8** | **Absolute stilte.** Elke laag behalwe die tjello word deurgeslaan. Die harde snit na niks. |
| 55.8–60 | Wind en tjello keer terug. Dan die titel. Dan niks. |

---

## Wat nooit

- Geen slagwerk
- Geen orkestrale swelling
- Geen elektroniese baslyn
- Geen Hollywood-oomblik musiek
- Geen versekerde einde nie — die stilte moet ongemaklik mooi wees

---

## Die meng

Die sintetiseerder vorm elke stem reeds in tyd (toneelhekke, vlae, roepplasing).
`src/audio/Soundscape.tsx` is die finale mengdeurgang bo-op dit — dit dra die
spanningsboog oor die hele minuut, en slaan die stilte by 55s deur elke laag
behalwe die tjello se stert.
