const key='looplet-1.5.1-r1'
const assets=['./','./index.html','./app.webmanifest','./icon-192.png','./icon-512.png']
self.addEventListener('install',e=>e.waitUntil(caches.open(key).then(cache=>cache.addAll(assets))))
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('looplet-')&&k!==key).map(k=>caches.delete(k))))))
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET'||!assets.some(x=>new URL(x,self.registration.scope).href===e.request.url))return
 e.respondWith(fetch(e.request).catch(()=>caches.open(key).then(c=>c.match(e.request))))
})
