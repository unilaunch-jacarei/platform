import { mount } from 'svelte';
import App from './App.svelte';
import '@unilaunch/ui/styles/themes.css';
import '@unilaunch/ui/styles/typography.css';
import '@unilaunch/ui/styles/radius.css';
import '@unilaunch/ui/styles/shadow.css';
import './app.css';

const target = document.getElementById('app');
if (!target) throw new Error('Elemento raiz não encontrado');

const app = mount(App, { target });

export default app;
