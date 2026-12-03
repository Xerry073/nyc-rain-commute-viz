// 零依赖静态服务器：直接托管 web/dist，双击「启动演示.cmd」即可打开。
// /data/*.json 先找 dist/data（打包后的自包含副本），找不到再回落到 web/public/data，
// 避免新增数据文件忘了拷进 dist 时整页报「数据未就绪」。
import { createServer } from 'node:http'
import { readFile, stat } from 'node:fs/promises'
import { extname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = fileURLToPath(new URL('.', import.meta.url))
const root = resolve(here, 'dist')
const publicData = resolve(here, 'public', 'data')
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
}

const exists = async (p) => {
  try {
    const s = await stat(p)
    return s.isFile() ? s : null
  } catch {
    return null
  }
}

let port = Number(process.env.PORT || 4173)

const server = createServer(async (req, res) => {
  try {
    const url = decodeURIComponent((req.url || '/').split('?')[0])
    const rel = url === '/' ? 'index.html' : url.replace(/^\/+/, '')
    let path = join(root, rel)
    if (!path.startsWith(root)) {
      res.writeHead(403).end('forbidden')
      return
    }
    let info = await exists(path)
    if (!info && rel.startsWith('data/')) {
      const fallback = join(publicData, rel.slice('data/'.length))
      if (fallback.startsWith(publicData)) info = await exists(fallback)
      if (info) path = fallback
    }
    if (!info) {
      // 带扩展名的请求（js/css/json/图片）缺失就明确 404，不要回 SPA，否则 fetch 会拿到 HTML
      if (extname(rel)) {
        res.writeHead(404, { 'Content-Type': 'application/json; charset=utf-8' })
        res.end(JSON.stringify({ error: 'not found', path: rel }))
        return
      }
      path = join(root, 'index.html')
      info = await exists(path)
    }
    const body = await readFile(path)
    res.writeHead(200, {
      'Content-Type': MIME[extname(path).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': 'no-cache',
    })
    res.end(body)
  } catch (err) {
    res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' })
    res.end(String(err))
  }
})

server.on('error', (err) => {
  if (err.code === 'EADDRINUSE' && port < 4180) {
    server.listen(++port, '127.0.0.1')
    return
  }
  console.error(err)
  process.exit(1)
})

server.listen(port, '127.0.0.1', () => {
  console.log(`可视化演示已启动：http://127.0.0.1:${port}/`)
})
