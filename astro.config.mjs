// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import mermaid from 'astro-mermaid';
import starlightLinksValidator from 'starlight-links-validator';
import starlightImageZoom from 'starlight-image-zoom';
import { satteri } from '@astrojs/markdown-satteri';
import { sidebar } from './sidebar.mjs';

// The site is served from https://bernotese.github.io/proxer-docs/. Set DOCS_BASE=/ to serve it from the
// root of a domain instead.
const base = process.env.DOCS_BASE ?? '/proxer-docs';

// Pages link to each other from the root ("/setup/install/"). This puts the base in front, so the same text
// works wherever the site is served from.
const withBase = (url) => (base !== '/' && typeof url === 'string' && url.startsWith('/') && !url.startsWith('//')
	&& !url.startsWith(base + '/') ? base.replace(/\/$/, '') + url : url);
const baseLinks = {
	name: 'proxer-docs-base-links',
	link: (node) => ({ ...node, url: withBase(node.url) }),
	image: (node) => ({ ...node, url: withBase(node.url) }),
	definition: (node) => ({ ...node, url: withBase(node.url) }),
};

export default defineConfig({
	markdown: { processor: satteri({ mdastPlugins: [baseLinks] }) },
	site: process.env.DOCS_SITE ?? 'https://bernotese.github.io',
	base,
	trailingSlash: 'always',
	integrations: [
		// has to come before Starlight
		mermaid({ theme: 'neutral', autoTheme: true, enableLog: false,
			mermaidConfig: { fontFamily: "'Instrument Sans Variable', 'Segoe UI', system-ui, sans-serif", flowchart: { curve: 'basis', padding: 14 } } }),
		starlight({
			title: 'Proxer',
			description: 'Documentation for Proxer: manage the VMs, containers, images and software of a Proxmox homelab from one web UI, kept as YAML in git.',
			logo: { src: './src/assets/logo.svg', alt: '' },
			favicon: '/favicon.svg',
			social: [{ icon: 'github', label: 'Proxer on GitHub', href: 'https://github.com/Bernotese/proxer' }],
			editLink: { baseUrl: 'https://github.com/Bernotese/proxer-docs/edit/main/' },
			lastUpdated: true,
			customCss: [
				'@fontsource-variable/instrument-sans',
				'@fontsource/red-hat-mono/400.css',
				'@fontsource/red-hat-mono/600.css',
				'./src/styles/proxer.css',
			],
			expressiveCode: {
				themes: ['github-dark-default', 'github-light-default'],
				defaultProps: { wrap: true, preserveIndent: true },
				styleOverrides: { borderRadius: '10px', borderWidth: '1px', codeFontFamily: 'var(--sl-font-mono)', codeFontSize: '0.84rem',
					frames: { shadowColor: 'transparent' } },
			},
			tableOfContents: { minHeadingLevel: 2, maxHeadingLevel: 3 },
			// DOCS_SKIP_LINKS=1 builds without the check of the links (for a part of the pages on its own)
			plugins: [starlightImageZoom(), ...(process.env.DOCS_SKIP_LINKS ? [] : [starlightLinksValidator()])],
			sidebar,
		}),
	],
});
