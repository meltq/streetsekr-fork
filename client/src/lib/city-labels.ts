import { divIcon, layerGroup, marker, type Map } from 'leaflet';
import cities from './data/cities.json';

// Dataset order puts places with the lowest minimum zoom and largest populations first.
const places = cities as [name: string, lat: number, lng: number, minZoom: number][];

export function addCityLabels(map: Map) {
	const pane = map.createPane('cityLabels');
	pane.style.zIndex = '350';
	pane.style.pointerEvents = 'none';
	const layer = layerGroup().addTo(map);

	function render() {
		layer.clearLayers();
		const zoom = map.getZoom();
		const bounds = map.getBounds();
		const center = map.getCenter();
		const size = map.getSize();
		const occupied: { x: number; y: number; width: number }[] = [];

		for (const [name, lat, lng, minZoom] of places) {
			if (minZoom > zoom + 0.5) break;
			const wrappedLng = lng + 360 * Math.round((center.lng - lng) / 360);
			const position: [number, number] = [lat, wrappedLng];
			if (!bounds.contains(position)) continue;

			const { x, y } = map.latLngToContainerPoint(position);
			const width = Math.max(24, name.length * 7 + 8);
			if (x + width > size.x || y < 8 || y > size.y - 8) continue;
			if (
				occupied.some(
					(label) => Math.abs(label.y - y) < 15 && x < label.x + label.width && x + width > label.x
				)
			)
				continue;

			occupied.push({ x, y, width });
			const text = document.createElement('span');
			text.textContent = name;
			marker(position, {
				pane: 'cityLabels',
				interactive: false,
				keyboard: false,
				icon: divIcon({
					className: 'city-label',
					html: text,
					iconAnchor: [2, 7],
					iconSize: [width, 14]
				})
			}).addTo(layer);
		}
	}

	map.on('moveend resize', render);
	layer.on('remove', () => map.off('moveend resize', render));
	render();
}
