#!/usr/bin/env node
/**
 * APPEL VELD — bou die twee uitsetlêers uit die bron.
 *
 * appel-veld.html is die bron en bly leesbaar: die foto's woon in beelde/ en word
 * hier ingespuit by die <!--BEELDE--> merker as CSS-veranderlikes met data-URI's.
 *
 *   artifact.html  liggaam-alleen (geen doctype/html/head/body) — dit is wat as
 *                  Artifact gepubliseer word, want die Artifact-omhulsel voeg self
 *                  die skelet by.
 *   index.html     volledige dokument om plaaslik oop te maak of staties te bedien.
 */
const fs = require('node:fs')
const path = require('node:path')

const dir = __dirname
const beeldeDir = path.join(dir, 'beelde')

/* Elke beeld is 'n WebP wat as base64 langs die binêre lêer gestoor is, sodat die
   bron in git leesbaar bly en die diff nie 'n enkele reël van 90 kB is nie. */
const BEELDE = [
  ['hero', 'hero.webp.b64'],
  ['terrein', 'terrein.webp.b64'],
  ['produkte', 'produkte.webp.b64'],
  ['hek', 'hek.webp.b64'],
]

const veranderlikes = BEELDE.map(([naam, lêer]) => {
  const pad = path.join(beeldeDir, lêer)
  if (!fs.existsSync(pad)) throw new Error(`ontbrekende beeld: ${pad}`)
  const b64 = fs.readFileSync(pad, 'utf8').replace(/\s+/g, '')
  return `  --b-${naam}:url("data:image/webp;base64,${b64}");`
})

const beeldeBlok = `<style id="beelde">:root{\n${veranderlikes.join('\n')}\n}</style>`

const bron = fs.readFileSync(path.join(dir, 'appel-veld.html'), 'utf8')
if (!bron.includes('<!--BEELDE-->')) throw new Error('merker <!--BEELDE--> ontbreek in appel-veld.html')
const liggaam = bron.replace('<!--BEELDE-->', beeldeBlok)

fs.writeFileSync(path.join(dir, 'artifact.html'), liggaam)

const doc = `<!doctype html>
<html lang="af">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { color-scheme: light dark; }
  body { margin: 0; font: 14px system-ui, sans-serif; background: #fff; }
  img { max-width: 100%; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
${liggaam}
</body>
</html>
`

fs.writeFileSync(path.join(dir, 'index.html'), doc)

const kB = (s) => (s.length / 1024).toFixed(1)
console.log(`artifact.html ${kB(liggaam)} kB  ·  index.html ${kB(doc)} kB`)
