(() => {
  const map = L.map('map', { scrollWheelZoom: false, zoomControl: false }).setView([42.30, -72.62], 10);
  L.control.zoom({ position: 'topright' }).addTo(map);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(map);
  const markers = L.layerGroup().addTo(map);
  const routeFilter = document.querySelector('#route-filter');
  const routeList = document.querySelector('#route-list');
  const empty = document.querySelector('#map-empty');
  let currentVehicles = [];
  let lastFetched = null;

  const fmtTime = (seconds) => new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(seconds * 1000));
  const routeName = (id) => id ? `Route ${id}` : 'Route not reported';

  function render(data) {
    currentVehicles = data.vehicles || [];
    lastFetched = data.fetched_at || Math.floor(Date.now() / 1000);
    document.querySelector('#vehicle-count').textContent = currentVehicles.length.toLocaleString();
    document.querySelector('#vehicle-caption').textContent = currentVehicles.length ? 'Vehicles currently reporting' : 'No vehicles reporting right now';
    document.querySelector('#last-updated').textContent = fmtTime(lastFetched);
    document.querySelector('#feed-label').textContent = 'PVTA feed · live';

    const grouped = new Map();
    for (const vehicle of currentVehicles) {
      const id = vehicle.route_id || 'unknown';
      grouped.set(id, (grouped.get(id) || 0) + 1);
    }
    const routes = [...grouped.entries()].sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true }));
    document.querySelector('#route-count').textContent = routes.filter(([id]) => id !== 'unknown').length.toLocaleString();
    // Rebuilding the options resets the dropdown, so keep the rider's route selected across refreshes.
    const previousRoute = routeFilter.value;
    routeFilter.innerHTML = '<option value="all">All routes</option>' + routes.filter(([id]) => id !== 'unknown').map(([id]) => `<option value="${escapeHtml(id)}">${escapeHtml(routeName(id))}</option>`).join('');
    if ([...routeFilter.options].some(option => option.value === previousRoute)) routeFilter.value = previousRoute;
    renderMap(false);
    renderRoutes(routes);
  }

  // fitToRoute is true only when the rider picks a route, so a background refresh never moves the map under them.
  function renderMap(fitToRoute = true) {
    markers.clearLayers();
    const selected = routeFilter.value;
    const visible = currentVehicles.filter(v => selected === 'all' || v.route_id === selected);
    for (const v of visible) {
      const icon = L.divIcon({ className: '', html: `<div class="bus-marker" style="--bearing:${Number(v.bearing) || 0}deg"><div>▲</div></div>`, iconSize: [30, 30], iconAnchor: [15, 15] });
      const marker = L.marker([v.lat, v.lon], { icon });
      const age = v.timestamp ? `${Math.max(0, Math.round(Date.now() / 1000 - v.timestamp))} sec ago` : 'time not provided';
      marker.bindPopup(`<strong>${escapeHtml(routeName(v.route_id))}</strong><br>Vehicle ${escapeHtml(v.id || 'unknown')}<br>Reported ${escapeHtml(age)}`);
      markers.addLayer(marker);
    }
    empty.classList.toggle('visible', currentVehicles.length === 0);
    if (fitToRoute && visible.length && selected !== 'all') {
      const bounds = L.latLngBounds(visible.map(v => [v.lat, v.lon]));
      map.fitBounds(bounds.pad(.18), { maxZoom: 13 });
    } else if (visible.length && map.getZoom() < 8) {
      map.setView([42.30, -72.62], 10);
    }
  }

  function renderRoutes(routes) {
    const known = routes.filter(([id]) => id !== 'unknown');
    document.querySelector('#list-count').textContent = `${known.length} ROUTES`;
    if (!known.length) {
      routeList.innerHTML = '<div class="empty-row">No route IDs are present in the current live snapshot.</div>';
      return;
    }
    routeList.innerHTML = known.slice(0, 8).map(([id, count]) => `<div class="route-row"><span class="route-code">${escapeHtml(id)}</span><div><div class="route-name">${escapeHtml(routeName(id))}</div><div class="route-detail">Currently reporting</div></div><span class="route-buses"><i></i>${count} ${count === 1 ? 'bus' : 'buses'}</span></div>`).join('');
    if (known.length > 8) routeList.insertAdjacentHTML('beforeend', `<div class="empty-row">+ ${known.length - 8} more active routes</div>`);
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  }

  async function refresh() {
    const button = document.querySelector('#refresh-button');
    button.disabled = true;
    document.querySelector('#feed-label').textContent = 'Refreshing PVTA feed';
    try {
      const response = await fetch('/api/vehicles', { headers: { Accept: 'application/json' }, cache: 'no-store' });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || `Feed returned ${response.status}`);
      render(data);
    } catch (error) {
      document.querySelector('#feed-label').textContent = 'PVTA feed unavailable';
      document.querySelector('#vehicle-caption').textContent = error.message || 'Could not load live positions';
      empty.classList.add('visible');
      routeList.innerHTML = '<div class="empty-row">Live route data is temporarily unavailable. Try again shortly.</div>';
      document.querySelector('#last-updated').textContent = 'unavailable';
    } finally {
      button.disabled = false;
    }
  }

  routeFilter.addEventListener('change', () => renderMap(true));
  document.querySelector('#refresh-button').addEventListener('click', refresh);
  document.querySelector('#retry-button').addEventListener('click', refresh);
  document.querySelector('#locate-button').addEventListener('click', () => map.setView([42.30, -72.62], 10));
  refresh();
  window.setInterval(refresh, 30_000);
})();
