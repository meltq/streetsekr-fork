<script lang="ts">
	import { onMount } from 'svelte';
	import { Viewer } from '@photo-sphere-viewer/core';
	import '@photo-sphere-viewer/core/index.css';

	let {
		id,
		url,
		attribution,
		licenseUrl,
		onReady
	}: {
		id: string;
		url: string;
		attribution?: string;
		licenseUrl?: string;
		onReady: () => void;
	} = $props();
	let container: HTMLDivElement;
	let failed = $state(false);

	onMount(() => {
		let viewer: Viewer | undefined;
		let disposed = false;

		async function load() {
			try {
				viewer = new Viewer({ container, navbar: false });
				const loaded = await viewer.setPanorama(url).catch((cause: unknown) => {
					if (disposed || url.startsWith('/')) throw cause;
					return viewer!.setPanorama(`/panoramas/${encodeURIComponent(id)}`);
				});
				if (!disposed && loaded) onReady();
			} catch {
				if (!disposed) failed = true;
			}
		}

		void load();
		return () => {
			disposed = true;
			viewer?.destroy();
		};
	});
</script>

<div class="h-full w-full" bind:this={container}></div>
{#if failed}
	<p class="absolute inset-x-0 top-1/3 mx-auto w-fit rounded bg-base-100 p-3" role="alert">
		The panorama could not be loaded.
	</p>
{/if}
{#if attribution || licenseUrl}
	<p class="absolute bottom-2 left-2 rounded bg-black/70 px-2 py-1 text-xs text-white">
		{attribution}
		{#if licenseUrl}
			<a class="underline" href={licenseUrl} target="_blank" rel="noopener noreferrer">License</a>
		{/if}
	</p>
{/if}
