import {build} from 'esbuild'
import {readFile,writeFile} from 'node:fs/promises'
const output=await build({
  entryPoints:['main.jsx'],bundle:true,minify:true,format:'esm',
  outdir:'dist',entryNames:'[name]-[hash]',metafile:true,
  define:{'process.env.NODE_ENV':'"production"'}
})
const files=Object.keys(output.metafile.outputs)
const asset=ext=>'/'+files.find(p=>p.endsWith(ext)).slice(5)
const html=(await readFile('index.html','utf8')).replace('/main.jsx',asset('.js'))
  .replace('<title>', '<link rel="stylesheet" href="'+asset('.css')+'"><title>')
await writeFile('dist/index.html',html)
console.log(files)
