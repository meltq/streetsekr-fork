import type { Map } from 'leaflet';
import { setWorkerUrl, type TransformStyleFunction } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { maplibreGL } from '@maplibre/maplibre-gl-leaflet';
import 'maplibre-gl/dist/maplibre-gl.css';
import { addCityLabels } from './city-labels';

// Vite bundles the renderer and worker separately. Give MapLibre the emitted URL.
setWorkerUrl(workerUrl);

// Keep road shields, which display route numbers. Named features use only
// the English field, with empty text where the tiles have no English name.
const englishLabels: TransformStyleFunction = (_previous, style) => ({
	...style,
	layers: style.layers
		.filter(
			(layer) =>
				!['label_city', 'label_city_capital', 'label_town', 'label_village'].includes(layer.id)
		)
		.map((layer) => {
			if (layer.type !== 'symbol' || !layer.layout?.['text-field'] || layer.id.includes('shield')) {
				return layer;
			}

			return {
				...layer,
				layout: {
					...layer.layout,
					'text-field': ['coalesce', ['get', 'name_en'], ['get', 'name:en'], '']
				}
			};
		})
});

export function addEnglishBasemap(map: Map) {
	maplibreGL({
		style: 'https://tiles.openfreemap.org/styles/liberty',
		interactive: false,
		transformStyle: englishLabels
	}).addTo(map);
	addCityLabels(map);
}
