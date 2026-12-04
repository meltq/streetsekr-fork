// Inventory panorama routes and, at zoom 14, geotagged candidate image IDs.
import { createRequire } from 'node:module';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const require = createRequire(new URL('../../client/package.json', import.meta.url));
const { VectorTile } = require('@mapbox/vector-tile');
const { default: Pbf } = require('pbf');

const [configPath, outputDirectory, zoomText = '10'] = process.argv.slice(2);
const zoom = Number(zoomText);
const token = process.env.MAPILLARY_ACCESS_TOKEN;
if (!configPath || !outputDirectory || !token || !Number.isInteger(zoom) || zoom < 6 || zoom > 14) {
	throw new Error('Usage with MAPILLARY_ACCESS_TOKEN: node mapillary_coverage.mjs cities.json output-dir [zoom: 6–14]');
}

const cities = JSON.parse(await readFile(configPath, 'utf8'));
const side = 2 ** zoom;
const tiles = new Map();
function tileAt(lng, lat) {
	const r = (lat * Math.PI) / 180;
	return [
		Math.floor(((lng + 180) / 360) * side),
		Math.floor(((1 - Math.asinh(Math.tan(r)) / Math.PI) / 2) * side)
	];
}

for (const city of cities) {
	const [west, south, east, north] = city.bbox;
	const [minX, minY] = tileAt(west, north);
	const [maxX, maxY] = tileAt(east, south);
	for (let x = minX; x <= maxX; x++) {
		for (let y = minY; y <= maxY; y++) {
			const key = `${x}-${y}`;
			if (!tiles.has(key)) tiles.set(key, { x, y, cities: [] });
			tiles.get(key).cities.push(city.name);
		}
	}
}

await mkdir(outputDirectory, { recursive: true });
let count = 0;
for (const [key, tile] of tiles) {
	const path = join(outputDirectory, `${zoom}-${key}.geojson`);
	let features;
	try {
		features = JSON.parse(await readFile(path, 'utf8')).features;
	} catch (error) {
		if (error.code !== 'ENOENT') throw error;

		const url = new URL(`https://tiles.mapillary.com/maps/vtp/mly1_computed_public/2/${zoom}/${tile.x}/${tile.y}/`);
		url.searchParams.set('access_token', token);
		let response;
		try {
			response = await fetch(url, { signal: AbortSignal.timeout(30_000) });
		} catch {
			console.error(`Could not fetch coverage tile ${zoom}/${key}`);
			continue;
		}
		if (!response.ok) {
			console.error(`Coverage tile ${zoom}/${key}: HTTP ${response.status}`);
			if ([401, 403, 429].includes(response.status)) break;
			continue;
		}

		const vector = new VectorTile(new Pbf(new Uint8Array(await response.arrayBuffer())));
		const images = zoom === 14;
		const routes = images ? vector.layers.image : vector.layers.sequence;
		features = [];
		for (let index = 0; index < (routes?.length ?? 0); index++) {
			const route = routes.feature(index);
			if (!route.properties.is_pano || (images && !Number.isSafeInteger(route.properties.id))) continue;
			const feature = route.toGeoJSON(tile.x, tile.y, zoom);
			feature.properties = {
				id: String(route.properties.id),
				sequence: route.properties.sequence_id,
				captured_at: route.properties.captured_at
			};
			features.push(feature);
		}
		await writeFile(path, JSON.stringify({ type: 'FeatureCollection', features }));
	}
	count++;
	console.log(`${count}/${tiles.size} tiles · ${tile.cities.join(', ')} · ${features.length} ${zoom === 14 ? 'panorama images' : 'panorama route segments'}`);
}
