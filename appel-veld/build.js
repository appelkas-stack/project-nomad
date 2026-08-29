#!/usr/bin/env node
/**
 * APPEL VELD — wraps the artifact-ready body file into a standalone HTML document.
 *
 * appel-veld.html is authored without <!doctype>/<html>/<head>/<body> so the same
 * file can be published directly as an Artifact. This emits index.html for opening
 * straight off disk or serving statically.
 */
const fs = require('node:fs')
const path = require('node:path')

const dir = __dirname
const body = fs.readFileSync(path.join(dir, 'appel-veld.html'), 'utf8')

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
${body}
</body>
</html>
`

fs.writeFileSync(path.join(dir, 'index.html'), doc)
console.log(`index.html geskryf — ${(doc.length / 1024).toFixed(1)} kB`)
