import { readFileSync } from 'node:fs';
import { extname, dirname, resolve } from 'node:path';
import { randomInt } from 'node:crypto';
import { booleanPointInPolygon } from '@turf/turf';

/** @typedef {{id: string, location: [number, number], imageUrl: string, attribution?: string, licenseUrl?: string}} CuratedRound */
/** @typedef {CuratedRound & {path?: string, contentType?: string}} CatalogEntry */
/** @typedef {CuratedRound | import('./panoramax/types.js').RoundPoint} RoundPoint */

/** @type {Record<string, string>} */
const contentTypes = {
	'.jpg': 'image/jpeg',
	'.jpeg': 'image/jpeg',
	'.png': 'image/png',
	'.webp': 'image/webp'
};

/** @param {string} filename @returns {CatalogEntry[]} */
function loadCatalog(filename) {
	const rows = JSON.parse(readFileSync(filename, 'utf8'));
	if (!Array.isArray(rows) || rows.length === 0)
		throw new Error('Panorama catalog must be a nonempty array');
	const ids = new Set();
	return rows.map(({ id, location, imageUrl, localPath, attribution, licenseUrl }) => {
		if (typeof id !== 'string' || !/^[a-zA-Z0-9_-]+$/.test(id) || ids.has(id)) {
			throw new Error('Each panorama needs a unique URL-safe ID');
		}
		ids.add(id);
		if (
			!Array.isArray(location) ||
			location.length !== 2 ||
			!location.every(Number.isFinite) ||
			Math.abs(location[0]) > 180 ||
			Math.abs(location[1]) > 90
		) {
			throw new Error(`Invalid [longitude, latitude] for panorama ${id}`);
		}
		if (Boolean(imageUrl) === Boolean(localPath)) {
			throw new Error(`Provide exactly one of imageUrl and localPath for panorama ${id}`);
		}
		if (licenseUrl && !['http:', 'https:'].includes(new URL(licenseUrl).protocol)) {
			throw new Error(`Invalid license URL for panorama ${id}`);
		}
		const coordinates = /** @type {[number, number]} */ (location);
		if (localPath) {
			const path = resolve(dirname(filename), localPath);
			const contentType = contentTypes[extname(path).toLowerCase()];
			if (!contentType) throw new Error(`Unsupported local image format for panorama ${id}`);
			return {
				id,
				location: coordinates,
				imageUrl: `/panoramas/${id}`,
				path,
				contentType,
				attribution,
				licenseUrl
			};
		}
		const url = new URL(imageUrl);
		if (!['http:', 'https:'].includes(url.protocol))
			throw new Error(`Invalid image URL for panorama ${id}`);
		return { id, location: coordinates, imageUrl: url.href, attribution, licenseUrl };
	});
}

const filename = process.env.STREETSEEKR_PANORAMA_CATALOG ?? 'server/r2-panoramas.json';
const catalog = filename ? loadCatalog(filename) : null;

/** @param {string} id */
export function catalogPanorama(id) {
	return catalog?.find((entry) => entry.id === id);
}

/** @param {import('geojson').Feature | null} polygon @param {number} count */
export function curatedRounds(polygon, count) {
	if (!catalog) return null;
	const pool = catalog.filter(
		({ location }) =>
			!polygon ||
			booleanPointInPolygon(
				location,
				/** @type {import('geojson').Feature<import('geojson').Polygon | import('geojson').MultiPolygon>} */ (
					polygon
				)
			)
	);
	const size = Math.min(count, pool.length);
	for (let index = 0; index < size; index++) {
		const next = randomInt(index, pool.length);
		[pool[index], pool[next]] = [pool[next], pool[index]];
	}
	return pool.slice(0, size);
}

/** @param {RoundPoint} round */
export function publicPanorama(round) {
	if ('imageUrl' in round) {
		return {
			id: round.id,
			imageUrl: round.imageUrl,
			attribution: round.attribution,
			licenseUrl: round.licenseUrl
		};
	}
	return {
		id: round.id,
		collectionId: round.collectionId,
		sequenceId: round.sequenceId,
		viewerBaseUrl: round.viewerBaseUrl
	};
}
