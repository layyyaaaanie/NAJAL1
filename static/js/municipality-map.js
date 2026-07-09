/* Leaflet rendering is a browser-only mapping library with no Python
   equivalent. This file only draws the map and forwards marker clicks to
   the Flask recommendation endpoint — the tree/irrigation scoring itself
   runs in services/neighborhoods.py. */

const needColor = { high: '#B3432E', mid: '#D9A441', low: '#4C7A45' };
const markersById = {};
let leafletMap = null;

function initRealMap() {
  leafletMap = L.map('realMap', { scrollWheelZoom: false }).setView([26.328, 43.975], 12);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 18,
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(leafletMap);

  const bounds = [];
  window.NAJAL_NEIGHBORHOODS.forEach((n) => {
    const marker = L.circleMarker([n.lat, n.lon], {
      radius: 15,
      fillColor: needColor[n.category],
      fillOpacity: 0.9,
      color: '#fff',
      weight: 2,
    }).addTo(leafletMap);
    marker.on('click', () => selectDistrict(n.id));
    markersById[n.id] = marker;
    bounds.push([n.lat, n.lon]);
  });
  leafletMap.fitBounds(bounds, { padding: [35, 35] });
  setTimeout(() => leafletMap.invalidateSize(), 150);
}
window.addEventListener('resize', () => { if (leafletMap) leafletMap.invalidateSize(); });

function renderChipsHTML(rec) {
  return `
    <div class="rec-chips">
      <span class="chip">📍 ${rec.location}</span>
      <span class="chip">🌳 ${rec.tree}</span>
      <span class="chip">💧 ${rec.irrigation_method}</span>
      <span class="chip">🗓️ ${rec.schedule}</span>
    </div>
    <div class="rec-confidence">🤖 ${rec.confidence}%</div>
  `;
}

async function selectDistrict(districtId) {
  Object.entries(markersById).forEach(([id, m]) => {
    m.setStyle(id === districtId ? { weight: 3, color: '#26332C' } : { weight: 2, color: '#fff' });
  });

  const url = window.NAJAL_RECOMMENDATION_URL_BASE.replace('__ID__', districtId);
  const res = await fetch(url);
  const data = await res.json();

  const mapDetail = document.getElementById('mapDetail');
  mapDetail.innerHTML = `
    <div class="map-detail-content">
      <div class="dd-top">
        <h3>${data.district.name}</h3>
        <span class="need-tag ${data.district.category}">${data.need_tag_label}</span>
      </div>
      <p class="green-count-note">🌳 ${data.district.green_count} عنصر أخضر قريب</p>
      ${renderChipsHTML(data.recommendation)}
    </div>
  `;
}

initRealMap();
