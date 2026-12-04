import { open } from 'node:fs/promises';
import { Readable } from 'node:stream';
import { error } from '@sveltejs/kit';
import { catalogPanorama } from '../../../../server/catalog.js';

/** @type {import('./$types').RequestHandler} */
export async function GET({ params }) {
	const image = catalogPanorama(params.id);
	if (!image) error(404, 'Panorama not found');
	if (!image.path) {
		const response = await fetch(image.imageUrl, {
			redirect: 'error',
			signal: AbortSignal.timeout(15000)
		}).catch(() => null);
		const type = response?.headers.get('Content-Type');
		if (!response?.ok || !response.body || !type?.startsWith('image/')) {
			error(502, 'Hosted panorama unavailable');
		}
		return new Response(response.body, {
			headers: { 'Content-Type': type, 'Cache-Control': 'private, max-age=300' }
		});
	}
	if (!image.contentType) error(404, 'Panorama not found');
	const file = await open(image.path, 'r').catch((cause) => {
		if (cause.code === 'ENOENT') error(404, 'Panorama file not found');
		throw cause;
	});
	return new Response(
		/** @type {ReadableStream} */ (
			/** @type {unknown} */ (Readable.toWeb(file.createReadStream()))
		),
		{
			headers: { 'Content-Type': image.contentType, 'Cache-Control': 'no-cache' }
		}
	);
}
