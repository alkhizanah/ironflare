// bun tools/environment_review/serve.ts (REVIEW_DIR selects the capture directory)
// Bind only to loopback unless the owner selected a review interface.
import { existsSync, statSync } from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve } from 'node:path'

const dir = resolve(process.env.REVIEW_DIR ?? join(import.meta.dir, '../../zig-out/environment-review/edits323'))
const root = '/real/'
const files = new Map<string, string>()
const info = await Bun.file(join(dir, 'titles.json')).json()
const refs = await Bun.file(join(dir, 'references/index.json')).json()
const views = await Bun.file(join(dir, '../views.txt')).text()
const names = new Map(views.split('\n').map(line => {
    const name = line.split(' ')[0]
    return [name.replaceAll('_', '-'), name]
}))

// Register individual gallery assets. Never expose directory listing or arbitrary paths.
function add(name: string, file: string) {
    if (!existsSync(file) || !Bun.file(file).size) throw Error('Missing review image ' + file)
    files.set(root + name, file)
    return root + name
}

function reference(id: string) {
    const v = refs[id]
    if (!v) throw Error('Missing reference for ' + id)
    // Atlas crops isolate the prop in wide scene photos. Dedicated close-ups
    // already frame the object and can use the original quadrant resolution.
    return {
        label: v.label,
        ref: add('reference-' + id + '.webp', v.quadrant ? v.path : (v.tile || v.path)),
        full: add('detail-' + id + '.webp', v.path),
        source: add('source-' + id + '.png', v.source),
    }
}

type Entry = {id: string, title: string}
const maps = info.changes.map((entry: Entry) => {
    const id = entry.id.replace(/-high$/, '')
    const name = names.get(id)
    if (!name) throw Error('Missing camera for ' + id)
    return {
        id, title: entry.title, ...reference(id),
        b: add('before-' + id + '.png', join(dir, '../before-high', name + '.png')),
        a: add('after-' + id + '.png', join(dir, 'scenes', name + '.png')),
    }
})
const props = info.props.map(({id, title}: Entry) => {
    const n = id.slice(5)
    const shots = ['a', 'b'].map(side => {
        const file = n + '-' + side + '.jpg'
        const retake = join(dir, 'before-retake', file)
        return [
            add('original-' + file, existsSync(retake) ? retake : join(dir, 'before', file)),
            add('current-' + file, join(dir, 'game', file)),
        ]
    })
    const tiers = [0, 1, 2].map(t => add(id + '-' + t + '.webp', join(dir, 'tiers', n + '-' + t + '.webp')))
    return {
        id, title: '#' + n + ' · ' + title, shots, tiers, ...reference(id),
        b: shots[0][0], a: shots[0][1],
        old: add('prior-' + n + '.webp', join(dir, 'compare', n + '-studio.webp')),
    }
})
const pairs = [...maps, ...props]
for (const track of ['forest_race', 'desert_race']) {
    add(track + '.mp4', join(dir, 'motion', track + '-ramp-motion.mp4'))
}
add('Ironflare-After.html', join(homedir(), 'Downloads/Ironflare-After.html'))
const fresh = { headers: { 'Cache-Control': 'no-store' } }
export function serveReview(req: Request) {
    const path = new URL(req.url).pathname
    if (path === '/real') return Response.redirect(new URL(root, req.url), 302)
    if (path === root || path === root + 'index.html') {
        return new Response(Bun.file(join(import.meta.dir, 'gallery.html')), fresh)
    }
    if (path === root + 'pairs.json') {
        // Read publication times on request, since captures get replaced
        // atomically while this server stays live.
        const updated = pairs.map(entry => ({
            ...entry, updated: Math.floor(statSync(files.get(entry.a)!).mtimeMs)
        }))
        return Response.json(updated, fresh)
    }
    const file = files.get(path)
    if (!file || !existsSync(file)) return new Response('Not found', {status: 404})
    return new Response(Bun.file(file), {headers: {'Cache-Control': 'no-cache'}})
}

if (import.meta.main) {
    const server = Bun.serve({
        hostname: process.env.REVIEW_HOST ?? '127.0.0.1',
        port: Number(process.env.REVIEW_PORT ?? 8742),
        fetch: serveReview,
    })
    console.log('Serving', pairs.length, 'comparisons at', server.url + 'real/')
}
