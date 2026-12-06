// Fuentes servidas desde el propio servidor (la LAN puede no tener internet).
import '@fontsource/atkinson-hyperlegible/latin-400.css';
import '@fontsource/atkinson-hyperlegible/latin-700.css';
import '@fontsource/kalam/latin-400.css';
import '@fontsource/kalam/latin-700.css';
import '@fontsource/permanent-marker/latin-400.css';
import './estilos.css';

import { mount } from 'svelte';
import App from './App.svelte';

mount(App, { target: document.getElementById('app') });
