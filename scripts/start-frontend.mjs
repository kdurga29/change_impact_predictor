// Serve Next's production standalone output with its static assets in place.
import { cpSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import nextEnv from '@next/env';

const projectRoot = resolve('.');
nextEnv.loadEnvConfig(projectRoot);
const root = resolve('.next/standalone');
if (!existsSync(resolve(root, 'server.js'))) throw new Error('Run npm run build before starting CodePulse.');
cpSync(resolve('.next/static'), resolve(root, '.next/static'), { recursive: true });
if (existsSync('public')) cpSync(resolve('public'), resolve(root, 'public'), { recursive: true });
const portArgument = process.argv.indexOf('--port');
const port = portArgument >= 0 ? process.argv[portArgument + 1] : process.env.PORT || '3000';
if (!port || !/^\d+$/.test(port) || Number(port) < 1 || Number(port) > 65535) throw new Error('Choose a port from 1 to 65535.');
process.env.PORT = port;
process.env.HOSTNAME = process.env.CODEPULSE_WEB_HOST || '127.0.0.1';
await import(pathToFileURL(resolve(root, 'server.js')).href);
